"""Reference adapter execution and boundary checks for a selected subgraph."""

from __future__ import annotations

import copy
import math
from dataclasses import replace
from datetime import datetime, timezone
from typing import Any

from ..adapter import Issue, OPDDocument, Severity, SimulationResult, Target
from ..models import Flowsheet, Stream
from ..solve_monitor import enter

from . import reference as ref


def unit_executor(adapter, fs, th, own, ins, outs, states, solids, live,
                  unit_results, profiles, traces, unit_warnings, failed):
    """Build the same unit step for a full flowsheet or a scoped boundary."""
    def solve_unit(uid: str) -> Issue | None:
        u = fs.unit(uid)
        assert u is not None
        inlets = {port: states[sid] for port, sid in ins.get(uid, {}).items()}
        parts = {port: solids.get(sid, {}) for port, sid in ins.get(uid, {}).items()}
        enter(uid)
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
    links = {}
    for stream in streams:
        key = ("stream", stream["id"])
        links.setdefault(("unit", stream["to"]["unit"]), []).append(key)
        links.setdefault(key, []).append(("unit", stream["from"]["unit"]))

    study = doc.get("study") or {}
    all_inputs = [("unit", uid) for uid in units]
    all_inputs += [("stream", stream["id"]) for stream in streams]
    links[("plant", None)] = all_inputs

    def node(variable):
        if variable["kind"] == "plant" or variable.get("field", "").startswith("recovery."):
            return ("plant", None)
        return (variable["kind"], variable["id"])

    def depend(target, variables):
        links.setdefault(target, []).extend(map(node, variables))

    for spec in study.get("sets", ()):
        depend(node(spec["destination"]), [spec["source"]])
    for spec in study.get("formulas", ()):
        target = node(spec["destination"]) if spec.get("destination") else ("formula", spec["id"])
        depend(target, spec.get("variables", {}).values())
    adjusts = study.get("adjust", ())
    for spec in adjusts:
        depend(node(spec["variable"]), [v for other in adjusts for v in (other["observe"], other["variable"])])
    if spec := study.get("optimize"):
        variables = [entry["variable"] for entry in spec["variables"]]
        observed = [spec["objective"], *(c["observe"] for c in spec.get("constraints", ()))]
        for var in variables:
            depend(node(var), [*observed, *variables])
    affected = _walk(links, [("stream", inlet.id)])
    parents = {id_ for kind, id_ in affected if kind == "unit"}
    linked = {id_ for kind, id_ in affected if kind == "stream"}

    def physical(items):
        return [{k: v for k, v in item.items() if k != "label"} for item in items]

    return (doc.get("components"), doc.get("thermo"), study, doc.get("economics") if study else None,
            physical(u for uid, u in units.items() if uid in parents),
            physical(s for s in streams if s["id"] in linked or s["from"]["unit"] in parents
                     or s["to"]["unit"] in parents))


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


def _walk(links, seeds):
    """Reachable objects, including the starting objects."""
    found = set(seeds)
    pending = list(found)
    for node in pending:
        for neighbour in links.get(node, ()):
            if neighbour not in found:
                found.add(neighbour)
                pending.append(neighbour)
    return found


def _links(fs, reverse=False):
    links = {}
    for stream in fs.streams:
        source = ("unit", stream.from_.unit)
        target = ("unit", stream.to.unit)
        if reverse:
            source, target = target, source
        key = ("stream", stream.id)
        links.setdefault(source, []).append(key)
        links.setdefault(key, []).append(target)
    return links


