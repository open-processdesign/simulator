"""Azeotropes and second liquids under each method (T1414). Measured values with their sources: test_known_mixtures (T1417)."""

import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from test_method_parameters import doc

from opd_engine import runtime
from opd_engine.methods import behaviour as module, variant

ACTIVITY = ["NRTL", "WILSON", "UNIQUAC", "UNIFAC_DORTMUND", "MARGULES"]


def answer(flowsheet, **request):
    result = runtime.method_behaviour(flowsheet, request)
    assert result["ok"], result
    return result


def rows(result):
    return {(m["method"], r["i"], r["j"]): r for m in result["methods"] for r in m["pairs"]}


def test_two_liquids_and_azeotropes_against_the_diagram_tool():
    """The azeotrope of the T–x–y diagram of the same method, and the two liquids of the flash."""
    found = rows(answer(doc("ethanol", "water"), methods=ACTIVITY))
    for method in ACTIVITY:
        row = found[method, "ethanol", "water"]
        assert [a["kind"] for a in row["azeotropes"]] == ["homogeneous"] and row["liquids"] == []
        curve = runtime.diagram(doc("ethanol", "water", package=method), {"type": "txy", "i": "ethanol", "j": "water", "pressure": 101325.0})
        assert row["azeotropes"][0]["x"] == pytest.approx(curve["azeotropes"][0]["x"]["value"], abs=1e-4)
        assert row["azeotropes"][0]["temperature"] == pytest.approx(curve["azeotropes"][0]["temperature"]["value"], abs=1e-3)


def test_methods_disagree_about_water_and_butanol():
    result = answer(doc("water", "butanol"), methods=["IDEAL", "NRTL", "WILSON", "UNIQUAC", "SRK"])
    (entry,) = result["disagreements"]
    assert entry["answers"] == {"two_liquids": ["NRTL", "UNIQUAC", "SRK"], "azeotrope": ["WILSON"], "none": ["IDEAL"]}
    nrtl = rows(result)["NRTL", "water", "butanol"]
    assert [a["kind"] for a in nrtl["azeotropes"]] == ["heterogeneous"]
    boiling, cold = nrtl["liquids"]
    assert boiling["boiling"] and not cold["boiling"] and cold["temperature"] == 298.15
    low, high = boiling["x"]
    assert low < nrtl["azeotropes"][0]["x"] < high


def test_methods_agree_about_benzene_and_toluene():
    result = answer(doc("benzene", "toluene"), methods=["IDEAL", "PR", "SRK", "NRTL", "REGULAR"])
    assert result["disagreements"] == [] and all(module.kind(r) == "none" for r in rows(result).values())


def test_gases_are_named_as_gases():
    result = answer(doc("hydrogen", "methane", "toluene"), methods=["PR", "NRTL", "UNIFAC"])
    assert {r["status"] for r in rows(result).values()} == {"gas"}
    assert [m["status"] for m in result["methods"]] == ["finished", "finished", "not_usable"]
    henry = answer(doc("water", "hydrogen", package="NRTL", henry_components=["hydrogen"]), methods=["NRTL"])
    assert rows(henry)["NRTL", "water", "hydrogen"]["status"] == "gas"


def test_time_that_is_over_is_reported():
    result = answer(doc("ethanol", "water", "acetone"), methods=["NRTL"], budget=1e-9)
    (method,) = result["methods"]
    assert method["status"] == "unfinished" and {r["status"] for r in method["pairs"]} == {"unfinished"}
    assert method["triples"]["left_out"] == 1 and result["disagreements"] == []


def test_three_components():
    result = answer(doc("acetone", "chloroform", "methanol"), methods=["NRTL", "SRK"], pressures=[101325.0])
    nrtl, srk = result["methods"]
    assert nrtl["triples"]["searched"] == 1 and len(nrtl["triples"]["azeotropes"]) == 1  # a saddle, as published
    assert sum(nrtl["triples"]["azeotropes"][0]["x"]) == pytest.approx(1)
    assert srk["triples"] == {"searched": 0, "left_out": 1, "unfinished": 0, "azeotropes": []}


def test_conditions_come_from_the_flowsheet():
    path = Path(__file__).resolve().parents[2] / "examples" / "butanol-water-decanter.opd.json"
    flowsheet = json.loads(path.read_text(encoding="utf-8"))
    flowsheet["results"] = None
    entered = variant.conditions(flowsheet)
    assert entered["from"] == "inputs"
    solved = runtime.simulate(flowsheet)["document"]
    at = variant.conditions(solved)
    products = [s["id"] for s in solved["streams"] if s["from"]["unit"] in {u["id"] for u in solved["units"] if u["type"] in ("decanter", "distillation_column", "three_phase_flash")}]
    streams = solved["results"]["streams"]
    assert at["from"] == "results" and at["pressures"][0] == min(streams[s]["pressure"]["value"] for s in products)
    assert at["temperatures"] == [f(streams[s]["temperature"]["value"] for s in products) for f in (min, max)]
    assert variant.conditions(doc("water")) == {"pressures": [101325.0], "temperatures": [], "from": "default"}


@pytest.mark.parametrize("request_", [{"methods": ["X"]}, {"pressures": [-1]}, {"pressures": []}, {"temperatures": "hot"}, {"budget": 0}, {"budget": None}])
def test_bad_requests_are_answers(request_):
    result = runtime.method_behaviour(doc("ethanol", "water"), request_)
    assert not result["ok"] and result["issues"]


def test_bad_documents_are_answers():
    for flowsheet in ({"components": 3}, {"components": [{"id": "x", "name": "x", "cas": "0-00-0"}]}, {"streams": [3]}):
        assert not runtime.method_behaviour(flowsheet, {})["ok"]
