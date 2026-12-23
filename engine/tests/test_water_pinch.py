"""Water pinch targets (T256)."""

import json

import pytest

from opd_engine.runtime import water_pinch, water_pinch_json

PPM, T_H = 1e-6, 1000 / 3600
# Wang and Smith (1994), example 1: loads in kg/h, limiting concentrations in ppm.
EXAMPLE = [{"name": "1", "load": 2 / 3600, "inlet_max": 0, "outlet_max": 100 * PPM},
           {"name": "2", "load": 5 / 3600, "inlet_max": 50 * PPM, "outlet_max": 100 * PPM},
           {"name": "3", "load": 30 / 3600, "inlet_max": 50 * PPM, "outlet_max": 800 * PPM},
           {"name": "4", "load": 4 / 3600, "inlet_max": 400 * PPM, "outlet_max": 800 * PPM}]


def test_wang_and_smith_example_one():
    """Published targets: 90 t/h of fresh water against 112.5 t/h without reuse, pinch at 100 ppm."""
    r = water_pinch({"operations": EXAMPLE})
    assert r["ok"]
    v = r["values"]
    assert v["fresh_water"]["value"] == pytest.approx(90 * T_H)
    assert v["no_reuse"]["value"] == pytest.approx(112.5 * T_H)
    assert v["pinch"]["value"] == pytest.approx(100 * PPM)
    assert v["total_load"]["value"] == pytest.approx(41 / 3600)
    curve = r["water_pinch"]["curve"]
    assert [p["concentration"] / PPM for p in curve] == pytest.approx([0, 50, 100, 400, 800])
    assert [p["load"] * 3600 for p in curve] == pytest.approx([0, 1, 9, 21, 41])
    regions = {o["name"]: o["region"] for o in r["water_pinch"]["operations"]}
    assert regions == {"1": "below", "2": "below", "3": "across", "4": "above"}


def test_fresh_water_with_a_contaminant():
    result = water_pinch({"operations": EXAMPLE, "fresh_concentration": 20 * PPM})
    r = result["values"]
    # Operation 1 needs clean water at its inlet.
    assert [(i["code"], i["target"]["id"]) for i in result["issues"]] == [("water_pinch_fresh_above_inlet", "1")]
    # Cumulative load at 100 ppm is 9 kg/h: f = 9 kg/h / 80 ppm.
    assert r["fresh_water"]["value"] == pytest.approx(9 / 3600 / (80 * PPM))


@pytest.mark.parametrize("request_, code", [
    ({}, "water_pinch_need_operations"),
    ({"operations": [{"load": 1e-3, "inlet_max": 1e-4, "outlet_max": 1e-5}]}, "water_pinch_bad_operation"),
    ({"operations": [{"load": -1, "inlet_max": 0, "outlet_max": 1e-4}]}, "out_of_range"),
    ({"operations": EXAMPLE, "fresh_concentration": 900 * PPM}, "water_pinch_fresh_too_dirty"),
])
def test_invalid(request_, code):
    r = water_pinch(request_)
    assert not r["ok"] and r["issues"][0]["code"] == code


def test_json():
    assert json.loads(water_pinch_json(json.dumps({"operations": EXAMPLE})))["ok"]
