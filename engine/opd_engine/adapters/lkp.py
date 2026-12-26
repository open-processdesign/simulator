"""Lee–Kesler–Plöcker: corresponding states of a simple and a reference fluid, SI.

- Equation and coefficients: Lee & Kesler, AIChE J. 21 (1975) 510. The compressibility factor and the residual properties of the two fluids
  are taken at one reduced temperature and one reduced pressure and joined linearly in the acentric factor, reference ω = 0.3978.
- Mixing rules: Plöcker, Knapp & Prausnitz, Ind. Eng. Chem. Process Des. Dev. 17 (1978) 324, doi:10.1021/i260067a020:
  V_ij = (V_i^⅓ + V_j^⅓)³/8, V_i = (0.2905 − 0.085 ω_i) R T_i/P_i, V_m^¼ T_m = ΣΣ x_i x_j V_ij^¼ √(T_i T_j) κ_ij, ω_m = Σ x_i ω_i.
  OPD stores the correction k_ij = 1 − κ_ij; `data/lkp_pairs.py` has the published κ_ij.

NIST's `teqp` joins the two fluids at one reduced volume instead. That is an equation of state in T and V, but it boils 5 to 11 % too high (T1310).

At one reduced pressure one of the two fluids can be without the liquid or the gas that is asked for: near the boiling point of the mixture the
two boil at different pressures. Its isotherm is then continued from the spinodal with the volume of the spinodal. That keeps ln φ, V and H
consistent with each other. If both fluids lack the phase, the other phase is returned, as with every other equation of state here.
"""

from __future__ import annotations

from functools import lru_cache
import math
from typing import Any

import numpy as np

from .association_eos import HelmholtzPhase

R = 8.31446261815324
_SIMPLE = (.1181193, .265728, .154790, .030323, .0236744, .0186984, 0.,
           .042724, .155488e-4, .623689e-4, .65392, .060167)
_REF = (.2026579, .331511, .027655, .203488, .0313385, .0503618, .016901,
        .041577, .48736e-4, .740336e-5, 1.226, .03754)
_OMEGA_REF = .3978
_DENSEST = 28.0  # reduced density P_c V-basis; about 8 times the critical density
_GRID = np.concatenate([np.geomspace(.01, .3, 12), np.linspace(.4, 12, 117)])


@lru_cache(maxsize=4096)
def _coefficients(t: float, fluid: int) -> tuple[float, ...]:
    """B, C, D, c4 τ³, β, γ and τ ∂/∂τ of B, C, D at the reduced temperature t."""
    b1, b2, b3, b4, c1, c2, c3, c4, d1, d2, beta, gamma = _REF if fluid else _SIMPLE
    u = 1 / t
    return (b1 - u * (b2 + u * (b3 + b4 * u)), c1 - c2 * u + c3 * u**3, d1 + d2 * u, c4 * u**3, beta, gamma,
            -u * (b2 + 2 * b3 * u + 3 * b4 * u * u), -c2 * u + 3 * c3 * u**3, d2 * u)


def _z(c: tuple[float, ...], y: Any) -> Any:
    B, C, D, tail, beta, gamma = c[:6]
    g = gamma * y * y
    return 1 + B * y + C * y**2 + D * y**5 + tail * y**2 * (beta + g) * np.exp(-g)


def _slope(c: tuple[float, ...], y: Any) -> Any:
    """∂(y Z)/∂y, the sign of ∂P/∂ρ."""
    B, C, D, tail, beta, gamma = c[:6]
    g = gamma * y * y
    return 1 + 2 * B * y + 3 * C * y**2 + 6 * D * y**5 + tail * y**2 * np.exp(-g) * (3 * beta + 5 * g - 2 * g * (beta + g))


@lru_cache(maxsize=4096)
def _spinodals(t: float, fluid: int) -> tuple[float, float] | None:
    """Reduced densities at which the gas and the liquid end; None above the critical point."""
    from scipy.optimize import brentq

    c = _coefficients(t, fluid)
    falls = np.flatnonzero(_slope(c, _GRID) < 0)
    if not falls.size:
        return None
    first, last = falls[0], falls[-1]
    if first == 0 or last == _GRID.size - 1:
        raise ValueError("Lee–Kesler–Plöcker has no fluid state at this temperature")
    gas, liquid = (brentq(lambda y: float(_slope(c, y)), _GRID[k], _GRID[k + 1], xtol=1e-13, rtol=1e-14) for k in (first - 1, last))
    return gas, liquid


