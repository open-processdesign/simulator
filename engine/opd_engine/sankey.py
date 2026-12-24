"""Sankey graph data and steady-state balance residuals (T260).

Use a solved OPD document and a request with mode 'mass' (default), 'component'
(with component ID), or 'energy', and an optional nonnegative relative limit.
The default limits come from adapters.balance (T146). The graph uses kg/s or W.
Energy uses the engine's sensible enthalpy relative to ideal gas at 298.15 K
plus ideal-gas formation enthalpy on the T146 basis. The native IF97 datum is
retained for steam. Sensible enthalpy alone is also used when formation data
are incomplete and the flowsheet has no reactors.
Material links keep the process direction and carry signed enthalpy rates.
Duty and shaft links point in the direction of physical energy transfer.

Residual is outgoing minus incoming, including heat and shaft links in energy
mode. Relative residual uses the larger of the incoming and outgoing sums of
absolute link rates. Feed, product and utility nodes exchange with the outside:
their signed unpictured net input is reported as 'external'. In component
mode, a reactor's net component production is reported as 'generation'; the
independent closure residual is unavailable without an independent reaction
source term. Kinetic and potential energy and accumulation are omitted, as
in T146 (Felder & Rousseau, Elementary Principles of Chemical Processes).
"""

from __future__ import annotations

import json
import math
from types import SimpleNamespace
from typing import Any

from .adapter import Issue, Severity, Target
from .adapters import correlations, formation
from .adapters.balance import ENERGY_TOLERANCE, MASS_TOLERANCE, _HEAT, _REACTORS, flowsheet_balance
from .diagrams import DiagramError
from .models import FRACTION_TOLERANCE, check_references, load
from .runtime import _issue_dict


def _quantity(q: Any, unit: str, target: str, spec: str) -> float:
    if q is None:
        raise DiagramError("missing_spec", target=target, spec=spec)
    if q.unit != unit or not math.isfinite(q.value):
        raise DiagramError("invalid_option", target=target, option=spec)
    return q.value


