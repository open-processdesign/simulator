"""Bell–Delaware shell side and vibration checks (T208)."""

import json
import math

import pytest

pytest.importorskip("ht")

from opd_engine import shell_tube as module
from opd_engine.runtime import shell_tube, shell_tube_json

# Sinnott's kerosene–crude exchanger (example 12.2): 918 tubes 20/16 mm, 4.83 m, 25 mm triangular pitch.
GEOMETRY = {"shell_inner_diameter": 0.894, "tube_outer_diameter": 0.02, "tube_inner_diameter": 0.016, "tube_count": 918,
            "tube_length": 4.83, "pitch": 0.025, "layout": "triangular", "baffle_spacing": 0.356, "baffle_cut": 0.25}
KEROSENE = {"mass_flow": 5.52, "density": 730.0, "viscosity": 0.43e-3, "heat_capacity": 2470.0, "conductivity": 0.13}


def run(**changes):
    geometry = {**GEOMETRY, **changes.pop("geometry", {})}
    result = shell_tube({"geometry": geometry, "shell_fluid": KEROSENE, **changes})
    assert result["ok"], result["issues"]
    return result


def v(result, name):
    return result["values"][name]["value"]


def test_geometry_by_hand():
    r = run(geometry={"shell_baffle_clearance": 0.005, "tube_baffle_clearance": 0.0008})
    ds, do, pt, lb = 0.894, 0.02, 0.025, 0.356
    otl = ds - 0.015
    ctl = otl - do
    theta_ds = 2 * math.acos(0.5)
    theta_ctl = 2 * math.acos(ds * 0.5 / ctl)
    fw = (theta_ctl - math.sin(theta_ctl)) / (2 * math.pi)
    assert v(r, "window_tube_fraction") == pytest.approx(fw)
    assert v(r, "crossflow_tube_fraction") == pytest.approx(1 - 2 * fw)
    assert v(r, "crossflow_area") == pytest.approx(lb * (0.015 + ctl * (pt - do) / pt))
    assert v(r, "tube_leakage_area") == pytest.approx(math.pi / 4 * (0.0208 ** 2 - do ** 2) * 918 * (1 - fw))
    assert v(r, "shell_leakage_area") == pytest.approx(math.pi * ds * 0.0025 * (1 - theta_ds / (2 * math.pi)))
    assert v(r, "bundle_bypass_fraction") == pytest.approx(0.015 * lb / v(r, "crossflow_area"))
    assert v(r, "crossflow_rows") == pytest.approx(ds * 0.5 / (pt * math.sqrt(3) / 2))
    assert v(r, "window_rows") == pytest.approx(0.8 * (0.25 * ds - (ds - ctl) / 2) / (pt * math.sqrt(3) / 2))
    assert v(r, "window_area") == pytest.approx(ds ** 2 / 8 * (theta_ds - math.sin(theta_ds)) - 918 * fw * math.pi * do ** 2 / 4)
    assert v(r, "baffles") == 13


def test_corrections_and_pressure_drop_by_hand():
    r = run()
    rs = v(r, "shell_leakage_area") / (v(r, "shell_leakage_area") + v(r, "tube_leakage_area"))
    rlm = (v(r, "shell_leakage_area") + v(r, "tube_leakage_area")) / v(r, "crossflow_area")
    rl = math.exp(-1.33 * (1 + rs) * rlm ** (0.8 - 0.15 * (1 + rs)))
    rb = math.exp(-3.7 * v(r, "bundle_bypass_fraction"))
    assert v(r, "rl") == pytest.approx(rl) and v(r, "rb") == pytest.approx(rb)
    assert v(r, "h") == pytest.approx(v(r, "ideal_h") * v(r, "jc") * v(r, "jl") * v(r, "jb") * v(r, "jr"))
    bank, nb = v(r, "ideal_bank_drop"), 13
    gw = 5.52 / math.sqrt(v(r, "crossflow_area") * v(r, "window_area"))
    window = (2 + 0.6 * v(r, "window_rows")) * gw ** 2 / (2 * 730)
    total = (nb - 1) * bank * rb * rl + nb * window * rl + 2 * bank * (1 + v(r, "window_rows") / v(r, "crossflow_rows")) * rb
    assert v(r, "pressure_drop") == pytest.approx(total)
    # Leakage and bypass lower the film coefficient well below the ideal bank, as Bell found (60–80 %).
    assert 0.5 < v(r, "h") / v(r, "ideal_h") < 0.8
    assert r["shell_tube"]["defaults"] == ["shell_baffle_clearance", "tube_baffle_clearance"]
    assert v(r, "shell_baffle_clearance") == 0.0048  # TEMA RCB-4.3, 0.457–1.016 m shells


