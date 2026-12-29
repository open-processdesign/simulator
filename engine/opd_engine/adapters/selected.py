"""Isolated execution on the in-memory SI boundary of a successful reference run.

No new thermodynamic model. Keep the original enthalpy and phase fraction
even at saturation, where a second T,P flash would be ambiguous.
"""
from datetime import datetime, timezone
from math import isfinite

from ..adapter import Severity
from ..models import load
from . import reference as ref
from .recycle import Edge, solve_plan


def _upstream(doc, uid):
    parents = {uid}
    pending = [uid]
    while pending:
        child = pending.pop()
        for s in doc["streams"]:
            source = s["from"]["unit"]
            if s["to"]["unit"] == child and source not in parents:
                parents.add(source)
                pending.append(source)

    def physical(items):
        return [{k: v for k, v in item.items() if k != "label"} for item in items]

    return (doc["components"], doc["thermo"], doc.get("study"),
            physical(u for u in doc["units"] if u["id"] in parents and u["id"] != uid),
            physical(s for s in doc["streams"] if s["to"]["unit"] in parents or s["from"]["unit"] in parents - {uid}))


def _boundary(stream, ids):
    def quantity(name, unit):
        q = stream[name]
        if q["unit"] != unit or not isfinite(q["value"]):
            raise ValueError("Invalid inlet quantity")
        return q["value"]

    if stream.get("solids") or quantity("molar_flow", "mol/s") <= ref._ZERO_FLOW:
        raise ValueError("A flowing fluid inlet is required")
    zs = [stream["mole_fractions"][i] for i in ids]
    if any(not isfinite(z) or z < 0 for z in zs) or abs(sum(zs) - 1) > 1e-6:
        raise ValueError("Invalid inlet composition")
    return ref._State(quantity("temperature", "K"), quantity("pressure", "Pa"),
                      quantity("molar_flow", "mol/s"), zs, quantity("molar_enthalpy", "J/mol"),
                      quantity("vapor_fraction", "1"))


def heater(doc, uid, prior):
    adapter = ref.ReferenceAdapter()
    issues = adapter.validate(doc)
    if any(i.severity is Severity.ERROR for i in issues):
        return adapter._result(doc, False, issues), []
    fs = load(doc)
    unit = fs.unit(uid)
    if not unit or unit.type != "heater" or unit.thermo or fs.study or fs.thermo.package == "PITZER":
        raise ValueError("Select a heater using the flowsheet method outside a study")
    edges = [Edge(s.id, s.from_.unit, s.to.unit) for s in fs.streams]
    if any(b.is_loop and uid in b.units for b in solve_plan([u.id for u in fs.units], edges)):
        raise ValueError("Run the full recycle loop")
    ins, outs = ref._connections(fs)
    inlet, outlet = ins[uid]["in"], outs[uid]["out"]
    old = prior.get("results", {})
    if (not old.get("converged") or old.get("engine") != adapter.name or old.get("engine_version") != adapter.version()
            or "balance" not in old or inlet not in old["streams"] or _upstream(doc, uid) != _upstream(prior, uid)):
        raise ValueError("Run all to refresh the inlet")
    th = ref._Thermo(fs)
    state = _boundary(old["streams"][inlet], th.ids)
    try:
        outlets, values, _ = ref.calculate_unit(unit, {"in": state}, outs[uid], fs, th, None, None, {}, False, {})
    except ref._InputError as exc:
        return adapter._result(doc, False, issues + [exc.issue]), [uid]
    except Exception as exc:
        issue = ref._error("calculation_failed", "unit", uid, target=uid, detail=str(exc))
        return adapter._result(doc, False, issues + [issue]), [uid]
    out = outlets["out"]
    issues += th.issues + values.pop(ref._WARNINGS, []) + ref._range_issues(fs, th, {inlet: state, outlet: out})
    trace = values.pop(ref._TRACE)
    notes = {}
    derived = ref.stream_properties(th, out, notes)
    steps = ref._ut._build(ref._pt.stream, (th, out, notes, derived)) if derived else None
    results = {
        "engine": adapter.name, "engine_version": adapter.version(), "converged": True,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "streams": {outlet: {**ref._state_out(out, th.ids), **derived}},
        "units": {uid: values}, "traces": {uid: trace},
    }
    return adapter._result({**doc, "results": results}, True, issues,
                           {f"stream/{outlet}": steps} if steps else {}), [uid]
