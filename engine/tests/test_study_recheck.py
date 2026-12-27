import pytest

from opd_engine.adapter import SimulationResult
from opd_engine.adapters.study_steps import Steps
from test_pareto import q, ref


class Repeat:
    def __init__(self, mode):
        self.mode = mode
        self.calls = []

    def validate(self, doc):
        return []

    def simulate(self, doc):
        assert "results" not in doc
        x = doc["units"][0]["specs"]["x"]["value"]
        repeated = x in self.calls
        self.calls.append(x)
        if self.mode == "failed" or (repeated and self.mode == "cold_failed"):
            return SimulationResult(False, doc)
        doc["results"] = {"units": {"U": {
            "loss": q(x + int(repeated and self.mode == "objective")),
            "limit": q(x + int(repeated and self.mode == "constraint")),
        }}}
        return SimulationResult(True, doc)


def run(mode):
    engine = Repeat(mode)
    steps = Steps(engine)
    doc = {"units": [{"id": "U", "specs": {"x": q(1)}}], "streams": [], "results": {"old": True}}
    ask = {"objective": ref("loss"), "goal": "minimize",
           "variables": [{"variable": ref("x"), "integer": True, "lower": 1, "upper": 3}],
           "constraints": [{"observe": ref("limit"), "lower": 0, "upper": 4}]}
    if mode == "conflict":
        ask["constraints"][0]["lower"] = 3.5
    for _ in range(5):
        reply = steps.advance(doc, "optimize", ask)
        if not reply["paused"]:
            return reply, engine.calls
        assert "optimum" not in reply
    pytest.fail("unexpected number of solves")


def test_cold_margins_and_bounds():
    result, calls = run("ok")
    assert calls == [1, 2, 3, 1]
    best = result["optimum"]
    assert best["margins"] == [{"observe": ref("limit"), "unit": "1", "lower": 1, "upper": 3}]
    assert best["variables"][0]["at_bound"] == "lower"
    assert best["range_check"] is None


@pytest.mark.parametrize("mode, reason", [
    ("objective", "not_reproduced"), ("constraint", "not_reproduced"),
    ("cold_failed", "no_solved_trial"), ("failed", "no_solved_trial"), ("conflict", "infeasible"),
])
def test_rejected_result_is_never_presented(mode, reason):
    reply, _ = run(mode)
    assert not reply["ok"] and reply["reason"] == reason
    assert "best" not in reply and "optimum" not in reply
    if mode == "conflict":
        assert reply["conflicts"] == [{"observe": ref("limit"), "side": "lower", "limit": 3.5, "actual": 3}]
        assert "U limit" in reply["detail"] and "0.5" in reply["detail"]


def test_rechecked_point_reports_extrapolation():
    from test_optimize import ENGINE, HEATER_T, T_OUT, heater_doc, ok

    doc = heater_doc({"temperature": q(1599, "K")})
    doc["study"] = {"optimize": {
        "objective": T_OUT, "goal": "maximize",
        "variables": [{"variable": HEATER_T, "integer": True, "lower": 1599, "upper": 1600}]}}
    point = ok(ENGINE.simulate(doc))["optimum"]
    assert point["variables"][0]["at_bound"] == "upper"
    assert any(row["used"][1] > row["range"][1] for row in point["range_check"]["outside"])
