"""Reference adapter execution and boundary checks for a selected unit."""

from __future__ import annotations

import math
from dataclasses import replace
from datetime import datetime, timezone
from typing import Any

from ..adapter import Issue, OPDDocument, Severity, SimulationResult, Target
from ..models import Flowsheet, Stream, Unit

from . import reference as ref


def unit_executor(adapter, fs, th, own, ins, outs, states, solids, live,
                  unit_results, profiles, traces, unit_warnings, failed):
    """Build the same unit step for a full flowsheet or a scoped boundary."""
    def solve_unit(uid: str) -> Issue | None:
        u = fs.unit(uid)
        assert u is not None
        inlets = {port: states[sid] for port, sid in ins.get(uid, {}).items()}
        parts = {port: solids.get(sid, {}) for port, sid in ins.get(uid, {}).items()}
        try:
            outlets, results, carried = ref.calculate_unit(
                u, inlets, outs.get(uid, {}), fs, th, own.get(uid), adapter.own_units.get(uid), parts, live, solids if u.type == "feed" else {})
        except (ref._InputError, ref.slurry.SolidsError) as exc:
            if found := getattr(exc, "trace", None):
                failed[uid] = found
            return exc.issue
        except ref.EquilibriumError as exc:  # e.g. a component without formation data in a reactor
            return ref._error(exc.code, "unit", u.id, target=u.id, **exc.params)
        except Exception as exc:  # thermo did not converge or rejected the input
            return ref._error("calculation_failed", "unit", u.id, target=u.id,
                          detail=f"{type(exc).__name__}: {exc}")
        if live:
            for port, sid in outs.get(uid, {}).items():
                solids.pop(sid, None)
                if carried.get(port):
                    solids[sid] = carried[port]
        for port, state in outlets.items():
            states[outs[uid][port]] = state
        unit_results.pop(uid, None)
        failed.pop(uid, None)
        profile = results.pop(ref._PROFILE, None)
        if profile is not None:
            profiles[uid] = profile
        unit_warnings[uid] = results.pop(ref._WARNINGS, [])
        found = results.pop(ref._TRACE, None)
        if found is None:
            traces.pop(uid, None)
        else:
            traces[uid] = found
        if results:
            unit_results[uid] = results
        return None

    return solve_unit


def inlet_details(states: dict[str, ref._State], ids: list[str]) -> dict[str, Any]:
    """Lossless additions to the stream results used only to restart an inlet."""
    details = {}
    for sid, st in states.items():
        extra = {}
        if st.F <= ref._ZERO_FLOW and st.zs is not None:
            extra["mole_fractions"] = dict(zip(ids, st.zs))
            if st.H is not None:
                extra["molar_enthalpy"] = ref._q(st.H, "J/mol")
            if st.VF is not None:
                extra["vapor_fraction"] = ref._q(st.VF, "1")
        if getattr(st, "unsettled", False):
            extra["unsettled"] = True
        if extra:
            details[sid] = extra
    return details


def _boundary_state(raw: dict[str, Any], ids: list[str]) -> tuple[ref._State, dict]:
    """Restore solver inputs from an in-memory full response, using SI."""
    def quantity(name, unit):
        q = raw[name]
        if q["unit"] != unit or not math.isfinite(q["value"]):
            raise ValueError(name)
        return q["value"]

    T = quantity("temperature", "K")
    P = quantity("pressure", "Pa")
    F = quantity("molar_flow", "mol/s")
    zs = raw.get("mole_fractions")
    if T <= 0 or P <= 0 or F < 0 or (F > ref._ZERO_FLOW and not zs):
        raise ValueError("invalid state")
    if zs and (set(zs) != set(ids) or any(not math.isfinite(z) or z < 0 for z in zs.values())
               or not math.isclose(sum(zs.values()), 1, abs_tol=1e-6)):
        raise ValueError("invalid composition")
    H = quantity("molar_enthalpy", "J/mol") if F > ref._ZERO_FLOW or "molar_enthalpy" in raw else None
    VF = quantity("vapor_fraction", "1") if F > ref._ZERO_FLOW or "vapor_fraction" in raw else None
    if VF is not None and not 0 <= VF <= 1:
        raise ValueError("invalid vapour fraction")
    state = ref._State(T, P, F, [zs[cid] for cid in ids] if zs else None, H, VF)
    if raw.get("unsettled") is True:
        state.unsettled = True
    return state, raw.get("solids", {})


