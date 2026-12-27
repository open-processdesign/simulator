"""What a flowsheet costs with the results of one property method (T1420).

    cost(solved, {"operating_hours": h/year, "capital_charge": 1/year, "cepci"?: number}) -> {"ok", "issues", "basis",
        "complete", "missing": [units], "equipment": [...], "loads": [...], "totals": {"capital", "utilities", "annual"}}

It adds up what the engine has: `costing.py` for the equipment, `utilities.py` for the duties and powers, and
`hydraulics.py` for the diameter of a rigorous column that has none in its results, as the comparison of distillation sequences
does (T1374). The annual cost is the total module cost times the capital charge plus the utilities; feeds, products, labour and
maintenance are not in it. `basis` is what every method of one comparison shares; the prices are the defaults of `utilities.py`.
If something has no size or no utility, `complete` is false, `missing` names the units and there is no annual cost.
"""

from __future__ import annotations

import copy
from typing import Any

from ..adapter import Severity
from ..costing import BASE_CEPCI, costing
from ..diagrams import DiagramError, _issue, _number
from ..hydraulics import hydraulics
from ..utilities import utilities

HOURS_MAX = 366 * 24


def cost(solved: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """See the head of this file; never raises for bad input."""
    nothing: dict[str, Any] = {"ok": False, "basis": None, "complete": False, "missing": [], "equipment": [], "loads": [], "totals": {}}
    try:
        hours, charge = (_number(request, name) for name in ("operating_hours", "capital_charge"))
        if hours > HOURS_MAX:
            raise DiagramError("out_of_range", target="operating_hours", spec="operating_hours", min=0, max=HOURS_MAX)
        index = _number({"cepci": request.get("cepci") or (solved.get("economics") or {}).get("estimate_cepci") or BASE_CEPCI}, "cepci")
    except DiagramError as exc:
        return {**nothing, "issues": [_issue(Severity.ERROR, exc.code, **exc.params)]}
    doc, missing = copy.deepcopy(solved), []
    results = ((doc.get("results") or {}).get("units")) or {}
    for u in doc.get("units") or []:
        if u.get("type") != "distillation_column" or u["id"] not in results or "column_diameter" in results[u["id"]]:
            continue
        size = hydraulics(doc, {"unit": u["id"]})
        if size["ok"]:
            for name, key in (("column_diameter", "diameter"), ("column_active_height", "height"), ("column_actual_trays", "actual_trays")):
                if key in size["values"]:
                    results[u["id"]][name] = size["values"][key]
    plan = utilities(doc, {"operating_time": hours * 3600})
    equipment = costing(doc, {"cepci": index})
    issues = [*plan["issues"], *equipment["issues"]]
    if not plan["ok"] or not equipment["ok"]:
        return {**nothing, "issues": issues}
    missing = [row["unit"] for row in plan["loads"] if not row["utility"]]
    missing += [i.target.id for i in equipment["issues"] if i.code in ("cost_size_missing", "cost_pressure") and i.target and i.target.id]
    capital, running = equipment["totals"]["total_module_cost"]["value"], plan["totals"]["annual_cost"]["value"]
    complete = plan["complete"] and equipment["complete"]
    totals = {"capital": {"value": capital, "unit": "USD"}, "utilities": {"value": running, "unit": "USD/year"}}
    if complete:
        totals["annual"] = {"value": running + capital * charge, "unit": "USD/year"}
    return {"ok": True, "issues": issues, "basis": {"operating_hours": hours, "capital_charge": charge, "cepci": index, "currency": "USD",
                                                    "prices": {name: u["price"] for name, u in plan["catalogue"].items()}},
            "complete": complete, "missing": list(dict.fromkeys(missing)), "equipment": equipment["equipment"], "loads": plan["loads"], "totals": totals}
