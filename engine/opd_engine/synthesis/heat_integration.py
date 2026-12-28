"""D983 steady-state link between two rigorous, isothermal column duties.

The pressure trials use the existing saturation and equilibrium screens.
The same heat leaves the donor and enters the receiver with no losses.
Mtogo et al., ACS Omega, doi:10.1021/acsomega.2c05959, gives a published
example of this coupling. The utility and cost methods are the engine's
existing methods. The linked exchanger is sized by Q = U A ΔT.
"""
from __future__ import annotations

from copy import deepcopy
from math import fsum, isclose

from ..adapters.balance import ENERGY_TOLERANCE
from ..adapters.reference import _Thermo
from ..costing import BASE_CEPCI, _Costing
from ..diagrams import DiagramError
from ..hydraulics import hydraulics
from ..models import load
from ..utilities import utilities
from .contract import HeatIntegrationResult, PressureSelection
from .evaluate import _component_balances, _figure, _match
from .pressure import APPROACH, ATMOSPHERIC, rigorous_limits
from .report import difference_uncertainty
from .screening import obstacles

HOURS = 8000
RELATIVE_UNCERTAINTY = 0.10
TRIAL_MARGINS = (1.0, 5.0)  # K above the minimum, in increasing order
CONDENSER = "condenser_duty"
REBOILER = "reboiler_duty"
EXCHANGER = "condenser-reboiler"


def _port(doc, unit, port):
    sid = next(s["id"] for s in doc["streams"] if (s["from"]["unit"], s["from"]["port"]) == (unit, port))
    return doc["results"]["streams"][sid]


def _pressure(unit):
    return unit["specs"]["pressure"]["value"]


def _pressures(fs, thermo, problem, composition, cold, current):
    """Try bubble pressures for the two prescribed approach margins."""
    tried = set()
    for margin in TRIAL_MARGINS:
        try:
            state = thermo.flash_raw(composition, T=cold + APPROACH + margin, VF=0.0)
        except Exception:
            # A failed saturation flash supplies no pressure for this margin.
            continue
        pressure = float(state.P)
        if (state.gas is None or state.liquid0 is None or pressure in tried
                or not ATMOSPHERIC <= pressure < min(thermo.constants.Pcs) or pressure <= current):
            continue
        tried.add(pressure)
        try:
            found, failed = obstacles(fs, problem.components, pressure)
        except DiagramError:
            continue
        if not found and not failed:
            yield pressure


def _external(candidate, problem, doc, donor, receiver):
    """Return a cost-only document and the evidence for a closed heat link."""
    figures = []

    def add(name, value, measured_in="W", **where):
        figures.append(_figure(name, value, measured_in, "synthesis.heat_integration", **where))

    hot = _port(doc, donor, "distillate")["temperature"]["value"]
    cold = _port(doc, receiver, "bottoms")["temperature"]["value"]
    gap = hot - cold
    for end in ("a", "b"):
        add(f"hot_temperature_{end}", hot, "K", unit=donor)
        add(f"cold_temperature_{end}", cold, "K", unit=receiver)
        add(f"approach_{end}", gap, "K")
    if gap < APPROACH:
        return None, figures, "temperature_approach"

    units = doc["results"]["units"]
    available = -units[donor][CONDENSER]["value"]
    required = units[receiver][REBOILER]["value"]
    duty = min(available, required)
    if duty <= 0:
        return None, figures, "duty_sign"
    external = deepcopy(doc)
    external_units = external["results"]["units"]
    external_units[donor][CONDENSER]["value"] += duty
    external_units[receiver][REBOILER]["value"] -= duty
    cooling = -external_units[donor][CONDENSER]["value"]
    heating = external_units[receiver][REBOILER]["value"]
    overall = doc["results"]["balance"]["overall"]
    external_heat = fsum(external_units[c.unit][name]["value"]
                         for c in candidate.columns for name in (CONDENSER, REBOILER))
    h_in, h_out, work = (overall[key]["value"] for key in ("enthalpy_in", "enthalpy_out", "work"))
    residual = fsum((h_out, -h_in, -external_heat, -work))
    scale = max(abs(h_in), abs(h_out), abs(external_heat), abs(work))
    relative = abs(residual) / scale if scale else abs(residual)
    add("recovered_duty", duty)
    add("trim_cooler_duty", cooling, unit=donor)
    add("trim_heater_duty", heating, unit=receiver)
    add("external_heat_net", external_heat)
    add("pair_energy_residual", residual)
    add("pair_energy_error", relative, "1")
    add("pair_mass_error", abs(overall["mass_error"]["value"]), "1")
    for uid, component, error, limit in _component_balances(candidate, problem, doc):
        add(f"component_balance_error_{component}", error, "mol/s", unit=uid)
        if error > limit:
            return None, figures, "component_balance"
    close = all(isclose(a, b, rel_tol=1e-9, abs_tol=1e-6) for a, b in (
        (available, cooling + duty), (required, heating + duty),
        (available - cooling, required - heating), (overall["heat"]["value"], external_heat)))
    if not close or relative > ENERGY_TOLERANCE:
        return None, figures, "energy_balance"
    return external, figures, None


