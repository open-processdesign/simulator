"""A flowsheet before and after a change, both solved (T1424, D908).

    {"outcome": "better" | "simpler" | "running_cost_lower" | "no_gain" | "cost_unknown" | "product_lost" | "not_solved",
     "figures": {name: {"before", "after", "difference", "unit"}}, "payback": years | None, "products": [...], "missing": {...}, "document": ...}

Everything here is calculated from two solutions; the estimate of a rule is not used. The figures are the duties, the power, the yearly cost and
CO2 of the utilities (`utilities.py`), the total module cost of the equipment (`costing.py`) and the yearly cost with the capital recovered in
equal amounts. A figure is None when it is incomplete in a way that the change touches.

A product is lost when the flow of its main component falls by more than 0.1 %, or when its impurities rise by more than 1 % of what they were.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

FLOW_LEFT, IMPURITY = 0.999, 1.01
_ROUNDING = 1e-6  # mole fraction; what the loops leave open
_SAME = 1e-6  # relative; below it a duty is the same
#: Used where the document has no economics inputs. Ours: a plain middle for comparing, not a forecast. The answer says when they are used.
RATE, YEARS = 0.10, 10.0


def _products(doc: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    kinds = {u["id"]: u["type"] for u in doc["units"]}
    found = {}
    for s in doc["streams"]:
        state = doc["results"]["streams"].get(s["id"])
        if kinds.get(s["to"]["unit"]) == "product" and state and (state.get("molar_flow") or {}).get("value"):
            found[s["to"]["unit"]] = {"flow": state["molar_flow"]["value"], "fractions": state["mole_fractions"]}
    return found


def products(before: Mapping[str, Any], after: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Every product with the flow and the fraction of its main component on both sides."""
    old, new, rows = _products(before), _products(after), []
    for name, a in old.items():
        main = max(a["fractions"], key=a["fractions"].get)
        b = new.get(name, {"flow": 0.0, "fractions": {}})
        x, y = a["fractions"][main], b["fractions"].get(main, 0.0)
        flows = a["flow"] * x, b["flow"] * y
        rows.append({"product": name, "component": main, "flow": {"before": flows[0], "after": flows[1], "unit": "mol/s"}, "fraction": {"before": x, "after": y, "unit": "1"},
                     "kept": flows[1] >= FLOW_LEFT * flows[0] and 1 - y <= IMPURITY * (1 - x) + _ROUNDING})
    return rows


def _sized(doc: Mapping[str, Any]) -> dict[str, Any]:
    """The document with the size of every column that has stage profiles but no internals; `costing` needs it."""
    from ..hydraulics import hydraulics

    results = {**doc["results"], "units": dict(doc["results"]["units"])}
    new = {**doc, "results": results}
    for u in doc["units"]:
        if u["type"] == "distillation_column" and "column_diameter" not in results["units"].get(u["id"], {}):
            size = hydraulics(doc, {"unit": u["id"]})
            if size["ok"]:
                results["units"][u["id"]] = {**results["units"][u["id"]], "column_diameter": size["values"]["diameter"],
                                             "column_active_height": size["values"]["height"], "column_actual_trays": size["values"]["actual_trays"]}
    return new


def _totals(doc: Mapping[str, Any], charge: float) -> tuple[dict[str, float], dict[str, float], set[str], list[dict[str, Any]]]:
    from ..costing import costing
    from ..utilities import utilities

    sized = _sized(doc)
    plan, equipment = utilities(sized, {}), costing(sized, {})
    sums = {k: 0.0 for k in ("heating", "cooling", "power", "generation")}
    for load in plan["loads"]:
        sums[load["kind"]] += load["duty"]["value"]
    figures = {"heating": sums["heating"], "cooling": sums["cooling"], "power": sums["power"] - sums["generation"],
               "running_cost": plan["totals"]["annual_cost"]["value"], "co2": plan["totals"]["annual_co2"]["value"],
               "capital": equipment["totals"]["total_module_cost"]["value"]}
    figures["annual_cost"] = figures["running_cost"] + charge * figures["capital"]
    open_loads = {load["id"]: load["duty"]["value"] for load in plan["loads"] if not load["utility"]}
    unpriced = {i.target.id for i in equipment["issues"] if i.code in ("cost_size_missing", "cost_pressure")}
    return figures, open_loads, unpriced, equipment["equipment"]


UNITS = {"heating": "W", "cooling": "W", "power": "W", "running_cost": "USD", "co2": "kg", "capital": "USD", "annual_cost": "USD"}