def _couplings(fs, units, produced, feeds):
    """Keep complete study operations on the existing StudyRunner."""
    study = fs.study
    unit_ids = {u.id for u in units}
    uid = units[0].id
    inside = {("unit", id_) for id_ in unit_ids} | {("stream", s.id) for s in produced}
    inputs = inside | {("stream", s.id) for s in feeds}
    upstream = _walk(_links(fs, reverse=True), inside)
    downstream = _walk(_links(fs), inside)
    issues = []

    def refuse(code, cause):
        issues.append(_scope_issue(code, "unit", uid, id=uid, cause=cause))

    filtered = None
    if study:
        formulas = {spec.id: spec for spec in study.formulas}

        def dependencies(variable, seen):
            node = (variable.kind, variable.id)
            if variable.field.startswith("recovery."):
                return {("plant", variable.id)}
            if variable.kind == "formula" and variable.id in formulas and variable.id not in seen:
                return {dep for var in formulas[variable.id].variables.values()
                        for dep in dependencies(var, seen | {variable.id})}
            return {node}

        def include(code, cause, read, write=(), *, observations=False):
            reads = set().union(*(dependencies(v, set()) for v in read))
            writes = {(v.kind, v.id) for v in write}
            used = reads | writes
            # Plant totals are inherently whole-flowsheet observations. Also check
            # feedback that crosses the scope without naming a unit inside it.
            touches = used & inputs or any(kind == "plant" for kind, _ in used)
            crosses = bool(writes & upstream and reads & downstream)
            if not touches and not crosses:
                return False
            if reads <= (inside if observations else inputs) and writes <= inputs:
                return True
            refuse(code, cause)
            return False

        kept = {
            "adjust": [spec for spec in study.adjust if include("scope.design",
                f"{spec.variable.id} / {spec.observe.id}", [spec.observe], [spec.variable], observations=True)],
            "sets": [spec for spec in study.sets if include("scope.controller",
                f"{spec.source.id} / {spec.destination.id}", [spec.source], [spec.destination])],
            "formulas": [spec for spec in study.formulas if include("scope.formula", spec.id,
                spec.variables.values(), [spec.destination] if spec.destination else [],
                observations=spec.destination is None)],
            "optimize": None,
            "sensitivity": None,
        }
        if kept["adjust"] and len(kept["adjust"]) != len(study.adjust):
            refuse("scope.design", ", ".join(spec.variable.id for spec in study.adjust))
        # Constant indicators may be read by another formula or an objective.
        kept["formulas"] += [spec for spec in study.formulas if not spec.variables and spec.destination is None]
        if spec := study.optimize:
            if include("scope.optimise", spec.objective.id, [spec.objective, *(c.observe for c in spec.constraints)],
                       [entry.variable for entry in spec.variables], observations=True):
                kept["optimize"] = spec
        if spec := study.sensitivity:
            if include("scope.study", spec.variable.id, spec.observe, [spec.variable], observations=True):
                kept["sensitivity"] = spec
        if any(kept.values()):
            filtered = study.model_copy(update=kept)

    # These opaque options have no execution contract in the reference
    # adapter. Refuse even an enclosed link rather than ignore its meaning.
    linked_ids = unit_ids | {s.id for s in fs.streams if s.from_.unit in unit_ids or s.to.unit in unit_ids}
    for other in fs.units:
        for key in ("controller", "design_spec", "energy_link", "energy_stream", "energy_source",
                    "energy_target", "heat_link", "heat_source", "heat_target"):
            value = other.options.get(key)
            if value and (other.id in unit_ids or _references(value, linked_ids)):
                named = value if isinstance(value, str) else other.id
                code = {"controller": "scope.controller", "design_spec": "scope.design"}.get(key, "scope.energy")
                refuse(code, f"{other.id} / {named}" if named != other.id else named)
    return filtered, issues


