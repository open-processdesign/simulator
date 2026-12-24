"""Predictive Soave–Redlich–Kwong (T327): SRK whose mixing rule comes from UNIFAC, for polar mixtures with gases.

Holderbaum & Gmehling, Fluid Phase Equilib. 70 (1991) 251; Horstmann et al., Fluid Phase Equilib. 227 (2005) 157.
With α_i = a_i/(b_i R T) and q = α of the mixture, at the reference state of the method (packing 1.1):

    q = Σ x_i α_i + [ g_E/RT + Σ x_i ln(b/b_i) ] / A1,   A1 = −0.64663,   b = Σ x_i b_i

n q is homogeneous in the amounts and g_E gives ln γ_i, so the fugacities are exact and need no numerical
derivatives; `thermo` 0.6.1 does not provide them. Group sizes and interactions come from the tables of `thermo`.
The published Mathias–Copeman constants are not copied: they are fitted here to the vapour pressures of the data bank.
"""

from collections.abc import Callable
from functools import lru_cache
import math
from typing import Any

import numpy as np
from thermo import unifac as tables
from thermo.unifac import UNIFAC_group_assignment_DDBST

from ..data import unifac_groups

R = 8.31446261815324
A1 = -0.64663
_REDUCED = (0.5, 0.6, 0.7, 0.8, 0.9, 0.97)
#: Gases that are a group of their own.
GASES = {"7664-41-7": 111, "630-08-0": 112, "1333-74-0": 113, "7783-06-4": 114, "7727-37-9": 115, "7440-37-1": 116, "124-38-9": 117,
         "74-82-8": 118, "7782-44-7": 119, "7446-09-5": 121, "10102-43-9": 122, "10024-97-2": 123, "2551-62-4": 124, "7440-59-7": 125,
         "7440-01-9": 126, "7439-90-9": 127, "7440-63-3": 128, "7647-01-0": 130, "463-58-1": 133}


@lru_cache(maxsize=4096)
def _groups(cas: str) -> tuple[tuple[int, int], ...]:
    found = {GASES[cas]: 1} if cas in GASES else UNIFAC_group_assignment_DDBST(cas, "PSRK") or unifac_groups.UNIFAC.get(cas, {})
    return tuple(sorted(found.items()))


def groups(cas: str | None) -> dict[int, int]:
    """Subgroup counts of a component, empty if it has no assignment."""
    return dict(_groups(cas)) if cas else {}


def gaps(assigned: list[dict[int, int]]) -> list[tuple[str, str]]:
    """Pairs of main groups of the mixture without a published interaction, by name."""
    mains = {tables.PSRKSG[k].main_group_id: tables.PSRKSG[k].main_group for counts in assigned for k in counts}
    order = sorted(mains)
    return [(mains[a], mains[b]) for k, a in enumerate(order) for b in order[k + 1:]
            if b not in tables.PSRKIP.get(a, {}) or a not in tables.PSRKIP.get(b, {})]


def _boiling_alpha(T: float, P: float, ac: float, b: float) -> float | None:
    """The α(T) with which SRK boils at P."""
    from scipy.optimize import brentq

    def gap(alpha: float) -> float:
        A, B = ac * alpha * P / (R * T) ** 2, b * P / (R * T)
        roots = [z.real for z in np.roots([1, -1, A - B - B * B, -A * B]) if abs(z.imag) < 1e-9 and z.real > B]
        if len(roots) < 2:
            # one root only: say on which side of the coexistence it lies
            return -1.0 if roots[0] > 0.3 else 1.0
        phi = [z - 1 - math.log(z - B) - A / B * math.log(1 + B / z) for z in (max(roots), min(roots))]
        return phi[0] - phi[1]

    try:
        return float(brentq(gap, 0.3, 8.0, xtol=1e-12))
    except ValueError:
        return None


@lru_cache(maxsize=512)
def alpha_constants(Tc: float, Pc: float, omega: float, points: tuple[tuple[float, float], ...]) -> tuple[float, float, float]:
    """c1, c2, c3 of √α = 1 + c1 y + c2 y² + c3 y³, y = 1 − √(T/Tc), by least squares; Soave's c1 without vapour pressures."""
    ac, b = 0.42748023354034140 * (R * Tc) ** 2 / Pc, 0.08664034996495772 * R * Tc / Pc
    found = [(1 - math.sqrt(T / Tc), alpha) for T, P in points if (alpha := _boiling_alpha(T, P, ac, b)) is not None]
    if len(found) < 4:
        return 0.480 + 1.574 * omega - 0.176 * omega**2, 0.0, 0.0
    y = np.array([v for v, _ in found])
    c = np.linalg.lstsq(np.stack([y, y**2, y**3], axis=1), np.sqrt([a for _, a in found]) - 1, rcond=None)[0]
    return float(c[0]), float(c[1]), float(c[2])


