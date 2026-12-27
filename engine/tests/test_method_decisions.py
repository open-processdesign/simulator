"""Results that change with the property method (T1421)."""

import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine import runtime

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
BASIS = {"operating_hours": 8000, "capital_charge": 0.2}


def solve(name, methods):
    doc = json.loads((EXAMPLES / f"{name}.opd.json").read_text(encoding="utf-8"))
    answers = []
    for row in runtime.method_variants(doc, {"methods": methods})["methods"]:
        result = runtime.simulate({**doc, "thermo": row["thermo"]})
        answers.append({**row, "results": result["document"]["results"] if result["converged"] else None})
    return doc, answers


def judge(doc, answers, **request):
    found = runtime.method_decisions(doc, {"answers": answers, "basis": BASIS, **request})
    assert found["ok"], found["issues"]
    return found, {(r["quantity"], r.get("unit") or r.get("stream"), r["name"]): r for r in found["rows"]}


@pytest.fixture(scope="module")
def column():
    return solve("methanol-water-column-nrtl", ["NRTL", "WILSON", "IDEAL"])


def test_raoults_law_changes_the_stages_and_the_heat_of_the_column(column):
    found, rows = judge(*column)
    stages = rows["stages", "T-1", "stages"]
    assert stages["changes"] and stages["values"]["IDEAL"] > stages["values"]["NRTL"] == int(stages["values"]["NRTL"])
    assert rows["duty", "T-1", "reboiler_duty"]["changes"]
    assert found["changes"] == sum(r["changes"] for r in found["rows"])


def test_methods_fitted_to_the_same_measurements_agree_on_the_stages(column):
    doc, answers = column
    _, rows = judge(doc, answers[:2])
    stages = rows["stages", "T-1", "stages"]
    assert not stages["changes"] and stages["spread"] <= 1
    assert all(not r["changes"] for r in rows.values() if r["quantity"] == "phase")


def test_the_same_answer_twice_changes_nothing(column):
    doc, answers = column
    found, rows = judge(doc, [answers[0], {**answers[0], "method": "PR"}])
    assert found["changes"] == 0 and rows


def test_every_row_is_judged_by_its_stated_threshold():
    doc, answers = solve("benzene-toluene-rigorous-column", ["PR", "SRK", "IDEAL"])
    found, rows = judge(doc, answers)
    limits = found["thresholds"]
    for row in found["rows"]:
        values = [v for v in row["values"].values() if v is not None]
        if row["quantity"] == "phase":
            assert row["changes"] == (len(set(values)) > 1)
        elif row["quantity"] == "purity":
            assert row["changes"] == (max(values) - min(values) > limits["purity"])
        elif row["quantity"] != "stages" and len(values) == len(answers):
            assert row["changes"] == ((max(values) - min(values)) / max(map(abs, values)) > limits[row["quantity"]])
    assert not rows["annual", None, "annual"]["changes"]  # 2 % apart


def test_a_method_without_a_solution_is_named_and_left_out(column):
    doc, answers = column
    found, _ = judge(doc, [*answers[:2], {**answers[2], "results": None}])
    assert found["unsolved"] == ["IDEAL"] and found["methods"] == ["NRTL", "WILSON"]
    alone, rows = judge(doc, [answers[0], {**answers[2], "results": None}])
    assert alone["unsolved"] == ["IDEAL"] and not rows


def test_bad_input_is_refused(column):
    doc, answers = column
    for request in ({}, {"answers": [{"method": "nothing"}]}, {"answers": [answers[0], answers[0]]}, {"answers": answers}):
        assert not runtime.method_decisions(doc, request)["ok"]
    assert json.loads(runtime.method_decisions_json(json.dumps(doc), json.dumps({"answers": answers, "basis": BASIS})))["ok"]
