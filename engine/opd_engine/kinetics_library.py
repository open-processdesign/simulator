"""Search published rate laws for the reactor adapters (T297/T220).

Banchero and Gozzelino (2018), equation 2 and Table 1, give a net extent rate
per kg of dry catalyst, with a second-order concentration term in each direction.
Each A is divided by 1000 for concentrations in mol/m³ and extent in mol; kJ/kmol
and J/mol have the same numerical value. Unreported bounds and parameter
uncertainty are null. This search neither evaluates nor extrapolates a rate.
"""

from copy import deepcopy
from dataclasses import asdict

from .adapter import Severity
from .data.kinetics import KINETICS
from .diagrams import _issue


def kinetics_library(request: dict) -> dict:
    """Filter by component name or CAS, phase, catalyst and temperature (K).

    In-range records include a reactor reaction keyed by CAS, or by the
    caller's IDs with a complete CAS-to-ID map in component_ids. The reactor
    also needs the record's phase and its own catalyst loading and thermal inputs.
    """
    target = "kinetics_library"
    issues = []
    records = list(KINETICS)
    if not isinstance(request, dict):
        request = {"request": None}
    for key, value in request.items():
        if key in ("phase", "catalyst", "component"):
            choices = [(r, [*r["components"], *r["components"].values()] if key == "component" else [r[key]])
                       for r in records]
            available = sorted({choice for _, names in choices for choice in names})
            if isinstance(value, str):
                records = [r for r, names in choices if any(value.casefold() == name.casefold() for name in names)]
                if records:
                    continue
            option = f"{key} (available: {', '.join(available)})"
        elif key == "temperature" and type(value) in (int, float) and 0 < value < float("inf"):
            continue
        elif key == "component_ids" and isinstance(value, dict) and all(
            isinstance(c, str) and isinstance(v, str) and v.strip() for c, v in value.items()
        ) and len(set(value.values())) == len(value):
            continue
        else:
            option = key if isinstance(key, str) else "request"
        issue = _issue(Severity.ERROR, "invalid_option", target=target, option=option)
        return {"ok": False, "records": [], "issues": [asdict(issue)]}

    results = deepcopy(records)
    for record in results:
        ids = request.get("component_ids", {cas: cas for cas in record["components"]})
        if not record["components"].keys() <= ids.keys():
            available = ", ".join(record["components"])
            issue = _issue(Severity.ERROR, "invalid_option", target=target,
                           option=f"component_ids (required CAS: {available})")
            return {"ok": False, "records": [], "issues": [asdict(issue)]}
        terms = []
        for direction in ("forward", "reverse"):
            term = record[direction]
            term["si"] = {"A": term["A"] / 1000, "Ea": term["Ea"]}
            terms.append({"k0": term["si"]["A"], "Ea": term["si"]["Ea"],
                          "orders": {ids[c]: order for c, order in term["orders"].items()}})
        record["si_units"] = {"A": "m^6/(mol s kg_cat)", "Ea": "J/mol"}
        low, high = record["validity"]["temperature"]
        temperature = request.get("temperature")
        record["reaction"] = None
        if temperature is not None and not low <= temperature <= high:
            issues.append(asdict(_issue(Severity.WARNING, "out_of_range", target=record["id"],
                                        spec="temperature (K)", min=low, max=high)))
            continue
        record["reaction"] = {
            "stoichiometry": {ids[c]: nu for c, nu in record["stoichiometry"].items()},
            "basis": record["basis"], "per": record["per"], **terms[0], "reverse": terms[1],
        }
    return {"ok": True, "records": results, "issues": issues}
