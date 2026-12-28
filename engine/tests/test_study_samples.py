import copy
import json
from statistics import fmean

import pytest

from opd_engine.runtime import study_step_json
from opd_engine.uncertainty import UncertainInput, latin_hypercube
from test_optimize import ENGINE, HEATER_T, T_OUT, heater_doc, q, ref

FEED = ref("stream", "S1", "temperature")


def case():
    doc = heater_doc({"temperature": q(300, "K")})
    doc["study"] = {"formulas": [{"id": "lift", "expression": "(a-b)**2", "unit": "K2",
                                   "variables": {"a": T_OUT, "b": FEED}}]}
    ask = {"optimize": {"objective": ref("formula", "lift"), "goal": "minimize",
                        "variables": [{"variable": HEATER_T, "lower": 290, "upper": 310}]},
           "inputs": [{"variable": FEED, "distribution": "uniform", "lower": 305, "upper": 315}],
           "seed": 1, "samples": 10, "points": 3}
    return doc, ask


def step(doc, ask, offset):
    return json.loads(study_step_json(json.dumps(doc), json.dumps({"mode": "sample_grid",
                                                                  "request": ask, "offset": offset})))


def test_nominal_and_sampled_choices_against_independent_scan(monkeypatch):
    doc, ask = case()
    before = copy.deepcopy(doc)
    feed = UncertainInput.model_validate(ask["inputs"][0])
    draws = [feed.quantile(u) for u, in latin_hypercube(10, 1, 1)]
    expected = {}
    for design in (290, 300, 310):
        scores = []
        for temperature in [300, *draws]:
            result = ENGINE.simulate(heater_doc({"temperature": q(design, "K")}, temperature))
            assert result.converged
            states = result.document["results"]["streams"]
            scores.append((states["S2"]["temperature"]["value"] - states["S1"]["temperature"]["value"])**2)
        expected[design] = scores[0], fmean(scores[1:])
    calls = []
    simulate = type(ENGINE).simulate

    def count(self, point):
        calls.append(1)
        return simulate(self, point)

    monkeypatch.setattr(type(ENGINE), "simulate", count)
    for i in range(33):
        report = step(doc, ask, i)
        assert report["solves"] == len(calls) == i + 1
        assert report["paused"] == (i < 32)
        assert len(report["sample_grid"]["rows"]) == (i + 1) // 11
    grid = report["sample_grid"]
    assert grid["nominal"]["setting"]["value"] == 300
    assert grid["robust"]["setting"]["value"] == 310
    for row in grid["rows"]:
        assert (row["nominal"], row["mean"]) == pytest.approx(expected[row["setting"]["value"]])
    assert before == doc


def test_one_constraint_miss_disqualifies_the_design():
    doc, ask = case()
    ask["optimize"]["constraints"] = [{"observe": T_OUT, "upper": 305}]
    for i in range(33):
        report = step(doc, ask, i)
    assert report["sample_grid"]["robust"]["setting"]["value"] == 300
    assert report["sample_grid"]["rows"][-1]["mean"] is None


def test_refuse_overlapping_inputs_and_excess_budget():
    doc, ask = case()
    assert not step(doc, {**ask, "points": 25}, 0)["ok"]
    ask["inputs"][0]["variable"] = HEATER_T
    assert not step(doc, ask, 0)["ok"]


def test_failed_sample_never_becomes_a_smaller_average(monkeypatch):
    from opd_engine.adapter import SimulationResult

    doc, ask = case()
    assert step(doc, ask, 0)["paused"]
    monkeypatch.setattr(type(ENGINE), "simulate", lambda self, point: SimulationResult(False, point))
    reply = step(doc, ask, 1)
    assert not reply["paused"] and not reply["ok"] and reply["solves"] == 2
    assert "sample_grid" not in reply
