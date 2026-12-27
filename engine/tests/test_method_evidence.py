"""Published measurements for the choice of a property method (T1416)."""

import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from test_method_parameters import doc

from opd_engine import runtime

CASES = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((Path(__file__).resolve().parents[2] / "validation").glob("*.case.json"))]


def found(*names):
    result = runtime.method_evidence(doc(*names), {"cases": CASES})
    assert result["ok"]
    return {row["case"]: row for row in result["cases"]}


def test_measurements_of_the_mixture_and_of_its_pairs():
    rows = found("methanol", "ethanol", "water")
    whole = rows["methanol-ethanol-water-1atm"]
    assert whole["whole"] and "NRTL" in whole["methods"] and whole["source"]["url"].startswith("https://doi.org/")
    pair = rows["ethanol-water-1atm"]
    assert not pair["whole"] and sorted(pair["components"]) == ["ethanol", "water"]
    assert pair["pressure"] == [101300.0, 101300.0] and 351 < pair["temperature"][0] < pair["temperature"][1] < 374


def test_a_case_with_a_component_that_is_not_there_does_not_count():
    rows = found("ethanol", "water")
    assert "ethanol-water-1atm" in rows and "methanol-ethanol-water-1atm" not in rows


def test_nothing_is_named_where_nothing_was_measured():
    assert found("ethanol", "hexane") == {}


def test_bad_input_and_json():
    assert not runtime.method_evidence(doc("ethanol", "water"), {})["ok"]
    assert not runtime.method_evidence(doc("ethanol", "water"), {"cases": [{"kind": "bubble"}]})["ok"]
    assert json.loads(runtime.method_evidence_json(json.dumps(doc("ethanol", "water")), json.dumps({"cases": CASES})))["cases"]
