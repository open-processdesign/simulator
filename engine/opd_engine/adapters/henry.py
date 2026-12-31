"""Henry's law constants of dissolved gases (T147, T183): ln(H_ij / Pa) = a + b/T + c ln T + d T.

H_ij is the ratio of the partial pressure of solute i to its mole fraction in solvent j at infinite
dilution. In water, in this order:

1. The equations of IAPWS for 14 gases (`data/henry_iapws.py`, T1346): evaluated from the freezing point to above 200 °C.
2. ChemSep's correlations (shipped with `thermo`), because they cover the widest temperature range.
   Some are wrong by orders of magnitude (N2, H2, Ne, isoprene), so an entry counts only if it
   agrees with 3. at 298.15 K.
3. Sander's compilation of 2023 (`data/henry_water.py`). It rests on data for most substances; its
   predictions (QSPR) are marked as estimates. It has one slope at 25 °C and no curvature.

In other solvents the constants measured in the NIST ThermoML archive and, for a few pairs, evaluated by IUPAC come first
(`data/henry_solvents.py`, T368, T616; they also replace predictions in water). Else the constant is an estimate: H = φ_i^∞ P of the
saturated liquid solvent with Peng–Robinson and the k_ij of `cubic_kij`. It exists where a k_ij exists.
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import NamedTuple

from chemicals import Pc, Tc, omega
from thermo import PR, PRMIX
from thermo.interaction_parameters import IPDB

from ..data import henry_solvents
from ..data.henry_iapws import IAPWS
from ..data.henry_water import HENRY
from .cubic_kij import kij

NAMES = ("henry_a", "henry_b", "henry_c", "henry_d")
_WATER = "7732-18-5"
_T0 = 298.15
_AGREEMENT = 1.5  # factor
_WATER_CONCENTRATION = 997.05 / 0.01801528  # mol/m³ at 298.15 K
_PREDICTED = "QE"  # types of value in Sander's compilation
_TEMPERATURES = (278.15, 298.15, 323.15, 348.15, 373.15)  # K, for the fit of an estimate


class Henry(NamedTuple):
    coefficients: tuple[float, float, float, float]
    source: str  # "database" or "estimated"
    reference: str


def _ln(coefficients: tuple[float, float, float, float], T: float) -> float:
    a, b, c, d = coefficients
    return a + b / T + c * math.log(T) + d * T


def sander_in_water(cas: str | None) -> Henry | None:
    """Sander's correlation itself, before the engine's source selection."""
    if cas not in HENRY:
        return None
    solubility, slope, kind = HENRY[cas]
    # H = c_water / H^cp and H^cp = H^cp(T0) exp(slope (1/T - 1/T0)).
    return Henry((math.log(_WATER_CONCENTRATION / solubility) + slope / _T0, -slope, 0.0, 0.0),
                 "estimated" if kind in _PREDICTED else "database", "Sander 2023")


def _in_water(cas: str) -> Henry | None:
    if cas in IAPWS:
        return Henry(IAPWS[cas], "database", "IAPWS G7-04")
    sander = sander_in_water(cas)
    entry = IPDB.tables["ChemSep Henry"].get(f"{cas} {_WATER}")
    if entry:
        chemsep = Henry((entry["A"], entry["B"], entry["C"], entry["D"]), "database", "ChemSep")
        if sander is None or abs(_ln(chemsep.coefficients, _T0) - _ln(sander.coefficients, _T0)) <= math.log(_AGREEMENT):
            return chemsep
    return sander


@lru_cache(maxsize=1)
def _measured_rows() -> dict[str, str]:
    return {head: rest for line in henry_solvents.ROWS.splitlines() for head, _, rest in [line.partition("|")]}


def _measured(cas_i: str, cas_j: str) -> Henry | None:
    row = _measured_rows().get(f"{cas_i} {cas_j}")
    if row is None:
        return None
    numbers, dois = row.split("|")
    a, b, c, _, low, high, _ = numbers.split()
    span = f"{low} K" if low == high else f"{low}–{high} K"
    names = [n for n in dois.split() if not n.startswith("IUPAC")]
    volumes = [n.removeprefix("IUPAC-") for n in dois.split() if n.startswith("IUPAC")]
    more = f" + {len(names) - 2}" if len(names) > 2 else ""
    sources = [f"IUPAC Solubility Data Series {v}" for v in volumes] + ["NIST ThermoML"] * bool(names)
    reference = f"{' and '.join(sources)}, {span}" + (f", doi {', '.join(names[:2])}{more}" if names else "")
    return Henry((float(a), float(b.rstrip("*")), float(c), 0.0), "database", reference)


def _by_equation_of_state(cas_i: str, cas_j: str) -> Henry | None:
    interaction = kij("PR", cas_i, cas_j)
    if interaction is None:
        return None
    tcs, pcs, omegas = ([float(f(c)) for c in (cas_i, cas_j)] for f in (Tc, Pc, omega))
    k = interaction.value
    points = []
    for T in _TEMPERATURES:
        if T > 0.85 * tcs[1]:  # near its critical point the solvent is no dense liquid
            break
        P = PR(T=T, P=1e5, Tc=tcs[1], Pc=pcs[1], omega=omegas[1]).Psat(T)
        mixture = PRMIX(T=T, P=P * 1.0001, zs=[0.0, 1.0], Tcs=tcs, Pcs=pcs, omegas=omegas, kijs=[[0.0, k], [k, 0.0]])
        if not hasattr(mixture, "lnphis_l"):
            continue
        points.append((1 / T, float(mixture.lnphis_l[0]) + math.log(P)))
    if len(points) < 2:
        return None
    mean_x, mean_y = (sum(v) / len(points) for v in zip(*points))
    b = sum((x - mean_x) * (y - mean_y) for x, y in points) / sum((x - mean_x) ** 2 for x, _ in points)
    return Henry((mean_y - b * mean_x, b, 0.0, 0.0), "estimated", f"Peng–Robinson, k_ij {interaction.reference}")


@lru_cache(maxsize=4096)
def henry(cas_i: str | None, cas_j: str | None) -> Henry | None:
    """Constants of solute i in solvent j, or None."""
    if not cas_i or not cas_j:
        return None
    if cas_j != _WATER:
        return _measured(cas_i, cas_j) or _by_equation_of_state(cas_i, cas_j)
    found = _in_water(cas_i)
    return found if found and found.source == "database" else _measured(cas_i, cas_j) or found
