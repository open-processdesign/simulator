"""Binary homogeneous pressure swing (D991, Mtogo et al., DOI 10.1021/acsomega.2c05959).

Pressures are absolute Pa, feed state uses OPD quantities, rates are mol/s.
The global lever rule sets the two product rates. The second column's
component and total balances give recycle = product * (x_product - x_transfer)
 / (x_transfer - x_recycle), using the two calculated azeotropes for the
initial transfer and recycle compositions. The finite-stage solve uses the
reference adapter; see D991 for the pressure, topology and balance limits.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, ValidationError

from ..adapter import Severity
from ..adapters.balance import ENERGY_TOLERANCE, MASS_TOLERANCE
from ..adapters.reference import ReferenceAdapter, _Thermo, binary_parameter_table
from ..diagrams import DiagramError, _issue
from ..models import StreamState, load
from ..runtime import _issue_dict, simulate
from .screening import _boil, _pair

MINIMUM_SHIFT = 0.05
FRACTION_TOLERANCE = 5e-6


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _Column(_Input):
    pressure: FiniteFloat = Field(ge=10000, le=1000000)
    stages: int = Field(ge=3, strict=True)
    feed_stage: int = Field(ge=2, strict=True)
    reflux_ratio: FiniteFloat = Field(gt=0)


class _Request(_Input):
    feed: StreamState
    columns: tuple[_Column, _Column]
    recycle_stage: int = Field(ge=2, strict=True)
    purity: FiniteFloat = Field(gt=0.5, lt=1)
    recovery: FiniteFloat = Field(gt=0, le=1)
    circulation_factor: FiniteFloat = Field(default=1.2, gt=1)
    solve: bool = Field(default=True, strict=True)


@dataclass(frozen=True)
class _Order:
    first: int
    products: tuple[float, float]
    rates: tuple[float, float]
    recycle: float


def _q(value, unit):
    return {"value": value, "unit": unit}


def _feed(feed, ids):
    for key, unit in (("temperature", "K"), ("pressure", "Pa"), ("molar_flow", "mol/s")):
        quantity = getattr(feed, key)
        if quantity is None or quantity.unit != unit or quantity.value <= 0:
            raise ValueError(f"feed.{key} requires a positive quantity in {unit}")
    fractions = feed.mole_fractions or {}
    if (set(fractions) != set(ids) or min(fractions.values()) <= 0
            or not math.isclose(sum(fractions.values()), 1, abs_tol=1e-10, rel_tol=0)
            or feed.solids or feed.vapor_fraction is not None):
        raise ValueError("feed requires two positive mole fractions summing to one and a TP state")
    return feed.molar_flow.value, fractions[ids[0]]


def _endpoint(fs, th, ids, pressure):
    try:
        reasons = _pair(fs, *ids, pressure)
    except DiagramError as exc:
        if exc.code == "sequence_order":
            return {"status": "no_azeotrope"}
        return {"status": "equilibrium_unresolved"}
    except Exception:  # same equilibrium boundary as T1372 obstacles()
        return {"status": "equilibrium_unresolved"}
    if any(reason.code == "second_liquid" for reason in reasons):
        return {"status": "second_liquid", "evidence": [r.model_dump(mode="json") for r in reasons]}
    if len(reasons) != 1:
        return {"status": "multiple_azeotropes" if reasons else "no_azeotrope"}
    x = next(f.value for f in reasons[0].figures if f.quantity == f"x_{ids[0]}")
    try:
        temperature, k = _boil(th, [x, 1 - x], pressure)
        delta = min(x, 1 - x, 0.02) / 2
        sides = [_boil(th, [y, 1 - y], pressure)[1] for y in (x - delta, x + delta)]
    except Exception:  # a near-degenerate boiling state can fail
        return {"status": "equilibrium_unresolved"}
    if max(abs(ki - 1) for ki in k) > 1e-5 or (sides[0][0] - sides[0][1]) * (sides[1][0] - sides[1][1]) >= 0:
        return {"status": "equilibrium_unresolved"}
    return {"status": "azeotrope", "kind": "minimum" if sides[0][0] > sides[0][1] else "maximum",
            "temperature": _q(temperature, "K"), "fraction": _q(x, "1")}


def _order(first, roots, flow, z, purity):
    a, b = roots[first], roots[1 - first]
    x1, x2 = (1 - purity, purity) if a > b else (purity, 1 - purity)
    if not min(x1, x2) < min(a, b) < max(a, b) < max(x1, x2):
        return None
    p2 = flow * (z - x1) / (x2 - x1)
    recycle = p2 * (x2 - a) / (a - b)
    if not 0 < p2 < flow or recycle <= 0:
        return None
    mixed = (flow * z + recycle * b) / (flow + recycle)
    if not min(x1, a) < mixed < max(x1, a):
        return None
    return _Order(first, (x1, x2), (flow - p2, p2), recycle)


def _document(fs, req, order, endpoints, ids, circulation):
    config = [req.columns[order.first], req.columns[1 - order.first]]
    return_end = endpoints[1 - order.first]
    x = return_end["fraction"]["value"]
    recycle = order.recycle * req.circulation_factor
    seed = {"temperature": return_end["temperature"], "pressure": _q(config[1].pressure, "Pa"),
            "molar_flow": _q(recycle, "mol/s"), "mole_fractions": dict(zip(ids, (x, 1 - x)))}
    distillates = ((order.rates[1] + recycle, recycle)
                   if circulation == "distillate" else order.rates)
    product_port = "bottoms" if circulation == "distillate" else "distillate"
    units = [{"id": "FEED", "type": "feed"}]
    streams = []

    def connect(sid, source, outlet, target, inlet="in", state=None):
        streams.append({"id": sid, "from": {"unit": source, "port": outlet},
                        "to": {"unit": target, "port": inlet}, **({"state": state} if state else {})})

    for i, (column, rate) in enumerate(zip(config, distillates), start=1):
        specs = {"pressure": _q(column.pressure, "Pa"), "number_of_stages": _q(column.stages, "1"),
                 "feed_stage": _q(column.feed_stage, "1"), "reflux_ratio": _q(column.reflux_ratio, "1"),
                 "distillate_rate": _q(rate, "mol/s")}
        if i == 1:
            specs["feed_stage_in2"] = _q(req.recycle_stage, "1")
        units += [{"id": f"C{i}", "type": "distillation_column", "specs": specs},
                  {"id": f"P{i}", "type": "product", "label": ids[0 if order.products[i - 1] > 0.5 else 1]}]
        connect(f"P{i}", f"C{i}", product_port, f"P{i}")
    connect("Fresh", "FEED", "out", "C1", state=req.feed.model_dump(mode="json", exclude_none=True))
    connect("Transfer", "C1", circulation, "C2")
    connect("Recycle", "C2", circulation, "C1", "in2", seed)
    source = fs.to_dict()
    return {"format": fs.format, "version": fs.version, "name": "Binary pressure swing",
            "description": "Rigorous two-column pressure swing. Not validated.",
            "components": source["components"], "thermo": source["thermo"], "units": units, "streams": streams,
            "layout": {uid: {"x": x, "y": y} for uid, x, y in
                       (("FEED", 0, 0), ("C1", 220, 0), ("C2", 450, 0), ("P1", 220, 210), ("P2", 450, 210))}}


def _assess(out, req, order, ids):
    results = out["document"]["results"]
    results.pop("timestamp", None)
    states = results["streams"]

    def flow(stream, component=None):
        state = states[stream]
        return state["molar_flow"]["value"] * (state["mole_fractions"][component] if component else 1)

    products, failures, balances = {}, [], {}
    for i, (fraction, rate) in enumerate(zip(order.products, order.rates), start=1):
        component = ids[0 if fraction > 0.5 else 1]
        sid = f"P{i}"
        purity = states[sid]["mole_fractions"][component]
        recovery = flow(sid, component) / flow("Fresh", component)
        products[component] = {"stream": sid, "purity": _q(purity, "1"), "recovery": _q(recovery, "1"),
                               "molar_flow": _q(flow(sid), "mol/s"), "design_rate": _q(rate, "mol/s")}
        if (purity + FRACTION_TOLERANCE < req.purity or recovery + FRACTION_TOLERANCE < req.recovery
                or abs(rate - flow(sid)) > max(1e-9, MASS_TOLERANCE * rate)):
            failures.append("product_target_missed")
        a = out["endpoints"][(order.first + i - 1) % 2]["fraction"]["value"]
        inlet = "Recycle" if i == 1 else "Transfer"
        direction = 1 if fraction > a else -1
        mixed = ((flow("Fresh", ids[0]) + flow(inlet, ids[0])) / (flow("Fresh") + flow(inlet))
                 if i == 1 else states[inlet]["mole_fractions"][ids[0]])
        product = states[sid]["mole_fractions"][ids[0]]
        loop_out = states["Transfer" if i == 1 else "Recycle"]["mole_fractions"][ids[0]]
        if (direction * (mixed - a) <= 0 or direction * (product - mixed) <= 0
                or direction * (loop_out - a) < -FRACTION_TOLERANCE):
            failures.append("wrong_distillation_branch")
    for name, inlets, outlets in (("overall", ["Fresh"], ["P1", "P2"]),
                                   ("C1", ["Fresh", "Recycle"], ["P1", "Transfer"]),
                                   ("C2", ["Transfer"], ["P2", "Recycle"])):
        checks = balances[name] = {}
        for c in ids:
            entering = sum(flow(s, c) for s in inlets)
            residual = entering - sum(flow(s, c) for s in outlets)
            limit = max(1e-9, MASS_TOLERANCE * entering)
            checks[c] = {"residual": _q(residual, "mol/s"), "limit": _q(limit, "mol/s")}
            if abs(residual) > limit:
                failures.append("balance_not_closed")
    balance = results["balance"]
    for check in [balance["overall"], *balance["units"].values()]:
        if abs(check["mass_error"]["value"]) > MASS_TOLERANCE or abs(check["energy_error"]["value"]) > ENERGY_TOLERANCE:
            failures.append("balance_not_closed")
    for issue in out["issues"]:
        if issue["code"] in ("column_distillate_limited", "column_two_liquids"):
            failures.append(issue["code"])
    return {"products": products, "component_balances": balances, "failures": sorted(set(failures)),
            "solved_recycle": states["Recycle"]["molar_flow"]}


def pressure_swing(doc: dict, request: dict) -> dict:
    """Screen and optionally solve a binary pressure swing from a separate SI request."""
    out = {"ok": False, "status": "invalid_input", "validation": "not_validated", "issues": []}

    def stop(status, **details):
        return {**out, "status": status, "reason": status,
                "issues": [*out["issues"], _issue_dict(_issue(Severity.ERROR, status, **details))]}

    try:
        fs, req = load(doc), _Request.model_validate(request)
        ids = [c.id for c in fs.components]
        if len(ids) != 2 or len(set(ids)) != 2:
            return stop("binary_required")
        flow, z = _feed(req.feed, ids)
        if any(c.feed_stage >= c.stages for c in req.columns) or req.columns[0].pressure >= req.columns[1].pressure:
            return stop("invalid_input", detail="Check feed stages and supply pressures in ascending order.")
    except (ValidationError, TypeError, ValueError) as exc:
        return stop("invalid_input", detail=str(exc))
    if fs.thermo.package not in ("NRTL", "WILSON", "UNIQUAC") or fs.thermo.henry_components:
        return stop("unsupported_property_method")
    try:
        pairs = binary_parameter_table(fs)
        if not pairs or any(p["source"] in ("missing", "estimated") for p in pairs):
            return stop("missing_pair_data")
        th = _Thermo(fs).one_liquid()
        if req.columns[1].pressure >= min(th.constants.Pcs):
            return stop("pressure_outside_range")
    except Exception:  # property setup can fail before the first equilibrium call
        return stop("equilibrium_unresolved")
    endpoints = out["endpoints"] = []
    out.update(component=ids[0], pair_parameters=pairs, minimum_shift=_q(MINIMUM_SHIFT, "1"))
    for column in req.columns:
        endpoints.append({"pressure": _q(column.pressure, "Pa"), **_endpoint(fs, th, ids, column.pressure)})
    blockers = ("second_liquid", "equilibrium_unresolved", "multiple_azeotropes", "no_azeotrope")
    for blocker in blockers:
        if any(e["status"] == blocker for e in endpoints):
            return stop(blocker)
    if endpoints[0]["kind"] != endpoints[1]["kind"]:
        return stop("azeotrope_type_changed")
    roots = [end["fraction"]["value"] for end in endpoints]
    out["shift"] = _q(roots[1] - roots[0], "1")
    if fs.thermo.package == "WILSON" and {c.cas for c in fs.components} == {"64-17-5", "7732-18-5"}:
        if not any(p.name.lower() in ("wilson_a", "wilson_b") for p in fs.thermo.binary_parameters) and any(
                not 307 <= e["temperature"]["value"] <= 360 for e in endpoints):
            out["issues"].append(_issue_dict(_issue(Severity.WARNING, "pressure_swing_wilson_extrapolation")))
    if abs(roots[1] - roots[0]) < MINIMUM_SHIFT - 1e-9:
        return stop("shift_too_small")

    orders = [_order(i, roots, flow, z, req.purity) for i in range(2)]
    options = [o for o in orders if o is not None]
    if not options:
        return stop("no_positive_circulation_design")
    order = min(options, key=lambda o: (o.recycle, o.first))
    if req.recycle_stage >= req.columns[order.first].stages:
        return stop("invalid_input", detail="Recycle tray must lie between the condenser and reboiler.")
    if not math.isfinite(order.recycle * req.circulation_factor + order.rates[1]):
        return stop("invalid_input", detail="The circulation and product rates are too large.")
    kind = endpoints[0]["kind"]
    circulation = "distillate" if kind == "minimum" else "bottoms"
    out.update(status="candidate", reason="sufficient_shift_positive_circulation", ok=True,
               feed_pressure=endpoints[order.first]["pressure"],
               recycle_port=circulation, estimated_recycle=_q(order.recycle, "mol/s"),
               estimated_transfer=_q(order.recycle + order.rates[1], "mol/s"),
               design_recycle=_q(order.recycle * req.circulation_factor, "mol/s"),
               document=_document(fs, req, order, endpoints, ids, circulation))
    if not req.solve:
        return out
    if kind == "maximum":
        # Direct substitution preserves the total recycle fixed by the seed.
        # Component-wise acceleration can move along that unconstrained direction.
        result = ReferenceAdapter(recycle_method="direct").simulate(out["document"])
        run = {"converged": result.converged, "document": result.document,
               "issues": [_issue_dict(issue) for issue in result.issues]}
    else:
        run = simulate(out["document"])
    out["issues"].extend(run["issues"])
    if not run["converged"]:
        out["ok"] = False
        return stop("not_converged")
    out["document"] = run["document"]
    out.update(_assess(out, req, order, ids))
    if out["failures"]:
        out["ok"] = False
        return stop("specifications_not_met", checks=out["failures"])
    return {**out, "status": "solved", "reason": "targets_met"}
