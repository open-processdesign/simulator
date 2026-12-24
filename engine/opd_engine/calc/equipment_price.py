"""Purchased and installed cost of one item of equipment from open data (T502-T506).

Source: DOE/NETL-2002/1169 (`data/netl_costs.py`), 1998 dollars, order-of-magnitude to budget accuracy (+50/-30 % by the report).

Size (T502)
    log-log interpolation between the printed points; nothing outside them. A column is also interpolated between its diameters (log)
    and numbers of trays (linear).
Pressure (T504)
    Vessels and tray columns are printed at 15 and 150 psig: linear in between, 15 psig below it, no answer above 150 psig. `pressure_factor`
    is the ratio to the 15 psig item. Other equipment has the one design pressure of `basis`.
Material (T503)
    `material_factor` of table 7 multiplies the purchased cost of the carbon steel item. Setting, piping and the other bulk items keep
    their carbon steel cost (our assumption: they are counted on the bare carbon steel equipment, as the report's method does).
Installation (T505, T506)
    `installed_cost` is the printed installed cost of that item at that size. `factored_installed_cost` builds it instead from the setting
    labour of table 6 and the bulk factors of tables 2-5 for the kind of process, the temperature class (400 °F) and the pressure class
    (150 psig); the table shows piping and instruments among them. It is left out for equipment that table 6 does not name. Both are given because they differ, mostly for small items.
Date
    cost x index / 389.5, the Chemical Engineering Plant Cost Index of 1998 in the report. The present index is the user's.
"""

from __future__ import annotations

import math
from typing import Any

from ..data.netl_costs import BASE_INDEX, BULK_FACTORS, BULKS, COLUMNS, CURVES, MATERIALS, SI
from .core import Problem, answer, choice, known, note, number, q, warning

ATMOSPHERE, PSI = 101325.0, 6894.757293168
LOW, HIGH = 15 * PSI, 150 * PSI  # gauge
HOT = (400 + 459.67) / 1.8
SETTING = {"sieve_tray_column": 30, "valve_tray_column": 30}
#: The item of `costing` that describes the same equipment, for a comparison.
TURTON = {"vertical_vessel": ("vertical_vessel", 1.0), "shell_and_tube": ("fixed_tube_sheet", 1.0), "furnace": ("fired_heater", 1e-3)}


def _line(points: list[tuple[float, ...]], x: float, column: int, log: bool = True) -> float:
    """Between the points that have this column; log-log, or linear in x with a log cost."""
    rows = [p for p in points if p[column] is not None]
    if x > rows[-1][0] * (1 + 1e-9) or x < rows[0][0] * (1 - 1e-9):
        return math.nan
    k = next((i for i, p in enumerate(rows[1:]) if x <= p[0]), len(rows) - 2)
    (x0, y0), (x1, y1) = ((p[0], p[column]) for p in rows[k:k + 2])
    t = math.log(x / x0) / math.log(x1 / x0) if log else (x - x0) / (x1 - x0)
    return y0 * (y1 / y0) ** t


def limits(name: str) -> tuple[float, float, str]:
    """Smallest and largest size and its SI unit (diameter of a column)."""
    if name in COLUMNS:
        return min(COLUMNS[name]) * 0.3048, max(COLUMNS[name]) * 0.3048, "m"
    unit, points, *_ = CURVES[name]
    scale, si = SI[unit]
    return points[0][0] * scale, points[-1][0] * scale, si


def base_costs(name: str, size: float, gauge: float = 0.0, trays: float | None = None) -> tuple[float, float, float]:
    """(purchased, installed, pressure factor) in 1998 dollars for one carbon steel item inside the printed range. Installed is NaN where the report prints none."""
    if name in COLUMNS:
        points = [(d, *(_line(rows, trays, c, log=False) for c in (1, 2, 3, 4))) for d, rows in COLUMNS[name].items()]
        x, both = size / 0.3048, True
    else:
        unit, points, *_ = CURVES[name]
        x, both = size / SI[unit][0], len(points[0]) > 3
    low = [_line(points, x, c) for c in (1, 2)]
    if not both:
        return low[0], low[1], 1.0
    if gauge > HIGH * (1 + 1e-9):
        raise Problem("price_pressure", spec="design_pressure", max=float(f"{(HIGH + ATMOSPHERE) / 1e5:.4g}"))
    t = max(0.0, (gauge - LOW) / (HIGH - LOW))
    cost = [a + t * (_line(points, x, c) - a) if t else a for a, c in zip(low, (3, 4))]
    return cost[0], cost[1], cost[0] / low[0]


