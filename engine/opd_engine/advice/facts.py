"""Checks for advice whose question is not what a change saves (T1429, D912). Each gives the answer of `compare.try_change` with `facts` in addition."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .check import CHECKS, ChangeError, _start_loops, changed
from .compare import compare, try_change

_EMPTY: dict[str, Any] = {"figures": {}, "payback": None, "products": [], "missing": {"utilities": [], "equipment": []}, "added": [], "economics": None, "document": None, "issues": []}
MATTERS = 0.01  # relative change of a flow, a duty or a power, or change of a fraction, from which a parameter is said to matter


def _answer(outcome: str, facts: dict[str, Any], **more: Any) -> dict[str, Any]:
    return {**_EMPTY, "outcome": outcome, "facts": facts, **more}


def loop_passes(doc: Mapping[str, Any], change: list[Mapping[str, Any]]) -> dict[str, Any]:
    """Passes of the recycles from an empty start and from the present solution, and with the other methods of the solver."""
    from ..adapters.recycle import METHODS
    from ..diagnostics import diagnose

    def passes(document: Mapping[str, Any], method: str) -> int | None:
        found = diagnose(document, {"method": method})  # type: ignore[arg-type]
        return sum(loop["passes"] for loop in found["loops"]) if found["converged"] else None

    started = changed(doc, [])
    _start_loops(started, doc)
    now = passes(doc, "wegstein")
    facts = {"now": now, "start": passes(started, "wegstein"), **{m: passes(doc, m) for m in METHODS if m != "wegstein"}}
    best = min(((n, k) for k, n in facts.items() if n is not None and k != "now"), default=(None, None))
    if best[0] is None or now is None or best[0] >= now:
        return _answer("no_gain", {"passes": facts, "best": None})
    return _answer("faster", {"passes": facts, "best": best[1]}, document=started if best[1] == "start" else None)


def tighter(doc: Mapping[str, Any], change: list[Mapping[str, Any]]) -> dict[str, Any]:
    """The balances of the units after the loops were closed 1000 times further. What stays open then is not a matter of the iteration."""
    from ..diagnostics import diagnose

    found = diagnose(doc, {"tolerance": 1e-11, "max_iterations": 500})  # type: ignore[arg-type]
    if not found["converged"]:
        return _answer("not_solved", {}, issues=_dicts(found["issues"]))
    errors = {row["id"]: max(abs(row["mass_error"] or 0.0) / 1e-5, abs(row["energy_error"] or 0.0) / 1e-4) for row in found["units"]}
    still = sorted(u for u, e in errors.items() if e > 1)
    return _answer("still_open" if still else "closes", {"open": still})


def _dicts(issues: list[Any]) -> list[dict[str, Any]]:
    from ..runtime import _issue_dict

    return [_issue_dict(i) for i in issues]


def other_value(doc: Mapping[str, Any], change: list[Mapping[str, Any]]) -> dict[str, Any]:
    """The flowsheet with another value of the parameter: does it matter what the right one is?"""
    from .check import solve_copy

    solved = solve_copy(doc, change)
    if not solved["converged"]:
        return _answer("not_solved", {}, issues=solved["issues"])
    both = compare(doc, solved["document"])
    moved = {k: abs(f["after"] - f["before"]) / max(abs(f["before"]), 1.0) for k, f in both["figures"].items() if k in ("heating", "cooling", "power")}
    for row in both["products"]:
        moved[f"{row['product']}/flow"] = abs(row["flow"]["after"] - row["flow"]["before"]) / row["flow"]["before"]
        moved[f"{row['product']}/fraction"] = abs(row["fraction"]["after"] - row["fraction"]["before"])
    largest = max(moved, key=lambda k: moved[k])
    return {**both, "outcome": "matters" if moved[largest] > MATTERS else "does_not_matter", "facts": {"moved": moved, "largest": largest}, "document": None, "issues": solved["issues"]}


def larger_purge(doc: Mapping[str, Any], change: list[Mapping[str, Any]]) -> dict[str, Any]:
    """A purge always takes some of the product along, so the question is at which price of the product the change still pays."""
    from chemicals import MW

    answer = try_change(doc, change)
    if answer["outcome"] == "not_solved":
        return {**answer, "facts": {}}
    unit = next(step["unit"] for step in change if step["op"] == "spec")
    purges = {s["to"]["unit"] for s in doc["streams"] if s["from"]["unit"] == unit}
    cas = {c["id"]: c.get("cas") for c in doc["components"]}
    time = 8000 * 3600.0  # the operating time of the utility calculation
    lost = {}
    for row in answer["products"]:
        less = row["flow"]["before"] - row["flow"]["after"]
        if row["product"] not in purges and less > 1e-6 * row["flow"]["before"] and cas[row["component"]]:
            lost[row["component"]] = lost.get(row["component"], 0.0) + less * MW(cas[row["component"]]) / 1000 * time
    cost = answer["figures"]["annual_cost"]["difference"]
    saved = -(cost if cost is not None else answer["figures"]["running_cost"]["difference"] or 0.0)
    if saved <= 0:
        outcome = "no_gain"
    else:
        outcome = "trade_off" if lost else "better" if cost is not None else "running_cost_lower"
    facts = {"lost": {c: {"value": m, "unit": "kg"} for c, m in lost.items()}, "saved": {"value": saved, "unit": "USD"},
             "break_even": {"value": saved / sum(lost.values()), "unit": "USD/kg"} if lost and saved > 0 else None}
    return {**answer, "outcome": outcome, "facts": facts}


CHECKS |= {"larger_purge": larger_purge, "loop_passes": loop_passes, "tighter": tighter, "other_value": other_value}


def try_advice(doc: Mapping[str, Any], change: list[Mapping[str, Any]], check: str) -> dict[str, Any]:
    if check == "solve_copy":
        return {**try_change(doc, change), "facts": {}}
    if check not in CHECKS:
        raise ChangeError(f"no check {check}")
    return CHECKS[check](doc, change)
