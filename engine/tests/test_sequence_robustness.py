"""D988 arithmetic, coverage and trial control with small independent fixtures."""
import json
from copy import deepcopy

import pytest

from opd_engine import runtime
from opd_engine.synthesis import robustness as study
from opd_engine.synthesis.contract import Figure, Product, Reason, Rigorous, Source
from opd_engine.synthesis.evaluate import _design
from test_sequence_evaluate import case


def test_exact_price_equality_and_uncertainty_intervals():
    # At one hour, A uses 2 GJ of steam and B uses 1 GJ of steam and
    # 1 GJ of cooling at 5 USD/GJ. Equality is therefore 5 USD/GJ.
    load = 1e9 / 3600
    points = {"A": (study._Point({"steam": 2 * load}, 0, 15, []), "solved", []),
              "B": (study._Point({"steam": load, "cold": load}, 0, 10, []), "solved", [])}
    swept = study._sweep(points, {"steam": 1e-9, "cold": 5e-9}, 1, 0.10, (0, 10e-9), "steam")
    pair = swept["pairs"][0]
    assert pair["status"] == "turning_point"
    assert pair["equality"]["value"] == pytest.approx(5e-9)
    assert pair["equality"]["annual_costs"] == pytest.approx({"A": 10, "B": 10})
    assert pair["equality"]["lower_cost"] is None
    assert [x["lower_cost"] for x in pair["intervals"]] == ["A", None, "B"]
    for x in pair["band_edges"]:
        a, b = 2e9 * x, 5 + 1e9 * x
        assert abs(a-b) == pytest.approx(0.10 * (a*a+b*b)**0.5)
    assert study._snapshot(points, {"steam": 1e-9, "cold": 5e-9}, 1, 0.10)["frontier"] == ["A", "B"]
    assert study._snapshot(points, {"steam": 10e-9, "cold": 5e-9}, 1, 0.10)["frontier"] == ["B"]


def test_hour_sweep_capital_and_constant_or_missing_equality():
    points = {"A": (study._Point({"steam": 2/3600}, 10, 1, []), "solved", []),
              "B": (study._Point({"steam": 1/3600}, 20, None, ["steam"]), "solved", []),
              "C": (None, "not_solved", [])}
    sweep = study._sweep(points, {"steam": 1}, 8, 0, (0, 20))
    assert sweep["pairs"][0]["equality"]["value"] == pytest.approx(10)
    assert sweep["excluded"] == ["C"]
    assert study._sweep(points, {"steam": 1}, 8, 0, (0, 9))["pairs"][0]["status"] == "none_in_range"
    assert study._sweep(points, {"steam": 0}, 8, 0, (0, 20))["pairs"][0]["status"] == "constant_gap"
    report = study._snapshot(points, {"steam": 1}, 10, 0.1)
    assert report["frontier"] == ["A"]
    assert report["frontier_excluded"] == ["B", "C"]
    assert report["points"][1]["annual_utility_co2"] is None


def test_feed_bisects_evaluated_points_without_linear_interpolation():
    def nonlinear(flow):
        return {"pairs": [{"gap": flow**2 - 2}]}

    result = study._feed_search((1.0, 2.0), 24, nonlinear)
    assert result["status"] == "turning_point"
    assert result["equality"] == pytest.approx(2**0.5, abs=0.01)
    assert result["trials"][:3] == [
        {"value": value, **nonlinear(value)} for value in (1, 2, 1.5)]
    assert result["trials"][-1]["value"] == result["equality"]
    assert study._feed_search((1.0, 2.0), 2, nonlinear)["status"] == "budget_exhausted"
    assert study._feed_search((2.0, 3.0), 24, nonlinear)["status"] == "none_bracketed"


def test_feed_failure_and_discontinuity_do_not_return_a_root():
    def failed(flow):
        return {"pairs": [] if flow == 1.5 else [{"gap": flow - 1.5}]}

    assert study._feed_search((1.0, 2.0), 24, failed)["status"] == "trial_unresolved"
    jump = study._feed_search((1.0, 2.0), 24, lambda x: {"pairs": [{"gap": -100 if x < 1.5 else 100}]})
    assert jump["status"] == "budget_exhausted"
    assert jump["equality"] is None


def test_runtime_routes_trials_to_rigorous_solver_and_preserves_base(monkeypatch):
    example = case()
    problem = example.problem
    candidates = []
    for candidate in example.candidates:
        # Reuse the real column design and give it the shape of a saved solve.
        doc = _design(candidate, problem)
        fig = Figure(quantity="purity", value=0.99, unit="1", source=Source(kind="calculation", ref="fixture"))
        products = [Product(component=key, stream=value, purity=fig, recovery=fig)
                    for key, value in candidate.products.items()]
        rigorous = Rigorous(status="solved", document=doc, products=products, reasons=[Reason(code="targets_met")])
        candidates.append(candidate.model_copy(update={"rigorous": rigorous}))
    submitted = example.model_copy(update={"candidates": candidates}).to_dict()
    before = deepcopy(submitted)
    seen = []

    def rigorous(candidate, trial_problem, doc):
        flow = trial_problem.feed.molar_flow.value
        assert doc["streams"][0]["state"]["molar_flow"]["value"] == flow
        assert "results" not in doc
        original = candidate.rigorous.document["units"][1]["specs"]
        changed = doc["units"][1]["specs"]
        assert changed["distillate_rate"]["value"] == pytest.approx(
            original["distillate_rate"]["value"] * flow / problem.feed.molar_flow.value)
        assert changed["number_of_stages"] == original["number_of_stages"]
        seen.append((candidate.id, flow, doc["thermo"]["package"]))
        return candidate.rigorous.model_copy(update={"document": doc})

    def utility_plan(doc, _):
        return {"ok": True, "complete": True, "utilities": {"lp_steam": {"consumption": {"value": 100}}},
                "catalogue": {"lp_steam": {}}, "issues": []}

    monkeypatch.setattr(study, "_match", rigorous)
    monkeypatch.setattr(study, "utilities", utility_plan)
    flow = problem.feed.molar_flow.value
    report = runtime.sequence_robustness(submitted, {"feed_range": [0.9 * flow, 1.1 * flow],
                                                    "methods": [{"package": "SRK"}]})
    assert report["ok"], report
    assert submitted == before
    assert report["feed"]["status"] == "coincident_endpoints"
    assert report["base"]["frontier"] == []
    assert report["base"]["points"][0]["missing_emission_factors"] == ["lp_steam"]
    assert [trial[1] for trial in seen] == [0.9 * flow] * 2 + [1.1 * flow] * 2 + [flow] * 2
    assert all(trial[2] == "SRK" for trial in seen[-2:])
    json.dumps(report, allow_nan=False)
    for request in ({"prices": {"lp_steam": -1}}, {"prices": {"missing": 0}},
                    {"feed_range": [0, 1]}, {"hours_range": [2, 1]}, {"include_capital": True}):
        rejected = runtime.sequence_robustness(submitted, request)
        assert not rejected["ok"]
        assert rejected["issues"][0]["code"] == "invalid_option"

