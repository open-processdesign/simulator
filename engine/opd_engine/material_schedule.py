"""Join entered materials records with a converged OPD snapshot (T284).

Pass {"rows": [...]} with one row per node (kind and ID) and part (shell,
tube, internals, gasket or piping). Supply material, grade, corrosion_allowance
in m, upper design_temperature in K, design_pressure in absolute Pa, and
status (proposed, checked, approved). Optional lining_or_coating and name are
text, date is YYYY-MM-DD, and a reference needs document, edition and either
clause or page (text).

Like the OPD equipment and line lists (D156), use the stream itself or all
streams directly connected to a unit. Report extrema over available values,
the union of positive mole-fraction component IDs and the distinct phase
classifications using the line-list vapour-fraction thresholds. Missing
quantities are null. Feed and product nodes may be referenced but need no row.
Later rows for the same node and part are duplicates. Open points are the
schedule findings. This snapshot displays user selections and makes no
material recommendation, compatibility judgment or reference verification.
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from .adapter import Issue, Severity
from .alarms import _finite
from .hazop import _array, _date, _node, _record, _text

_PARTS = ("shell", "tube", "internals", "gasket", "piping")
_STATUSES = ("proposed", "checked", "approved")
_NUMBERS = ("corrosion_allowance", "design_temperature", "design_pressure")
_REFERENCE = ("document", "edition", "clause", "page")


def _quantity(result: dict, field: str, unit: str) -> float | None:
    if field not in result:
        return None
    path = f"results.streams.{field}"
    quantity = _record(result[field], path)
    value = quantity.get("value")
    if quantity.get("unit") != unit or not _finite(value):
        raise ValueError(path)
    return value


def _service(stream_ids: list[str], streams: dict) -> dict | None:
    temperatures, pressures = [], []
    components, phases = set(), set()
    available = False
    for stream_id in stream_ids:
        if stream_id not in streams:
            continue
        available = True
        result = _record(streams[stream_id], f"results.streams.{stream_id}")
        temperature = _quantity(result, "temperature", "K")
        pressure = _quantity(result, "pressure", "Pa")
        vf = _quantity(result, "vapor_fraction", "1")
        if temperature is not None:
            temperatures.append(temperature)
        if pressure is not None:
            pressures.append(pressure)
        if vf is not None:
            if not 0 <= vf <= 1:
                raise ValueError("results.streams.vapor_fraction")
            phases.add("liquid" if vf <= 1e-9 else "vapour" if vf >= 1 - 1e-9 else "two_phase")
        path = f"results.streams.{stream_id}.mole_fractions"
        for component, fraction in _record(result.get("mole_fractions", {}), path).items():
            component = _text(component, path)
            if not _finite(fraction) or not 0 <= fraction <= 1:
                raise ValueError(path)
            if fraction > 0:
                components.add(component)
    if not available:
        return None
    return {"temperature_min": min(temperatures, default=None),
            "temperature_max": max(temperatures, default=None),
            "pressure_max": max(pressures, default=None),
            "components": sorted(components), "phases": sorted(phases)}


def material_schedule(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Return entered rows, service conditions, status counts and open points."""
    try:
        doc = _record(doc, "doc")
        entries = _array(_record(request, "request").get("rows", []), "rows")
        nodes, equipment = {}, []
        for kind, field in (("unit", "units"), ("stream", "streams")):
            for index, item in enumerate(_array(doc.get(field, []), field)):
                path = f"{field}[{index}]"
                item = _record(item, path)
                node_id = _text(item.get("id"), f"{path}.id")
                key = kind, node_id
                if key in nodes:
                    raise ValueError(f"{path}.id")
                if kind == "unit":
                    nodes[key] = []
                    if item.get("type") not in ("feed", "product"):
                        equipment.append(key)
                else:
                    nodes[key] = [node_id]
                    connected = {_text(_record(item.get(end), f"{path}.{end}").get("unit"),
                                       f"{path}.{end}.unit") for end in ("from", "to")}
                    for unit_id in connected:
                        if ("unit", unit_id) in nodes:
                            nodes["unit", unit_id].append(node_id)

        results = _record(doc["results"], "results") if doc.get("results") is not None else {}
        solved = results.get("converged") is True
        streams = _record(results.get("streams", {}), "results.streams") if solved else {}
        counts = dict.fromkeys(_STATUSES, 0)
        rows, open_points = [], []
        seen, service_by_node = set(), {}
        for index, entry in enumerate(entries):
            path = f"rows[{index}]"
            row = _record(entry, path)
            key = _node(row.get("node"), f"{path}.node")
            node = {"kind": key[0], "id": key[1]}
            part, status = row.get("part"), row.get("status")
            if part not in _PARTS:
                raise ValueError(f"{path}.part")
            if status not in _STATUSES:
                raise ValueError(f"{path}.status")
            counts[status] += 1
            detail = {field: _text(row.get(field), f"{path}.{field}", blank=field == "grade")
                      for field in ("material", "grade")}
            for field in ("lining_or_coating", "name"):
                detail[field] = _text(row.get(field, ""), f"{path}.{field}", blank=True)
            for field in _NUMBERS:
                value = row.get(field)
                if not _finite(value) or value < 0 or (field != "corrosion_allowance" and value == 0):
                    raise ValueError(f"{path}.{field}")
                detail[field] = value

            day = row.get("date")
            if day is not None:
                _date(day, f"{path}.date")
            reference = _record(row.get("reference", {}), f"{path}.reference")
            reference = {field: _text(reference.get(field, ""), f"{path}.reference.{field}", blank=True)
                         for field in _REFERENCE}
            if key not in service_by_node:
                service_by_node[key] = _service(nodes.get(key, []), streams)
            service = service_by_node[key]
            part_key = key, part
            complete_ref = (reference["document"].strip() and reference["edition"].strip()
                            and (reference["clause"].strip() or reference["page"].strip()))
            for check, present in (
                ("unknown_node", key not in nodes),
                ("duplicate_row", part_key in seen),
                ("missing_reference", not complete_ref),
                ("missing_approval", status == "approved" and (not detail["name"].strip() or day is None)),
            ):
                if present:
                    open_points.append({"check": check, "row_index": index, "node": node})
            seen.add(part_key)

            if service is not None:
                for field, limit in (("design_temperature", "temperature_max"), ("design_pressure", "pressure_max")):
                    maximum = service[limit]
                    if maximum is not None and detail[field] < maximum:
                        open_points.append({"check": f"{field}_below_service", "row_index": index, "node": node,
                                            "design": detail[field], "service": maximum})
            rows.append({"node": node, "part": part, **detail, "reference": reference, "status": status,
                         "date": day, "service": service})
        covered = {key for key, _ in seen}
        open_points.extend({"check": "unit_without_row", "node": {"kind": kind, "id": node_id}}
                           for kind, node_id in equipment if (kind, node_id) not in covered)
        return {"ok": True, "issues": [], "solved": solved, "rows": rows,
                "summary": {"rows_by_status": counts}, "open_points": open_points}
    except ValueError as exc:
        return {"ok": False, "issues": [asdict(Issue(
            Severity.ERROR, "invalid_option", "issues.invalid_option",
            params={"target": "material_schedule", "option": str(exc)},
        ))]}
