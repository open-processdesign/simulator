"""Compare a replacement at the original pressure service or heat duty."""

from copy import deepcopy
from math import isclose, isfinite

from ..runtime import costing, simulate, utilities

SWAP = {"valve": "expander", "expander": "valve", "compressor": "multistage_compressor",
        "multistage_compressor": "compressor"}


def _port(doc, uid, port, direction):
    return next(s for s in doc["streams"] if s[direction] == {"unit": uid, "port": port})


def _same(a, b):
    return isclose(a, b, rel_tol=1e-7, abs_tol=1e-9)


def _matches(a, b):
    x, y = a["mole_fractions"], b["mole_fractions"]
    return all(_same(a[k]["value"], b[k]["value"]) for k in
               ("molar_flow", "temperature", "pressure", "vapor_fraction")) and all(
        _same(x.get(k, 0), y.get(k, 0)) for k in x.keys() | y.keys())


def _description(doc, result, ids):
    costs = costing(result, {})
    supply = utilities(result, {})
    rows = [r for r in costs["equipment"] if r["unit"] in ids]
    missing = sorted(set(ids) - {r["unit"] for r in rows})
    return {"document": doc, "equipment": {
        uid: {key: value for key, value in result["results"]["units"][uid].items()
              if key in ("duty", "power", "intercooling_duty", "ua", "overdesign")} for uid in ids},
        "missing": missing, "extrapolated": any(r["extrapolated"] for r in rows),
        "capital": costs["totals"].get("total_module_cost") if not missing and costs["complete"] else None,
        "annual": supply["totals"].get("annual_cost") if supply["complete"] else None}


def _pressure(doc, unit, request, states):
    uid = unit["id"]
    outlet = _port(doc, uid, "out", "from")
    target = states[outlet["id"]]
    kind = SWAP[unit["type"]]
    specs = {"pressure": target["pressure"]}
    if kind != "valve":
        efficiency = request.get("efficiency")
        if type(efficiency) not in (int, float) or not 0 < efficiency <= 1:
            raise ValueError("efficiency")
        specs["efficiency"] = {"value": efficiency, "unit": "1"}
    if kind == "multistage_compressor":
        n, temperature = request.get("stages"), request.get("intercool")
        if type(n) is not int or n < 2 or type(temperature) not in (int, float) or not isfinite(temperature) or temperature <= 0:
            raise ValueError("stages")
        specs.update(number_of_stages={"value": n, "unit": "1"},
                     intercool_temperature={"value": temperature, "unit": "K"})
    unit.update(type=kind, specs=specs, options={})
    used = {x["id"] for x in doc["streams"] + doc["units"]}
    index = 1
    while {f"Trim{index}", f"Link{index}"} & used:
        index += 1
    trim = f"Trim{index}"
    doc["units"].append({"id": trim, "type": "heater", "specs": {"temperature": target["temperature"]}})
    doc["streams"].append({"id": f"Link{index}", "from": outlet["from"], "to": {"unit": trim, "port": "in"}})
    outlet["from"] = {"unit": trim, "port": "out"}
    layout = doc.get("layout", {})
    if uid in layout:
        layout[uid].pop("symbol", None)
        layout[trim] = {"x": layout[uid]["x"], "y": layout[uid]["y"] + 150}
    return [uid, trim]


def _exchanger(doc, unit, request, results):
    uid = unit["id"]
    specs = {"duty": results["units"][uid]["duty"]}
    for side in ("hot", "cold"):
        def pressure(port, direction):
            sid = _port(doc, uid, port, direction)["id"]
            return results["streams"][sid]["pressure"]["value"]
        drop = pressure(side + "_in", "to") - pressure(side + "_out", "from")
        specs[side + "_pressure_drop"] = {"value": drop, "unit": "Pa"}
    flow = request.get("flow")
    if flow not in ("co_current", "counter_current", "plate"):
        raise ValueError("flow")
    options = {"flow": flow}
    if flow == "plate":
        options = {"geometry": {"type": "plate", "plates": request.get("plates"),
                                "chevron_angle": request.get("angle")}}
    unit.update(specs=specs, options=options)
    doc.get("layout", {}).get(uid, {}).pop("symbol", None)
    return [uid]


def compare(document, request):
    """Solve ordinary OPD copies. Only matched copies are offered to open."""
    failed = {"ok": True, "issues": []}
    base = deepcopy(document)
    base.pop("results", None)
    if base.get("assignment") or base.get("study"):
        return {**failed, "reason": "study"}
    uid = request.get("unit")
    candidate = deepcopy(base)
    unit = next((u for u in candidate["units"] if u["id"] == uid), None)
    if not unit or unit["type"] not in (*SWAP, "heat_exchanger"):
        return {**failed, "reason": "unit"}
    first = simulate(base)
    if not first["converged"]:
        return {**failed, "reason": "base", "issues": first["issues"]}
    solved = first["document"]
    results = solved["results"]
    exchanger = unit["type"] == "heat_exchanger"
    try:
        ids = (_exchanger(candidate, unit, request, results) if exchanger else
               _pressure(candidate, unit, request, results["streams"]))
    except (ValueError, KeyError, StopIteration):
        return {**failed, "reason": "inputs"}
    unit.pop("label", None)
    candidate["name"] = f"{base['name']} · {uid} · {request.get('flow') if exchanger else unit['type']}"
    candidate.pop("description", None)
    second = simulate(candidate)
    if not second["converged"]:
        return {**failed, "reason": "solve", "issues": second["issues"]}
    other = second["document"]
    check = other["results"]
    ends = {u["id"] for u in base["units"] if u["type"] in ("feed", "product")} | {uid}
    for stream in base["streams"]:
        if stream["from"]["unit"] in ends or stream["to"]["unit"] in ends:
            sid = stream["id"]
            if not _matches(results["streams"][sid], check["streams"][sid]):
                return {**failed, "reason": "mismatch", "stream": sid}
    if exchanger:
        a, b = results["units"][uid], check["units"][uid]
        if not _same(a["duty"]["value"], b["duty"]["value"]):
            return {**failed, "reason": "mismatch"}
        if request["flow"] == "plate" and b.get("overdesign", {}).get("value", -1) < 0:
            return {**failed, "reason": "area"}
    return {"ok": True, "issues": first["issues"] + second["issues"],
            "cases": [_description(base, solved, [uid]), _description(candidate, other, ids)]}
