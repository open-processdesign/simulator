import json

import pytest

from opd_engine.adapter import SimulationResult
from opd_engine.pareto import optimize_pareto


def ref(field, kind="unit", id_="U"):
    return {"kind": kind, "id": id_, "field": field}


def q(value, unit="1"):
    return {"value": value, "unit": unit}


def check_front(result):
    assert result["ok"], result
    signs = [1 if obj["goal"] == "minimize" else -1 for obj in result["objectives"]]
    objectives = [tuple(sign * q["value"] for sign, q in zip(signs, point["objectives"]))
                  for point in result["points"]]
    assert len(objectives) == len(set(objectives))
    for first in objectives:
        for second in objectives:
            assert first == second or any(a > b for a, b in zip(first, second))
    json.dumps(result, allow_nan=False)


def test_known_front_with_constraints_and_failed_trial(monkeypatch):
    from opd_engine import pareto

    class Stub:
        calls = 0

        def simulate(self, doc):
            self.calls += 1
            x = doc["units"][0]["specs"]["x"]["value"]
            if x < 0.15:
                return SimulationResult(False, doc)
            # On [1/4, 3/4], x**2 increases and (1-x)**2 decreases.
            # Both ends and x=1/2 are non-dominated. The symmetric squared
            # objectives have their nearest scaled point to the ideal at 1/2.
            doc["results"] = {"units": {"U": {"a": q(x*x), "b": q((1-x)**2), "x": q(x)}}}
            return SimulationResult(True, doc)

    stub = Stub()
    monkeypatch.setattr(pareto, "_load_engine", lambda _: stub)
    doc = {"units": [{"id": "U", "specs": {"x": q(0.5)}}], "streams": []}
    ask = {"variables": [{"variable": ref("x"), "lower": 0, "upper": 1}],
           "constraints": [{"observe": ref("x"), "lower": 0.25, "upper": 0.75}],
           "objectives": [{"objective": ref("a")}, {"objective": ref("b")}]}
    result = optimize_pareto(doc, ask)
    check_front(result)
    assert result["solutions"] == stub.calls
    assert result["failed_points"][0]["reason"]
    assert len(result["points"]) > 3
    assert [q["value"] for q in result["ideal"]] == pytest.approx([0.0625, 0.0625], abs=2e-5)
    assert [q["value"] for q in result["nadir"]] == pytest.approx([0.5625, 0.5625], abs=5e-5)
    assert result["knee"]["variables"][0]["value"] == pytest.approx(0.5, abs=2e-5)
    before = stub.calls
    limited = optimize_pareto(doc, {**ask, "max_solutions": 6})
    assert limited["limit_reached"]
    assert limited["solutions"] == stub.calls - before == 6
    check_front(limited)


def test_three_objectives_in_both_directions(monkeypatch):
    from opd_engine import pareto

    class Stub:
        def simulate(self, doc):
            x = doc["units"][0]["specs"]["x"]["value"]
            doc["results"] = {"units": {"U": {"a": q(x), "b": q(x), "c": q((x - 0.5)**2)}}}
            return SimulationResult(True, doc)

    monkeypatch.setattr(pareto, "_load_engine", lambda _: Stub())
    doc = {"units": [{"id": "U", "specs": {"x": q(0.5)}}], "streams": []}
    result = optimize_pareto(doc, {"variables": [{"variable": ref("x"), "lower": 0, "upper": 1}],
                                   "objectives": [{"objective": ref("a")}, {"objective": ref("b"), "goal": "maximize"},
                                                  {"objective": ref("c")}]})
    check_front(result)
    assert not result["failed_runs"]
    assert [q["value"] for q in result["ideal"]] == pytest.approx([0, 1, 0])


def test_real_heater_front():
    from test_reference_adapter import heater_doc

    doc = heater_doc({"temperature": q(330, "K")})
    result = optimize_pareto(doc, {
        "variables": [{"variable": ref("temperature", id_="H-1"), "lower": 325, "upper": 335}],
        "objectives": [{"objective": ref("duty", id_="H-1")},
                       {"objective": ref("temperature", "stream", "S2"), "goal": "maximize"}],
        "divisions": 2, "max_solutions": 65,
    })
    check_front(result)
    assert len(result["points"]) > 2
    assert result["ideal"][1] == {"value": pytest.approx(335), "unit": "K"}
    assert result["nadir"][1]["value"] == pytest.approx(325)
    assert doc["units"][1]["specs"]["temperature"]["value"] == 330


def test_solution_limit_counts_adjust_iterations(monkeypatch):
    from opd_engine import pareto

    class Stub:
        calls = 0

        def simulate(self, doc):
            self.calls += 1
            specs = doc["units"][0]["specs"]
            x, y = specs["x"]["value"], specs["y"]["value"]
            doc["results"] = {"units": {"U": {"a": q(x), "b": q(1 - x), "delta": q(y - x)}}}
            return SimulationResult(True, doc)

    stub = Stub()
    monkeypatch.setattr(pareto, "_load_engine", lambda _: stub)
    doc = {"units": [{"id": "U", "specs": {"x": q(0.5), "y": q(0.5)}}], "streams": [],
           "study": {"adjust": [{"variable": ref("y"), "observe": ref("delta"), "target": q(0),
                                 "lower": 0, "upper": 2}]}}
    ask = {"variables": [{"variable": ref("x"), "lower": 0, "upper": 1}],
           "objectives": [{"objective": ref("a")}, {"objective": ref("b")}], "max_solutions": 3}
    result = optimize_pareto(doc, ask)
    check_front(result)
    assert result["solutions"] == stub.calls == 3
    assert result["limit_reached"]
    assert len(result["points"]) == 1


def test_bad_input():
    result = optimize_pareto(None, {"objectives": []})
    assert not result["ok"]
    assert result["issues"][0]["code"] == "invalid_study"
    json.dumps(result, allow_nan=False)
