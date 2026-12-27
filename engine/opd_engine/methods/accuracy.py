"""How far each property method is from published measurements that cover a solved flowsheet (T1422, D942).

    accuracy(solved, {"answers": [{"method", "thermo"}], "cases": [cases of `validation/`]}) -> {"ok", "issues", "cases": [
        {"case", "title", "source", "components", "units", "differences", "fixed", "methods": [
            {"method", "status", "independence", "quantities": {name: {"unit", "points", "failed", "mean", "bias", "largest"}}}],
         "order": {name: [methods]}}]}

- Which case speaks about which equilibrium of the flowsheet is decided by the rule of T1401 (D901): every component that is present is
  in the case, and temperature, pressure and composition are inside its range. `differences` holds what lies outside, for the unit that
  comes closest; the method is no difference here, because every method is calculated anew at the measured points.
- The errors are those of the Validation Center (`benchmark.py`): boiling temperature or pressure, and the vapour, `y`, at each measured liquid.
- `independence`: `yes` if the measurements took no part in the parameters of the method, `no` if the parameters of the pair name the same
  article, `same_article` if points of three or more components stand in an article whose pairs were used, `unknown` if the source of the
  parameters does not say it. Parameters of pairs come from measurements of pairs, so that points of three or more components are otherwise
  independent of them; the group tables of UNIFAC and PSRK do not list their measurements.
- `order` ranks the methods by their mean error, for one quantity of one case, and holds only methods with `yes` that gave every point.
  It is left out if fewer than two are left.

`status` is `compared`, `own_parameters` (the user entered parameters for these components, which the published points were not
calculated with) or `not_usable`.
"""

from __future__ import annotations

import re
from typing import Any

from ..adapter import Severity
from ..benchmark import benchmark
from ..diagrams import _issue
from ..evidence.match import compare, items
from ..evidence.ranges import component_key, index
from . import catalogue
from .parameters import parameters

_DOI = re.compile(r"10\.\d{4,9}/[^\s,;]+", re.I)
_CONDITIONS = ("temperature", "pressure", "composition")


def _dois(text: str) -> set[str]:
    return {found.rstrip(".)").removesuffix(".html").lower() for found in _DOI.findall(text)}


def independence(case: dict[str, Any], method: str) -> str:
    """Whether the measured points of a case took part in the parameters that the method has for its components."""
    doc = {"components": case["components"], "thermo": {"package": method}}
    found = parameters(doc, {"methods": [method]})
    if not found["ok"]:
        return "unknown"
    own = _dois(" ".join(str(case["source"].get(k, "")) for k in ("url", "data")))
    worst = "yes"
    for pair in found["methods"][0]["pairs"]:
        source, cited = pair["source"], _dois(pair.get("reference") or "")
        if own & cited:
            return "no" if len(case["components"]) == 2 else "same_article"
        if source in ("published", "completed") or (len(case["components"]) == 2 and source not in ("not_used", "missing") and not cited):
            worst = "unknown"
    return worst


def _errors(case: dict[str, Any], method: str) -> dict[str, dict[str, Any]] | None:
    """Errors of a method at the points of a case by quantity; None if the method cannot be used for its components."""
    try:
        found = benchmark(None, {**case, "models": [method], "gaps": []})
    except Exception:  # noqa: BLE001 — `thermo` raises many types for components that a method does not take
        return None
    if not found["ok"]:
        return None
    out: dict[str, dict[str, Any]] = {}
    for row in found["rows"]:
        q = out.setdefault(row["quantity"], {"unit": row["unit"], "absolute": row["absolute"], "points": 0, "failed": 0, "deviations": []})
        q["points"] += 1
        if row["deviation"] is None:
            q["failed"] += 1
        else:
            q["deviations"].append(row["deviation"])
    for q in out.values():
        values = q.pop("deviations")
        q |= {"mean": sum(map(abs, values)) / len(values) if values else None, "bias": sum(values) / len(values) if values else None,
              "largest": max(map(abs, values)) if values else None}
    return out if any(q["mean"] is not None for q in out.values()) else None


def accuracy(solved: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """See the head of this file; never raises for bad input."""
    def refuse(name: str) -> dict[str, Any]:
        return {"ok": False, "issues": [_issue(Severity.ERROR, "invalid_option", target=name, option=name)], "cases": []}

    if not (solved.get("results") or {}).get("streams"):
        return refuse("results")
    answers, known = request.get("answers"), catalogue()["methods"]
    if not isinstance(answers, list) or not answers or any(not isinstance(a, dict) or a.get("method") not in known for a in answers):
        return refuse("answers")
    try:
        cases = {case["id"]: case for case in request["cases"] if case.get("kind") == "bubble" and case["source"]["kind"] == "experiment"}
        entries = index(cases.values(), {})
    except (KeyError, TypeError, AttributeError, ValueError):
        return refuse("cases")
    ids = {component_key(c): c["id"] for c in solved["components"]}
    equilibria = [item for item in items(solved) if item["subject"] == "equilibrium"]
    out = []
    for cid, case in cases.items():
        speaks: list[tuple[int, str, list[dict[str, Any]]]] = []
        for item in equilibria:
            for entry in (e for e in entries if e["case"] == cid):
                found = compare({**item, "method": entry["methods"][0], "enthalpy": None, "parameters": []}, entry)
                if found is not None:
                    outside = [d for d in found["differences"] if d["what"] in _CONDITIONS]
                    speaks.append((len(outside), item["unit"], outside))
        if not speaks:
            continue
        fewest = min(n for n, _, _ in speaks)
        keys = {c["id"]: component_key(c) for c in case["components"]}
        rows = []
        for a in answers:
            mine = {ids[key] for key in keys.values() if key in ids}
            own = [p for p in (a.get("thermo") or {}).get("binary_parameters") or [] if {p.get("i"), p.get("j")} <= mine]
            errors = None if own else _errors(case, a["method"])
            rows.append({"method": a["method"], "status": "own_parameters" if own else "compared" if errors else "not_usable",
                         "independence": independence(case, a["method"]) if errors else None, "quantities": errors or {}})
        order = {}
        for name in dict.fromkeys(q for row in rows for q in row["quantities"]):
            ranked = [r for r in rows if r["independence"] == "yes" and name in r["quantities"] and not r["quantities"][name]["failed"]]
            if len(ranked) > 1:
                order[name] = [r["method"] for r in sorted(ranked, key=lambda r: r["quantities"][name]["mean"])]
        out.append({"case": cid, "title": case["title"], "source": case["source"], "components": [c["name"] for c in case["components"]],
                    "units": list(dict.fromkeys(uid for n, uid, _ in speaks if n == fewest)),
                    "differences": next(d for n, _, d in speaks if n == fewest), "fixed": case["fixed"], "methods": rows, "order": order})
    out.sort(key=lambda row: (len(row["differences"]), row["case"]))
    return {"ok": True, "issues": [], "cases": out}
