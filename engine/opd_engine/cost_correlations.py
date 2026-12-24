"""Study-level EPA air pollution control equipment purchase costs (T307).

`cost_correlations` accepts optional exact `equipment` and `material` filters.
Evaluation requires `equipment` and `size` in that record's SI unit. Optional
`unit` must match that unit. Hood and duct fitting prices use EPA Section 2,
Chapter 1 power or exponential equations and the 1993-Q2 price basis.
Table 2.6 multipliers use the fixed-throat carbon-steel equation as their
reference. Material adjustments return cost ranges, including fixed factors.
For Venturis, EPA Table 2.5 gives
C = coefficient × Q**exponent + offset in 2002 USD, with Q in actual ft³/min.
The package costs are FOB, without taxes, freight, or installation. The jet
package includes the pump, fan, piping, valves, basic controls and skid. These
are industrial particulate scrubber estimates. Table 2.5 gives no design
pressure basis. Flow outside the listed range has no estimate.

With a `target_date` different from the base period, pass an `index` dict
with `name`, `base`, and `target`. The values refer to the base and target
period respectively, on the same scale. The estimate is multiplied by
target/base. The packed tower absorber (T502) costs 115 USD per ft² of tower surface, third
quarter 1991, without packing. No index values are distributed.
"""

import math
from copy import deepcopy

from .data.cost_correlations import CFM, CORRELATIONS
from .diagrams import DiagramError
from .price_records import parse_period


def _invalid(target: str, value: object, available: list[str]) -> dict:
    return {"severity": "error", "code": "invalid_option", "message_key": "issues.invalid_option", "target": None,
            "params": {"target": target, "option": value if isinstance(value, str) else type(value).__name__,
                       "available": available}}


def _positive(value: object) -> bool:
    return type(value) in (int, float) and 0 < value < math.inf


def cost_correlations(request: dict) -> dict:
    """Return matches with provenance, size limits and optional calculated costs."""
    if not isinstance(request, dict):
        return {"ok": False, "records": [], "issues": [_invalid("request", request, ["dict"])]}

    rows = list(CORRELATIONS)
    for field in ("equipment", "material"):
        if field in request:
            value = request[field]
            matched = [row for row in rows if isinstance(value, str) and row[field] == value]
            if not matched:
                choices = sorted({row[field] for row in rows})
                return {"ok": False, "records": [], "issues": [_invalid(field, value, choices)]}
            rows = matched
    rows = deepcopy(rows)
    issues = []
    if "size" not in request and "target_date" not in request:
        return {"ok": True, "records": rows, "issues": issues}

    if "equipment" not in request:
        return {"ok": False, "records": rows, "issues": [
            _invalid("equipment", None, sorted({row["equipment"] for row in rows}))]}
    unit = rows[0]["unit"]
    if "unit" in request and request["unit"] != unit:
        return {"ok": False, "records": rows, "issues": [_invalid("unit", request["unit"], [unit])]}
    size = request.get("size")
    if not _positive(size):
        return {"ok": False, "records": rows, "issues": [_invalid("size", size, [f"positive number in {unit}"])]}
    date = request.get("target_date", rows[0]["base_date"])
    try:
        period = date if date == rows[0]["base_date"] else parse_period(date) if isinstance(date, str) else None
    except DiagramError:
        period = None
    if period is None:
        return {"ok": False, "records": rows, "issues": [_invalid("target_date", date, ["YYYY", "YYYY-MM", "YYYY-MM-DD"])]}

    for row in rows:
        row.update(base_cost=None, target_cost=None, target_date=date)
        low, high = row["size_range"]
        if not low <= size <= high:
            issues.append({"severity": "warning", "code": "out_of_range", "message_key": "issues.out_of_range",
                           "target": None, "params": {"target": row["equipment"], "spec": row["size_variable"],
                                                       "min": low, "max": high}})
            continue

        eq = row["equation"]
        native_size = size / eq.get("size_scale", CFM)
        if eq.get("form") == "exponential":
            base = eq["coefficient"] * math.exp(eq["exponent"] * native_size)
        else:
            base = eq["coefficient"] * native_size**eq["exponent"] + eq["offset"]
        row["base_cost"] = base
        band = row.get("material_factor_range")
        if band:
            row["base_cost"] = [base * factor for factor in band]
        if period == row["base_date"] or (
            "Q" not in row["base_date"] and period == parse_period(row["base_date"])
        ):
            row["target_cost"] = row["base_cost"]
            continue
        index = request.get("index")
        name = index.get("name") if isinstance(index, dict) else None
        if name not in row["indices"]:
            issues.append(_invalid("index", name, row["indices"]))
            continue
        initial, final = index.get("base"), index.get("target")
        amount = None
        if _positive(initial) and _positive(final):
            try:
                amount = base * (final / initial)
            except OverflowError:
                pass
        if _positive(amount):
            if band:
                bounds = [amount * factor for factor in band]
                if not all(map(_positive, bounds)):
                    issues.append(_invalid("index values", index, ["positive finite base and target values"]))
                    continue
                row["target_cost"] = bounds
            else:
                row["target_cost"] = amount
        else:
            issues.append(_invalid("index values", index, ["positive finite base and target values"]))
    return {"ok": all(issue["severity"] != "error" for issue in issues), "records": rows, "issues": issues}
