"""PC-SAFT and CPA as property packages (T188): which parameters a flowsheet uses and where they come from.

The tables are in `data/saft.py`, the equations in `association_eos.py`.

- PC-SAFT needs fitted parameters of every component; a component without them is an error.
- CPA takes the substances that bond with themselves from its table. All others are Soave–Redlich–Kwong
  with their critical constants, and pairs of these use the SRK interaction parameters.
- Pairs without a published value take a k_ij fitted to measurements (`vle_data`, T367).
- For water with a substance that still has no parameter, k_ij follows from Henry's constant at
  25 °C, so its behaviour at high dilution in water is right at that temperature.
- In CPA ethers, ketones, esters, nitriles and the like accept hydrogen bonds of water, with half of its
  bonding energy (modified CR-1 rule of Folas et al., Ind. Eng. Chem. Res. 45 (2006) 1527) and one bonding
  volume for all, chosen on the bubble points of seven such mixtures (tests/test_saft.py).
"""

from __future__ import annotations

import math
import re
from functools import lru_cache
from typing import Any

import numpy as np

from ..data import lkp_pairs, saft as data
from . import cubic_kij, henry, vle_data
from .association_eos import Cpa, HelmholtzPhase, PcSaft

from .bwrs import BWRS
from .gerg_mixture import Gerg
from .lkp import LKP, LkpPhase

PACKAGES = frozenset({"PCSAFT", "CPA"})
HELMHOLTZ_PACKAGES = PACKAGES | {"LKP", "BWRS", "GERG2008", "PSRK"}
# Three-parameter correlations: nothing in them knows of hydrogen bonds.
CORRESPONDING_STATES = {"LKP", "BWRS"}
BONDED = {"7732-18-5", "67-56-1", "64-17-5"}  # water, methanol, ethanol
_WATER = "7732-18-5"
_KEYS = ("m", "sigma", "epsilon", "mu", "donors", "acceptors", "kappa", "energy")
_CPA_KEYS = ("a0", "b", "c1", "Tc", "donors", "acceptors", "dimers", "beta", "energy")
_CPA_SOURCE = "Kontogeorgis et al."
_GAS_CONSTANT = 8.31446261815324
_LARGEST_KIJ = 0.6
_SOLVATION = 0.4  # bonding volume of water with a substance that only accepts hydrogen bonds

Found = tuple[float, str, str]  # value, source ("database" or "estimated"), reference


@lru_cache(maxsize=1)
def _pcsaft_pairs() -> dict[frozenset[str], list[float]]:
    cas = list(data.PCSAFT)
    rows = (line.split() for line in data.PCSAFT_PAIRS.split("\n") if line)
    return {frozenset((cas[int(r[0])], cas[int(r[1])])): [float(x) for x in r[2:]] for r in rows}


@lru_cache(maxsize=1)
def _cpa_pairs() -> dict[frozenset[str], list[float]]:
    rows = (line.split() for line in data.CPA_PAIRS.split("\n") if line)
    return {frozenset(r[:2]): [float(x) for x in r[2:]] for r in rows}


def pcsaft_component(cas: str | None) -> dict[str, float] | None:
    text = data.PCSAFT.get(cas or "")
    return dict(zip(_KEYS, map(float, text.split()[1:]))) if text else None


def cpa_component(cas: str | None, Tc: float, Pc: float, omega: float) -> dict[str, float]:
    text = data.CPA.get(cas or "")
    if text:
        return dict(zip(_CPA_KEYS, map(float, text.split())))
    return {"a0": 0.42748023354034140 * (_GAS_CONSTANT * Tc) ** 2 / Pc, "b": 0.08664034996495772 * _GAS_CONSTANT * Tc / Pc,
            "c1": 0.480 + 1.574 * omega - 0.176 * omega**2, "Tc": Tc, "acceptors": float(cas in data.ACCEPTORS)}


def _cpa_water() -> dict[str, float]:
    return dict(zip(_CPA_KEYS, map(float, data.CPA[_WATER].split())))


def lacks_bonding(cas: str | None) -> bool:
    """True for a substance that bonds with itself according to PC-SAFT but is not in the table of CPA."""
    own = pcsaft_component(cas)
    return cas not in data.CPA and own is not None and own["donors"] > 0 and own["kappa"] * math.expm1(own["energy"] / 298.15) > 1


def _table(package: str) -> dict[frozenset[str], list[float]]:
    return _pcsaft_pairs() if package == "PCSAFT" else _cpa_pairs()


def published_kij(cas_i: str, cas_j: str) -> float | None:
    """k_ij of PC-SAFT by Rehner et al., fitted to vapour–liquid measurements of the pair."""
    row = _pcsaft_pairs().get(frozenset((cas_i, cas_j)))
    return row[0] if row else None


@lru_cache(maxsize=256)
def interaction(package: str, cas_i: str, cas_j: str) -> Found | None:
    """k_ij of a pair, or None where nothing is known (the engine then uses 0)."""
    if package == "LKP":
        return _plocker(cas_i, cas_j)
    measured = vle_data.kij(package, cas_i, cas_j) if package in PACKAGES else None
    return (measured[0], "database", measured[1]) if measured else _without_measurements(package, cas_i, cas_j)


def _without_measurements(package: str, cas_i: str, cas_j: str) -> Found | None:
    if package in CORRESPONDING_STATES or package in ("GERG2008", "PSRK"):
        return None
    row = _table(package).get(frozenset((cas_i, cas_j)))
    if row:
        return row[0], "database", "Rehner et al. 2023" if package == "PCSAFT" else _CPA_SOURCE
    if _WATER in (cas_i, cas_j):
        value = _from_henry(package, cas_j if cas_i == _WATER else cas_i)
        return (value, "estimated", "Henry 25 °C") if value is not None else None
    if package == "CPA" and not {cas_i, cas_j} & (set(data.CPA) - {"124-38-9", "7783-06-4"}):
        found = cubic_kij.kij("SRK", cas_i, cas_j)
        return tuple(found) if found else None
    return None


