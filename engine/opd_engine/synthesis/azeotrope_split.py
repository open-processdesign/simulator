"""D994 fixed-setting extractive distillation and binary heteroazeotrope design.

Residue curves integrate dx/dtau = x - y (see ternary.residue_curves).
For the heterogeneous binary, y is constant along the boiling tie line.
All rates are mol/s, pressure is absolute Pa, and temperatures are K.
"""

from __future__ import annotations

import math
from typing import Annotated, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, TypeAdapter, ValidationError

from ..adapter import Severity
from ..adapters.balance import ENERGY_TOLERANCE, MASS_TOLERANCE
from ..adapters.reference import ReferenceAdapter, _Thermo, binary_parameter_table
from ..diagrams import DiagramError, _issue, _subset
from ..models import StreamState, load
from ..runtime import _issue_dict
from ..ternary import _Mixture, _binary_split, residue_curves
from .screening import _boil

FRACTION_TOLERANCE = 5e-6
ENDPOINT_TOLERANCE = 0.01
Positive = Annotated[FiniteFloat, Field(gt=0)]
Tray = Annotated[int, Field(strict=True, ge=2)]


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _Column(_Input):
    stages: Annotated[int, Field(strict=True, ge=3)]
    feed_stage: Tray
    reflux_ratio: Positive


class _Stripper(_Input):
    stages: Annotated[int, Field(strict=True, ge=2)]
    boilup_ratio: Positive


class _Common(_Input):
    feed: StreamState
    key: str
    pressure: FiniteFloat = Field(ge=10000, le=1000000)
    purity: FiniteFloat = Field(gt=0.5, lt=1)
    recovery: FiniteFloat = Field(gt=0, le=1)
    solve: bool = Field(default=True, strict=True)


class _Extractive(_Common):
    mode: Literal["extractive"]
    solvent: str
    solvent_temperature: Positive
    recycle_rate: Positive
    makeup_rate: FiniteFloat = Field(ge=0)
    distillate_rate: Positive
    solvent_stage: Tray
    columns: tuple[_Column, _Column]


class _Decanter(_Common):
    mode: Literal["decanter"]
    decanter_temperature: Positive
    columns: tuple[_Stripper, _Stripper]


_REQUEST = TypeAdapter(Annotated[_Extractive | _Decanter, Field(discriminator="mode")])


def _q(value, unit):
    return {"value": float(value), "unit": unit}


def _state(rate, temperature, pressure, fractions):
    return {"molar_flow": _q(rate, "mol/s"), "temperature": _q(temperature, "K"),
            "pressure": _q(pressure, "Pa"), "mole_fractions": fractions}


def _check(condition, code, **params):
    if not condition:
        raise DiagramError(code, **params)


def _inputs(fs, req):
    fresh = req.feed
    quantities = ((fresh.molar_flow, "mol/s"), (fresh.pressure, "Pa"))
    tp = fresh.temperature is not None and fresh.vapor_fraction is None
    if tp:
        quantities += ((fresh.temperature, "K"),)
    for quantity, unit in quantities:
        _check(quantity is not None and quantity.unit == unit and math.isfinite(quantity.value) and quantity.value > 0,
               "invalid_input", detail=f"Supply a positive feed quantity in {unit}.")
    _check(tp or (fresh.temperature is None and fresh.vapor_fraction is not None
                  and fresh.vapor_fraction.unit == "1" and fresh.vapor_fraction.value == 0),
           "invalid_input", detail="Supply one feed state: TP or saturated liquid.")
    z = fresh.mole_fractions or {}
    _check(len(z) == 2 and req.key in z and min(z.values()) > 0 and not fresh.solids
           and math.isclose(sum(z.values()), 1, abs_tol=1e-10, rel_tol=0),
           "invalid_input", detail="Supply two positive feed mole fractions including the named key.")
    ids = [req.key, next(c for c in z if c != req.key)]
    if isinstance(req, _Extractive):
        _check(req.solvent not in ids, "invalid_input", detail="Name a third component as solvent.")
        ids.append(req.solvent)
        _check(0 < req.distillate_rate < fresh.molar_flow.value + req.makeup_rate
               and req.distillate_rate < fresh.molar_flow.value / req.purity
               and math.isfinite(fresh.molar_flow.value + req.makeup_rate + req.recycle_rate),
               "invalid_input", detail="Check the fresh, distillate and solvent rates.")
        _check(req.solvent_stage < req.columns[0].feed_stage
               and all(c.feed_stage < c.stages for c in req.columns),
               "invalid_input", detail="Use interior feed trays and place solvent above the fresh feed.")
    _check(len(fs.components) == len(ids) and {c.id for c in fs.components} == set(ids),
           "invalid_input", detail="The source components must match the fresh feed and named solvent.")
    _check(fs.thermo.package in ("NRTL", "UNIQUAC") and not fs.thermo.henry_components,
           "unsupported_property_method")
    return ids