def _density(t: float, p: float, fluid: int, liquid: bool) -> tuple[float, bool]:
    """Reduced density of the wanted phase and whether it exists; the density of the spinodal where it does not."""
    from scipy.optimize import brentq

    c, edges = _coefficients(t, fluid), _spinodals(t, fluid)

    def excess(y: float) -> float:
        return t * y * float(_z(c, y)) - p

    low, high = 0.0, _DENSEST
    if edges:
        low, high = (edges[1], _DENSEST) if liquid else (0.0, edges[0])
        if (excess(low) > 0) if liquid else (excess(high) < 0):
            return edges[liquid], False
    if excess(high) < 0:
        raise ValueError("The pressure is beyond the range of Lee–Kesler–Plöcker")
    return brentq(excess, low, high, xtol=1e-15, rtol=1e-14), True


def liquid_volume(t: float, above: float, omega: float) -> float:
    """P_c V/(R T_c) of a pure liquid by corresponding states, `above` critical pressures over its vapour pressure.

    Each of the two fluids is taken at that distance from its own vapour pressure (equation of the same article), so both are liquids.
    """
    def volume(k: int) -> float:
        psat = math.exp(5.92714 - 6.09648 / t - 1.28862 * math.log(t) + .169347 * t**6
                        + (0., _OMEGA_REF)[k] * (15.2518 - 15.6875 / t - 13.4721 * math.log(t) + .43577 * t**6))
        return 1 / _density(t, psat + above, k, True)[0]

    simple = volume(0)
    return simple + omega / _OMEGA_REF * (volume(1) - simple)


def _fluid(t: float, p: float, fluid: int, y: float, found: bool, liquid: bool) -> tuple[float, float, float]:
    """ln φ, Z and ∂ln φ/∂ln t at constant pressure."""
    c = _coefficients(t, fluid)
    B, C, D, tail, beta, gamma, dB, dC, dD = c
    g = gamma * y * y
    exponential = tail / (2 * gamma) * (-(beta + 1) * math.expm1(-g) - g * math.exp(-g))
    a = B * y + C * y**2 / 2 + D * y**5 / 5 + exponential
    by_tau = dB * y + dC * y**2 / 2 + dD * y**5 / 5 + 3 * exponential
    Z = p / (t * y)
    by_t = -by_tau - (Z - 1)
    if not found:  # the density of the spinodal moves with the temperature
        h = 1e-4
        ends = [_spinodals(t * (1 + s * h), fluid) for s in (1, -1)]
        if all(ends):
            by_t += (float(_z(c, y)) - Z) / y * (ends[0][liquid] - ends[1][liquid]) / (2 * h)
    return a + Z - 1 - math.log(Z), Z, by_t


class LKP:
    last_liquid = None

    def __init__(self, tc: Any, pc: Any, omega: Any, kij: Any) -> None:
        tc, pc, self.omega, k = [np.asarray(v, dtype=float) for v in (tc, pc, omega, kij)]
        n = tc.size
        if (not n or tc.shape != (n,) or pc.shape != (n,) or self.omega.shape != (n,)
                or k.shape != (n, n) or not np.allclose(k, k.T) or np.any(k.diagonal())
                or not all(np.isfinite(v).all() for v in (tc, pc, self.omega, k))
                or np.any(tc <= 0) or np.any(pc <= 0) or np.any(k >= 1)):
            raise ValueError("Invalid LKP critical data or pair corrections")
        v = (.2905 - .085 * self.omega) * R * tc / pc
        if np.any(v <= 0):
            raise ValueError("Nonpositive LKP critical volume")
        self.vij = (np.add.outer(np.cbrt(v), np.cbrt(v)) / 2) ** 3
        self.tij = self.vij**.25 * np.sqrt(np.outer(tc, tc)) * (1 - k)

    def state(self, T: float, P: float, zs: Any, liquid: bool) -> tuple[float, float, float, np.ndarray]:
        """ln φ of the mixture, Z, H_dep/(R T) and ln φ_i."""
        x = np.asarray(zs, dtype=float)
        x = x / x.sum()
        row_v = self.vij @ x
        v = float(x @ row_v)
        row_t = self.tij @ x
        sum_t = float(x @ row_t)
        tc, w = sum_t / v**.25, float(x @ self.omega)
        zc = .2905 - .085 * w
        t, p = float(T) / tc, float(P) * v / (zc * R * tc)
        roots = [_density(t, p, k, liquid) for k in (0, 1)]
        if not (roots[0][1] or roots[1][1]):
            liquid = not liquid
            roots = [_density(t, p, k, liquid) for k in (0, 1)]
        (f0, z0, h0), (f1, z1, h1) = (_fluid(t, p, k, y, found, liquid) for k, (y, found) in enumerate(roots))
        share = w / _OMEGA_REF
        f, Z, by_t = f0 + share * (f1 - f0), z0 + share * (z1 - z0), h0 + share * (h1 - h0)
        dw = self.omega - w
        dlogv = 2 * (row_v / v - 1)
        dlogt = 2 * (row_t / sum_t - 1) - .25 * dlogv
        dlogp = dlogt - dlogv - .085 * dw / zc
        return f, Z, -by_t, f - by_t * dlogt - (Z - 1) * dlogp + (f1 - f0) * dw / _OMEGA_REF


