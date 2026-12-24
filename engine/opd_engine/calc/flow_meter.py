"""Flow meters with a pressure difference: orifice, nozzle and venturi tube (T466), SI.

    {"solve_for": "flow" | "pressure_difference" | "bore", "meter", "taps" of an orifice, "fluid": "liquid" | "gas",
     "pipe_diameter", "bore", "mass_flow", "pressure_difference", "inlet_pressure", "density" at the inlet, "viscosity",
     "isentropic_exponent" of a gas, "discharge_coefficient" of a calibrated meter}

    m = C ε/√(1 − β⁴) · π/4 d² √(2 ρ₁ ΔP)

C by Reader-Harris and Gallagher for orifices, and the equations and constants of ISO 5167-3 and -4 for the other meters; ε for
gases by the same standards; lasting pressure loss of parts 2 to 4 (`fluids`, MIT). The limits of use are those that `fluids` and the
standards state: outside them the tool warns and still calculates. Straight pipe before the meter is not checked.
"""

from __future__ import annotations

import math
from typing import Any

from .core import Problem, answer, choice, known, number, optional, q, warning

METERS = {"orifice": "ISO 5167 orifice", "nozzle": "ISA 1932 nozzle", "venturi_machined": "machined convergent venturi tube", "venturi_cast": "as cast convergent venturi tube",
          "venturi_welded": "rough welded convergent venturi tube"}
_LIMITS = {"nozzle": (0.05, 0.5, 0.3, 0.8, 1e4), "venturi_machined": (0.05, 0.25, 0.4, 0.75, 2e5), "venturi_cast": (0.1, 0.8, 0.3, 0.75, 2e5), "venturi_welded": (0.2, 1.2, 0.4, 0.7, 2e5)}  # D, β, Re
_TAPS = {"corner": "corner", "flange": "flange", "d_and_half": "D"}


def flow_meter(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    from fluids.flow_meter import differential_pressure_meter_C_epsilon, differential_pressure_meter_dP
    from scipy.optimize import brentq

    known(request, ("solve_for", "meter", "taps", "fluid", "pipe_diameter", "bore", "mass_flow", "pressure_difference", "inlet_pressure", "density", "viscosity", "isentropic_exponent", "discharge_coefficient"))
    unknown, meter = choice(request, "solve_for", ("flow", "pressure_difference", "bore"), "flow"), choice(request, "meter", METERS, "orifice")
    gas = choice(request, "fluid", ("liquid", "gas"), "liquid") == "gas"
    D, P1, rho, mu = (number(request, n) for n in ("pipe_diameter", "inlet_pressure", "density", "viscosity"))
    k = number(request, "isentropic_exponent", None if gas else 1.3, low=1.0)
    fixed = optional(request, "discharge_coefficient", high=1.2)
    kind, taps = METERS[meter], _TAPS[choice(request, "taps", _TAPS, "corner")] if meter == "orifice" else None

    def coefficients(d: float, m: float, drop: float) -> tuple[float, float]:
        return differential_pressure_meter_C_epsilon(D=D, D2=d, m=m, P1=P1, P2=P1 - drop, rho=rho, mu=mu, k=k, meter_type=kind, taps=taps, C_specified=fixed, epsilon_specified=None if gas else 1.0)

    def flow(d: float, drop: float) -> float:
        m = 0.6 * math.pi / 4 * d * d * math.sqrt(2 * rho * drop)
        for _ in range(100):
            C, eps = coefficients(d, m, drop)
            new = C * eps / math.sqrt(1 - (d / D) ** 4) * math.pi / 4 * d * d * math.sqrt(2 * rho * drop)
            if abs(new - m) < 1e-13 * new:
                return new
            m = new
        return m

    if unknown != "bore":
        d = number(request, "bore")
        if d >= 0.999 * D:
            raise Problem("meter_bore")
    if unknown != "flow":
        m = number(request, "mass_flow")
    if unknown != "pressure_difference":
        drop = number(request, "pressure_difference")
        if drop >= P1:
            raise Problem("meter_pressure")
    if unknown == "flow":
        m = flow(d, drop)
    elif unknown == "bore":
        gap = lambda x: flow(x, drop) / m - 1  # noqa: E731
        low, high = 0.02 * D, 0.98 * D
        if not gap(low) < 0 < gap(high):
            raise Problem("meter_no_solution")
        d = float(brentq(gap, low, high, xtol=1e-12 * D, rtol=1e-13))
    else:
        gap = lambda x: flow(d, x) / m - 1  # noqa: E731
        low, high = 1e-6 * P1, (0.7 if gas else 0.9999) * P1
        if not gap(low) < 0 < gap(high):
            raise Problem("meter_no_solution")
        drop = float(brentq(gap, low, high, xtol=1e-9 * P1, rtol=1e-13))
    C, eps = coefficients(d, m, drop)
    beta, Re = d / D, 4 * m / (math.pi * D * mu)
    outside = []
    if meter == "orifice":
        least = max(5000.0, 170000 * beta**2 * D) if taps == "flange" else (5000.0 if beta <= 0.56 else 16000 * beta**2)
        limits = (0.05, 1.0, 0.1, 0.75, least)
        if d < 0.0125:
            outside.append("d")
        if drop > 250e3:
            outside.append("ΔP")
    else:
        limits = _LIMITS[meter]
    outside += [name for name, bad in (("D", not limits[0] <= D <= limits[1]), ("β", not limits[2] <= beta <= limits[3]), ("Re", Re < limits[4])) if bad]
    if gas and (P1 - drop) / P1 < 0.75:
        outside.append("P₂/P₁")
    issues = [warning("meter_outside_range", names=", ".join(outside))] if outside else []
    loss = differential_pressure_meter_dP(D=D, D2=d, P1=P1, P2=P1 - drop, C=C, meter_type=kind)
    curve = [drop * j / 40 for j in range(1, 41)]
    return answer(
        {"mass_flow": q(m, "kg/s"), "volume_flow": q(m / rho, "m3/s"), "pressure_difference": q(drop, "Pa"), "bore": q(d, "m"), "beta": q(beta, "1"), "discharge_coefficient": q(C, "1"),
         "expansibility": q(eps, "1"), "reynolds": q(Re, "1"), "lasting_loss": q(loss, "Pa"), "pipe_velocity": q(4 * m / (math.pi * D * D * rho), "m/s")}, issues,
        {"drop": {"unit": "Pa", "values": curve}, "flow_curve": {"unit": "kg/s", "values": [flow(d, x) for x in curve]}})