def _extractive_screen(fs, req, ids, evidence):
    P = req.pressure
    z = req.feed.mole_fractions[ids[0]]
    F = req.feed.molar_flow.value
    S = req.recycle_rate + req.makeup_rate
    s = S / (F + S)
    blend = [z * (1 - s), (1 - z) * (1 - s), s]
    recovery = [0.0, 1 - s, s]
    diagram_request = {"components": ids, "pressure": P, "starts": [blend, recovery]}
    diagram = residue_curves(fs, diagram_request)
    evidence.update(curves=diagram["curves"], singular_points=diagram["singular_points"])
    _check(diagram["consistent"] and not any(i.code == "ternary_incomplete" for i in diagram["issues"]),
           "distillation_regions_unresolved")
    _check(not diagram["boiling_tie_lines"], "extractive_two_liquids")
    azeotropes = [p for p in diagram["singular_points"] if p["azeotrope"]]
    _check(len(azeotropes) == 1, "unsupported_azeotrope_topology")
    azeotrope = azeotropes[0]
    a = azeotrope["composition"][ids[0]]["value"]
    _check(1 - req.purity < a < req.purity and azeotrope["composition"][ids[2]]["value"] == 0,
           "azeotrope_outside_product_interval")
    mix = _Mixture(fs, diagram_request, ("NRTL", "UNIQUAC"))
    T = azeotrope["temperature"]["value"]
    delta = min(a, 1 - a, 0.02) / 2
    for x, direction in ((a - delta, 1), (a + delta, -1)):
        _, K = mix.boil([x, 1 - x, 0], P, T)
        _check(direction * (K[0] - K[1]) > 0, "minimum_azeotrope_required")
    curves = diagram["curves"][:2]
    key_columns = [curve["columns"][f"x_{ids[0]}"]["values"] for curve in curves]
    solvent_columns = [curve["columns"][f"x_{ids[2]}"]["values"] for curve in curves]
    _check(all(col[-1] >= 1 - ENDPOINT_TOLERANCE for col in solvent_columns)
           and all(col[0] <= ENDPOINT_TOLERANCE for col in solvent_columns)
           and (abs(key_columns[0][0] - a) <= ENDPOINT_TOLERANCE
                or key_columns[0][0] >= 1 - ENDPOINT_TOLERANCE)
           and key_columns[1][0] <= ENDPOINT_TOLERANCE, "wrong_distillation_region")
    probes = [blend, [a * (1 - s), (1 - a) * (1 - s), s]]
    advantages = [mix.boil(x, P, T)[1] for x in probes]
    alpha = [float(k[0] / k[1]) for k in advantages]
    evidence["overhead_key_relative_volatility"] = [_q(v, "1") for v in alpha]
    _check(min(alpha) > 1 + FRACTION_TOLERANCE, "solvent_does_not_favor_key")


class _BinaryActivities:
    """Adapt ternary's common-tangent search to a binary Gibbs model."""

    def __init__(self, liquid):
        self.model = liquid.GibbsExcessModel

    def gammas(self, temperature, fractions):
        x = np.maximum(fractions[:2], 1e-15)
        g = self.model.to_T_xs(temperature, list(x / x.sum())).gammas()
        return np.array([*g, 1.0])


