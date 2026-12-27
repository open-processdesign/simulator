"""Published measurements of the mixture of a flowsheet, or of a part of it, and the methods that were compared with them (T1416).

    published(doc, {"cases": [cases of `validation/`]}) -> {"ok", "issues", "cases": [
        {"case", "title", "source", "components": [ids], "whole", "methods": [...], "temperature", "pressure", "points"}]}

Only phase equilibria that were measured count, read from the case files by `evidence/ranges.py`. A case counts if all its
components are in the flowsheet; `whole` says that it has all of them. That a method was compared with a case does not say how far
off it was: the Validation Center shows that. Unlike the match of a solved flowsheet (T1401) no conditions are compared here, because the
method is chosen before anything is solved; the ranges are given instead.
"""

from __future__ import annotations

from typing import Any

from ..adapter import Severity
from ..diagrams import _issue
from ..evidence.ranges import component_key, index


def published(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """See the head of this file; never raises for bad input."""
    ids = {component_key(c): c["id"] for c in doc.get("components") or []}
    try:
        # A flowsheet of a case needs its example and is no measurement of an equilibrium by itself.
        entries = index([case for case in request["cases"] if case.get("kind") == "bubble"], {})
    except (KeyError, TypeError, AttributeError, ValueError):
        return {"ok": False, "issues": [_issue(Severity.ERROR, "invalid_option", target="cases", option="cases")], "cases": []}
    rows: dict[str, dict[str, Any]] = {}
    for e in entries:
        if e["evidence"] != "experiment" or not set(e["components"]) <= set(ids):
            continue
        row = rows.setdefault(e["case"], {
            "case": e["case"], "title": e["title"], "source": e["source"], "components": [i for key, i in ids.items() if key in e["components"]],
            "whole": len(e["components"]) == len(ids), "methods": e["methods"], "temperature": e["temperature"], "pressure": e["pressure"], "points": 0})
        row["points"] += e["points"]
        for name in ("temperature", "pressure"):
            row[name] = [min(row[name][0], e[name][0]), max(row[name][1], e[name][1])]
    return {"ok": True, "issues": [], "cases": sorted(rows.values(), key=lambda r: (not r["whole"], r["case"]))}
