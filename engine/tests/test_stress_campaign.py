"""The stress campaign notices what it is made for (T545). The campaign itself runs every week."""

import copy
import json

import pytest

pytest.importorskip("thermo")

import stress_campaign as campaign
from opd_engine import runtime

DRUM = campaign.ROOT / "examples" / "flash-drum.opd.json"
BUDGETS = json.loads(campaign.BUDGETS.read_text(encoding="utf-8"))


def test_the_same_problem_counts_once():
    doc = json.loads(DRUM.read_text(encoding="utf-8"))
    turned = copy.deepcopy(doc)
    turned["units"].reverse()
    turned["name"] = "another name"
    warmer = copy.deepcopy(doc)
    warmer["thermo"]["package"] = "SRK" if doc["thermo"]["package"] != "SRK" else "PR"
    assert campaign.problem(turned) == campaign.problem(doc) != campaign.problem(warmer)
    assert campaign.problem(doc, "newton") != campaign.problem(doc)


def test_a_sound_flowsheet_has_no_defect():
    row = campaign.flowsheet(str(DRUM), 1, 0.1, 0)
    assert row["broken"] == [] and row["runs"] >= len(row["problems"]) > 1


def test_an_answer_that_changes_between_runs_is_a_defect(monkeypatch):
    original, calls = runtime.simulate, []

    def drifting(doc, *arguments, **options):
        answer = original(doc, *arguments, **options)
        calls.append(1)
        answer["document"]["results"]["streams"]["S2"]["temperature"]["value"] += 1e-9 * len(calls)
        return answer

    monkeypatch.setattr(runtime, "simulate", drifting)
    assert "the second solution differs from the first" in campaign.flowsheet(str(DRUM), 0, 0.1, 0)["broken"]


def test_calculator_answers_are_compared_to_the_last_digit():
    first = {0: '{"a": 1.0}', 2: '{"a": 2.0}'}
    assert campaign.compare_answers(["x", "y", "z"], first, dict(first)) == []
    assert campaign.compare_answers(["x", "y", "z"], first, first | {2: '{"a": 2.0000000000000004}'}) == ["z, request 2: the answers of equal requests differ"]


def test_observed_order():
    exact = 3.0
    assert campaign.observed_order([exact + 0.5 / n**2 for n in (10, 20, 40)]) == pytest.approx(2.0)
    assert campaign.observed_order([exact + 0.5 / n for n in (10, 20, 40)]) == pytest.approx(1.0)


def test_budgets_grow_with_the_plant_and_are_enforced():
    limits = BUDGETS["native"]
    assert [b["units"] for b in limits] == sorted(b["units"] for b in limits)
    assert campaign.over_budget({"units": 24, "seconds": 2.5, "memory": 234}, BUDGETS) == []
    assert len(campaign.over_budget({"units": 24, "seconds": 11, "memory": 600}, BUDGETS)) == 2
