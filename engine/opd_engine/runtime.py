"""JSON-in / JSON-out entry point used by every host of the engine layer.

The browser (Pyodide in a Web Worker, T03) and a future HTTP service call the same
function, so they always return the same shape:

    {"converged": bool, "engine": str, "engine_version": str,
     "document": <OPD document, with `results` when converged>,
     "issues": [{"severity", "code", "message_key", "target": {"kind", "id"} | null, "params"}]}
"""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import Any

from . import adapter, solve_monitor


def _load_engine(name: str) -> adapter.EngineAdapter:
    if name == "reference" and name not in adapter.available():
        from .adapters import reference  # noqa: F401  (registers itself on import)
    return adapter.get(name)


def _issue_dict(issue: adapter.Issue) -> dict[str, Any]:
    data = asdict(issue)
    data["severity"] = issue.severity.value
    return data


def simulate(doc: dict[str, Any], engine: str = "reference", own_units: dict[str, Any] | None = None) -> dict[str, Any]:
    """`own_units`: functions that replace units of the flowsheet by id (see own_units.py)."""
    if own_units:
        from .adapters.reference import ReferenceAdapter

        missing = sorted(set(own_units) - {u.get("id") for u in doc.get("units", []) if u.get("type") not in ("feed", "product")})
        if missing:
            raise ValueError(f"no such unit in the flowsheet: {', '.join(missing)}")
        result = ReferenceAdapter(own_units=own_units).simulate(doc)
    else:
        result = _load_engine(engine).simulate(doc)
    return {
        "converged": result.converged,
        "engine": result.engine,
        "engine_version": result.engine_version,
        "document": result.document,
        "issues": [_issue_dict(i) for i in result.issues],
        **({"inlet_details": result.inlet_details} if result.inlet_details else {}),
        **({"traces": result.traces} if result.traces else {}),  # steps that are not saved (T1408, T1409)
    }


def simulate_json(doc_json: str, engine: str = "reference", stop=None) -> str:
    """Same as `simulate`, with JSON strings at the boundary (cheap to pass to JS)."""
    solve = lambda: simulate(json.loads(doc_json), engine)
    result = solve_monitor.observe(solve, stop) if engine == "reference" else solve()
    # Runtime metadata stays outside the saved OPD document.
    if engine == "reference" and result["converged"] and "balance" in result["document"]["results"]:
        from .adapters.balance import ENERGY_TOLERANCE, MASS_TOLERANCE

        result["balance_limits"] = {"mass": MASS_TOLERANCE, "energy": ENERGY_TOLERANCE}
    return json.dumps(result)


def tool_json(tool: str, doc_json: str, request_json: str) -> str:
    """One of the calculators of `calc/`, by name (see calc/__init__.py)."""
    from .calc import run

    result = run(tool, json.loads(doc_json), json.loads(request_json))
    return json.dumps({**result, "issues": [_issue_dict(i) for i in result["issues"]]}, allow_nan=False)


def binary_parameters(doc: dict[str, Any]) -> list[dict[str, Any]]:
    """k_ij per component pair and its source, as the reference engine would use them.

    Only `components` and `thermo` of the document are read, so it works on drafts.
    """
    from .adapters.reference import binary_parameter_table
    from .models import load

    draft = {"format": "opd-flowsheet", "version": "0.1", "name": doc.get("name") or "draft",
             "components": doc.get("components", []), "thermo": doc.get("thermo", {"package": "PR"}),
             "units": [], "streams": []}
    return binary_parameter_table(load(draft))


def binary_parameters_json(doc_json: str) -> str:
    return json.dumps(binary_parameters(json.loads(doc_json)))


def component_properties(doc: dict[str, Any]) -> list[dict[str, Any]]:
    """Constants of the user-defined components, entered or estimated, with their sources:
    [{"id", "properties": [{"name", "value", "unit", "source"}],
    "error": str | null, "code": str | null}]."""
    from pydantic import ValidationError

    from .adapters.user_component import UserComponentError, property_rows
    from .models import Component

    out = []
    for data in doc.get("components", []):
        if data.get("user") is None:
            continue
        try:
            out.append({"id": data.get("id"), "properties": property_rows(Component.model_validate(data)),
                        "error": None, "code": None})
        except UserComponentError as exc:
            out.append({"id": data.get("id"), "properties": [], "error": str(exc), "code": exc.code})
        except ValidationError as exc:
            out.append({"id": data.get("id"), "properties": [], "error": str(exc), "code": "invalid"})
    return out


def component_properties_json(doc_json: str) -> str:
    return json.dumps(component_properties(json.loads(doc_json)))


