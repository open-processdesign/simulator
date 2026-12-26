"""`scripts/measure_solve.py` notices an answer that moved (T1312)."""

import copy
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import measure_solve  # noqa: E402


def test_differences_are_found_with_their_place():
    old = {"a": {"x": 1.0, "y": [1.0, 2.0]}, "name": "S1", "on": True}
    assert measure_solve.differences(old, copy.deepcopy(old)) == []
    new = {"a": {"x": 1.0, "y": [1.0, 2.0 + 2e-9]}, "name": "S2", "on": True}
    found = dict((place.split(":")[0], size) for size, place in measure_solve.differences(old, new))
    assert found.pop("/name") == math.inf
    assert math.isclose(found.pop("/a/y/1"), 1e-9, rel_tol=1e-6) and not found
    assert measure_solve.differences({"a": 1}, {}) == [(math.inf, "/a")]
    assert measure_solve.differences([1], [1, 2]) == [(math.inf, "")]


def test_an_example_is_measured_and_compared(capsys):
    documents = measure_solve.load_examples(["flash-drum"])
    data = {"machine": "here", "flowsheets": measure_solve.measure(documents, documents["flash-drum"], runs=2)}
    row = data["flowsheets"]["flash-drum"]
    assert len(row["seconds"]) == 2 and min(row["seconds"]) <= row["median"] <= max(row["seconds"])
    assert row["answer"]["converged"] and row["answer"]["results"]["streams"]
    before = json.loads(json.dumps(data))
    assert measure_solve.report(data, before) == 0
    stream = next(iter(before["flowsheets"]["flash-drum"]["answer"]["results"]["streams"].values()))
    stream["temperature"]["value"] += 1e-6
    assert measure_solve.report(data, before) == 1
    assert "temperature" in capsys.readouterr().out
    assert measure_solve.report(data, before, tolerance=1e-6) == 0
