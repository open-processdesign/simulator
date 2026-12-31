"""Evaluate simple-column sequences at common product purities after screening."""
from __future__ import annotations

import copy
import math
from collections.abc import Callable
from time import monotonic

from ..adapter import Severity
from ..adapters.balance import ENERGY_TOLERANCE, MASS_TOLERANCE
from ..costing import BASE_CEPCI, costing
from ..hydraulics import hydraulics
from ..runtime import _load_engine
from ..utilities import default_utilities, utilities
from .contract import (Basis, Candidate, Comparison, Cost, Figure, Problem, Product, Reason,
                       Rigorous, RIGOROUS_COMPONENTS, Search, Source, Verdict)
from .sequences import planned_losses, product_flows
from .pressure import has_selection, rigorous_limits


PURITY_TOLERANCE = 5e-6  # half the allowed difference between two solved products (D852)
FOUR_COMPONENTS = 4
FIVE_COMPONENTS = 5
FOUR_ROUNDS = 3
FOUR_ATTEMPTS = 15
FOUR_SECONDS = 55


def _figure(name, value, measured_in="1", ref="synthesis.evaluate", **where):
    return Figure(quantity=name, value=value, unit=measured_in, source=Source(kind="calculation", ref=ref, **where))


def _allocation(problem: Problem):
    flows = product_flows(problem)
    # Leave a small margin for closing a finite-precision column solve.
    losses = [(down * 0.999, up * 0.999) for down, up in planned_losses(problem, flows)]
    pure = flows.copy()
    for i, (down, up) in enumerate(losses):
        pure[i] -= down
        pure[i + 1] -= up
    rates = pure.copy()
    for i, (down, up) in enumerate(losses):
        rates[i] += up
        rates[i + 1] += down
    return rates, pure, losses


def _plan(problem: Problem):
    """Allocate the same adjacent impurity transfers for every tree (D769, D977)."""
    rates, pure, _ = _allocation(problem)
    keys = [t.component for t in problem.product_targets]
    return dict(zip(keys, rates)), dict(zip(keys, (x / f for x, f in zip(pure, rates))))


