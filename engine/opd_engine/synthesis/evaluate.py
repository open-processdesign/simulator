"""Rigorous ternary sequences (T1373). Evaluate only after screening.

Use one material split for both trees. Set the two outside product purities
with the ordinary rigorous columns. Check the actual middle cut independently.
"""
from __future__ import annotations

import copy
import math

from ..adapter import Severity
from ..adapters.balance import ENERGY_TOLERANCE, MASS_TOLERANCE
from ..runtime import _load_engine
from .contract import (Candidate, Comparison, Cost, Figure, Problem, Product, Reason,
                       Rigorous, RIGOROUS_COMPONENTS, Source, Verdict)
from .sequences import key_losses


PURITY_TOLERANCE = 5e-6  # half the allowed difference between two solved products (D852)


def _figure(name, value, measured_in="1", ref="synthesis.evaluate", **where):
    return Figure(quantity=name, value=value, unit=measured_in, source=Source(kind="calculation", ref=ref, **where))


def _plan(problem: Problem):
    """Allocate the same impurity flows in both orders (D769)."""
    feed = problem.feed
    flows = [feed.molar_flow.value * feed.mole_fractions[c] for c in problem.components]
    (ab, ba), (bc, cb) = key_losses(flows, problem.targets)
    # Leave a small margin for closing a finite-precision column solve.
    ab, ba, bc, cb = (loss * 0.999 for loss in (ab, ba, bc, cb))
    pure = [flows[0] - ab, flows[1] - ba - bc, flows[2] - cb]
    rates = [pure[0] + ba, pure[1] + ab + cb, pure[2] + bc]
    return dict(zip(problem.components, rates)), dict(zip(problem.components, (x / f for x, f in zip(pure, rates))))


def _design(candidate: Candidate, problem: Problem):
    doc = copy.deepcopy(candidate.document)
    rates, purity = _plan(problem)
    units = {u["id"]: u for u in doc["units"]}
    for column in candidate.columns:
        unit = units[column.unit]
        estimate = {f.quantity: f.value for f in candidate.screening.figures if f.source.unit == column.unit}
        # Inconclusive screening can have no shortcut solution. These are initial
        # design choices only, never reported as a successful shortcut estimate.
        stages = max(3, math.ceil(estimate.get("stages", 29)) + 1)
        reflux = estimate.get("reflux_ratio", 2.0)
        top = column.distillate == problem.components[:1]
        component = problem.components[0 if top else -1]
        unit.update(type="distillation_column", options={
            "column_target_metric": "purity", "column_target_product": "distillate" if top else "bottoms",
            "column_target_component": component,
        }, specs={
            "pressure": {"value": problem.pressure, "unit": "Pa"},
            "number_of_stages": {"value": stages, "unit": "1"},
            "feed_stage": {"value": (stages + 1) // 2, "unit": "1"},
            "distillate_rate": {"value": sum(rates[c] for c in column.distillate), "unit": "mol/s"},
            "column_target_fraction": {"value": purity[component], "unit": "1"},
            "target_reflux_min": {"value": reflux * 0.6, "unit": "1"},
            "target_reflux_max": {"value": reflux * 2.5, "unit": "1"},
        })
    doc["description"] = "Rigorous ternary sequence with common product rates and purity specifications."
    return doc


def _impossible(candidate, problem, doc):
    """A flow bound is proof only for the specified cuts, never for all designs."""
    rates = {tuple(problem.components): problem.feed.molar_flow.value}
    units = {u["id"]: u for u in doc["units"]}
    for col in candidate.columns:
        top = units[col.unit]["specs"]["distillate_rate"]["value"]
        rates[tuple(col.distillate)] = top
        rates[tuple(col.bottoms)] = rates[tuple(col.distillate + col.bottoms)] - top
    for t in problem.targets:
        rate = rates[t.component,]
        fed = problem.feed.molar_flow.value * problem.feed.mole_fractions[t.component]
        if rate <= 0:
            continue  # leave malformed rates to OPD validation
        for name, required, bound in (("purity", t.purity, fed / rate), ("recovery", t.recovery, rate / fed)):
            if bound + 1e-12 < required:
                return Reason(code=name + "_not_reached", params={"component": t.component}, figures=[
                    Figure(quantity="required", value=required, unit="1", source=Source(kind="input", ref="problem.targets." + name)),
                    _figure("reached", bound, ref="synthesis.evaluate:_impossible (material upper bound)",
                            stream=candidate.products[t.component])])
    return None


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
    _, planned = _plan(problem)
    for t in problem.targets:
        stream = candidate.products[t.component]
        state = results["streams"][stream]
        x = state["mole_fractions"][t.component]
        rate = state["molar_flow"]["value"]
        fed = problem.feed.molar_flow.value * problem.feed.mole_fractions[t.component]
        product = Product(component=t.component, stream=stream, purity=_figure("purity", x, stream=stream),
                          recovery=_figure("recovery", x * rate / fed, stream=stream))
        products.append(product)
        goal = planned[t.component]
        figures.append(_figure("design_purity", goal, ref="synthesis.evaluate:_plan", stream=stream))
        # Non-neighbour leakage may change the middle cut. Never rank a
        # point off the common separation, even if all minima are met.
        if x < t.purity or product.recovery.value < t.recovery or abs(x - goal) > PURITY_TOLERANCE:
            uid = next(s["from"]["unit"] for s in doc["streams"] if s["id"] == stream)
            errors.append(Reason(code="not_converged", params={"unit": uid, "issue": "column_target_unreachable"}))
    return Rigorous(status="not_converged" if errors else "solved",
                    reasons=errors or [Reason(code="targets_met")], figures=figures, products=products, document=doc)


def _solve(candidate, problem, doc):
    impossible = _impossible(candidate, problem, doc)
    if impossible:
        return Rigorous(status="infeasible", reasons=[impossible])
    result = _load_engine("reference").simulate(doc)
    if not result.converged:
        issue = next(i for i in result.issues if i.severity == Severity.ERROR)
        unit = issue.target.id if issue.target and issue.target.id else candidate.columns[0].unit
        return Rigorous(status="not_converged", reasons=[Reason(code="not_converged", params={"unit": unit, "issue": issue.code})])
    return _assess(candidate, problem, result.document)


def _match(candidate, problem):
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
    delta = streams[middle.stream]["molar_flow"]["value"] * excess / slope
    target = problem.targets[2 if direct else 0]
    if delta >= streams[end.stream]["molar_flow"]["value"] * (1 - target.recovery / end.recovery.value):
        return result
    second = next(u for u in doc["units"] if u["id"] == candidate.columns[1].unit)
    second["specs"]["distillate_rate"]["value"] += delta if direct else -delta
    return _solve(candidate, problem, doc)


def evaluate(comparison: Comparison) -> Comparison:
    """Return a new comparison without dropping failed or screened-out candidates."""
    if comparison.halted:
        return comparison.model_copy(deep=True)
    problem = comparison.problem
    evaluated = []
    for c in comparison.candidates:
        if len(problem.components) != RIGOROUS_COMPONENTS:
            result = Rigorous(status="not_solved", reasons=[Reason(code="outside_rigorous_scope")])
        elif c.screening.status == "eliminated":
            result = Rigorous(status="not_solved", reasons=c.screening.reasons)
        elif c.screening.status != "kept":
            result = Rigorous()
        else:
            result = _match(c, problem)
        evaluated.append(c.model_copy(update={"rigorous": result, "cost": Cost(), "verdict": Verdict()}))
    return comparison.model_copy(update={"candidates": evaluated, "basis": None, "search": None})
