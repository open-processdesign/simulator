"""D990 binary gas separation screen using the reference engine's columns.

Reuses the Naphtali-Sandholm equilibrium-stage absorber and stripper, standard
OPD recycle solver, balance report, and D982 utility catalogue.
"""
from math import fsum, isclose, isfinite
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, ValidationError, model_validator

from ..adapters.balance import ENERGY_TOLERANCE, MASS_TOLERANCE
from ..models import Component, Thermo
from ..runtime import _load_engine
from ..utilities import utilities
from .report import difference_uncertainty

MATCH = 0.005
MOLAR_FLOOR = 1e-7
GAS_FRACTION = 0.99
LIQUID_FRACTION = 0.01
COLD_SERVICES = {"refrigerated_water", "refrigeration"}
UNSUPPORTED = {"column_two_liquids", "flash_two_liquids", "flash_one_liquid", "two_liquid_phases",
               "stage_column_duty_sign", "stage_column_limited", "column_steady_states"}

Positive = Annotated[FiniteFloat, Field(gt=0, strict=True)]
Nonnegative = Annotated[FiniteFloat, Field(ge=0, strict=True)]
Fraction = Annotated[FiniteFloat, Field(gt=0, le=1, strict=True)]
Stages = Annotated[int, Field(ge=1, le=200, strict=True)]


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Target(_Input):
    purity: Fraction
    recovery: Fraction


class OrdinaryColumn(_Input):
    pressure: Positive
    stages: Stages
    feed_stage: Stages
    distillate_rate: Positive
    light_purity: Fraction
    reflux_min: Nonnegative
    reflux_max: Positive

    @model_validator(mode="after")
    def internal_feed_and_bounds(self):
        if not (1 < self.feed_stage < self.stages and self.reflux_min < self.reflux_max
                and self.light_purity < 1):
            raise ValueError("ordinary column needs an internal feed, a non-pure target and ordered reflux bounds")
        return self


class AbsorberRequest(_Input):
    # Ordered light to heavy. The third component is supplied separately.
    components: tuple[Component, Component]
    solvent: Component
    thermo: Thermo
    feed_temperature: Positive
    feed_pressure: Positive
    feed_rate: Positive
    feed_light_fraction: Fraction
    targets: tuple[Target, Target]
    ordinary: OrdinaryColumn
    absorber_pressure: Positive
    absorber_stages: Stages
    stripper_pressure: Positive
    stripper_stages: Stages
    stripper_feed_stage: Stages
    stripper_reflux: Positive
    recycle_rate: Positive
    makeup_rate: Nonnegative
    lean_temperature: Positive
    rich_temperature: Positive
    pump_efficiency: Fraction
    solvent_price: Nonnegative | None = None
    operating_hours: Annotated[FiniteFloat, Field(gt=0, le=8784, strict=True)] = 8000
    relative_uncertainty: Annotated[FiniteFloat, Field(ge=0, le=1, strict=True)] = 0.10

    @model_validator(mode="after")
    def topology(self):
        species = (*self.components, self.solvent)
        ids = {c.id for c in species}
        if any(c.cas is None for c in species) or len({c.cas for c in species}) != 3 or len(ids) != 3:
            raise ValueError("provide three distinct molecular components with CAS numbers and unique ids")
        parameters = {cid for pair in self.thermo.binary_parameters for cid in (pair.i, pair.j)}
        parameters.update(self.thermo.henry_components)
        parameters.update(row.component for row in self.thermo.k_values)
        if self.thermo.package in {"IAPWS97", "PITZER"} or not parameters <= ids:
            raise ValueError("provide a molecular property package and parameters for the listed species")
        if not (self.ordinary.pressure <= self.feed_pressure and
                self.absorber_pressure <= self.feed_pressure and
                self.absorber_pressure < self.stripper_pressure):
            raise ValueError("ordinary and absorber pressure must fit the feed, stripper pressure must exceed absorber pressure")
        if not 1 < self.stripper_feed_stage < self.stripper_stages or self.absorber_stages < 2:
            raise ValueError("provide at least two absorber stages and an internal stripper feed stage")
        if self.feed_light_fraction >= 1 or self.ordinary.distillate_rate >= self.feed_rate:
            raise ValueError("both fresh components and both ordinary products must have positive rates")
        return self


def _q(value, unit):
    return {"value": value, "unit": unit}


def _unit(uid, kind, *, options=None, **specs):
    return {"id": uid, "type": kind, "options": options or {},
            "specs": {key: _q(*quantity) for key, quantity in specs.items()}}


