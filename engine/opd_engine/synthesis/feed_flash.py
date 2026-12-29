"""D985 same-pressure flash with separate column feed trays."""
from copy import deepcopy
from math import fsum

from ..adapters.balance import MASS_TOLERANCE
from ..runtime import _load_engine
from ..utilities import utilities
from .contract import FeedFlashResult
from .evaluate import _basis, _figure, _match, _price
from .report import difference_uncertainty

FLASH = "FLASH-1"
VAPOR = "FLASH-VAPOR"
LIQUID = "FLASH-LIQUID"
HOURS = 8000
UNCERTAINTY = 0.10
MATCH_TOLERANCE = 1e-5
MIN_PHASE = 0.01
MIN_ENRICHMENT = 1.25


def _port(unit, port):
    return {"unit": unit, "port": port}


def _stream(sid, source, target):
    return {"id": sid, "from": _port(*source), "to": _port(*target)}


def _flash_unit(pressure):
    return {"id": FLASH, "type": "flash", "label": "Feed flash", "options": {"vessel_sizing": True},
            "specs": {"pressure": {"value": pressure, "unit": "Pa"}, "duty": {"value": 0, "unit": "W"},
                      "vessel_k_factor": {"value": 0.07, "unit": "m/s"},
                      "vessel_retention_time": {"value": 300, "unit": "s"},
                      "vessel_height_ratio": {"value": 3, "unit": "1"},
                      "vessel_liquid_level": {"value": 0.5, "unit": "1"}}}


def _probe(candidate, problem):
    """Solve an ordinary OPD flash on the fresh feed."""
    source = candidate.document
    feed = deepcopy(next(s for s in source["streams"] if s["from"]["unit"] == "FEED-1"))
    feed["to"] = _port(FLASH, "in")
    doc = {key: source[key] for key in ("format", "version", "name", "components", "thermo")}
    doc["units"] = [{"id": "FEED-1", "type": "feed"}, _flash_unit(problem.pressure),
                    {"id": "V", "type": "product"}, {"id": "L", "type": "product"}]
    doc["streams"] = [feed, _stream(VAPOR, (FLASH, "vapor"), ("V", "in")),
                      _stream(LIQUID, (FLASH, "liquid"), ("L", "in"))]
    return _load_engine("reference").simulate(doc)


def _gate(candidate, problem):
    result = _probe(candidate, problem)
    if not result.converged:
        return FeedFlashResult(status="unresolved", issues=["flash_probe_failed", *dict.fromkeys(
            i.code for i in result.issues)])
    if any(i.code in ("flash_two_liquids", "flash_one_liquid") for i in result.issues):
        return FeedFlashResult(status="refused", issues=["second_liquid"])
    results = result.document["results"]
    vapor = results["streams"][VAPOR]
    light = problem.components[0]
    vf = results["units"][FLASH]["vapor_fraction"]["value"]
    enrichment = vapor.get("mole_fractions", {}).get(light, 0.0) / problem.feed.mole_fractions[light]
    ref = "adapters.reference:_solve_flash"
    figures = [_figure("vapor_fraction", vf, ref=ref, unit=FLASH),
               _figure("light_enrichment", enrichment, ref=ref, stream=VAPOR)]
    for sid in (VAPOR, LIQUID):
        state = results["streams"][sid]
        figures.append(_figure("phase_rate", state["molar_flow"]["value"], "mol/s", ref, stream=sid))
        figures.append(_figure("light_mole_fraction", state.get("mole_fractions", {}).get(light, 0.0),
                               ref=ref, stream=sid))
    issues = []
    if not MIN_PHASE <= vf <= 1 - MIN_PHASE:
        issues.append("phase_fraction_outside_window")
    elif enrichment < MIN_ENRICHMENT:
        issues.append("vapor_not_light_enriched")
    return FeedFlashResult(status="refused" if issues else "offered", issues=issues, figures=figures)


