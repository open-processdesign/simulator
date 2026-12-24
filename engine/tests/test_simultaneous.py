"""Recycles and design targets solved together must give the answers of the nested solution."""

import json
from pathlib import Path

import pytest

from opd_engine import runtime
from opd_engine.adapters.reference import ReferenceAdapter
from opd_engine.simultaneous import simultaneous

EXAMPLES = Path(__file__).parents[2] / "examples"


def q(value, unit="1"):
    return {"value": value, "unit": unit}


def case(*rows):
    doc = json.loads((EXAMPLES / "hda-recycle-loop.opd.json").read_text())
    doc.pop("results", None)
    doc.pop("study", None)
    ref = lambda text: dict(zip(("kind", "id", "field"), text.split("|")))
    if rows:
        doc["study"] = {"adjust": [{"variable": ref(v), "observe": ref(o), "target": q(*target), "lower": low, "upper": high} for v, o, target, low, high in rows]}
    return doc


SPLIT = ("unit|SP-1|split_out1", "stream|S9|molar_flow", (300.0, "mol/s"), 0.05, 0.9)


def codes(result):
    return [i.code for i in result["issues"] if i.severity.value == "error"]


@pytest.fixture(scope="module")
def two_targets():
    doc = case(SPLIT, ("unit|H-1|temperature", "stream|S5|temperature", (940.0, "K"), 700, 1000))
    return doc, ReferenceAdapter().simulate(doc)


def test_recycle_alone_agrees_with_the_sequential_solver():
    doc = case()
    r = simultaneous(doc)
    assert r["ok"] and r["simultaneous"]["method"] == "newton"
    assert r["values"]["residual"]["value"] < 1e-9 and r["values"]["gap"]["value"] < 1e-6
    found, known = r["document"]["results"]["streams"], ReferenceAdapter().simulate(doc).document["results"]["streams"]
    for sid, state in known.items():
        assert found[sid]["molar_flow"]["value"] == pytest.approx(state["molar_flow"]["value"], rel=1e-5)
        assert found[sid]["temperature"]["value"] == pytest.approx(state["temperature"]["value"], rel=1e-6)


@pytest.mark.parametrize("method", ["newton", "homotopy"])
def test_two_targets_agree_with_the_nested_study(two_targets, method):
    doc, nested = two_targets
    r = simultaneous(doc, {"method": method})
    assert r["ok"] and r["simultaneous"]["method"] == method
    known = nested.document["results"]["study"]["adjustments"]
    for a, b in zip(r["simultaneous"]["adjusted"], known, strict=True):
        assert a["observed"]["value"] == pytest.approx(a["target"], rel=1e-8)
        assert a["value"]["value"] == pytest.approx(b["value"]["value"], rel=1e-4)
    shares = [h["homotopy"] for h in r["simultaneous"]["history"]]
    assert shares[-1] == 1.0 and (min(shares) < 1.0) == (method == "homotopy")


def test_the_document_is_not_changed_and_json_is_strict():
    doc = case(SPLIT)
    before = json.dumps(doc)
    answer = json.loads(runtime.simultaneous_json(before, "{}"))
    assert answer["ok"] and json.dumps(doc) == before
    assert answer["document"]["units"] == doc["units"] and answer["document"]["study"] == doc["study"]
    row = answer["simultaneous"]["adjusted"][0]
    assert row["value"]["unit"] == "1" and row["observed"]["unit"] == "mol/s"


def test_a_target_that_does_not_react_is_named():
    r = simultaneous(case(("unit|H-2|temperature", "unit|H-1|temperature", (940.0, "K"), 280, 350)))
    assert codes(r) == ["simultaneous_singular"]
    assert r["issues"][-1].params["items"] == ["H-2.temperature"]


def test_a_flowsheet_without_loops_or_targets_needs_no_iteration():
    r = simultaneous(json.loads((EXAMPLES / "flash-drum.opd.json").read_text()))
    assert r["ok"] and r["values"]["iterations"]["value"] == 0 and r["values"]["unknowns"]["value"] == 0


def test_a_target_out_of_reach_names_the_input_at_its_limit():
    r = simultaneous(case((*SPLIT[:3], 0.3, 0.9)), {"method": "newton"})
    assert not r["ok"] and codes(r) == ["simultaneous_bound"]
    assert r["issues"][-1].params["items"] == ["SP-1.split_out1"]


def test_requests_that_are_refused():
    assert codes(simultaneous(case(), {"method": "magic"})) == ["invalid_option"]
    assert codes(simultaneous(case(), {"max_iterations": 0})) == ["out_of_range"]
    linked = case(SPLIT)
    linked["study"]["sets"] = [{"source": {"kind": "unit", "id": "H-2", "field": "temperature"}, "destination": {"kind": "unit", "id": "H-1", "field": "temperature"}, "factor": 1.0, "offset": 0.0}]
    assert codes(simultaneous(linked)) == ["simultaneous_study"]
    wrong = case((SPLIT[0], SPLIT[1], (300.0, "kg/s"), 0.05, 0.9))
    assert codes(simultaneous(wrong)) == ["invalid_study"]


def test_iteration_limit_is_reported():
    r = simultaneous(case(SPLIT), {"method": "newton", "max_iterations": 1})
    assert codes(r) == ["simultaneous_failed"] and r["issues"][-1].params["iterations"] == 1
