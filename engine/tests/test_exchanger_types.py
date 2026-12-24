"""Plate and Bell–Delaware geometry of the flowsheet's exchanger (T422, T423) against the separate calculators."""

import copy
import json
from pathlib import Path

import pytest

from opd_engine.plate_exchanger import plate_exchanger
from opd_engine.runtime import simulate
from opd_engine.shell_tube import shell_tube

EXAMPLE = json.loads((Path(__file__).resolve().parents[2] / "examples" / "toluene-cooler-shell-and-tube.opd.json").read_text(encoding="utf-8"))
BUNDLE = {k: v for k, v in next(u for u in EXAMPLE["units"] if u["id"] == "E-101")["options"]["geometry"].items() if k != "bell"}
PLATES = {"type": "plate", "plates": 21, "chevron_angle": 45}


def solve(geometry, **specs):
    doc = copy.deepcopy(EXAMPLE)
    unit = next(u for u in doc["units"] if u["id"] == "E-101")
    unit["options"] = {"geometry": geometry}
    unit["specs"] = specs
    answer = simulate(doc)
    assert answer["converged"], answer["issues"]
    return answer["document"], {k: v["value"] for k, v in answer["document"]["results"]["units"]["E-101"].items()}, answer["issues"]


def test_rated_plates_agree_with_the_calculator():
    doc, r, _ = solve(PLATES)
    assert r["overdesign"] == pytest.approx(0, abs=1e-5)
    alone = plate_exchanger(doc, {"unit": "E-101", "plates": 21, "max_pressure_drop": 1e7})
    assert alone["ok"], alone["issues"]
    assert r["area"] == pytest.approx(alone["values"]["area"]["value"], rel=1e-9)
    assert r["u_overall"] == pytest.approx(alone["values"]["u_overall"]["value"], rel=1e-3)
    for side in ("hot", "cold"):
        assert r[f"pressure_drop_{side}"] == pytest.approx(alone["sides"][side]["pressure_drop"]["value"], rel=2e-3)
        assert r[f"h_{side}"] == pytest.approx(alone["sides"][side]["coefficient"]["value"], rel=2e-3)


def test_more_plates_transfer_more_at_less_pressure_drop():
    _, few, _ = solve(PLATES)
    _, many, _ = solve({**PLATES, "plates": 41})
    assert many["duty"] > few["duty"] and many["pressure_drop_hot"] < few["pressure_drop_hot"]


def test_over_design_with_a_given_outlet_temperature():
    _, r, _ = solve(PLATES, hot_outlet_temperature={"value": 330.0, "unit": "K"})
    assert r["overdesign"] == pytest.approx(r["u_overall"] * r["area"] / r["ua"] - 1, rel=1e-9)


def test_bell_delaware_uses_both_corrections_of_the_calculator():
    geometry = {**BUNDLE, "type": "bell_delaware", "baffle_cut": 0.25}
    doc, r, _ = solve(geometry)
    streams = doc["results"]["streams"]
    outer = "cold" if BUNDLE.get("tube_side", "cold") == "hot" else "hot"
    ports = {p["port"]: s["id"] for s in doc["streams"] for p in (s["from"], s["to"]) if p["unit"] == "E-101"}
    inlet, outlet = streams[ports[f"{outer}_in"]], streams[ports[f"{outer}_out"]]
    from opd_engine.calc.solved import fluid, thermo_of

    f = fluid(thermo_of(doc), [inlet, outlet], "E-101")
    alone = shell_tube({"geometry": {k: v for k, v in geometry.items() if k in (
        "shell_inner_diameter", "tube_outer_diameter", "tube_inner_diameter", "tube_count", "tube_length", "pitch", "layout", "baffle_spacing", "baffle_cut")},
        "shell_fluid": {"mass_flow": f.m, "density": f.rho, "viscosity": f.mu, "heat_capacity": f.cp, "conductivity": f.k}})
    assert r[f"h_{outer}"] == pytest.approx(alone["values"]["h"]["value"], rel=1e-3)
    assert r[f"pressure_drop_{outer}"] == pytest.approx(alone["values"]["pressure_drop"]["value"], rel=2e-3)
    assert r["ua"] == pytest.approx(r["u_overall"] * r["area"] * r["f_correction"], rel=1e-4)
    # Leakage and bypass lower the shell-side pressure drop below Kern's, which has none.
    _, kern, _ = solve(BUNDLE)
    assert r[f"pressure_drop_{outer}"] < kern["pressure_drop_shell"]


def test_warnings_name_the_unit():
    _, _, issues = solve({**PLATES, "plates": 901})
    found = next(i for i in issues if i["code"].startswith("plate_exchanger_reynolds"))
    assert found["target"]["id"] == "E-101"


@pytest.mark.parametrize(("geometry", "option"), [({"type": "plate"}, "plates"), ({**PLATES, "chevron_angle": 5}, "chevron_angle"),
                                                  ({**BUNDLE, "type": "bell_delaware", "baffle_cut": 0.7}, "baffle_cut"), ({"type": "bell_delaware"}, "tube_outer_diameter"),
                                                  ({**BUNDLE, "type": "bell_delaware", "seal_strips": "two"}, "seal_strips")])
def test_bad_fields_are_named(geometry, option):
    doc = copy.deepcopy(EXAMPLE)
    unit = next(u for u in doc["units"] if u["id"] == "E-101")
    unit["options"], unit["specs"] = {"geometry": geometry}, {}
    answer = simulate(doc)
    assert not answer["converged"] and answer["issues"][0]["params"]["option"] == f"geometry.{option}", answer["issues"]
