"""Single-phase pressure equipment correlations in SI."""

import math

from fluids.friction import friction_factor
from scipy.integrate import solve_ivp


def pipe_friction(mass_flow: float, density: float, viscosity: float,
                  length: float, diameter: float, roughness: float) -> tuple[float, float, float, float]:
    """Darcy–Weisbach friction loss, velocity, Reynolds number and Darcy factor."""
    velocity = mass_flow / (density * math.pi * diameter**2 / 4)
    reynolds = density * velocity * diameter / viscosity
    factor = friction_factor(Re=reynolds, eD=roughness / diameter)
    drop = factor * length / diameter * density * velocity**2 / 2
    return drop, velocity, reynolds, factor


def polytropic_enthalpy(inlet_h, inlet_p, outlet_p, efficiency, vapor_volume):
    """Integrate ηₚ dh = V dp with constant differential efficiency.

    Volumes follow the gas model at each pressure and enthalpy. See
    https://doi.org/10.3390/en17133260 for the differential efficiency definition.
    """
    log_ratio = math.log(outlet_p / inlet_p)
    if log_ratio == 0:
        return inlet_h

    def slope(log_pressure_ratio, enthalpy):
        pressure = inlet_p * math.exp(log_pressure_ratio)
        return [pressure * vapor_volume(pressure, float(enthalpy[0])) / efficiency]

    solved = solve_ivp(slope, (0, log_ratio), [inlet_h], rtol=1e-7, atol=1e-5)
    if not solved.success:
        raise ValueError("polytropic enthalpy integration failed")
    return float(solved.y[0, -1])