def _plocker(cas_i: str, cas_j: str) -> Found | None:
    """The published value; for a hydrocarbon that is not in the table the trend of the table with T_c V_c."""
    from chemicals import Pc, Tc, omega, search_chemical

    reference = "Plöcker et al. 1978"
    published = lkp_pairs.PAIRS.get(frozenset((cas_i, cas_j)))
    if published is not None:
        return round(1 - published, 6), "database", reference
    measured = lkp_pairs.MEASURED.get(frozenset((cas_i, cas_j)))
    if measured is not None:
        return round(1 - measured, 6), "database", "doi 10.1016/j.fluid.2004.07.013"
    if cas_j in lkp_pairs.FITS:
        cas_i, cas_j = cas_j, cas_i
    key, others = (cas_i, [cas_j]) if cas_i in lkp_pairs.FITS else ("", [cas_i, cas_j])
    try:
        formulas = [search_chemical(c).formula for c in others]
    except ValueError:
        return None
    if any(re.fullmatch(r"C\d*H\d*", f) is None for f in formulas):
        return None
    sizes = []
    for c in (cas_i, cas_j):
        T, P, w = lkp_pairs.HYDROGEN_CONSTANTS if c == lkp_pairs.HYDROGEN else (Tc(c), Pc(c), omega(c))
        if None in (T, P, w):
            return None
        sizes.append(T * T / P * (.2905 - .085 * w))
    a, b, largest = lkp_pairs.FITS[key]
    x = abs(math.log(sizes[0] / sizes[1]))
    return (round(-(a * x + b * x * x), 4), "estimated", reference) if x <= largest + .3 else None


def model(package: str, cas: list[str | None], constants: Any, kij: list[list[float]]) -> PcSaft | Cpa | LKP | BWRS | Gerg:
    if package == "GERG2008":
        return Gerg(cas)
    if package in CORRESPONDING_STATES:
        if set(cas) & BONDED:
            raise ValueError(f"{package} failed validation for water, methanol and ethanol. Use an association model.")
        if package == "BWRS":
            return BWRS(constants.Tcs, constants.Vcs, constants.omegas, kij)
        rows = [lkp_pairs.HYDROGEN_CONSTANTS if c == lkp_pairs.HYDROGEN else row
                for c, row in zip(cas, zip(constants.Tcs, constants.Pcs, constants.omegas))]
        return LKP(*zip(*rows), kij)
    cross = {}
    table = _table(package)
    for i, first in enumerate(cas):
        for j in range(i + 1, len(cas)):
            row = table.get(frozenset((first, cas[j]))) if first and cas[j] else None
            if row and len(row) == 3:
                cross[i, j] = (row[1], row[2])
            elif package == "CPA" and _WATER in (first, cas[j]) and not {first, cas[j]}.isdisjoint(data.ACCEPTORS):
                cross[i, j] = (_SOLVATION, _cpa_water()["energy"] / 2)
    if package == "PCSAFT":
        return PcSaft([pcsaft_component(c) or {} for c in cas], np.array(kij, dtype=float), cross)
    return Cpa([cpa_component(c, *values) for c, *values in zip(cas, constants.Tcs, constants.Pcs, constants.omegas)], np.array(kij, dtype=float), cross)


def _from_henry(package: str, cas: str) -> float | None:
    """k_ij with water that gives Henry's constant at 25 °C: ln φ∞ + ln P = ln H in liquid water."""
    from chemicals import Pc, Tc, omega

    found = henry.henry(cas, _WATER)
    if found is None:
        return None
    if package == "PCSAFT":
        if pcsaft_component(cas) is None:
            return None
        names, values = [cas, _WATER], None
    else:
        if None in (Tc(cas), Pc(cas), omega(cas)):
            return None
        names, values = [cas, _WATER], _Constants([f(c) for c in (cas, _WATER)] for f in (Tc, Pc, omega))
    T, P, zs = 298.15, 101325.0, [1e-12, 1.0 - 1e-12]
    a, b, c, d = found.coefficients
    target = a + b / T + c * math.log(T) + d * T

    def off(k: float) -> float:
        phase = HelmholtzPhase(model(package, names, values, [[0.0, k], [k, 0.0]]), [None, None], liquid=True, T=T, P=P, zs=zs)
        return phase.lnphis()[0] + math.log(P) - target

    low, high = 0.0, 0.1
    f_low, f_high = off(low), off(high)
    for _ in range(12):  # ln φ is linear in k_ij, or nearly so
        if f_high == f_low:
            return None
        low, f_low, high = high, f_high, high - f_high * (high - low) / (f_high - f_low)
        if abs(high) > _LARGEST_KIJ:
            return None
        f_high = off(high)
        if abs(f_high) < 1e-6:
            return round(high, 4)
    return None


class _Constants:
    def __init__(self, columns: Any) -> None:
        self.Tcs, self.Pcs, self.omegas = columns


def phases(package: str, cas: list[str | None], constants: Any, HeatCapacityGases: list[Any], kij: list[list[float]]) -> tuple[HelmholtzPhase, HelmholtzPhase]:
    """Gas and liquid phase for a flasher."""
    equation = model(package, cas, constants, kij)
    phase = LkpPhase if package == "LKP" else HelmholtzPhase
    return tuple(phase(equation, HeatCapacityGases, liquid=liquid) for liquid in (False, True))
