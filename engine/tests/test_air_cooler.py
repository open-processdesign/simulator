"""Flowsheet air cooler, T210."""

import json

import jsonschema
import pytest

from opd_engine.heat_equipment import heat_equipment
from opd_engine.models import load
from opd_engine.runtime import simulate, utilities, validate
from test_models import FLASH, SCHEMA
from test_units_t09 import N2, one_unit, q, st


def cooler(specs, kind="air_cooler"):
    return one_unit({"id": "AC", "type": kind, "specs": specs}, N2,
                    {"in": st(360, 150000, 100, {"n2": 1})}, ["out"], "IDEAL")


def solved(doc):
    result = simulate(doc)
    assert result["converged"], result["issues"]
    return result["document"]


def test_air_cooler_temperature_and_balances():
    doc = solved(cooler({"temperature": q(330, "K"), "pressure_drop": q(5000, "Pa")}))
    results = doc["results"]
    out = results["streams"]["OUT0"]
    assert out["pressure"] == q(145000, "Pa")
    assert out["temperature"] == q(330, "K")
    assert out["molar_flow"] == q(100, "mol/s") and out["mole_fractions"] == {"n2": 1}
    values = {name: v["value"] for name, v in results["units"]["AC"].items()}
    # NIST Chemistry WebBook Shomate Cp for nitrogen near 345 K is about 29.2 J/(mol K).
    # 100 mol/s × 29.2 J/(mol K) × 30 K = 87.6 kW removed.
    assert values["duty"] == pytest.approx(-87600, rel=0.01)
    # The Analysis air model uses constant Cp of 1007 J/(kg K).
    assert values["air_flow"] * 1007 * (values["air_outlet_temperature"] - 308.15) == pytest.approx(-values["duty"])
    assert values["available_area"] >= values["required_area"] * (1 - 1e-6) > 0
    assert values["fan_power"] > 0
    for entry in (results["balance"]["units"]["AC"], results["balance"]["overall"]):
        assert abs(entry["energy_error"]["value"]) < 1e-8
        assert entry["mass_error"]["value"] == 0
        assert entry["work"] == q(0, "W")
    summary = utilities(doc, {})
    assert summary["ok"]
    assert [(row["result"], row["utility"], row["duty"]) for row in summary["loads"]] == [
        ("fan_power", "electricity", q(values["fan_power"], "W")),
    ]
    jsonschema.validate(doc, SCHEMA)
    json.dumps(doc, allow_nan=False)


def test_air_cooler_duty_agrees_with_direct_analysis():
    specs = {"duty": q(-87600, "W"), "pressure_drop": q(5000, "Pa")}
    air = {"rows": q(6, "1"), "passes": q(2, "1"), "air_temperature": q(305, "K"),
           "tube_length": q(8, "m"), "face_velocity": q(3.5, "m/s"), "fan_efficiency": q(0.7, "1")}
    doc = solved(cooler(specs | air))
    outlet = doc["results"]["streams"]["OUT0"]["temperature"]["value"]
    # 360 K − 87600 W / (100 mol/s × 29.2 J/(mol K)) = 330 K.
    assert outlet == pytest.approx(330, abs=0.3)
    direct = heat_equipment(solved(cooler(specs, "heater")), {
        "type": "air_cooler", "unit": "AC", **{k: v["value"] for k, v in air.items()},
    })
    assert direct["ok"], direct["issues"]
    values = doc["results"]["units"]["AC"]
    for name, result in direct["values"].items():
        assert values[name]["unit"] == result["unit"]
        expected = -result["value"] if name == "duty" else result["value"]
        assert values[name]["value"] == pytest.approx(expected, rel=1e-6)


@pytest.mark.parametrize(("specs", "code"), [
    ({}, "missing_spec"),
    ({"duty": q(-1, "W"), "temperature": q(330, "K")}, "conflicting_specs"),
    ({"duty": q(1000, "W")}, "out_of_range"),
    ({"temperature": q(370, "K")}, "air_cooler_duty"),
    ({"temperature": q(300, "K")}, "air_cooler_air"),
    ({"temperature": q(330, "K"), "pressure_drop": q(150000, "Pa")}, "out_of_range"),
    ({"temperature": q(330, "K"), "pressure_drop": q(-1, "Pa")}, "out_of_range"),
    ({"temperature": q(330, "K"), "passes": q(5, "1")}, "out_of_range"),
    ({"temperature": q(330, "K"), "rows": q(3.5, "1")}, "out_of_range"),
    ({"temperature": q(330, "K"), "air_temperature": q(32, "C")}, "non_si_unit"),
    ({"temperature": q(330, "K"), "vapor_fraction": q(1, "1")}, "unknown_spec"),
])
def test_impossible_specs_return_issues(specs, code):
    result = simulate(cooler(specs))
    assert not result["converged"]
    assert code in {issue["code"] for issue in result["issues"]}
    json.dumps(result, allow_nan=False)


def test_air_side_specs_are_checked_before_running():
    result = validate(cooler({"temperature": q(330, "K"), "fan_efficiency": q(1.1, "1")}))
    assert any(issue["code"] == "out_of_range" for issue in result)


def test_old_example_saves_unchanged(tmp_path):
    original = json.loads(FLASH.read_text(encoding="utf-8"))
    saved = tmp_path / FLASH.name
    saved.write_text(json.dumps(load(FLASH).to_dict(), allow_nan=False), encoding="utf-8")
    assert json.loads(saved.read_text(encoding="utf-8")) == original


def test_fixed_bundle_gives_back_the_sized_cooler_and_follows_the_weather():
    """T424: a bundle sized for one day, rated on others."""
    def at(**specs):
        doc = solved(cooler({"pressure_drop": q(5000, "Pa"), **specs}))
        balance = doc["results"]["balance"]["units"]["AC"]
        assert abs(balance["energy_error"]["value"]) < 1e-8
        return {k: v["value"] for k, v in doc["results"]["units"]["AC"].items()}

    sized = at(temperature=q(330, "K"))
    width = q(sized["width"], "m")
    same = at(bundle_width=width)
    assert same["temperature"] == pytest.approx(330, abs=1e-3)
    for name in ("duty", "air_flow", "air_outlet_temperature", "u_overall", "fan_power", "required_area"):
        assert same[name] == pytest.approx(sized[name], rel=1e-4)
    hot, cold, slow = at(bundle_width=width, air_temperature=q(318.15, "K")), at(bundle_width=width, air_temperature=q(288.15, "K")), at(bundle_width=width, face_velocity=q(1.5, "m/s"))
    assert cold["temperature"] < 330 < hot["temperature"] and slow["temperature"] > 330
    # nearly constant U and capacity rates: the effectiveness hardly depends on the air temperature
    share = [(360 - r["temperature"]) / (360 - T) for r, T in ((same, 308.15), (hot, 318.15), (cold, 288.15))]
    assert max(share) - min(share) < 0.01


def test_fixed_bundle_needs_a_width_and_warm_feed():
    assert "conflicting_specs" in {i["code"] for i in validate(cooler({"bundle_width": q(2, "m"), "duty": q(-1e4, "W")}))}
    assert "out_of_range" in {i["code"] for i in validate(cooler({"bundle_width": q(0, "m")}))}
    result = simulate(cooler({"bundle_width": q(2, "m"), "air_temperature": q(333, "K"), "temperature": q(340, "K")}))
    assert not result["converged"]
