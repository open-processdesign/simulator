"""Acid gases in aqueous amines and in water with ammonia (T352, T353). SI units; amounts per volume of solution in mol/L, as the sources have them.

`amine_sweetening`  species, pressures over the rich and the lean solution, smallest circulation of an equilibrium absorber.
`sour_water`        species, pH and partial pressures of ammonia, carbon dioxide and hydrogen sulfide over water.

Both solve the same balances: amine or ammonia, carbon dioxide, hydrogen sulfide and charge, with the equilibria

    CO2 + H2O = HCO3- + H+     HCO3- = CO3-- + H+     H2S = HS- + H+     H2O = H+ + OH-
    BH+ = B + H+               B + HCO3- = BCOO- + H2O (carbamate; not for MDEA)

HS- = S-- + H+ is left out: its constant is below 1e-12, so S-- stays under 0.1 % of the sulfide up to pH 9.5.

Amines: R. L. Kent and B. Eisenberg, Hydrocarbon Processing 55 (1976) 87. Concentrations stand for activities; the two amine constants were fitted to
measured pressures, the others come from the literature. Coefficients as tabulated (T in degrees Rankine) in a dissertation of the Universidade Federal de
São Carlos, https://repositorio.ufscar.br/bitstreams/cba51d31-8531-48bf-8493-5bd44a45ee16/download, table 4, and compared with table 3 of the review below
and with those in Ind. Eng. Chem. Res. 41 (2002) 1658, table 1. MDEA was not in the paper and has no carbamate. Its constant was fitted here in the way of
Kent and Eisenberg, ln K = A + B/T, to five pressures of CO2 that Jou, Mather and Otto measured at 25 to 120 °C (`MDEA_POINTS`), as quoted in table 4 of
https://sid.ir/fileserver/je/84320105312.pdf. It was not compared with measurements of hydrogen sulfide.
Review: H. Suleman et al., J. Environ. Chem. Eng. 9 (2021) 104713.

Sour water: G. M. Wilson, "A new correlation of NH3, CO2 and H2S volatility data from aqueous sour water systems", EPA-600/2-80-067 (1980), the SWEQ
model; United States government report. 20 to 140 °C, up to 50 psia, 1 ppm to about 30 % by weight. Amounts are per kg of solution there.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from scipy.optimize import brentq

from .core import Problem, answer, choice, known, note, number, q, warning

MMHG = 133.322368
PSI = 6894.757293168
R = 8.314462618
MW_WATER, MW_CO2, MW_H2S, MW_NH3 = 0.01801528, 0.0440095, 0.0340809, 0.01703052


def _series(T: float, *k: float) -> float:
    """exp(A + B/t + C/t² + D/t³ + E/t⁴) with t in degrees Rankine."""
    t = 1.8 * T
    return math.exp(sum(c / t**i for i, c in enumerate(k)))


@dataclass
class Constants:
    first: float  # CO2 to HCO3-
    second: float  # HCO3- to CO3--
    sulfide: float  # H2S to HS-
    water: float
    base: float  # BH+ to B
    carbamate: float  # [BCOO-]/([B][HCO3-]); 0 if there is none


@dataclass
class State:
    h: float
    free: float  # base
    co2: float
    h2s: float
    bicarbonate: float
    carbonate: float
    bisulfide: float
    carbamate: float
    protonated: float
    hydroxide: float

    @property
    def pH(self) -> float:
        return -math.log10(self.h)

    @property
    def ionic_strength(self) -> float:
        return 0.5 * (self.h + self.hydroxide + self.protonated + self.bicarbonate + 4 * self.carbonate + self.bisulfide + self.carbamate)

    @property
    def carbon(self) -> float:
        return self.co2 + self.bicarbonate + self.carbonate + self.carbamate

    @property
    def sulfur(self) -> float:
        return self.h2s + self.bisulfide

    @property
    def nitrogen(self) -> float:
        return self.free + self.protonated + self.carbamate

    def charge(self, strong: float = 0.0) -> float:
        return strong + self.h + self.protonated - self.hydroxide - self.bicarbonate - 2 * self.carbonate - self.bisulfide - self.carbamate


def _state(k: Constants, h: float, base: float, bicarbonate: float, sulfur: float | None, h2s: float = 0.0) -> State:
    free = base / (1 + h / k.base + k.carbamate * bicarbonate)
    if sulfur is not None:
        h2s = sulfur / (1 + k.sulfide / h)
    return State(h, free, bicarbonate * h / k.first, h2s, bicarbonate, k.second * bicarbonate / h, h2s * k.sulfide / h, k.carbamate * free * bicarbonate, free * h / k.base, k.water / h)


def dissolve(k: Constants, base: float, carbon: float, sulfur: float, strong: float = 0.0) -> State:
    """Species of given total amounts; `strong` is the charge of a strong base such as caustic."""

    def at(ph: float) -> State:
        h = 10.0**-ph
        if carbon <= 0:
            return _state(k, h, base, 0.0, sulfur)
        return _state(k, h, base, brentq(lambda b: _state(k, h, base, b, sulfur).carbon - carbon, 0.0, carbon, xtol=1e-18, rtol=1e-14, maxiter=300), sulfur)

    return at(_ph(lambda ph: at(ph).charge(strong)))


def absorb(k: Constants, base: float, co2: float, h2s: float) -> State:
    """Species of a solution in equilibrium with given molecular CO2 and H2S."""

    def at(ph: float) -> State:
        h = 10.0**-ph
        return _state(k, h, base, co2 * k.first / h, None, h2s)

    return at(_ph(lambda ph: at(ph).charge()))


def _ph(charge: Callable[[float], float]) -> float:
    if charge(0.0) <= 0 or charge(15.0) >= 0:
        raise Problem("calculation_failed", detail="charge balance")
    return float(brentq(charge, 0.0, 15.0, xtol=1e-13, rtol=1e-14, maxiter=300))


# ---- T352
#: K, mol MDEA per L, mol CO2 per mol MDEA, Pa: the measurements behind the constant of MDEA.
MDEA_POINTS = ((298.15, 4.28, 0.318, 5.3e3), (313.15, 4.28, 0.285, 13.3e3), (343.15, 2.0, 0.369, 40.9e3), (373.15, 2.0, 0.502, 373e3), (393.15, 2.0, 0.336, 493e3))
AMINES: dict[str, tuple[float, Callable[[float], float], Callable[[float], float]]] = {  # kg/mol, dissociation of BH+, hydrolysis of the carbamate
    "mea": (0.0610831, lambda T: _series(T, -3.3636, -1.0532e4), lambda T: _series(T, 6.69425, -0.55635e4)),
    "dea": (0.1051364, lambda T: _series(T, -2.551, -1.0174e4), lambda T: _series(T, 4.8255, -0.33926e4)),
    "mdea": (0.1191628, lambda T: math.exp(-5.6531177 - 4398.5524 / T), lambda T: math.inf),
}
AMINE_T = (298.15, 413.15)  # K, stated for the constants of MEA


def amine_constants(amine: str, T: float) -> tuple[Constants, float, float]:
    """Equilibrium constants (mol/L) and Henry's constants of CO2 and H2S in Pa/(mol/L)."""
    _, base, hydrolysis = AMINES[amine]
    k = Constants(first=_series(T, -241.818, 53.6855e4, -4.8123e8, 1.94e11, -2.96445e13), second=_series(T, -294.74, 65.5893e4, -5.9667e8, 2.4249e11, -3.7192e13),
                  sulfide=_series(T, -304.689, 69.6979e4, -6.31007e8, 2.5551e11, -3.91757e13), water=_series(T, 39.5554, -17.7822e4, 1.843e8, -0.8541e11, 1.4292e13),
                  base=base(T), carbamate=1 / hydrolysis(T))
    return k, _series(T, 22.2819, -2.48951e4, 0.223996e8, -0.090918e11, 0.12601e13) * MMHG, _series(T, 104.518, -24.6254e4, 2.39029e8, -1.01898e11, 1.59734e13) * MMHG


