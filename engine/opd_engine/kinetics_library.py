"""Search published rate laws for the reactor adapters (T297/T220).

The data stand as printed in `data/kinetics.py`; here they become a reaction of a reactor in SI units, with energies in J/mol
(kJ/kmol is the same number): an Arrhenius rate with powers of concentrations or partial pressures and, where the source has them,
a reverse rate, an equilibrium factor and a Langmuir–Hinshelwood denominator (`adapters/kinetics.py`). Unreported bounds and
uncertainties are null. This search neither evaluates nor extrapolates a rate.
"""

from copy import deepcopy
from dataclasses import asdict

from .adapter import Severity
from .data.kinetics import KINETICS
from .diagrams import _issue

#: Unit of a printed pre-exponential factor: its SI unit and the factor to it.
_RATE_UNITS = {
    "m^6/(kmol s kg_cat)": ("m^6/(mol s kg_cat)", 1e-3),
    "mol/(s kg_cat bar^2)": ("mol/(s kg_cat Pa^2)", 1e-10),
    "mol/(s kg_cat bar)": ("mol/(s kg_cat Pa)", 1e-5),
    "mol bar^0.5/(s kg_cat)": ("mol Pa^0.5/(s kg_cat)", 1e5**0.5),
    "kmol/(h kg_cat kPa^2)": ("mol/(s kg_cat Pa^2)", 1e3 / 3600 / 1e6),
    "kmol/(h kg_cat kPa)": ("mol/(s kg_cat Pa)", 1 / 3600),
    "mol/(s g_cat Pa^0.234)": ("mol/(s kg_cat Pa^0.234)", 1e3),
    "m^3/(mol s)": ("m^3/(mol s)", 1.0),
    "dm^3/(mol min)": ("m^3/(mol s)", 1e-3 / 60),
}
_ADSORPTION_UNITS = {"1": ("1", 1.0), "bar^-1": ("Pa^-1", 1e-5), "kPa^-1": ("Pa^-1", 1e-3), "bar^-0.5": ("Pa^-0.5", 1e5**-0.5), "kPa^-0.5": ("Pa^-0.5", 1e3**-0.5)}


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
            available = sorted({choice for _, names in choices for choice in names if choice})
            if isinstance(value, str):
                records = [r for r, names in choices if any(name and value.casefold() == name.casefold() for name in names)]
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
        unit, factor = _RATE_UNITS[record["published_units"]["A"]]
        record["si_units"] = {"A": unit, "Ea": "J/mol"}

        def named(orders: dict) -> dict:
            return {ids[c]: n for c, n in orders.items()}

        def rate(term: dict) -> dict:
            term["si"] = {"A": term["A"] * factor, "Ea": term["Ea"]}
            return {"k0": term["si"]["A"], "Ea": term["si"]["Ea"], "orders": named(term["orders"])}

        reaction = {"stoichiometry": named(record["stoichiometry"]), "basis": record["basis"], "per": record["per"], **rate(record["forward"])}
        if "reverse" in record:
            reaction["reverse"] = rate(record["reverse"])
        if "equilibrium" in record:
            reaction["equilibrium"] = deepcopy(record["equilibrium"])
        if "adsorption" in record:
            for term in record["adsorption"]["terms"]:
                si_unit, scale = _ADSORPTION_UNITS[term["unit"]]
                term["si"] = {"K0": term["K0"] * scale, "unit": si_unit}
            reaction["adsorption"] = {"terms": [{"K0": t["si"]["K0"], "dH": t["dH"], "orders": named(t["orders"])} for t in record["adsorption"]["terms"]],
                                      "exponent": record["adsorption"]["exponent"]}
        temperature = request.get("temperature")
        record["reaction"] = reaction
        if temperature is not None and record["validity"]["temperature"] is not None:
            low, high = record["validity"]["temperature"]
            if not low <= temperature <= high:
                record["reaction"] = None
                issues.append(asdict(_issue(Severity.WARNING, "out_of_range", target=record["id"], spec="temperature (K)", min=low, max=high)))
    return {"ok": True, "records": results, "issues": issues}
