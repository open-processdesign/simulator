"""Single-contaminant water targets on a constant aqueous mass-flow basis.

Wang & Smith, "Wastewater minimisation", Chemical Engineering Science 49
(1994), 981–1006. Spread each fixed mass-transfer load linearly between its
limiting inlet and outlet concentrations. The limiting composite curve
accumulates these loads. Fixed-flow sources and sinks enter the same interval
problem as credits and demands of flow times the positive concentration gap.
The cumulative capacity must meet demand at every breakpoint. Beyond the last
breakpoint the net flow constraint maintains feasibility.

Request fields (all flows and loads in kg/s, concentrations as mass fractions):
operations [{load, inlet_max, outlet_max}], sources [{flow, concentration}],
sinks [{flow, concentration}] (maximum sink inlet quality), fresh_concentration
(default zero), regeneration_concentration (optional outlet quality), and
contaminants (optional list of exactly one name). Lists default to empty.
The baseline feeds operations and sinks separately with fresh water and discards
fixed sources. It is unavailable if the fresh supply is too contaminated.

Targets allow unrestricted mixing, splitting and reuse. Regeneration recycles
water at its specified quality with no water loss. Fixed-flow problems can
treat only the declared sources. Fixed-load problems model regeneration at a
common water pool and allow blending there. Removed contaminant is a separate
load, with no reject water model. Targets minimize fresh flow first, then
regeneration flow. Fixed flow sinks consume water from this boundary. The
constant-flow approximation neglects the change in bulk flow from contaminant
exchange. Targets do not specify a piping network.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict
from typing import Any

from .adapter import Severity
from .diagrams import DiagramError, _issue


def _number(value: Any, spec: str, maximum: float | None = None) -> float:
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or value < 0 or (maximum is not None and value > maximum)):
        raise DiagramError("out_of_range", target="water", spec=spec, min=0, max=maximum)
    return float(value)


def _rows(request: dict[str, Any], key: str, *fields: tuple[str, float | None]) -> list[tuple]:
    rows = request.get(key, [])
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise DiagramError("invalid_option", target="water", option=key)
    return [tuple(_number(row.get(name), name, limit) for name, limit in fields) for row in rows]


def _target(points: list[dict], fresh: float, net_flow: float,
            regeneration: float | None = None) -> dict | None:
    fresh_flow, pinch = max(net_flow, 0.0), None
    for point in points:
        c, demand = point["concentration"], point["net_load"]
        if regeneration is not None and c > regeneration:
            continue
        if c <= fresh:
            if demand > 0:
                return None
        elif demand > 0:
            candidate = demand / (c - fresh)
            if candidate >= fresh_flow:
                fresh_flow, pinch = candidate, c

    regenerated, regeneration_pinch = 0.0, None
    cascade = []
    for point in points:
        c = point["concentration"]
        gap = fresh_flow * max(c - fresh, 0.0) - point["net_load"]
        if regeneration is not None and c > regeneration and gap < 0:
            candidate = -gap / (c - regeneration)
            if candidate >= regenerated:
                regenerated, regeneration_pinch = candidate, c
        cascade.append(gap)
    if regeneration is not None:
        cascade = [gap + regenerated * max(p["concentration"] - regeneration, 0.0)
                   for p, gap in zip(points, cascade)]
    return {"fresh_water": fresh_flow, "wastewater": max(fresh_flow - net_flow, 0.0),
            "pinch_concentration": pinch if pinch is not None else regeneration_pinch,
            "regenerated_water": regenerated, "regeneration_pinch_concentration": regeneration_pinch,
            "capacity_surplus": cascade}


def _fixed_regeneration(points: list[dict], sources: list[tuple], fresh: float,
                        net_flow: float, regen: float) -> dict | None:
    # Treating the dirtiest source first maximizes the capacity gain at every
    # concentration for the same treated flow. Full treatment bounds fresh use.
    eligible = sorted(((f, c) for f, c in sources if f and c > regen),
                      key=lambda source: source[1], reverse=True)
    gains = [[(flow, max(p["concentration"] - regen, 0) - max(p["concentration"] - c, 0))
              for flow, c in eligible] for p in points]
    upgraded = [dict(p, net_load=p["sink_demand"] - math.fsum(
        f * max(p["concentration"] - min(c, regen), 0) for f, c in sources)) for p in points]
    target = _target(upgraded, fresh, net_flow)
    if target is None:
        return None
    treated, pinch = 0.0, None
    for p, row in zip(points, gains):
        deficit = p["net_load"] - target["fresh_water"] * max(p["concentration"] - fresh, 0)
        required = 0.0
        for flow, gain in row:
            if deficit <= 0 or gain <= 0:
                break
            used = min(flow, deficit / gain)
            required += used
            deficit -= used * gain
        if required > treated:
            treated, pinch = required, p["concentration"]
    surplus = []
    for p, row in zip(points, gains):
        remainder = treated
        capacity = target["fresh_water"] * max(p["concentration"] - fresh, 0) - p["net_load"]
        for flow, gain in row:
            used = min(flow, remainder)
            capacity += used * gain
            remainder -= used
        surplus.append(capacity)
    target.update(regenerated_water=treated, regeneration_pinch_concentration=pinch,
                  capacity_surplus=surplus)
    if target["pinch_concentration"] is None:
        target["pinch_concentration"] = pinch
    return target


def _calculate(request: dict[str, Any]) -> dict[str, Any]:
    contaminants = request.get("contaminants", ["contaminant"])
    if (not isinstance(contaminants, list) or len(contaminants) != 1
            or not isinstance(contaminants[0], str) or not contaminants[0]):
        raise DiagramError("invalid_option", target="water", option="contaminants")
    operations = _rows(request, "operations", ("load", None), ("inlet_max", 1), ("outlet_max", 1))
    sources = _rows(request, "sources", ("flow", None), ("concentration", 1))
    sinks = _rows(request, "sinks", ("flow", None), ("concentration", 1))
    if not (operations or sources or sinks):
        raise DiagramError("missing_spec", target="water", spec="operations or sources/sinks")
    if any(outlet < inlet or (load > 0 and outlet == inlet) for load, inlet, outlet in operations):
        raise DiagramError("invalid_option", target="water", option="outlet_max")
    fresh = _number(request.get("fresh_concentration", 0), "fresh_concentration", 1)
    regen = (_number(request["regeneration_concentration"], "regeneration_concentration", 1)
             if "regeneration_concentration" in request else None)
    levels = {0.0, fresh, *(c for _, c in sources + sinks),
              *(c for _, inlet, outlet in operations for c in (inlet, outlet))}
    if regen is not None:
        levels.add(regen)

    points = []
    for c in sorted(levels):
        load = math.fsum(m * ((min(c, b) - a) / (b - a)) for m, a, b in operations if m and c > a)
        demand = math.fsum(f * max(c - x, 0.0) for f, x in sinks)
        supply = math.fsum(f * max(c - x, 0.0) for f, x in sources)
        points.append({"concentration": c, "load": load, "sink_demand": demand,
                       "source_capacity": supply, "net_load": math.fsum((load, demand, -supply))})
    intervals = [{"lower": a["concentration"], "upper": b["concentration"],
                  "load": b["load"] - a["load"], "net_load": b["net_load"] - a["net_load"]}
                 for a, b in zip(points, points[1:])]
    source_flow = math.fsum(f for f, _ in sources)
    sink_flow = math.fsum(f for f, _ in sinks)
    net_flow = sink_flow - source_flow
    direct = _target(points, fresh, net_flow)
    regenerated = None
    if regen is not None:
        if any(m for m, _, _ in operations):
            regenerated = _target(points, fresh, net_flow, regen)
        else:
            regenerated = _fixed_regeneration(points, sources, fresh, net_flow, regen)
    baseline = None
    if (all(not m or fresh <= a for m, a, _ in operations)
            and all(not f or fresh <= c for f, c in sinks)):
        once_through = math.fsum(m / (b - fresh) for m, _, b in operations if m)
        baseline = {"fresh_water": once_through + sink_flow, "wastewater": once_through + source_flow}

    # With no fixed sources or sinks, the terminal pool can be mixed before the
    # wastewater split and regeneration, giving an explicit contaminant balance.
    if not (sources or sinks):
        load = points[-1]["load"]
        for target in (direct, regenerated):
            if target is None:
                continue
            f, r = target["fresh_water"], target["regenerated_water"]
            incoming = math.fsum((load, f * fresh))
            mixed = (incoming + r * (regen or 0.0)) / (f + r) if f + r else None
            target.update(wastewater_concentration=mixed if f else None,
                          wastewater_load=f * mixed if f else 0.0,
                          removed_load=r * (mixed - regen) if r else 0.0)

    issues = []
    ok = direct is not None or regenerated is not None
    if direct is None or (regen is not None and regenerated is None):
        option = "direct_reuse" if direct is None else "regeneration_reuse"
        issues.append(asdict(_issue(Severity.WARNING if ok else Severity.ERROR, "invalid_option",
                                    target="water", option=option)))
    return {"ok": ok, "contaminant": contaminants[0], "direct_reuse": direct,
            "regeneration_reuse": regenerated, "without_reuse": baseline,
            "intervals": intervals, "composite_curve": points, "issues": issues}


def water_targets(request: dict[str, Any]) -> dict[str, Any]:
    """Calculate single-contaminant freshwater and wastewater targets in kg/s."""
    try:
        if not isinstance(request, dict):
            raise DiagramError("invalid_option", target="water", option="request")
        result = _calculate(request)
        json.dumps(result, allow_nan=False)
        return result
    except DiagramError as exc:
        code, params = exc.code, exc.params
    except (ArithmeticError, ValueError):
        code, params = "out_of_range", {"target": "water", "spec": "flow or load", "min": 0, "max": None}
    return {"ok": False, "issues": [asdict(_issue(Severity.ERROR, code, **params))]}