def pressures(amine: str, T: float, strength: float, co2: float, h2s: float) -> tuple[float, float, State]:
    """Partial pressures (Pa) of CO2 and H2S over an amine of `strength` mol/L with loadings in mol per mol of amine."""
    k, over_co2, over_h2s = amine_constants(amine, T)
    s = dissolve(k, strength, co2 * strength, h2s * strength)
    return s.co2 * over_co2, s.h2s * over_h2s, s


def loadings(amine: str, T: float, strength: float, co2: float, h2s: float) -> tuple[float, float, State]:
    """Loadings in equilibrium with partial pressures in Pa."""
    k, over_co2, over_h2s = amine_constants(amine, T)
    s = absorb(k, strength, co2 / over_co2, h2s / over_h2s)
    return s.carbon / strength, s.sulfur / strength, s


def heat_of_absorption(amine: str, T: float, strength: float, co2: float, h2s: float) -> tuple[float, float]:
    """Heat released per mol of CO2 and of H2S at constant loading, from the slope of ln p with 1/T (J/mol)."""
    warm, cold = (pressures(amine, T + d, strength, co2, h2s) for d in (0.5, -0.5))
    step = 1 / (T + 0.5) - 1 / (T - 0.5)
    return tuple(-R * math.log(a / b) / step if a > 0 and b > 0 else 0.0 for a, b in zip(warm[:2], cold[:2]))