def _capital(candidate, doc, external, link=None):
    for col in candidate.columns:
        size = hydraulics(doc, {"unit": col.unit})
        if not size["ok"]:
            return None
        for name, key in (("column_diameter", "diameter"), ("column_active_height", "height"),
                          ("column_actual_trays", "actual_trays")):
            external["results"]["units"][col.unit][name] = size["values"][key]
    estimate = _Costing(external, {"cepci": BASE_CEPCI})
    pressures = {u["id"]: _pressure(u) for u in doc["units"] if u["type"] == "distillation_column"}
    estimate.pressures.update(pressures)
    area = None
    if link is not None:
        duty, gap = link
        area = duty / (estimate.coefficient * gap)
        estimate.pressures[EXCHANGER] = max(pressures.values())
        estimate.add(EXCHANGER, "fixed_tube_sheet", area)
    return estimate.run(), area


def _economics(candidate, baseline, linked, external, donor, figures):
    def add(name, value, measured_in, ref, **where):
        figures.append(_figure(name, value, measured_in, ref, **where))

    add("operating_hours", HOURS, "h/year", "D983")
    add("relative_bill_uncertainty", RELATIVE_UNCERTAINTY, "1", "D777/D983")
    bills = []
    for mode, doc in (("baseline", baseline), ("coupled", external)):
        plan = utilities(doc, {"operating_time": HOURS * 3600})
        if not plan["complete"] or any(row["utility"] == "fired_heat" for row in plan["loads"]):
            return "utility_incomplete"
        for row in plan["loads"]:
            add(f"{mode}_{row['result']}_bill", row["annual_cost"]["value"], "USD/year",
                f"utilities.utilities ({row['utility']})", unit=row["unit"])
        bills.append(plan["totals"]["annual_cost"]["value"])
        add(f"{mode}_utility_bill", bills[-1], "USD/year", "utilities.utilities")
    add("utility_saving", bills[0] - bills[1], "USD/year", "synthesis.heat_integration")
    add("utility_saving_uncertainty", difference_uncertainty(*(RELATIVE_UNCERTAINTY * b for b in bills)),
        "USD/year", "D772/D777")

    values = {f.quantity: f.value for f in figures}
    base = _capital(candidate, baseline, deepcopy(baseline))
    coupled = _capital(candidate, linked, external, (values["recovered_duty"], values["approach_a"]))
    if any(result is None or not result[0]["complete"] for result in (base, coupled)):
        return "capital_incomplete"
    totals, shells = [], []
    add("cost_index", BASE_CEPCI, "1", "costing.BASE_CEPCI")
    for mode, (estimate, _) in (("baseline", base), ("coupled", coupled)):
        totals.append(estimate["totals"]["total_module_cost"]["value"])
        add(f"{mode}_total_module_cost", totals[-1], "USD", "costing._Costing.run")
        for row in estimate["equipment"]:
            ref = "costing._Costing.add"
            if row["extrapolated"]:
                ref += " (extrapolated)"
            add(f"{mode}_{row['equipment']}_bare_module_cost", row["bare_module_cost"]["value"],
                "USD", ref, unit=row["unit"])
        shells.append(fsum(row["bare_module_cost"]["value"] for row in estimate["equipment"]
                           if row["unit"] == donor and row["equipment"] == "vertical_vessel"))
    add("exchanger_area", coupled[1], "m2", "Q/(U ΔT), costing._Costing.coefficient")
    add("donor_shell_bare_module_cost_change", shells[1] - shells[0], "USD", "costing._Costing.add", unit=donor)
    add("extra_capital", totals[1] - totals[0], "USD", "costing._Costing.run")
    return None


