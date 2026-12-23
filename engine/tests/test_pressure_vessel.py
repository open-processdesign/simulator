"""Preliminary pressure vessel sizing (T218), checked independently of the code that it tests."""

import json
import math

import pytest

from opd_engine.pressure_vessel import HEADS, head_area, head_volume, pressure_vessel

BASE = {"diameter": 2.0, "length": 6.0, "design_pressure": 1.0e6, "allowable_stress": 138e6, "joint_efficiency": 0.85}


def test_shell_and_head_thickness_by_hand():
    """ASME VIII-1 UG-27(c)(1) and UG-32(d) worked through with the corrosion allowance on the radius."""
    v = {k: x["value"] for k, x in pressure_vessel(BASE)["values"].items()}
    P, S, E, c = 1.0e6, 138e6, 0.85, 0.003
    R = 1.0 + c
    assert v["shell_circumferential"] == pytest.approx(P * R / (S * E - 0.6 * P), rel=1e-12)
    assert v["shell_circumferential"] == pytest.approx(0.008594, abs=1e-6)  # 1.003e6 / (117.3e6 - 0.6e6)
    assert v["shell_longitudinal"] == pytest.approx(P * R / (2 * S * E + 0.4 * P), rel=1e-12)
    assert v["shell_required"] == pytest.approx(v["shell_circumferential"] + c)
    assert v["head_required"] == pytest.approx(P * 2 * R / (2 * S * E - 0.2 * P) + c, rel=1e-12)
    assert v["shell_nominal"] == pytest.approx(0.012) and v["head_nominal"] == pytest.approx(0.012)


@pytest.mark.parametrize("head", HEADS)
def test_mawp_of_the_required_thickness_is_the_design_pressure(head):
    """Inverting the formula at the unrounded thickness gives back the design pressure."""
    v = pressure_vessel({**BASE, "head": head, "plate_step": 1e-9})["values"]
    assert v["mawp"]["value"] == pytest.approx(1.0e6, rel=1e-6)
    assert v["hydrotest_pressure"]["value"] == pytest.approx(1.3 * v["mawp"]["value"])
    rounded = pressure_vessel({**BASE, "head": head})["values"]
    assert rounded["mawp"]["value"] >= 1.0e6


def test_head_shapes_against_handbook_factors():
    D = 2.0
    assert head_volume("hemispherical", D) == pytest.approx(math.pi * D ** 3 / 12)
    assert head_volume("ellipsoidal", D) == pytest.approx(math.pi * D ** 3 / 24)
    assert head_area("hemispherical", D) == pytest.approx(math.pi * D ** 2 / 2)
    # Blank-free surfaces and volumes usually tabulated for 2:1 ellipsoidal and ASME F&D heads.
    assert head_area("ellipsoidal", D) == pytest.approx(1.084 * D ** 2, rel=1e-3)
    assert head_volume("torispherical", D) == pytest.approx(0.0809 * D ** 3, rel=2e-3)
    assert head_area("torispherical", D) == pytest.approx(0.931 * D ** 2, rel=2e-3)


def test_head_types_order_and_masses():
    hemi, ellipse, tori = (pressure_vessel({**BASE, "head": h, "plate_step": 1e-9})["values"]["head_required"]["value"]
                           for h in ("hemispherical", "ellipsoidal", "torispherical"))
    assert hemi < ellipse < tori
    v = pressure_vessel(BASE)["values"]
    t = v["shell_nominal"]["value"]
    assert v["shell_mass"]["value"] == pytest.approx(7850 * math.pi * (2.0 + t) * t * 6.0)
    assert v["empty_mass"]["value"] == pytest.approx(v["shell_mass"]["value"] + 2 * v["head_mass"]["value"])
    assert v["volume"]["value"] == pytest.approx(math.pi * 6.0 + 2 * math.pi * 8 / 24)


def test_minimum_thickness_and_radiography_warning():
    thin = pressure_vessel({**BASE, "design_pressure": 1e4, "corrosion_allowance": 0})["values"]
    assert thin["shell_nominal"]["value"] == pytest.approx(0.002)  # 1.5 mm rounded up to whole millimetres
    thick = pressure_vessel({**BASE, "diameter": 4.0, "design_pressure": 8e6, "joint_efficiency": 1.0})
    assert [i.code for i in thick["issues"]] == ["pressure_vessel_radiography"]


@pytest.mark.parametrize(("changes", "code"), [
    ({"design_pressure": 0.4 * 138e6 * 0.85}, "pressure_vessel_thick"),
    ({"design_pressure": -5e4}, "pressure_vessel_external"),
    ({"head": "conical"}, "invalid_option"),
    ({"nozzles": 3}, "invalid_option"),
    ({"joint_efficiency": 1.2}, "out_of_range"),
    ({"allowable_stress": None}, "missing_spec"),
])
def test_bad_requests(changes, code):
    request = {k: v for k, v in {**BASE, **changes}.items() if v is not None}
    r = pressure_vessel(request)
    assert not r["ok"] and r["issues"][0].code == code


def test_the_app_gets_json():
    from opd_engine.runtime import pressure_vessel_json

    answer = json.loads(pressure_vessel_json(json.dumps(BASE)))
    assert answer["ok"] and answer["values"]["mawp"]["unit"] == "Pa"
    assert json.loads(pressure_vessel_json("{}"))["issues"][0]["severity"] == "error"
