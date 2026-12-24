"""Build `opd_engine/data/correlation_methods.py`: checked choices of property correlations (T186).

`chemicals`/`thermo` hold several correlations per component and property and take the first of a
fixed list. This script checks that choice for every component of the search index.

Vapour pressure: it must be 1 atm at the normal boiling point.
- A correlation of data that is more than 5 % off there is replaced by the data that come closest,
  if those are within 5 %. If two sets of data agree with each other, the boiling point is taken
  as the wrong one and nothing changes.
- Without such data, or with an estimate from the acentric factor, the table holds an acentric
  factor for the Ambrose–Walton equation that makes it pass through the boiling point. Against
  data this lowers the median error at 0.95 Tb from 2.2 % to 0.8 % and at 0.75 Tb from 7.5 % to 6.6 %.

- Data that end below the boiling point and reach it with an error of more than 5 % when extrapolated
  are joined with the boiling and the critical point by one equation, ln P = A + B/T + C ln T + D T⁶
  (DIPPR 101). It is used if it stays within 5 % of the data and of the boiling point.

Gas and liquid heat capacity, liquid volume, viscosity and conductivity of the gas: for compounds
of carbon and hydrogen, data that differ from three estimates by more than a factor of 1.6 are
replaced by other data nearer to them, else by the estimate.

Run from the repository root:  python engine/scripts/build_correlation_methods.py
"""

from __future__ import annotations

import json
import math
import warnings
from collections import defaultdict
from pathlib import Path
from statistics import median

import numpy as np
from chemicals.elements import simple_formula_parser
from chemicals.vapor_pressure import Ambrose_Walton
from scipy.optimize import brentq
from thermo import ChemicalConstantsPackage

import opd_engine.adapters.correlations  # noqa: F401  corrects critical and boiling points of the library

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "engine" / "opd_engine" / "data" / "correlation_methods.py"
ATM = 101325.0
PSAT_DATA = ("HEOS_FIT", "IAPWS_PSAT", "HUBER_LAESECKE_FRIEND_2006", "DIPPR_PERRY_8E", "WAGNER_POLING", "WAGNER_MCGARRY",
             "VDI_PPDS", "ANTOINE_POLING", "ANTOINE_EXTENDED_POLING", "ANTOINE_WEBBOOK", "LANDOLT", "Fit 2023")
# property: (data, estimates to compare with; the first of them replaces wrong data)
CHECKS = {
    "HeatCapacityGases": (("HEOS_FIT", "TRCIG", "WEBBOOK_SHOMATE", "POLING_POLY", "JANAF"), ("JOBACK", "LASTOVKA_SHAW")),
    "HeatCapacityLiquids": (("HEOS_FIT", "ZABRANSKY_SPLINE", "ZABRANSKY_SPLINE_C", "ZABRANSKY_SPLINE_SAT", "ZABRANSKY_QUASIPOLYNOMIAL",
                             "ZABRANSKY_QUASIPOLYNOMIAL_C", "ZABRANSKY_QUASIPOLYNOMIAL_SAT", "VDI_TABULAR"), ("ROWLINSON_POLING", "ROWLINSON_BONDI")),
    "VolumeLiquids": (("HEOS_FIT", "DIPPR_PERRY_8E", "VDI_PPDS", "HTCOSTALDFIT", "RACKETTFIT", "MMSNM0FIT", "Fit 2023"),
                      ("HTCOSTALD", "TOWNSEND_HALES", "MMSNM0")),
    "ViscosityGases": (("REFPROP_FIT", "DIPPR_PERRY_8E", "VDI_PPDS"), ("YOON_THODOS", "LUCAS_GAS", "STIEL_THODOS")),
    "ThermalConductivityGases": (("REFPROP_FIT", "DIPPR_PERRY_8E", "VDI_PPDS", "Fit 2023"), ("DIPPR_9B", "CHUNG", "EUCKEN_MOD")),
}
FACTOR = math.log(1.6)


def value(correlation, T: float, method: str) -> float | None:
    limits = correlation.T_limits.get(method)
    if method not in correlation.all_methods or limits is None or not limits[0] <= T <= limits[1]:
        return None
    try:
        v = correlation.calculate(T, method)
    except Exception:  # noqa: BLE001  a method that fails is no candidate
        return None
    return float(v) if isinstance(v, (int, float)) and v > 0 else None


def joined(correlation, method: str, Tb: float, Tc: float, Pc: float) -> tuple[float, ...] | None:
    """(T_min, T_max, A, B, C, D) of DIPPR 101 through data below Tb, Tb and the critical point."""
    low, high = correlation.T_limits[method]
    T = [low + (high - low) * k / 11 for k in range(12)]
    P = [value(correlation, min(max(t, low), high), method) for t in T]
    if None in P or high <= low:
        return None
    T, P = np.array([*T, Tb, Tc]), np.log([*P, ATM, Pc])
    weights = np.array([1.0] * 12 + [6.0, 2.0])
    columns = np.column_stack([np.ones_like(T), 1 / T, np.log(T), (T / Tc) ** 6])
    a = np.linalg.lstsq(columns * weights[:, None], P * weights, rcond=None)[0]
    line = np.linspace(low, Tc, 60)
    if np.max(abs((columns @ a - P)[:-1])) > 0.05 or np.any(np.diff(np.column_stack(
            [np.ones_like(line), 1 / line, np.log(line), (line / Tc) ** 6]) @ a) <= 0):
        return None
    return (round(low, 2), round(Tc, 2), *(float(f"{v:.9g}") for v in (a[0], a[1], a[2], a[3] / Tc**6)))