def _calculate(doc: dict, request: dict) -> dict:
    if not isinstance(request, dict):
        raise DiagramError("invalid_option", target="sankey", option="request")
    mode = request.get("mode", "mass")
    if mode not in ("mass", "component", "energy"):
        raise DiagramError("invalid_option", target="sankey", option="mode")
    energy = mode == "energy"
    default = ENERGY_TOLERANCE if energy else MASS_TOLERANCE
    limit = request.get("limit", default)
    if isinstance(limit, bool) or not isinstance(limit, (int, float)) or not math.isfinite(limit) or limit < 0:
        raise DiagramError("out_of_range", target="sankey", spec="limit", min=0, max=None)
    if not isinstance(doc, dict):
        raise DiagramError("invalid_document", where="sankey", detail="Expected a document object")
    fs = load(doc)
    results = fs.results
    if results is None or results.converged is not True or not fs.streams:
        raise DiagramError("utilities_need_results")
    issues = check_references(fs)
    if any(issue.severity == Severity.ERROR for issue in issues):
        return {"ok": False, "issues": [_issue_dict(i) for i in issues]}

    ids = [c.id for c in fs.components]
    known = set(ids)
    component = request.get("component") if mode == "component" else None
    if mode == "component" and (not isinstance(component, str) or component not in ids):
        raise DiagramError("invalid_option", target="sankey", option="component")
    selected = ids.index(component) if component is not None else None
    constants, _ = correlations.property_data(fs.components)
    masses = [mw / 1000 for mw in constants.MWs]
    if not all(math.isfinite(mw) and mw > 0 for mw in masses):
        raise DiagramError("unknown_component_data", detail="molar mass")
    offsets = None
    steam = fs.thermo.package == "IAPWS97"
    if energy and not steam:
        formation.correct(constants, [c.cas for c in fs.components])
        if all(h is not None and math.isfinite(h) for h in constants.Hfgs):
            offsets = constants.Hfgs
        elif any(u.type in _REACTORS for u in fs.units):
            raise DiagramError("missing_formation_data", target="sankey")
    th = SimpleNamespace(ids=ids, constants=SimpleNamespace(MWs=constants.MWs, Hfgs=offsets))
    nodes = {u.id: {"id": u.id, "label": u.label or u.id,
                    "kind": u.type if u.type in ("feed", "product") else "unit"} for u in fs.units}
    incoming: dict[str, list[float]] = {uid: [] for uid in nodes}
    outgoing: dict[str, list[float]] = {uid: [] for uid in nodes}
    links = []

    def link(source: str, target: str, kind: str, identifier: str, value: float, label: str) -> None:
        links.append({"source": source, "target": target, "kind": kind, "id": identifier,
                      "value": value, "label": label})
        outgoing[source].append(value)
        incoming[target].append(value)

    states = {}
    for stream in fs.streams:
        sid = stream.id
        state = results.streams.get(sid)
        if state is None:
            raise DiagramError("missing_spec", target=sid, spec="stream results")
        flow = _quantity(state.molar_flow, "mol/s", sid, "molar_flow")
        if flow < 0:
            raise DiagramError("out_of_range", target=sid, spec="molar_flow", min=0, max=None)
        composition = state.mole_fractions
        if flow > 1e-12 or composition is not None:  # reference adapter omits properties of empty streams
            if composition is None:
                raise DiagramError("missing_spec", target=sid, spec="mole_fractions")
            if composition.keys() - known:
                raise DiagramError("unknown_component", target=sid, components=sorted(composition.keys() - known))
            total = math.fsum(composition.values())
            if abs(total - 1) > FRACTION_TOLERANCE:
                raise DiagramError("fractions_not_normalized", target=sid, sum=total)
        else:
            flow = 0.0
        zs = [composition.get(cid, 0.0) for cid in ids] if composition is not None else [0.0] * len(ids)
        h = _quantity(state.molar_enthalpy, "J/mol", sid, "molar_enthalpy") if energy and flow else 0.0
        states[sid] = SimpleNamespace(F=flow, zs=zs, H=h)
        if energy:
            chemical = math.fsum(flow * z * hf for z, hf in zip(zs, offsets)) if offsets is not None else 0.0
            value = flow * h + chemical
        elif selected is None:
            value = math.fsum(flow * z * mw for z, mw in zip(zs, masses))
        else:
            value = flow * zs[selected] * masses[selected]
        link(stream.from_.unit, stream.to.unit, "stream", sid, value, stream.label or sid)

    reported = {}
    if energy:
        for u in fs.units:
            if u.type in ("feed", "product"):
                continue
            keys = ("power",) if u.type == "heat_exchanger" else (*_HEAT, "power")
            available = results.units.get(u.id, {})
            reported[u.id] = {key: {"value": _quantity(available[key], "W", u.id, key), "unit": "W"}
                              for key in keys if key in available}
    balance = flowsheet_balance(fs, th, states, reported) if mode != "component" else None
    if energy:
        for uid, entry in balance["units"].items():
            transfers = [(key, quantity["value"] * _HEAT[key]) for key, quantity in reported[uid].items()
                         if key in _HEAT]
            transfers.append(("power", entry["work"]["value"]))
            for key, value in transfers:
                if value == 0:
                    continue
                kind = "work" if key == "power" else "heat"
                # ':' is outside OPD's ID alphabet. Use a separate boundary per service and unit.
                utility = f"utility:{uid}:{key}"
                nodes[utility] = {"id": utility, "label": key, "kind": "utility"}
                incoming[utility], outgoing[utility] = [], []
                source, target = (utility, uid) if value > 0 else (uid, utility)
                link(source, target, kind, utility, abs(value), key)

    reactors = {u.id for u in fs.units if u.type in _REACTORS}
    for uid, node in nodes.items():
        ins, outs = incoming[uid], outgoing[uid]
        difference = math.fsum(outs) - math.fsum(ins)
        if mode == "mass" and uid in balance["units"]:
            entry = balance["units"][uid]
            difference = entry["mass_out"]["value"] - entry["mass_in"]["value"]
        throughput = max(math.fsum(map(abs, ins)), math.fsum(map(abs, outs)))
        external = difference if node["kind"] != "unit" else 0.0
        generation = difference if mode == "component" and uid in reactors else None
        residual = difference - external if generation is None else None
        relative = None if residual is None else residual / throughput if throughput else 0.0
        node.update(external=external, generation=generation, throughput=throughput,
                    residual=residual, relative_residual=relative)
        if relative is not None and abs(relative) > limit:
            code = "energy_balance_open" if energy else "mass_balance_open"
            issues.append(Issue(Severity.WARNING, code, f"issues.{code}", Target("unit", uid),
                                {"target": uid, "percent": 100 * relative}))
    reference = None
    if energy:
        reference = {"basis": "IAPWS-IF97" if steam else "ideal_gas",
                     "temperature": None if steam else formation.T_REF,
                     "includes_formation_enthalpy": offsets is not None}
    return {"ok": True, "mode": mode, "component": component, "unit": "W" if energy else "kg/s",
            "reference": reference, "limit": limit, "nodes": list(nodes.values()), "links": links,
            "issues": [_issue_dict(i) for i in issues]}


def sankey(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Build nodes, directed links and per-node balance data from solved results."""
    try:
        result = _calculate(doc, request)
        json.dumps(result, allow_nan=False)
        return result
    except DiagramError as exc:
        code, params = exc.code, exc.params
    except Exception as exc:  # invalid document or unavailable property data
        code, params = "calculation_failed", {"target": "sankey", "detail": str(exc)}
    return {"ok": False, "issues": [_issue_dict(Issue(Severity.ERROR, code, f"issues.{code}", params=params))]}
