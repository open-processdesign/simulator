"""Check entered design limits and alarm settings against OPD results (T267).

Alarm management practice comes from EEMUA 191 and ISA-18.2. All setpoints
are supplied by the caller. This is a static comparison with one converged
snapshot, without alarm history, latching or a check of operator response.

`alarms(doc, request)` takes a `rows` list with one entry per node and variable.
Each row has `node` ({kind, id}), `variable`, and a `limits` object. The keys of
`limits` are design_min, low_low, low, normal_low, normal_high, high, high_high,
and design_max. Design and normal limits are SI numbers. An alarm is a record
with value and optional priority (organisation-defined text), setpoint_tag,
cause, consequence, operator_action, response_time (seconds), and deadband
(in the row's unit). The optional unit on a limit record must match the row.
Omitted priorities count separately as unassigned.

The row's unit is explicit. Temperature uses K, pressure Pa, and level m. For
flow, mol/s, kg/s and m3/s select the corresponding result field. Other variable
names on units select an exact result key with a supported OPD SI unit.
No specification or connected stream is substituted for a missing result.

Check adjacent supplied limits in order. Equality is allowed at the design
edges and between normal endpoints. Deadband moves the alarm's reset point
toward normal. Reaching the nearest normal boundary counts as overlap.
At the snapshot, the alarm trips at its setpoint. Design and normal edges are
inclusive. States prefer design excursions, then the outermost tripped alarm,
then excursions from the normal range. Signed margins are value minus lower
limits or upper limits minus value. A row with invalid limits cannot classify.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict
from math import isfinite
from typing import Any

from .adapter import Issue, Severity
from .hazop import _array, _node, _record, _text

_ORDER = ("design_min", "low_low", "low", "normal_low", "normal_high", "high", "high_high", "design_max")
_ALARMS = {"low_low": "LL", "low": "L", "high": "H", "high_high": "HH"}
_LOWER = _ORDER[:4]
_STANDARD = {"temperature": "K", "pressure": "Pa", "level": "m"}
_FLOWS = {"mol/s": "molar_flow", "kg/s": "mass_flow", "m3/s": "volumetric_flow"}
_UNIT_RESULTS = {
    "1", "K", "Pa", "Pa.s", "s", "m", "m2", "m3", "m/s", "m2/s", "m3/s",
    "mol", "mol/s", "mol/m3", "kg", "kg/s", "kg/mol", "kg/m3", "J", "J/kg",
    "J/mol", "J/mol/K", "J/K", "W", "W/K", "W/m2/K", "W/m/K", "N", "N/m", "Hz",
}


def _finite(value: Any) -> bool:
    try:
        return type(value) in (int, float) and isfinite(value)
    except OverflowError:
        return False


def _comparison(value: float, points: dict[str, float]) -> tuple[str, dict[str, float | None]]:
    margins = {}
    for field, point in points.items():
        margin = value - point if field in _LOWER else point - value
        margins[field] = margin if _finite(margin) else None

    candidates = (
        ("design_min", "outside_design"), ("design_max", "outside_design"),
        ("low_low", "LL"), ("high_high", "HH"), ("low", "L"), ("high", "H"),
        ("normal_low", "outside_normal"), ("normal_high", "outside_normal"),
    )
    for field, state in candidates:
        if field not in points:
            continue
        point = points[field]
        outside = value < point if field in _LOWER else value > point
        if outside or (field in _ALARMS and value == point):
            return state, margins
    return "normal", margins


def alarms(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Return validated rows, findings, and alarm counts by assigned priority."""
    try:
        doc = _record(doc, "doc")
        rows = _array(_record(request, "request").get("rows"), "rows")
        nodes = set()
        for kind, field in (("stream", "streams"), ("unit", "units")):
            for i, item in enumerate(_array(doc.get(field, []), field)):
                path = f"{field}[{i}]"
                nodes.add((kind, _text(_record(item, path).get("id"), f"{path}.id")))
        results = _record(doc["results"], "results") if doc.get("results") is not None else {}
        solved = results.get("converged") is True
        findings, checked = [], []
        issues = []
        seen = set()
        total, by_node = Counter(), {}
        unassigned = 0
        for i, entry in enumerate(rows):
            path = f"rows[{i}]"
            row = _record(entry, path)
            kind, node_id = _node(row.get("node"), f"{path}.node")
            variable = _text(row.get("variable"), f"{path}.variable")
            unit = _text(row.get("unit"), f"{path}.unit")
            key = kind, node_id, variable
            node = {"kind": kind, "id": node_id}
            ref = {"row_index": i, "node": node, "variable": variable}
            problems = []
            known = (kind, node_id) in nodes
            if not known:
                problems.append({"check": "unknown_node"})
            if key in seen:
                problems.append({"check": "duplicate_variable"})
            seen.add(key)
            if variable in _STANDARD:
                units = (_STANDARD[variable],)
            elif variable == "flow":
                units = tuple(_FLOWS)
            elif kind == "unit":
                units = _UNIT_RESULTS
            else:
                raise ValueError(f"{path}.variable")
            if unit not in units:
                problems.append({"check": "unit", "field": "unit", "unit": unit, "expected": sorted(units)})

            limits = _record(row.get("limits"), f"{path}.limits")
            if set(limits) - set(_ORDER):
                raise ValueError(f"{path}.limits")
            points, settings = {}, {}
            counts = by_node.setdefault((kind, node_id), {"by_priority": Counter(), "unassigned": 0})
            for field in _ORDER:
                if field not in limits:
                    continue
                limit_path = f"{path}.limits.{field}"
                alarm = field in _ALARMS
                raw = limits[field]
                detail = _record(raw, limit_path) if alarm or isinstance(raw, dict) else {"value": raw}
                point = detail.get("value")
                if not _finite(point):
                    raise ValueError(f"{limit_path}.value")
                option = {"value": float(point)}
                if "unit" in detail:
                    limit_unit = _text(detail["unit"], f"{limit_path}.unit")
                    option["unit"] = limit_unit
                    if limit_unit != unit:
                        problems.append({"check": "unit", "field": field, "unit": limit_unit, "expected": [unit]})
                settings[field] = option
                points[field] = option["value"]
                if not alarm:
                    continue
                for name in ("priority", "setpoint_tag", "cause", "consequence", "operator_action"):
                    if name in detail:
                        option[name] = _text(detail[name], f"{limit_path}.{name}", blank=name != "priority")
                for name in ("response_time", "deadband"):
                    if name in detail:
                        number = detail[name]
                        if not _finite(number) or number < 0:
                            issues.append(asdict(Issue(Severity.ERROR, "out_of_range", "issues.out_of_range",
                                                       params={"target": path, "spec": f"{field}.{name}",
                                                               "min": 0, "max": None})))
                        else:
                            option[name] = float(number)
                if not option.get("operator_action", "").strip():
                    problems.append({"check": "missing_operator_action", "field": field})
                priority = option.get("priority")
                if priority is None:
                    counts["unassigned"] += 1
                    unassigned += 1
                else:
                    counts["by_priority"][priority] += 1
                    total[priority] += 1

            ordered = list(points)
            for lower, upper in zip(ordered, ordered[1:]):
                strict = lower != "design_min" and upper != "design_max" and (lower, upper) != ("normal_low", "normal_high")
                if points[lower] > points[upper] or (strict and points[lower] == points[upper]):
                    problems.append({"check": "order", "lower": lower, "upper": upper, "strict": strict})
            for field in _ALARMS:
                if field not in settings:
                    continue
                lower = field in _LOWER
                edge = "normal_low" if lower else "normal_high"
                if edge in points and "deadband" in settings[field]:
                    gap = points[edge] - points[field] if lower else points[field] - points[edge]
                    if settings[field]["deadband"] >= gap:
                        problems.append({"check": "deadband_overlaps_normal", "field": field, "boundary": edge})

            value, state, margins = None, "missing", {}
            if solved and known:
                field = "streams" if kind == "stream" else "units"
                bucket = _record(results.get(field, {}), f"results.{field}")
                result = _record(bucket.get(node_id, {}), f"results.{field}.{node_id}")
                quantity = result.get(_FLOWS.get(unit) if variable == "flow" else variable)
                if quantity is not None:
                    quantity = _record(quantity, f"results.{field}.{node_id}.{variable}")
                    result_unit = _text(quantity.get("unit"), f"results.{field}.{node_id}.{variable}.unit")
                    if result_unit != unit:
                        problems.append({"check": "unit", "field": "result", "unit": result_unit, "expected": [unit]})
                    elif _finite(quantity.get("value")):
                        value = float(quantity["value"])
            if any(p["check"] in ("order", "unit", "duplicate_variable") for p in problems):
                state = "invalid"
            elif value is not None:
                state, margins = _comparison(value, points)
            findings.extend({**ref, **problem} for problem in problems)
            checked.append({**ref, "unit": unit, "limits": settings, "value": value,
                            "state": state, "margins": margins})
        if issues:
            return {"ok": False, "issues": issues}
        return {"ok": True, "issues": [], "solved": solved, "rows": checked, "findings": findings,
                "priority_counts": {
                    "total": {"by_priority": dict(total), "unassigned": unassigned},
                    "by_node": [{"node": {"kind": kind, "id": node_id}, "by_priority": dict(counts["by_priority"]),
                                 "unassigned": counts["unassigned"]} for (kind, node_id), counts in by_node.items()],
                }}
    except ValueError as exc:
        return {"ok": False, "issues": [asdict(Issue(
            Severity.ERROR, "invalid_option", "issues.invalid_option",
            params={"target": "alarms", "option": str(exc)},
        ))]}