def simulate_scope(adapter: ref.ReferenceAdapter, doc: OPDDocument, unit_ids: list[str],
                   prior: OPDDocument, details: dict[str, Any], preview: bool, direction: str) -> SimulationResult:
    """Plan a subgraph and solve only its blocks with the ordinary executors."""
    doc = {key: value for key, value in doc.items() if key != "results"}
    plan, expansion = None, ()
    executed = []

    def reply(issues, result=None, traces=None):
        output = {**doc, "results": result} if result is not None else doc
        return SimulationResult(result is not None, output, issues, adapter.name, adapter.version(),
                                traces or {}, executed=tuple(executed), plan=plan, expansion=expansion)

    fs, parsed = adapter._parse(doc)
    if fs is None:
        return reply(parsed)
    equipment = {u.id: u for u in fs.units if u.type not in {"feed", "product"}}
    selected = set(unit_ids)
    if (not selected or not selected <= equipment.keys()
            or direction not in {"selected", "upstream", "downstream"}
            or direction != "selected" and len(selected) != 1):
        return reply([_scope_issue("scope.selection", "unit", None)])
    ancestors = _links(fs, reverse=True)
    if direction != "selected":
        links = ancestors if direction == "upstream" else _links(fs)
        nodes = _walk(links, [("unit", next(iter(selected)))])
        selected = {id_ for kind, id_ in nodes if kind == "unit" and id_ in equipment}
    units = [u for u in fs.units if u.id in selected]
    incoming = [s for s in fs.streams if s.to.unit in selected and s.from_.unit not in selected]
    produced = [s for s in fs.streams if s.from_.unit in selected]
    outgoing = [s for s in produced if s.to.unit not in selected]
    feeds = [s for s in incoming if (source := fs.unit(s.from_.unit)) and source.type == "feed"]
    feed_ids = {s.id for s in feeds}
    edges = [ref.Edge(s.id, s.from_.unit, s.to.unit) for s in fs.streams]
    all_ids = list(dict.fromkeys(u.id for u in fs.units))
    saline = fs.thermo.package == "PITZER"
    blocks = [b for b in ref.solve_plan(all_ids, edges, () if saline else ref.with_start(fs.streams))
              if selected.intersection(b.units)]
    plan = {
        "units": [uid for block in blocks for uid in block.units if uid in selected],
        "inlets": [{"stream": s.id, "source": s.from_.unit, "kind": "feed" if s.id in feed_ids else "full"}
                   for s in incoming],
        "outlets": [s.id for s in outgoing],
        "streams": [s.id for s in produced],
        "recycles": [f"recycle/{b.tears[0]}" for b in blocks if b.is_loop and selected.issuperset(b.units)],
    }
    nearby = incoming + produced
    ids = {s.id for s in nearby}
    neighbours = {end.unit for s in nearby for end in (s.from_, s.to)}
    issues = [
        i for i in parsed if not i.target or i.target.kind in {"thermo", "component"}
        or i.target.kind == "stream" and i.target.id in ids
        or i.target.kind == "unit" and (i.target.id in selected or
            i.code in {"duplicate_id", "port_used_twice"} and i.target.id in neighbours
            and (i.code == "duplicate_id" or ids.intersection(i.params["streams"])))
    ]
    if any(i.severity is Severity.ERROR for i in issues):
        return reply(issues)
    for block in blocks:
        if not selected.issuperset(block.units):
            uid = next(uid for uid in block.units if uid in selected)
            issues.append(_scope_issue("scope.loop", "unit", uid, id=uid, cause=", ".join(block.units)))
    study, coupled = _couplings(fs, units, produced, feeds)
    if coupled or any(i.severity is Severity.ERROR for i in issues):
        return reply(issues + coupled)
    if not fs.components:
        return reply(issues + [ref._error("no_components", "component", None)])

    ins, outs = ref._connections(fs)
    comp_ids = [c.id for c in fs.components]
    methods = {u.id: ref._own_method(fs, u) for u in units if u.thermo}
    if saline:
        from . import brine

        uid = units[0].id
        try:
            if adapter.own_units or fs.thermo.henry_components or fs.thermo.binary_parameters:
                raise ValueError("Unsupported Pitzer options")
            brine.Salts(fs)
            for u in units:
                uid = u.id
                brine._specs(u, ins.get(uid, {}), outs.get(uid, {}))
            for s in feeds:
                uid = s.from_.unit
                brine._specs(fs.unit(uid), {}, outs.get(uid, {}))
                if not s.state or s.state.vapor_fraction is not None or not s.state.mole_fractions:
                    raise ValueError(f"{s.id}: Specify feed flow, composition, temperature and pressure")
        except (ValueError, ArithmeticError, KeyError) as exc:
            return reply(issues + [brine._failure(uid, exc)])
    else:
        issues += adapter._check_method(fs, [u for u in units if not u.thermo])
        for u in units:
            if u.thermo:
                issues += [replace(i, target=Target("unit", u.id))
                           for i in adapter._check_method(methods[u.id], [u])]
            if u.id not in adapter.own_units:
                issues += ref._check_unit(u, ins.get(u.id, {}), outs.get(u.id, {}), comp_ids)
        issues += [ref._error(code, "unit", dest, target=dest, **params)
                   for code, dest, params in ref.freezing.check_destinations(fs) if params["stream"] in ids]
    issues += ref._check_si(fs.model_copy(update={"units": [] if saline else units, "streams": feeds}))

    old = prior.get("results", {})
    full = (old.get("converged") and old.get("engine") == adapter.name
            and (old.get("engine_version") == adapter.version()
                 or saline and "engine_version" not in old) and "balance" in old)
    states, solids = {}, {}
    stale_sources = set()
    for s in incoming:
        if s.id in feed_ids:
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
            issues.append(_scope_issue("scope.stale", "stream", s.id, stream=s.id, source=s.from_.unit))
            stale_sources.add(("unit", s.from_.unit))
    if stale_sources and all(i.code == "scope.stale" for i in issues if i.severity is Severity.ERROR):
        included = _walk(ancestors, stale_sources)
        expansion = tuple(id_ for id_ in equipment if id_ in selected or ("unit", id_) in included)
        if set(expansion) == selected:
            expansion = ()

    runner = None
    if study and not any(i.severity is Severity.ERROR for i in issues):
        try:
            runner = ref.StudyRunner(doc, study)
        except ref.StudyError as exc:
            issues.append(ref._error("invalid_study", "thermo", None, detail=str(exc), reason=exc.reason))
    if preview or any(i.severity is Severity.ERROR for i in issues):
        return reply(issues)

    def solve(trial):
        # Each StudyRunner trial starts from the same frozen boundary.
        trial_fs = ref.load(trial) if runner else fs
        trial_feeds = [trial_fs.stream(s.id) for s in feeds]
        executed.clear()
        if runner:
            trial_issues = [issue for u in units if u.id not in adapter.own_units
                            for issue in ref._check_unit(trial_fs.unit(u.id), ins.get(u.id, {}),
                                                         outs.get(u.id, {}), comp_ids)] if not saline else []
            trial_issues += [issue for s in trial_feeds for issue in ref._check_feed_stream(s)]
            if any(i.severity is Severity.ERROR for i in trial_issues):
                return reply(issues + trial_issues)
        return _execute(adapter, trial, trial_fs, trial_feeds, produced, blocks, methods,
                        ins, outs, states, solids, list(issues), executed, saline)

    if runner:
        try:
            result, _ = runner.run(solve)
        except ref.StudyError as exc:
            return reply(issues + [ref._error("invalid_study", "thermo", None, detail=str(exc), reason=exc.reason)])
    else:
        result = solve(doc)
    return reply(result.issues, result.document.get("results"), result.traces)