def _decanter_screen(fs, th, req, evidence):
    P = req.pressure
    liquid = _Thermo(fs).one_liquid()
    activities = _BinaryActivities(liquid.flasher.liquid)
    T = sum(_boil(liquid, z, P)[0] for z in ([1., 0.], [0., 1.])) / 2
    for _ in range(30):
        tie = _binary_split(activities, T, 0, 1)
        _check(tie is not None, "boiling_tie_line_unresolved", temperature=T)
        low, high = tie
        new, K = _boil(liquid, [low, 1 - low], P)
        if abs(new - T) < 1e-4:
            break
        T = new
    else:
        raise DiagramError("distillation_regions_unresolved")
    a = float(K[0] * low)
    high_T, high_K = _boil(liquid, [high, 1 - high], P)
    evidence.update(azeotrope_fraction=_q(a, "1"), boiling_temperature=_q(new, "K"),
                    boiling_tie_line=[_q(v, "1") for v in tie])
    _check(abs(high_T - new) < 1e-4 and abs(high_K[0] * high - a) < FRACTION_TOLERANCE
           and low < a < high and 1 - req.purity < a < req.purity,
           "heterogeneous_minimum_required")
    branches = []
    for end, edge, sign in ((0, low, -1), (1, high, 1)):
        fractions = sorted({float(x) for x in np.linspace(edge, end, 26)} | {a}, reverse=end == 0)
        drift = []
        for x in fractions:
            if x in (0, 1):
                y = x
            elif low <= x <= high:
                y = a
            else:
                y = _boil(liquid, [x, 1 - x], P)[1][0] * x
            drift.append(float(x - y))
        _check(all(sign * d > 0 for x, d in zip(fractions, drift) if x not in (0, a, 1)),
               "wrong_distillation_region")
        branches.append({"x": fractions, "dx_dtau": drift, "bottoms_endpoint": end})
    evidence["residue_branches"] = branches

    temperature = req.decanter_temperature
    _check(temperature < new, "decanter_not_subcooled")
    F = req.feed.molar_flow.value
    R = F * max(1, min(c.boilup_ratio for c in req.columns))
    mixed = (F * req.feed.mole_fractions[req.key] + R * a) / (F + R)
    for name, x in (("cooled_azeotrope", a), ("seeded_decanter_feed", mixed)):
        phases = th.multiphase_flash([x, 1 - x], temperature, P)
        _check(len(phases.liquids) == 2 and phases.VF < FRACTION_TOLERANCE,
               "decanter_requires_two_liquids", probe=name)
        light, heavy = sorted(phases.liquids, key=lambda phase: phase.rho_mass())
        evidence[name] = {"light_key_fraction": _q(light.zs[0], "1"),
                          "heavy_key_fraction": _q(heavy.zs[0], "1")}
        _check(heavy.zs[0] < a < light.zs[0] and heavy.zs[0] < x < light.zs[0],
               "decanter_phases_in_wrong_regions", probe=name)
        evidence["recycle_seed"] = _q(R, "mol/s")



