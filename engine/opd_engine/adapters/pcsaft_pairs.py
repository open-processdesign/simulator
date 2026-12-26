"""Liquids of two substances by PC-SAFT with a published k_ij (T1345, D811).

Rehner, Bardow & Gross (Int. J. Thermophys. 44 (2023) 179) fitted k_ij to the vapour–liquid measurements
of several thousand pairs. Where a pair has no entry in the tables of an activity model or of a cubic
equation, its liquid by PC-SAFT is closer to the measurements than a group method, and much closer than
k_ij = 0 (figures in docs/VALIDATION.md). `ln_gammas` gives that liquid; `kij` the k_ij with which
Peng–Robinson or SRK comes nearest to it.

Pairs with water are left out: their k_ij describe equilibria at finite compositions, and substances that
hardly dissolve in water, such as toluene, come out 10 to 100 times too soluble. UNIFAC is better there.
Two more pairs are left out because activity coefficients of other laboratories contradict the boiling points (D790).
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

import numpy as np
from chemicals import Pc, Tb, Tc, omega
from fluids.constants import R

from . import cubic_kij, saft
from .association_eos import HelmholtzPhase

REFERENCE = "PC-SAFT, Rehner et al. 2023"
X = np.array([0.02, 0.1, 0.25, 0.4, 0.5, 0.6, 0.75, 0.9, 0.98])
_PURE = 1e-9  # mole fraction of the other component in a "pure" liquid
_P = 1e6  # Pa, enough to keep both liquids; it changes ln γ by less than 0.01
_HOTTEST = 0.9  # of the lower critical temperature
_LARGEST_KIJ = 0.4
_WATER = "7732-18-5"
_CONTRADICTED = ({"67-68-5", "78-93-3"}, {"67-63-0", "872-50-4"})  # dimethyl sulfoxide with 2-butanone, isopropanol with N-methylpyrrolidone


def temperature(cas_i: str, cas_j: str) -> float | None:
    """The mean of the two boiling points within 25 to 150 °C, K."""
    boiling = [Tb(c) for c in (cas_i, cas_j)]
    return None if None in boiling else min(max(sum(boiling) / 2, 298.15), 423.15)


@lru_cache(maxsize=1024)
def ln_gammas(cas_i: str, cas_j: str, T: float) -> tuple[float, ...] | None:
    """ln γ of i, then of j, at the mole fractions X of i; None for a pair left out, without a published k_ij or near a critical point."""
    if _WATER in (cas_i, cas_j) or {cas_i, cas_j} in _CONTRADICTED:
        return None
    value = saft.published_kij(cas_i, cas_j)
    critical = [[f(c) for c in (cas_i, cas_j)] for f in (Tc, Pc, omega)]
    if value is None or any(v is None for row in critical for v in row) or T > _HOTTEST * min(critical[0]):
        return None
    equation = saft.model("PCSAFT", [cas_i, cas_j], saft._Constants(critical), [[0.0, value], [value, 0.0]])
    liquid = HelmholtzPhase(equation, [None, None], liquid=True)

    def ln_phi(x: float) -> list[float]:
        return liquid.to(T=T, P=_P, zs=[x, 1 - x]).lnphis()

    try:
        first, second = ln_phi(1 - _PURE)[0], ln_phi(_PURE)[1]
        found = np.array([ln_phi(float(x)) for x in X]) - (first, second)
    except (ValueError, ArithmeticError):
        return None
    return tuple(found.T.reshape(-1).tolist()) if np.all(np.isfinite(found)) else None


def _cubic_ln_gammas(package: str, cas: tuple[str, str], T: float, kij: float) -> np.ndarray:
    """The same by Peng–Robinson or SRK."""
    a, b = zip(*(cubic_kij.attraction_and_size(package, c, T) for c in cas))
    cross = (a[0] * a[1]) ** 0.5 * (1 - kij)
    u, w = (2.0, -1.0) if package == "PR" else (1.0, 0.0)

    def ln_phi(x: float) -> Any:
        z = (x, 1 - x)
        mix = z[0] ** 2 * a[0] + 2 * z[0] * z[1] * cross + z[1] ** 2 * a[1]
        size = z[0] * b[0] + z[1] * b[1]
        A, B = mix * _P / (R * T) ** 2, size * _P / (R * T)
        roots = np.roots([1, (u - 1) * B - 1, A + (w - u) * B * B - u * B, -(A * B + w * B * B + w * B**3)])
        Z = min(r.real for r in roots if abs(r.imag) < 1e-9 and r.real > B)
        root = (u * u - 4 * w) ** 0.5
        term = A / (B * root) * np.log((2 * Z + B * (u + root)) / (2 * Z + B * (u - root)))
        pull = np.array([z[0] * a[0] + z[1] * cross, z[0] * cross + z[1] * a[1]])
        part = np.array(b) / size
        return part * (Z - 1) - np.log(Z - B) - term * (2 * pull / mix - part)

    pure = ln_phi(1 - _PURE)[0], ln_phi(_PURE)[1]
    return (np.array([ln_phi(float(x)) for x in X]) - pure).T.reshape(-1)


@lru_cache(maxsize=1024)
def kij(package: str, cas_i: str, cas_j: str) -> float | None:
    """k_ij of "PR" or "SRK" whose liquid is nearest to that of PC-SAFT, or None."""
    from scipy.optimize import minimize_scalar

    T = temperature(cas_i, cas_j)
    wanted = ln_gammas(cas_i, cas_j, T) if T else None
    if wanted is None:
        return None

    def distance(k: float) -> float:
        return float(np.sum((_cubic_ln_gammas(package, (cas_i, cas_j), T, k) - wanted) ** 2))

    best = float(minimize_scalar(distance, bounds=(-_LARGEST_KIJ, _LARGEST_KIJ), method="bounded", options={"xatol": 1e-5}).x)
    return round(best, 4) if abs(best) < 0.99 * _LARGEST_KIJ else None
