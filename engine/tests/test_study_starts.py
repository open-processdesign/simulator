"""Analytic two-well objectives on dissimilar input scales."""

import pytest

from opd_engine.adapter import SimulationResult
from opd_engine.adapters.study import StudyError, StudyRunner
from opd_engine.models import Study
from test_pareto import q, ref


def search(starts, seed, dimensions):
    visited = []
    widths = {"x": 1e6, "y": 1e-3}
    doc = {"units": [{"id": "U", "specs": {k: q(w / 2) for k, w in widths.items()}}], "streams": []}
    spec = Study.model_validate({"optimize": {
        "objective": ref("loss"), "goal": "minimize",
        "variables": [{"variable": ref(k), "lower": 0, "upper": widths[k]} for k in "xy"[:dimensions]],
        "constraints": [{"observe": ref("limit"), "upper": 9e5}],
    }})

    def simulate(point):
        x, y = (point["units"][0]["specs"][k]["value"] / w for k, w in widths.items())
        visited.append((x, y))
        # Nonnegative, with a unique zero at x=.84 (and y=.76 in 2D).
        distance = lambda a, b: (x - a)**2 + ((y - b)**2 if dimensions == 2 else 0)
        loss = min(distance(.2 if dimensions == 1 else .5, .5) + .0001, distance(.84, .76))
        point["results"] = {"units": {"U": {"loss": q(loss), "limit": q(x * widths["x"])}}}
        return SimulationResult(True, point)

    _, result = StudyRunner(doc, spec, starts=starts, seed=seed).run(simulate)
    return result["optimum"], visited


@pytest.mark.parametrize("dimensions", [1, 2])
def test_repeatable_search(dimensions):
    best, path = search(4, 0, dimensions)
    assert (best, path) == search(4, 0, dimensions)
    assert path != search(4, 1, dimensions)[1]
    assert best["objective"]["value"] <= 1e-10
    assert best["objective"]["value"] < search(1, 0, dimensions)[0]["objective"]["value"]


@pytest.mark.parametrize("starts,seed", [(0, 1), (33, 1), (1, 1.5)])
def test_invalid_search(starts, seed):
    with pytest.raises(StudyError):
        search(starts, seed, 1)


def test_seeded_resume_matches_uninterrupted():
    from opd_engine.adapters.study_steps import Steps
    from test_optimize import ENGINE, DUTY, HEATER_T, heater_doc

    doc = heater_doc({"temperature": q(330, "K")})
    request = {"objective": DUTY, "goal": "minimize",
               "variables": [{"variable": HEATER_T, "lower": 325, "upper": 335}]}
    runner = StudyRunner(doc, Study.model_validate({"optimize": request}), starts=2, seed=4)
    _, expected = runner.run(ENGINE.simulate)
    steps = Steps(ENGINE)
    for _ in range(150):
        result = steps.advance(doc, "optimize", dict(request, starts=2, seed=4))
        if not result["paused"]:
            break
    assert result["optimum"] == expected["optimum"]
