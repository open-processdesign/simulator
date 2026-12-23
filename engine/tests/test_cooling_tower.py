"""Cooling tower heat and water balances (T216) against tables and hand calculations."""

import json
import math

import pytest

from opd_engine.cooling_tower import (cooling_tower, enthalpy, humidity_from_wet_bulb, merkel, saturated_enthalpy,
                                      saturation_ratio)

ATM = 101325.0
BASE = {"water_flow": 1000.0, "hot_water_temperature": 313.15, "cold_water_temperature": 303.15,
        "wet_bulb_temperature": 298.15, "dry_bulb_temperature": 305.15}


@pytest.mark.parametrize(("t", "ws", "hs"), [(20, 0.014758, 57.555), (25, 0.020170, 76.475), (30, 0.027329, 100.006)])
def test_saturated_air_against_the_ashrae_table(t, ws, hs):
    """ASHRAE Fundamentals (2017) ch. 1, table 2; the table includes the enhancement factor (about 0.4 %)."""
    assert saturation_ratio(t + 273.15, ATM) == pytest.approx(ws, rel=6e-3)
    assert saturated_enthalpy(t + 273.15, ATM) == pytest.approx(hs, rel=5e-3)


def test_wet_bulb_equal_to_dry_bulb_is_saturated():
    for T in (285.0, 300.0, 315.0):
        assert humidity_from_wet_bulb(T, T, ATM) == pytest.approx(saturation_ratio(T, ATM), rel=1e-12)
    assert humidity_from_wet_bulb(305.15, 298.15, ATM) < saturation_ratio(298.15, ATM)


def test_a_tower_at_altitude():
    """At 85 kPa water boils below 100 °C; thinner air holds more water at the same temperature."""
    high, low = cooling_tower({**BASE, "pressure": 85000.0}), cooling_tower(BASE)
    assert high["ok"], high["issues"]
    assert high["values"]["outlet_air_temperature"]["value"] < BASE["hot_water_temperature"]
    assert high["values"]["outlet_humidity"]["value"] > low["values"]["outlet_humidity"]["value"]


def chebyshev(T_cold, T_hot, h_in, lg):
    """CTI ATC-105 four-point Chebyshev estimate of KaV/L."""
    total = 0.0
    for share in (0.1, 0.4, 0.6, 0.9):
        T = T_cold + share * (T_hot - T_cold)
        total += 4.186 / (saturated_enthalpy(T, ATM) - (h_in + lg * 4.186 * (T - T_cold)))
    return total * (T_hot - T_cold) / 4


def test_balances_and_merkel_number():
    r = cooling_tower(BASE)
    assert r["ok"], r["issues"]
    v = {k: x["value"] for k, x in r["values"].items()}
    L, G = 1000.0, v["air_flow"]
    assert v["liquid_gas_ratio"] == pytest.approx(L / G)
    assert v["liquid_gas_ratio"] == pytest.approx(v["largest_liquid_gas_ratio"] / 1.3)
    # Heat given by the water is taken up by the air.
    assert v["heat_load"] == pytest.approx(L * 4186 * 10)
    assert G * (v["outlet_enthalpy"] - v["inlet_enthalpy"]) == pytest.approx(v["heat_load"], rel=1e-12)
    assert v["inlet_enthalpy"] == pytest.approx(1e3 * enthalpy(305.15, v["inlet_humidity"]), rel=1e-12)
    # Leaving air is saturated at the operating line's end.
    assert 1e3 * saturated_enthalpy(v["outlet_air_temperature"], ATM) == pytest.approx(v["outlet_enthalpy"], rel=1e-9)
    # Water balance with 4 cycles and 0.02 % drift.
    E, D, B = v["evaporation"], v["drift_loss"], v["blowdown"]
    assert E == pytest.approx(G * (v["outlet_humidity"] - v["inlet_humidity"]), rel=1e-12)
    assert D == pytest.approx(0.0002 * L)
    assert B == pytest.approx(E / 3 - D)
    assert v["makeup"] == pytest.approx(E + D + B)
    # Rule of thumb: about 0.085 % of the flow per °F of range (Perry's §12).
    assert E / L == pytest.approx(0.00085 * 18, rel=0.15)
    h_in = v["inlet_enthalpy"] / 1e3
    assert v["merkel_number"] == pytest.approx(chebyshev(303.15, 313.15, h_in, v["liquid_gas_ratio"]), rel=0.01)
    fine = merkel(303.15, 313.15, h_in, v["liquid_gas_ratio"], ATM, intervals=2000)
    assert v["merkel_number"] == pytest.approx(fine, rel=1e-6)
    assert r["profile"][0]["air_enthalpy"] == pytest.approx(v["inlet_enthalpy"])
    assert r["profile"][-1]["air_enthalpy"] == pytest.approx(v["outlet_enthalpy"])


def test_largest_ratio_is_where_the_lines_touch():
    v = cooling_tower(BASE)["values"]
    largest, h_in = v["largest_liquid_gas_ratio"]["value"], v["inlet_enthalpy"]["value"] / 1e3
    assert math.isfinite(merkel(303.15, 313.15, h_in, largest * 0.999, ATM))
    assert math.isinf(merkel(303.15, 313.15, h_in, largest * 1.001, ATM))
    more_air = cooling_tower({**BASE, "liquid_gas_ratio": 0.5 * largest})["values"]
    assert more_air["merkel_number"]["value"] < v["merkel_number"]["value"]


def test_more_cycles_less_blowdown_and_no_blowdown_warning():
    few = cooling_tower({**BASE, "cycles": 2})["values"]["blowdown"]["value"]
    many = cooling_tower({**BASE, "cycles": 8})["values"]["blowdown"]["value"]
    assert many < few
    r = cooling_tower({**BASE, "cycles": 50, "drift": 0.002})
    assert r["values"]["blowdown"]["value"] == 0
    assert [i.code for i in r["issues"]] == ["cooling_tower_no_blowdown"]
    close = cooling_tower({**BASE, "cold_water_temperature": 300.15})
    assert [i.code for i in close["issues"]] == ["cooling_tower_close_approach"]


@pytest.mark.parametrize(("changes", "code"), [
    ({"cold_water_temperature": 313.15}, "cooling_tower_range"),
    ({"cold_water_temperature": 298.0}, "cooling_tower_approach"),
    ({"dry_bulb_temperature": 290.0}, "cooling_tower_dry_bulb"),
    ({"liquid_gas_ratio": 5.0}, "cooling_tower_too_little_air"),
    ({"liquid_gas_ratio": 1.0, "ratio_to_minimum": 1.2}, "invalid_option"),
    ({"fans": 2}, "invalid_option"),
    ({"water_flow": -1}, "out_of_range"),
    ({"water_flow": None}, "missing_spec"),
])
def test_bad_requests(changes, code):
    request = {k: v for k, v in {**BASE, **changes}.items() if v is not None}
    r = cooling_tower(request)
    assert not r["ok"] and r["issues"][0].code == code


def test_the_app_gets_json():
    from opd_engine.runtime import cooling_tower_json

    answer = json.loads(cooling_tower_json(json.dumps(BASE)))
    assert answer["ok"] and answer["values"]["makeup"]["unit"] == "kg/s"
    assert json.loads(cooling_tower_json("{}"))["issues"][0]["severity"] == "error"
