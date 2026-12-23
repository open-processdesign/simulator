"""Co-current heat exchanger (T159D): the LMTD of parallel flow and the ε–NTU relation
ε = (1 − exp(−NTU (1 + C))) / (1 + C) (Kays and London), with nearly constant heat capacities."""

import math

import pytest

pytest.importorskip("thermo")

from test_heat_exchanger_zones import P_ATM, hx
from test_units_t09 import ENGINE, q, solve, st

from opd_engine import adapter

HOT = st(400.0, P_ATM, 2.0, {"water": 0.0, "n2": 1.0})
COLD = st(300.0, P_ATM, 5.0, {"water": 0.0, "n2": 1.0})


def co(specs, hot=HOT, cold=COLD, zones=None, **options):
    doc = hx(specs, hot, cold, zones)
    unit = next(u for u in doc["units"] if u["id"] == "E-1")
    unit["options"] = {**unit.get("options", {}), "flow": "co_current", **options}
    return doc


def result(doc):
    return {k: v["value"] for k, v in solve(doc)[0]["units"]["E-1"].items() if "value" in v}


def test_lmtd_uses_the_inlet_and_outlet_ends():
    e = result(co({"hot_outlet_temperature": q(340.0, "K")}))
    inlet, outlet = 100.0, 340.0 - e["cold_outlet_temperature"]
    assert e["approach_inlet_end"] == pytest.approx(inlet)
    assert e["approach_outlet_end"] == pytest.approx(outlet)
    assert e["minimum_approach"] == pytest.approx(outlet)
    lmtd = (inlet - outlet) / math.log(inlet / outlet)
    assert e["lmtd"] == pytest.approx(lmtd)
    assert e["ua"] == pytest.approx(e["duty"] / lmtd, rel=2e-3)


@pytest.mark.parametrize("ntu", [0.5, 1.5, 4.0])
def test_rating_matches_effectiveness_ntu(ntu):
    capacity = 2.0 * 29.25  # W/K, nitrogen at 300 to 400 K
    e = result(co({"ua": q(ntu * capacity, "W/K")}))
    c = 2.0 / 5.0
    effectiveness = (1 - math.exp(-ntu * (1 + c))) / (1 + c)
    assert (400 - e["hot_outlet_temperature"]) / 100 == pytest.approx(effectiveness, abs=3e-3)
    assert e["ua"] == pytest.approx(ntu * capacity, rel=1e-6)


def test_very_large_exchanger_brings_both_streams_to_one_temperature():
    e = result(co({"ua": q(2.0 * 29.25 * 12, "W/K")}))
    assert e["hot_outlet_temperature"] == pytest.approx(300 + 100 * 2 / 7, abs=0.2)
    assert 0 < e["minimum_approach"] < 1e-4


def test_needs_more_area_than_counter_current():
    spec = {"hot_outlet_temperature": q(340.0, "K")}
    counter = {k: v["value"] for k, v in solve(hx(spec, HOT, COLD))[0]["units"]["E-1"].items() if "value" in v}
    parallel = result(co(spec))
    assert parallel["duty"] == pytest.approx(counter["duty"])
    assert parallel["ua"] > counter["ua"]


def test_condensing_side_profile_runs_from_the_inlets():
    steam, water = st(450.0, P_ATM, 1.0, {"water": 1.0, "n2": 0.0}), st(290.0, P_ATM, 30.0, {"water": 1.0, "n2": 0.0})
    results = solve(co({"hot_outlet_temperature": q(330.0, "K")}, steam, water))[0]
    series = results["profiles"]["E-1"]["series"]
    hot, cold = series["hot_temperature"]["values"], series["cold_temperature"]["values"]
    assert hot[0] == pytest.approx(450) and hot[-1] == pytest.approx(330)
    assert cold == sorted(cold) and cold[0] == pytest.approx(290)
    assert hot == sorted(hot, reverse=True)


def errors(doc):
    return [i.code for i in ENGINE.simulate(doc).issues if i.severity is adapter.Severity.ERROR]


def test_cold_outlet_above_hot_outlet_is_refused():
    assert errors(co({"hot_outlet_temperature": q(310.0, "K")})) == ["co_current_cross"]


def test_unknown_flow_and_tube_passes_are_refused():
    doc = co({"hot_outlet_temperature": q(350.0, "K")}, flow="sideways")
    assert errors(doc) == ["invalid_option"]
    geometry = {"tube_outer_diameter": 0.019, "tube_inner_diameter": 0.015, "tube_length": 4.0, "tube_count": 200,
                "tube_passes": 2, "pitch": 0.024, "shell_inner_diameter": 0.5, "baffle_spacing": 0.2}
    assert errors(co({"hot_outlet_temperature": q(350.0, "K")}, geometry=geometry)) == ["hx_co_current_passes"]
