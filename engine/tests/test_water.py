"""Hand targets and balances for the single-contaminant water problem."""

import json

import pytest

from opd_engine.water import water_targets


def operation(load, inlet, outlet):
    return {"load": load, "inlet_max": inlet, "outlet_max": outlet}


def test_wang_smith_four_operations():
    rows = [(2, 0, 100), (5, 50, 100), (30, 50, 800), (4, 400, 800)]
    r = water_targets({"operations": [operation(m / 3600, a / 1e6, b / 1e6) for m, a, b in rows],
                       "regeneration_concentration": 50e-6})
    assert r["ok"] and not r["issues"]
    # At 50, 100, 400, 800 ppm the composite loads are 1, 9, 21, 41 kg/h:
    # at 100 ppm the first two loads are complete and the third gives 30*50/750.
    # The largest cumulative load / concentration is 9/100 ppm = 90 t/h.
    # Once through, the separate flows are 20 + 50 + 37.5 + 5 = 112.5 t/h.
    direct, regen = r["direct_reuse"], r["regeneration_reuse"]
    assert direct["fresh_water"] * 3.6 == pytest.approx(90)
    assert direct["wastewater"] == direct["fresh_water"]
    assert direct["pinch_concentration"] == pytest.approx(100e-6)
    assert r["without_reuse"]["fresh_water"] * 3.6 == pytest.approx(112.5)
    assert [p["load"] * 3600 for p in r["composite_curve"]] == pytest.approx([0, 1, 9, 21, 41])
    assert [i["load"] * 3600 for i in r["intervals"]] == pytest.approx([1, 8, 12, 20])
    # Regeneration cannot help below 50 ppm: 1/50 ppm = 20 t/h of fresh.
    # At 100 ppm, the fresh carries 2 kg/h and recycle supplies 7/50 ppm = 140 t/h.
    assert regen["fresh_water"] * 3.6 == pytest.approx(20)
    assert regen["wastewater"] == regen["fresh_water"]
    assert regen["regenerated_water"] * 3.6 == pytest.approx(140)
    assert regen["pinch_concentration"] == pytest.approx(50e-6)
    assert regen["regeneration_pinch_concentration"] == pytest.approx(100e-6)
    for target in (direct, regen):
        assert min(target["capacity_surplus"]) >= -1e-12
        assert target["wastewater_load"] + target["removed_load"] == pytest.approx(41 / 3600)
    json.dumps(r, allow_nan=False)


def test_one_operation_with_contaminated_fresh_water():
    r = water_targets({"operations": [operation(0.003, 50e-6, 100e-6)],
                       "fresh_concentration": 25e-6, "regeneration_concentration": 50e-6})
    direct, regen = r["direct_reuse"], r["regeneration_reuse"]
    # 3 g/s divided by the available 75 ppm gives 40 kg/s fresh; outlet is 100 ppm.
    assert direct["fresh_water"] == pytest.approx(40)
    assert r["without_reuse"] == {"fresh_water": pytest.approx(40), "wastewater": pytest.approx(40)}
    assert direct["wastewater_load"] == pytest.approx(0.003 + 40 * 25e-6)
    assert direct["wastewater_concentration"] == pytest.approx(100e-6)
    # Closed regeneration loop: 3 g/s divided by 50 ppm gives 60 kg/s recycled.
    assert regen["fresh_water"] == regen["wastewater"] == 0
    assert regen["regenerated_water"] == pytest.approx(60)
    assert regen["removed_load"] == pytest.approx(0.003)
    assert regen["wastewater_concentration"] is None


def test_fixed_flow_cascade_can_blend_and_regenerate():
    r = water_targets({"sources": [{"flow": 10, "concentration": .01}],
                       "sinks": [{"flow": 8, "concentration": .005}],
                       "regeneration_concentration": .002})
    # Blend 4 kg/s of source with 4 fresh to reach 0.005. Dispose of remaining 6.
    assert r["direct_reuse"]["fresh_water"] == pytest.approx(4)
    assert r["direct_reuse"]["wastewater"] == pytest.approx(6)
    assert r["direct_reuse"]["pinch_concentration"] == .01
    # Reuse 3 kg/s untreated and 5 treated: .03 + .01 = 8*.005 kg/s.
    assert r["regeneration_reuse"]["fresh_water"] == 0
    assert r["regeneration_reuse"]["regenerated_water"] == pytest.approx(5)
    assert r["regeneration_reuse"]["wastewater"] == pytest.approx(2)
    assert r["without_reuse"] == {"fresh_water": 8, "wastewater": 10}


def test_combined_load_and_fixed_flows():
    r = water_targets({"operations": [operation(.3, .01, .03)],
                       "sources": [{"flow": 4, "concentration": .01}],
                       "sinks": [{"flow": 2, "concentration": .02}]})
    # At .03, reserve .02 kg/s capacity for the sink, credit .08 from the source:
    # (.30+.02-.08)/.03 = 8 kg/s fresh. 8+4-2 = 10 kg/s wastewater.
    assert r["direct_reuse"]["fresh_water"] == pytest.approx(8)
    assert r["direct_reuse"]["wastewater"] == pytest.approx(10)
    assert r["without_reuse"]["fresh_water"] == pytest.approx(12)


def test_fixed_flow_regeneration_is_limited_by_sources():
    r = water_targets({"sources": [{"flow": 2, "concentration": .01}],
                       "sinks": [{"flow": 8, "concentration": .005}],
                       "fresh_concentration": .006, "regeneration_concentration": .002})
    # Both source units must be treated: 7 fresh and 1 treated give 0.044 kg/s
    # contaminant, while 6 fresh and 2 treated give exactly 0.040 kg/s.
    assert r["ok"] and r["direct_reuse"] is None
    assert r["regeneration_reuse"]["fresh_water"] == pytest.approx(6)
    assert r["regeneration_reuse"]["regenerated_water"] == pytest.approx(2)
    assert r["regeneration_reuse"]["wastewater"] == 0


@pytest.mark.parametrize("request_, code", [
    ({"contaminants": ["A", "B"]}, "invalid_option"),
    ({"operations": [operation(1, .1, .1)]}, "invalid_option"),
    ({"operations": [operation(float("nan"), 0, .1)]}, "out_of_range"),
    ({"operations": [operation(1, 0, .1)], "fresh_concentration": .01}, "invalid_option"),
    ({"sinks": [{"flow": -1, "concentration": 0}]}, "out_of_range"),
    ({"sources": "bad"}, "invalid_option"),
    ({}, "missing_spec"),
])
def test_bad_input(request_, code):
    r = water_targets(request_)
    assert not r["ok"] and r["issues"][0]["code"] == code
    json.dumps(r, allow_nan=False)


def test_runtime_entry_answers_in_json():
    from opd_engine.runtime import water_targets_json

    r = json.loads(water_targets_json(json.dumps({"operations": [operation(0.003, 50e-6, 100e-6)]})))
    assert r["ok"] and r["direct_reuse"]["fresh_water"] == pytest.approx(30)
