"""Which results of a flowsheet change with the property method, and which do not (T1421, D940).

    decisions(doc, {"answers": [{"method", "thermo", "results" | null}], "basis": {"operating_hours", "capital_charge", "cepci"?}}) ->
        {"ok", "issues", "thresholds", "methods": [solved ones], "unsolved": [...], "rows": [...], "changes": n}

Per quantity one row, `{"quantity", "unit" | "stream" | "component", "name", "of", "values": {method: value}, "spread", "changes"}`:

- `phase` of every stream: `liquid`, `vapour`, `both` or `none` (no flow);
- `purity` of every product: the mole fraction of the component that the first method finds most of;
- `stages`: stages and trays of columns, as whole numbers;
- `size` of each item of equipment and `duty` of each heat or power load, from `cost.py`;
- `capital`, `utilities` and `annual` cost, on one basis; a method without a complete estimate has no value there.

`changes` is true if the methods lie further apart than the threshold of the quantity (`THRESHOLDS`; `of` names it). A decision that rests on
such a row depends on the method. That the methods agree on a row says nothing about whether they are right: all of them can be wrong together.
"""

from __future__ import annotations

import math
from typing import Any

from ..adapter import Severity
from ..diagrams import _issue
from . import catalogue
from .cost import cost

#: Mole fraction; share of the larger value; a whole number of stages and more than this share.
THRESHOLDS: dict[str, float] = {"purity": 0.005, "stages": 0.10, "size": 0.10, "duty": 0.05, "capital": 0.10, "utilities": 0.05, "annual": 0.05}
_STAGES = ("stages", "column_actual_trays")
_EDGE = 1e-3  # vapour fraction
_NONE = 1e-9  # mol/s


def _phase(row: dict[str, Any]) -> str:
    if (row.get("molar_flow") or {}).get("value", 0.0) <= _NONE:
        return "none"
    vapour = (row.get("vapor_fraction") or {}).get("value", 0.0)
    return "liquid" if vapour < _EDGE else "vapour" if vapour > 1 - _EDGE else "both"


def _row(quantity: str, values: dict[str, Any], **what: Any) -> dict[str, Any]:
    known = [v for v in values.values() if v is not None]
    if quantity == "phase":
        return {"quantity": quantity, **what, "values": values, "spread": None, "changes": len(set(known)) > 1}
    absent = 0 < len(known) < len(values)
    spread = max(known) - min(known) if known else 0.0
    largest = max((abs(v) for v in known), default=0.0)
    share = spread / largest if largest else 0.0
    limit = THRESHOLDS[quantity]
    changes = spread > limit if quantity == "purity" else spread >= 1 and share > limit if quantity == "stages" else share > limit
    # An item that only some methods need is a difference too; a cost that is missing for want of a size is not.
    return {"quantity": quantity, **what, "values": values, "spread": spread if quantity in ("purity", "stages") else share,
            "changes": changes or (absent and quantity in ("size", "duty"))}


def decisions(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """See the head of this file; never raises for bad input."""
    nothing: dict[str, Any] = {"ok": False, "thresholds": THRESHOLDS, "methods": [], "unsolved": [], "rows": [], "changes": 0}
    answers = request.get("answers")
    known = catalogue()["methods"]
    if not isinstance(answers, list) or any(not isinstance(a, dict) or a.get("method") not in known for a in answers) or len({a["method"] for a in answers}) < len(answers):
        return {**nothing, "issues": [_issue(Severity.ERROR, "invalid_option", target="answers", option="answers")]}
    solved = [a for a in answers if (a.get("results") or {}).get("converged")]
    names = [a["method"] for a in solved]
    result = {**nothing, "ok": True, "issues": [], "methods": names, "unsolved": [a["method"] for a in answers if a["method"] not in names]}
    if len(solved) < 2:
        return result
    costs = {}
    for a in solved:
        found = cost({**doc, "thermo": a.get("thermo") or doc.get("thermo"), "results": a["results"]}, request.get("basis") or {})
        if not found["ok"]:
            return {**nothing, "issues": found["issues"]}
        costs[a["method"]] = found
    streams = {a["method"]: a["results"].get("streams") or {} for a in solved}
    units = {a["method"]: a["results"].get("units") or {} for a in solved}
    kinds = {u["id"]: u["type"] for u in doc.get("units") or []}
    rows = []
    for name in ("annual", "capital", "utilities"):
        values = {m: costs[m]["totals"].get(name, {}).get("value") if name == "annual" or costs[m]["complete"] else None for m in names}
        if sum(v is not None for v in values.values()) > 1:
            rows.append(_row(name, values, of=name, name=name))
    for s in doc.get("streams") or []:
        found = {m: streams[m].get(s["id"]) for m in names}
        if any(row is None for row in found.values()):
            continue
        if kinds.get(s["to"]["unit"]) == "product":
            first = found[names[0]].get("mole_fractions") or {}
            if first:
                main = max(first, key=lambda c: first[c])
                rows.append(_row("purity", {m: (row.get("mole_fractions") or {}).get(main) for m, row in found.items()},
                                 of="purity", name="mole_fraction", stream=s["id"], component=main))
        rows.append(_row("phase", {m: _phase(row) for m, row in found.items()}, of="phase", name="phase", stream=s["id"]))
    for uid in kinds:
        for name in _STAGES:
            values = {m: ((units[m].get(uid) or {}).get(name) or {}).get("value") for m in names}
            if any(v is not None for v in values.values()):
                rows.append(_row("stages", {m: v if v is None else math.ceil(v - 1e-6) for m, v in values.items()}, of="stages", name=name, unit=uid))
    for field, quantity in (("equipment", "size"), ("loads", "duty")):
        items: dict[tuple[str, str], dict[str, Any]] = {}
        for m in names:
            for e in costs[m][field]:
                key = (e["unit"], e["equipment"] if quantity == "size" else e["result"])
                amount = e["size"]["value"] * e["items"] if quantity == "size" else e["duty"]["value"]
                item = items.setdefault(key, {"measure": e["size"]["unit"] if quantity == "size" else "W", "values": dict.fromkeys(names)})
                item["values"][m] = (item["values"][m] or 0.0) + amount
        rows += [_row(quantity, item["values"], of=quantity, name=key[1], unit=key[0], measure=item["measure"]) for key, item in items.items()]
    return {**result, "rows": rows, "changes": sum(row["changes"] for row in rows)}
