"""Whole flowsheets solved with several property methods (T1418)."""

import copy
import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine import runtime

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def example(name):
    return json.loads((EXAMPLES / f"{name}.opd.json").read_text(encoding="utf-8"))


def test_variants_change_the_method_only():
    doc = example("flash-drum")
    doc["thermo"]["binary_parameters"] = [{"i": doc["components"][0]["id"], "j": doc["components"][1]["id"], "name": "kij", "value": 0.03, "source": "user"}]
    before = copy.deepcopy(doc)
    own = doc["thermo"]["package"]
    found = runtime.method_variants(doc, {"methods": [own, "SRK", "NRTL"]})
    assert found["ok"] and doc == before
    thermo = {row["method"]: row["thermo"] for row in found["methods"]}
    assert thermo[own] == doc["thermo"]  # as the user has it
    assert thermo["SRK"]["package"] == "SRK" and not thermo["SRK"]["binary_parameters"]  # the k_ij was fitted with the other equation
    assert not runtime.method_variants(doc, {"methods": ["nothing"]})["ok"]


def test_gases_follow_henrys_law_where_the_method_has_it():
    doc = {"components": [{"id": "w", "name": "water", "cas": "7732-18-5"}, {"id": "n", "name": "nitrogen", "cas": "7727-37-9"}], "thermo": {"package": "PR"}}
    thermo = {row["method"]: row["thermo"] for row in runtime.method_variants(doc, {"methods": ["NRTL", "PR", "UNIQUAC"]})["methods"]}
    assert thermo["NRTL"]["henry_components"] == ["n"]
    assert "henry_components" not in thermo["PR"] and "henry_components" not in thermo["UNIQUAC"]


def test_json():
    doc = example("flash-drum")
    assert json.loads(runtime.method_variants_json(json.dumps(doc), "{}")) == runtime.method_variants(doc, {})