def screen_options(comparison):
    candidates = []
    for candidate in comparison.candidates:
        if comparison.halted:
            option = FeedFlashResult(status="refused", issues=["sequence_screening_halted"])
        elif candidate.columns[0].distillate != comparison.problem.components[:1]:
            option = FeedFlashResult(status="refused", issues=["requires_direct_light_cut"])
        else:
            option = _gate(candidate, comparison.problem)
        candidates.append(candidate.model_copy(update={"feed_flash": option}))
    return comparison.model_copy(update={"candidates": candidates})


def _linked_document(candidate, problem, baseline):
    doc = deepcopy(baseline.document)
    doc.pop("results", None)
    doc["description"] += " Adiabatic flash with separate vapour and liquid feed trays. Not validated."
    root = candidate.columns[0].unit
    unit = next(u for u in doc["units"] if u["id"] == root)
    vapor_stage = unit["specs"]["feed_stage"]["value"] - 1
    unit["specs"]["feed_stage_in2"] = {"value": vapor_stage, "unit": "1"}
    doc["units"].append(_flash_unit(problem.pressure))
    feed = next(s for s in doc["streams"] if s["from"]["unit"] == "FEED-1")
    feed["to"] = _port(FLASH, "in")
    doc["streams"].extend([_stream(LIQUID, (FLASH, "liquid"), (root, "in")),
                           _stream(VAPOR, (FLASH, "vapor"), (root, "in2"))])
    # Leave a column-width gap for the drum.
    layout = doc["layout"]
    for uid, point in layout.items():
        if uid != "FEED-1":
            point["x"] += 200
    layout[FLASH] = {"x": 200, "y": layout["FEED-1"]["y"]}
    return doc


def _balance_issues(doc, components, mode, figures):
    """Check external and unit molar rates from solved port streams."""
    states = doc["results"]["streams"]
    streams = doc["streams"]
    boundary = [(None, [s["id"] for s in streams if s["from"]["unit"] == "FEED-1"],
                 [s["id"] for s in streams if s["to"]["unit"].startswith("PROD-")])]
    boundary.extend((u["id"], [s["id"] for s in streams if s["to"]["unit"] == u["id"]],
                     [s["id"] for s in streams if s["from"]["unit"] == u["id"]])
                    for u in doc["units"] if u["type"] not in ("feed", "product"))
    issues = []

    def flow(sid, component):
        state = states[sid]
        fraction = state["mole_fractions"].get(component, 0.0) if component is not None else 1
        return state["molar_flow"]["value"] * fraction

    for uid, inlets, outlets in boundary:
        for component in (None, *components):
            entering = fsum(flow(s, component) for s in inlets)
            residual = fsum(flow(s, component) for s in outlets) - entering
            name = component or "total_molar"
            figures.append(_figure(f"{mode}_{name}_balance_error", residual, "mol/s",
                                   "synthesis.feed_flash:_balance_issues", unit=uid))
            floor = 1e-9 if component is not None else 0
            if abs(residual) > max(floor, MASS_TOLERANCE * entering):
                issues.append(f"{mode}_molar_balance_open")
    return list(dict.fromkeys(issues))


def _match_linked(candidate, problem, baseline):
    root = candidate.columns[0].unit
    reflux = baseline.document["results"]["units"][root]["reflux_ratio"]["value"]
    for band in (None, 0.05, 0.10):
        doc = _linked_document(candidate, problem, baseline)
        if band is not None:
            specs = next(u["specs"] for u in doc["units"] if u["id"] == root)
            low, high = (specs[key] for key in ("target_reflux_min", "target_reflux_max"))
            low["value"] = max(low["value"], reflux * (1 - band))
            high["value"] = min(high["value"], reflux * (1 + band))
            if low["value"] >= high["value"]:
                continue
        result = _match(candidate, problem, doc)
        if result.status != "not_converged" or result.products or not any(
                reason.params.get("unit") == root and reason.params.get("issue") in
                ("column_not_converged", "column_target_unreachable") for reason in result.reasons):
            break
    return result