def _state(doc: Mapping[str, Any], unit: str) -> dict[str, float]:
    """Numbers of a unit and of its inlets, to see whether a change reaches it."""
    results = doc["results"]
    numbers = {k: v["value"] for k, v in results["units"].get(unit, {}).items() if isinstance(v, dict) and isinstance(v.get("value"), (int, float))}
    for s in doc["streams"]:
        if s["to"]["unit"] == unit:
            state = results["streams"].get(s["id"], {})
            numbers |= {f"{s['to']['port']}.{k}": state[k]["value"] for k in ("temperature", "pressure", "molar_flow") if k in state}
    return numbers


def _untouched(before: Mapping[str, Any], after: Mapping[str, Any], unit: str) -> bool:
    a, b = _state(before, unit), _state(after, unit)
    a, b = ({k: v for k, v in side.items() if k != "iterations"} for side in (a, b))
    return a.keys() == b.keys() and all(abs(a[k] - b[k]) <= 1e-3 * max(abs(a[k]), abs(b[k])) for k in a)


def _added(before: Mapping[str, Any], after: Mapping[str, Any], equipment: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The units that only the copy has, with duty, smallest temperature difference, size and installed cost."""
    known = {u["id"] for u in before["units"]}
    rows = []
    for u in after["units"]:
        if u["id"] not in known:
            results = after["results"]["units"].get(u["id"], {})
            priced = next((e for e in equipment if e["unit"] == u["id"]), {})
            rows.append({"unit": u["id"], "type": u["type"], **{k: results.get(k) for k in ("duty", "minimum_approach")}, "size": priced.get("size"), "cost": priced.get("bare_module_cost")})
    return rows


def compare(before: Mapping[str, Any], after: Mapping[str, Any]) -> dict[str, Any]:
    """Both documents with converged results."""
    from ..calc.operating_cost import capital_recovery

    given = before.get("economics") or {}
    rate, years = given.get("discount_rate"), given.get("operating_years")
    assumed = rate is None or not years
    if assumed:
        rate, years = RATE, YEARS
    charge = capital_recovery(rate, years)
    (old, loads, unpriced, _), (new, loads_after, unpriced_after, equipment) = _totals(before, charge), _totals(after, charge)
    # A load without a utility or a unit without a price is the same gap on both sides, unless the change reaches it.
    open_loads = sorted(k for k in {*loads, *loads_after} if abs(loads.get(k, 0.0) - loads_after.get(k, 0.0)) > 1e-3 * max(loads.get(k, 0.0), loads_after.get(k, 0.0)))
    open_units = sorted(u for u in unpriced | unpriced_after if not (u in unpriced and u in unpriced_after and _untouched(before, after, u)))
    unknown = ({"running_cost", "co2", "annual_cost"} if open_loads else set()) | ({"capital", "annual_cost"} if open_units else set())
    figures = {k: {"before": old[k], "after": new[k], "difference": None if k in unknown else new[k] - old[k], "unit": unit} for k, unit in UNITS.items()}
    rows = products(before, after)
    saved, capital = (figures[k]["difference"] for k in ("running_cost", "capital"))
    payback = None
    if saved is not None and capital is not None and saved < 0:
        payback = max(0.0, capital / -saved)

    def lower(name: str) -> bool:
        return figures[name]["difference"] < -_SAME * max(abs(figures[name]["before"]), 1.0)

    def higher(name: str) -> bool:
        return figures[name]["difference"] > _SAME * max(abs(figures[name]["before"]), 1.0)

    if not all(r["kept"] for r in rows):
        outcome = "product_lost"
    elif "running_cost" in unknown:
        outcome = "cost_unknown"
    elif "capital" in unknown:
        outcome = "running_cost_lower" if lower("running_cost") else "no_gain"
    else:
        outcome = "better" if lower("annual_cost") else "no_gain"
    if outcome == "no_gain" and len(after["units"]) < len(before["units"]) and not any(figures[k]["difference"] and higher(k) for k in ("running_cost", "annual_cost")):
        outcome = "simpler"  # the same plant with fewer units
    return {"outcome": outcome, "figures": figures, "payback": payback, "products": rows, "missing": {"utilities": open_loads, "equipment": open_units}, "added": _added(before, after, equipment),
            "economics": {"discount_rate": rate, "operating_years": years, "assumed": assumed}}


def try_change(doc: Mapping[str, Any], change: list[Mapping[str, Any]]) -> dict[str, Any]:
    """Change a copy, solve it and compare. `document` is the solved copy, also when a product is lost; `issues` are those of its solution."""
    from .check import solve_copy

    solved = solve_copy(doc, change)
    if not solved["converged"]:
        return {"outcome": "not_solved", "figures": {}, "payback": None, "products": [], "missing": {"utilities": [], "equipment": []}, "added": [], "economics": None,
                "document": None, "issues": solved["issues"]}
    return {**compare(doc, solved["document"]), "document": solved["document"], "issues": solved["issues"]}
