"""Guided lessons (T158A): the engine must agree with every answer a lesson gives."""

import copy
import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine.runtime import simulate

ROOT = Path(__file__).parents[2]
LESSONS = {p.name.removesuffix(".lesson.json"): json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "lessons").glob("*.lesson.json"))}
# Below this relative change a student sees "no change".
SAME = 0.005


def solve(doc):
    results = simulate(doc)["document"]["results"]
    assert results["converged"]
    return results


def read(results, watch):
    if watch["kind"] == "unit":
        return results["units"][watch["id"]][watch["name"]]["value"]
    stream = results["streams"][watch["id"]]
    return stream["mole_fractions"][watch["component"]] if watch["name"] == "mole_fraction" else stream[watch["name"]]["value"]


def apply(doc, change):
    """The document after the change; the input must exist, so that a lesson only edits what is on screen."""
    doc = copy.deepcopy(doc)
    items = doc["units"] if change["kind"] == "unit" else doc["streams"]
    item = next(i for i in items if i["id"] == change["id"])
    target = item["specs"] if change["kind"] == "unit" else item["state"]
    assert target[change["name"]]["unit"] == change["unit"]
    assert target[change["name"]]["value"] != change["value"]
    target[change["name"]]["value"] = change["value"]
    return doc


@pytest.mark.parametrize("name", LESSONS)
def test_answers_match_the_engine(name):
    lesson = LESSONS[name]
    doc = json.loads((ROOT / "examples" / lesson["example"]).read_text(encoding="utf-8"))
    before, solved = solve(doc), {}
    for step in lesson["steps"]:
        key = json.dumps(step["change"])
        after = solved.setdefault(key, None) or solve(apply(doc, step["change"]))
        solved[key] = after
        old, new = read(before, step["watch"]), read(after, step["watch"])
        change = (new - old) / abs(old)
        found = "same" if abs(change) < SAME else "increase" if change > 0 else "decrease"
        assert found == step["answer"], f"{step['question']['en']} {old} -> {new}"


def test_files_are_complete():
    assert len(LESSONS) >= 6
    assert sorted(l["order"] for l in LESSONS.values()) == list(range(1, len(LESSONS) + 1))
    for name, lesson in LESSONS.items():
        assert lesson["id"] == name and len(lesson["steps"]) >= 2
        assert {s["answer"] for s in lesson["steps"]} <= {"increase", "decrease", "same"}
        for text in [lesson["title"], lesson["goal"]] + [s[k] for s in lesson["steps"] for k in ("question", "explain")]:
            assert set(text) == {"en", "tr"} and all(v.strip() for v in text.values())


def _change(name, step):
    lesson = LESSONS[name]
    doc = json.loads((ROOT / "examples" / lesson["example"]).read_text(encoding="utf-8"))
    s = lesson["steps"][step]
    return read(solve(apply(doc, s["change"])), s["watch"]) / read(solve(doc), s["watch"])


def test_claims_in_the_explanations():
    """"Does not double", "about twice the flow" and "only a little" are statements about numbers too."""
    assert 1 < _change("plug-flow-reactor", 1) < 1.5
    assert 1.8 < _change("recycle-and-purge", 1) < 2.4  # compressor power follows the recycle flow
    assert 1 < _change("heat-exchanger", 1) < 1.1
    assert (10 / 7) ** 1.6 < _change("heat-exchanger", 2) < (10 / 7) ** 2
