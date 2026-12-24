"""Where methane hydrate is stable: pure methane, pure liquid water, hydrate-liquid-vapour boundary (T195, T1032).

Three-phase pressures at five temperatures, reported in "Measurement of methane solubility in pure water in
equilibrium with hydrate by using high-pressure optical capillary cell", Marine Chemistry,
https://www.sciencedirect.com/science/article/pii/S0304420318301932 (numerical facts only; no open licence is
stated there). Between two points ln(P) is linear in 1/T, the Clausius–Clapeyron form. No ice, salts, gas
mixtures, inhibitors or kinetics, and nothing outside the measured range.
"""

from __future__ import annotations

from math import exp, log
from typing import Any

from .core import Problem, answer, known, note, optional, q, warning

POINTS = ((273.15, 2.63e6), (278.15, 4.32e6), (283.15, 6.95e6), (288.15, 12.41e6), (293.15, 23.08e6))
T_RANGE = (POINTS[0][0], POINTS[-1][0])
P_RANGE = (POINTS[0][1], POINTS[-1][1])


def boundary_pressure(temperature: float) -> float:
    (ta, pa), (tb, pb) = next((a, b) for a, b in zip(POINTS, POINTS[1:]) if temperature <= b[0])
    return pa * exp(log(pb / pa) * (1 / temperature - 1 / ta) / (1 / tb - 1 / ta))


def boundary_temperature(pressure: float) -> float:
    (ta, pa), (tb, pb) = next((a, b) for a, b in zip(POINTS, POINTS[1:]) if pressure <= b[1])
    return 1 / (1 / ta + log(pressure / pa) / log(pb / pa) * (1 / tb - 1 / ta))


def methane_hydrate(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Boundary at the temperature, at the pressure, or both with the distance of the state from it (SI)."""
    known(request, ("temperature", "pressure"))
    t = optional(request, "temperature", low=T_RANGE[0], high=T_RANGE[1], closed=True)
    p = optional(request, "pressure", low=P_RANGE[0], high=P_RANGE[1], closed=True)
    if t is None and p is None:
        raise Problem("missing_spec", spec="temperature")
    values, issues = {}, []
    if t is not None:
        values["hydrate_pressure"] = q(boundary_pressure(t), "Pa")
    if p is not None:
        values["hydrate_temperature"] = q(boundary_temperature(p), "K")
    if t is not None and p is not None:
        margin = t - values["hydrate_temperature"]["value"]
        values["margin"] = q(margin, "K")
        issues.append(note("hydrate_free") if margin > 0 else warning("hydrate_stable"))
    curve = [T_RANGE[0] + (T_RANGE[1] - T_RANGE[0]) * k / 40 for k in range(41)]
    return answer(values, issues, columns={
        "temperature": {"unit": "K", "values": curve},
        "boundary": {"unit": "Pa", "values": [boundary_pressure(x) for x in curve]},
    })
