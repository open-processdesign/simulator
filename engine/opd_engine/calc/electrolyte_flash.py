"""Evaporation and crystallisation of a salt solution with its heat (T350, T351), SI units.

`electrolyte_flash` takes a solution of any salts, acids and bases of the salt tool to a pressure and one more condition: a temperature, a share of the
water evaporated, or a heat. It gives the water vapour, the liquid, every salt that settles out, pH and the heat.

Equilibrium: Pitzer's model with its reactions and solids (`adapters/pitzer.py`). Only water evaporates: its vapour pressure over the solution is
a_w p_sat(T), the vapour counts as an ideal gas, and dissolved gases and volatile acids stay in the liquid.

Heat, from the same model, so that it agrees with the solubilities (Gibbs and Helmholtz): with frozen amounts n and G/RT = Σ n_i (ln a_i − ln K_i) for all
species, water and solids, a change of state at T needs −R T² ∂(Δ G/RT)/∂T, plus the heat of vaporisation of the water. ln K_i is the constant that forms a
species or solid from its ions. The solution at the feed's composition is heated with the heat capacity of Laliberté (J. Chem. Eng. Data 54 (2009) 1725).
Heat of vaporisation: Clapeyron's equation with the vapour pressure and densities of IAPWS-95.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from scipy.optimize import brentq

from ..adapters.pitzer import WATER, ElectrolyteError, Pitzer, Solution, equilibrate, log_k, vapour_pressure
from ..data.electrolytes import SOLIDS, SPECIES
from ..electrolytes import _HIGH, _LOW, SUBSTANCES, _amounts, _physical
from .core import Problem, answer, choice, known, note, number, q, warning

R = 8.314462618
_GASES = {"CO2", "NH3", "HF", "HCl", "HBr", "HNO3"}


@lru_cache(maxsize=256)
def molar_mass(formula: str) -> float:
    """kg/mol of a salt written like MgCl2:6H2O or (NH4)2SO4."""
    from chemicals.elements import molecular_weight, nested_formula_parser

    total = 0.0
    for part in formula.split(":"):
        digits = len(part) - len(part.lstrip("0123456789."))
        total += float(part[:digits] or 1) * molecular_weight(nested_formula_parser(part[digits:]))
    return total / 1000


def _ln_k(name: str, T: float) -> float:
    return log_k(SPECIES[name][1], T) * math.log(10) if name in SPECIES else 0.0


def _solid_ln_k(name: str, T: float) -> float:
    """Dissolution into masters and water."""
    return log_k(SOLIDS[name][2], T) * math.log(10) - sum(n * _ln_k(s, T) for s, n in SOLIDS[name][1].items())


def gibbs(s: Solution, T: float) -> float:
    """G/RT of the amounts in `s`, held fixed, at T; ions and water count from their standard states."""
    ln_a, ln_w = Pitzer(s.names, T).ln_activity(s.molality)
    dissolved = sum(m * (a - _ln_k(name, T)) for name, m, a in zip(s.names, s.molality, ln_a) if m > 0)
    return s.water * (float(dissolved) + WATER * float(ln_w)) + sum(n * _solid_ln_k(name, T) for name, n in s.solids.items())


def heat_of_change(before: Solution, after: Solution) -> float:
    """Heat (J) taken up at the temperature of `after` when the amounts change from `before` to `after`; water that has left counts as liquid."""
    T, d = after.T, 0.05
    slope = [(gibbs(s, T + d) - gibbs(s, T - d)) / (2 * d) for s in (before, after)]
    return -R * T * T * (slope[1] - slope[0])


def vaporisation(T: float) -> float:
    """J/kg of pure water."""
    from chemicals.iapws import iapws95_dPsat_dT, iapws95_rhog_sat, iapws95_rhol_sat

    T = max(T, 273.16)
    slope = iapws95_dPsat_dT(T)
    return T * (1 / iapws95_rhog_sat(T) - 1 / iapws95_rhol_sat(T)) * float(slope[0] if isinstance(slope, tuple) else slope)


@dataclass
class State:
    solution: Solution
    vapour: float  # kg

    @property
    def T(self) -> float:
        return self.solution.T


class Brine:
    """Amounts of ions (mol) in `water` kg."""

    def __init__(self, amounts: dict[str, float], water: float, mass: float) -> None:
        self.amounts, self.water, self.mass = amounts, water, mass  # mass of the whole solution

    def at(self, T: float, vapour: float = 0.0, precipitate: bool = True) -> Solution:
        try:
            return equilibrate(self.amounts, self.water - vapour, T, precipitate=precipitate)
        except (ElectrolyteError, OverflowError) as exc:
            raise Problem("electrolyte_failed") from exc

    def flash(self, T: float, P: float) -> State:
        whole = self.at(T)
        if vapour_pressure(whole) <= P:
            return State(whole, 0.0)

        def excess(left: float) -> float:
            return math.log(vapour_pressure(self.at(T, self.water - left)) / P)

        low = self.water
        while True:
            low *= 0.8
            if low < 0.02 * self.water:
                raise Problem("electrolyte_dry")
            try:
                if excess(low) < 0:
                    break
            except Problem as exc:
                raise Problem("electrolyte_dry") from exc
        left = float(brentq(excess, low, min(low / 0.8, self.water), xtol=1e-12 * self.water))
        return State(self.at(T, self.water - left), self.water - left)

    def boil(self, share: float, P: float) -> State:
        """The state in which `share` of the water has evaporated at P."""

        def excess(T: float) -> float:
            return math.log(vapour_pressure(self.at(T, share * self.water)) / P)

        if excess(_LOW) > 0 or excess(_HIGH) < 0:
            raise Problem("electrolyte_no_boiling")
        T = float(brentq(excess, _LOW, _HIGH, xtol=1e-8))
        return State(self.at(T, share * self.water), share * self.water)

    def _heat_capacity(self, T: float) -> float:
        value = _physical(self.at(T, precipitate=False)).get("specific_heat")
        if value is None:
            raise Problem("electrolyte_no_heat_capacity")
        return value["value"]

    def warming(self, T: float, end: float) -> float:
        """J to take the solution, everything dissolved, from T to `end` (Simpson's rule)."""
        return (end - T) / 24 * self.mass * sum(w * self._heat_capacity(T + (end - T) * k / 8) for k, w in enumerate((1, 4, 2, 4, 2, 4, 2, 4, 1)))

    def heat(self, start: float, state: State) -> float:
        """J from the feed at `start`, with the salts that it cannot hold already settled, to `state`."""
        feed, end = self.at(start), state.solution
        first = heat_of_change(self.at(start, precipitate=False), feed) if feed.solids else 0.0
        last = heat_of_change(self.at(end.T, precipitate=False), end) if end.solids or state.vapour else 0.0
        return self.warming(start, end.T) - first + last + state.vapour * vaporisation(end.T)


def electrolyte_flash(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    known(request, ("substances", "water_flow", "feed_temperature", "pressure", "given", "temperature", "evaporated", "duty"))
    rows = request.get("substances")
    if not isinstance(rows, list) or not rows:
        raise Problem("missing_spec", spec="substances")
    water = number(request, "water_flow")
    substances = []
    for row in rows:
        formula = str(row.get("formula") or "")
        if formula not in SUBSTANCES:
            raise Problem("unknown_substance", formula=formula)
        substances.append((SUBSTANCES[formula], number(row, "molality", high=40.0) * water, formula))
    salts = sum(n * molar_mass(formula) for _, n, formula in substances)
    brine = Brine(_amounts([(ions, n) for ions, n, _ in substances]), water, water + salts)
    P = number(request, "pressure", 101325.0, high=5e6)
    T_in = number(request, "feed_temperature", low=_LOW, high=_HIGH, closed=True)
    given = choice(request, "given", ("temperature", "evaporated", "duty"), "temperature")
    if vapour_pressure(brine.at(T_in)) > P:
        raise Problem("electrolyte_feed_boils")
    if given == "temperature":
        state = brine.flash(number(request, "temperature", low=_LOW, high=_HIGH, closed=True), P)
    elif given == "evaporated":
        state = brine.boil(number(request, "evaporated", high=0.98), P)
    else:
        duty = number(request, "duty", low=-math.inf)
        first = brine.boil(1e-9, P)
        needed = brine.heat(T_in, first)
        if duty <= needed:
            if brine.heat(T_in, State(brine.at(_LOW + 10), 0.0)) > duty:
                raise Problem("electrolyte_too_cold")
            state = State(brine.at(float(brentq(lambda T: brine.heat(T_in, State(brine.at(T), 0.0)) - duty, _LOW + 10, first.T, xtol=1e-7))), 0.0)
        else:
            low, high = 1e-9, 0.05
            while True:
                try:
                    if brine.heat(T_in, brine.boil(high, P)) > duty:
                        break
                except Problem as exc:
                    raise Problem("electrolyte_dry") from exc
                low, high = high, high + 0.05
                if high > 0.98:
                    raise Problem("electrolyte_dry")
            state = brine.boil(float(brentq(lambda e: brine.heat(T_in, brine.boil(e, P)) - duty, low, high, xtol=1e-10)), P)
    s = state.solution
    try:
        heat = brine.heat(T_in, state)
    except Problem as exc:  # the state holds without it
        if exc.code != "electrolyte_no_heat_capacity" or given == "duty":
            raise
        heat = None
    solids = {name: n for name, n in s.solids.items() if n > 0}
    crystals = {name: n * molar_mass(SOLIDS[name][0]) for name, n in solids.items()}
    issues = [] if heat is not None else [warning("electrolyte_no_heat_capacity")]
    present = {n for n, m in zip(s.names, s.molality) if m > 1e-2}
    pairs = ", ".join(f"{c} – {a}" for c, a in s.model.missing if c in present and a in present)
    if pairs:
        issues.append(warning("electrolyte_pair_missing", pairs=pairs))
    fixed = ", ".join(f"{c} – {a}" for c, a in s.model.only_25 if c in present and a in present)
    if fixed and max(abs(T_in - 298.15), abs(s.T - 298.15)) > 10:
        issues.append(warning("electrolyte_only_25", pairs=fixed))
    if state.vapour and _GASES & {formula for *_, formula in substances}:
        issues.append(warning("electrolyte_gases_stay"))
    if float(max(s.molality)) > 12:
        issues.append(note("electrolyte_concentrated", value=round(float(max(s.molality)), 1)))
    pure = float(brentq(lambda T: vapour_pressure_of_water(T) - P, _LOW, 540.0, xtol=1e-9)) if P < 5e6 else math.nan
    values = {"end_temperature": q(s.T, "K"), "vapour_flow": q(state.vapour, "kg/s"), "liquid_flow": q(brine.mass - state.vapour - sum(crystals.values()), "kg/s"),
              "crystal_flow": q(sum(crystals.values()), "kg/s"), "evaporated": q(state.vapour / water, "1"), "water_activity": q(math.exp(min(s.ln_water, 0.0)), "1"),
              "vapour_pressure": q(vapour_pressure(s), "Pa"), "ionic_strength": q(s.ionic_strength, "mol/kg")}
    if heat is not None:
        values["heat"] = q(heat, "W")
    if s.pH is not None:
        values["ph"] = q(s.pH, "1")
    if state.vapour:
        values["boiling_rise"] = q(s.T - pure, "K")
    if state.vapour and heat is not None:
        values["steam_equivalent"] = q(heat / vaporisation(s.T) / state.vapour, "1")
    liquid = [[name, float(m), float(m) * s.water] for name, m in sorted(zip(s.names, s.molality), key=lambda r: -r[1]) if m > 1e-9]
    return answer(values, issues, tables={
        **({"crystals": {"columns": [{"key": "mineral", "unit": "name"}, {"key": "formula", "unit": "name"}, {"key": "crystal_mass", "unit": "kg/s"}, {"key": "crystal_moles", "unit": "mol/s"}],
                         "rows": [[name, SOLIDS[name][0], crystals[name], n] for name, n in solids.items()]}} if solids else {}),
        "liquid": {"columns": [{"key": "species_name", "unit": "name"}, {"key": "molality", "unit": "free"}, {"key": "species_flow", "unit": "mol/s"}], "rows": liquid}})


def vapour_pressure_of_water(T: float) -> float:
    from chemicals.iapws import Psat_IAPWS

    return Psat_IAPWS(T)
