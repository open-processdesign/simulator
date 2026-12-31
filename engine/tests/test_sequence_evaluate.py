"""T1373: generated cases, with the ordinary OPD solver as a replay check."""
import pytest

pytest.importorskip("thermo")

from opd_engine import runtime
from opd_engine.synthesis import evaluate
from opd_engine.synthesis.contract import Comparison
from opd_engine.synthesis.screening import screen
from opd_engine.synthesis.sequences import generate
from test_screening import FEEDS


def case(index=0):
    data = FEEDS[index]
    return screen(generate(data["document"], data["request"]))


def test_four_component_plan_closes_with_unequal_feeds():
    from test_sequences import case as alkane

    document, request = alkane(4, purity=0.5, recovery=0.9)
    components = list(request["feed"]["mole_fractions"])
    feeds = [10, 20, 30, 40]
    request["feed"]["mole_fractions"] = dict(zip(components, [f / 100 for f in feeds]))
    problem = generate(document, request).problem
    rates, purities = evaluate._plan(problem)

    assert list(rates) == list(purities) == components
    # Each end component can lose up to 10% to one neighbour and each
    # interior component up to 5% per neighbour, with the D977 margin.
    expected_own = [9.001, 18.002, 27.003, 36.004]
    expected_rates = [10, 20.4995, 31.998, 37.5025]
    assert list(rates.values()) == pytest.approx(expected_rates)
    assert sum(rates.values()) == pytest.approx(sum(feeds))
    for t, fed, own in zip(problem.targets, feeds, expected_own):
        assert purities[t.component] * rates[t.component] == pytest.approx(own)
        assert purities[t.component] >= t.purity
        assert own / fed >= t.recovery


def test_four_component_rate_correction_handles_both_signs_and_two_misses():
    from opd_engine.synthesis.contract import Product, Reason, Rigorous
    from test_sequences import case as alkane

    comparison = generate(*alkane(4))
    problem = comparison.problem
    a, b, c, d = problem.components
    candidate = next(row for row in comparison.candidates if row.columns[0].distillate == [a, b])
    doc = evaluate._design(candidate, problem)
    rates, planned = evaluate._plan(problem)
    offsets = {a: 0, b: 1e-3, c: 0, d: -1e-3}
    products = [
        Product(component=component, stream=stream,
                purity=evaluate._figure("purity", planned[component] + offsets[component]),
                recovery=evaluate._figure("recovery", 0.98))
        for component, stream in candidate.products.items()
    ]
    states = {product.stream: {"molar_flow": {"value": rates[product.component]}} for product in products}
    result = Rigorous(status="not_converged", products=products, document={"results": {"streams": states}},
                      reasons=[Reason(code="not_converged",
                                      params={"unit": candidate.columns[1].unit,
                                              "issue": "column_target_unreachable"})])
    corrected = evaluate._correct(candidate, problem, doc, result)
    original_units = {u["id"]: u for u in doc["units"]}
    corrected_units = {u["id"]: u for u in corrected["units"]}
    root = candidate.columns[0].unit
    assert corrected_units[root] == original_units[root]
    for column in candidate.columns[1:]:
        light, heavy = column.distillate[0], column.bottoms[0]
        old = original_units[column.unit]["specs"]["distillate_rate"]["value"]
        new = corrected_units[column.unit]["specs"]["distillate_rate"]["value"]
        # The rate shift must bring the floating purity to plan in the
        # first-order balance used for the trial, keeping the sibling purity fixed.
        gained = old - new
        own = rates[heavy] * (planned[heavy] + offsets[heavy]) + gained * (1 - planned[light])
        assert own / (rates[heavy] + gained) == pytest.approx(planned[heavy], abs=1e-12)
        assert gained * offsets[heavy] > 0


