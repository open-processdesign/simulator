import copy
import json

import pytest

from opd_engine.runtime import study_step_json, uncertainty
from opd_engine.pareto import optimize_pareto
from test_optimize import DUTY, HEATER_T, T_OUT, heater_doc, q, ENGINE, ok


@pytest.mark.parametrize("mode", ["optimize", "pareto", "uncertainty"])
def test_continue(mode, monkeypatch):
    doc = heater_doc({"temperature": q(330, "K")})
    original = copy.deepcopy(doc)
    v = {"variable": HEATER_T, "lower": 325, "upper": 335}
    if mode == "optimize":
        ask = {"variables": [v], "objective": DUTY, "goal": "minimize"}
        expected = ok(ENGINE.simulate({**doc, "study": {"optimize": ask}}))
    elif mode == "pareto":
        ask = {"variables": [v], "objectives": [{"objective": DUTY},
               {"objective": T_OUT, "goal": "maximize"}], "divisions": 2, "max_solutions": 12}
        expected = optimize_pareto(doc, ask)
    else:
        ask = {"inputs": [dict(v, distribution="uniform")], "outputs": [DUTY], "samples": 10}
        expected = uncertainty(doc, ask)
    calls = []
    simulate = type(ENGINE).simulate

    def counted(self, point):
        calls.append(point)
        return simulate(self, point)

    monkeypatch.setattr(type(ENGINE), "simulate", counted)
    for offset in range(200):
        payload = json.dumps(dict(mode=mode, request=ask, offset=offset))
        result = json.loads(study_step_json(json.dumps(doc), payload))
        assert len(calls) == offset + 1 == result["solves"]
        if not result["paused"]:
            break
        if offset == 1:
            with pytest.raises(ValueError, match="changed"):
                study_step_json("{}", payload)
    assert offset > 0 and result["ok"] and not result["paused"], result
    assert {key: result[key] for key in expected} == expected
    assert doc == original