def _economics(candidate, baseline, linked, figures):
    figures.append(_figure("operating_hours", HOURS, "h/year", "D985"))
    figures.append(_figure("relative_bill_uncertainty", UNCERTAINTY, "1", "D777/D985"))
    bills, capital, issues = {}, {}, []
    for mode, solved in (("baseline", baseline), ("flash", linked)):
        plan = utilities(solved.document, {"operating_time": HOURS * 3600})
        if not plan["complete"] or any(row["utility"] == "fired_heat" for row in plan["loads"]):
            issues.append(f"{mode}_utility_incomplete")
            continue
        bills[mode] = plan["totals"]["annual_cost"]["value"]
        figures.append(_figure(f"{mode}_utility_bill", bills[mode], "USD/year", "utilities.utilities"))
        for row in plan["loads"]:
            figures.append(_figure(f"{mode}_{row['result']}_bill", row["annual_cost"]["value"], "USD/year",
                                   f"utilities.utilities ({row['utility']})", unit=row["unit"]))
        priced = _price(candidate.model_copy(update={"rigorous": solved}), _basis(HOURS, 0), UNCERTAINTY)
        if priced.status != "costed" or (mode == "flash" and not any(
                f.source.unit == FLASH and f.quantity == "vertical_vessel" for f in priced.figures)):
            issues.append(f"{mode}_equipment_cost_incomplete")
            continue
        for figure in priced.figures:
            if figure.unit == "USD":
                figures.append(figure.model_copy(update={"quantity": f"{mode}_{figure.quantity}"}))
            if figure.quantity == "total_module_cost":
                capital[mode] = figure.value
    if len(capital) == 2:
        figures.append(_figure("additional_module_capital", capital["flash"] - capital["baseline"],
                               "USD", "costing.costing"))
    if len(bills) != 2:
        return None, issues
    saving = bills["baseline"] - bills["flash"]
    uncertainty = difference_uncertainty(UNCERTAINTY * bills["baseline"], UNCERTAINTY * bills["flash"])
    figures.extend([_figure("utility_saving", saving, "USD/year", "utilities.utilities"),
                    _figure("utility_saving_uncertainty", uncertainty, "USD/year", "D772/D777")])
    verdict = "cannot_be_distinguished"
    if abs(saving) > uncertainty:
        verdict = "flash_lower" if saving > 0 else "baseline_lower"
    return verdict, issues


def study_flash(candidate, problem, baseline):
    """Solve the split-feed column train and compare with the matching baseline."""
    if candidate.feed_flash is None or candidate.feed_flash.status == "refused":
        return candidate.feed_flash
    option = _gate(candidate, problem)
    if option.status != "offered":
        return option
    figures = list(option.figures)

    def answer(status, issues, rigorous=None, verdict=None):
        return FeedFlashResult(status=status, issues=issues, figures=figures,
                               rigorous=rigorous, utility_verdict=verdict)

    if baseline.status != "solved":
        return answer("unresolved", ["baseline_not_solved"])
    root = candidate.columns[0].unit
    first = next(u for u in baseline.document["units"] if u["id"] == root)
    if first["specs"]["feed_stage"]["value"] <= 2:
        return answer("refused", ["no_vapor_feed_tray_above_liquid"])
    linked = _match_linked(candidate, problem, baseline)
    if linked.status != "solved":
        return answer("unresolved", ["flash_train_not_solved"], linked)

    figures.extend([_figure("flash_duty", linked.document["results"]["units"][FLASH]["duty"]["value"],
                            "W", "adapters.reference:_solve_flash", unit=FLASH)])
    issues = []
    for mode, result in (("baseline", baseline), ("flash", linked)):
        issues.extend(_balance_issues(result.document, problem.components, mode, figures))
    for base, flash in zip(baseline.products, linked.products, strict=True):
        for name in ("purity", "recovery"):
            delta = getattr(flash, name).value - getattr(base, name).value
            figures.append(_figure(name + "_difference", delta, ref="synthesis.feed_flash:study_flash",
                                   stream=flash.stream))
            if abs(delta) > MATCH_TOLERANCE:
                issues.append("product_basis_mismatch")
    if issues:
        return answer("unresolved", list(dict.fromkeys(issues)), linked)
    verdict, issues = _economics(candidate, baseline, linked, figures)
    return answer("cost_incomplete" if issues else "compared", issues, linked, verdict)
