"""Volume of a pure saturated liquid between the end of its correlation and the critical point (T1300).

The correlations of `chemicals` end at 0.9 T_c. Extrapolated they are 3 to 4 % too heavy at 0.95 T_c and 20 % at 0.99 T_c. From the end of the
correlation, T_0, the density follows

    ρ(T) = ρ_c + (ρ(T_0) − ρ_c) · ((T_c − T)/(T_c − T_0))^β

This is the leading term of the coexistence curve near the critical point (Guggenheim, J. Chem. Phys. 13 (1945) 253, has β = 1/3 for the
difference of the two densities). β is not taken from a table: it makes the curve leave the correlation with the slope that this has at T_0.
Against the reference equations of 14 fluids β comes out at 0.36 to 0.41 and the density within 1.1 % up to 0.97 T_c.
"""

from __future__ import annotations

from typing import Any

_LOWEST_END = 0.85  # T_0/T_c: a correlation that ends earlier says too little about the slope
_BETA = (0.25, 0.50)


def molar_volume(correlation: Any, T: float, Tc: float | None, Vc: float | None) -> float | None:
    """m³/mol of the correlation (`VolumeLiquid` of thermo), continued to the critical volume above its range."""
    plain = correlation.T_dependent_property(T)
    end = correlation.T_limits.get(correlation.method, (0.0, 0.0))[1]
    if not plain or not Tc or not Vc or not _LOWEST_END * Tc <= end < T < Tc:
        return plain
    h = 0.005 * Tc
    volumes = [correlation.T_dependent_property(t) for t in (end, end - h)]
    if not all(volumes):
        return plain
    rho, lower = (1 / v for v in volumes)
    rest = rho - 1 / Vc
    if rest <= 0:
        return plain
    # the slope in the middle of the step, with the distances taken there
    beta = (lower - rho) / h * (Tc - end + h / 2) / ((rho + lower) / 2 - 1 / Vc)
    beta = min(max(beta, _BETA[0]), _BETA[1])
    return 1 / (1 / Vc + rest * ((Tc - T) / (Tc - end)) ** beta)
