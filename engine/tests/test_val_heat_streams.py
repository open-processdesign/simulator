"""Heaters and two-stream exchangers against reference equations of state and exact solutions (T770 to T775).

The limits were set from the usual accuracy of each method: 0.3 % for GERG-2008, 0.02 % for IF97, 1 % for a cubic equation
in a gas, 4 % for a cubic equation with evaporation or a liquid (validation/README.md: 0.5 to 4 % for duties).
"""

import math
import random

import pytest

pytest.importorskip("thermo")

from reference_fluids import HEATING, MOLAR_MASS, component
from test_heat_exchanger_zones import hx
from test_units_t09 import BT, ENGINE, one_unit, q, solve, st

from opd_engine import adapter

GASES = {"nitrogen", "methane", "carbon dioxide", "ethane", "hydrogen"}
BY_METHOD = ([("GERG2008", r, 0.003) for r in HEATING if r[0] in GASES | {"propane", "isobutane"}]
             + [("IAPWS97", r, 2e-4) for r in HEATING if r[0] == "water"]
             + [("SRK", r, 0.01 if r[0] in GASES else 0.04) for r in HEATING if r[0] != "water"])


def heater(specs, fluid, T, P, package, F=2.0):
    doc = one_unit({"id": "H", "type": "heater", "specs": specs}, component(fluid), {"in": st(T, P, F, {"f": 1.0})}, ["out"], package)
    results = solve(doc)[0]
    return results["units"]["H"]["duty"]["value"], results["streams"]["OUT0"]


def errors(doc):
    result = ENGINE.simulate(doc)
    assert not result.converged
    return [i.code for i in result.issues if i.severity is adapter.Severity.ERROR]


@pytest.mark.parametrize(("package", "row", "limit"), BY_METHOD, ids=lambda v: f"{v[0]}-{v[3]}K" if isinstance(v, tuple) else str(v))
def test_duty_between_two_temperatures(package, row, limit):
    fluid, P, low, high, h_low, h_high = row
    expected = 2.0 * MOLAR_MASS[fluid] / 1000 * (h_high - h_low)
    assert heater({"temperature": q(high, "K")}, fluid, low, P, package)[0] == pytest.approx(expected, rel=limit)
    assert heater({"temperature": q(low, "K")}, fluid, high, P, package)[0] == pytest.approx(-expected, rel=limit)


@pytest.mark.parametrize(("package", "row", "limit"), [c for c in BY_METHOD if c[0] != "SRK"],
                         ids=lambda v: f"{v[0]}-{v[3]}K" if isinstance(v, tuple) else str(v))
def test_outlet_of_a_given_duty(package, row, limit):
    """The duty of the reference equation brings the engine to its temperature, heating and cooling."""
    fluid, P, low, high, h_low, h_high = row
    for start, end, dh in ((low, high, h_high - h_low), (high, low, h_low - h_high)):
        out = heater({"duty": q(2.0 * MOLAR_MASS[fluid] / 1000 * dh, "W")}, fluid, start, P, package)[1]
        assert out["temperature"]["value"] == pytest.approx(end, abs=0.03 if package == "IAPWS97" else 0.5)


def test_evaporating_water_partly():
    """The quality from the lever rule on the IF97 table at 1 MPa: h_f 762.68, h_g 2777.12 kJ/kg, 453.03 K."""
    P, quality = 1e6, 0.3
    duty = 18.01528 / 1000 * (quality * (2777.12e3 - 762.68e3))
    doc = one_unit({"id": "H", "type": "heater", "specs": {"duty": q(duty, "W")}}, component("water"),
                   {"in": st(None, P, 1.0, {"f": 1.0}, VF=0.0)}, ["out"], "IAPWS97")
    out = solve(doc)[0]["streams"]["OUT0"]
    assert out["vapor_fraction"]["value"] == pytest.approx(quality, abs=2e-4)
    assert out["temperature"]["value"] == pytest.approx(453.03, abs=0.01)


