"""Sankey graph and balance checks on a solved recycle loop."""

import json
from copy import deepcopy

import pytest

pytest.importorskip("thermo")

from opd_engine.runtime import simulate
from opd_engine.sankey import sankey


def q(value, unit):
    return {"value": value, "unit": unit}


@pytest.fixture(scope="module")
def solved():
    units = [{"id": uid, "type": kind} for uid, kind in
             [("F", "feed"), ("M", "mixer"), ("S", "splitter"), ("H", "heater"), ("P", "product")]]
    units[2]["specs"] = {"split_recycle": q(0.5, "1")}
    units[3]["specs"] = {"temperature": q(310, "K")}
    streams = [{"id": sid, "from": {"unit": a, "port": ap}, "to": {"unit": b, "port": bp}}
               for sid, a, ap, b, bp in [
                   ("feed", "F", "out", "M", "in1"), ("mixed", "M", "out", "S", "in"),
                   ("recycle", "S", "recycle", "M", "in2"), ("to_heater", "S", "product", "H", "in"),
                   ("product", "H", "out", "P", "in")]]
    streams[0]["state"] = {"temperature": q(300, "K"), "pressure": q(101325, "Pa"),
                           "molar_flow": q(10, "mol/s"), "mole_fractions": {"water": 0.8, "methanol": 0.2}}
    out = simulate({"name": "Recycle", "components": [{"id": "water", "name": "Water", "cas": "7732-18-5"},
                    {"id": "methanol", "name": "Methanol", "cas": "67-56-1"}],
                    "thermo": {"package": "IDEAL"}, "units": units, "streams": streams})
    assert out["converged"], out["issues"]
    return out["document"]


def graph(doc, **request):
    result = sankey(doc, request)
    assert result["ok"], result["issues"]
    json.dumps(result, allow_nan=False)
    return result, {n["id"]: n for n in result["nodes"]}, {link["id"]: link for link in result["links"]}


@pytest.mark.parametrize("mode", ["mass", "energy"])
def test_recycle_balances_at_every_node(solved, mode):
    result, nodes, links = graph(solved, mode=mode)
    assert not result["issues"]
    assert all(abs(node["relative_residual"]) < 1e-6 for node in nodes.values())
    recycle = links["recycle"]
    assert (recycle["source"], recycle["target"]) == ("S", "M")
    # Half of 10 + recycle is the recycle, so it carries as much as the feed.
    assert recycle["value"] == pytest.approx(links["feed"]["value"], rel=1e-6)
    if mode == "energy":
        assert result["reference"]["includes_formation_enthalpy"]
        assert recycle["value"] < 0  # Negative enthalpy retains the material direction.
        heat, = [link for link in links.values() if link["kind"] == "heat"]
        assert nodes[heat["source"]]["kind"] == "utility"
        assert heat["target"] == "H"
        assert heat["value"] == pytest.approx(links["product"]["value"] - links["to_heater"]["value"])
    else:
        assert links["feed"]["value"] > 0
        assert nodes["F"]["external"] == links["feed"]["value"]
        assert nodes["P"]["external"] == -links["product"]["value"]


def test_wrong_solved_flow_reopens_the_balance(solved):
    wrong = deepcopy(solved)
    product = wrong["results"]["streams"]["product"]
    originally = product["mass_flow"]["value"]
    product["molar_flow"]["value"] *= 0.75
    # Heater composition and molar mass are unchanged: 25% of its product mass is missing.
    result, nodes, _ = graph(wrong)
    assert nodes["H"]["residual"] == pytest.approx(-0.25 * originally, rel=1e-6)
    assert nodes["H"]["relative_residual"] == pytest.approx(-0.25, rel=1e-6)
    warning, = result["issues"]
    assert warning["code"] == "mass_balance_open"
    assert warning["target"]["id"] == "H"
    assert not graph(wrong, limit=0.3)[0]["issues"]


def test_component_flows_sum_to_total(solved):
    _, _, mass = graph(solved)
    _, _, water = graph(solved, mode="component", component="water")
    _, _, methanol = graph(solved, mode="component", component="methanol")
    for sid, link in mass.items():
        assert 0 < water[sid]["value"] < link["value"]
        assert water[sid]["value"] + methanol[sid]["value"] == pytest.approx(link["value"])


def test_steam_retains_the_if97_reference():
    doc = {"name": "Steam", "components": [{"id": "water", "name": "Water", "cas": "7732-18-5"}],
           "thermo": {"package": "IAPWS97"},
           "units": [{"id": "F", "type": "feed"}, {"id": "P", "type": "product"}],
           "streams": [{"id": "water", "from": {"unit": "F", "port": "out"}, "to": {"unit": "P", "port": "in"},
                        "state": {"temperature": q(300, "K"), "pressure": q(101325, "Pa"),
                                  "molar_flow": q(10, "mol/s"), "mole_fractions": {"water": 1}}}]}
    out = simulate(doc)
    assert out["converged"], out["issues"]
    result, _, links = graph(out["document"], mode="energy")
    assert result["reference"]["basis"] == "IAPWS-IF97"
    assert not result["reference"]["includes_formation_enthalpy"]
    assert links["water"]["value"] == pytest.approx(out["document"]["results"]["streams"]["water"]["enthalpy_flow"]["value"])


def test_separate_heat_and_work_without_recomputing_the_solution(solved):
    wrong = deepcopy(solved)
    units = wrong["results"]["units"]
    # Adding 123 W to a previously closed heater makes its residual -123 W.
    units["H"]["power"] = q(123, "W")
    result, nodes, links = graph(wrong, mode="energy", limit=0.0)
    work, = [link for link in links.values() if link["kind"] == "work"]
    assert (work["target"], work["value"]) == ("H", 123)
    assert nodes["H"]["residual"] == pytest.approx(-123, abs=1e-6)
    assert any(issue["code"] == "energy_balance_open" and issue["target"]["id"] == "H"
               for issue in result["issues"])


def test_invalid_requests_and_incomplete_results(solved):
    missing = deepcopy(solved)
    del missing["results"]["streams"]["recycle"]
    for doc, request in [(None, {}), (solved, None), (solved, {"mode": "volume"}),
                         (solved, {"mode": "component", "component": []}),
                         (solved, {"limit": float("inf")}), (missing, {"mode": "energy"})]:
        result = sankey(doc, request)
        assert not result["ok"] and result["issues"]
        json.dumps(result, allow_nan=False)