def bulk_items(process: str, hot: bool, high: bool, bare: float) -> list[tuple[str, float, float]]:
    """(item, material, labour) for a bare equipment cost."""
    return [(name, bare * m / 100, bare * m / 100 * w / 100) for name, (m, w) in zip(BULKS, BULK_FACTORS[process][hot, high], strict=True)]


def equipment_price(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    kinds = (*CURVES, *COLUMNS)
    name = choice(request, "equipment", kinds)
    low, high, si = limits(name)
    key = f"size_{si.replace('/', '_')}"
    known(request, ("equipment", key, "trays", "count", "design_pressure", "temperature", "material", "process", "index"))
    size = number(request, key)
    if not low * (1 - 1e-9) <= size <= high * (1 + 1e-9):
        raise Problem("out_of_range", spec=key, min=float(f"{low:.4g}"), max=float(f"{high:.4g}"))
    trays = number(request, "trays", low=2, high=60, closed=True, whole=True) if name in COLUMNS else None
    count = number(request, "count", 1, high=1000, whole=True)
    gauge = number(request, "design_pressure", ATMOSPHERE) - ATMOSPHERE
    hot = number(request, "temperature", 298.15) > HOT
    family = "other" if name in COLUMNS else CURVES[name][2]
    material = choice(request, "material", {m for table in MATERIALS.values() for m in table}, "carbon_steel")
    if material != "carbon_steel" and material not in MATERIALS.get(family, {}):
        raise Problem("price_material")
    factor = MATERIALS[family][material] if family else 1.0
    index = number(request, "index", BASE_INDEX) / BASE_INDEX
    process = choice(request, "process", BULK_FACTORS, "liquid")
    setting = SETTING.get(name) or CURVES[name][3]

    bare, installed, pressure = base_costs(name, size, gauge, trays)
    scale, issues = index * count, []
    extra = bare * (factor - 1)
    rows: list[list[Any]] = [["setting", 0.0, bare * setting / 100 * scale, bare * setting / 100 * scale, setting / 100]] if setting else []
    for item, m, w in bulk_items(process, hot, gauge > HIGH, bare):
        rows.append([item, m * scale, w * scale, (m + w) * scale, (m + w) / bare])
    share = {row[0]: row[3] for row in rows}
    values = {"purchase_cost": q((bare + extra) * scale, "USD")}
    if math.isfinite(installed):
        values["installed_cost"] = q((installed + extra) * scale, "USD")
        values["installation_ratio"] = q((installed + extra) / (bare + extra), "1")
    else:
        issues.append(note("price_not_printed"))
    if setting:
        values["factored_installed_cost"] = q((bare * (1 + sum(row[4] for row in rows)) + extra) * scale, "USD")
    values |= {"piping_cost": q(share["piping"], "USD"), "instrument_cost": q(share["instruments"], "USD"),
               "material_factor": q(factor, "1"), "pressure_factor": q(pressure, "1")}
    if name in TURTON:
        from ..costing import _DATA, BASE_CEPCI, _base_cost

        other, unit = TURTON[name]
        if _DATA[other]["range"][0] <= size * unit <= _DATA[other]["range"][1]:
            values["other_purchase_cost"] = q(_base_cost(_DATA[other], size * unit) * index * BASE_INDEX / BASE_CEPCI * count, "USD")
    if name not in COLUMNS and len(CURVES[name][1][0]) <= 3 and gauge > HIGH * (1 + 1e-9) and name not in ("furnace", "reciprocating_compressor_440"):
        issues.append(warning("price_design_pressure"))
    sizes = [low * (high / low) ** (k / 40) for k in range(41)]
    curve = [base_costs(name, x, gauge, trays) for x in sizes]
    columns = {key: {"unit": si, "values": sizes}, "purchased": {"unit": "USD", "values": [(a * factor) * index for a, *_ in curve]},
               "installed": {"unit": "USD", "values": [(b + a * (factor - 1)) * index if math.isfinite(b) else None for a, b, _ in curve]}}
    table = {"columns": [{"key": "item", "unit": "text"}, {"key": "material_cost", "unit": "USD"}, {"key": "labour_cost", "unit": "USD"}, {"key": "total", "unit": "USD"}, {"key": "of_equipment", "unit": "1"}], "rows": rows}
    return answer(values, issues, columns=columns, tables={"installation": table})
