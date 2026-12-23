"""Assemble an OPD process safety record (T270).

`safety_report(doc, request)` accepts optional `hazop` and `alarms` requests in
their native formats, and a `safety` list of relief and tank sizing requests.
The optional HAZOP risk matrix and tolerance stay inside the HAZOP request.
Free JSON lists of `assumptions`, `documents` and `reviewers` are recorded as
entered. The optional `approver` record has a name and YYYY-MM-DD date.

Coverage, review and action status come from HAZOP. Open actions appear once
with an overdue flag. The risk section requires both rating stages and an
entered tolerance. For alarms, missing results, configuration findings, and
excursions make the section incomplete. Sizing errors and warnings make the
sizing section incomplete. Omitted sections remain not_supplied. Completion
requires a supplied technical section, completion of all supplied sections,
and an approver with a date. These are checks on the record and its entered
criteria. The statement code is for translation at presentation time.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import Any

from .adapter import Issue, Severity
from .alarms import alarms
from .hazop import _array, _date, _record, _text, hazop


def _issue(option: str) -> dict[str, Any]:
    return asdict(Issue(Severity.ERROR, "invalid_option", "issues.invalid_option",
                        params={"target": "safety_report", "option": option}))


def _section(reasons: list[str], result: Any) -> dict[str, Any]:
    return {"status": "incomplete" if reasons else "complete", "reasons": reasons, "result": result}


def _sizing(doc: dict[str, Any], request: Any, path: str) -> dict[str, Any]:
    try:
        request = _record(request, path)
        from .safety import safety

        result = safety(doc, request)
        result["issues"] = [asdict(issue) for issue in result["issues"]]
        json.dumps(result, allow_nan=False)
        return result
    except ImportError:
        issue = Issue(Severity.ERROR, "engine_unavailable", "issues.engine_unavailable",
                      params={"engine": "reference"})
        return {"ok": False, "issues": [asdict(issue)]}
    except (ValueError, TypeError, AttributeError, KeyError, ArithmeticError):
        # The legacy sizing tool can raise on malformed nested document fields.
        return {"ok": False, "issues": [_issue(path)]}


def safety_report(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Return section status, underlying module results and review items."""
    try:
        doc = _record(doc, "doc")
        request = _record(request, "request")
        metadata = {}
        for field in ("assumptions", "documents", "reviewers"):
            metadata[field] = _array(request.get(field, []), field)
            try:
                json.dumps(metadata[field], allow_nan=False)
            except (TypeError, ValueError):
                raise ValueError(field) from None
        approver = None
        if "approver" in request:
            approval = _record(request["approver"], "approver")
            name = _text(approval.get("name", ""), "approver.name", blank=True)
            day = approval.get("date")
            if day is not None:
                _date(day, "approver.date")
            approver = {"name": name, "date": day}
        sizing = _array(request["safety"], "safety") if "safety" in request else None
    except ValueError as exc:
        return {"ok": False, "issues": [_issue(str(exc))]}

    sections = {field: {"status": "not_supplied", "reasons": ["not_supplied"], "result": None}
                for field in ("hazop", "risk_matrix", "alarms", "safety")}
    items, issues = [], []
    if "hazop" in request:
        worksheet = request["hazop"]
        rated = isinstance(worksheet, dict) and bool({"risk_matrix", "highest_tolerable_class"} & worksheet.keys())
        result = hazop(doc, worksheet)
        issues.extend(result["issues"])
        if not result["ok"]:
            sections["hazop"] = _section(["invalid_input"], result)
            if rated:
                sections["risk_matrix"] = _section(["invalid_input"], None)
        else:
            summary = result["summary"]
            reasons = [code for code, present in (
                ("no_rows", not any(summary["rows_by_status"].values())),
                ("uncovered_nodes", summary["nodes_without_rows"]),
                ("rows_open", summary["rows_by_status"]["open"]),
                ("worksheet_findings", any(f["check"] != "risk_worsened" for f in result["findings"])),
            ) if present]
            sections["hazop"] = _section(reasons, result)
            overdue = {(a["row_index"], a["action_index"]) for a in summary["overdue_actions"]}
            for action in summary["open_actions"]:
                key = action["row_index"], action["action_index"]
                items.append({"source": "hazop", "kind": "open_action", "overdue": key in overdue, **action})
            if "risk" in result:
                risk = result["risk"]
                reasons = [code for code, present in (
                    ("no_ratings", not any(row["before"] or row["after"] for row in risk["ratings"])),
                    ("missing_ratings", any(risk["unrated_rows"].values())),
                    ("missing_tolerance", risk["highest_tolerable_class"] is None),
                    ("risk_worsened", any(f["check"] == "risk_worsened" for f in result["findings"])),
                    ("above_tolerance", risk["above_tolerance"]),
                ) if present]
                sections["risk_matrix"] = _section(reasons, risk)
                items.extend({"source": "risk_matrix", "kind": "above_tolerance", **row}
                             for row in risk["above_tolerance"])
            elif rated:
                sections["risk_matrix"] = _section(["missing_matrix"], None)

    if "alarms" in request:
        result = alarms(doc, request["alarms"])
        issues.extend(result["issues"])
        reasons = ["invalid_input"]
        if result["ok"]:
            rows = result["rows"]
            outside = [row for row in rows if row["state"] in ("outside_design", "outside_normal", "LL", "L", "H", "HH")]
            reasons = [code for code, present in (
                ("no_limits", not rows or any(not row["limits"] for row in rows)),
                ("alarm_findings", result["findings"]),
                ("missing_results", any(row["state"] == "missing" for row in rows)),
                ("outside_limits", outside),
            ) if present]
            items.extend({"source": "alarms", "kind": "outside_limits", **row} for row in outside)
        sections["alarms"] = _section(reasons, result)

    if sizing is not None:
        results = [_sizing(doc, value, f"safety[{index}]") for index, value in enumerate(sizing)]
        sizing_issues = [issue for result in results for issue in result["issues"]]
        issues.extend(sizing_issues)
        reasons = [code for code, present in (
            ("no_sizing_requests", not results),
            ("sizing_failed", any(not result["ok"] for result in results)),
            ("sizing_findings", any(issue["severity"] == Severity.WARNING for issue in sizing_issues)),
        ) if present]
        sections["safety"] = _section(reasons, results)

    requested = [section for section in sections.values() if section["status"] != "not_supplied"]
    reasons = [code for code, present in (
        ("no_sections", not requested),
        ("incomplete_sections", any(section["status"] == "incomplete" for section in requested)),
        ("missing_approval", not approver or not approver["name"].strip() or approver["date"] is None),
    ) if present]
    return {"ok": not any(issue["severity"] == Severity.ERROR for issue in issues), "issues": issues,
            "status": "incomplete" if reasons else "complete", "reasons": reasons, "sections": sections,
            "items": items, "approver": approver, **metadata, "statement": "entered_data_not_safety_assessment"}