def test_tighter_baffles_and_seal_strips_help():
    loose, tight = run(geometry={"shell_baffle_clearance": 0.008}), run(geometry={"shell_baffle_clearance": 0.002})
    assert v(tight, "jl") > v(loose, "jl") and v(tight, "pressure_drop") > v(loose, "pressure_drop")
    wide = run(geometry={"bundle_clearance": 0.09})
    sealed = run(geometry={"bundle_clearance": 0.09, "seal_strips": 4})
    assert v(sealed, "jb") > v(wide, "jb") and v(sealed, "rb") > v(wide, "rb")
    assert "bundle_bypass_no_seal_strips" in {i["code"] for i in wide["issues"]}


def test_vibration_by_hand():
    r = run()
    span = r["shell_tube"]["spans"][1]
    do, di = 0.02, 0.016
    p = 1.25
    de = (1 + 0.5 * p) * p
    cm = (de ** 2 + 1) / (de ** 2 - 1)
    m = 7850 * math.pi / 4 * (do ** 2 - di ** 2) + 1000 * math.pi / 4 * di ** 2 + cm * 730 * math.pi / 4 * do ** 2
    fn = math.pi / (2 * 0.712 ** 2) * math.sqrt(2e11 * math.pi / 64 * (do ** 4 - di ** 4) / m)
    assert span["natural_frequency"]["value"] == pytest.approx(fn)
    assert span["critical_velocity"]["value"] == pytest.approx(3.0 * fn * do * math.sqrt(2 * math.pi * 0.01 * m / (730 * do ** 2)))
    assert span["shedding_frequency"]["value"] == pytest.approx(0.2 * v(r, "velocity") / do)
    assert not r["issues"]


def test_vibration_warnings():
    fast = shell_tube({"geometry": {**GEOMETRY, "baffle_spacing": 0.9}, "shell_fluid": {**KEROSENE, "mass_flow": 300.0}})
    codes = {i["code"] for i in fast["issues"]}
    assert {"tube_span_too_long", "fluidelastic_instability"} <= codes


@pytest.mark.parametrize("change, code", [
    ({"geometry": {**GEOMETRY, "pitch": 0.019}}, "out_of_range"),
    ({"geometry": {**GEOMETRY, "baffle_cut": 0.6}}, "out_of_range"),
    ({"geometry": {**GEOMETRY, "layout": "rotated"}}, "invalid_option"),
    ({"geometry": {**GEOMETRY, "tube_count": 0}}, "out_of_range"),
    ({"geometry": GEOMETRY, "shell_fluid": {**KEROSENE, "viscosity": -1}}, "out_of_range"),
    ({"geometry": GEOMETRY, "tube_material": {"kind": "wood"}}, "invalid_option"),
])
def test_invalid(change, code):
    result = shell_tube({"shell_fluid": KEROSENE, **change})
    assert not result["ok"] and result["issues"][0]["code"] == code


def test_bell_inputs_feed_the_flowsheet_exchanger():
    from opd_engine.adapters import hx_geometry

    r = run()
    assert hx_geometry._check_bell(r["shell_tube"]["bell"]) == []
    out = json.loads(shell_tube_json(json.dumps({"geometry": GEOMETRY, "shell_fluid": KEROSENE})))
    assert out["ok"] and out["values"]["pressure_drop"]["unit"] == "Pa"


def test_added_mass_grows_in_tight_banks():
    assert module.added_mass(1.25, "triangular") > module.added_mass(1.5, "triangular") > 1
