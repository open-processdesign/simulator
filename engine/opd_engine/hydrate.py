"""Pure methane + pure liquid water, hydrate-liquid-vapor boundary.

https://www.sciencedirect.com/science/article/pii/S0304420318301932
Three-phase pressures reported for the solubility measurements. Use local
linear interpolation in ln(P) against 1/T. No ice, salts, gas mixtures,
inhibitors, kinetics or predictions of the onset of plugging.
"""
from math import exp, log, isfinite

POINTS = ((273.15, 2.63e6), (278.15, 4.32e6), (283.15, 6.95e6),
          (288.15, 12.41e6), (293.15, 23.08e6))


def methane_water(*, temperature=None, pressure=None):
    """Return boundary at T or P. If both given report actual minus equilibrium P."""
    if temperature is None and pressure is None:
        raise ValueError("Specify temperature in K or pressure in Pa")
    if pressure is not None and not (isfinite(pressure) and pressure > 0):
        raise ValueError("Expected positive absolute pressure")
    inverse = temperature is None
    for (ta, pa), (tb, pb) in zip(POINTS, POINTS[1:]):
        if inverse:
            if not pa <= pressure <= pb:
                continue
            p = pressure
            t = 1/(1/ta + log(p/pa)/log(pb/pa)*(1/tb-1/ta))
        else:
            if not ta <= temperature <= tb:
                continue
            t = temperature
            p = pa * exp(log(pb/pa)*(1/t-1/ta)/(1/tb-1/ta))
        return {"temperature_K": t, "pressure_Pa": p,
                "temperature_range_K": [POINTS[0][0], POINTS[-1][0]],
                "pressure_range_Pa": [POINTS[0][1], POINTS[-1][1]],
                "delta_pressure_Pa": None if inverse or pressure is None else pressure-p,
                "source": "https://www.sciencedirect.com/science/article/pii/S0304420318301932",
                "licence": "Published numerical facts only, no open licence stated",
                "basis": "tabulated" if t in dict(POINTS) else "interpolated",
                "system": "CH4-H2O", "phases": ["hydrate", "liquid_water", "vapor"]}
    raise ValueError("Outside the measured methane-water boundary")