def _document(fs, req, ids, evidence):
    units = [{"id": "FEED", "type": "feed"}]
    streams = []
    layout = {"FEED": {"x": 0, "y": 160}}
    P = _q(req.pressure, "Pa")

    def unit(uid, kind, x, y, specs=None, options=None, label=None):
        data = {"id": uid, "type": kind}
        for key, value in (("specs", specs), ("options", options), ("label", label)):
            if value is not None:
                data[key] = value
        units.append(data)
        layout[uid] = {"x": x, "y": y}

    def connect(sid, source, outlet, target, inlet="in", state=None):
        data = {"id": sid, "from": {"unit": source, "port": outlet},
                "to": {"unit": target, "port": inlet}}
        if state is not None:
            data["state"] = state
        streams.append(data)

    feed = req.feed.model_dump(mode="json", exclude_none=True)
    if isinstance(req, _Extractive):
        F = req.feed.molar_flow.value
        D = req.distillate_rate
        for i, (column, rate) in enumerate(zip(req.columns, (D, F + req.makeup_rate - D)), 1):
            specs = {"pressure": P, "number_of_stages": _q(column.stages, "1"),
                     "feed_stage": _q(column.feed_stage, "1"), "reflux_ratio": _q(column.reflux_ratio, "1"),
                     "top_rate": _q(rate, "mol/s")}
            if i == 1:
                specs["feed_stage_in2"] = _q(req.solvent_stage, "1")
            unit(f"C{i}", "stage_column", i * 250, 180, specs,
                 {"condenser": "total", "reboiler": "kettle"})
        connect("Fresh", "FEED", "out", "C1", state=feed)
        connect("Transfer", "C1", "bottom", "C2")
        fractions = {req.solvent: 1.0}
        seed = _state(req.recycle_rate, req.solvent_temperature, req.pressure, fractions)
        unit("SOLVENT_COOL", "heater", 300, 10, {"temperature": _q(req.solvent_temperature, "K")})
        connect("Recovered", "C2", "bottom", "SOLVENT_COOL")
        if req.makeup_rate:
            unit("MAKEUP", "feed", 0, 10, label=req.solvent)
            unit("MIX", "mixer", 120, 10)
            makeup = _state(req.makeup_rate, req.solvent_temperature, req.pressure, fractions)
            connect("Makeup", "MAKEUP", "out", "MIX", "in1", makeup)
            connect("Recycle", "SOLVENT_COOL", "out", "MIX", "in2", seed)
            connect("Solvent", "MIX", "out", "C1", "in2")
        else:
            connect("Recycle", "SOLVENT_COOL", "out", "C1", "in2", seed)
        product_port = "top"
    else:
        T = _q(req.decanter_temperature, "K")
        unit("MIX", "mixer", 160, 160)
        unit("DECANT", "decanter", 330, 160, {"temperature": T, "pressure": P})
        unit("VAPOUR", "mixer", 670, 160)
        unit("COOL", "heater", 670, -40, {"temperature": T})
        connect("Fresh", "FEED", "out", "MIX", "in1", feed)
        connect("DecanterFeed", "MIX", "out", "DECANT")
        connect("CombinedTop", "VAPOUR", "out", "COOL")
        a = evidence["azeotrope_fraction"]["value"]
        R = evidence["recycle_seed"]["value"]
        seed = _state(R, req.decanter_temperature, req.pressure, dict(zip(ids, (a, 1 - a))))
        connect("Recycle", "COOL", "out", "MIX", "in2", seed)
        for i, (column, phase, y) in enumerate(zip(req.columns, ("light", "heavy"), (10, 330)), 1):
            specs = {"pressure": P, "number_of_stages": _q(column.stages, "1"),
                     "feed_stage": _q(1, "1"), "boilup_ratio": _q(column.boilup_ratio, "1")}
            unit(f"C{i}", "stage_column", 500, y, specs,
                 {"condenser": "none", "reboiler": "kettle", "liquid_phases": "two"})
            connect(f"Liquid{i}", "DECANT", f"{phase}_liquid", f"C{i}")
            connect(f"Top{i}", f"C{i}", "top", "VAPOUR", f"in{i}")
        product_port = "bottom"
    for i, cid in enumerate(ids[:2], 1):
        uid = f"P{i}"
        position = layout[f"C{i}"]
        unit(uid, "product", position["x"] + (330 if product_port == "bottom" else 0),
             position["y"] + 120, label=cid)
        connect(uid, f"C{i}", product_port, uid)
    source = fs.to_dict()
    return {"format": fs.format, "version": fs.version, "name": f"Azeotrope split: {req.mode}",
            "description": "Fixed-setting rigorous separation candidate. Not validated.",
            "components": source["components"], "thermo": source["thermo"], "units": units,
            "streams": streams, "layout": layout}


def _assess(req, ids, document, evidence):
    results = document["results"]
    results.pop("timestamp", None)
    states = results["streams"]
    failures = set()

    def flow(sid, cid):
        state = states[sid]
        return state["molar_flow"]["value"] * state["mole_fractions"].get(cid, 0.0)

    products = {}
    for i, cid in enumerate(ids[:2], 1):
        sid = f"P{i}"
        state = states[sid]
        purity = state["mole_fractions"].get(cid, 0.0)
        recovery = flow(sid, cid) / flow("Fresh", cid)
        products[cid] = {"stream": sid, "molar_flow": state["molar_flow"],
                         "purity": _q(purity, "1"), "recovery": _q(recovery, "1")}
        if purity + FRACTION_TOLERANCE < req.purity or recovery + FRACTION_TOLERANCE < req.recovery:
            failures.add("product_target_missed")

    external = ["Fresh"] + (["Makeup"] if "Makeup" in states else [])
    groups = {"overall": (external, ["P1", "P2"])}
    for unit in document["units"]:
        uid = unit["id"]
        if unit["type"] not in ("feed", "product"):
            groups[uid] = ([s["id"] for s in document["streams"] if s["to"]["unit"] == uid],
                           [s["id"] for s in document["streams"] if s["from"]["unit"] == uid])
    balances = {}
    for uid, (inlets, outlets) in groups.items():
        balances[uid] = {}
        for cid in ids:
            entering = sum(flow(sid, cid) for sid in inlets)
            residual = entering - sum(flow(sid, cid) for sid in outlets)
            limit = max(1e-9, MASS_TOLERANCE * entering)
            balances[uid][cid] = {"residual": _q(residual, "mol/s"), "limit": _q(limit, "mol/s")}
            if abs(residual) > limit:
                failures.add("component_balance_not_closed")
    balance = results["balance"]
    for check in [balance["overall"], *balance["units"].values()]:
        if abs(check["mass_error"]["value"]) > MASS_TOLERANCE or abs(check["energy_error"]["value"]) > ENERGY_TOLERANCE:
            failures.add("mass_or_energy_balance_not_closed")

    summary = {"products": products, "component_balances": balances,
               "solved_recycle": states["Recycle"]["molar_flow"]}
    if isinstance(req, _Extractive):
        losses = {sid: flow(sid, req.solvent) for sid in ("P1", "P2")}
        total = sum(losses.values())
        sent = flow("Solvent" if "Solvent" in states else "Recycle", req.solvent)
        if sent <= 0:
            failures.add("no_solvent_circulation")
        summary["solvent_loss"] = {"products": {sid: _q(v, "mol/s") for sid, v in losses.items()},
                                   "total": _q(total, "mol/s"),
                                   "circulating_fraction": _q(total / sent, "1") if sent > 0 else None,
                                   "makeup_minus_loss": _q(req.makeup_rate - total, "mol/s")}
    else:
        a = evidence["azeotrope_fraction"]["value"]
        x1 = states["Liquid1"]["mole_fractions"].get(req.key, 0.0)
        x2 = states["Liquid2"]["mole_fractions"].get(req.key, 0.0)
        if not x2 < a < x1 or any(states[s]["molar_flow"]["value"] <= 0 for s in ("Liquid1", "Liquid2")):
            failures.add("decanter_phases_in_wrong_regions")
    summary["failures"] = sorted(failures)
    return summary


