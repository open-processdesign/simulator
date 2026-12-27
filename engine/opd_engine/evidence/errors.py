"""Error statistics of the published cases, from a run of them (T1403; D903).

`statistics` takes the answers of the Validation Center and gives one line per quantity, method, field and kind of evidence:

    {"quantity", "method", "group", "evidence", "scale": "K" | "1" | "relative", "points", "mean_absolute", "root_mean_square", "bias",
     "largest": {"error", "case", "label", "reference", "value", "unit"}, "without_value", "near_zero", "cases": [ids]}

Error = engine − reference. For temperatures it is a difference in K, for fractions and the pH a difference; everything else is relative to
the reference. A positive bias means that the engine is too high. Known gaps are in the numbers like every other point. Measurements,
textbooks, standards and other simulators are never pooled: a small difference from another simulator says that two programs agree,
which is not the accuracy of either.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from typing import Any

NEAR_ZERO = 0.01  # of the largest reference of the same quantity in the same case; below it a relative error says nothing
_CAN_VANISH = {"flow", "duty_or_power", "loading", "caloric"}  # a density or a size is never near zero, however small in its unit
_DIFFERENCE_1 = {"fraction", "vapour_composition", "ph"}
_BUBBLE = {"temperature": "bubble_temperature", "pressure": "bubble_pressure", "y": "vapour_composition"}
_BY_UNIT = {
    **dict.fromkeys(("K", "degC", "degF"), "temperature"), **dict.fromkeys(("kmol/h", "lbmol/h", "mol/s", "kg/s", "kg/h", "lb/h", "t/h"), "flow"),
    **dict.fromkeys(("W", "kW", "MJ/h", "MMBtu/h", "hp"), "duty_or_power"), **dict.fromkeys(("kg/m3", "m3/kg"), "density"),
    **dict.fromkeys(("Pa", "kPa", "bar", "atm", "psia"), "pressure"), "cm2/s": "diffusion", "USD": "cost", "mol/kg": "loading",
    **dict.fromkeys(("m2", "cm2", "mm"), "size"), **dict.fromkeys(("kJ/kg", "kJ/kmol", "kJ/(kg*K)"), "caloric"),
}
_FACTOR = {"K": 1.0, "degC": 1.0, "degF": 1 / 1.8, "%": 0.01}  # of a difference


def quantity(row: Mapping[str, Any]) -> str:
    """What a compared value is, from its path and its unit; "other" for what stands alone."""
    if row.get("quantity"):
        return _BUBBLE[row["quantity"]]
    parts = (row.get("path") or "").split(".")
    if "duty" in parts[-1]:  # also a duty per kg of feed
        return "duty_or_power"
    if "speed_of_sound" in parts:
        return "speed_of_sound"
    if "ph" in parts:
        return "ph"
    if any("fraction" in p for p in parts) or "conversion" in parts:
        return "fraction"
    if any(p.endswith("_coefficient") for p in parts) and row["unit"] == "1":
        return "activity"
    if "pressure_drop" in parts:
        return "pressure_drop"
    return _BY_UNIT.get(row["unit"], "other")


def _method(case: Mapping[str, Any], row: Mapping[str, Any], name: str) -> str:
    """The property method, or the calculation; two equations for the same number are two methods."""
    if name == "diffusion":
        return row["path"].split(".")[-1]
    return row["model"] or case["calculation"]


def _error(row: Mapping[str, Any], name: str) -> tuple[str, float]:
    difference = row["value"] - row["reference"]
    if row["unit"] in ("K", "degC", "degF"):
        return "K", difference * _FACTOR[row["unit"]]
    if name in _DIFFERENCE_1:
        return "1", difference * _FACTOR.get(row["unit"], 1.0)
    return "relative", difference / abs(row["reference"]) if row["reference"] else math.inf


def statistics(results: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """`results`: [{"case": the case, "answer": the answer of `benchmark`}]. A case that has no rows, because it failed, gives none."""
    groups: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    for result in results:
        case, rows = result["case"], result["answer"]["rows"]
        size: dict[tuple[str, str], float] = {}
        for r in rows:
            key = quantity(r), r["unit"]
            size[key] = max(size.get(key, 0.0), abs(r["reference"]))
        for r in rows:
            name = quantity(r)
            group = groups.setdefault((case["group"], name, _method(case, r, name), case["source"]["kind"]),
                                      {"errors": [], "without_value": 0, "near_zero": 0, "cases": []})
            if case["id"] not in group["cases"]:
                group["cases"].append(case["id"])
            if r["value"] is None:
                group["without_value"] += 1
                continue
            scale, error = _error(r, name)
            if scale == "relative" and name in _CAN_VANISH and abs(r["reference"]) < NEAR_ZERO * size[name, r["unit"]] or not math.isfinite(error):
                group["near_zero"] += 1
                continue
            group["errors"].append((scale, error, case["id"], r))
    out = []
    for (field, name, method, evidence), g in groups.items():
        errors = [e for _, e, _, _ in g["errors"]]
        n = len(errors)
        line = {"group": field, "quantity": name, "method": method, "evidence": evidence, "points": n, "scale": g["errors"][0][0] if n else None,
                "mean_absolute": math.fsum(map(abs, errors)) / n if n else None, "root_mean_square": math.sqrt(math.fsum(e * e for e in errors) / n) if n else None,
                "bias": math.fsum(errors) / n if n else None, "largest": None, "without_value": g["without_value"], "near_zero": g["near_zero"], "cases": g["cases"]}
        if n:
            _, error, case_id, r = max(g["errors"], key=lambda e: abs(e[1]))
            line["largest"] = {"error": error, "case": case_id, "label": r["label"], "reference": r["reference"], "value": r["value"], "unit": r["unit"]}
        out.append(line)
    kinds = ("experiment", "standard", "textbook", "simulator")
    return sorted(out, key=lambda x: (x["group"], x["quantity"], kinds.index(x["evidence"]), x["method"]))
