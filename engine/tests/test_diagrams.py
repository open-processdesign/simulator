"""Phase diagrams and property curves (T143A)."""

import json

import pytest

pytest.importorskip("thermo")

from opd_engine.adapters.reference import _Thermo
from opd_engine.models import Flowsheet
from opd_engine.runtime import diagram, diagram_json

ATM = 101325.0
CAS = {"ethanol": "64-17-5", "water": "7732-18-5", "butanol": "71-36-3", "benzene": "71-43-2", "toluene": "108-88-3",
       "methane": "74-82-8", "ethane": "74-84-0", "propane": "74-98-6", "butane": "106-97-8", "pentane": "109-66-0"}


def doc(package, *names):
    return {"components": [{"id": n, "name": n, "cas": CAS[n]} for n in names], "thermo": {"package": package}}


def codes(result):
    return {i["code"] for i in result["issues"]}


def column(result, name):
    return result["columns"][name]["values"]


def test_benzene_toluene_txy():
    # 1 atm: x = 0.5 boils at 92.1 °C with y = 0.713 (McCabe, Smith & Harriott, Unit Operations).
    r = diagram(doc("IDEAL", "benzene", "toluene"), {"type": "txy", "i": "benzene", "j": "toluene", "pressure": ATM})
    k = column(r, "x").index(0.5)
    assert column(r, "bubble")[k] == pytest.approx(365.3, abs=0.4)
    assert column(r, "y")[k] == pytest.approx(0.713, abs=0.005)
    assert r["azeotropes"] == [] and r["issues"] == []
    assert column(r, "bubble")[0] == pytest.approx(column(r, "dew")[0], abs=1e-6)


def test_composition_axis_follows_the_requested_component():
    d = doc("IDEAL", "benzene", "toluene")
    a = diagram(d, {"type": "pxy", "i": "benzene", "j": "toluene", "temperature": 365.0, "points": 11})
    b = diagram(d, {"type": "pxy", "i": "toluene", "j": "benzene", "temperature": 365.0, "points": 11})
    assert column(a, "bubble") == pytest.approx(column(b, "bubble")[::-1], rel=1e-8)


def test_ethanol_water_azeotrope():
    # 1 atm: x = 0.894, 78.2 °C. The curves almost touch there, so x is sensitive to the parameters.
    r = diagram(doc("WILSON", "ethanol", "water"), {"type": "txy", "i": "ethanol", "j": "water", "pressure": ATM})
    (azeotrope,) = r["azeotropes"]
    assert azeotrope["x"]["value"] == pytest.approx(0.894, abs=0.03)
    assert azeotrope["temperature"]["value"] == pytest.approx(351.3, abs=0.3)


def test_a_pair_that_splits_into_two_liquids_is_flagged():
    r = diagram(doc("NRTL", "butanol", "water"), {"type": "txy", "i": "butanol", "j": "water", "pressure": ATM})
    assert "diagram_two_liquids" in codes(r) and r["azeotropes"] == []


def test_gaps_above_a_critical_point():
    r = diagram(doc("PR", "methane", "pentane"), {"type": "pxy", "i": "methane", "j": "pentane", "temperature": 310.0, "points": 11})
    assert r["ok"] and "diagram_gaps" in codes(r)
    assert column(r, "bubble")[0] is not None and column(r, "bubble")[-1] is None


@pytest.mark.parametrize("package", ["PR", "SRK"])
def test_envelope_agrees_with_separate_flashes(package):
    d = doc(package, "ethane", "butane")
    r = diagram(d, {"type": "envelope", "mole_fractions": {"ethane": 0.5, "butane": 0.5}})
    assert r["ok"] and "envelope_incomplete" not in codes(r)
    T, P, first_bubble = column(r, "temperature"), column(r, "pressure"), r["bubble_from"]
    th = _Thermo(Flowsheet.model_validate({**d, "format": "opd-flowsheet", "version": "0.1", "name": "t", "units": [], "streams": []}))
    for k in range(0, len(T), 3):
        if P[k] < 3e6:
            VF = 1.0 if k < first_bubble else 0.0
            assert th.flash_raw([0.5, 0.5], P=P[k], VF=VF).T == pytest.approx(T[k], abs=0.01)
    assert P[0] == pytest.approx(1e5) and P[-1] < 2.5e5


def test_retrograde_gas_and_its_characteristic_points():
    z = {"methane": 0.9, "ethane": 0.05, "propane": 0.03, "butane": 0.02}
    r = diagram(doc("PR", *z), {"type": "envelope", "mole_fractions": z})
    critical, bar, therm = (r[k] for k in ("critical", "cricondenbar", "cricondentherm"))
    # Lean gas: the critical point lies on the bubble side, below the cricondenbar.
    assert critical["temperature"]["value"] < bar["temperature"]["value"] < therm["temperature"]["value"]
    assert therm["pressure"]["value"] < critical["pressure"]["value"] < bar["pressure"]["value"]
    assert max(column(r, "pressure")) <= bar["pressure"]["value"] * (1 + 1e-6)


def test_envelope_of_a_nearly_pure_component_ends_at_its_critical_point():
    r = diagram(doc("PR", "ethane", "propane"), {"type": "envelope", "mole_fractions": {"ethane": 0.995, "propane": 0.005}})
    assert r["critical"]["temperature"]["value"] == pytest.approx(305.3, abs=1.0)
    assert r["critical"]["pressure"]["value"] == pytest.approx(48.7e5, rel=0.02)


def test_pure_water_properties():
    r = diagram(doc("PR", "ethanol", "water"), {"type": "pure", "component": "water", "t_min": 298.15, "t_max": 698.15, "points": 5})
    assert column(r, "vapor_pressure")[0] == pytest.approx(3169, rel=0.01)
    assert column(r, "liquid_density")[0] == pytest.approx(997, rel=0.005)
    assert column(r, "heat_of_vaporization")[0] == pytest.approx(43990, rel=0.01)
    assert column(r, "liquid_density")[-1] is None  # above the critical temperature
    assert column(r, "gas_heat_capacity")[-1] is not None


@pytest.mark.parametrize("package,request_,code", [
    ("NRTL", {"type": "envelope", "mole_fractions": {"ethanol": 0.5, "water": 0.5}}, "envelope_needs_eos"),
    ("PR", {"type": "envelope", "mole_fractions": {"water": 1.0}}, "envelope_needs_mixture"),
    ("NRTL", {"type": "txy", "i": "ethanol", "j": "argon", "pressure": ATM}, "unknown_component"),
    ("NRTL", {"type": "txy", "i": "ethanol", "j": "ethanol", "pressure": ATM}, "unknown_component"),
    ("NRTL", {"type": "txy", "i": "ethanol", "j": "water"}, "out_of_range"),
    ("IDEAL", {"type": "pxy", "i": "ethanol", "j": "water", "temperature": 2000.0}, "diagram_no_equilibrium"),
    ("NRTL", {"type": "pure", "component": "water", "t_min": 400, "t_max": 300}, "out_of_range"),
    ("NRTL", {"type": "ternary"}, "invalid_option"),
])
def test_invalid_requests(package, request_, code):
    r = json.loads(diagram_json(json.dumps(doc(package, "ethanol", "water")), json.dumps(request_)))
    assert not r["ok"] and code in codes(r)