def test_heater_specifications_agree_and_scale():
    rng = random.Random(0)
    for _ in range(12):
        z, T, F = rng.uniform(0.05, 0.95), rng.uniform(300, 430), rng.uniform(1, 200)
        P, drop, end = rng.uniform(1e5, 6e5), rng.uniform(0, 2e4), rng.uniform(300, 430)
        x = {"benzene": z, "toluene": 1 - z}

        def run(specs, flow=F, comps=BT):
            r = solve(one_unit({"id": "H", "type": "heater", "specs": {**specs, "pressure_drop": q(drop, "Pa")}}, comps,
                               {"in": st(T, P, flow, x)}, ["out"], "SRK"))[0]
            return r["units"]["H"]["duty"]["value"], r["streams"]["OUT0"]

        duty, out = run({"temperature": q(end, "K")})
        _, again = run({"duty": q(duty, "W")})
        assert again["temperature"]["value"] == pytest.approx(end, abs=1e-3)
        assert again["vapor_fraction"]["value"] == pytest.approx(out["vapor_fraction"]["value"], abs=1e-4)
        assert out["pressure"]["value"] == pytest.approx(P - drop)
        assert run({"temperature": q(end, "K")}, 2 * F)[0] == pytest.approx(2 * duty, rel=1e-9)
        assert run({"temperature": q(end, "K")}, comps=BT[::-1])[0] == pytest.approx(duty, rel=1e-6)
        if 0 < out["vapor_fraction"]["value"] < 1:
            assert run({"vapor_fraction": q(out["vapor_fraction"]["value"], "1")})[0] == pytest.approx(duty, rel=1e-5)


def test_heater_without_duty_is_a_valve():
    feed = {"in": st(390.0, 3e5, 10.0, {"benzene": 0.5, "toluene": 0.5})}
    heated = solve(one_unit({"id": "U", "type": "heater", "specs": {"duty": q(0.0, "W"), "pressure": q(101325, "Pa")}}, BT, feed, ["out"]))[0]
    valve = solve(one_unit({"id": "U", "type": "valve", "specs": {"pressure": q(101325, "Pa")}}, BT, feed, ["out"]))[0]
    a, b = (r["streams"]["OUT0"] for r in (heated, valve))
    assert a["temperature"]["value"] == pytest.approx(b["temperature"]["value"], abs=1e-6)
    assert a["vapor_fraction"]["value"] == pytest.approx(b["vapor_fraction"]["value"], abs=1e-6) and b["vapor_fraction"]["value"] > 0


@pytest.mark.parametrize("specs", [{}, {"temperature": q(350, "K"), "duty": q(1e4, "W")}, {"temperature": q(350, "K"), "pressure_drop": q(2e5, "Pa")},
                                   {"temperature": q(-5, "K")}, {"vapor_fraction": q(1.4, "1")}, {"duty": q(-1e9, "W")}])
def test_heater_that_cannot_be(specs):
    assert errors(one_unit({"id": "H", "type": "heater", "specs": specs}, BT, {"in": st(320.0, 101325, 1.0, {"benzene": 0.5, "toluene": 0.5})}, ["out"]))


# ---- two streams; nitrogen as an ideal gas between 300 and 400 K has a heat capacity constant within 0.3 %

CP_N2 = 29.25


def gas_hx(specs, hot_flow, cold_flow, **options):
    x = {"water": 0.0, "n2": 1.0}
    doc = hx(specs, st(400.0, 101325, hot_flow, x), st(300.0, 101325, cold_flow, x))
    if options:
        doc["units"][0].setdefault("options", {}).update(options)
    return doc


def value(doc):
    return {k: v["value"] for k, v in solve(doc)[0]["units"]["E-1"].items() if isinstance(v, dict) and "value" in v}


@pytest.mark.parametrize("ntu", [0.3, 1.0, 3.0, 8.0])
@pytest.mark.parametrize(("hot_flow", "cold_flow"), [(2.0, 8.0), (2.0, 4.0), (2.0, 2.0), (5.0, 2.0)])
def test_counter_current_effectiveness(hot_flow, cold_flow, ntu):
    """ε = (1 − exp(−N(1 − C)))/(1 − C exp(−N(1 − C))), N/(1 + N) for equal flows (Kays and London)."""
    least = min(hot_flow, cold_flow)
    c = least / max(hot_flow, cold_flow)
    e = value(gas_hx({"ua": q(ntu * least * CP_N2, "W/K")}, hot_flow, cold_flow))
    expected = ntu / (1 + ntu) if c == 1 else (1 - math.exp(-ntu * (1 - c))) / (1 - c * math.exp(-ntu * (1 - c)))
    assert e["duty"] / (least * CP_N2 * 100) == pytest.approx(expected, abs=4e-3)
    assert e["ua"] == pytest.approx(ntu * least * CP_N2, rel=1e-6)


def test_a_large_exchanger_reaches_the_inlet_temperature_of_the_other_side():
    e = value(gas_hx({"ua": q(2.0 * CP_N2 * 40, "W/K")}, 2.0, 4.0))
    assert e["hot_outlet_temperature"] == pytest.approx(300.0, abs=1e-3)
    assert e["cold_outlet_temperature"] == pytest.approx(350.0, abs=0.3)
    other = value(gas_hx({"ua": q(2.0 * CP_N2 * 40, "W/K")}, 4.0, 2.0))
    assert other["cold_outlet_temperature"] == pytest.approx(400.0, abs=1e-3)