def _stream(sid, source, target, state=None):
    row = {"id": sid, "from": {"unit": source[0], "port": source[1]},
           "to": {"unit": target[0], "port": target[1]}}
    if state is not None:
        row["state"] = state
    return row


def _state(temperature, pressure, rate, fractions):
    return {"temperature": _q(temperature, "K"), "pressure": _q(pressure, "Pa"),
            "molar_flow": _q(rate, "mol/s"), "mole_fractions": fractions}


def _document(request, *, alternative):
    light, heavy = (component.id for component in request.components)
    solvent = request.solvent.id
    components = list(request.components)
    feed_fractions = {light: request.feed_light_fraction, heavy: 1 - request.feed_light_fraction}
    if alternative:
        components.append(request.solvent)
        feed_fractions[solvent] = 0.0
    ids = {c.id for c in components}
    thermo = request.thermo.model_dump(mode="json", exclude_none=True)
    thermo["binary_parameters"] = [pair for pair in thermo["binary_parameters"]
                                   if {pair["i"], pair["j"]} <= ids]
    thermo["henry_components"] = [cid for cid in thermo["henry_components"] if cid in ids]
    thermo["k_values"] = [row for row in thermo["k_values"] if row["component"] in ids]
    return {
        "format": "opd-flowsheet", "version": "0.1",
        "name": "Solvent absorption and regeneration" if alternative else "Ordinary gas separation column",
        "description": "D990 engineering screen. Not validated.",
        "components": [component.model_dump(mode="json", exclude_none=True) for component in components],
        "thermo": thermo,
        "units": [_unit("GAS", "feed"), _unit("LIGHT", "product"), _unit("HEAVY", "product")],
        "streams": [_stream("FRESH", ("GAS", "out"), ("ABS" if alternative else "COLUMN", "in"),
                            _state(request.feed_temperature, request.feed_pressure, request.feed_rate,
                                   feed_fractions))],
    }


def _ordinary(request):
    doc = _document(request, alternative=False)
    design = request.ordinary
    doc["units"].append(_unit(
        "COLUMN", "distillation_column",
        options={"column_target_metric": "purity", "column_target_product": "distillate",
                 "column_target_component": request.components[0].id},
        pressure=(design.pressure, "Pa"), number_of_stages=(design.stages, "1"),
        feed_stage=(design.feed_stage, "1"), distillate_rate=(design.distillate_rate, "mol/s"),
        column_target_fraction=(design.light_purity, "1"), target_reflux_min=(design.reflux_min, "1"),
        target_reflux_max=(design.reflux_max, "1"),
    ))
    doc["streams"].extend([
        _stream("LIGHT-OUT", ("COLUMN", "distillate"), ("LIGHT", "in")),
        _stream("HEAVY-OUT", ("COLUMN", "bottoms"), ("HEAVY", "in")),
    ])
    return doc


def _alternative(request):
    doc = _document(request, alternative=True)
    abs_p, strip_p = request.absorber_pressure, request.stripper_pressure
    pure = {component.id: 0.0 for component in request.components} | {request.solvent.id: 1.0}
    doc["units"].extend([
        _unit("ABS", "stage_column", pressure=(abs_p, "Pa"),
              number_of_stages=(request.absorber_stages, "1"), feed_stage=(request.absorber_stages, "1"),
              feed_stage_in2=(1, "1")),
        _unit("PUMP", "pump", pressure_increase=(strip_p - abs_p, "Pa"),
              efficiency=(request.pump_efficiency, "1")),
        _unit("RICH-TRIM", "heater", temperature=(request.rich_temperature, "K")),
        _unit("STRIP", "stage_column", options={"condenser": "partial", "reboiler": "kettle"},
              pressure=(strip_p, "Pa"), number_of_stages=(request.stripper_stages, "1"),
              feed_stage=(request.stripper_feed_stage, "1"), reflux_ratio=(request.stripper_reflux, "1"),
              bottom_rate=(request.recycle_rate, "mol/s")),
        _unit("COOLER", "heater", temperature=(request.lean_temperature, "K")),
        _unit("LET-DOWN", "valve", pressure=(abs_p, "Pa")),
        _unit("MAKEUP", "feed"),
        _unit("MIX", "mixer"),
    ])
    doc["streams"].extend([
        _stream("LIGHT-OUT", ("ABS", "top"), ("LIGHT", "in")),
        _stream("RICH", ("ABS", "bottom"), ("PUMP", "in")),
        _stream("PUMPED", ("PUMP", "out"), ("RICH-TRIM", "in")),
        _stream("STRIP-FEED", ("RICH-TRIM", "out"), ("STRIP", "in")),
        _stream("HEAVY-OUT", ("STRIP", "top"), ("HEAVY", "in")),
        _stream("RECOVERED", ("STRIP", "bottom"), ("COOLER", "in")),
        _stream("COOLED", ("COOLER", "out"), ("LET-DOWN", "in")),
        _stream("RECYCLE", ("LET-DOWN", "out"), ("MIX", "in2"),
                _state(request.lean_temperature, abs_p, request.recycle_rate, pure)),
        _stream("MAKEUP-IN", ("MAKEUP", "out"), ("MIX", "in1"),
                _state(request.lean_temperature, abs_p, request.makeup_rate, pure)),
        _stream("LEAN", ("MIX", "out"), ("ABS", "in2")),
    ])
    return doc


