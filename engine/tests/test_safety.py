"""Relief valve and storage tank sizing (T159E)."""

import json
import math

import pytest

pytest.importorskip("thermo")

from opd_engine.runtime import safety, safety_json

ATM = 101325.0
CAS = {"benzene": "71-43-2", "toluene": "108-88-3", "nitrogen": "7727-37-9", "water": "7732-18-5", "propane": "74-98-6"}


def q(value, unit="1"):
    return {"value": value, "unit": unit}


def document(z, T, vapor=0.0, mass_flow=1.0, density=1000.0, package="PR", **results):
    stream = {"temperature": q(T, "K"), "pressure": q(ATM, "Pa"), "vapor_fraction": q(vapor), "mole_fractions": z,
              "mass_flow": q(mass_flow, "kg/s"), "density": q(density, "kg/m3"),
              "volumetric_flow": q(mass_flow / density, "m3/s")}
    return {"components": [{"id": c, "name": c, "cas": CAS[c]} for c in z], "thermo": {"package": package},
            "results": {"converged": True, "streams": {"S1": stream}, **results}}


def run(doc, **request):
    r = safety(doc, {"stream": "S1", **request})
    assert r["ok"], r["issues"]
    return r


def value(r, name):
    return r["values"][name]["value"]


def codes(r):
    return [i["code"] for i in r["issues"]]


def test_critical_gas_flow_follows_the_ideal_nozzle():
    r = run(document({"nitrogen": 1.0}, 300.0, vapor=1.0, mass_flow=5.0, package="IDEAL"), type="relief", set_pressure=1.1e6)
    P1, k = value(r, "relieving_pressure"), value(r, "heat_capacity_ratio")
    assert P1 == pytest.approx(ATM + 1.1 * (1.1e6 - ATM))
    assert k == pytest.approx(1.40, abs=0.005)
    # Choked mass flux of an ideal gas, discharge coefficient 0.975.
    flux = P1 * math.sqrt(k * 0.0280134 / (8.314462618 * 300)) * (2 / (k + 1)) ** ((k + 1) / (2 * (k - 1)))
    assert value(r, "area") == pytest.approx(5.0 / (0.975 * flux), rel=2e-3)
    assert r["valve"]["critical"] is True and r["valve"]["count"] == 1
    assert value(r, "orifice_area") >= value(r, "area")
    assert value(r, "capacity") == pytest.approx(5.0 * value(r, "orifice_area") / value(r, "area"))


def test_back_pressure_makes_the_flow_subcritical_and_the_valve_larger():
    doc = document({"nitrogen": 1.0}, 300.0, vapor=1.0)
    free = run(doc, type="relief", set_pressure=1.1e6)
    held = run(doc, type="relief", set_pressure=1.1e6, back_pressure=9e5)
    assert held["valve"]["critical"] is False
    assert value(held, "area") > value(free, "area")
    assert codes(safety(doc, {"type": "relief", "stream": "S1", "set_pressure": 1.1e6, "back_pressure": 2e6})) == ["relief_back_pressure"]


def test_liquid_flow_follows_the_orifice_equation():
    r = run(document({"water": 1.0}, 298.15, mass_flow=20.0, package="IDEAL"), type="relief", case="liquid", set_pressure=1.1e6)
    head = value(r, "relieving_pressure") - ATM
    assert value(r, "area") == pytest.approx(20.0 / (0.65 * math.sqrt(2 * value(r, "density") * head)), rel=2e-3)
    assert r["valve"]["critical"] is None and not r["issues"]


def test_rupture_disk_and_large_flows():
    doc = document({"nitrogen": 1.0}, 300.0, vapor=1.0)
    plain, disk = (run(doc, type="relief", set_pressure=1.1e6, rupture_disk=d) for d in (False, True))
    assert value(disk, "area") == pytest.approx(value(plain, "area") / 0.9)
    many = run(doc, type="relief", set_pressure=1.1e6, mass_flow=100.0)
    assert many["valve"]["count"] > 1 and value(many, "orifice_area") >= value(many, "area")


