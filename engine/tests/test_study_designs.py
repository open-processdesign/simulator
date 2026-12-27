import copy
import json

import pytest

from opd_engine.adapters.study_steps import Steps
from opd_engine.models import Flowsheet
from test_optimize import ENGINE, HEATER_T, T_OUT, heater_doc, q, ref


def compare(goal, upper):
    doc = heater_doc({"temperature": q(330, "K")})
    doc["study"] = {"formulas": [{"id": "temp", "variables": {"t": T_OUT}, "expression": "t", "unit": "K"}]}
    original = copy.deepcopy(doc)
    request = {"objective": ref("formula", "temp"), "goal": goal, "compare_designs": True,
               "constraints": [{"observe": T_OUT, "upper": upper}],
               "variables": [{"variable": HEATER_T, "lower": 328, "upper": 332, "integer": True}]}
    steps = Steps(ENGINE)
    for i in range(9):
        reply = steps.advance(doc, "optimize", request)
        assert reply["solves"] == i + 1
        if not reply["paused"]:
            break
        assert "designs" not in reply
    assert doc == original
    return reply["designs"]


@pytest.mark.parametrize("goal,upper,expected", [
    ("minimize", 331, [328, 329, 330]), ("maximize", 331, [331, 330, 329]), ("maximize", 329, [329, 328]),
])
def test_download_round_trip(goal, upper, expected):
    designs = compare(goal, upper)
    assert [r["settings"][0]["value"]["value"] for r in designs] == expected
    assert len({r["document"]["name"] for r in designs}) == len(expected)
    for row in designs:
        project = json.loads(json.dumps(row["document"], allow_nan=False))
        Flowsheet.model_validate(project)
        assert "results" not in project and "optimize" not in project["study"]
        rerun = ENGINE.simulate(project)
        assert rerun.converged
        results = rerun.document["results"]
        assert results["study"]["formulas"][0]["value"] == row["objective"]
        assert results["streams"]["S2"]["temperature"] == row["constraints"][0]["actual"]
        assert row["constraints"][0]["upper"] == upper


def test_unrepeatable_runner_up_is_not_exported(monkeypatch):
    simulate = type(ENGINE).simulate
    calls = []

    def changed(self, doc):
        result = simulate(self, doc)
        value = doc["units"][1]["specs"]["temperature"]["value"]
        if value == 330 and not doc.get("study") and value in calls:
            result.document["results"]["streams"]["S2"]["temperature"]["value"] += 1
        calls.append(value)
        return result

    monkeypatch.setattr(type(ENGINE), "simulate", changed)
    designs = compare("maximize", 331)
    assert [r["objective"]["value"] for r in designs] == [331, 329]