def _flow(state, component):
    return state["molar_flow"]["value"] * (state.get("mole_fractions") or {}).get(component, 0.0)


def _products(results, request):
    products = {}
    fresh = (request.feed_light_fraction, 1 - request.feed_light_fraction)
    for component, fraction, sid in zip(request.components, fresh, ("LIGHT-OUT", "HEAVY-OUT")):
        stream = results["streams"][sid]
        products[component.id] = {
            "molar_flow": stream["molar_flow"],
            "purity": _q(stream["mole_fractions"].get(component.id, 0.0), "1"),
            "recovery": _q(_flow(stream, component.id) / (request.feed_rate * fraction), "1"),
            "solvent_loss": _q(_flow(stream, request.solvent.id), "mol/s"),
        }
    return products


def _balance_failures(balance):
    if not balance:
        return ["balance_missing"]
    errors = []
    for entry in (balance["overall"], *balance["units"].values()):
        for kind, limit in (("mass", MASS_TOLERANCE), ("energy", ENERGY_TOLERANCE)):
            if kind + "_error" not in entry or abs(entry[kind + "_error"]["value"]) > limit:
                errors.append(kind + "_balance_open")
    for entry in balance["components"].values():
        if abs(entry["error"]["value"]) > max(MOLAR_FLOOR, MASS_TOLERANCE * entry["in"]["value"]):
            errors.append("component_balance_open")
    return sorted(set(errors))


def _plan(doc, request):
    plan = utilities(doc, {"operating_time": request.operating_hours * 3600})
    return {**plan, "issues": [issue.code for issue in plan["issues"]],
            "complete": plan["complete"] and all(row["utility"] != "fired_heat" for row in plan["loads"])}


def _gate(plan):
    condenser = next((row for row in plan["loads"] if row["id"] == "COLUMN/condenser_duty"), None)
    if not condenser or not condenser["utility"] or condenser["kind"] != "cooling":
        return "unresolved", "condenser_utility_unavailable"
    if condenser["utility"] not in COLD_SERVICES:
        return "refused", "no_refrigeration_needed"
    return "offered", None


def _solve(doc, request):
    result = _load_engine("reference").simulate(doc)
    codes = list(dict.fromkeys(issue.code for issue in result.issues))
    data = {"document": result.document, "engine_issues": codes}
    if not result.converged:
        return data, ["route_not_converged"]
    results = result.document["results"]
    data["utilities"] = _plan(result.document, request)
    failures = _balance_failures(results.get("balance"))
    failures.extend(sorted(set(codes) & UNSUPPORTED))
    if not all(results["streams"][sid]["molar_flow"]["value"] > 0 for sid in ("LIGHT-OUT", "HEAVY-OUT")):
        return data, [*failures, "empty_product"]
    data["products"] = _products(results, request)
    return data, failures


def _solvent_metrics(results, request, products):
    streams = results["streams"]
    sid = request.solvent.id
    recovered = _flow(streams["RECOVERED"], sid)
    incoming = _flow(streams["STRIP-FEED"], sid)
    loss = fsum(product["solvent_loss"]["value"] for product in products.values())
    makeup = _flow(streams["MAKEUP-IN"], sid)
    return {
        "recovered_rate": _q(recovered, "mol/s"),
        "stripper_recovery": _q(recovered / incoming, "1") if incoming > 0 else None,
        "circulation": streams["RECOVERED"]["molar_flow"],
        "loss": _q(loss, "mol/s"),
        "makeup": _q(makeup, "mol/s"),
        "makeup_minus_loss": _q(makeup - loss, "mol/s"),
    }