SPECIES = ("free", "protonated", "carbamate", "co2", "bicarbonate", "carbonate", "h2s", "bisulfide")


def amine_sweetening(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    known(request, ("amine", "amine_fraction", "solution_density", "gas_flow", "pressure", "co2_fraction", "h2s_fraction", "co2_target", "h2s_target",
                    "lean_co2", "lean_h2s", "top_temperature", "bottom_temperature", "approach"))
    amine = choice(request, "amine", AMINES, "mea")
    mass_fraction = number(request, "amine_fraction", high=0.6)
    density = number(request, "solution_density", 1010.0, low=800.0, high=1300.0)
    P = number(request, "pressure")
    gas = number(request, "gas_flow")
    y = {g: number(request, f"{g}_fraction", 0.0, high=0.5, closed=True) for g in ("co2", "h2s")}
    target = {g: number(request, f"{g}_target", 0.0, high=0.5, closed=True) for g in ("co2", "h2s")}
    lean = {g: number(request, f"lean_{g}", 0.0, high=1.0, closed=True) for g in ("co2", "h2s")}
    top, bottom = (number(request, f"{end}_temperature", low=AMINE_T[0], high=AMINE_T[1], closed=True) for end in ("top", "bottom"))
    approach = number(request, "approach", 0.8, high=1.0)
    if y["co2"] + y["h2s"] <= 0:
        raise Problem("missing_spec", spec="co2_fraction")
    for g in y:
        if target[g] > y[g]:
            raise Problem("out_of_range", spec=f"{g}_target", min=0, max=y[g])
    molar_mass = AMINES[amine][0]
    strength = mass_fraction * density / molar_mass / 1000  # mol/L
    # Treated gas: the acid gases leave with the target amounts, everything else passes.
    inert = gas * (1 - y["co2"] - y["h2s"])
    treated = inert / (1 - target["co2"] - target["h2s"])
    removed = {g: gas * y[g] - treated * target[g] for g in y}
    if min(removed.values()) < 0 or sum(removed.values()) <= 0:
        raise Problem("out_of_range", spec="co2_target", min=0, max=y["co2"])
    feed = {g: y[g] * P for g in y}

    def rich(amine_flow: float) -> dict[str, float]:
        return {g: lean[g] + removed[g] / amine_flow for g in y}

    def closeness(amine_flow: float) -> float:
        """Largest ratio of the pressure over the rich solution to that in the feed gas."""
        r = rich(amine_flow)
        over = dict(zip(("co2", "h2s"), pressures(amine, bottom, strength, r["co2"], r["h2s"])[:2]))
        return max(over[g] / feed[g] for g in y if feed[g] > 0)

    high = sum(removed.values()) * 1e4
    if closeness(high) >= approach:
        raise Problem("amine_lean_too_rich")
    low = high
    while closeness(low) < approach:
        low /= 2.0
        if sum(rich(low).values()) > 5.0:  # beyond every measured solution
            raise Problem("calculation_failed", detail="solution flow")
    flow = math.exp(float(brentq(lambda ln: math.log(closeness(math.exp(ln)) / approach), math.log(low), math.log(2 * low), xtol=1e-11)))
    loaded = rich(flow)
    p_co2, p_h2s, s = pressures(amine, bottom, strength, loaded["co2"], loaded["h2s"])
    l_co2, l_h2s, at_top = pressures(amine, top, strength, lean["co2"], lean["h2s"])
    issues = [note("amine_equilibrium_only")]
    if amine == "mdea":
        issues.append(warning("amine_mdea_uncertain"))
    if loaded["co2"] + loaded["h2s"] > 1.0:
        issues.append(warning("amine_physical_loading", value=round(loaded["co2"] + loaded["h2s"], 2)))
    if P > 1.0e6:
        issues.append(warning("amine_high_pressure"))
    for g, over in (("co2", l_co2), ("h2s", l_h2s)):
        if y[g] > 0 and over > target[g] * P:
            issues.append(warning("amine_target_unreachable", gas="CO₂" if g == "co2" else "H₂S", fraction=float(f"{over / P:.3g}")))
    solution = flow * molar_mass / mass_fraction
    values = {"circulation": q(solution, "kg/s"), "circulation_volume": q(solution / density, "m3/s"), "amine_flow": q(flow, "mol/s"), "amine_strength": q(strength * 1000, "mol/m3"),
              "rich_co2": q(loaded["co2"], "1"), "rich_h2s": q(loaded["h2s"], "1"), "removed_co2": q(removed["co2"], "mol/s"), "removed_h2s": q(removed["h2s"], "mol/s"),
              "rich_co2_pressure": q(p_co2, "Pa"), "rich_h2s_pressure": q(p_h2s, "Pa"), "least_co2": q(l_co2 / P, "1"), "least_h2s": q(l_h2s / P, "1"),
              "treated_flow": q(treated, "mol/s"), "rich_ph": q(s.pH, "1"), "lean_ph": q(at_top.pH, "1")}
    heats = heat_of_absorption(amine, bottom, strength, loaded["co2"], loaded["h2s"])
    values |= {f"heat_{g}": q(h, "J/mol") for g, h in zip(("co2", "h2s"), heats) if h > 0}
    curve = [10 ** (1 + 5 * i / 40) for i in range(41)]  # 10 Pa to 1 MPa
    columns = {"partial_pressure": {"unit": "Pa", "values": curve},
               "co2_loading": {"unit": "1", "values": [loadings(amine, bottom, strength, p, 0.0)[0] for p in curve]},
               "h2s_loading": {"unit": "1", "values": [loadings(amine, bottom, strength, 0.0, p)[1] for p in curve]}}
    rows = [[f"{name}", getattr(at_top, name) * 1000, getattr(s, name) * 1000] for name in SPECIES if not (amine == "mdea" and name == "carbamate")]
    return answer(values, issues, columns=columns, tables={"species": {"columns": [{"key": "species_name", "unit": "option"}, {"key": "lean_solution", "unit": "mol/m3"}, {"key": "rich_solution", "unit": "mol/m3"}], "rows": rows}})


# ---- T353
SOUR_T = (293.15, 413.15)
SOUR_P = 50 * PSI


@dataclass
class Sour:
    species: State
    pressure: dict[str, float]  # Pa


def sour_state(T: float, nh3: float, co2: float, h2s: float, caustic: float = 0.0, ph: float | None = None) -> Sour:
    """SWEQ for mol per kg of solution; with `ph` the caustic follows from the pH instead."""
    t = 1.8 * T
    first, sulfide = (_series(T, *row) for row in ((-241.79, 536256.0, -4.8123e8, 1.94e11, -2.96445e13), (-293.88, 683858.0, -6.27125e8, 2.5551e11, -3.91757e13)))
    k = Constants(first=first, second=_series(T, -295.6, 655893.0, -5.9667e8, 2.4249e11, -3.7192e13), sulfide=sulfide * math.exp(0.427 * co2),
                  water=_series(T, 39.5554, -177822.0, 1.843e8, -0.8541e11, 1.4292e13), base=1 / _series(T, 1.587, 11160.0), carbamate=_series(T, -5.40, 3465.0))
    slope = -1.32 + 1558.8 / t
    strength = 0.5
    for _ in range(200):
        k.first = first * math.exp(-0.278 * h2s + slope * strength**0.4)
        if ph is None:
            s = dissolve(k, nh3, co2, h2s, caustic)
        else:
            h = 10.0**-ph
            b = brentq(lambda x: _state(k, h, nh3, x, h2s).carbon - co2, 0.0, co2, xtol=1e-18, rtol=1e-14) if co2 > 0 else 0.0
            s = _state(k, h, nh3, b, h2s)
        # A strong base adds its own ion; the charge that is missing is that ion.
        now = s.ionic_strength + 0.5 * abs(s.charge())
        if abs(now - strength) < 1e-11 * (1 + now):
            break
        strength = now
    else:
        raise Problem("calculation_failed", detail="ionic strength")
    over = {"nh3": math.exp(178.339 - 15517.91 / t - 25.6767 * math.log(t) + 0.01966 * t + (131.4 / t - 0.1682) * s.free + 0.06 * (2 * co2 + h2s)),
            "co2": _series(T, 18.33, -24895.1, 0.223996e8, -0.090918e11, 0.12601e13),
            "h2s": _series(T, 100.684, -246254.0, 2.39029e8, -1.01898e11, 1.59734e13) * math.exp(-0.05 * s.free + (0.965 - 486.0 / t) * co2)}
    water = 1 - nh3 * MW_NH3 - co2 * MW_CO2 - h2s * MW_H2S - caustic * 0.0399971
    x_water = water / MW_WATER / (water / MW_WATER + nh3 + co2 + h2s + caustic)
    return Sour(s, {"nh3": over["nh3"] * s.free * PSI, "co2": over["co2"] * s.co2 * PSI, "h2s": over["h2s"] * s.h2s * PSI,
                    "water": math.exp(14.466 - 6996.6 / (t - 77.67)) * x_water * PSI})


def sour_water(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    known(request, ("given", "temperature", "pressure", "nh3_fraction", "co2_fraction", "h2s_fraction", "caustic_fraction"))
    masses = {"nh3": MW_NH3, "co2": MW_CO2, "h2s": MW_H2S, "caustic": 0.0399971}
    w = {g: number(request, f"{g}_fraction", 0.0, high=0.3, closed=True) for g in masses}
    if sum(w.values()) > 0.3:
        raise Problem("out_of_range", spec="nh3_fraction", min=0, max=0.3)
    m = {g: w[g] / masses[g] for g in masses}

    def at(T: float) -> Sour:
        return sour_state(T, m["nh3"], m["co2"], m["h2s"], m["caustic"])

    if choice(request, "given", ("temperature", "pressure"), "temperature") == "temperature":
        T = number(request, "temperature", low=SOUR_T[0], high=SOUR_T[1], closed=True)
    else:
        P = number(request, "pressure")

        def excess(t: float) -> float:
            return math.log(sum(at(t).pressure.values()) / P)

        if excess(SOUR_T[0]) > 0 or excess(SOUR_T[1]) < 0:
            raise Problem("sour_no_boiling", low=round(sum(at(SOUR_T[0]).pressure.values()) / 1e5, 4), high=round(sum(at(SOUR_T[1]).pressure.values()) / 1e5, 3))
        T = float(brentq(excess, *SOUR_T, xtol=1e-9))
    found = at(T)
    s, p = found.species, found.pressure
    total = sum(p.values())
    x = {"water": (1 - sum(w.values())) / MW_WATER, **m}
    amount = sum(x.values())
    issues = []
    if total > SOUR_P:
        issues.append(warning("sour_high_pressure", value=round(total / 1e5, 2)))
    if m["co2"] + m["h2s"] > m["nh3"] + m["caustic"] and m["nh3"] > 0:
        issues.append(warning("sour_more_acid"))
    if m["nh3"] and m["co2"] and T < 333.15:
        issues.append(note("sour_salts"))
    values = {"total_pressure": q(total, "Pa"), "boiling_temperature": q(T, "K"), "ph": q(s.pH, "1"), "ionic_strength": q(s.ionic_strength + 0.5 * m["caustic"], "mol/kg"),
              "free_ammonia": q(s.free / m["nh3"] if m["nh3"] else 0.0, "1"), "free_co2": q(s.co2 / m["co2"] if m["co2"] else 0.0, "1"), "free_h2s": q(s.h2s / m["h2s"] if m["h2s"] else 0.0, "1")}
    rows = [[g, x[g] / amount, p[g], p[g] / total, p[g] / total / (x[g] / amount)] for g in ("water", "nh3", "co2", "h2s") if x[g] > 0]
    grid = [SOUR_T[0] + (SOUR_T[1] - SOUR_T[0]) * i / 30 for i in range(31)]
    line = [at(t) for t in grid]
    columns = {"temperature": {"unit": "K", "values": grid}, **{f"{g}_pressure": {"unit": "Pa", "values": [z.pressure[g] for z in line]} for g in ("nh3", "co2", "h2s", "water")},
               "ph_line": {"unit": "1", "values": [z.species.pH for z in line]}}
    species = [[name, getattr(s, name)] for name in SPECIES]
    return answer(values, issues, columns=columns, tables={
        "volatility": {"columns": [{"key": "gas", "unit": "option"}, {"key": "liquid_fraction", "unit": "free"}, {"key": "partial_pressure", "unit": "Pa"}, {"key": "vapour_fraction", "unit": "free"}, {"key": "k_value", "unit": "free"}], "rows": rows},
        "species": {"columns": [{"key": "species_name", "unit": "option"}, {"key": "in_solution", "unit": "free"}], "rows": species}})
