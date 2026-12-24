"""Ungassed agitator loads and motor sizing for a single common shaft (T214).

See Paul, Atiemo-Obeng and Kresta (eds.), Handbook of Industrial Mixing (Wiley,
2004), impeller Reynolds and power numbers: Re = rho N D² / mu, Np = P/(rho N³ D⁵),
and laminar Np = K/Re. The impellers' powers are additive, assuming negligible
interaction. There is no transition correlation: choose a measured power number
at operating conditions, or specify where to switch from K/Re to a supplied Np.

Request (SI): density (kg/m³), viscosity (Pa s), speed (rev/s), liquid_volume
(m³), impellers [{diameter (m), power_number and/or laminar_constant,
laminar_reynolds_max if both}], gear_efficiency, motor_efficiency, margin
(fractional reserve above load), motor_sizes (list of shaft output ratings in W).
With just a laminar constant, the caller selects laminar operation. Motor output
required = sum(P) (1 + margin) / gear_efficiency. Electrical input at that design
load divides again by motor_efficiency. The catalog size rates mechanical output.
Tip speed = pi N D, power density = sum(P)/liquid_volume, torque = P/(2 pi N).
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict
from typing import Any

from .adapter import Severity
from .diagrams import DiagramError, _issue


def _positive(value: Any, spec: str, *, minimum: float = 0, maximum: float | None = None,
              inclusive: bool = False) -> float:
    if (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
            or value < minimum or (value == minimum and not inclusive)
            or (maximum is not None and value > maximum)):
        raise DiagramError("out_of_range", target="agitator", spec=spec, min=minimum, max=maximum)
    return float(value)


def agitator(request: dict[str, Any]) -> dict[str, Any]:
    """Return the individual impeller loads and combined motor sizing in SI."""
    try:
        if not isinstance(request, dict):
            raise DiagramError("invalid_option", target="agitator", option="request")
        rho, mu, speed, volume = (_positive(request.get(k), k)
                                  for k in ("density", "viscosity", "speed", "liquid_volume"))
        gear, motor = (_positive(request.get(k), k, maximum=1) for k in ("gear_efficiency", "motor_efficiency"))
        margin = _positive(request.get("margin"), "margin", inclusive=True)
        impellers, sizes = request.get("impellers"), request.get("motor_sizes")
        if not isinstance(impellers, list) or not impellers:
            raise DiagramError("invalid_option", target="agitator", option="impellers")
        if not isinstance(sizes, list) or not sizes:
            raise DiagramError("invalid_option", target="agitator", option="motor_sizes")
        sizes = [_positive(size, "motor_sizes") for size in sizes]
        omega = 2 * math.pi * speed
        loads = []
        for impeller in impellers:
            if not isinstance(impeller, dict) or not {"power_number", "laminar_constant"} & impeller.keys():
                raise DiagramError("invalid_option", target="agitator", option="impellers")
            diameter = _positive(impeller.get("diameter"), "diameter")
            reynolds = rho * speed * diameter**2 / mu
            np = _positive(impeller["power_number"], "power_number") if "power_number" in impeller else None
            if "laminar_constant" in impeller:
                constant = _positive(impeller["laminar_constant"], "laminar_constant")
                if np is None or reynolds <= _positive(impeller.get("laminar_reynolds_max"), "laminar_reynolds_max"):
                    np = constant / reynolds
            power = np * rho * speed**3 * diameter**5
            loads.append({"reynolds": reynolds, "power_number": np, "power": power,
                          "tip_speed": math.pi * speed * diameter, "torque": power / omega})
        shaft = math.fsum(load["power"] for load in loads)
        required = shaft * (1 + margin) / gear
        size = min((size for size in sizes if size >= required), default=None)
        if size is None:
            raise DiagramError("out_of_range", target="agitator", spec="motor_output_required",
                               min=0, max=max(sizes))
        result = {"ok": True, "impellers": loads, "shaft_power": shaft, "power_per_volume": shaft / volume,
                  "shaft_torque": shaft / omega, "motor_output_required": required,
                  "motor_electrical_input": required / motor, "motor_size": size, "issues": []}
        json.dumps(result, allow_nan=False)
        return result
    except DiagramError as exc:
        code, params = exc.code, exc.params
    except (ArithmeticError, ValueError):
        code, params = "invalid_option", {"target": "agitator", "option": "request"}
    return {"ok": False, "issues": [asdict(_issue(Severity.ERROR, code, **params))]}
