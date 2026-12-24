"""PRSV as a property method (T326): Peng–Robinson with one constant κ1 per component.

Stryjek & Vera, Can. J. Chem. Eng. 64 (1986) 323: α = [1 + κ (1 − √Tr)]², κ = κ0(ω) + κ1 (1 + √Tr)(0.7 − Tr).
κ1 is fitted here to the vapour pressures of the data bank between Tr = 0.5 and 0.95, so that water, alcohols
and other polar components boil where they should, which Peng–Robinson misses. The published κ1 are not copied.

κ1 is zero (then κ = κ0) for components with a critical temperature below 25 °C: they are gases in most
flowsheets, and the κ1 term grows without limit above the critical point. It is also zero without vapour pressures.
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Any

from thermo import PRSV
from thermo.eos_mix import PRSVMIX

_REDUCED = (0.5, 0.6, 0.7, 0.8, 0.9, 0.95)
_LARGEST = 0.5
_GAS = 298.15


@lru_cache(maxsize=512)
def fitted_kappa1(Tc: float, Pc: float, omega: float, points: tuple[tuple[float, float], ...]) -> float:
    """Least squares of ln P over the points (T, P)."""
    from scipy.optimize import minimize_scalar

    def error(kappa1: float) -> float:
        total = 0.0
        for T, P in points:
            total += math.log(PRSV(Tc=Tc, Pc=Pc, omega=omega, kappa1=kappa1, T=T, P=P).Psat(T) / P) ** 2
        return total

    found = minimize_scalar(error, bounds=(-_LARGEST, _LARGEST), method="bounded", options={"xatol": 1e-6})
    return float(found.x) if abs(found.x) < 0.99 * _LARGEST else 0.0


def kappa1s(constants: Any, props: Any) -> list[float]:
    out = []
    for Tc, Pc, omega, vapor in zip(constants.Tcs, constants.Pcs, constants.omegas, props.VaporPressures):
        points = []
        if Tc > _GAS:
            for reduced in _REDUCED:
                P = vapor.T_dependent_property(reduced * Tc)
                if P and 0 < P < Pc:
                    points.append((reduced * Tc, float(P)))
        out.append(fitted_kappa1(Tc, Pc, omega, tuple(points)) if len(points) >= 3 else 0.0)
    return out


__all__ = ["PRSVMIX", "fitted_kappa1", "kappa1s"]