def azeotrope_split(doc: dict, request: dict) -> dict:
    """Screen an azeotropic split before optionally solving a new OPD document."""
    out = {"ok": False, "validation": "not_validated", "issues": [], "evidence": {}}

    def stop(status, reason, **params):
        return {**out, "ok": False, "status": status, "reason": reason,
                "issues": [*out["issues"], _issue_dict(_issue(Severity.ERROR, reason, **params))]}

    try:
        fs, req = load(doc), _REQUEST.validate_python(request)
        ids = _inputs(fs, req)
    except (ValidationError, TypeError, ValueError) as exc:
        return stop("invalid_input", "invalid_input", detail=str(exc))
    except DiagramError as exc:
        status = "invalid_input" if exc.code == "invalid_input" else "refused"
        return stop(status, exc.code, **exc.params)

    extractive = isinstance(req, _Extractive)
    evidence = out["evidence"]
    out.update(mode=req.mode, pressure=_q(req.pressure, "Pa"),
               product_ports=dict(zip(ids[:2], (("C1.top", "C2.top") if extractive else ("C1.bottom", "C2.bottom")))))
    try:
        pairs = evidence["pair_parameters"] = binary_parameter_table(fs)
        _check(pairs and all(p["source"] not in ("missing", "estimated") for p in pairs), "missing_pair_data")
        screen_fs = _subset(fs, ids)
        th = _Thermo(screen_fs)
        _check(req.pressure < min(th.constants.Pcs), "pressure_outside_range")
        if extractive:
            _extractive_screen(fs, req, ids, evidence)
        else:
            _decanter_screen(screen_fs, th, req, evidence)
    except DiagramError as exc:
        return stop("refused", exc.code, **exc.params)
    except Exception:  # Property calls can fail before or during an equilibrium trace.
        return stop("refused", "equilibrium_unresolved")

    out.update(ok=True, status="candidate", reason="residue_screen_passed",
               document=_document(fs, req, ids, evidence))
    if not req.solve:
        return out
    # The extractive loop's total tear rate is a free direction fixed by its seed.
    adapter = ReferenceAdapter(recycle_method="direct", tolerance=1e-10) if extractive else ReferenceAdapter()
    run = adapter.simulate(out["document"])
    out["issues"].extend(_issue_dict(issue) for issue in run.issues)
    if not run.converged:
        return stop("not_converged", "rigorous_solve_failed")
    out["document"] = run.document
    out.update(_assess(req, ids, run.document, evidence))
    column_flags = {"stage_column_limited", "stage_column_duty_sign", "column_steady_states",
                    "column_two_liquids"}
    out["failures"] = sorted(set(out["failures"]) | {issue.code for issue in run.issues
                                                    if issue.code in column_flags})
    if out["failures"]:
        return stop("specifications_not_met", "solved_checks_failed", checks=out["failures"])
    return {**out, "status": "solved", "reason": "targets_and_balances_met"}