def test_equal_separation_and_editable_columns():
    before = case()
    after = evaluate.evaluate(before)
    assert all(c.rigorous.status == "not_run" for c in before.candidates)
    assert len(after.candidates) == 2
    Comparison.model_validate(after.to_dict())
    purities = []
    for c in after.candidates:
        r = c.rigorous
        assert r.status == "solved", r.reasons
        doc = {k: v for k, v in r.document.items() if k != "results"}
        replay = runtime.simulate(doc)
        assert replay["converged"]
        results = replay["document"]["results"]
        for balance in [results["balance"]["overall"], *results["balance"]["units"].values()]:
            for key in ("mass_error", "energy_error"):
                assert abs(balance[key]["value"]) < 1e-5
        assert len(r.products) == 3
        for product in r.products:
            assert product.stream == c.products[product.component]
            stream = results["streams"][product.stream]
            x = stream["mole_fractions"][product.component]
            assert product.purity.value == pytest.approx(x)
            assert product.recovery.value == pytest.approx(x * stream["molar_flow"]["value"] / (100/3))
            assert x >= 0.98 and product.recovery.value >= 0.98
        purities.append([p.purity.value for p in r.products])
        # Even if specifications are met, an open balance prevents ranking.
        replay["document"]["results"]["balance"]["overall"]["energy_error"]["value"] = 0.01
        failed = evaluate._assess(c, after.problem, replay["document"])
        assert failed.status == "not_converged"
        assert failed.reasons[0].code == "balance_not_closed"
    assert purities[0] == pytest.approx(purities[1], abs=1e-5)


@pytest.mark.parametrize("size", [3, 4])
def test_target_reuse_is_scoped_to_sequence_comparison(monkeypatch, size):
    from opd_engine.adapters import reference
    from opd_engine.synthesis.contract import Rigorous
    from test_sequences import case as alkane

    comparison = case() if size == 3 else screen(generate(*alkane(size)))
    stores = []

    def inspect_cache(*args):
        stores.append(reference._column_target_cache.get())
        return Rigorous()

    monkeypatch.setattr(evaluate, "_solve", inspect_cache)
    evaluate.evaluate(comparison)
    assert stores and stores[0] is not None
    assert all(store is stores[0] for store in stores)
    assert reference._column_target_cache.get() is None
    first = stores[0]
    stores.clear()
    evaluate.evaluate(comparison)
    assert stores and stores[0] is not first


def test_reused_targets_preserve_first_sequence_ranking(monkeypatch):
    from contextlib import nullcontext

    from opd_engine.adapters import reference
    from opd_engine.synthesis.report import judge

    comparison = case()
    settings = dict(operating_hours=8000, capital_charge=0.2, relative_uncertainty=0.1)
    calculate = reference.solve_column
    calls = 0

    def counted(*args, **kwargs):
        nonlocal calls
        calls += 1
        return calculate(*args, **kwargs)

    def ranking():
        return judge(evaluate.cost_and_search(evaluate.evaluate(comparison), **settings)).to_dict()

    monkeypatch.setattr(reference, "solve_column", counted)
    reuse = ranking()
    reused_calls = calls
    calls = 0
    monkeypatch.setattr(reference, "reuse_column_targets", nullcontext)
    cold = ranking()
    assert calls - reused_calls == 12
    assert reuse == cold


@pytest.mark.parametrize("flow,code", [(10, "recovery_not_reached"), (50, "purity_not_reached")])
def test_component_balance_proves_impossible_at_fixed_product_flow(flow, code):
    comparison = case().model_copy(update={"origin": "fixture"})
    c = comparison.candidates[0]
    doc = evaluate._design(c, comparison.problem)
    next(u for u in doc["units"] if u["id"] == "T-1")["specs"]["distillate_rate"]["value"] = flow
    result = evaluate._solve(c, comparison.problem, doc)
    assert result.status == "infeasible"
    reason = result.reasons[0]
    assert reason.code == code
    assert reason.figures[1].value == pytest.approx(min(100/3/flow, flow/(100/3)))