def _design(candidate: Candidate, problem: Problem):
    doc = copy.deepcopy(candidate.document)
    rates, purity = _plan(problem)
    size = len(problem.components)
    grouped = problem.product_groups is not None
    if size >= FOUR_COMPONENTS and not grouped:
        _, pure, losses = _allocation(problem)
    units = {u["id"]: u for u in doc["units"]}
    for column in candidate.columns:
        unit = units[column.unit]
        pressure = unit["specs"]["pressure"]["value"] if problem.pressure_selection is not None else problem.pressure
        estimate = {f.quantity: f.value for f in candidate.screening.figures if f.source.unit == column.unit}
        # Inconclusive screening can have no shortcut solution. These are initial
        # design choices only, never reported as a successful shortcut estimate.
        stages = max(3, math.ceil(estimate.get("stages", 29)) + 1)
        reflux = estimate.get("reflux_ratio", 2.0)
        top = column.distillate == problem.components[:1]
        component = problem.components[0 if top else -1]
        if grouped:
            component = column.keys[0 if top else 1]
        target = purity[component]
        if size >= FOUR_COMPONENTS and not grouped:
            top = len(column.distillate) == 1 or len(column.bottoms) > 1
            component = column.keys[0 if top else 1]
            target = purity[component]
            if top and len(column.distillate) > 1:
                key = problem.components.index(component)
                target = (pure[key] + losses[key - 1][1]) / sum(rates[c] for c in column.distillate)
        unit.update(type="distillation_column", options={
            "column_target_metric": "purity", "column_target_product": "distillate" if top else "bottoms",
            "column_target_component": component,
        }, specs={
            "pressure": {"value": pressure, "unit": "Pa"},
            "number_of_stages": {"value": stages, "unit": "1"},
            "feed_stage": {"value": (stages + 1) // 2, "unit": "1"},
            "distillate_rate": {"value": sum(rates[t.component] for t in problem.product_targets
                                           if t.component in column.distillate), "unit": "mol/s"},
            "column_target_fraction": {"value": target, "unit": "1"},
            "target_reflux_min": {"value": reflux * 0.6, "unit": "1"},
            "target_reflux_max": {"value": reflux * 2.5, "unit": "1"},
        })
    doc["description"] = "Rigorous ternary sequence with common product rates and purity specifications."
    if size == FOUR_COMPONENTS:
        doc["description"] = "Rigorous four-component sequence with a common product basis. Not validated."
    elif size == FIVE_COMPONENTS:
        doc["description"] = "Rigorous five-component sequence with a common product basis. Not validated."
    if problem.pressure_selection is not None:
        doc["description"] += " Utility-selected pressures. Not validated."
    if problem.extended:
        doc["description"] = "Rigorous sequence with an extended feed or product basis. Not validated."
    return doc


def _impossible(candidate, problem, doc):
    """A flow bound is proof only for the specified cuts, never for all designs."""
    rates = {tuple(problem.components): problem.feed.molar_flow.value}
    units = {u["id"]: u for u in doc["units"]}
    for col in candidate.columns:
        top = units[col.unit]["specs"]["distillate_rate"]["value"]
        rates[tuple(col.distillate)] = top
        rates[tuple(col.bottoms)] = rates[tuple(col.distillate + col.bottoms)] - top
    target_ref = "problem.targets." if problem.product_groups is None else "problem.product_groups."
    for t, fed in zip(problem.product_targets, product_flows(problem)):
        rate = rates[tuple(t.members)]
        if rate <= 0:
            continue  # leave malformed rates to OPD validation
        for name, required, bound in (("purity", t.purity, fed / rate), ("recovery", t.recovery, rate / fed)):
            if bound + 1e-12 < required:
                return Reason(code=name + "_not_reached", params={"component": t.component}, figures=[
                    Figure(quantity="required", value=required, unit="1", source=Source(kind="input", ref=target_ref + name)),
                    _figure("reached", bound, ref="synthesis.evaluate:_impossible (material upper bound)",
                            stream=candidate.products[t.component])])
    return None


def _component_balances(candidate, problem, doc):
    ports = doc["streams"]
    states = doc["results"]["streams"]

    def flow(stream, component):
        state = states[stream]
        return state["molar_flow"]["value"] * state["mole_fractions"].get(component, 0.0)

    root = candidate.columns[0].unit
    feed_units = [u["id"] for u in doc["units"] if u["type"] == "feed"]
    mixers = [u["id"] for u in doc["units"] if u["type"] == "mixer"]
    for uid in [None, *mixers, *(col.unit for col in candidate.columns)]:
        inlets = ([s["id"] for s in ports if s["from"]["unit"] in feed_units]
                  if uid is None and problem.feeds is not None
                  else [s["id"] for s in ports if s["to"]["unit"] == (uid or root)])
        outlets = ([s["id"] for s in ports if s["from"]["unit"] == uid]
                   if uid else list(candidate.products.values()))
        for component in problem.components:
            entering = sum(flow(inlet, component) for inlet in inlets)
            residual = abs(entering - sum(flow(s, component) for s in outlets))
            limit = max(1e-9, 1e-4 * entering)
            yield uid, component, residual, limit


def _assess(candidate, problem, doc):
    results = doc["results"]
    results.pop("timestamp", None)
    figures, errors, products = [], [], []
    for u in doc["units"]:
        if u["type"] != "distillation_column":
            continue
        uid = u["id"]
        for name in ("number_of_stages", "feed_stage", "distillate_rate", "reflux_ratio", "reboiler_duty", "condenser_duty"):
            q = (u["specs"] if name in u["specs"] else results["units"][uid])[name]
            figures.append(_figure(name, q["value"], q["unit"], "adapters.reference:distillation_column", unit=uid))
    balance = results["balance"]
    for name, limit in [("mass", MASS_TOLERANCE), ("energy", ENERGY_TOLERANCE)]:
        for uid, data in [(None, balance["overall"]), *balance["units"].items()]:
            error = abs(data[name + "_error"]["value"])
            figure = _figure(name + "_error", error, ref="adapters.balance:flowsheet_balance", unit=uid)
            figures.append(figure)
            if error > limit:
                errors.append(Reason(code="balance_not_closed", params={"balance": name}, figures=[
                    figure.model_copy(update={"quantity": "error"}), _figure("tolerance", limit, ref="adapters.balance")]))
    rates, planned = _plan(problem)
    multicomponent = len(problem.components) >= FOUR_COMPONENTS
    if multicomponent or problem.extended:
        for uid, component, residual, limit in _component_balances(candidate, problem, doc):
            figure = _figure("component_balance_error", residual, "mol/s", unit=uid)
            figures.append(figure)
            if residual > limit:
                errors.append(Reason(code="balance_not_closed", params={"balance": component}, figures=[
                    figure.model_copy(update={"quantity": "error"}), _figure("tolerance", limit, "mol/s")]))
    for t, fed in zip(problem.product_targets, product_flows(problem)):
        stream = candidate.products[t.component]
        state = results["streams"][stream]
        fractions = state["mole_fractions"]
        x = sum(fractions.get(c, 0.0) for c in t.members)
        rate = state["molar_flow"]["value"]
        composition = ({c: _figure("mole_fraction", fractions.get(c, 0.0), stream=stream) for c in t.members}
                       if problem.product_groups is not None else None)
        product = Product(component=t.component, stream=stream, purity=_figure("purity", x, stream=stream),
                          recovery=_figure("recovery", x * rate / fed, stream=stream),
                          components=t.members if composition is not None else None, composition=composition)
        products.append(product)
        goal = planned[t.component]
        figures.append(_figure("design_purity", goal, ref="synthesis.evaluate:_plan", stream=stream))
        # Non-neighbour leakage may change the middle cut. Never rank a
        # point off the common separation, even if all minima are met.
        planned_recovery = goal * rates[t.component] / fed
        if x < t.purity or product.recovery.value < t.recovery or abs(x - goal) > PURITY_TOLERANCE:
            uid = next(s["from"]["unit"] for s in doc["streams"] if s["id"] == stream)
            details = [product.purity, product.recovery,
                       _figure("design_purity", goal, stream=stream),
                       _figure("design_recovery", planned_recovery, stream=stream),
                       _figure("minimum_purity", t.purity, stream=stream),
                       _figure("minimum_recovery", t.recovery, stream=stream)] if multicomponent or problem.extended else []
            errors.append(Reason(code="not_converged", params={"unit": uid, "issue": "column_target_unreachable"},
                                 figures=details))
        if composition is not None:
            for c, (low, high) in t.composition_ranges.items():
                if not low <= composition[c].value <= high:
                    uid = next(s["from"]["unit"] for s in doc["streams"] if s["id"] == stream)
                    errors.append(Reason(code="not_converged", params={"unit": uid, "issue": "column_target_unreachable"},
                                         figures=[_figure(f"mole_fraction_{c}", composition[c].value, stream=stream),
                                                  Figure(quantity="composition_lower", value=low, unit="1",
                                                         source=Source(kind="input", ref="problem.product_groups")),
                                                  Figure(quantity="composition_upper", value=high, unit="1",
                                                         source=Source(kind="input", ref="problem.product_groups"))]))
    if problem.pressure_selection is not None:
        figures.extend(_figure("pressure", u["specs"]["pressure"]["value"], "Pa",
                               "adapters.reference:distillation_column", unit=u["id"])
                       for u in doc["units"] if u["type"] == "distillation_column")
        errors.extend(Reason(code="not_converged", params={"unit": unit, "issue": issue})
                      for unit, issue in rigorous_limits(doc, problem.pressure_selection))
    return Rigorous(status="not_converged" if errors else "solved",
                    reasons=errors or [Reason(code="targets_met")], figures=figures, products=products, document=doc)


def _solve(candidate, problem, doc):
    impossible = _impossible(candidate, problem, doc)
    if impossible:
        return Rigorous(status="infeasible", reasons=[impossible])
    return _simulate(candidate, problem, doc)


def _simulate(candidate, problem, doc):
    result = _load_engine("reference").simulate(doc)
    if not result.converged:
        issue = next(i for i in result.issues if i.severity == Severity.ERROR)
        unit = issue.target.id if issue.target and issue.target.id else candidate.columns[0].unit
        return Rigorous(status="not_converged", reasons=[Reason(code="not_converged", params={"unit": unit, "issue": issue.code})])
    return _assess(candidate, problem, result.document)


def _rate_delta(rate, excess, slope):
    """First-order component balance with the companion purity held fixed."""
    return rate * excess / slope


def _match(candidate, problem, doc=None):
    if doc is None:
        doc = _design(candidate, problem)
    result = _solve(candidate, problem, doc)
    if result.status != "not_converged" or not result.products or any(
            r.code == "balance_not_closed" for r in result.reasons):
        return result

    # Trace amounts of the opposite end component can displace B from an
    # outside product. Move material to B in column two, keeping the outside
    # purity fixed. First-order B balance: delta F = F_B (x_B - goal) /
    # (goal - (1 - x_end)). Recheck with the actual rigorous split.
    direct = len(candidate.columns[0].distillate) == 1
    middle = result.products[1]
    end = result.products[2 if direct else 0]
    goal = _plan(problem)[1][middle.component]
    slope = goal + end.purity.value - 1
    excess = middle.purity.value - goal
    if slope <= 0 or excess <= PURITY_TOLERANCE:
        return result
    streams = result.document["results"]["streams"]
    delta = _rate_delta(streams[middle.stream]["molar_flow"]["value"], excess, slope)
    target = problem.targets[2 if direct else 0]
    if delta >= streams[end.stream]["molar_flow"]["value"] * (1 - target.recovery / end.recovery.value):
        return result
    second = next(u for u in doc["units"] if u["id"] == candidate.columns[1].unit)
    second["specs"]["distillate_rate"]["value"] += delta if direct else -delta
    return _solve(candidate, problem, doc)


def _correct(candidate, problem, doc, result):
    """Adjust the rates at terminal cuts with a floating purity miss (D979)."""
    if result.status != "not_converged" or not result.products or any(
            r.code == "balance_not_closed" for r in result.reasons):
        return None
    products = {p.component: p for p in result.products}
    streams = result.document["results"]["streams"]
    _, planned = _plan(problem)
    minima = {target.component: target.purity for target in problem.targets}
    trial = copy.deepcopy(doc)
    units = {u["id"]: u for u in trial["units"]}
    changed = False
    for column in candidate.columns:
        if len(column.distillate) != 1 or len(column.bottoms) != 1:
            continue
        unit = units[column.unit]
        floating_top = unit["options"]["column_target_product"] == "bottoms"
        top, bottom = products[column.distillate[0]], products[column.bottoms[0]]
        floating, fixed = (top, bottom) if floating_top else (bottom, top)
        goal = planned[floating.component]
        excess = floating.purity.value - goal
        slope = goal + fixed.purity.value - 1
        within_target = abs(excess) <= PURITY_TOLERANCE and floating.purity.value >= minima[floating.component]
        if within_target or slope <= 0:
            continue
        rate = streams[floating.stream]["molar_flow"]["value"]
        fixed_rate = streams[fixed.stream]["molar_flow"]["value"]
        delta = _rate_delta(rate, excess, slope)
        if not -rate < delta < fixed_rate:
            continue
        unit["specs"]["distillate_rate"]["value"] += delta if floating_top else -delta
        changed = True
    return trial if changed else None


def _screening_priority(candidate):
    """D980: reliable kept scores, inconclusive rows, then shortcut exclusions."""
    reasons = {reason.code for reason in candidate.screening.reasons}
    score = next((f.value for f in candidate.screening.figures if f.quantity == "screening_measure"), math.inf)
    if candidate.screening.status == "eliminated":
        return 2, score
    if reasons & {"best_of_screening", "within_screening_error"}:
        return 0, score
    return 1, 0.0


def _has_shortcut_design(candidate):
    obtained = {(f.source.unit, f.quantity) for f in candidate.screening.figures}
    return all((column.unit, quantity) in obtained for column in candidate.columns
               for quantity in ("stages", "reflux_ratio"))


def _evaluate_bounded(comparison):
    deadline = monotonic() + FOUR_SECONDS
    problem = comparison.problem
    candidates = comparison.candidates
    docs = [_design(c, problem) if c.screening.status != "not_run" and not comparison.halted else None
            for c in candidates]
    results = [Rigorous(status="not_solved", reasons=comparison.halted) if comparison.halted else Rigorous()
               for _ in candidates]
    if problem.extended and not comparison.halted:
        for i, candidate in enumerate(candidates):
            if docs[i] is not None and not _has_shortcut_design(candidate):
                docs[i] = None
                results[i] = Rigorous(status="not_solved", reasons=candidate.screening.reasons)
    if problem.pressure_selection is not None and not comparison.halted:
        for i, candidate in enumerate(candidates):
            if docs[i] is not None and not has_selection(candidate):
                docs[i] = None
                results[i] = Rigorous(status="not_solved", reasons=candidate.screening.reasons)
    counts, seconds = [0] * len(candidates), [0.0] * len(candidates)
    exhausted = [False] * len(candidates)
    used = 0
    order = range(len(candidates))
    if len(problem.components) == FIVE_COMPONENTS:
        order = sorted(order, key=lambda i: _screening_priority(candidates[i]))
    for round_index in range(FOUR_ROUNDS):
        for i in order:
            candidate = candidates[i]
            if docs[i] is None:
                continue
            start = monotonic()
            if start >= deadline or used >= FOUR_ATTEMPTS:
                exhausted[i] = True
                if not counts[i]:
                    results[i] = Rigorous(status="not_solved", reasons=[Reason(code="budget_used")])
                continue
            counts[i] += 1
            used += 1
            result = _solve(candidate, problem, docs[i])
            seconds[i] += monotonic() - start
            if not result.products:
                result.figures.extend(_figure(key, u["specs"][key]["value"], unit=u["id"])
                                      for u in docs[i]["units"] if u["type"] == "distillation_column"
                                      for key in ("number_of_stages", "feed_stage"))
            if result.products or not results[i].products:
                results[i] = result
            elif result.status == "not_converged":
                results[i].reasons.extend(result.reasons)
            elif any(reason.code == "budget_used" for reason in result.reasons):
                exhausted[i] = True
            if round_index + 1 < FOUR_ROUNDS:
                docs[i] = _correct(candidate, problem, docs[i], result)
    evaluated = []
    for c, result, attempts, elapsed, stopped in zip(candidates, results, counts, seconds, exhausted):
        result.figures.extend([_figure("attempts", attempts), _figure("elapsed_time", elapsed, "s")])
        if stopped:
            result.figures.append(_figure("deadline_reached", 1))
        evaluated.append(c.model_copy(update={"validation": "not_validated", "rigorous": result,
                                             "cost": Cost(), "verdict": Verdict()}))
    return comparison.model_copy(update={"candidates": evaluated, "basis": None, "search": None})


def evaluate(comparison: Comparison) -> Comparison:
    """Return a new comparison without dropping failed or screened-out candidates."""
    problem = comparison.problem
    if problem.product_groups is not None:
        supported = len(problem.product_groups) == 2 and any(len(g.members) == 1 for g in problem.product_groups)
        candidates = []
        for c in comparison.candidates:
            if comparison.halted:
                result = Rigorous(status="not_solved", reasons=comparison.halted)
            elif not supported:
                result = Rigorous(status="not_solved", reasons=[Reason(code="outside_rigorous_scope")])
            elif c.screening.status == "not_run":
                result = Rigorous()
            elif not _has_shortcut_design(c):
                result = Rigorous(status="not_solved", reasons=c.screening.reasons)
            else:
                result = _solve(c, problem, _design(c, problem))
            candidates.append(c.model_copy(update={"rigorous": result, "cost": Cost(), "verdict": Verdict()}))
        return comparison.model_copy(update={"candidates": candidates, "basis": None, "search": None})
    count = len(problem.components)
    if count in (RIGOROUS_COMPONENTS, FOUR_COMPONENTS, FIVE_COMPONENTS):
        from ..adapters.reference import reuse_column_targets

        with reuse_column_targets():
            if count in (FOUR_COMPONENTS, FIVE_COMPONENTS):
                return _evaluate_bounded(comparison)
            return _evaluate_candidates(comparison)
    return _evaluate_candidates(comparison)


def _evaluate_candidates(comparison):
    problem = comparison.problem
    if comparison.halted:
        return comparison.model_copy(deep=True)
    integrate = problem.heat_integration is not None
    evaluated = []
    for c in comparison.candidates:
        if len(problem.components) != RIGOROUS_COMPONENTS:
            result = Rigorous(status="not_solved", reasons=[Reason(code="outside_rigorous_scope")])
        elif c.screening.status == "eliminated" and not integrate and not (
                c.feed_flash is not None and c.feed_flash.status != "refused"):
            result = Rigorous(status="not_solved", reasons=c.screening.reasons)
        elif c.screening.status == "not_run":
            result = Rigorous()
        elif problem.extended and not _has_shortcut_design(c):
            result = Rigorous(status="not_solved", reasons=c.screening.reasons)
        elif problem.pressure_selection is not None and not has_selection(c):
            result = Rigorous(status="not_solved", reasons=c.screening.reasons)
        else:
            result = _match(c, problem)
        update = {"rigorous": result, "cost": Cost(), "verdict": Verdict()}
        if integrate and c.screening.status != "not_run":
            from .heat_integration import study

            update["heat_integration"] = study(c, problem, result)
        if problem.feed_flash is not None and c.screening.status != "not_run":
            from .feed_flash import study_flash

            update["feed_flash"] = study_flash(c, problem, result)
        evaluated.append(c.model_copy(update=update))
    return comparison.model_copy(update={"candidates": evaluated, "basis": None, "search": None})


def _input(name, value, unit):
    return Figure(quantity=name, value=value, unit=unit, source=Source(kind="input", ref="cost_and_search." + name))


def _basis(hours, charge):
    # Keep the same catalogue used for exchanger sizing by costing._Costing.
    prices = [_figure(name + "_price", utility["price"], "USD/J", "utilities.default_utilities")
              for name, utility in sorted(default_utilities().items())]
    return Basis(currency="USD", cost_year=2001, cost_index=_figure("cost_index", BASE_CEPCI, ref="costing.BASE_CEPCI"),
                 operating_hours=_input("operating_hours", hours, "h/year"),
                 capital_charge=_input("capital_charge", charge, "1/year"), utility_prices=prices)


def _price(candidate: Candidate, basis: Basis, uncertainty: float) -> Cost:
    result = candidate.rigorous
    if result.status != "solved":
        return Cost(status="not_costed", reasons=result.reasons) if result.reasons else Cost()

    # Supply hydraulic sizes to module costing on a private copy. They are
    # derived from the stage profiles, not additional OPD solver outputs.
    doc = copy.deepcopy(result.document)
    figures = [_input("relative_uncertainty", uncertainty, "1")]

    def incomplete(unit):
        return Cost(status="incomplete", reasons=[Reason(code="cost_incomplete", params={"unit": unit})], figures=figures)

    for col in candidate.columns:
        size = hydraulics(doc, {"unit": col.unit})
        if not size["ok"]:
            return incomplete(col.unit)
        for name, key in [("column_diameter", "diameter"), ("column_active_height", "height"),
                          ("column_actual_trays", "actual_trays")]:
            q = size["values"][key]
            doc["results"]["units"][col.unit][name] = q
            figures.append(_figure(name, q["value"], q["unit"], "hydraulics.hydraulics", unit=col.unit))
        if size["issues"]:
            warnings = ", ".join(issue.code for issue in size["issues"])
            figures.append(_figure("hydraulic_warnings", len(size["issues"]), ref="hydraulics: " + warnings, unit=col.unit))

    plan = utilities(doc, {"operating_time": basis.operating_hours.value * 3600})
    if not plan["complete"]:
        return incomplete(next((row["unit"] for row in plan["loads"] if not row["utility"]), "flowsheet"))
    equipment = costing(doc, {"cepci": basis.cost_index.value})
    if not equipment["complete"]:
        return incomplete(next((i.target.id for i in equipment["issues"] if i.target and i.target.id), "flowsheet"))
    for row in equipment["equipment"]:
        method = "costing.costing: bare_module_cost" + (" (extrapolated)" if row["extrapolated"] else "")
        figures.append(_figure(row["equipment"], row["bare_module_cost"]["value"], "USD", method, unit=row["unit"]))
    for name, row in plan["utilities"].items():
        figures.append(_figure(name + "_cost", row["annual_cost"]["value"], "USD/year", "utilities.utilities"))
    capital = equipment["totals"]["total_module_cost"]["value"]
    running = plan["totals"]["annual_cost"]["value"]
    annual = running + capital * basis.capital_charge.value
    figures.extend([_figure("total_module_cost", capital, "USD", "costing.costing"),
                    _figure("utility_cost", running, "USD/year", "utilities.utilities")])
    return Cost(status="costed", figures=figures,
                annual_cost=_figure("annual_cost", annual, "USD/year", "synthesis.evaluate:_price"),
                uncertainty=_figure("uncertainty", uncertainty * annual, "USD/year", "synthesis.evaluate:_price"))


def _neighbours(candidate):
    """One integer change per trial. Preserve cuts, pressures and purity constraints."""
    original = candidate.rigorous.document
    for field in ("number_of_stages", "feed_stage"):
        for step in (1, -1):
            for i, unit in enumerate(original["units"]):
                if unit["type"] != "distillation_column":
                    continue
                doc = copy.deepcopy({k: v for k, v in original.items() if k != "results"})
                specs = doc["units"][i]["specs"]
                specs[field]["value"] += step
                if 2 <= specs["feed_stage"]["value"] < specs["number_of_stages"]["value"]:
                    yield doc


def cost_and_search(comparison: Comparison, *, operating_hours: float, capital_charge: float,
                    relative_uncertainty: float, budget: int = 0,
                    stop: Callable[[], bool] | None = None) -> Comparison:
    """Price the results of evaluate(). Optionally improve each in round-robin order.

    The budget counts additional flowsheet solves, including failures. Stop is
    checked between trials. The initial sizing and costing need no new solves.
    Relative annual cost uncertainty is supplied by the caller, not inferred.
    """
    if comparison.halted:
        return comparison.model_copy(deep=True)
    if type(budget) is not int or budget < 0:
        raise ValueError("budget must be a nonnegative integer")
    for value in (operating_hours, capital_charge, relative_uncertainty):
        if isinstance(value, bool) or not math.isfinite(value) or value <= 0:
            raise ValueError("hours, capital charge and relative uncertainty must be positive and finite")
    if operating_hours > 366 * 24:
        raise ValueError("operating hours exceed one year")

    basis = _basis(operating_hours, capital_charge)
    best = [c.model_copy(update={"cost": _price(c, basis, relative_uncertainty), "verdict": Verdict()})
            for c in comparison.candidates]
    trials = [(i, _neighbours(c)) for i, c in enumerate(best)
              if c.cost.status == "costed" and len(comparison.problem.components) == RIGOROUS_COMPONENTS
              and comparison.problem.heat_integration is None and comparison.problem.product_groups is None
              and comparison.problem.feed_flash is None]
    used = 0
    failed = [0] * len(best)

    def finish(reason):
        for candidate, count in zip(best, failed):
            if count:
                candidate.cost.figures.append(_figure("unsuccessful_trials", count, ref="synthesis.evaluate:cost_and_search"))
        search = Search(budget=budget, used=used, stopped=reason)
        return comparison.model_copy(update={"candidates": best, "basis": basis, "search": search})

    while trials:
        remaining = []
        for i, neighbours in trials:
            doc = next(neighbours, None)
            if doc is None:
                continue
            if used == budget:
                return finish("budget" if budget else "finished")
            if stop is not None and stop():
                return finish("user")
            remaining.append((i, neighbours))
            current = best[i]
            used += 1
            result = _solve(current, comparison.problem, doc)
            if result.status != "solved":
                failed[i] += 1
                continue
            trial = current.model_copy(update={"rigorous": result, "cost": Cost()})
            price = _price(trial, basis, relative_uncertainty)
            if price.status != "costed":
                failed[i] += 1
            elif price.annual_cost.value < current.cost.annual_cost.value:
                best[i] = trial.model_copy(update={"cost": price})
        trials = remaining
    return finish("finished")
