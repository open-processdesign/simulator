"""HAZOP worksheet prompts and review tracking (T264).

The prompts follow the guide-word approach of IEC 61882. The module never invents
causes, consequences or safeguards. The OPD table uses no/reverse where absence
or reversal makes sense, more/less for quantities, and qualitative guide words
for composition or reaction.
Level applies to vessels and columns (including the stirred-tank reactor), and
reaction applies only to reactors. The checks cover worksheet records and do not
establish the adequacy of a hazard study.

`hazop_template` takes optional `nodes`, defaulting to every stream and unit.
Nodes use {"kind": "stream" | "unit", "id": ...} so IDs can overlap across kinds.
`hazop` takes `rows` and a required `as_of` date. The template shows the row fields.
Worksheet authors can combine the supported parameters and guide words freely.
Actions have `id`, `text`, `responsible`, `due_date`, `status` and optional
`completion_date`. Dates use YYYY-MM-DD. A date equal to `as_of` is due today.
Row IDs and action IDs are each unique across the worksheet. The summary counts
all document nodes, keyed by `kind:id` in `rows_by_node`. Review is complete when
there is at least one node, all nodes are covered, every row is reviewed or
closed, and there are no findings. Reviewed rows may still have open actions.
`risk_rating` is reserved for T265.
"""

from __future__ import annotations

from dataclasses import asdict
from datetime import date
from typing import Any

from .adapter import Issue, Severity

_GUIDES = {
    "flow": ("no", "more", "less", "reverse"),
    "temperature": ("more", "less"),
    "pressure": ("more", "less"),
    "level": ("no", "more", "less"),
    "composition": ("more", "less", "as well as", "part of", "other than"),
    "reaction": ("no", "more", "less", "reverse", "as well as", "part of", "other than"),
}
_GUIDE_WORDS = tuple(dict.fromkeys(guide for guides in _GUIDES.values() for guide in guides))
_BASE = ("flow", "temperature", "pressure", "composition")
_LEVEL = {"flash", "decanter", "three_phase_flash", "cstr", "shortcut_column",
          "distillation_column", "absorber", "stripper", "liquid_liquid_extractor"}
_REACTION = {"cstr", "pfr", "conversion_reactor", "equilibrium_reactor", "gibbs_reactor", "yield_reactor"}
_ROW_STATUSES = ("open", "reviewed", "closed")
_NARRATIVE = ("causes", "consequences", "safeguards")