def test_unsolved_never_eliminated(monkeypatch):
    from opd_engine.adapter import Issue, Severity, SimulationResult
    from opd_engine.synthesis.report import judge

    data = case().model_copy(update={"origin": "fixture"})

    class Failure:
        def simulate(self, doc):
            return SimulationResult(False, doc, [Issue(Severity.ERROR, "column_not_converged", "issues.column_not_converged")])

    monkeypatch.setattr(evaluate, "_load_engine", lambda _: Failure())
    after = judge(evaluate.evaluate(data))
    assert len(after.candidates) == 2
    for c in after.candidates:
        assert c.rigorous.status == "not_converged" and c.verdict.status == "undecided"
        assert c.rigorous.reasons[0].params["issue"] == "column_not_converged"


def test_only_kept_ternary_candidates_and_no_halted_runs(monkeypatch):
    from test_screening import comparison
    from test_sequences import case as alkane
    halted = screen(comparison("NRTL", 101325, "methanol", "ethanol", "water"))
    assert halted.halted
    big = screen(generate(*alkane(6)))
    data = case(1)
    data.candidates = [c for c in data.candidates if c.screening.status == "eliminated"]
    assert data.candidates
    monkeypatch.setattr(evaluate, "_load_engine", lambda _: pytest.fail("unexpected solve"))
    assert evaluate.evaluate(halted) == halted
    assert all(c.rigorous.status == "not_solved" for c in evaluate.evaluate(big).candidates)
    assert evaluate.evaluate(data).candidates[0].rigorous.status == "not_solved"


@pytest.mark.parametrize("seconds_per_attempt, rounds", [(11, 1), (0, 3)])
def test_four_component_round_robin_and_budget(monkeypatch, seconds_per_attempt, rounds):
    from opd_engine.synthesis.contract import Reason, Rigorous, Screening
    from test_sequences import case as alkane

    comparison = generate(*alkane(4))
    for candidate in comparison.candidates:
        candidate.screening = Screening(status="eliminated", reasons=[Reason(
            code="clearly_worse", params={"best": "SEQ-1"}, figures=[
                evaluate._figure(name, 1.0) for name in
                ("screening_measure", "best_measure", "screening_error")])])
    visits = []

    def solve(candidate, problem, doc):
        visits.append(candidate.id)
        units = {u["id"]: u for u in doc["units"]}
        rates, purities = evaluate._plan(problem)
        for col in candidate.columns:
            unit = units[col.unit]
            assert unit["type"] == "distillation_column"
            assert unit["specs"]["distillate_rate"]["value"] == pytest.approx(
                sum(rates[c] for c in col.distillate))
            if len(col.distillate) == 1:
                assert unit["options"]["column_target_product"] == "distillate"
                assert unit["specs"]["column_target_fraction"]["value"] == purities[col.distillate[0]]
            elif len(col.bottoms) == 1:
                assert unit["options"]["column_target_product"] == "bottoms"
                assert unit["specs"]["column_target_fraction"]["value"] == purities[col.bottoms[0]]
            else:
                assert unit["options"]["column_target_component"] == problem.components[1]
                assert 0 < unit["specs"]["column_target_fraction"]["value"] < 0.51
        return Rigorous(status="not_converged", reasons=[Reason(
            code="not_converged", params={"unit": "T-1", "issue": "column_target_unreachable"})])

    monkeypatch.setattr(evaluate, "_solve", solve)
    # Isolate the scheduler from the rate correction and supply three trials.
    monkeypatch.setattr(evaluate, "_correct", lambda candidate, problem, doc, result: doc)
    monkeypatch.setattr(evaluate, "monotonic", lambda: seconds_per_attempt * len(visits))
    answer = evaluate.evaluate(comparison)
    Comparison.model_validate(answer.to_dict())
    assert visits == [c.id for c in comparison.candidates] * rounds
    assert all(c.validation == "not_validated" and c.rigorous.status == "not_converged"
               for c in answer.candidates)
    assert all(any(f.quantity == "attempts" and f.value == rounds for f in c.rigorous.figures)
               for c in answer.candidates)


