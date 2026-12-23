"""Air cooler and fired heater (T159D)."""

import json
import math

import pytest

pytest.importorskip("thermo")

from opd_engine.heat_equipment import _air_side, lower_heating_value
from opd_engine.runtime import heat_equipment, heat_equipment_json, simulate
from test_units_t09 import BT, N2, WATER, one_unit, q, st

P = 1.5e5


def solved(T_in, T_out, comps=BT, x=None, F=100.0, package="PR"):
    x = x or {"benzene": 0.5, "toluene": 0.5}
    doc = one_unit({"id": "E-1", "type": "heater", "specs": {"temperature": q(T_out, "K")}}, comps,
                   {"in": st(T_in, P, F, x)}, ["out"], package)
    r = simulate(doc)
    assert r["converged"], r["issues"]
    return r["document"]


COOL, HEAT = solved(355.0, 325.0), solved(300.0, 340.0)


def run(doc, **request):
    r = heat_equipment(doc, {"unit": "E-1", **request})
    assert r["ok"], r["issues"]
    return {k: v["value"] for k, v in r["values"].items()}, [i["code"] for i in r["issues"]]


def codes(doc, **request):
    r = heat_equipment(doc, {"unit": "E-1", **request})
    assert not r["ok"]
    return [i["code"] for i in r["issues"]]


# --- Air cooler ----------------------------------------------------------------------------------

def test_bare_area_per_face_area_of_the_standard_bundle():
    # GPSA data book, 25.4 mm tubes on 63.5 mm pitch, four rows: 5.04.
    assert _air_side(4, 1, 3.0, 320.0)[1] == pytest.approx(5.04, rel=0.005)


def test_air_cooler_balances():
    v, _ = run(COOL, type="air_cooler")
    assert v["duty"] == pytest.approx(-COOL["results"]["units"]["E-1"]["duty"]["value"], rel=1e-6)
    rise = v["air_outlet_temperature"] - 308.15
    assert v["air_flow"] * 1007 * rise == pytest.approx(v["duty"])
    assert v["u_overall"] * v["area"] * v["f_correction"] * v["mean_temperature_difference"] == pytest.approx(v["duty"], rel=1e-3)
    assert v["air_flow"] == pytest.approx(1.2 * 3.0 * v["face_area"])
    # A liquid without phase change: the zoned mean difference is the counter-current LMTD.
    a, b = 355.0 - v["air_outlet_temperature"], 325.0 - 308.15
    assert v["mean_temperature_difference"] == pytest.approx((a - b) / math.log(a / b), rel=0.01)


def test_overall_coefficient_is_the_series_of_resistances():
    v, _ = run(COOL, type="air_cooler", process_coefficient=500.0)
    wall = 0.0254 * math.log(0.0254 / 0.0212) / 90
    assert 1 / v["u_overall"] == pytest.approx(1 / v["air_coefficient"] + wall + 1 / 500)


def test_more_rows_need_less_face_and_warmer_air_costs_area():
    four, _ = run(COOL, type="air_cooler", rows=4)
    six, _ = run(COOL, type="air_cooler", rows=6)
    warm, _ = run(COOL, type="air_cooler", rows=4, air_temperature=315.0)
    assert six["face_area"] < four["face_area"] < warm["face_area"]
    assert six["air_outlet_temperature"] > four["air_outlet_temperature"]
    assert six["air_pressure_drop"] > four["air_pressure_drop"]


def test_condensing_steam_has_no_crossflow_correction():
    doc = one_unit(
        {"id": "E-1", "type": "heater", "specs": {"vapor_fraction": q(0.0, "1")}}, WATER,
        {"in": st(None, P, 50.0, {"water": 1.0}, VF=1.0)}, ["out"])
    r = simulate(doc)
    assert r["converged"], r["issues"]
    v, warnings = run(r["document"], type="air_cooler", process_coefficient=5000.0)
    assert v["f_correction"] == pytest.approx(1.0, abs=1e-6) and warnings == []
    T = r["document"]["results"]["streams"]["OUT0"]["temperature"]["value"]
    a, b = T - 308.15, T - v["air_outlet_temperature"]
    assert v["mean_temperature_difference"] == pytest.approx((a - b) / math.log(a / b), rel=1e-3)


