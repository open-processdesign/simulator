"""Yearly operating and maintenance cost in three scenarios (T507).

Every assumption is the user's, with a source for each line. A row has a `basis`:

hour       money per operating hour              variable
product    money per kg of product               variable
year       money per year                        fixed
capital    share of the capital per year         fixed
labour     share of all rows of the groups `labour` and `maintenance` (themselves not on this basis)

and a base value; an empty low or high value equals the base value. `low` and `high` are scenarios in which every row takes that end at once,
so they are limits and not probabilities. `low_load` and `high_load` are the operating time of those scenarios over that of the base case; they move the
rows per hour and per product. Capital is recovered in equal yearly amounts, C i / (1 - (1 + i)^-n).

Checked with the packed tower absorber of the EPA Air Pollution Control Cost Manual, section 5.2, chapter 1, table 1.6.
"""

from __future__ import annotations

import math
from typing import Any

from .core import Problem, answer, known, number, optional, q, warning

GROUPS = ("labour", "maintenance", "materials", "utilities", "overhead")
BASES = ("hour", "product", "year", "capital", "labour")
CASES = ("low", "base", "high")


def capital_recovery(rate: float, years: float) -> float:
    """Yearly share of the capital; 1/n without interest."""
    return -rate / math.expm1(-years * math.log1p(rate)) if rate else 1 / years


def _read(rows: Any) -> list[dict[str, Any]]:
    if not isinstance(rows, list) or not 1 <= len(rows) <= 60:
        raise Problem("missing_spec", spec="items")
    items, names = [], set()
    for row in rows:
        if not isinstance(row, dict):
            raise Problem("invalid_option", option="items")
        known(row, ("name", "group", "basis", *CASES))
        name = str(row.get("name", "")).strip()
        if not name or name in names or row.get("group") not in GROUPS or row.get("basis") not in BASES:
            raise Problem("operating_cost_row", name=name or "?")
        if row["basis"] == "labour" and row["group"] in ("labour", "maintenance"):
            raise Problem("operating_cost_row", name=name)
        names.add(name)
        base = number(row, "base", low=-math.inf, closed=True)
        items.append({"name": name, "group": row["group"], "basis": row["basis"],
                      **{case: (base if case == "base" or row.get(case) is None else number(row, case, low=-math.inf, closed=True)) for case in CASES}})
    return items


def operating_cost(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    known(request, ("operating_time", "production", "capital", "interest_rate", "recovery_years", "low_load", "high_load", "items", "sources"))
    hours = number(request, "operating_time", high=8784 * 3600.0) / 3600
    production = optional(request, "production", closed=True) or 0.0
    capital = number(request, "capital", 0.0, closed=True)
    rate = number(request, "interest_rate", 0.0, high=1.0, closed=True)
    years = number(request, "recovery_years", 15, high=100)
    load = {"low": number(request, "low_load", 1.0, high=2.0), "base": 1.0, "high": number(request, "high_load", 1.0, high=2.0)}
    if max(load.values()) * hours > 8784:
        raise Problem("operating_cost_hours")
    items = _read(request.get("items"))
    if production == 0 and any(r["basis"] == "product" for r in items):
        raise Problem("missing_spec", spec="production")
    if capital == 0 and any(r["basis"] == "capital" for r in items):
        raise Problem("missing_spec", spec="capital")

    amounts: dict[str, dict[str, float]] = {}
    for case in CASES:
        times = {"hour": hours * load[case], "product": production * 3600 * hours * load[case], "year": 1.0, "capital": capital}
        found = {r["name"]: r[case] * times[r["basis"]] for r in items if r["basis"] != "labour"}
        people = math.fsum(found[r["name"]] for r in items if r["group"] in ("labour", "maintenance"))
        amounts[case] = found | {r["name"]: r[case] * people for r in items if r["basis"] == "labour"}
    recovery = capital * capital_recovery(rate, years)

    def total(case: str, wanted=lambda r: True) -> float:
        return math.fsum(amounts[case][r["name"]] for r in items if wanted(r))

    variable = total("base", lambda r: r["basis"] in ("hour", "product"))
    product = production * 3600 * hours
    values = {"annual_opex": q(total("base"), "USD"), "variable_opex": q(variable, "USD"), "fixed_opex": q(total("base") - variable, "USD"),
              "capital_recovery": q(recovery, "USD"), "total_annual_cost": q(total("base") + recovery, "USD"),
              "low_annual_opex": q(total("low"), "USD"), "high_annual_opex": q(total("high"), "USD")}
    if product:
        values["cost_per_product"] = q((total("base") + recovery) / product, "USD/kg")
    issues = []
    text = str(request.get("sources") or "").lower()
    without = [r["name"] for r in items if not any(line.strip().startswith(r["name"].lower() + ":") and line.partition(":")[2].strip() for line in text.splitlines())]
    if without:
        issues.append(warning("operating_cost_source", names=", ".join(without)))
    if any(amounts["low"][r["name"]] > amounts["high"][r["name"]] for r in items):
        issues.append(warning("operating_cost_order"))
    rows = [[r["name"], r["group"], *(amounts[case][r["name"]] for case in CASES)] for r in items]
    rows += [["total", "", *(total(case) for case in CASES)]]
    columns = [{"key": "item", "unit": "text"}, {"key": "group", "unit": "text"}, *({"key": case, "unit": "USD"} for case in CASES)]
    return answer(values, issues, tables={"yearly": {"columns": columns, "rows": rows}})
