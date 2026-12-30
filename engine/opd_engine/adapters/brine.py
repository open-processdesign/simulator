"""Flowsheets of salts, acids and bases in water: mixing, neutralisation, precipitation, evaporation, cooling, filtration and recycles (T187B, T519, T359).

Every stream holds water, dissolved components and crystals in equilibrium at its temperature, with pH and all species (`adapters/pitzer.py`, PHREEQC's
data). Components, their crystals and the reactions between them: `adapters/salt_components.py`. A salt that can settle must be in the list of components;
otherwise the engine names it. Where the partial pressures of water, carbon dioxide and ammonia exceed the pressure of a stream, they form a gas in
equilibrium with it (`adapters/salt_gas.py`, T1340); a flash drum separates it. The share of water that an evaporator takes away is an input, and the gases
leave in equilibrium with that steam.

Enthalpy (J), zero for liquid water and the dissolved ions of `pitzer` at infinite dilution at 298.15 K. Reactions between them need no term of their own, and
the enthalpy of a stream can be added and split like its mass:

- solution: enthalpy at 298.15 K from Pitzer's model and the constants of the reactions, −R T² ∂(G/RT)/∂T, then the heat capacity of Laliberté
  (J. Chem. Eng. Data 54 (2009) 1725) from 298.15 K to T at constant composition; salts without his coefficients count with the heat
  capacity of their crystals, dissolved gases with that of water;
- crystals: minus the heat of solution at infinite dilution at 298.15 K, then their heat capacity;
- gas: liquid water at T and the heat of vaporisation (IAPWS-95); carbon dioxide and ammonia: `salt_gas.warm`.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any

from chemicals.iapws import Psat_IAPWS
from scipy.optimize import brentq

from ..adapter import Issue, Severity, Target
from ..data.electrolytes import LALIBERTE, SOLIDS
from ..solve_monitor import enter, recycle
from ..solver_traces import LoopLog
from .balance import balance_issues
from .pitzer import MW_WATER, ElectrolyteError, Solution, Space, charge, equilibrate, partial_pressures, vapour_pressure
from .recycle import Accelerator, Edge, solve_plan
from . import salt_gas
from .salt_components import COMPONENTS, GASES, WATER, Incomplete, Reactions, crystal_enthalpy, masters, missing_component

R = 8.314462618
T0 = 298.15
LOW, HIGH = 273.15, 373.15
_TOLERANCE, _PASSES = 1e-10, 500
_HEAT = 1e-11  # share of the enthalpy flow
_NO_GAS = 1e12  # Pa, a pressure at which nothing boils
# Laliberté's heat capacities leave the range of measurements near 0 or 100 °C for these pairs.
_NO_CP = {("Ca+2", "SO4-2"), ("NH4+", "Cl-"), ("NH4+", "NO3-")}
_LIQUID = {*GASES, "HCl", "HNO3", "H2SO4", "NaOH", "KOH"}  # stay dissolved within the range of the model
_SALT_CP = 1000.0  # J/(kg K), for pairs of ions without a component of their own; the salts of the table have 500 to 1500

SPECS = {"feed": ((), ()), "product": ((), ()), "mixer": ((), ("pressure",)), "splitter": ((), ()), "filter": (("solids_recovery", "cake_liquid_fraction"), ()), "crystallizer": (("temperature",), ()),
         "evaporator": (("temperature", "water_fraction"), ()), "valve": ((), ("pressure", "pressure_drop")),
         "flash": ((), ("temperature", "duty", "pressure", "pressure_drop"))}  # needed and allowed; `check` knows the rest
SPECS["heater"] = SPECS["flash"]


def q(value: float, unit: str) -> dict[str, Any]:
    if not math.isfinite(value):
        raise ValueError("Non-finite brine result")
    return {"value": float(value), "unit": unit}


def number(quantity: Any, unit: str) -> float:
    if quantity is None or quantity.unit != unit or not math.isfinite(quantity.value):
        raise ValueError(f"Expected a finite quantity in {unit}")
    return quantity.value


class BrineError(ValueError):
    """A reason that the app can say in its own words."""

    def __init__(self, code: str, detail: str, **params: Any) -> None:
        super().__init__(detail)
        self.code, self.params = code, params


class Salts:
    """Properties of the solutions of one flowsheet, with the calls that the solvers use for a fluid (`ids`, `flash`)."""

    def __init__(self, fs: Any) -> None:
        self.ids = [c.id for c in fs.components]
        self.names = {c.id: c.name for c in fs.components}
        cas = [c.cas for c in fs.components]
        unknown = [c.name for c in fs.components if c.cas not in COMPONENTS]
        if unknown or cas.count(WATER) != 1 or len(cas) < 2 or len(set(cas)) < len(cas):
            raise BrineError("brine_components", "Select water and salts, acids or bases of the method", components=", ".join(unknown) or "–")
        self.water = cas.index(WATER)
        self.parts = [COMPONENTS[c] for c in cas]
        self.salts = [k for k in range(len(cas)) if k != self.water]
        self.crystalline = [k for k, p in enumerate(self.parts) if p.crystals]
        self.mw = [p.mw for p in self.parts]
        self.reactions = Reactions(self.parts)
        self.in_loop = False
        self.solid0 = {k: crystal_enthalpy(cas[k]) for k in self.crystalline}
        self.holder = {name: k for k in self.crystalline for name in self.parts[k].crystals}
        self._excess: dict[tuple[float, ...], float] = {}
        self.gases = {p.formula: k for k, p in enumerate(self.parts) if p.formula in GASES}  # what can leave besides water
        self.volatile = [k for k in self.salts if {salt_gas.MASTER[g] for g in self.gases} & set(masters(self.parts[k].ions))]

    def _amounts(self, flows: list[float]) -> dict[str, float]:
        ions: dict[str, float] = {}
        for k in self.salts:
            for ion, count in self.parts[k].ions.items():
                if flows[k] > 0:
                    ions[ion] = ions.get(ion, 0.0) + count * flows[k]
        return ions

    def solution(self, flows: list[float], T: float, precipitate: bool = True, space: Space | None = None) -> Solution:
        return equilibrate(self._amounts(flows), flows[self.water] * MW_WATER, T, precipitate=precipitate, space=space)

    def excess(self, zs: list[float]) -> float:
        """J per mol of solution at 298.15 K."""
        from ..calc.electrolyte_flash import gibbs

        if not any(zs[k] > 0 for k in self.salts):
            return 0.0
        key = tuple(zs)
        if key not in self._excess:
            if len(self._excess) > 500:
                self._excess.clear()
            s, d = self.solution(zs, T0, precipitate=False), 0.05
            self._excess[key] = -R * T0 * T0 * (gibbs(s, T0 + d) - gibbs(s, T0 - d)) / (2 * d)
        return self._excess[key]

    def warming(self, zs: list[float], T: float) -> float:
        """J per mol of solution from 298.15 K to T (Simpson's rule)."""
        from thermo.electrochem import Laliberte_heat_capacity_mix

        solvent = zs[self.water] * self.mw[self.water]
        ions: dict[str, float] = {}
        for k in self.salts:
            solvent += zs[k] * (self.mw[k] if self.parts[k].formula in GASES else self.parts[k].ions.get("H2O", 0.0) * self.mw[self.water])
            if self.parts[k].formula not in GASES and zs[k] > 0:
                for ion, n in self.parts[k].ions.items():
                    if ion != "H2O":
                        ions[ion] = ions.get(ion, 0.0) + n * zs[k]
        fitted, extra = [], 0.0  # mass and coefficients; J/K of the others
        plus = {i: n * charge(i) for i, n in ions.items() if charge(i) > 0}
        minus = {i: -n * charge(i) for i, n in ions.items() if charge(i) < 0}
        whole = sum(minus.values())
        for c, a in ((c, a) for c in plus for a in minus):
            equivalents = plus[c] * minus[a] / whole  # every pair of ions by its shares of the charge
            mass = equivalents * (_ion_mass(c) / charge(c) - _ion_mass(a) / charge(a))
            row = LALIBERTE.get((c, a))
            if row and row[2] and (c, a) not in _NO_CP:
                fitted.append((mass, row[2]))
            else:
                extra += _pair_cp(c, a, equivalents, mass)
        mass = solvent + sum(m for m, _ in fitted)
        columns = [list(c) for c in zip(*(row for _, row in fitted))] or [[]] * 6
        cp = [Laliberte_heat_capacity_mix(T0 + (T - T0) * k / 4, [m / mass for m, _ in fitted], *columns) for k in range(5)]
        return (T - T0) * (mass * (cp[0] + 4 * cp[1] + 2 * cp[2] + 4 * cp[3] + cp[4]) / 12 + extra)

    def enthalpy(self, zs: list[float], T: float) -> float:
        return self.excess(zs) + self.warming(zs, T)

    def crystals(self, held: dict[int, float], T: float) -> float:
        """W of crystal flows (mol/s, by component)."""
        return sum(held.get(k, 0.0) * (self.solid0[k] + self.parts[k].cp * (T - T0)) for k in self.crystalline)

    def flash(self, zs: list[float], T: float | None = None, P: float = 101325.0, H: float | None = None) -> Any:
        """Solution and gas without crystals at P and T or an enthalpy; of a stream with crystals, the rest of it."""
        if T is not None:
            return self.state(zs, T, P, precipitate=False)[0]
        if not self.may_boil(zs, HIGH, P):
            return self._liquid(zs, self._temperature(zs, H), P)
        near = self._temperature(zs, H, safe=True)
        if not self.may_boil(zs, near, P):
            return self._liquid(zs, near, P)
        return self.settle(zs, H, P, near, precipitate=False)[0]

    def _temperature(self, zs: list[float], H: float, safe: bool = False) -> float:
        """Of a liquid with the enthalpy H, J/mol."""
        first = self.excess(zs)
        off = lambda t: first + self.warming(zs, t) - H
        low, high = LOW - 20, HIGH + 20
        if safe and off(high) < 0:
            return high
        return float(brentq(off, low, high, xtol=1e-10))

    def may_boil(self, flows: list[float], T: float, P: float) -> bool:
        """False where no gas can form: no volatile component, and pure water does not boil."""
        return P < _NO_GAS and (Psat_IAPWS(max(T, LOW)) > P or any(flows[k] > 0 for k in self.volatile))

    def _liquid(self, zs: list[float], T: float, P: float) -> Any:
        from .reference import _State

        return _State(T, P, 1.0, list(zs), self.enthalpy(zs, T), 0.0)

    def steam(self, T: float) -> float:
        """J/mol of water vapour."""
        from ..calc.electrolyte_flash import vaporisation

        pure = [float(k == self.water) for k in range(len(self.ids))]
        return self.enthalpy(pure, T) + vaporisation(T) * MW_WATER

    def gas_heat(self, gas: dict[int, float], T: float) -> float:
        """Enthalpy flow of a gas, W."""
        return sum(n * (self.steam(T) if k == self.water else salt_gas.warm(self.parts[k].formula, T)) for k, n in gas.items() if n > 0)

    def _gas(self, amounts: dict[str, float]) -> dict[int, float]:
        """Component flows of a gas."""
        found = {self.water if name == "H2O" else self.gases[name]: n for name, n in amounts.items() if name == "H2O" or name in self.gases}
        return {k: n for k, n in found.items() if n > 0}

    def state(self, flows: list[float], T: float, P: float, precipitate: bool = True, steam: float | None = None) -> tuple[Any, Solution | None]:
        """Solution, crystals and gas in equilibrium from all that the stream holds (mol/s); with `steam`, that much water vapour at whatever pressure."""
        if self.in_loop:  # a pass before the loop is full can overshoot what the converged loop keeps to
            T = min(max(T, LOW), HIGH)
        if not (LOW <= T <= HIGH and P > 0):
            raise BrineError("brine_range", f"The solution leaves 273.15 to 373.15 K: {T:.2f} K", temperature=round(T - 273.15, 1))
        if min(flows) < 0 or not sum(flows) > 0 or (flows[self.water] <= 0 and any(flows[k] > 0 for k in self.salts if k not in self.gases.values())):
            raise BrineError("brine_dry", "The stream holds no water")
        found = None
        if steam is not None:
            found = self.solution(flows, T, precipitate, Space(steam=steam, species=tuple(self.gases)))
        elif self.may_boil(flows, T, P):
            try:
                found = salt_gas.flash(self._amounts(flows), flows[self.water] * MW_WATER, T, P, precipitate=precipitate, species=tuple(self.gases))
            except salt_gas.Dry:
                raise BrineError("brine_boils_dry", f"All water evaporates at {T - 273.15:.1f} °C", temperature=round(T - 273.15, 1), pressure=round(P / 1e5, 3)) from None
            if isinstance(found, dict):
                return self.laden(None, {}, T, P, self._gas(found)), None
        elif any(flows[k] > 0 for k in self.salts):
            found = self.solution(flows, T, precipitate)
        return self._split(flows, found, T, P), found

    def _split(self, flows: list[float], found: Solution | None, T: float, P: float) -> Any:
        """The stream whose solution, crystals and gas were found, in components."""
        held, gas = {}, {}
        if found is not None:
            gas = self._gas(found.gas)
            for name, n in found.solids.items():
                if n > 0:
                    if name not in self.holder:
                        self._name_crystals(name)
                    held[self.holder[name]] = held.get(self.holder[name], 0.0) + n
        try:
            liquid = self.reactions.settle([n - held.get(k, 0.0) - gas.get(k, 0.0) for k, n in enumerate(flows)])
        except Incomplete:
            left = masters(self._ions(flows))
            for k, n in [*held.items(), *gas.items()]:
                for ion, m in masters(self.parts[k].ions).items():
                    left[ion] = left.get(ion, 0.0) - n * m
            part = missing_component(self.parts, left)
            raise BrineError("brine_incomplete", "The list of components cannot hold what is left in the solution",
                             component=f"{part.name} ({part.formula})" if part else "–") from None
        return self.laden(liquid, held, T, P, gas)

    def _ions(self, flows: list[float]) -> dict[str, float]:
        out: dict[str, float] = {}
        for part, n in zip(self.parts, flows):
            for ion, m in part.ions.items():
                out[ion] = out.get(ion, 0.0) + n * m
        return out

    @staticmethod
    def _name_crystals(name: str) -> None:
        part = next((p for p in COMPONENTS.values() if name in p.crystals), None)
        if part:
            raise BrineError("brine_missing_crystal", f"{part.name} settles and is not in the list of components", component=f"{part.name} ({part.formula})")
        raise BrineError("brine_double_salt", f"{name} settles; it is not among the components", component=f"{name} ({SOLIDS[name][0]})")

    def laden(self, liquid: list[float] | None, held: dict[int, float], T: float, P: float, gas: dict[int, float] | None = None) -> Any:
        """A stream from its solution, crystals and gas in mol/s. `F`, `zs` and `H` count solution and gas."""
        from .reference import _State

        gas = {k: n for k, n in (gas or {}).items() if n > 0}
        up, down = sum(gas.values()), sum(liquid or [])
        F = up + down
        whole = [n + gas.get(k, 0.0) for k, n in enumerate(liquid or [0.0] * len(self.ids))]
        heat = down * self.enthalpy([n / down for n in liquid], T) if down > 0 else 0.0
        state = _State(T, P, F, [n / F for n in whole], (heat + (self.gas_heat(gas, T) if gas else 0.0)) / F, up / F)
        state.solids = {self.ids[k]: {"mass_flow": held.get(k, 0.0) * self.mw[k]} for k in self.crystalline} if down > 0 else {}
        state.gas = gas
        return state

    def gas(self, state: Any) -> dict[int, float]:
        """The gas of a stream, mol/s by component."""
        if not state.F > 0 or not state.VF:
            return {}
        if getattr(state, "gas", None) is not None:
            return state.gas
        if state.VF >= 1:
            return {k: state.F * z for k, z in enumerate(state.zs) if z > 0}
        return self.state([state.F * z for z in state.zs], state.T, state.P, precipitate=False)[0].gas

    def liquid(self, state: Any) -> list[float]:
        """The solution of a stream, mol/s."""
        gas = self.gas(state)
        return self.reactions.settle([state.F * z - gas.get(k, 0.0) for k, z in enumerate(state.zs)]) if gas else [state.F * z for z in state.zs]

    def held(self, state: Any) -> dict[int, float]:
        """Crystals of a stream, mol/s."""
        solids = getattr(state, "solids", None) or {}
        return {k: solids[self.ids[k]]["mass_flow"] / self.mw[k] for k in self.crystalline if solids.get(self.ids[k])}

    def flows(self, state: Any) -> list[float]:
        """All that a stream holds, mol/s."""
        held = self.held(state)
        return [state.F * z + held.get(k, 0.0) for k, z in enumerate(state.zs)]

    def heat(self, state: Any) -> float:
        """Enthalpy flow with the crystals, W."""
        return state.F * state.H + self.crystals(self.held(state), state.T) if state.F > 0 else 0.0

    def settle(self, flows: list[float], H: float, P: float, near: float, precipitate: bool = True) -> tuple[Any, Solution | None]:
        """Equilibrium at an enthalpy flow; it rises with T."""
        size = sum(flows) * 75.0  # W/K, about the heat capacity of the stream
        boils = self.may_boil(flows, HIGH, P)
        salty = any(flows[k] > 0 for k in self.salts if k not in self.gases.values())
        if boils and salty:  # as a liquid first, and if that would boil, over the amount of steam
            steam = None
            try:
                state, found = self.settle(flows, H, _NO_GAS, near, precipitate)
                if salt_gas.total_pressure(found, tuple(self.gases)) <= P * (1 + 1e-9):
                    return self.laden(self.liquid(state), self.held(state), state.T, P), found
                near = state.T
                if vapour_pressure(found) < 0.8 * P:
                    steam = salt_gas.flash(self._amounts(flows), flows[self.water] * MW_WATER, near, P, precipitate=precipitate, species=tuple(self.gases)).gas.get("H2O")
            except (BrineError, ElectrolyteError, ArithmeticError, salt_gas.Dry) as exc:
                if isinstance(exc, BrineError) and not (exc.code == "brine_range" and exc.params["temperature"] > 100):
                    raise
            return self._boil(flows, H, P, near, precipitate, steam)
        at = lambda T: self.state(flows, T, P, precipitate)
        off = lambda T: (self.heat(at(T)[0]) - H) / size
        a = b = min(max(near, LOW), HIGH)
        first = last = off(a)
        while last * first > 0:
            a, b = b, min(max(b - 1.5 * last - math.copysign(0.05, last), LOW), HIGH)
            if a == b:
                return at(LOW - 1 if b == LOW else HIGH + 1)  # not possible, or the limit within a loop
            last = off(b)
        if last == 0 or first == 0:
            T = b if last == 0 else a
        else:
            ends = sorted([(a, first), (b, last)])
            T = salt_gas.rising_root(off, ends[0][0] - ends[0][1] * (ends[1][0] - ends[0][0]) / (ends[1][1] - ends[0][1]), 1e-10, *ends)
        if boils and abs(off(T)) > 1e-9:
            boiled = self._boil_pure(flows, H, T, P, size)
            if boiled:
                return boiled
        if not self.in_loop and abs(off(T)) > 1e-5:  # the heat jumps where the data of a salt begin or end
            raise BrineError("brine_heat_jump", f"The data of the crystals end at {T - 273.15:.1f} °C", temperature=round(T - 273.15, 1))
        return at(T)

    def _boil(self, flows: list[float], H: float, P: float, near: float, precipitate: bool, guess: float | None) -> tuple[Any, Solution | None]:
        """Solution and gas at P and an enthalpy flow. Every amount of steam has its boiling temperature, and both rise with the heat."""
        species, T, found = tuple(self.gases), min(max(near, LOW), HIGH), None
        amounts, water = self._amounts(flows), flows[self.water] * MW_WATER
        scale = max(abs(H), sum(flows) * 750.0)

        def boiling(steam: float) -> None:
            nonlocal T, found
            points: list[tuple[float, float]] = []
            low, high = 1 / HIGH, 1 / LOW
            u = 1 / T
            for _ in range(60):  # the logarithm of the pressure is nearly a straight line over 1/T
                T = 1 / u
                found = equilibrate(amounts, water, T, precipitate=precipitate, guess=found, space=Space(steam=steam, species=species))
                y = math.log(salt_gas.total_pressure(found, species) / P)
                if abs(y) < 1e-11 or high - low < 1e-15 * high:
                    return
                low, high = (u, high) if y > 0 else (low, u)
                points = [*points[-1:], (u, y)]
                slope = (points[1][1] - points[0][1]) / (points[1][0] - points[0][0]) if len(points) == 2 else -5000.0
                new = u - y / slope if slope < 0 else math.nan
                if not low < new < high:
                    new = (low if y < 0 else high) if len(points) == 1 or not low < u < high else 0.5 * (low + high)
                if new == u:
                    return  # the limit of the range; the caller sees the pressure
                u = new

        def off(steam: float) -> float:
            boiling(steam)
            return (self.heat(self._split(flows, found, T, P)) - H) / scale

        try:
            if guess:
                salt_gas.rising_root(off, guess, _HEAT)
            else:
                start = 1e-7 * flows[self.water]
                first = off(start)
                if abs(first) > _HEAT:
                    salt_gas.rising_root(off, start - first * scale / 44000.0 if first < 0 else 0.5 * start, _HEAT, (start, first) if first < 0 else None)
        except salt_gas.Dry:
            raise BrineError("brine_boils_dry", "All water evaporates", temperature=round(T - 273.15, 1), pressure=round(P / 1e5, 3)) from None
        if not self.in_loop and abs(math.log(salt_gas.total_pressure(found, species) / P)) > 1e-6:
            raise BrineError("brine_range", "The solution leaves 273.15 to 373.15 K", temperature=-1.0 if T < 300 else 101.0)
        return self._split(flows, found, T, P), found

    def _boil_pure(self, flows: list[float], H: float, T: float, P: float, size: float) -> tuple[Any, Solution | None] | None:
        """Pure water boils at one temperature, so there the heat decides how much of it is steam. None if that is not the case."""
        d = 1e-7
        low, high = (self.state(flows, t, P)[0] for t in (T - d, T + d))
        if not self.heat(low) < H < self.heat(high) or high.VF - low.VF < 1e-6:
            return None
        ends = [self.gas(s).get(self.water, 0.0) for s in (low, high)]
        ends[1] = min(ends[1], flows[self.water] * (1 - 1e-9))
        at = lambda steam: self.state(flows, T, P, steam=steam)
        off = lambda steam: (self.heat(at(steam)[0]) - H) / size
        if off(ends[0]) >= 0 or off(ends[1]) <= 0:
            return low, None
        return at(brentq(off, *ends, xtol=1e-14 * ends[1], rtol=1e-14))

    def properties(self, state: Any) -> dict[str, Any]:
        """Results of a stream."""
        out = {"temperature": q(state.T, "K"), "pressure": q(state.P, "Pa"), "molar_flow": q(state.F, "mol/s")}
        if state.F > 0:
            out |= {"mole_fractions": dict(zip(self.ids, state.zs)), "vapor_fraction": q(state.VF, "1"),
                    "mass_flow": q(state.F * sum(z * m for z, m in zip(state.zs, self.mw)), "kg/s")}
            solids = {cid: s for cid, s in (getattr(state, "solids", None) or {}).items() if s["mass_flow"] > 0}
            if solids:
                out["solids"] = solids
            if state.VF < 1 - 1e-9:
                out |= self.chemistry(state)
        return out

    def chemistry(self, state: Any) -> dict[str, Any]:
        """pH and species of the liquid of a stream."""
        s = self.solution(self.liquid(state), state.T, precipitate=False)
        species = {name: q(m, "mol/kg") for name, m in sorted(zip(s.names, map(float, s.molality)), key=lambda r: -r[1]) if m > 1e-12}
        return {"ph": q(s.pH, "1"), "ionic_strength": q(s.ionic_strength, "mol/kg"), "species": species}


def _ion_mass(ion: str) -> float:
    """kg/mol"""
    from chemicals.elements import molecular_weight, nested_formula_parser

    return molecular_weight(nested_formula_parser(ion.rstrip("0123456789").rstrip("+-") if ion[-1].isdigit() else ion.rstrip("+-"))) / 1000


def _pair_cp(cation: str, anion: str, equivalents: float, mass: float) -> float:
    """J/K of a salt without coefficients of Laliberté: as much as its crystals."""
    ratio = -charge(anion) / charge(cation)
    for part in COMPONENTS.values():
        if part.cp and "H2O" not in part.ions and set(part.ions) == {cation, anion} and math.isclose(part.ions[cation] / part.ions[anion], ratio):
            return part.cp * equivalents / (part.ions[cation] * charge(cation))
    return _SALT_CP * mass


def _specs(u: Any, src: dict[str, str], dst: dict[str, str]) -> None:
    if u.type not in SPECS or u.options:
        raise BrineError("brine_unit", "This unit is not available with salt solutions")
    needed, allowed = SPECS[u.type]
    given = set(u.specs)
    if "vapor_fraction" in given:
        raise BrineError("brine_vapor_fraction", "Give a temperature or a duty")
    ports = {"feed": (set(), {"out"}), "product": ({"in"}, set()), "mixer": (set(src), {"out"}), "splitter": ({"in"}, set(dst)),
             "filter": ({"in"}, {"cake", "filtrate"}), "evaporator": ({"in"}, {"out", "vapor"}), "flash": ({"in"}, {"vapor", "liquid"})}.get(u.type, ({"in"}, {"out"}))
    fits = (set(src), set(dst)) == ports and set(needed) <= given and (u.type == "splitter" or given <= {*needed, *allowed})
    if u.type == "splitter":
        fits = fits and given <= {f"split_{p}" for p in dst} and len(given) == len(dst) - 1
    if u.type in ("heater", "flash", "valve"):
        fits = fits and len(given & {"temperature", "duty"}) == (u.type != "valve") and len(given & {"pressure", "pressure_drop"}) <= 1
    if not fits or (u.type == "mixer" and not src):
        raise ValueError("Check brine unit, ports and required specs")
    if "temperature" in given and not LOW <= number(u.specs["temperature"], "K") <= HIGH:
        raise BrineError("brine_range", "Require 273.15 to 373.15 K", temperature=round(u.specs["temperature"].value - 273.15, 1))
    if u.type == "evaporator" and not 0 < number(u.specs["water_fraction"], "1") < 1:
        raise ValueError("Water removal must be strictly between zero and one")
    shares = [number(u.specs[name], "1") for name in given if name.startswith("split_") or name in SPECS["filter"][0]]
    if any(not 0 <= s <= 1 for s in shares) or (u.type == "splitter" and sum(shares) > 1 + 1e-12):
        raise ValueError("Shares must lie between zero and one")


def _feed(stream: Any, th: Salts) -> tuple[Any, Solution | None]:
    state = stream.state
    if not state or not state.mole_fractions or state.vapor_fraction is not None:
        raise ValueError("Specify feed flow, composition, temperature and pressure")
    T, P, F = number(state.temperature, "K"), number(state.pressure, "Pa"), number(state.molar_flow, "mol/s")
    flows = [F * state.mole_fractions.get(cid, 0.0) for cid in th.ids]
    for cid, solid in (state.solids or {}).items():
        if not solid.mass_flow:
            continue
        if cid not in th.ids or th.ids.index(cid) not in th.crystalline:
            raise BrineError("brine_solid_feed", "Only salts with known crystals can enter as crystals", component=th.names.get(cid, cid))
        k = th.ids.index(cid)
        flows[k] += solid.mass_flow / th.mw[k]
    return th.state(flows, T, P)


def solve_unit(u: Any, inlets: dict[str, Any], outs: dict[str, str], fs: Any, th: Salts) -> tuple[dict[str, Any], dict[str, Any]]:
    """Outlet states by port, and results. ValueError if the unit cannot be calculated."""
    from .reference import _empty, _State

    enter(u.id)
    if u.type == "product":
        return {}, {}
    results: dict[str, Any] = {}
    if u.type == "feed":
        out, found = _feed(fs.stream(outs["out"]), th)
    else:
        flowing = [s for s in inlets.values() if s.F > 0]
        if not flowing:
            some = next(iter(inlets.values()))
            return {port: _empty(some.T, some.P) for port in outs}, {}
        feed = flowing[0]
        spec = lambda name: number(u.specs[name], {"temperature": "K", "duty": "W", "pressure": "Pa", "pressure_drop": "Pa"}.get(name, "1"))
        if u.type in ("splitter", "filter"):
            held, gas = th.held(feed), {}
            if u.type == "filter" and feed.VF > 1e-9 and not th.in_loop:
                raise BrineError("brine_gas_filter", "Gas in the feed of a filter")
            liquid = [feed.F * z for z in feed.zs]
            if u.type == "splitter":
                gas = th.gas(feed)
                liquid = th.liquid(feed) if gas else liquid
                shares = {port: spec(f"split_{port}") for port in outs if f"split_{port}" in u.specs}
                shares |= {port: max(0.0, 1 - sum(shares.values())) for port in outs if port not in shares}
                parts = {port: (s, s) for port, s in shares.items()}
                results = {f"split_{port}": q(s, "1") for port, s in shares.items()}
            else:
                wet, dry = spec("cake_liquid_fraction"), spec("solids_recovery")
                parts = {"cake": (wet, dry), "filtrate": (1 - wet, 1 - dry)}
                results = {"cake_moisture": q(_moisture(th, feed, held, wet, dry), "1")}
            out_states = {}
            for port, (wet, dry) in parts.items():
                if gas:
                    out_states[port] = th.laden([n * wet for n in liquid] if sum(liquid) > 0 else None, {k: n * dry for k, n in held.items()}, feed.T, feed.P,
                                                {k: n * wet for k, n in gas.items()}) if wet > 0 else _empty(feed.T, feed.P)
                    continue
                if wet == 0 and dry * sum(held.values()) > 0:
                    raise BrineError("brine_dry_cake", "Crystals leave without any solution; let some liquid go with them")
                out_states[port] = th.laden([n * wet for n in liquid], {k: n * dry for k, n in held.items()}, feed.T, feed.P) if wet > 0 else _empty(feed.T, feed.P)
            return out_states, results
        flows = [math.fsum(n) for n in zip(*(th.flows(s) for s in flowing))]
        H, P = math.fsum(th.heat(s) for s in flowing), min(s.P for s in flowing)
        if u.type == "mixer":
            P = spec("pressure") if "pressure" in u.specs else P
            out, found = th.settle(flows, H, P, sum(s.F * s.T for s in flowing) / sum(s.F for s in flowing))
        elif u.type == "evaporator":
            T, water = spec("temperature"), flows[th.water]
            whole, found = th.state(flows, T, P, steam=water * spec("water_fraction"))
            boiling = salt_gas.total_pressure(found, tuple(th.gases))
            # The steam has the pressure at which the solution boils. The liquid is brought back to that of the feed, if this is higher.
            out, vapour = _apart(th, whole, max(P, boiling), boiling)
            results |= {"duty": q(th.heat(out) + th.heat(vapour) - H, "W"), "pressure": q(boiling, "Pa"), **_numbers(out, found)}
            return {"out": out, "vapor": vapour}, results
        else:
            P = spec("pressure") if "pressure" in u.specs else P - spec("pressure_drop") if "pressure_drop" in u.specs else P
            if not P > 0:
                raise ValueError("The outlet pressure must be positive")
            if "temperature" in u.specs:
                out, found = th.state(flows, spec("temperature"), P)
                results["duty"] = q(th.heat(out) - H, "W")
            else:
                duty = spec("duty") if "duty" in u.specs else 0.0
                out, found = th.settle(flows, H + duty, P, feed.T)
                if u.type != "valve":
                    results["duty"] = q(duty, "W")
            if u.type != "crystallizer":
                results |= {"temperature": q(out.T, "K"), "pressure": q(P, "Pa"), "vapor_fraction": q(out.VF, "1")}
            if u.type == "flash":
                liquid, vapour = _apart(th, out, P, P)
                return {"vapor": vapour, "liquid": liquid}, results | _numbers(out, found)
    return {"out": out}, results | _numbers(out, found)


def _apart(th: Salts, whole: Any, P: float, P_gas: float) -> tuple[Any, Any]:
    """Solution with its crystals, and gas, of an equilibrium state."""
    from .reference import _empty

    gas, held = th.gas(whole), th.held(whole)
    liquid = th.laden(th.liquid(whole), held, whole.T, P) if whole.VF < 1 else _empty(whole.T, P)
    return liquid, th.laden(None, {}, whole.T, P_gas, gas) if gas else _empty(whole.T, P_gas)


def _moisture(th: Salts, feed: Any, held: dict[int, float], wet: float, dry: float) -> float:
    """Mass fraction of solution in the wet cake."""
    liquid = wet * feed.F * sum(z * m for z, m in zip(feed.zs, th.mw))
    whole = liquid + dry * sum(n * th.mw[k] for k, n in held.items())
    return liquid / whole if whole > 0 else 0.0


def _numbers(out: Any, found: Solution | None) -> dict[str, Any]:
    if out.F > 0 and out.VF >= 1:
        return {}
    return {"water_activity": q(math.exp(found.ln_water) if found else 1.0, "1"),
            "ionic_strength": q(found.ionic_strength if found else 0.0, "mol/kg"),
            "crystal_flow": q(sum(s["mass_flow"] for s in (getattr(out, "solids", None) or {}).values()), "kg/s")}


def _failure(uid: str | None, exc: Exception) -> Issue:
    if isinstance(exc, BrineError):
        return Issue(Severity.ERROR, exc.code, f"issues.{exc.code}", Target("unit", uid) if uid else Target("thermo"), {"target": uid or "PITZER", **exc.params})
    return Issue(Severity.ERROR, "calculation_failed", "issues.calculation_failed", Target("unit", uid) if uid else Target("thermo"),
                 {"target": uid or "PITZER", "detail": str(exc)})


def check(fs: Any, ins: Any, outs: Any, custom: Any) -> list[Issue]:
    """What can be seen without solving."""
    uid = None
    try:
        if custom or fs.thermo.henry_components or fs.thermo.binary_parameters:
            raise ValueError("Unsupported Pitzer options")
        th = Salts(fs)
        for u in fs.units:
            uid = u.id
            _specs(u, ins.get(uid, {}), outs.get(uid, {}))
            if u.type == "feed":
                _feed(fs.stream(outs[uid]["out"]), th)
    except (ValueError, ArithmeticError, KeyError) as exc:
        return [_failure(uid, exc)]
    return []


def _balance(fs: Any, th: Salts, states: dict[str, Any], units: dict[str, Any]) -> dict[str, Any]:
    """Like `balance.flowsheet_balance`; a salt counts with its crystals."""

    def rates(sids: list[str]) -> list[float]:
        return [math.fsum(n) for n in zip(*(th.flows(states[s]) for s in sids if states[s].F > 0))] or [0.0] * len(th.ids)

    def close(into: list[str], out: list[str], heat: float) -> dict[str, Any]:
        mass = [math.fsum(f * m for f, m in zip(rates(sids), th.mw)) for sids in (into, out)]
        energy = [math.fsum(th.heat(states[s]) for s in sids) for sids in (into, out)]
        scale = max(abs(energy[0]), abs(energy[1]), abs(heat))
        return {"mass_in": q(mass[0], "kg/s"), "mass_out": q(mass[1], "kg/s"), "mass_error": q((mass[1] - mass[0]) / mass[0] if mass[0] > 0 else 0.0, "1"),
                "heat": q(heat, "W"), "work": q(0.0, "W"), "enthalpy_in": q(energy[0], "W"), "enthalpy_out": q(energy[1], "W"),
                "energy_error": q((energy[1] - energy[0] - heat) / scale if scale > 0 else 0.0, "1")}

    kinds = {u.id: u.type for u in fs.units}
    heats = {uid: units.get(uid, {}).get("duty", {"value": 0.0})["value"] for uid, kind in kinds.items() if kind not in ("feed", "product")}
    feeds, products = [s.id for s in fs.streams if kinds[s.from_.unit] == "feed"], [s.id for s in fs.streams if kinds[s.to.unit] == "product"]
    entering, leaving = rates(feeds), rates(products)
    return {"overall": close(feeds, products, math.fsum(heats.values())),
            "components": {cid: {"in": q(a, "mol/s"), "out": q(b, "mol/s"), "generated": q(g, "mol/s"), "error": q(e, "mol/s")}
                           for cid, a, b, g, e in zip(th.ids, entering, leaving, *th.reactions.split([b - a for a, b in zip(entering, leaving)]))},
            "units": {uid: close([s.id for s in fs.streams if s.to.unit == uid], [s.id for s in fs.streams if s.from_.unit == uid], heat) for uid, heat in heats.items()}}


def _warn(code: str, severity: Severity = Severity.WARNING, sid: str | None = None, **params: Any) -> Issue:
    return Issue(severity, code, f"issues.{code}", Target("stream", sid) if sid else Target("thermo"), params)


def _notes(th: Salts, states: dict[str, Any]) -> list[Issue]:
    """What the user should know about the data behind the streams, each once."""
    issues: list[Issue] = []
    solutions = {sid: th.solution(th.liquid(s), s.T, precipitate=False) for sid, s in states.items() if s.F > 0 and s.VF < 1}
    missing, fixed, gone, carbamate = {}, {}, {}, False
    for sid, s in solutions.items():
        present = {n for n, m in zip(s.names, s.molality) if m > 1e-2}
        missing |= {f"{c} – {a}": 0 for c, a in s.model.missing if c in present and a in present}
        if abs(s.T - T0) > 10:
            fixed |= {f"{c} – {a}": 0 for c, a in s.model.only_25 if c in present and a in present}
        for k in th.crystalline:
            limits = [SOLIDS[n][4] for n in th.parts[k].crystals]
            if states[sid].zs[k] > 1e-4 and not any(low <= s.T - T0 + 25 <= high for low, high in limits):
                gone[f"{th.parts[k].name} ({min(low for low, _ in limits)}–{max(high for _, high in limits)} °C)"] = 0
        # Gases that are not in the list cannot leave.
        over = {n: p for n, p in partial_pressures(s).items() if n not in ("H2O", *th.gases)}
        if over and sum(over.values()) > (0.01 if states[sid].VF else 1.0) * states[sid].P - (0.0 if states[sid].VF else salt_gas.total_pressure(s, tuple(th.gases))):
            name = max(over, key=over.__getitem__)
            part = next(p for p in COMPONENTS.values() if p.formula == name)
            issues.append(_warn("brine_gas_escapes", sid=sid, target=sid, component=f"{part.name} ({part.formula})", pressure=round(over[name] / 1e5, 2)))
        carbamate |= all(s.molality[s.names.index(n)] > 0.1 for n in ("NH3", "HCO3-") if n in s.names) and {"NH3", "HCO3-"} <= set(s.names)
    issues += [_warn("brine_gas_ideal", sid=sid, target=sid, pressure=round(s.P / 1e5, 1)) for sid, s in states.items() if s.F > 0 and s.VF and s.P > salt_gas.HIGH_PRESSURE]
    if carbamate:
        issues.append(_warn("brine_carbamate"))
    if missing:
        issues.append(_warn("electrolyte_pair_missing", pairs=", ".join(missing)))
    if fixed:
        issues.append(_warn("electrolyte_only_25", pairs=", ".join(fixed)))
    if gone:
        issues.append(_warn("brine_crystal_range", components=", ".join(gone)))
    strong = max((float(s.molality.max()) for s in solutions.values()), default=0.0)
    if strong > 12:
        issues.append(_warn("electrolyte_concentrated", Severity.INFO, value=round(strong, 1)))
    dry = lambda part: {i: n for i, n in masters(part.ions).items() if i != "H2O"}
    known = [dry(p) for p in COMPONENTS.values() if p.crystals]
    unknown = [th.parts[k].name for k in th.salts if th.parts[k].formula not in _LIQUID and dry(th.parts[k]) not in known]
    if unknown:
        issues.append(_warn("brine_no_crystals", Severity.INFO, components=", ".join(unknown)))
    rough = [p.name for k, p in enumerate(th.parts) if p.estimated and any(th.held(s).get(k, 0.0) > 0 for s in states.values())]
    if rough:
        issues.append(_warn("brine_heat_estimated", Severity.INFO, components=", ".join(rough)))
    return issues


def solve_block(block, th, states, solve, issues) -> Issue | None:
    """Use the full Pitzer recycle iteration for a complete block."""
    from .reference import _empty

    if not block.is_loop:
        solve(block.units[0])
        return None
    volatile = [th.water, *th.gases.values()]

    def row(state: Any) -> list[float]:
        held, gas = th.held(state), th.gas(state)
        liquid = th.liquid(state) if state.F > 0 else [0.0] * len(th.ids)
        return [*liquid, *(held.get(k, 0.0) for k in th.crystalline), *(gas.get(k, 0.0) for k in volatile), state.T, state.P]

    def back(v: list[float]) -> Any:
        n, m = len(th.ids), len(th.ids) + len(th.crystalline)
        if min(v) < 0 or not v[th.water] > 0 and any(v[k] > 0 for k in range(m)):
            raise ValueError("overshot")
        return th.laden(v[:n] if v[th.water] > 0 else None, dict(zip(th.crystalline, v[n:m])), v[-2], v[-1], dict(zip(volatile, v[m:-2])))

    states.update({sid: _empty(T0, 101325.0) for sid in block.tears})
    accelerator, width = Accelerator(method="wegstein"), len(th.ids) + len(th.crystalline) + len(volatile) + 2
    log = LoopLog(block.tears, "wegstein", _TOLERANCE, _PASSES)
    recycle(log)
    th.in_loop = True
    for count in range(1, _PASSES + 1):
        log.passes = count
        x = [v for sid in block.tears for v in row(states[sid])]
        for uid in block.units:
            solve(uid)
        g = [v for sid in block.tears for v in row(states[sid])]
        scale = [s for k in range(0, len(g), width) for s in [max(sum(g[k:k + width - 2]), 1e-9)] * (width - 2) + g[k + width - 2:k + width]]
        residual = max(abs(a - b) / s for a, b, s in zip(x, g, scale))
        log.rows.append((residual,))
        log.row_passes.append(count)
        if residual <= _TOLERANCE:
            th.in_loop = False
            for uid in block.units:
                solve(uid)
            issues.append(Issue(Severity.INFO, "recycle_converged", "issues.recycle_converged", Target("stream", block.tears[0]),
                                {"streams": block.tears, "iterations": count, "method": "wegstein", "passes": count}))
            log.reason = "converged"
            break
        try:
            new = accelerator.next(x, g)
            states.update({sid: back(new[k * width:(k + 1) * width]) for k, sid in enumerate(block.tears)})
        except (ValueError, ArithmeticError):
            pass  # the plain pass stands
    else:
        log.reason = "limit"
        return Issue(Severity.ERROR, "recycle_not_converged", "issues.recycle_not_converged", Target("stream", block.tears[0]),
                          {"target": block.tears[0], "streams": block.tears, "iterations": _PASSES, "residual": float(f"{residual:.3g}")})
    return None


def calculate(fs: Any, ins: Any, outs: Any, inlet_details: dict[str, Any] | None = None) -> tuple[dict[str, Any], list[Issue]]:
    """Unit after unit; loops by repeated passes (Wegstein). No results if an error is among the issues."""
    uid = None
    issues: list[Issue] = []
    try:
        th = Salts(fs)
        states: dict[str, Any] = {}
        units: dict[str, Any] = {}

        def solve(unit_id: str) -> None:
            nonlocal uid
            uid = unit_id
            inlets = {port: states[sid] for port, sid in ins.get(uid, {}).items()}
            found, units[uid] = solve_unit(fs.unit(uid), inlets, outs.get(uid, {}), fs, th)
            states.update({outs[uid][port]: state for port, state in found.items()})

        for block in solve_plan([u.id for u in fs.units], [Edge(s.id, s.from_.unit, s.to.unit) for s in fs.streams]):
            if problem := solve_block(block, th, states, solve, issues):
                return {}, [problem]
        uid = None
        if inlet_details is not None:
            for sid, state in states.items():
                if state.F > 0:
                    inlet_details[sid] = {
                        "molar_enthalpy": q(state.H, "J/mol"),
                        "gas": {th.ids[k]: n for k, n in th.gas(state).items()},
                    }
        balance = _balance(fs, th, states, units)
        return {"converged": True, "engine": "reference", "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"), "balance": balance, "units": {k: v for k, v in units.items() if v},
                "streams": {sid: th.properties(state) for sid, state in states.items()}}, issues + _notes(th, states) + balance_issues(balance)
    except (ValueError, ArithmeticError, KeyError) as exc:
        return {}, [_failure(uid, exc)]
