"""T1374. Economic assumptions here are test inputs only."""
import pytest

pytest.importorskip("thermo")

from opd_engine.synthesis import evaluate
from opd_engine.synthesis.contract import Comparison
from opd_engine.synthesis.report import report
from test_sequence_evaluate import case

SETTINGS = dict(operating_hours=8000, capital_charge=0.2, relative_uncertainty=0.1)


@pytest.fixture(scope="module")
def solved():
    return evaluate.evaluate(case().model_copy(update={"origin": "fixture"}))


def test_cost_and_basis(solved):
    priced = evaluate.cost_and_search(solved, **SETTINGS)
    assert not solved.basis
    assert priced.to_dict() == evaluate.cost_and_search(solved, **SETTINGS).to_dict()
    assert report(Comparison.model_validate(priced.to_dict()))["origin"] == "fixture"
    assert priced.search.used == 0
    assert priced.basis.cost_index.value == 397 and priced.basis.cost_year == 2001
    assert priced.basis.utility_prices and priced.basis.operating_hours.value == 8000
    for candidate in priced.candidates:
        cost = candidate.cost
        assert cost.status == "costed"
        values = {f.quantity: f.value for f in cost.figures}
        assert sum(f.quantity == "column_diameter" and f.value > 0 for f in cost.figures) == 2
        assert cost.annual_cost.value == pytest.approx(values["total_module_cost"] * 0.2 + values["utility_cost"])
        assert cost.uncertainty.value == pytest.approx(0.1 * cost.annual_cost.value)
        assert all(f.source.ref for f in cost.figures)


def test_stop_retains_best_and_counts_solutions(solved):
    base = evaluate.cost_and_search(solved, **SETTINGS)
    once = evaluate.cost_and_search(solved, budget=1, **SETTINGS)
    assert once.search.used == 1 and once.search.stopped == "budget"
    assert all(a.cost.annual_cost.value <= b.cost.annual_cost.value for a, b in zip(once.candidates, base.candidates))
    stop = iter([False, True])
    interrupted = evaluate.cost_and_search(solved, budget=8, stop=lambda: next(stop), **SETTINGS)
    assert interrupted.search.used == 1 and interrupted.search.stopped == "user"
    assert interrupted.candidates == once.candidates


def test_missing_size_never_receives_a_cost(solved, monkeypatch):
    monkeypatch.setattr(evaluate, "hydraulics", lambda *a: {"ok": False})
    incomplete = evaluate.cost_and_search(solved, **SETTINGS)
    assert len(incomplete.candidates) == 2
    for c in incomplete.candidates:
        assert c.cost.status == "incomplete" and c.cost.annual_cost is None
        assert c.cost.reasons[0].code == "cost_incomplete"


def test_failed_moves_consume_budget_without_losing_incumbent(solved, monkeypatch):
    from opd_engine.synthesis.contract import Reason, Rigorous
    failure = Rigorous(status="not_converged", reasons=[
        Reason(code="not_converged", params={"unit": "T-1", "issue": "column_not_converged"})])
    monkeypatch.setattr(evaluate, "_solve", lambda *args: failure)
    new = evaluate.cost_and_search(solved, budget=2, **SETTINGS)
    assert new.search.used == 2
    for saved, candidate in zip(solved.candidates, new.candidates):
        assert candidate.rigorous == saved.rigorous
        assert candidate.cost.status == "costed"
        assert next(f.value for f in candidate.cost.figures if f.quantity == "unsuccessful_trials") == 1


def test_immediate_stop_and_missing_prices(solved, monkeypatch):
    monkeypatch.setattr(evaluate, "_solve", lambda *args: pytest.fail("unexpected solve"))
    stopped = evaluate.cost_and_search(solved, budget=3, stop=lambda: True, **SETTINGS)
    assert stopped.search.used == 0 and stopped.search.stopped == "user"
    assert all(c.cost.status == "costed" for c in stopped.candidates)
    monkeypatch.setattr(evaluate, "utilities", lambda *args: {"complete": False, "loads": []})
    assert all(c.cost.status == "incomplete" for c in evaluate.cost_and_search(solved, **SETTINGS).candidates)


@pytest.mark.parametrize("bad", [{"budget": -1}, {"budget": 0.5}, {"capital_charge": 0},
                                 {"relative_uncertainty": float("nan")}, {"operating_hours": 9000}])
def test_invalid_basis_and_budget(solved, bad):
    with pytest.raises(ValueError):
        evaluate.cost_and_search(solved, **(SETTINGS | bad))