def constants_of(constants: Any, props: Any) -> list[tuple[float, float, float]]:
    out = []
    for Tc, Pc, omega, vapor in zip(constants.Tcs, constants.Pcs, constants.omegas, props.VaporPressures):
        points = [(r * Tc, float(P)) for r in _REDUCED if (P := vapor.T_dependent_property(r * Tc)) and 0 < P < Pc]
        out.append(alpha_constants(Tc, Pc, omega, tuple(points)))
    return out


class Unifac:
    """ln γ of the original UNIFAC with ψ = exp(−(a + bT + cT²)/T), for complex T and amounts."""

    def __init__(self, assigned: list[dict[int, int]]) -> None:
        ids = sorted({k for counts in assigned for k in counts})
        sub = [tables.PSRKSG[k] for k in ids]
        self.counts = np.array([[counts.get(k, 0) for k in ids] for counts in assigned], dtype=float)
        self.Q = np.array([g.Q for g in sub])
        self.r, self.q = self.counts @ np.array([g.R for g in sub]), self.counts @ self.Q
        table = np.zeros((3, len(ids), len(ids)))
        for m, a in enumerate(sub):
            for n, b in enumerate(sub):
                if a.main_group_id != b.main_group_id:
                    table[:, m, n] = tables.PSRKIP.get(a.main_group_id, {}).get(b.main_group_id, (0.0, 0.0, 0.0))
        self.table = table

    def _ln_gamma(self, theta: np.ndarray, psi: np.ndarray) -> np.ndarray:
        """ln Γ of the groups; `theta` has one row per composition."""
        mixed = theta @ psi
        return self.Q * (1 - np.log(mixed) - (theta / mixed) @ psi.T)

    def ln_gammas(self, T: Any, n: np.ndarray) -> np.ndarray:
        a, b, c = self.table
        psi = np.exp(-(a / T + b + c * T))
        N = n.sum()
        phi, theta = self.r * N / (self.r @ n), self.q * N / (self.q @ n)
        combinatorial = 1 - phi + np.log(phi) - 5 * self.q * (1 - phi / theta + np.log(phi / theta))
        area = self.counts * self.Q
        pure = self._ln_gamma(area / area.sum(axis=1)[:, None], psi)
        mixture = n @ area
        return combinatorial + (self.counts * (self._ln_gamma((mixture / mixture.sum())[None, :], psi) - pure)).sum(axis=1)


class Psrk:
    """The interface that `HelmholtzPhase` needs: `terms`, `isotherm`, `limit`."""

    last_liquid = None
    dense = 0.9

    def __init__(self, cas: list[str | None], Tcs: Any, Pcs: Any, alphas: list[tuple[float, float, float]]) -> None:
        self.Tc, Pc = np.asarray(Tcs, dtype=float), np.asarray(Pcs, dtype=float)
        self.b = 0.08664034996495772 * R * self.Tc / Pc
        self.ratio = 0.42748023354034140 / 0.08664034996495772 * self.Tc  # a_c/(b R), K
        self.c = np.array(alphas).T
        self.unifac = Unifac([groups(c) for c in cas])

    def limit(self, T: float, n: np.ndarray) -> float:
        """The covolume."""
        return float(np.real(n) @ self.b)

    def _alphas(self, T: Any) -> np.ndarray:
        """a_i/(b_i R T). Above Tc only the first constant is used, as in the method."""
        y = 1 - np.sqrt(T / self.Tc)
        c1, c2, c3 = self.c
        low = np.real(y) > 0
        return self.ratio / T * (1 + c1 * y + low * (c2 * y**2 + c3 * y**3)) ** 2

    def _mixture(self, T: Any, n: np.ndarray) -> tuple[Any, Any, np.ndarray]:
        """n b, n q and ∂(n q)/∂n_i."""
        B = n @ self.b
        share = self.b * n.sum() / B
        dq = self._alphas(T) + (self.unifac.ln_gammas(T, n) - np.log(share) + share - 1) / A1
        # Σ n_i ∂(nq)/∂n_i = n q, because the terms b_i/b − 1 cancel
        return B, n @ dq, dq

    def terms(self, T: Any, V: Any, n: np.ndarray, x: np.ndarray | None = None) -> tuple[Any, Any, np.ndarray, np.ndarray | None]:
        """F = A_res/RT, ∂F/∂V and ∂F/∂n_i."""
        N = n.sum()
        B, q, dq = self._mixture(T, n)
        free, attraction = np.log(1 - B / V), np.log(1 + B / V)
        F = -N * free - q * attraction
        dV = -N * B / (V * (V - B)) + q * B / (V * (V + B))
        dn = -free + N * self.b / (V - B) - dq * attraction - q * self.b / (V + B)
        return F, dV, dn, None

    def isotherm(self, T: float, n: np.ndarray) -> Callable[[complex], complex]:
        N = n.sum()
        B, q, _ = self._mixture(T, n)
        return lambda volume: -N * B / (volume * (volume - B)) + q * B / (volume * (volume + B))