def _upstream(doc: OPDDocument, inlet: Stream) -> tuple:
    """Compare only inputs and graph dependencies of this computed inlet."""
    units = {u["id"]: u for u in doc.get("units", [])}
    streams = doc.get("streams", [])
    parents = {inlet.from_.unit}
    pending = list(parents)
    for uid in pending:
        for stream in streams:
            if stream["to"]["unit"] == uid:
                source = stream["from"]["unit"]
                if source not in parents:
                    parents.add(source)
                    pending.append(source)

    def physical(items):
        return [{k: v for k, v in item.items() if k != "label"} for item in items]

    study = doc.get("study")
    return (doc.get("components"), doc.get("thermo"), study, doc.get("economics") if study else None,
            physical(u for u in units.values() if u["id"] in parents),
            physical(s for s in streams if s["from"]["unit"] in parents or s["to"]["unit"] in parents))


def _scope_issue(code: str, kind: str, target: str | None, **params: Any) -> Issue:
    return Issue(Severity.ERROR, code, code, Target(kind, target), params)


def _references(value: Any, ids: set[str]) -> bool:
    if isinstance(value, str):
        return value in ids
    if isinstance(value, dict):
        return any(_references(item, ids) for item in value.values())
    if isinstance(value, list):
        return any(_references(item, ids) for item in value)
    return False


def _couplings(fs: Flowsheet, unit: Unit, boundary: list[Stream]) -> list[Issue]:
    def issue(code, cause):
        return _scope_issue(code, "unit", unit.id, id=unit.id, cause=cause)
    edges = [ref.Edge(s.id, s.from_.unit, s.to.unit) for s in fs.streams]
    blocks = ref.solve_plan(list(dict.fromkeys(u.id for u in fs.units)), edges)
    loop = next((b for b in blocks if unit.id in b.units and b.is_loop), None)
    if loop:
        return [issue("scope.loop", ", ".join(loop.units))]
    study = fs.study
    stream_ids = {s.id for s in boundary}
    feed_ids = {s.from_.unit for s in boundary if fs.unit(s.from_.unit) and fs.unit(s.from_.unit).type == "feed"}
    unit_ids = {unit.id, *feed_ids}

    def reachable(reverse: bool) -> set[tuple[str, str]]:
        links: dict[tuple[str, str], list[tuple[str, str]]] = {}
        for s in fs.streams:
            source, target = ("unit", s.from_.unit), ("unit", s.to.unit)
            if reverse:
                source, target = target, source
            stream = ("stream", s.id)
            links.setdefault(source, []).append(stream)
            links.setdefault(stream, []).append(target)
        pending = [("unit", unit.id)]
        seen = set(pending)
        for node in pending:
            for connected in links.get(node, ()):
                if connected not in seen:
                    seen.add(connected)
                    pending.append(connected)
        return seen

    def touches(*variables):
        return any(v.kind in {"formula", "plant"} or v.kind == "unit" and v.id in unit_ids
                   or v.kind == "stream" and v.id in stream_ids for v in variables)

    found = []
    if study:
        upstream, downstream = reachable(True), reachable(False)

        def surrounds(variable, observe):
            return (variable.kind, variable.id) in upstream and (observe.kind, observe.id) in downstream

        for spec in study.adjust:
            if touches(spec.variable, spec.observe) or surrounds(spec.variable, spec.observe):
                found.append(issue("scope.design", f"{spec.variable.id} / {spec.observe.id}"))
        for spec in study.sets:
            if touches(spec.source, spec.destination) or surrounds(spec.destination, spec.source):
                found.append(issue("scope.controller", f"{spec.source.id} / {spec.destination.id}"))
        for spec in study.formulas:
            inputs = list(spec.variables.values())
            if spec.destination:
                inputs.append(spec.destination)
            if touches(*inputs) or spec.destination and any(surrounds(spec.destination, v) for v in spec.variables.values()):
                found.append(issue("scope.formula", spec.id))
        if study.optimize:
            found.append(issue("scope.optimise", study.optimize.objective.id))
        if study.sensitivity and touches(study.sensitivity.variable, *study.sensitivity.observe):
            found.append(issue("scope.study", study.sensitivity.variable.id))

    # Coupled equipment options can name either end. Drawing-only P&ID
    # instruments have no authority over process inputs.
    linked_ids = {unit.id, *stream_ids}
    for other in fs.units:
        for key in ("controller", "design_spec", "energy_link", "energy_stream", "energy_source",
                    "energy_target", "heat_link", "heat_source", "heat_target"):
            value = other.options.get(key)
            if value and (other.id == unit.id or _references(value, linked_ids)):
                named = value if isinstance(value, str) else other.id
                code = {"controller": "scope.controller", "design_spec": "scope.design"}.get(key, "scope.energy")
                found.append(issue(code, f"{other.id} / {named}" if named != other.id else named))
    return found