def study(candidate, problem, baseline):
    units = [c.unit for c in candidate.columns]
    donor, receiver = units if problem.heat_integration.donor == "first" else units[::-1]
    result = HeatIntegrationResult(status="unresolved", donor=donor, receiver=receiver)
    if baseline.status != "solved":
        result.issues.append("baseline_unsolved")
        return result

    doc = baseline.document
    fs = load(doc)
    thermo = _Thermo(fs)
    specs = {u["id"]: u for u in doc["units"] if u["id"] in units}
    if not all(ATMOSPHERIC <= _pressure(u) < min(thermo.constants.Pcs) for u in specs.values()):
        result.issues.append("pressure_outside_limits")
        return result
    selection = problem.pressure_selection or PressureSelection()
    if list(rigorous_limits(doc, selection)):
        result.issues.append("baseline_outside_limits")
        return result

    def assess(rigorous):
        linked = rigorous.document
        external, result.figures, issue = _external(candidate, problem, linked, donor, receiver)
        if issue:
            result.issues.append(issue)
            return False
        result.rigorous = rigorous
        for mode, design in (("baseline", doc), ("coupled", linked)):
            for u in design["units"]:
                uid = u["id"]
                if uid not in units:
                    continue
                result.figures.append(_figure(f"{mode}_pressure", _pressure(u), "Pa", unit=uid))
                for name, port in ((CONDENSER, "distillate"), (REBOILER, "bottoms")):
                    duty = design["results"]["units"][uid][name]["value"]
                    temp = _port(design, uid, port)["temperature"]["value"]
                    result.figures.extend([_figure(f"{mode}_{name}", duty, "W", unit=uid),
                                           _figure(f"{mode}_{port}_temperature", temp, "K", unit=uid)])
        issue = _economics(candidate, doc, linked, external, donor, result.figures)
        result.status = "cost_incomplete" if issue else "coupled"
        result.issues = [issue] if issue else []
        return True

    if assess(baseline) or result.issues != ["temperature_approach"]:
        return result
    hot_out = _port(doc, donor, "distillate")
    composition = [hot_out["mole_fractions"].get(c, 0.0) for c in thermo.ids]
    cold = _port(doc, receiver, "bottoms")["temperature"]["value"]
    for pressure in _pressures(fs, thermo, problem, composition, cold, _pressure(specs[donor])):
        trial = deepcopy({k: v for k, v in doc.items() if k != "results"})
        next(u for u in trial["units"] if u["id"] == donor)["specs"]["pressure"]["value"] = pressure
        rigorous = _match(candidate, problem, trial)
        if rigorous.status != "solved":
            result.issues.extend(reason.params.get("issue", reason.code) for reason in rigorous.reasons)
        elif list(rigorous_limits(rigorous.document, selection)):
            result.issues.append("trial_outside_limits")
        elif assess(rigorous):
            return result
    result.issues.append("pressure_trials_exhausted")
    return result
