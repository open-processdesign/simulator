"""k_ij of the cubic equations of state (T180): measured values, estimates, PR → SRK.

Order for a pair without a value in the document:

0. The fit to measurements in `vle_data`, for pairs ChemSep lacks or describes badly (T360, T361).
1. ChemSep's Peng–Robinson table (fits to the DECHEMA data collection; shipped with `thermo`).
2. E-PPR78, the group-contribution method of Jaubert and co-workers, at 298.15 K (Qian, Jaubert &
   Privat, Fluid Phase Equilib. 354 (2013) 212; parameters shipped with `thermo`, MIT).
3. The value whose liquid is nearest to PC-SAFT with its published k_ij (`pcsaft_pairs`, D811).

SRK takes the values of 1 and 2, converted with the relation of Jaubert & Privat (Fluid Phase Equilib.
295 (2010) 26): two cubic equations give the same excess Helmholtz energy at infinite pressure if

    E_ij(SRK) = ξ E_ij(PR),   E_ij = δ_i² + δ_j² − 2 δ_i δ_j (1 − k_ij),   δ = √a / b,

with ξ = C_PR Ω_b,PR / (C_SRK Ω_b,SRK) = 0.8073 and C = ln((1 + r₊)/(1 + r₋)) / (r₊ − r₋).
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Any, NamedTuple

from chemicals import Pc, Tc, omega
from fluids.constants import R
from thermo.group_contribution.ppr78 import EPPR78_INTERACTIONS_BY_STR, PPR78_kij
from thermo.interaction_parameters import IPDB

from ..data.eppr78_groups import GROUPS
from . import vle_data

T_REF = 298.15  # K; E-PPR78 and the conversion depend on temperature, a k_ij here does not
_TABLE = "ChemSep PR"
# Some ChemSep entries are wrong: with −0.40 for nitrogen and n-octane the gas is four times too
# soluble (Battino et al., J. Phys. Chem. Ref. Data 13 (1984) 563), and most hydrogen pairs, such as
# −0.51 with toluene, are far from E-PPR78 too. Entries that differ by more than this are replaced;
# the largest difference of an entry confirmed by those solubilities is 0.10 (nitrogen–n-hexane).
_LARGEST_DIFFERENCE = 0.15

_OMEGA_A = {"PR": 0.4572355289213822, "SRK": 0.42748023354034140}
_OMEGA_B = {"PR": 0.07779607390388846, "SRK": 0.08664034996495772}
_XI = ((math.log(3 + 2 * math.sqrt(2)) / (2 * math.sqrt(2)) * _OMEGA_B["PR"]) / (math.log(2) * _OMEGA_B["SRK"]))


class Kij(NamedTuple):
    value: float
    source: str  # "database" or "estimated"
    reference: str


def eppr78(cas_i: str, cas_j: str, T: float = T_REF) -> float | None:
    """k_ij of Peng–Robinson from groups; None if a group or a group pair is not covered."""
    gi, gj = GROUPS.get(cas_i), GROUPS.get(cas_j)
    if gi is None or gj is None:
        return None
    names = sorted(set(gi) | set(gj))
    fraction = [[g.get(n, 0) / sum(g.values()) for n in names] for g in (gi, gj)]
    differs = [n for k, n in enumerate(names) if abs(fraction[0][k] - fraction[1][k]) > 1e-12]
    # `thermo` stores (0, 0) where the authors published no parameter: that is a gap, not a zero.
    if any(EPPR78_INTERACTIONS_BY_STR[(a, b)] == (0.0, 0.0) for a in differs for b in differs if a != b):
        return None
    critical = [f(c) for c in (cas_i, cas_j) for f in (Tc, Pc, omega)]
    if any(v is None for v in critical):
        return None
    return PPR78_kij(T, gi, gj, *critical, version="extended")


def attraction_and_size(package: str, cas: str, T: float) -> tuple[float, float]:
    """a (J·m³/mol²) and b (m³/mol) of a pure component."""
    tc, pc, w = Tc(cas), Pc(cas), omega(cas)
    m = (0.37464 + 1.54226 * w - 0.26992 * w * w) if package == "PR" else (0.480 + 1.574 * w - 0.176 * w * w)
    return _OMEGA_A[package] * (R * tc * (1 + m * (1 - math.sqrt(T / tc)))) ** 2 / pc, _OMEGA_B[package] * R * tc / pc


def _delta(package: str, cas: str, T: float) -> float:
    """√a / b of a pure component, Pa^0.5."""
    a, b = attraction_and_size(package, cas, T)
    return math.sqrt(a) / b


def srk_from_pr(kij: float, cas_i: str, cas_j: str, T: float = T_REF) -> float:
    """The SRK k_ij that gives the same mixture as `kij` gives with Peng–Robinson."""
    di, dj = _delta("PR", cas_i, T), _delta("PR", cas_j, T)
    energy = _XI * (di * di + dj * dj - 2 * di * dj * (1 - kij))
    di, dj = _delta("SRK", cas_i, T), _delta("SRK", cas_j, T)
    return 1 - (di * di + dj * dj - energy) / (2 * di * dj)


@lru_cache(maxsize=4096)
def _without_measurements(package: str, cas_i: str, cas_j: str) -> Kij | None:
    """k_ij from ChemSep's table, from groups or from PC-SAFT."""
    pair: Any = [cas_i, cas_j]
    measured = float(IPDB.get_ip_specific(_TABLE, pair, "kij")) if IPDB.has_ip_specific(_TABLE, pair, "kij") else None
    estimate = eppr78(cas_i, cas_j)
    if measured is not None and (estimate is None or abs(measured - estimate) <= _LARGEST_DIFFERENCE):
        found = Kij(measured, "database", "ChemSep")
    elif estimate is not None:
        found = Kij(round(estimate, 4), "estimated", "E-PPR78")
    else:
        from . import pcsaft_pairs  # it needs this module

        nearest = pcsaft_pairs.kij(package, cas_i, cas_j)
        return Kij(nearest, "estimated", pcsaft_pairs.REFERENCE) if nearest is not None else None
    if package == "PR":
        return found
    return Kij(round(srk_from_pr(found.value, cas_i, cas_j), 4), found.source, f"{found.reference}, PR → SRK")


def kij(package: str, cas_i: str, cas_j: str) -> Kij | None:
    """k_ij of a pair for PR or SRK, or None if there is neither data nor an estimate."""
    measured = vle_data.kij(package, cas_i, cas_j)
    if measured:
        return Kij(measured[0], "database", measured[1])
    return _without_measurements(package, cas_i, cas_j)