@pytest.mark.parametrize("ntu", [0.5, 2.0])
def test_condensing_steam_has_the_effectiveness_of_an_evaporator(ntu):
    """One side at constant temperature: ε = 1 − exp(−N)."""
    cold_flow = 10.0
    doc = hx({"ua": q(ntu * cold_flow * 29.2, "W/K")}, st(None, 101325, 5.0, {"water": 1.0, "n2": 0.0}, VF=1.0), st(300.0, 101325, cold_flow, {"water": 0.0, "n2": 1.0}))
    e = value(doc)
    assert (e["cold_outlet_temperature"] - 300) / (373.12 - 300) == pytest.approx(1 - math.exp(-ntu), abs=3e-3)
    assert e["hot_outlet_temperature"] == pytest.approx(373.12, abs=0.05)


def test_every_specification_describes_the_same_exchanger():
    rng = random.Random(1)
    for flow in ({}, {"flow": "co_current"}):
        for _ in range(6):
            hot, cold, share = rng.uniform(1, 5), rng.uniform(1, 5), rng.uniform(0.1, 0.45)
            base = value(gas_hx({"duty": q(share * min(hot, cold) * CP_N2 * 100, "W")}, hot, cold, **flow))
            for specs in ({"hot_outlet_temperature": q(base["hot_outlet_temperature"], "K")}, {"cold_outlet_temperature": q(base["cold_outlet_temperature"], "K")},
                          {"ua": q(base["ua"], "W/K")}, {"u_overall": q(50.0, "W/m2/K"), "area": q(base["ua"] / 50.0, "m2")}):
                assert value(gas_hx(specs, hot, cold, **flow))["duty"] == pytest.approx(base["duty"], rel=1e-6)
            larger = value(gas_hx({"ua": q(1.3 * base["ua"], "W/K")}, hot, cold, **flow))
            assert larger["duty"] > base["duty"] and larger["minimum_approach"] < base["minimum_approach"]


def test_heat_given_is_heat_taken_with_pressure_drops():
    specs = {"hot_outlet_temperature": q(340.0, "K"), "hot_pressure_drop": q(2e4, "Pa"), "cold_pressure_drop": q(1e4, "Pa")}
    feeds = {"hot_in": st(400.0, 3e5, 10.0, {"benzene": 0.3, "toluene": 0.7}), "cold_in": st(300.0, 2e5, 12.0, {"benzene": 0.9, "toluene": 0.1})}
    r = solve(one_unit({"id": "E-1", "type": "heat_exchanger", "specs": specs}, BT, feeds, ["hot_out", "cold_out"]))[0]
    ends = r["streams"]
    assert (ends["OUT0"]["pressure"]["value"], ends["OUT1"]["pressure"]["value"]) == pytest.approx((2.8e5, 1.9e5))

    def duty(T1, P, T2, drop, flow, x):
        heat = solve(one_unit({"id": "H", "type": "heater", "specs": {"temperature": q(T2, "K"), "pressure_drop": q(drop, "Pa")}}, BT, {"in": st(T1, P, flow, x)}, ["out"]))[0]
        return heat["units"]["H"]["duty"]["value"]

    given = duty(400.0, 3e5, 340.0, 2e4, 10.0, {"benzene": 0.3, "toluene": 0.7})
    taken = duty(300.0, 2e5, ends["OUT1"]["temperature"]["value"], 1e4, 12.0, {"benzene": 0.9, "toluene": 0.1})
    assert r["units"]["E-1"]["duty"]["value"] == pytest.approx(-given, rel=1e-7)
    assert taken == pytest.approx(-given, rel=1e-5)


@pytest.mark.parametrize(("specs", "code"), [
    ({"cold_outlet_temperature": q(410.0, "K")}, "temperature_cross"), ({"duty": q(-1e3, "W")}, None), ({}, None),
    ({"ua": q(100.0, "W/K"), "duty": q(1e3, "W")}, None), ({"u_overall": q(50.0, "W/m2/K")}, None)])
def test_exchanger_that_cannot_be(specs, code):
    found = errors(gas_hx(specs, 2.0, 2.0))
    assert found and (code is None or found == [code])


def test_a_cold_stream_hotter_than_the_hot_one_is_refused():
    x = {"water": 0.0, "n2": 1.0}
    assert errors(hx({"ua": q(100.0, "W/K")}, st(300.0, 101325, 1.0, x), st(400.0, 101325, 1.0, x))) == ["temperature_cross"]
