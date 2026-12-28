"""Single- and multiple-effect evaporators (T157A)."""

import json
from pathlib import Path

import pytest

pytest.importorskip("chemicals")

from chemicals.iapws import Psat_IAPWS

from opd_engine.adapters.steam import _at_tp, _MW, _saturation
from opd_engine.runtime import evaporator, evaporator_json

SUGAR = {"feed": {"mass_flow": 22680 / 3600, "temperature": 299.85, "solute_fraction": 0.1}, "product_fraction": 0.5,
         "steam_pressure": 205500.0, "last_pressure": 13400.0, "heat_transfer_coefficients": [3123.0, 1987.0, 1136.0],
         "heat_capacity": [4190.0, -2350.0], "boiling_point_rise": [1.78, 6.22]}


def ask(**changes):
    result = evaporator({k: v for k, v in {**SUGAR, **changes}.items() if v is not None})
    assert result["ok"], result["issues"]
    return result


def value(result, name):
    return result["values"][name]["value"]


def codes(result):
    return {issue["code"] for issue in result["issues"]}


def test_single_effect_textbook():
    """Geankoplis, example 8.4-1: 149.3 m² and 4108 kg/h of steam."""
    r = ask(feed={"mass_flow": 9072 / 3600, "temperature": 311.0, "solute_fraction": 0.01}, product_fraction=0.015,
            steam_pressure=143300.0, last_pressure=101325.0, heat_transfer_coefficients=[1704.0], heat_capacity=[4140.0],
            boiling_point_rise=None)
    assert value(r, "area") == pytest.approx(149.3, rel=0.005)
    assert 3600 * value(r, "steam") == pytest.approx(4108, rel=0.005)
    assert 3600 * value(r, "evaporation") == pytest.approx(3024)


def test_triple_effect_textbook():
    """Geankoplis, example 8.5-1: 105 m² per effect, 8936 kg/h of steam, economy 2.03."""
    r = ask()
    assert value(r, "area") == pytest.approx(105.0, rel=0.01)
    assert 3600 * value(r, "steam") == pytest.approx(8936, rel=0.005)
    assert value(r, "steam_economy") == pytest.approx(2.03, rel=0.005)


def test_seawater_single_effect_balances():
    """D968 mass and energy closure at the published sizing point."""
    path = Path(__file__).resolve().parents[2] / "validation" / "evaporator-seawater-single.case.json"
    request = json.loads(path.read_text(encoding="utf-8"))["request"]
    assert request["steam_pressure"] == pytest.approx(Psat_IAPWS(355.15))
    assert request["last_pressure"] == pytest.approx(Psat_IAPWS(347.247))
    result = evaporator(request)
    assert result["ok"], result["issues"]
    effect, = result["effects"]
    feed = request["feed"]
    concentrate = value(result, "product_flow")
    vapour = value(result, "evaporation")
    assert concentrate + vapour == pytest.approx(feed["mass_flow"], rel=1e-7)
    assert concentrate * value(result, "product_fraction") == pytest.approx(
        feed["mass_flow"] * feed["solute_fraction"], rel=1e-7)

    boiling = effect["temperature"]["value"]
    saturation = effect["saturation"]["value"]
    pressure = effect["pressure"]["value"]
    assert boiling - saturation == pytest.approx(0.903)
    vapour_enthalpy = _at_tp(boiling, pressure).H() / _MW
    assert vapour_enthalpy > _saturation(pressure)[2].H() / _MW
    cp, = request["heat_capacity"]
    heat_into_solution = (concentrate * cp * (boiling - 273.15) + vapour * vapour_enthalpy
                          - feed["mass_flow"] * cp * (feed["temperature"] - 273.15))
    _, steam_liquid, steam_vapour = _saturation(request["steam_pressure"])
    steam_duty = value(result, "steam") * (steam_vapour.H() - steam_liquid.H()) / _MW
    assert heat_into_solution == pytest.approx(steam_duty, rel=1e-5)
    assert effect["duty"]["value"] == pytest.approx(steam_duty, rel=1e-5)


@pytest.mark.parametrize("arrangement", ["forward", "backward"])
def test_balances_close(arrangement):
    r = ask(arrangement=arrangement)
    effects = r["effects"]
    assert value(r, "product_flow") * 0.5 == pytest.approx(6.3 * 0.1)
    assert sum(e["evaporation"]["value"] for e in effects) == pytest.approx(6.3 * 0.8)
    for e in effects:
        assert e["duty"]["value"] == pytest.approx(
            e["heat_transfer_coefficient"]["value"] * value(r, "area") * e["driving_force"]["value"], rel=1e-6)
        assert e["temperature"]["value"] - e["saturation"]["value"] == pytest.approx(
            1.78 * e["fraction"]["value"] + 6.22 * e["fraction"]["value"] ** 2)
    pressures = [e["pressure"]["value"] for e in effects]
    assert pressures == sorted(pressures, reverse=True) and pressures[-1] == pytest.approx(13400, rel=1e-4)
    # The product leaves the last effect in forward feed and the first in backward feed.
    assert effects[-1 if arrangement == "forward" else 0]["fraction"]["value"] == pytest.approx(0.5)


def test_backward_feed_saves_steam_with_cold_feed():
    assert value(ask(arrangement="backward"), "steam_economy") > value(ask(), "steam_economy")


def test_more_effects_save_steam():
    economy = [value(ask(heat_transfer_coefficients=[2000.0] * n), "steam_economy") for n in range(1, 6)]
    assert economy == sorted(economy) and economy[0] < 1


@pytest.mark.parametrize("arrangement", ["forward", "backward"])
def test_rating_inverts_sizing(arrangement):
    sized = ask(arrangement=arrangement, product_fraction=0.3)
    rated = ask(arrangement=arrangement, product_fraction=None, area=value(sized, "area"))
    assert value(rated, "product_fraction") == pytest.approx(0.3, rel=1e-5)
    assert value(rated, "steam") == pytest.approx(value(sized, "steam"), rel=1e-5)


@pytest.mark.parametrize("changes, code", [
    ({"product_fraction": 0.05}, "evaporator_product"), ({"area": 100.0}, "evaporator_target"),
    ({"product_fraction": None}, "evaporator_target"), ({"steam_pressure": 1e4}, "evaporator_pressures"),
    ({"boiling_point_rise": [300.0]}, "evaporator_no_driving_force"),
    ({"product_fraction": None, "area": 1000.0}, "evaporator_dry"),
    ({"product_fraction": None, "area": 8.0, "arrangement": "backward"}, "evaporator_not_boiling"),
    ({"product_fraction": 0.105, "arrangement": "backward"}, "evaporator_not_boiling"),
    ({"heat_transfer_coefficients": []}, "invalid_option"), ({"arrangement": "parallel"}, "invalid_option"),
    ({"feed": None}, "out_of_range"), ({"heat_capacity": ["x"]}, "invalid_option"), ({"product_fraction": 1.0}, "out_of_range")])
def test_invalid(changes, code):
    result = evaporator({k: v for k, v in {**SUGAR, **changes}.items() if v is not None})
    assert not result["ok"] and codes(result) == {code}


def test_concentrated_product_warns():
    assert codes(ask(product_fraction=0.85)) == {"evaporator_concentrated"}


def test_json_call():
    assert json.loads(evaporator_json(json.dumps(SUGAR)))["ok"]