def vapour_pressure(constants, correlation) -> str | float | tuple[float, ...] | None:
    """Another method, an acentric factor, an equation, or None to keep the choice of `thermo`."""
    Tb, Tc, Pc = constants.Tbs[0], constants.Tcs[0], constants.Pcs[0]
    error = {m: abs(math.log(v / ATM)) for m in PSAT_DATA if (v := value(correlation, Tb, m))}
    default = correlation.method
    if default in PSAT_DATA:
        if default not in error:
            P = correlation.T_dependent_property(Tb)
            if P and abs(math.log(P / ATM)) <= 0.05 or correlation.T_limits[default][1] > Tb:
                return None
            return joined(correlation, default, Tb, Tc, Pc)
        if error[default] <= 0.05:
            return None
        best = min(error, key=error.__getitem__)
        if error[best] <= 0.05:
            return best
        reference = value(correlation, Tb, default)
        if any(abs(math.log(value(correlation, Tb, m) / reference)) <= 0.05 for m in error if m != default):
            return None
    try:
        return round(brentq(lambda w: math.log(Ambrose_Walton(Tb, Tc, Pc, w) / ATM), -1, 3), 5)
    except ValueError:
        return None


def other(correlation, data, estimates, temperatures) -> str | None:
    default = correlation.method
    if default not in data:
        return None
    limits = correlation.T_limits[default]
    for T in temperatures:
        T = min(max(T, limits[0]), limits[1])
        own, predicted = value(correlation, T, default), [v for m in estimates if (v := value(correlation, T, m))]
        if own is None or not predicted or abs(math.log(own / median(predicted))) <= FACTOR:
            continue
        # Data that agree with the default speak against the estimates.
        others = {m: v for m in data if m != default and (v := value(correlation, T, m))}
        if any(abs(math.log(v / own)) <= 0.2 for v in others.values()):
            continue
        near = {m: abs(math.log(v / median(predicted))) for m, v in others.items()}
        if near and min(near.values()) <= FACTOR:
            return min(near, key=near.__getitem__)
        return estimates[0]
    return None


def main() -> None:
    index = json.loads((ROOT / "web/src/data/components.json").read_text(encoding="utf-8"))["components"]
    omegas, equations, methods = [], [], defaultdict(list)
    for c in sorted(index, key=lambda c: c["cas"]):
        constants, props = ChemicalConstantsPackage.from_IDs([c["cas"]])
        found = vapour_pressure(constants, props.VaporPressures[0])
        if isinstance(found, float):
            omegas.append((c, found))
        elif isinstance(found, tuple):
            equations.append((c, found))
        elif found:
            methods["VaporPressures"].append((c, props.VaporPressures[0].method, found))
        if not {"C", "H"} <= set(simple_formula_parser(c["formula"])):
            continue
        Tb = constants.Tbs[0]
        for name, (data, estimates) in CHECKS.items():
            if name.startswith("HeatCapacity") and {"Br", "I"} & set(simple_formula_parser(c["formula"])):
                continue  # the estimates are poor here: Joback gives twice the measured value for CHBr3
            correlation = getattr(props, name)[0]
            gas = name in ("ViscosityGases", "ThermalConductivityGases")
            if found := other(correlation, data, estimates, (Tb, 1.2 * Tb) if gas else (298.15, Tb)):
                methods[name].append((c, correlation.method, found))
    lines = ['"""Checked choices of property correlations, generated by `engine/scripts/build_correlation_methods.py`;',
             'do not edit."""', "", "# Acentric factor with which the Ambrose-Walton equation passes through the normal boiling point.",
             "AMBROSE_WALTON_OMEGA: dict[str, float] = {"]
    lines += [f'    "{c["cas"]}": {w},  # {c["name"]}' for c, w in omegas]
    lines += ["}", "", "# ln(P/Pa) = A + B/T + C ln T + D T^6: (T_min, T_max, A, B, C, D)", "DIPPR101: dict[str, tuple[float, ...]] = {"]
    lines += [f'    "{c["cas"]}": {e},  # {c["name"]}' for c, e in equations]
    lines += ["}", "", "# Property of `thermo`, CAS number: method that replaces its first choice.", "METHODS: dict[str, dict[str, str]] = {"]
    for name, rows in methods.items():
        lines += [f'    "{name}": {{', *(f'        "{c["cas"]}": "{new}",  # {c["name"]}, not {old}' for c, old, new in rows), "    },"]
    OUT.write_text("\n".join([*lines, "}"]) + "\n", encoding="utf-8")
    print(len(omegas), "acentric factors,", len(equations), "equations;", {k: len(v) for k, v in methods.items()})


if __name__ == "__main__":
    main()