def test_five_component_common_design_and_screening_budget(monkeypatch):
    from opd_engine.synthesis.contract import Reason, Rigorous, Screening
    from test_sequences import case as alkane

    comparison = generate(*alkane(5))
    problem = comparison.problem
    rates, pure, losses = evaluate._allocation(problem)
    assert len(comparison.candidates) == 14
    for i, candidate in enumerate(comparison.candidates):
        assert len(candidate.columns) == 4
        score = evaluate._figure("screening_measure", 14 - i)
        if i == 0:
            candidate.screening = Screening(status="kept", reasons=[Reason(
                code="screening_not_possible", params={"issue": "diagram_no_equilibrium"})])
        elif i == 1:
            candidate.screening = Screening(status="eliminated", figures=[score], reasons=[Reason(
                code="clearly_worse", params={"best": "SEQ-14"}, figures=[
                    score, evaluate._figure("best_measure", 1), evaluate._figure("screening_error", 0.3)])])
        else:
            candidate.screening = Screening(status="kept", figures=[score], reasons=[Reason(
                code="best_of_screening", figures=[score])])
        units = {u["id"]: u for u in evaluate._design(candidate, problem)["units"]}
        for col in candidate.columns:
            unit = units[col.unit]
            top = [problem.components.index(c) for c in col.distillate]
            distillate_rate = sum(rates[k] for k in top)
            assert unit["specs"]["distillate_rate"]["value"] == pytest.approx(distillate_rate)
            if len(top) == 1:
                k, product = top[0], "distillate"
                expected = pure[k] / rates[k]
            elif len(col.bottoms) == 1:
                k, product = problem.components.index(col.bottoms[0]), "bottoms"
                expected = pure[k] / rates[k]
            else:
                k, product = top[-1], "distillate"
                expected = (pure[k] + losses[k - 1][1]) / distillate_rate
            assert unit["options"]["column_target_product"] == product
            assert unit["options"]["column_target_component"] == problem.components[k]
            assert unit["specs"]["column_target_fraction"]["value"] == pytest.approx(expected)

    visits = []

    def solve(candidate, problem, doc):
        visits.append(candidate.id)
        return Rigorous(status="not_converged", reasons=[Reason(
            code="not_converged", params={"unit": "T-1", "issue": "column_target_unreachable"})])

    monkeypatch.setattr(evaluate, "_solve", solve)
    monkeypatch.setattr(evaluate, "monotonic", lambda: 4 * len(visits))
    evaluate.evaluate(comparison)
    assert visits == [f"SEQ-{i}" for i in range(14, 2, -1)] + ["SEQ-1", "SEQ-2"]
    visits.clear()
    monkeypatch.setattr(evaluate, "monotonic", lambda: 30 * len(visits))
    answer = evaluate.evaluate(comparison)
    assert visits == ["SEQ-14", "SEQ-13"]
    assert [c.id for c in answer.candidates] == [c.id for c in comparison.candidates]
    for candidate in answer.candidates[:-2]:
        assert candidate.validation == "not_validated"
        result = candidate.rigorous
        assert result.status == "not_solved" and result.reasons[0].code == "budget_used"
        assert not result.products and result.document is None
        assert {f.quantity: f.value for f in result.figures}["attempts"] == 0


def test_close_boilers_match_middle_purity_even_when_recoveries_differ():
    data = evaluate.evaluate(case(13))
    left, right = (c.rigorous for c in data.candidates)
    assert left.status == right.status == "solved"
    for a, b, t in zip(left.products, right.products, data.problem.targets):
        assert a.purity.value == pytest.approx(b.purity.value, abs=1e-5)
        assert min(a.purity.value, b.purity.value) >= t.purity
        assert min(a.recovery.value, b.recovery.value) >= t.recovery
    assert abs(left.products[1].recovery.value - right.products[1].recovery.value) > 1e-5