def _record(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(path)
    return value


def _array(value: Any, path: str) -> list[Any]:
    if not isinstance(value, list):
        raise ValueError(path)
    return value


def _text(value: Any, path: str, *, blank: bool = False) -> str:
    if not isinstance(value, str) or (not blank and not value.strip()):
        raise ValueError(path)
    return value


def _date(value: Any, path: str) -> date:
    try:
        day = date.fromisoformat(_text(value, path))
    except ValueError:
        raise ValueError(path) from None
    if day.isoformat() != value:
        raise ValueError(path)
    return day


def _nodes(doc: Any) -> dict[tuple[str, str], tuple[str, ...]]:
    doc = _record(doc, "doc")
    nodes = {}
    for kind, field in (("stream", "streams"), ("unit", "units")):
        for index, item in enumerate(_array(doc.get(field, []), field)):
            path = f"{field}[{index}]"
            item = _record(item, path)
            node = (kind, _text(item.get("id"), f"{path}.id"))
            if node in nodes:
                raise ValueError(f"{path}.id")
            unit_type = _text(item.get("type"), f"{path}.type") if kind == "unit" else ""
            nodes[node] = (_BASE + (("level",) if unit_type in _LEVEL else ())
                           + (("reaction",) if unit_type in _REACTION else ()))
    return nodes


def _node(value: Any, path: str) -> tuple[str, str]:
    value = _record(value, path)
    kind = value.get("kind")
    if kind not in ("stream", "unit"):
        raise ValueError(f"{path}.kind")
    return kind, _text(value.get("id"), f"{path}.id")


def _failure(error: ValueError) -> dict[str, Any]:
    return {"ok": False, "issues": [asdict(Issue(
        Severity.ERROR, "invalid_option", "issues.invalid_option",
        params={"target": "HAZOP", "option": str(error)},
    ))]}


def hazop_template(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Return blank worksheet rows in node, parameter and guide table order."""
    try:
        nodes = _nodes(doc)
        request = _record(request, "request")
        selected = dict.fromkeys(nodes)
        if "nodes" in request:
            selected = {}
            for index, value in enumerate(_array(request["nodes"], "nodes")):
                path = f"nodes[{index}]"
                node = _node(value, path)
                if node not in nodes or node in selected:
                    raise ValueError(path)
                selected[node] = None
        rows = []
        for kind, node_id in selected:
            for parameter in nodes[kind, node_id]:
                for guide in _GUIDES[parameter]:
                    rows.append({
                        "id": f"{kind}:{node_id}:{parameter}:{guide}",
                        "node": {"kind": kind, "id": node_id}, "parameter": parameter, "guide_word": guide,
                        **dict.fromkeys(_NARRATIVE, ""), "status": "open", "reviewer": "", "review_date": None,
                        "actions": [], "risk_rating": None,
                    })
        return {"ok": True, "rows": rows, "issues": []}
    except ValueError as exc:
        return _failure(exc)


def hazop(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Return worksheet findings and summary, or an issue for invalid input."""
    try:
        nodes = _nodes(doc)
        request = _record(request, "request")
        as_of = _date(request.get("as_of"), "as_of")
        by_status = dict.fromkeys(_ROW_STATUSES, 0)
        by_node = dict.fromkeys(nodes, 0)
        findings, open_actions, overdue_actions = [], [], []
        row_ids, action_ids = set(), set()
        for index, value in enumerate(_array(request.get("rows"), "rows")):
            path = f"rows[{index}]"
            row = _record(value, path)
            row_id = _text(row.get("id"), f"{path}.id")
            ref = {"row_id": row_id, "row_index": index}
            node = _node(row.get("node"), f"{path}.node")
            parameter = _text(row.get("parameter"), f"{path}.parameter")
            if parameter not in _GUIDES:
                raise ValueError(f"{path}.parameter")
            if row.get("guide_word") not in _GUIDE_WORDS:
                raise ValueError(f"{path}.guide_word")
            status = row.get("status")
            if status not in _ROW_STATUSES:
                raise ValueError(f"{path}.status")
            for field in _NARRATIVE:
                _text(row.get(field, ""), f"{path}.{field}", blank=True)
            reviewer = _text(row.get("reviewer", ""), f"{path}.reviewer", blank=True)
            review_date = row.get("review_date")
            if review_date is not None:
                _date(review_date, f"{path}.review_date")
            by_status[status] += 1
            if node in nodes:
                by_node[node] += 1
            else:
                findings.append({"check": "unknown_node", **ref, "node": {"kind": node[0], "id": node[1]}})
            if row_id in row_ids:
                findings.append({"check": "duplicate_row_id", **ref})
            row_ids.add(row_id)
            if status != "open" and (not reviewer.strip() or review_date is None):
                findings.append({"check": "missing_review", **ref})

            for action_index, value in enumerate(_array(row.get("actions", []), f"{path}.actions")):
                action_path = f"{path}.actions[{action_index}]"
                action = _record(value, action_path)
                for field in ("id", "text", "responsible"):
                    _text(action.get(field), f"{action_path}.{field}")
                action_id = action["id"]
                action_ref = {**ref, "action_id": action_id, "action_index": action_index}
                due = _date(action.get("due_date"), f"{action_path}.due_date")
                completion = action.get("completion_date")
                if completion is not None:
                    _date(completion, f"{action_path}.completion_date")
                action_status = action.get("status")
                if action_status not in ("open", "done"):
                    raise ValueError(f"{action_path}.status")
                if action_id in action_ids:
                    findings.append({"check": "duplicate_action_id", **action_ref})
                action_ids.add(action_id)
                if action_status == "open":
                    entry = {**action_ref, "due_date": due.isoformat()}
                    open_actions.append(entry)
                    if due < as_of:
                        overdue_actions.append(entry)
                    if status == "closed":
                        findings.append({"check": "closed_with_open_action", **action_ref})
                elif completion is None:
                    findings.append({"check": "missing_completion_date", **action_ref})

        uncovered = [{"kind": kind, "id": node_id} for (kind, node_id), count in by_node.items() if count == 0]
        return {"ok": True, "issues": [], "findings": findings, "summary": {
            "as_of": as_of.isoformat(), "rows_by_status": by_status,
            "rows_by_node": {f"{kind}:{node_id}": count for (kind, node_id), count in by_node.items()},
            "open_actions": open_actions, "overdue_actions": overdue_actions, "nodes_without_rows": uncovered,
            "review_complete": bool(nodes) and not (uncovered or by_status["open"] or findings),
        }}
    except ValueError as exc:
        return _failure(exc)