def test_air_cooler_refuses_what_it_cannot_do():
    assert codes(HEAT, type="air_cooler") == ["air_cooler_duty"]
    assert codes(COOL, type="air_cooler", air_temperature=330.0) == ["air_cooler_air"]
    assert codes(COOL, type="air_cooler", passes=6) == ["out_of_range"]


# --- Fired heater --------------------------------------------------------------------------------

@pytest.mark.parametrize("fuel, lhv", [("methane", 50.0), ("ethane", 47.5), ("propane", 46.35), ("hydrogen", 120.0)])
def test_lower_heating_values(fuel, lhv):  # MJ/kg, Perry
    mass = {"methane": 16.043, "ethane": 30.07, "propane": 44.097, "hydrogen": 2.016}[fuel]
    assert lower_heating_value(fuel) / mass / 1000 == pytest.approx(lhv, rel=0.005)


def test_stoichiometric_flame_temperature_of_methane():
    v, _ = run(HEAT, type="fired_heater", excess_air=0)
    assert v["flame_temperature"] == pytest.approx(2328, abs=10)  # textbook value without dissociation
    assert v["flue_oxygen"] == 0
    assert v["dew_temperature"] == pytest.approx(332, abs=2)


def test_fired_heater_balances():
    v, _ = run(HEAT, type="fired_heater", excess_air=0.2, heat_loss=0.03)
    assert v["fuel_energy"] == pytest.approx(v["duty"] + v["stack_loss"] + v["casing_loss"])
    assert v["efficiency"] == pytest.approx(v["duty"] / v["fuel_energy"])
    assert v["co2_flow"] / v["fuel_flow"] == pytest.approx(44.0095 / 16.043, rel=1e-4)
    # 1.2 × 17.2 kg of air per kg of methane; 3.8 % oxygen in the dry flue gas (by hand).
    assert v["air_flow"] / v["fuel_flow"] == pytest.approx(1.2 * 17.12, rel=0.005)
    assert v["flue_oxygen"] == pytest.approx(0.4 / (1 + 0.4 + 2.4 * 79 / 21))


def test_colder_stack_and_less_air_save_fuel():
    base, _ = run(HEAT, type="fired_heater")
    assert run(HEAT, type="fired_heater", stack_temperature=423.15)[0]["fuel_flow"] < base["fuel_flow"]
    assert run(HEAT, type="fired_heater", excess_air=0.4)[0]["fuel_flow"] > base["fuel_flow"]
    assert run(HEAT, type="fired_heater", air_temperature=450.0)[0]["fuel_flow"] < base["fuel_flow"]


def test_fired_heater_messages():
    assert codes(COOL, type="fired_heater") == ["fired_heater_duty"]
    assert codes(HEAT, type="fired_heater", stack_temperature=299.0) == ["fired_heater_stack"]
    assert codes(HEAT, type="fired_heater", stack_temperature=1500.0, excess_air=3.0) == ["fired_heater_no_heat"]
    assert codes(HEAT, type="fired_heater", fuel="coal") == ["invalid_option"]
    assert run(HEAT, type="fired_heater", stack_temperature=335.0)[1] == ["fired_heater_dew"]


# --- Both ----------------------------------------------------------------------------------------

def test_needs_a_solved_heater_and_a_known_type():
    assert codes({**HEAT, "results": None}, type="fired_heater") == ["heat_equipment_need_results"]
    assert codes(HEAT, type="fired_heater", unit="PROD0") == ["heat_equipment_need_results"]
    assert codes(HEAT, type="oven") == ["invalid_option"]


def test_json():
    r = json.loads(heat_equipment_json(json.dumps(HEAT), json.dumps({"unit": "E-1", "type": "fired_heater"})))
    assert r["ok"] and r["type"] == "fired_heater"
