"""Water pinch: minimum fresh water of fixed-load operations with one contaminant (T256).

`water_pinch(request)` takes (SI; concentrations as mass fractions, loads in kg/s):

    {"operations": [{"name", "load", "inlet_max", "outlet_max"}, ...], "fresh_concentration": 0}

Limiting composite curve of Wang and Smith, Chem. Eng. Sci. 49 (1994) 981: every operation picks up
its load between its limiting inlet and outlet concentrations, so its limiting water flow is
load/(C_out − C_in). Between successive concentrations the loads of the operations that span the
interval add up. The fresh water target is the steepest supply line that stays below the curve:

    f = max over C of  cumulative load(C) / (C − C_w),

taken at the concentrations of the curve above the fresh water's C_w. That concentration is the
pinch. With no water lost, the waste water equals the fresh water. Without reuse each operation
takes fresh water to its outlet limit, Σ load/(C_out − C_w). Regeneration, several contaminants and
fixed-flow operations are not covered.
"""

from __future__ import annotations

import math
from typing import Any

from .diagrams import DiagramError, _issue
from .adapter import Issue, Severity, Target


def _q(value: float, unit: str) -> dict[str, Any]:
    return {"value": value, "unit": unit}


def limiting_composite(operations: list[dict[str, float]]) -> list[tuple[float, float]]:
    """Points (concentration, cumulative load in kg/s) of the limiting composite curve."""
    levels = sorted({o["inlet_max"] for o in operations} | {o["outlet_max"] for o in operations})
    points, total = [(levels[0], 0.0)], 0.0
    for low, high in zip(levels, levels[1:]):
        flow = math.fsum(o["load"] / (o["outlet_max"] - o["inlet_max"]) for o in operations
                         if o["inlet_max"] <= low and o["outlet_max"] >= high)
        total += flow * (high - low)
        points.append((high, total))
    return points


def _calculate(request: dict[str, Any]) -> dict[str, Any]:
    raw = request.get("operations")
    if not isinstance(raw, list) or not raw:
        raise DiagramError("water_pinch_need_operations")
    cw = request.get("fresh_concentration", 0.0)
    if isinstance(cw, bool) or not isinstance(cw, (int, float)) or not 0 <= cw < 1:
        raise DiagramError("out_of_range", target="water_pinch", spec="fresh_concentration", min=0, max=1)
    operations = []
    for k, o in enumerate(raw):
        name = str((o or {}).get("name") or f"{k + 1}") if isinstance(o, dict) else f"{k + 1}"
        values = {}
        for field in ("load", "inlet_max", "outlet_max"):
            v = o.get(field) if isinstance(o, dict) else None
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
                raise DiagramError("out_of_range", target=name, spec=field, min=0, max=None)
            values[field] = float(v)
        if values["load"] <= 0 or values["outlet_max"] <= values["inlet_max"] or values["outlet_max"] >= 1:
            raise DiagramError("water_pinch_bad_operation", target=name)
        if values["outlet_max"] <= cw:
            raise DiagramError("water_pinch_fresh_too_dirty", target=name)
        operations.append({"name": name, **values})
    curve = limiting_composite(operations)
    candidates = [(load / (c - cw), c) for c, load in curve if c > cw]
    fresh, pinch = max(candidates)
    no_reuse = math.fsum(o["load"] / (o["outlet_max"] - max(cw, 0.0)) for o in operations)
    load = curve[-1][1]
    # Such an operation cannot be fed within its inlet limit, whatever the flow.
    issues = [Issue(Severity.WARNING, "water_pinch_fresh_above_inlet", "issues.water_pinch_fresh_above_inlet", Target("unit", o["name"]),
                    {"target": o["name"]}) for o in operations if o["inlet_max"] < cw]
    return {"ok": True, "values": {
        "fresh_water": _q(fresh, "kg/s"), "waste_water": _q(fresh, "kg/s"), "pinch": _q(pinch, "1"),
        "total_load": _q(load, "kg/s"), "no_reuse": _q(no_reuse, "kg/s"), "saving": _q(1 - fresh / no_reuse, "1"),
        "outlet_concentration": _q(cw + load / fresh, "1")},
        "water_pinch": {"curve": [{"concentration": c, "load": m} for c, m in curve],
                        "supply": [{"concentration": cw, "load": 0.0}, {"concentration": cw + load / fresh, "load": load}],
                        "operations": [{"name": o["name"], "limiting_flow": o["load"] / (o["outlet_max"] - o["inlet_max"]),
                                        "region": "below" if o["outlet_max"] <= pinch else "above" if o["inlet_max"] >= pinch else "across"}
                                       for o in operations]},
        "issues": issues}


def water_pinch(request: dict[str, Any]) -> dict[str, Any]:
    """Fresh water target and pinch; never raises for bad input."""
    try:
        return _calculate(request)
    except DiagramError as exc:
        return {"ok": False, "values": {}, "water_pinch": {"curve": [], "supply": [], "operations": []},
                "issues": [_issue(Severity.ERROR, exc.code, **exc.params)]}