def diagram(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Phase diagram or property curve from `components` and `thermo` (see diagrams.py)."""
    from . import diagrams

    result = diagrams.diagram(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def diagram_json(doc_json: str, request_json: str) -> str:
    return json.dumps(diagram(json.loads(doc_json), json.loads(request_json)))


def regress(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Binary parameters fitted to vapour–liquid equilibrium data (see regression.py)."""
    from . import regression

    result = regression.regress(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def regress_json(doc_json: str, request_json: str) -> str:
    return json.dumps(regress(json.loads(doc_json), json.loads(request_json)))


def batch(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Batch reactor or simple batch distillation (see batch.py)."""
    from . import batch as module

    result = module.batch(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def batch_json(doc_json: str, request_json: str) -> str:
    return json.dumps(batch(json.loads(doc_json), json.loads(request_json)))


def utilities(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Utility use, annual cost and CO2 of a solved document (see utilities.py)."""
    from . import utilities as module

    result = module.utilities(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def utilities_json(doc_json: str, request_json: str) -> str:
    return json.dumps(utilities(json.loads(doc_json), json.loads(request_json)))


def costing(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Equipment cost of a solved document (see costing.py)."""
    from . import costing as module

    result = module.costing(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def costing_json(doc_json: str, request_json: str) -> str:
    return json.dumps(costing(json.loads(doc_json), json.loads(request_json)))


def plant_dimensions(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Shape and dimensions of every unit for the drawing in three dimensions (see plant_dimensions.py)."""
    from . import plant_dimensions as module

    result = module.plant_dimensions(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def plant_dimensions_json(doc_json: str, request_json: str) -> str:
    return json.dumps(plant_dimensions(json.loads(doc_json), json.loads(request_json)))


def hydraulics(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Tray or packing hydraulics of a solved column (see hydraulics.py)."""
    from . import hydraulics as module

    result = module.hydraulics(doc, request)
    return {**result, "issues": [_issue_dict(issue) for issue in result["issues"]]}


def hydraulics_json(doc_json: str, request_json: str) -> str:
    return json.dumps(hydraulics(json.loads(doc_json), json.loads(request_json)))


def rate_column(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Packed column with film equations instead of ideal stages (see rate_column.py)."""
    from . import rate_column as module

    result = module.rate_column(doc, request)
    return {**result, "issues": [_issue_dict(issue) for issue in result["issues"]]}


def rate_column_json(doc_json: str, request_json: str) -> str:
    return json.dumps(rate_column(json.loads(doc_json), json.loads(request_json)))


def evaporator(request: dict[str, Any]) -> dict[str, Any]:
    """Single- or multiple-effect evaporator (see evaporator.py)."""
    from . import evaporator as module

    result = module.evaporator(request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def evaporator_json(request_json: str) -> str:
    return json.dumps(evaporator(json.loads(request_json)))


def assay(request: dict[str, Any]) -> dict[str, Any]:
    """Petroleum cuts from a distillation curve (see assay.py)."""
    from . import assay as module

    result = module.calculate(request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def assay_json(request_json: str) -> str:
    return json.dumps(assay(json.loads(request_json)))


def safety(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Relief valve or storage tank for a stream of a solved document (see safety.py)."""
    from . import safety as module

    result = module.safety(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def safety_json(doc_json: str, request_json: str) -> str:
    return json.dumps(safety(json.loads(doc_json), json.loads(request_json)))


def piping(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Pipe data tables or the pressure drop of a line for a solved stream (see piping.py)."""
    from . import piping as module

    result = module.piping(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def piping_json(doc_json: str, request_json: str) -> str:
    return json.dumps(piping(json.loads(doc_json), json.loads(request_json)))


def pumps(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Operating point of a pump on a system curve for a solved liquid stream (see pumps.py)."""
    from . import pumps as module

    result = module.pumps(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def pumps_json(doc_json: str, request_json: str) -> str:
    return json.dumps(pumps(json.loads(doc_json), json.loads(request_json)))


def networks(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """A liquid pipe network or the economic diameter of a line (see networks.py)."""
    from . import networks as module

    result = module.networks(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def networks_json(doc_json: str, request_json: str) -> str:
    return json.dumps(networks(json.loads(doc_json), json.loads(request_json)))


def heat_equipment(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Air cooler or fired heater for a heater of a solved document (see heat_equipment.py)."""
    from . import heat_equipment as module

    result = module.heat_equipment(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def heat_equipment_json(doc_json: str, request_json: str) -> str:
    return json.dumps(heat_equipment(json.loads(doc_json), json.loads(request_json)))


def separation(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Membrane module or adsorber for a stream of a solved document (see separation.py)."""
    from . import separation as module

    result = module.separation(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def separation_json(doc_json: str, request_json: str) -> str:
    return json.dumps(separation(json.loads(doc_json), json.loads(request_json)))


def solids(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Crystalliser, filter, dryer or cyclone (see solids.py)."""
    from . import solids as module

    result = module.solids(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def solids_json(doc_json: str, request_json: str) -> str:
    return json.dumps(solids(json.loads(doc_json), json.loads(request_json)))


def control(request: dict[str, Any]) -> dict[str, Any]:
    """Tuning, stability and response of a PID loop (see control.py)."""
    from . import control as module

    result = module.control(request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def control_json(request_json: str) -> str:
    return json.dumps(control(json.loads(request_json)))


def cash_flow(request: dict[str, Any]) -> dict[str, Any]:
    """Yearly cash flows of a project with its IRR, ROI and payback (see economics.py).

    Optional parts of the request (T243, T244, T248): ``taxes`` holds the tax
    rate, loss rule, depreciation, financing and equity rate of ``after_tax``;
    ``selling_price`` holds the quantity sold per year, its unit, by-product
    revenue, the target rate and the view of ``minimum_price``. Their results
    come back as ``after_tax``, ``depreciation`` and ``minimum_price``.
    """
    from . import economics as module

    request = dict(request)
    taxes = request.pop("taxes", None)
    selling = request.pop("selling_price", None)
    table = module.cash_flow(request)
    if not table["ok"]:
        return table
    found = module.profitability(request)
    table["measures"] = {k: found[k] for k in ("irr", "roi", "payback", "discounted_payback")}
    table["traces"] = found["traces"]
    if taxes is not None:
        if not isinstance(taxes, dict):
            taxes = {"taxes": taxes}  # let after_tax name the bad option
        taxed = module.after_tax({**request, **taxes})
        if not taxed["ok"]:
            return {**table, "ok": False, "issues": taxed["issues"]}
        table["after_tax"] = {k: taxed[k] for k in ("years", "project", "equity")}
        table["traces"] |= taxed["traces"]
        dep = taxes.get("depreciation")
        schedule = module.depreciation({**dep, "basis": request["fixed_capital"], "currency": table["currency"]})
        table["depreciation"] = {k: schedule[k] for k in ("method", "years", "total")}
    if selling is not None:
        if not isinstance(selling, dict):
            selling = {"selling_price": selling}
        view = selling.get("view", "before_tax")
        inputs = {k: v for k, v in request.items() if k not in ("annual_revenue", "discount_rate")}
        if view != "before_tax" and taxes is not None:
            inputs.update({k: v for k, v in taxes.items() if k != "equity_discount_rate"})
        price = module.minimum_price({**inputs, **selling})
        if not price["ok"]:
            return {**table, "ok": False, "issues": price["issues"]}
        table["minimum_price"] = {k: price[k] for k in ("price", "annual_revenue", "npv")}
    return table


def cash_flow_json(request_json: str) -> str:
    return json.dumps(cash_flow(json.loads(request_json)))


def exergy(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Stream exergy and the exergy balance of every unit of a solved document (T251, T252).

    The answer keeps the calculation under ``exergy``: the environment, the
    balance of each unit and outlet, the plant totals and the exergy of every
    stream (see exergy.py).
    """
    from . import exergy as module

    balance = module.exergy_balance(doc, request)
    if not balance["ok"]:
        return {"ok": False, "issues": balance["issues"]}
    streams = module.exergy(doc, {k: v for k, v in request.items() if k in ("T0", "P0", "relative_humidity", "dry_air_mole_fractions")})
    issues = balance["issues"]
    return {"ok": True, "issues": issues, "exergy": {
        **{k: balance[k] for k in ("complete", "environment", "units", "outlets", "totals")},
        "streams": {sid: {k: v for k, v in s.items() if k != "chemical_components"} for sid, s in streams["streams"].items()}}}


def exergy_json(doc_json: str, request_json: str) -> str:
    return json.dumps(exergy(json.loads(doc_json), json.loads(request_json)))


def plate_exchanger(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Plate heat exchanger for a solved two-stream exchanger (see plate_exchanger.py)."""
    from . import plate_exchanger as module

    result = module.plate_exchanger(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def plate_exchanger_json(doc_json: str, request_json: str) -> str:
    return json.dumps(plate_exchanger(json.loads(doc_json), json.loads(request_json)))


def cooling_tower(request: dict[str, Any]) -> dict[str, Any]:
    """Heat and water balances of a wet cooling tower (see cooling_tower.py)."""
    from . import cooling_tower as module

    result = module.cooling_tower(request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def cooling_tower_json(request_json: str) -> str:
    return json.dumps(cooling_tower(json.loads(request_json)))


def pressure_vessel(request: dict[str, Any]) -> dict[str, Any]:
    """Preliminary wall thickness and mass of a pressure vessel (see pressure_vessel.py)."""
    from . import pressure_vessel as module

    result = module.pressure_vessel(request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def pressure_vessel_json(request_json: str) -> str:
    return json.dumps(pressure_vessel(json.loads(request_json)))


def footprint(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Greenhouse gases of a solved document, cradle to gate (see footprint.py)."""
    from . import footprint as module

    result = module.footprint(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def footprint_json(doc_json: str, request_json: str) -> str:
    return json.dumps(footprint(json.loads(doc_json), json.loads(request_json)))


def hazop_template_json(doc_json: str, request_json: str) -> str:
    """Blank HAZOP rows for the nodes of a document (see hazop.py)."""
    from .hazop import hazop_template

    return json.dumps(hazop_template(json.loads(doc_json), json.loads(request_json)))


def hazop_json(doc_json: str, request_json: str) -> str:
    """Checks of a HAZOP worksheet and its risk matrix (see hazop.py)."""
    from .hazop import hazop

    return json.dumps(hazop(json.loads(doc_json), json.loads(request_json)))


def alarms_json(doc_json: str, request_json: str) -> str:
    """Design limits and alarm settings beside the results (see alarms.py)."""
    from .alarms import alarms

    return json.dumps(alarms(json.loads(doc_json), json.loads(request_json)))


def safety_report_json(doc_json: str, request_json: str) -> str:
    """Status of the process safety record of a document (see safety_report.py)."""
    from .safety_report import safety_report

    return json.dumps(safety_report(json.loads(doc_json), json.loads(request_json)))


def green_metrics(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """E-factors, process mass intensity and atom economy of a solved document (see green_metrics.py)."""
    from .green_metrics import green_metrics as calculate

    return calculate(doc, request)


def green_metrics_json(doc_json: str, request_json: str) -> str:
    return json.dumps(green_metrics(json.loads(doc_json), json.loads(request_json)))


def shell_tube(request: dict[str, Any]) -> dict[str, Any]:
    """Bell–Delaware shell side and vibration checks of a shell-and-tube exchanger (see shell_tube.py)."""
    from . import shell_tube as module

    result = module.shell_tube(request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def shell_tube_json(request_json: str) -> str:
    return json.dumps(shell_tube(json.loads(request_json)))


def vacuum(request: dict[str, Any]) -> dict[str, Any]:
    """Vacuum system load, pump-down time or a liquid jet pump (see vacuum.py)."""
    from . import vacuum as module

    result = module.vacuum(request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def vacuum_json(request_json: str) -> str:
    return json.dumps(vacuum(json.loads(request_json)))


def reconcile(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Reconciled measurements with gross error tests (see reconcile.py)."""
    from . import reconcile as module

    result = module.reconcile(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def reconcile_json(doc_json: str, request_json: str) -> str:
    return json.dumps(reconcile(json.loads(doc_json), json.loads(request_json)))


def water_targets(request: dict[str, Any]) -> dict[str, Any]:
    """Fresh water targets with reuse and regeneration (see water.py)."""
    from .water import water_targets as calculate

    return calculate(request)


def water_targets_json(request_json: str) -> str:
    return json.dumps(water_targets(json.loads(request_json)))


def diffusion(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Binary diffusion coefficients of two components (see diffusion.py)."""
    from . import diffusion as module

    result = module.diffusion(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def diffusion_json(doc_json: str, request_json: str) -> str:
    return json.dumps(diffusion(json.loads(doc_json), json.loads(request_json)))


def catalyst_life(request: dict[str, Any]) -> dict[str, Any]:
    """Catalyst decay and the best replacement cycle (see catalyst.py)."""
    from . import catalyst as module

    result = module.catalyst_life(request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def catalyst_life_json(request_json: str) -> str:
    return json.dumps(catalyst_life(json.loads(request_json)))


def uncertainty(doc: dict[str, Any], request: dict[str, Any], engine: str = "reference") -> dict[str, Any]:
    """Monte Carlo spread of results from uncertain inputs (see uncertainty.py)."""
    from . import uncertainty as module

    result = module.uncertainty(doc, request, _load_engine(engine))
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def uncertainty_json(doc_json: str, request_json: str) -> str:
    return json.dumps(uncertainty(json.loads(doc_json), json.loads(request_json)))


def dynamics(doc: dict[str, Any], request: dict[str, Any], engine: str = "reference", progress: Any = None) -> dict[str, Any]:
    """Response over time with hold-up in streams and controllers (see dynamics.py)."""
    from . import dynamics as module

    result = module.dynamics(doc, request, _load_engine(engine), progress)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def dynamics_json(doc_json: str, request_json: str, progress: Any = None) -> str:
    """`progress` takes a JSON text while the calculation runs."""
    report = None if progress is None else lambda event: progress(json.dumps(event))
    return json.dumps(dynamics(json.loads(doc_json), json.loads(request_json), progress=report))


def dynamic_plant(doc: dict[str, Any], request: dict[str, Any], engine: str = "reference") -> dict[str, Any]:
    """The solved flowsheet over time with inventories, valves, controllers and a schedule (see dynamic_plant.py)."""
    from . import dynamic_plant as module

    result = module.dynamic_plant(doc, request, _load_engine(engine))
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def dynamic_plant_json(doc_json: str, request_json: str) -> str:
    return json.dumps(dynamic_plant(json.loads(doc_json), json.loads(request_json)))


def properties(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Property correlations of one component with their sources (see property_data.py)."""
    from . import property_data

    result = property_data.properties(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def properties_json(doc_json: str, request_json: str) -> str:
    return json.dumps(properties(json.loads(doc_json), json.loads(request_json)))


def diagnose(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Degrees of freedom of every unit and the course of the recycle iteration (see diagnostics.py)."""
    from . import diagnostics

    result = diagnostics.diagnose(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def diagnose_json(doc_json: str, request_json: str) -> str:
    return json.dumps(diagnose(json.loads(doc_json), json.loads(request_json)))


def benchmark(doc: dict[str, Any] | None, case: dict[str, Any]) -> dict[str, Any]:
    """One case of the Validation Center, solved and compared (see benchmark.py)."""
    from . import benchmark as module

    return module.benchmark(doc, case)


def benchmark_json(doc_json: str, case_json: str) -> str:
    return json.dumps(benchmark(json.loads(doc_json), json.loads(case_json)))


def evidence_index(request: dict[str, Any]) -> dict[str, Any]:
    """What every published case covers; `request` holds the "cases" and the "examples" they name (see evidence/ranges.py)."""
    from .evidence.ranges import index

    return {"ok": True, "entries": index(request["cases"], request.get("examples") or {}), "issues": []}


def evidence_index_json(request_json: str) -> str:
    return json.dumps(evidence_index(json.loads(request_json)))


def evidence_match(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """The units and phase equilibria of a solved flowsheet, each with the published cases that say something about it
    (see evidence/match.py). `request` is the answer of `evidence_index`."""
    from .evidence.match import match, summary

    if not (doc.get("results") or {}).get("streams"):
        return {"ok": False, "items": [], "counts": None, "issues": [
            _issue_dict(adapter.Issue(adapter.Severity.ERROR, "evidence_need_results", "issues.evidence_need_results"))]}
    rows = match(doc, request["entries"])
    return {"ok": True, "items": rows, "counts": summary(rows), "issues": []}


def evidence_match_json(doc_json: str, request_json: str) -> str:
    return json.dumps(evidence_match(json.loads(doc_json), json.loads(request_json)))


def evidence_origins(doc: dict[str, Any], _request: dict[str, Any] | None = None) -> dict[str, Any]:
    """Origin and range of every correlation and pair parameter that a solved flowsheet uses (see evidence/origins.py)."""
    from .evidence.origins import origins, summary

    if not (doc.get("results") or {}).get("streams"):
        return {"ok": False, "lines": [], "counts": None, "issues": [
            _issue_dict(adapter.Issue(adapter.Severity.ERROR, "evidence_need_results", "issues.evidence_need_results"))]}
    lines = origins(doc)
    return {"ok": True, "lines": lines, "counts": summary(lines), "issues": []}


def evidence_origins_json(doc_json: str, request_json: str = "{}") -> str:
    return json.dumps(evidence_origins(json.loads(doc_json), json.loads(request_json)))


def evidence_errors(request: dict[str, Any]) -> dict[str, Any]:
    """Error statistics of cases that were solved: `request` is {"results": [{"case", "answer"}]} (see evidence/errors.py)."""
    from .evidence.errors import statistics

    return {"ok": True, "statistics": statistics(request["results"]), "issues": []}


def evidence_errors_json(request_json: str) -> str:
    return json.dumps(evidence_errors(json.loads(request_json)))


def evidence_changes(request: dict[str, Any]) -> dict[str, Any]:
    """Errors of the cases that differ between two releases: `request` is {"older", "newer"}, two files of `validation/releases/` (see evidence/history.py)."""
    from .evidence.history import changes

    return {"ok": True, "issues": [], **changes(request["older"], request["newer"])}


def evidence_changes_json(request_json: str) -> str:
    return json.dumps(evidence_changes(json.loads(request_json)))


def advise(doc: dict[str, Any], _request: dict[str, Any] | None = None) -> dict[str, Any]:
    """What the rules of `advice/rules.py` say about a solved flowsheet; the estimates are rough. Only the recycles are solved again, to count their passes."""
    from .advice.find import advise as rules_speak

    if not (doc.get("results") or {}).get("converged"):
        return {"ok": False, "version": None, "advice": [], "issues": [
            _issue_dict(adapter.Issue(adapter.Severity.ERROR, "advice_need_results", "issues.advice_need_results"))]}
    return {"ok": True, "issues": [], **rules_speak(doc)}


def advise_json(doc_json: str, request_json: str = "{}") -> str:
    return json.dumps(advise(json.loads(doc_json), json.loads(request_json)))


def try_advice(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Run the check of an advice, `request` = {"change", "check"}: by default apply the change to a copy of a solved flowsheet, solve it and compare
    energy, cost, emissions and payback (see advice/compare.py and advice/facts.py)."""
    from .advice.check import ChangeError
    from .advice.facts import try_advice as run_check

    failed = {"ok": False, "outcome": None, "figures": {}, "payback": None, "products": [], "document": None}
    if not (doc.get("results") or {}).get("converged"):
        return {**failed, "issues": [_issue_dict(adapter.Issue(adapter.Severity.ERROR, "advice_need_results", "issues.advice_need_results"))]}
    try:
        return {"ok": True, **run_check(doc, request["change"], request.get("check", "solve_copy"))}
    except ChangeError as error:
        return {**failed, "issues": [_issue_dict(adapter.Issue(adapter.Severity.ERROR, "advice_change", "issues.advice_change", params={"reason": str(error)}))]}


def try_advice_json(doc_json: str, request_json: str) -> str:
    return json.dumps(try_advice(json.loads(doc_json), json.loads(request_json)))


def advice_rules(_request: dict[str, Any] | None = None) -> dict[str, Any]:
    """The register of rules with sources, limits and drawbacks."""
    from .advice.find import register

    return {"ok": True, "issues": [], **register()}


def advice_rules_json(request_json: str = "{}") -> str:
    return json.dumps(advice_rules(json.loads(request_json)))


def validate(doc: dict[str, Any], engine: str = "reference") -> list[dict[str, Any]]:
    """Input checks only (no calculation): fast enough to run on every edit."""
    return [_issue_dict(i) for i in _load_engine(engine).validate(doc)]


def validate_json(doc_json: str, engine: str = "reference") -> str:
    return json.dumps(validate(json.loads(doc_json), engine))


def electrolytes(request: dict[str, Any]) -> dict[str, Any]:
    """Salts, acids and bases in water: state and curves (see electrolytes.py)."""
    from . import electrolytes as module

    result = module.electrolytes(request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def electrolytes_json(request_json: str) -> str:
    return json.dumps(electrolytes(json.loads(request_json)))


def compressor_map(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Operating point of a compressor on its performance map (see compressor_map.py)."""
    from . import compressor_map as module

    result = module.compressor_map(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def compressor_map_json(doc_json: str, request_json: str) -> str:
    return json.dumps(compressor_map(json.loads(doc_json), json.loads(request_json)))


def plant_data(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Averages of mapped plant tags against the last run (see plant_data.py)."""
    from . import plant_data as module

    result = module.plant_data(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def plant_data_json(doc_json: str, request_json: str) -> str:
    return json.dumps(plant_data(json.loads(doc_json), json.loads(request_json)))


def price_records(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Dated prices and costs in one currency (see price_records.py)."""
    from . import price_records as module

    result = module.price_records(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def price_records_json(doc_json: str, request_json: str) -> str:
    return json.dumps(price_records(json.loads(doc_json), json.loads(request_json)))


def simultaneous(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Recycles and design targets solved as one system (see simultaneous.py)."""
    from . import simultaneous as module

    result = module.simultaneous(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def simultaneous_json(doc_json: str, request_json: str) -> str:
    return json.dumps(simultaneous(json.loads(doc_json), json.loads(request_json)), allow_nan=False)


def exchanger_network_json(doc_json: str, request_json: str) -> str:
    """Exchanger network with minimum utilities (see exchanger_network.py).

    The streams come from ``streams`` of the request, or else from the solved
    document. With ``network`` in the request, that network is checked instead.
    """
    from .exchanger_network import check_network, synthesise

    request = json.loads(request_json)
    network = request.pop("network", None)
    if "streams" not in request:
        request = {**(json.loads(doc_json) or {}), **request}
    result = synthesise(request) if network is None else check_network(request, network)
    return json.dumps(result, allow_nan=False)


def sankey_json(doc_json: str, request_json: str) -> str:
    """Mass or energy flows of a solved document as a Sankey graph (see sankey.py)."""
    from .sankey import sankey

    return json.dumps(sankey(json.loads(doc_json), json.loads(request_json)), allow_nan=False)


def pareto_json(doc_json: str, request_json: str) -> str:
    """Pareto front of two or three goals (see pareto.py)."""
    from .pareto import optimize_pareto

    return json.dumps(optimize_pareto(json.loads(doc_json), json.loads(request_json)), allow_nan=False)


def kinetic_regression_json(request_json: str) -> str:
    """Rate constants fitted to batch measurements (see kinetic_regression.py)."""
    from .kinetic_regression import fit_kinetics

    return json.dumps(fit_kinetics(json.loads(request_json)), allow_nan=False)


def waste_json(doc_json: str, request_json: str) -> str:
    """Waste outlets of a solved document (see waste.py)."""
    from .waste import waste

    return json.dumps(waste(json.loads(doc_json), json.loads(request_json)), allow_nan=False)


def emissions_json(doc_json: str, request_json: str) -> str:
    """Yearly releases to air and water of a solved document (see emissions.py)."""
    from .emissions import emissions

    return json.dumps(emissions(json.loads(doc_json), json.loads(request_json)), allow_nan=False)


def sds_links_json(doc_json: str, request_json: str) -> str:
    """Safety data sheet records of the components (see chemical_safety.py)."""
    from .chemical_safety import sds_links

    return json.dumps(sds_links(json.loads(doc_json), json.loads(request_json)), allow_nan=False)


def ghs_json(doc_json: str, request_json: str) -> str:
    """GHS classification records of the components (see chemical_safety.py)."""
    from .chemical_safety import ghs

    return json.dumps(ghs(json.loads(doc_json), json.loads(request_json)), allow_nan=False)


def compatibility_json(doc_json: str, request_json: str) -> str:
    """Chemical compatibility records and the pairs without one (see chemical_safety.py)."""
    from .chemical_safety import compatibility

    return json.dumps(compatibility(json.loads(doc_json), json.loads(request_json)), allow_nan=False)


def packed_bed_json(request_json: str) -> str:
    """Packed bed reactor (see packed_bed.py)."""
    from .packed_bed import packed_bed

    return json.dumps(packed_bed(json.loads(request_json)), allow_nan=False)


def fluidised_bed_json(request_json: str) -> str:
    """Fluidised bed reactor (see fluidised_bed.py)."""
    from .fluidised_bed import fluidised_bed

    return json.dumps(fluidised_bed(json.loads(request_json)), allow_nan=False)


def trickle_bed_json(request_json: str) -> str:
    """Trickle bed reactor (see trickle_bed.py)."""
    from .trickle_bed import trickle_bed

    return json.dumps(trickle_bed(json.loads(request_json)), allow_nan=False)


def reactive_distillation_json(request_json: str) -> str:
    """Reactive distillation column (see reactive_distillation.py)."""
    from .reactive_distillation import reactive_distillation

    return json.dumps(reactive_distillation(json.loads(request_json)), allow_nan=False)


def steam_network_json(request_json: str) -> str:
    """Balances of a steam network (see steam_network.py)."""
    from .steam_network import steam_network

    return json.dumps(steam_network(json.loads(request_json)), allow_nan=False)


def optimise_steam_network_json(request_json: str) -> str:
    """Cheapest operation of a steam network (see steam_network.py)."""
    from .steam_network import optimise_steam_network

    return json.dumps(optimise_steam_network(json.loads(request_json)), allow_nan=False)


def agitator_json(request_json: str) -> str:
    """Power and motor size of an agitator (see agitator.py)."""
    from .agitator import agitator

    return json.dumps(agitator(json.loads(request_json)), allow_nan=False)


def parallel_json(request_json: str) -> str:
    """Independent cases, in several processes where the system has them (see parallel.py)."""
    from .parallel import run_parallel

    return json.dumps(run_parallel(json.loads(request_json)), allow_nan=False)


def solid_liquid_json(doc_json: str, request_json: str) -> str:
    """Solubility, freezing point or eutectic of solids in a liquid (see solid_liquid.py)."""
    from .solid_liquid import solid_liquid

    return json.dumps(solid_liquid(json.loads(doc_json), json.loads(request_json)), allow_nan=False)


def envelope_lines_json(doc_json: str, request_json: str) -> str:
    """Quality lines and the critical locus of a mixture (see envelope_lines.py)."""
    from .envelope_lines import envelope_lines

    return json.dumps(envelope_lines(json.loads(doc_json), json.loads(request_json)), allow_nan=False)


def prsv_json(doc_json: str, request_json: str) -> str:
    """PRSV beside PR for the components of a document (see prsv.py)."""
    from .prsv import prsv

    return json.dumps(prsv({**json.loads(doc_json), "prsv": json.loads(request_json)}), allow_nan=False)


def gerg2008_json(request_json: str) -> str:
    """Properties of a natural gas from GERG-2008 (see gerg2008.py)."""
    from .gerg2008 import properties as gerg2008

    return json.dumps(gerg2008(json.loads(request_json)), allow_nan=False)


def material_schedule_json(doc_json: str, request_json: str) -> str:
    """Materials selection schedule and service checks (see material_schedule.py)."""
    from .material_schedule import material_schedule

    return json.dumps(material_schedule(json.loads(doc_json), json.loads(request_json)), allow_nan=False)


def find_emission_factors_json(request_json: str) -> str:
    """Look up emission factors (see emission_factors.py)."""
    from .emission_factors import find_factors

    return json.dumps(find_factors(json.loads(request_json)), allow_nan=False)


def list_mass_transfer_correlations_json(request_json: str) -> str:
    """List mass transfer correlations (see mass_transfer_correlations.py)."""
    from .mass_transfer_correlations import catalogue

    return json.dumps(catalogue(json.loads(request_json)), allow_nan=False)


def evaluate_mass_transfer_correlation_json(request_json: str) -> str:
    """Evaluate a mass transfer correlation (see mass_transfer_correlations.py)."""
    from .mass_transfer_correlations import evaluate

    return json.dumps(evaluate(json.loads(request_json)), allow_nan=False)


def compare_mass_transfer_correlations_json(request_json: str) -> str:
    """Compare mass transfer correlations (see mass_transfer_correlations.py)."""
    from .mass_transfer_correlations import compare

    return json.dumps(compare(json.loads(request_json)), allow_nan=False)


def electrolyte_nrtl_json(request_json: str) -> str:
    """Calculate aqueous electrolyte activities (see electrolyte_nrtl.py)."""
    from .electrolyte_nrtl import electrolyte_nrtl

    return json.dumps(electrolyte_nrtl(json.loads(request_json)), allow_nan=False)


def kinetics_library_json(request_json: str) -> str:
    """Look up kinetic records (see kinetics_library.py)."""
    from .kinetics_library import kinetics_library

    return json.dumps(kinetics_library(json.loads(request_json)), allow_nan=False)


def fouling_json(request_json: str) -> str:
    """Look up fouling resistance records (see fouling.py)."""
    from .fouling import fouling

    return json.dumps(fouling(json.loads(request_json)), allow_nan=False)


def diffusion_data_json(request_json: str) -> str:
    """Look up diffusion measurements (see diffusion_data.py)."""
    from .diffusion_data import diffusion_data

    return json.dumps(diffusion_data(json.loads(request_json)), allow_nan=False)


def material_properties_json(request_json: str) -> str:
    """Look up material properties (see material_properties.py)."""
    from .material_properties import material_properties

    return json.dumps(material_properties(json.loads(request_json)), allow_nan=False)


def cost_correlations_json(request_json: str) -> str:
    """Estimate equipment purchase costs (see cost_correlations.py)."""
    from .cost_correlations import cost_correlations

    return json.dumps(cost_correlations(json.loads(request_json)), allow_nan=False)


def list_tray_correlations_json(request_json: str) -> str:
    """List tray correlations (see tray_correlations.py)."""
    from .tray_correlations import list_tray_correlations

    return json.dumps(list_tray_correlations(json.loads(request_json)), allow_nan=False)


def structured_packings_json(request_json: str) -> str:
    """List published structured packings (see structured_packings.py)."""
    from .structured_packings import structured_packings

    return json.dumps(structured_packings(json.loads(request_json)), allow_nan=False)


def list_tray_geometry_json(request_json: str) -> str:
    """List typical tray geometry (see tray_correlations.py)."""
    from .tray_correlations import list_tray_geometry

    return json.dumps(list_tray_geometry(json.loads(request_json)), allow_nan=False)


def evaluate_tray_correlation_json(request_json: str) -> str:
    """Evaluate a tray correlation (see tray_correlations.py)."""
    from .tray_correlations import evaluate_tray_correlation

    return json.dumps(evaluate_tray_correlation(json.loads(request_json)), allow_nan=False)


def compare_tray_correlations_json(request_json: str) -> str:
    """Compare a tray correlation with a baseline (see tray_correlations.py)."""
    from .tray_correlations import compare_tray_correlations

    return json.dumps(compare_tray_correlations(json.loads(request_json)), allow_nan=False)


def catalyst_data_json(request_json: str) -> str:
    """Look up catalyst records (see catalyst_data.py)."""
    from .catalyst_data import catalyst_data

    return json.dumps(catalyst_data(json.loads(request_json)), allow_nan=False)


def explain_json(run_json: str) -> str:
    """Explain a previous simulate_json response, including failed runs."""
    from .assistant import explain

    return json.dumps(explain(json.loads(run_json)), allow_nan=False)


def hoc_json(request_json: str) -> str:
    """Low-pressure vapor association from effective HOC pair parameters."""
    from .adapters.hoc import vapor

    return json.dumps(vapor(**json.loads(request_json)), allow_nan=False)


def pump_catalog_json(_request_json: str = "{}") -> str:
    """Published curves with their sources, in the form of the other data modules (see pumps.py)."""
    from .pumps import pump_catalog

    return json.dumps({"ok": True, "records": [{"id": k, **r} for k, r in pump_catalog().items()], "issues": []}, allow_nan=False)


def compressor_catalog_json(_request_json: str = "{}") -> str:
    """Published curves with their sources, in the form of the other data modules (see compressor_map.py)."""
    from .compressor_map import compressor_catalog

    return json.dumps({"ok": True, "records": [{"id": k, **r} for k, r in compressor_catalog().items()], "issues": []}, allow_nan=False)


def corrosion_json(request_json: str) -> str:
    from .corrosion import corrosion

    return json.dumps(corrosion(json.loads(request_json)), allow_nan=False)


def solubility_data_json(request_json: str) -> str:
    from .solubility_data import solubility_data

    return json.dumps(solubility_data(json.loads(request_json)), allow_nan=False)


def distillation_sequences(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Every sequence of simple columns for a mixture, not yet calculated (see synthesis/sequences.py)."""
    from .synthesis import sequences as module

    result = module.sequences(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def distillation_sequences_json(doc_json: str, request_json: str) -> str:
    return json.dumps(distillation_sequences(json.loads(doc_json), json.loads(request_json)), allow_nan=False)


def screen_sequences(comparison: dict[str, Any]) -> dict[str, Any]:
    """The comparison of `distillation_sequences` with its screening (see synthesis/screening.py)."""
    from .synthesis import screening as module

    result = module.screening(comparison)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def screen_sequences_json(comparison_json: str) -> str:
    return json.dumps(screen_sequences(json.loads(comparison_json)), allow_nan=False)


def _with_comparison(comparison: dict[str, Any], run: Any) -> dict[str, Any]:
    from pydantic import ValidationError

    from .adapter import Severity
    from .diagrams import _issue
    from .synthesis.contract import Comparison

    try:
        return {"ok": True, "comparison": run(Comparison.model_validate(comparison)).to_dict(), "issues": []}
    except (ValidationError, ValueError, TypeError) as exc:
        issue = _issue(Severity.ERROR, "invalid_document", where="comparison", detail=str(exc)[:200])
        return {"ok": False, "comparison": None, "issues": [_issue_dict(issue)]}


def evaluate_sequences(comparison: dict[str, Any], request: dict[str, Any] | None = None) -> dict[str, Any]:
    """The screened comparison with its rigorous solutions at equal purity (see synthesis/evaluate.py).

    request: {"candidate"?: id}. One candidate can take a minute, so the screen asks for them one by one; the others
    keep what they have.
    """
    from .synthesis.contract import Comparison
    from .synthesis.evaluate import evaluate

    only = (request or {}).get("candidate")

    def run(found: Comparison) -> Comparison:
        if only is None:
            return evaluate(found)
        chosen = [c for c in found.candidates if c.id == only]
        if not chosen:
            raise ValueError(f"no candidate {only}")
        answer = evaluate(found.model_copy(update={"candidates": chosen}))
        return answer.model_copy(update={"candidates": [answer.candidates[0] if c.id == only else c for c in found.candidates]})

    return _with_comparison(comparison, run)


def evaluate_sequences_json(comparison_json: str, request_json: str = "{}") -> str:
    return json.dumps(evaluate_sequences(json.loads(comparison_json), json.loads(request_json)), allow_nan=False)


def cost_sequences(comparison: dict[str, Any], request: dict[str, Any], stop: Any = None) -> dict[str, Any]:
    """The solved comparison with sizes and costs, improved within a budget (see synthesis/evaluate.py).

    request: {"operating_hours": h/year, "capital_charge": 1/year, "relative_uncertainty": share, "budget"?: further
    solutions of a flowsheet}. `stop(done)` is asked before each of them with their number so far; a true answer ends
    the search with the best result.
    """
    from .synthesis.evaluate import cost_and_search

    done = 0

    def ask() -> bool:
        nonlocal done
        if stop(done):
            return True
        done += 1
        return False

    return _with_comparison(comparison, lambda c: cost_and_search(c, **request, stop=ask if stop is not None else None))


def cost_sequences_json(comparison_json: str, request_json: str, stop: Any = None) -> str:
    return json.dumps(cost_sequences(json.loads(comparison_json), json.loads(request_json), stop), allow_nan=False)


def sequence_report(comparison: dict[str, Any]) -> dict[str, Any]:
    """The verdict on every candidate of a comparison and the report of its reasons (see synthesis/report.py)."""
    from .synthesis import report as module

    result = module.sequence_report(comparison)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def sequence_report_json(comparison_json: str) -> str:
    return json.dumps(sequence_report(json.loads(comparison_json)), allow_nan=False)


# A single bounded-lifetime study checkpoint per browser worker.
_study_checkpoint = None


def study_step_json(doc_json: str, request_json: str) -> str:
    from .adapters.study_steps import Steps

    global _study_checkpoint
    ask = json.loads(request_json)
    identity = (doc_json, ask["mode"], ask["request"])
    if ask["offset"] == 0:
        _study_checkpoint = (identity, Steps(_load_engine("reference")))
    if _study_checkpoint is None or _study_checkpoint[0] != identity:
        raise ValueError("Study inputs changed")
    steps = _study_checkpoint[1]
    if steps.count != ask["offset"]:
        raise ValueError("Study checkpoint expired")
    result = steps.advance(json.loads(doc_json), ask["mode"], ask["request"])
    if not result["paused"]:
        _study_checkpoint = None
    return json.dumps(result, allow_nan=False)


def method_parameters(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Which data and binary parameters each property method would have (see methods/parameters.py)."""
    from .methods import parameters as module

    result = module.parameters(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def method_parameters_json(doc_json: str, request_json: str) -> str:
    return json.dumps(method_parameters(json.loads(doc_json), json.loads(request_json)), allow_nan=False)


def method_behaviour(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Azeotropes and second liquids under each property method (see methods/behaviour.py)."""
    from .methods import behaviour as module

    result = module.behaviour(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def method_behaviour_json(doc_json: str, request_json: str) -> str:
    return json.dumps(method_behaviour(json.loads(doc_json), json.loads(request_json)), allow_nan=False)


def method_variants(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Property method and parameters of the copies that are solved with each method (see methods/variant.py)."""
    from .methods import variant as module

    result = module.variants(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def method_variants_json(doc_json: str, request_json: str) -> str:
    return json.dumps(method_variants(json.loads(doc_json), json.loads(request_json)), allow_nan=False)


def method_evidence(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Published measurements of the mixture and the methods compared with them (see methods/evidence.py)."""
    from .methods import evidence as module

    result = module.published(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def method_evidence_json(doc_json: str, request_json: str) -> str:
    return json.dumps(method_evidence(json.loads(doc_json), json.loads(request_json)), allow_nan=False)


def method_difference(solved: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """The unit at which two property methods part (see methods/difference.py)."""
    from .methods import difference as module

    result = module.difference(solved, request)
    units = [{**row, "issue": _issue_dict(row["issue"])} if "issue" in row else row for row in result["units"]]
    return {**result, "units": units, "issues": [_issue_dict(i) for i in result["issues"]]}


def method_difference_json(solved_json: str, request_json: str) -> str:
    return json.dumps(method_difference(json.loads(solved_json), json.loads(request_json)), allow_nan=False)


def method_cost(solved: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Sizes, utilities and annual cost with the results of one property method (see methods/cost.py)."""
    from .methods import cost as module

    result = module.cost(solved, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def method_cost_json(solved_json: str, request_json: str) -> str:
    return json.dumps(method_cost(json.loads(solved_json), json.loads(request_json)), allow_nan=False)


def method_decisions(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Which results change with the property method, and which do not (see methods/decisions.py)."""
    from .methods import decisions as module

    result = module.decisions(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def method_decisions_json(doc_json: str, request_json: str) -> str:
    return json.dumps(method_decisions(json.loads(doc_json), json.loads(request_json)), allow_nan=False)


def method_accuracy(solved: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Errors of each property method against published measurements that cover the flowsheet (see methods/accuracy.py)."""
    from .methods import accuracy as module

    result = module.accuracy(solved, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def method_accuracy_json(solved_json: str, request_json: str) -> str:
    return json.dumps(method_accuracy(json.loads(solved_json), json.loads(request_json)), allow_nan=False)


def eliminate_methods(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Property methods that cannot describe the mixture, with their reasons (see methods/elimination.py)."""
    from .methods import elimination as module

    result = module.eliminate(doc, request)
    return {**result, "issues": [_issue_dict(i) for i in result["issues"]]}


def eliminate_methods_json(doc_json: str, request_json: str) -> str:
    return json.dumps(eliminate_methods(json.loads(doc_json), json.loads(request_json)), allow_nan=False)


def equipment_alternative_json(doc_json: str, request_json: str) -> str:
    from .design.equipment import compare

    return json.dumps(compare(json.loads(doc_json), json.loads(request_json)), allow_nan=False)


def pressure_swing(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Screen and solve a binary pressure swing with the reference engine (D991)."""
    from .synthesis.pressure_swing import pressure_swing as design

    return design(doc, request)


def compare_absorber(request: dict[str, Any]) -> dict[str, Any]:
    """D990 opt-in comparison of a refrigerated binary column and solvent loop."""
    from .synthesis.absorber import compare

    return compare(request)


def compare_absorber_json(request_json: str) -> str:
    return json.dumps(compare_absorber(json.loads(request_json)), allow_nan=False)


def sequence_robustness(comparison: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """D988 tariff, hours, feed and thermo scenarios for a solved sequence comparison."""
    from .synthesis.robustness import sequence_robustness as run

    return run(comparison, request)


def recycle_candidates(request: dict[str, Any]) -> dict[str, Any]:
    from .design.recycle import generate_recycle_candidates

    return generate_recycle_candidates(request)


def recycle_candidates_json(request_json: str) -> str:
    return json.dumps(recycle_candidates(json.loads(request_json)), allow_nan=False)


def design_brief_json(request_json: str) -> str:
    from .design.brief import design_brief

    return json.dumps(design_brief(json.loads(request_json)), allow_nan=False)


def candidate_heat_recovery(solved: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Build, solve and compare an OPD heat recovery network (T1536)."""
    from .design.heat_recovery import recover_heat

    return recover_heat(solved, request)


def candidate_heat_recovery_json(solved_json: str, request_json: str) -> str:
    return json.dumps(candidate_heat_recovery(json.loads(solved_json), json.loads(request_json)), allow_nan=False)


def design_study_json(request_json: str, stop: Any = None) -> str:
    """Return the bounded HDA design study and its ordinary OPD projects."""
    from .design.study import design_study

    return json.dumps(design_study(json.loads(request_json), stop=stop), allow_nan=False)


def azeotrope_split(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Screen and solve an extractive or decanter azeotrope split (D994)."""
    from .synthesis.azeotrope_split import azeotrope_split as design

    return design(doc, request)


def azeotrope_split_json(doc_json: str, request_json: str) -> str:
    return json.dumps(azeotrope_split(json.loads(doc_json), json.loads(request_json)), allow_nan=False)



def selected_json(doc_json: str, scope_json: str, stop=None) -> str:
    """Preview or execute the requested equipment scope."""
    from .adapters.reference import ReferenceAdapter

    scope = json.loads(scope_json)
    unit_ids = scope["unit_ids"]

    def solve():
        result = ReferenceAdapter().simulate_scope(
            json.loads(doc_json), unit_ids, scope.get("prior"), scope.get("inlet_details"),
            preview=scope.get("preview", False), direction=scope.get("direction", "selected"),
        )
        return {"converged": result.converged, "engine": result.engine,
                "engine_version": result.engine_version, "document": result.document,
                "issues": [_issue_dict(i) for i in result.issues],
                "traces": result.traces, "executed": result.executed,
                "plan": result.plan, "expansion": result.expansion}

    result = solve() if scope.get("preview") else solve_monitor.observe(solve, stop)
    return json.dumps(result, allow_nan=False)