def simulate_scope(adapter: ref.ReferenceAdapter, doc: OPDDocument, unit_ids: list[str],
                   prior: OPDDocument, details: dict[str, Any], preview: bool) -> SimulationResult:
    """Check live boundary states and execute one unit without solving its neighbours."""
    doc = {key: value for key, value in doc.items() if key != "results"}

    executed = []

    def reply(issues, result=None, traces=None):
        output = {**doc, "results": result} if result is not None else doc
        return SimulationResult(result is not None, output, issues, adapter.name, adapter.version(),
                                traces or {}, executed=tuple(executed))

    fs, parsed = adapter._parse(doc)
    if fs is None:
        return reply(parsed)
    unit = fs.unit(unit_ids[0]) if len(unit_ids) == 1 else None
    if unit is None or unit.type in {"feed", "product"}:
        return reply([_scope_issue("scope.selection", "unit", None)])
    uid = unit.id
    incoming = [s for s in fs.streams if s.to.unit == uid]
    outgoing = [s for s in fs.streams if s.from_.unit == uid]
    boundary = incoming + outgoing
    ids = {s.id for s in boundary}
    neighbours = {end.unit for s in boundary for end in (s.from_, s.to)}
    issues = [
        i for i in parsed if not i.target or i.target.kind in {"thermo", "component"}
        or i.target.kind == "stream" and i.target.id in ids
        or i.target.kind == "unit" and (i.target.id == uid or
            i.code in {"duplicate_id", "port_used_twice"} and i.target.id in neighbours
            and (i.code == "duplicate_id" or ids.intersection(i.params["streams"])))
    ]
    if any(i.severity is Severity.ERROR for i in issues):
        return reply(issues)
    coupled = _couplings(fs, unit, boundary)
    if coupled:
        return reply(issues + coupled)
    if not fs.components:
        return reply(issues + [ref._error("no_components", "component", None)])

    ins, outs = ref._connections(fs)
    comp_ids = [c.id for c in fs.components]
    method = ref._own_method(fs, unit) if unit.thermo else fs
    feeds = [s for s in incoming if fs.unit(s.from_.unit).type == "feed"]
    saline = fs.thermo.package == "PITZER"
    if saline:
        from . import brine

        try:
            if adapter.own_units or fs.thermo.henry_components or fs.thermo.binary_parameters:
                raise ValueError("Unsupported Pitzer options")
            salts = brine.Salts(fs)
            brine._specs(unit, ins.get(uid, {}), outs.get(uid, {}))
            for s in feeds:
                feed = fs.unit(s.from_.unit)
                brine._specs(feed, {}, outs.get(feed.id, {}))
                if not s.state or s.state.vapor_fraction is not None or not s.state.mole_fractions:
                    raise ValueError(f"{s.id}: Specify feed flow, composition, temperature and pressure")
        except (ValueError, ArithmeticError, KeyError) as exc:
            return reply(issues + [brine._failure(uid, exc)])
    else:
        issues += adapter._check_method(fs, [] if unit.thermo else [unit])
        if unit.thermo:
            issues += [replace(i, target=Target("unit", uid)) for i in adapter._check_method(method, [unit])]
        if uid not in adapter.own_units:
            issues += ref._check_unit(unit, ins.get(uid, {}), outs.get(uid, {}), comp_ids)
        issues += [ref._error(code, "unit", dest, target=dest, **params)
                   for code, dest, params in ref.freezing.check_destinations(fs) if params["stream"] in ids]
    issues += ref._check_si(fs.model_copy(update={"units": [] if saline else [unit], "streams": feeds}))

    old = prior.get("results", {})
    full = (old.get("converged") and old.get("engine") == adapter.name
            and (old.get("engine_version") == adapter.version()
                 or saline and "engine_version" not in old) and "balance" in old)
    states, solids = {}, {}
    for s in incoming:
        if s in feeds:
            issues += ref._check_feed_stream(s)
            if s.state:
                if s.state.mole_fractions == {}:
                    issues.append(ref._missing("stream", s.id, "mole_fractions"))
                for name in ("temperature", "pressure", "vapor_fraction"):
                    value = getattr(s.state, name)
                    limit = 1 if name == "vapor_fraction" else None
                    valid = value is None or (0 <= value.value <= limit if limit is not None else value.value > 0)
                    if not valid:
                        issues.append(ref._error("out_of_range", "stream", s.id, target=s.id, spec=name,
                                                 min=0, max=limit))
            if s.from_.port != "out":
                issues.append(ref._missing("unit", s.from_.unit, "out"))
            continue
        try:
            if not full or _upstream(doc, s) != _upstream(prior, s):
                raise ValueError("stale boundary")
            raw = {**old["streams"][s.id], **details.get(s.id, {})}
            states[s.id], part = _boundary_state(raw, comp_ids)
            if saline:
                states[s.id].solids = part
                if states[s.id].F > 0:
                    states[s.id].gas = {comp_ids.index(cid): n for cid, n in raw["gas"].items()}
            elif part:
                solids[s.id] = part
        except (KeyError, ValueError, TypeError, AttributeError):
            issues.append(_scope_issue("scope.stale", "stream", s.id,
                                     stream=s.id, source=s.from_.unit))
    if preview or any(i.severity is Severity.ERROR for i in issues):
        return reply(issues)

    if saline:
        try:
            for s in feeds:
                states[s.id] = brine._feed(s, salts)[0]
            executed.append(uid)
            outlets, values = brine.solve_unit(unit, {port: states[sid] for port, sid in ins.get(uid, {}).items()},
                                              outs.get(uid, {}), fs, salts)
            output = {s.id: outlets[s.from_.port] for s in outgoing}
            streams = {sid: salts.properties(state) for sid, state in output.items()}
            return reply(issues + brine._notes(salts, output), _results(adapter, streams, {uid: values} if values else {}))
        except (ValueError, ArithmeticError, KeyError) as exc:
            return reply(issues + [brine._failure(uid, exc)])

    try:
        th = ref._Thermo(fs)
        local = ref._Thermo(method) if unit.thermo else th
    except ValueError as exc:
        return reply(issues + [ref._error("unknown_component_data", "component", None, detail=str(exc))])
    issues += th.issues + ref._estimated_formation(fs)
    issues += [replace(i, target=Target("unit", uid)) for i in local.issues if i not in th.issues]
    try:
        solids.update(ref.slurry.feeds(fs.model_copy(update={"streams": feeds})))
    except ref.slurry.SolidsError as exc:
        return reply(issues + [exc.issue])
    for s in feeds:
        try:
            feed = fs.unit(s.from_.unit)
            # Flash a supplied boundary specification. No upstream equipment runs.
            states[s.id] = ref._solve_feed(feed, {}, {"out": s.id}, th, fs)[0]["out"]
        except Exception as exc:
            return reply(issues + [ref._error("calculation_failed", "stream", s.id, target=s.id,
                                             detail=f"{type(exc).__name__}: {exc}")])

    results, profiles, traces, warnings, failed = {}, {}, {}, {}, {}
    own = {uid: (method, local)} if unit.thermo else {}
    solve_unit = unit_executor(adapter, fs, th, own, ins, outs, states, solids, True,
                               results, profiles, traces, warnings, failed)
    executed.append(uid)
    if problem := solve_unit(uid):
        steps = _built_trace(failed.get(uid))
        return reply(issues + [problem], traces={uid: steps} if steps else {})
    if missing := [s.id for s in outgoing if s.id not in states]:
        return reply(issues + [ref._error("calculation_failed", "unit", uid, target=uid,
                                         detail=f"Missing outlet states: {', '.join(missing)}")])
    issues += warnings[uid] + ref._range_issues(fs, th, states)
    if own:
        issues += ref._range_issues(method, local, states)

    output = {s.id: states[s.id] for s in outgoing}
    frozen = {s.id for s in ref.freezing.frozen_streams(fs)}
    streams, stream_traces = {}, {}
    for sid, st in output.items():
        notes = {}
        derived = ref.stream_properties(th, st, notes)
        streams[sid] = {**ref._state_out(st, th.ids), **derived,
                        **({"solids": solids[sid]} if sid in solids else {})}
        if sid in frozen:
            streams[sid].update(ref.freezing.solid_properties(local, st))
        if derived and (steps := ref._ut._build(ref._pt.stream, (th, st, notes, derived))):
            stream_traces[f"stream/{sid}"] = steps
    issues += ref.freezing.issues(fs, output, solids, lambda _: local)
    steps = _built_trace(traces.get(uid))
    return reply(issues, _results(adapter, streams, results,
                                  **({"profiles": profiles} if profiles else {}),
                                  **({"traces": {uid: steps}} if steps else {})), stream_traces)


def _results(adapter, streams, units, **details):
    return {
        "engine": adapter.name, "engine_version": adapter.version(), "converged": True,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "streams": streams, "units": units, **details,
    }


def _built_trace(found):
    if isinstance(found, tuple):
        return ref._ut._build(found[0], found[1:])
    return found