def _products_check(baseline, alternative, request):
    for component, target in zip(request.components, request.targets):
        first, second = baseline[component.id], alternative[component.id]
        for key in ("purity", "recovery"):
            a, b = first[key]["value"], second[key]["value"]
            if min(a, b) < getattr(target, key) or abs(a - b) > MATCH:
                return False
        if not isclose(first["molar_flow"]["value"], second["molar_flow"]["value"], rel_tol=MATCH):
            return False
    return True


def _operating_cost(baseline, alternative, solvent, request):
    a = baseline["totals"]["annual_cost"]["value"]
    b = alternative["totals"]["annual_cost"]["value"]
    cost = {"status": "undecided", "scope": "annual_operating_cost"}
    if not baseline["complete"] or not alternative["complete"]:
        cost["reason"] = "utility_coverage_incomplete"
    elif request.solvent_price is None:
        cost["reason"] = "solvent_price_missing"
    else:
        makeup = solvent["makeup"]["value"] * request.solvent_price * request.operating_hours * 3600
        b += makeup
        band = difference_uncertainty(request.relative_uncertainty * a, request.relative_uncertainty * b)
        difference = b - a
        if not all(isfinite(amount) for amount in (makeup, b, difference, band)):
            return {**cost, "reason": "operating_cost_out_of_range"}
        verdict = "cannot_be_distinguished"
        if abs(difference) > band:
            verdict = "ordinary_lower" if difference > 0 else "absorber_lower"
        cost.update(status=verdict, ordinary=_q(a, "USD/year"), absorber=_q(b, "USD/year"),
                    makeup=_q(makeup, "USD/year"), difference=_q(difference, "USD/year"),
                    uncertainty=_q(band, "USD/year"))
    return cost


def compare(request: dict[str, Any]) -> dict[str, Any]:
    """Compare a fixed binary column and one user-specified solvent loop."""
    try:
        spec = AbsorberRequest.model_validate(request)
    except ValidationError as exc:
        return {"ok": False, "status": "invalid", "validation": "not_validated",
                "issues": ["invalid_request"],
                "input_errors": [{"field": ".".join(map(str, error["loc"])), "detail": error["msg"]}
                                 for error in exc.errors(include_input=False)]}
    answer = {"ok": True, "status": "unresolved", "validation": "not_validated", "issues": [],
              "offered": False,
              "basis": {"operating_hours": _q(spec.operating_hours, "h/year"),
                        "relative_uncertainty": _q(spec.relative_uncertainty, "1"),
                        "solvent_price": None if spec.solvent_price is None else _q(spec.solvent_price, "USD/mol")}}
    ordinary, issues = _solve(_ordinary(spec), spec)
    answer.update(ordinary=ordinary, issues=issues)
    if issues:
        return answer
    fresh = ordinary["document"]["results"]["streams"]["FRESH"]
    if fresh["vapor_fraction"]["value"] < GAS_FRACTION:
        return {**answer, "status": "refused", "issues": ["fresh_feed_not_gas"]}
    status, reason = _gate(ordinary["utilities"])
    if reason:
        return {**answer, "status": status, "issues": [reason]}
    answer["offered"] = True
    alternative, issues = _solve(_alternative(spec), spec)
    answer.update(absorber=alternative, issues=issues)
    if issues:
        return answer
    results = alternative["document"]["results"]
    solvent = _solvent_metrics(results, spec, alternative["products"])
    answer["solvent"] = solvent
    if (results["streams"]["FRESH"]["vapor_fraction"]["value"] < GAS_FRACTION or
            any(results["streams"][sid]["vapor_fraction"]["value"] > LIQUID_FRACTION
                for sid in ("LEAN", "RICH", "MAKEUP-IN") if results["streams"][sid]["molar_flow"]["value"] > 0)
            or results["units"]["COOLER"]["duty"]["value"] >= 0
            or solvent["stripper_recovery"] is None):
        return {**answer, "status": "refused", "issues": ["solvent_topology_incompatible"]}
    if not isclose(solvent["circulation"]["value"], spec.recycle_rate, rel_tol=MASS_TOLERANCE,
                   abs_tol=MOLAR_FLOOR):
        return {**answer, "issues": ["circulation_target_missed"]}
    if not _products_check(ordinary["products"], alternative["products"], spec):
        return {**answer, "status": "unmatched", "issues": ["products_not_matched"]}
    return {**answer, "status": "matched",
            "cost": _operating_cost(ordinary["utilities"], alternative["utilities"], solvent, spec)}