def _execute(adapter, doc, fs, feeds, produced, blocks, methods, ins, outs,
             boundary_states, boundary_solids, issues, executed, saline):
    states, solids = copy.deepcopy((boundary_states, boundary_solids))
    uid = blocks[0].units[0]
    entered = set()

    def record(unit_id):
        nonlocal uid
        uid = unit_id
        if uid not in entered:
            entered.add(uid)
            executed.append(uid)

    def reply(issues, result=None, traces=None):
        return SimulationResult(result is not None, {**doc, "results": result} if result is not None else doc,
                                issues, adapter.name, adapter.version(), traces or {})

    if saline:
        from . import brine

        try:
            salts = brine.Salts(fs)
            results = {}
            for s in feeds:
                uid = s.from_.unit
                states[s.id] = brine._feed(s, salts)[0]

            def solve(uid):
                record(uid)
                outlets, values = brine.solve_unit(
                    fs.unit(uid), {port: states[sid] for port, sid in ins.get(uid, {}).items()},
                    outs.get(uid, {}), fs, salts)
                states.update({outs[uid][port]: state for port, state in outlets.items()})
                if values:
                    results[uid] = values

            for block in blocks:
                if problem := brine.solve_block(block, salts, states, solve, issues):
                    return reply(issues + [problem])
            output = {s.id: states[s.id] for s in produced}
            streams = {sid: salts.properties(state) for sid, state in output.items()}
            return reply(issues + brine._notes(salts, output), _results(adapter, streams, results))
        except (ValueError, ArithmeticError, KeyError) as exc:
            return reply(issues + [brine._failure(uid, exc)])

    try:
        th = ref._Thermo(fs)
        own = {}
        for uid in methods:
            method = ref._own_method(fs, fs.unit(uid))
            own[uid] = method, ref._Thermo(method)
    except ValueError as exc:
        return reply(issues + [ref._error("unknown_component_data", "component", None, detail=str(exc))])
    issues += th.issues + ref._estimated_formation(fs)
    for uid, (_, local) in own.items():
        issues += [replace(i, target=Target("unit", uid)) for i in local.issues if i not in th.issues]
    try:
        solids.update(ref.slurry.feeds(fs.model_copy(update={"streams": feeds})))
        live = any(ref.unit_models.handles_solids(u.type) for u in fs.units)
        if live:
            solids.update({sid: copy.deepcopy(adapter.solid_start[sid]) for block in blocks
                           for sid in block.tears if sid in adapter.solid_start})
        elif solids:
            # Copied computed inlets seed the same passive routing used by the full solve.
            edges = [ref.Edge(s.id, s.from_.unit, s.to.unit) for s in fs.streams]
            included = {uid for block in blocks for uid in block.units}
            solid_blocks = [b for b in ref.solve_plan(list(dict.fromkeys(u.id for u in fs.units)), edges)
                            if included.intersection(b.units)]
            solids = ref.slurry._route(fs, ins, outs, frozenset(adapter.own_units),
                                       boundary=solids, blocks=solid_blocks)
    except ref.slurry.SolidsError as exc:
        return reply(issues + [exc.issue])
    for s in feeds:
        try:
            states[s.id] = ref._solve_feed(fs.unit(s.from_.unit), {}, {"out": s.id}, th, fs)[0]["out"]
        except Exception as exc:
            return reply(issues + [ref._error("calculation_failed", "stream", s.id, target=s.id,
                                             detail=f"{type(exc).__name__}: {exc}")])

    results, profiles, traces, warnings, failed, loops = {}, {}, {}, {}, {}, {}
    solve_unit = unit_executor(adapter, fs, th, own, ins, outs, states, solids, live,
                               results, profiles, traces, warnings, failed)

    def solve(uid):
        record(uid)
        return solve_unit(uid)

    for block in blocks:
        if problem := adapter._solve_block(block, fs, th, states, solve, issues, loops, solids, live,
                                           results, profiles, traces):
            notes = {**{key: (log.build,) for key, log in loops.items()}, **failed}
            return reply(issues + [problem], traces={key: steps for key, found in notes.items()
                         if (steps := _built_trace(found))})
    if missing := [s.id for s in produced if s.id not in states]:
        return reply(issues + [ref._error("calculation_failed", "unit", uid, target=uid,
                                         detail=f"Missing outlet states: {', '.join(missing)}")])
    for found in warnings.values():
        issues += found
    issues += ref._range_issues(fs, th, states)
    for uid, (method, local) in own.items():
        near = {sid: states[sid] for ports in (ins, outs) for sid in ports.get(uid, {}).values() if sid in states}
        issues += ref._range_issues(method, local, near, uid)

    def local_for(sid):
        return own.get(fs.stream(sid).from_.unit, (fs, th))[1]

    output = {s.id: states[s.id] for s in produced}
    frozen = {s.id for s in ref.freezing.frozen_streams(fs)}
    streams, stream_traces = {}, {}
    for sid, st in output.items():
        notes = {}
        derived = ref.stream_properties(th, st, notes)
        streams[sid] = {**ref._state_out(st, th.ids), **derived,
                        **({"solids": solids[sid]} if sid in solids else {})}
        if sid in frozen:
            streams[sid].update(ref.freezing.solid_properties(local_for(sid), st))
        if derived and (steps := ref._ut._build(ref._pt.stream, (th, st, notes, derived))):
            stream_traces[f"stream/{sid}"] = steps
    issues += ref.freezing.issues(fs, output, solids, local_for)
    traces.update({key: (log.build,) for key, log in loops.items()})
    steps = {key: built for key, found in traces.items() if (built := _built_trace(found))}
    return reply(issues, _results(adapter, streams, results,
                                  **({"profiles": profiles} if profiles else {}),
                                  **({"traces": steps} if steps else {})), stream_traces)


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
