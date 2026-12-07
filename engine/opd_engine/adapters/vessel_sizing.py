"""Preliminary vertical gas–liquid separator sizing in SI units.

Svrcek and Monnery, Design Two-Phase Separators Within the Right Limits,
Chemical Engineering Progress 89(10), 53–60 (1993), vertical gas capacity.
The cylindrical liquid hold-up uses the specified normal liquid level and H/D.
"""

from math import cbrt, isfinite, pi, sqrt


def vertical_separator(gas_flow: float, liquid_flow: float, gas_density: float, liquid_density: float,
                       k_factor: float, retention_time: float, height_ratio: float,
                       liquid_level: float) -> tuple[float, float, float, float]:
    """Diameter, straight-side height, normal liquid volume and gas velocity limit."""
    if not all(isfinite(x) and x > 0 for x in (gas_flow, liquid_flow, gas_density, liquid_density,
                                               k_factor, retention_time, height_ratio, liquid_level)):
        raise ValueError("separator sizing inputs must be finite and positive")
    if liquid_density <= gas_density or liquid_level >= 1:
        raise ValueError("separator sizing requires a denser liquid and a liquid level fraction below one")
    gas_limit = k_factor * sqrt((liquid_density - gas_density) / gas_density)
    gas_diameter = sqrt(4 * gas_flow / (pi * gas_limit))
    retention_diameter = cbrt(4 * liquid_flow * retention_time / (pi * height_ratio * liquid_level))
    diameter = max(gas_diameter, retention_diameter)
    height = height_ratio * diameter
    normal_liquid_volume = (pi / 4) * diameter**2 * height * liquid_level
    return diameter, height, normal_liquid_volume, gas_limit
