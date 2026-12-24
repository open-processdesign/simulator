"""Search measured fouling resistances (T304).

Peng, Xu and Liang (2023), Table 3, report asymptotic deposit resistance per
tube-side area. Clean-bore velocity is Q/(pi D²/4), using the flow rate in the
procedure and uncertainty analysis. Table 1's conflicting unit is documented
with the record. Each experiment describes a point at nominal conditions, not a
general design allowance. No interpolation, extrapolation or area conversion.
"""

from copy import deepcopy
from dataclasses import asdict
from math import isclose

from .adapter import Severity
from .data.fouling import FOULING
from .diagrams import _issue


def fouling(request: dict) -> dict:
    """Filter by service, side, inlet temperature (K) or velocity (m/s).

    Outside the test conditions the result retains the published measurement
    and its source, with a warning and a null SI resistance. Point comparisons
    allow rounding within one part per million.
    """
    records = list(FOULING)
    if not isinstance(request, dict):
        request = {"request": None}
    for key, value in request.items():
        if key in ("service", "side"):
            available = sorted({r[key] for r in records})
            if isinstance(value, str):
                records = [r for r in records if r[key].casefold() == value.casefold()]
                if records:
                    continue
            option = f"{key} (available: {', '.join(available)})"
        elif key in ("temperature", "velocity") and type(value) in (int, float) and 0 < value < float("inf"):
            continue
        else:
            option = key if isinstance(key, str) else "request"
        issue = _issue(Severity.ERROR, "invalid_option", target="fouling", option=option)
        return {"ok": False, "records": [], "issues": [asdict(issue)]}

    issues = []
    results = deepcopy(records)
    for record in results:
        record["resistance"] = {"value": record["published_resistance"]["value"] * 1e-5, "unit": "m^2 K/W"}
        for key, unit in (("temperature", "K"), ("velocity", "m/s")):
            if key not in request:
                continue
            low, high = record["validity"][key]
            value = request[key]
            if low <= value <= high or isclose(value, low, rel_tol=1e-6) or isclose(value, high, rel_tol=1e-6):
                continue
            record["resistance"] = None
            issues.append(asdict(_issue(Severity.WARNING, "out_of_range", target=record["id"],
                                        spec=f"{key} ({unit})", min=low, max=high)))
    return {"ok": True, "records": results, "issues": issues}