def test_fire_case():
    doc = document({"propane": 1.0}, 300.0)
    r = run(doc, type="relief", case="fire", set_pressure=1.8e6, wetted_area=50.0)
    assert value(r, "relieving_pressure") == pytest.approx(ATM + 1.21 * (1.8e6 - ATM))
    assert value(r, "heat_input") == pytest.approx(43200 * 50**0.82)
    assert value(r, "mass_flow") == pytest.approx(value(r, "heat_input") / value(r, "latent_heat"))
    assert 2.0e5 < value(r, "latent_heat") < 3.3e5  # propane near 60 °C
    slow = run(doc, type="relief", case="fire", set_pressure=1.8e6, wetted_area=50.0, drainage=False)
    assert value(slow, "area") / value(r, "area") == pytest.approx(70900 / 43200)
    assert codes(safety(doc, {"type": "relief", "stream": "S1", "case": "fire", "set_pressure": 6e6, "wetted_area": 50.0})) \
        == ["diagram_no_equilibrium"]


def test_phase_that_does_not_fit_the_case_is_reported():
    doc = document({"water": 1.0}, 298.15, package="IDEAL")
    cold = safety(doc, {"type": "relief", "stream": "S1", "case": "gas", "set_pressure": 1.1e6})
    assert not cold["ok"] and codes(cold) == ["relief_phase"]
    hot = run(doc, type="relief", case="gas", set_pressure=1.1e6, temperature=500.0)
    assert value(hot, "temperature") == 500.0


def test_tank_volume_and_shell():
    r = run(document({"water": 1.0}, 298.15, mass_flow=10.0, package="IDEAL"), type="tank", time=30 * 86400.0, count=2, height_ratio=0.5)
    V, D, H = (value(r, k) for k in ("volume", "diameter", "height"))
    assert V == pytest.approx(0.01 * 30 * 86400 / 0.9 / 2)
    assert math.pi / 4 * D**2 * H == pytest.approx(V) and H == pytest.approx(D / 2)
    assert value(r, "shell_thickness") == pytest.approx((4.9 * D * (H - 0.3) / 160 + 1.5) / 1000)
    assert value(r, "vapor_pressure") == pytest.approx(3169, rel=0.02)
    assert r["roof"] == "fixed" and not r["issues"]


def test_small_tank_has_the_minimum_shell():
    r = run(document({"water": 1.0}, 298.15, mass_flow=0.1, package="IDEAL"), type="tank", time=86400.0, corrosion_allowance=0)
    assert value(r, "shell_thickness") == 0.005


def test_roof_follows_the_vapour_pressure():
    benzene = run(document({"benzene": 1.0}, 298.15, mass_flow=10.0, density=874.0), type="tank", time=10 * 86400.0)
    assert benzene["roof"] == "floating"  # 12.7 kPa
    propane = run(document({"propane": 1.0}, 298.15, mass_flow=1.0, density=490.0), type="tank", time=86400.0)
    assert propane["roof"] == "pressure" and codes(propane) == ["tank_vapor_pressure"]


@pytest.mark.parametrize("change,request_,code", [
    ({}, {"type": "tank", "stream": "S9", "time": 1.0}, "safety_need_results"),
    ({"converged": False}, {"type": "tank", "stream": "S1", "time": 1.0}, "safety_need_results"),
    ({}, {"type": "tank", "stream": "S1", "time": -1.0}, "out_of_range"),
    ({}, {"type": "tank", "stream": "S1", "time": 1.0, "count": 1.5}, "out_of_range"),
    ({}, {"type": "relief", "stream": "S1", "set_pressure": 5e4}, "out_of_range"),
    ({}, {"type": "relief", "stream": "S1", "set_pressure": 1e6, "case": "steam"}, "invalid_option"),
    ({}, {"type": "pipe", "stream": "S1"}, "invalid_option"),
])
def test_bad_input_is_reported(change, request_, code):
    doc = document({"water": 1.0}, 298.15, package="IDEAL", **change)
    r = json.loads(safety_json(json.dumps(doc), json.dumps(request_)))
    assert not r["ok"] and codes(r) == [code]


def test_vapour_cannot_be_stored_in_a_tank():
    assert codes(safety(document({"nitrogen": 1.0}, 300.0, vapor=1.0), {"type": "tank", "stream": "S1", "time": 1.0})) == ["tank_liquid"]