class LkpPhase(HelmholtzPhase):
    """The same interface for an equation in T and P: volumes follow from the pressure, not the other way round."""

    __slots__ = ("_lnphi", "_h")

    def _set(self, T: float, P: float, zs: list[float], V: float | None = None) -> None:
        if V is not None:
            P = self._at_volume(T, V, zs)
        self.T, self.P, self.zs = T, P, zs
        self._lnphi, Z, self._h, self._dn = self.model.state(T, P, zs, self.liquid)
        if Z <= 0:
            raise ValueError("Lee–Kesler–Plöcker gives no positive volume here")
        self._V = Z * R * T / P

    def _volume_at(self, T: float, P: float, zs: list[float] | None = None) -> float:
        return self.model.state(T, P, zs or self.zs, self.liquid)[1] * R * T / P

    def _at_volume(self, T: float, V: float, zs: list[float]) -> float:
        from scipy.optimize import brentq

        return math.exp(brentq(lambda p: self._volume_at(T, math.exp(p), zs) - V, math.log(1e-3), math.log(5e8), xtol=1e-12))

    def to(self, zs: list[float], T: float | None = None, P: float | None = None, V: float | None = None) -> "LkpPhase":
        from scipy.optimize import brentq

        if T is None:
            T = brentq(lambda t: self._volume_at(t, P, zs) - V, 50.0, 3000.0, xtol=1e-9)
        new = self._new()
        new._set(T, P, zs, None if P is not None else V)
        return new

    def lnphis(self) -> list[float]:
        return self._dn.tolist()

    def H_dep(self) -> float:
        return R * self.T * self._h

    def S_dep(self) -> float:
        return R * (self._h - self._lnphi)

    def _dV(self) -> tuple[float, float]:
        """∂V/∂T at constant P and ∂V/∂P at constant T."""
        hT, hP = 1e-4 * self.T, 1e-4 * self.P
        return ((self._volume_at(self.T + hT, self.P) - self._volume_at(self.T - hT, self.P)) / (2 * hT),
                (self._volume_at(self.T, self.P + hP) - self._volume_at(self.T, self.P - hP)) / (2 * hP))

    def dP_dV(self) -> float:
        return 1 / self._dV()[1]

    def dP_dT(self) -> float:
        by_T, by_P = self._dV()
        return -by_T / by_P

    def dH_dep_dP_T(self) -> float:
        return self._V - self.T * self._dV()[0]

    def dS_dep_dP_T(self) -> float:
        return R / self.P - self._dV()[0]

    def _curved(self) -> tuple[float, float, float, float, float]:
        """∂V/∂T, ∂V/∂P, ∂²V/∂T², ∂²V/∂T∂P and ∂²V/∂P² at constant P and T."""
        hT, hP = 1e-3 * self.T, 1e-3 * self.P
        V = {(i, k): self._volume_at(self.T + i * hT, self.P + k * hP) for i in (-1, 0, 1) for k in (-1, 0, 1)}
        return (*self._dV(), (V[1, 0] - 2 * V[0, 0] + V[-1, 0]) / hT**2, (V[1, 1] - V[1, -1] - V[-1, 1] + V[-1, -1]) / (4 * hT * hP),
                (V[0, 1] - 2 * V[0, 0] + V[0, -1]) / hP**2)

    def d2P_dV2(self) -> float:
        _, by_P, _, _, PP = self._curved()
        return -PP / by_P**3

    def d2P_dTdV(self) -> float:
        by_T, by_P, _, TP, PP = self._curved()
        return (by_T * PP / by_P - TP) / by_P**2

    def d2P_dT2(self) -> float:
        by_T, by_P, TT, TP, PP = self._curved()
        slope = -by_T / by_P
        return -(TT + 2 * TP * slope + PP * slope**2) / by_P

    def dlnphis_dT(self) -> list[float]:
        h = 1e-4 * self.T
        high, low = (self.model.state(self.T + s * h, self.P, self.zs, self.liquid)[3] for s in (1, -1))
        return ((high - low) / (2 * h)).tolist()
