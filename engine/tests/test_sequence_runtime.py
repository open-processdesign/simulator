"""The calls of the comparison screen for the rigorous part and the costs (T1376): `runtime.evaluate_sequences`, `cost_sequences`."""

import json

import pytest

pytest.importorskip("thermo")

from opd_engine import runtime
from test_sequence_evaluate import case

SETTINGS = {"operating_hours": 8000, "capital_charge": 0.2, "relative_uncertainty": 0.3}


@pytest.fixture(scope="module")
def solved():
    """One by one, as the screen asks for them."""
    comparison = case().to_dict()
    for k, candidate in enumerate(comparison["candidates"]):
        answer = json.loads(runtime.evaluate_sequences_json(json.dumps(comparison), json.dumps({"candidate": candidate["id"]})))
        assert answer["ok"] and answer["issues"] == []
        comparison = answer["comparison"]
        assert [c["rigorous"]["status"] != "not_run" for c in comparison["candidates"]] == [i <= k for i in range(len(comparison["candidates"]))]
    return comparison


def test_every_solved_alternative_opens_and_gives_its_numbers_again(solved):
    """What the user saves is the document without its results (web/src/state/persistence.ts)."""
    for candidate in solved["candidates"]:
        rigorous = candidate["rigorous"]
        assert rigorous["status"] == "solved"
        saved = json.loads(json.dumps({k: v for k, v in rigorous["document"].items() if k != "results"}))
        assert runtime.validate(saved) == []
        again = runtime.simulate(saved)
        assert again["converged"]
        streams = again["document"]["results"]["streams"]
        for product in rigorous["products"]:
            assert streams[product["stream"]]["mole_fractions"][product["component"]] == pytest.approx(product["purity"]["value"], rel=1e-9)
        for figure in rigorous["figures"]:
            if figure["quantity"] == "reboiler_duty":
                assert again["document"]["results"]["units"][figure["source"]["unit"]]["reboiler_duty"]["value"] == pytest.approx(figure["value"], rel=1e-9)


def test_costs_search_and_stop(solved):
    asked = []

    def stop(done):
        asked.append(done)
        return done == 1

    answer = json.loads(runtime.cost_sequences_json(json.dumps(solved), json.dumps({**SETTINGS, "budget": 5}), stop))
    assert answer["ok"]
    assert asked == [0, 1]  # one flowsheet, then stopped
    assert answer["comparison"]["search"] == {"budget": 5, "used": 1, "stopped": "user"}
    report = json.loads(runtime.sequence_report_json(json.dumps(answer["comparison"])))
    assert report["ok"] and {c["status"] for c in report["report"]["candidates"]} <= {"accepted", "rejected"}


def test_bad_input_is_an_issue(solved):
    for answer in (runtime.evaluate_sequences({"version": "0.1"}), runtime.evaluate_sequences(solved, {"candidate": "none"}),
                   runtime.cost_sequences(solved, {**SETTINGS, "capital_charge": 0}),
                   runtime.cost_sequences(solved, {})):
        assert not answer["ok"] and answer["comparison"] is None
        assert [i["code"] for i in answer["issues"]] == ["invalid_document"]
