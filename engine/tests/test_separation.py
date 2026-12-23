"""Gas permeation and fixed-bed adsorption (T159C)."""

import json
import math

import numpy as np
import pytest

pytest.importorskip("scipy")

from opd_engine.runtime import separation, separation_json
from opd_engine.separation import breakthrough_curve

CMHG = 1333.22


def q(value, unit="1"):
    return {"value": value, "unit": unit}


def document(x, flow=1.0, P=1e6, T=300.0, vapor=1.0):
    return {"results": {"converged": True, "streams": {"S1": {
        "temperature": q(T, "K"), "pressure": q(P, "Pa"), "vapor_fraction": q(vapor), "molar_flow": q(flow, "mol/s"),
        "mole_fractions": x}}}}


def run(doc, **request):
    r = separation(doc, {"stream": "S1", **request})
    assert r["ok"], r["issues"]
    return r


def codes(doc, **request):
    r = separation(doc, {"stream": "S1", **request})
    assert not r["ok"]
    return [i["code"] for i in r["issues"]]


def value(r, name):
    return r["values"][name]["value"]


def column(r, name):
    return dict(zip(r["species"], r["fractions"][name]))


# --- Membrane --------------------------------------------------------------------------------------

# Geankoplis, example 13.4-1: air, 1e6 cm³(STP)/s, x_O2 = 0.209, thickness 2.54e-3 cm, P'_O2 = 500e-10
# cm³(STP)·cm/(s·cm²·cmHg), α = 10, 190 and 19 cmHg, θ = 0.2 → y = 0.5067, x = 0.1346, A = 3.228e8 cm².
MOL = 1 / 22414.0  # mol per cm³(STP)
PERMEANCE = 500e-10 / 2.54e-3 * MOL * 1e4 / CMHG
AIR = document({"o2": 0.209, "n2": 0.791}, flow=1e6 * MOL, P=190 * CMHG)
AIR_REQUEST = {"type": "membrane", "permeances": {"o2": PERMEANCE, "n2": PERMEANCE / 10}, "permeate_pressure": 19 * CMHG}


def test_mixed_module_matches_geankoplis():
    r = run(AIR, **AIR_REQUEST, flow="mixed", stage_cut=0.2)
    assert column(r, "permeate")["o2"] == pytest.approx(0.5067, abs=5e-4)
    assert column(r, "retentate")["o2"] == pytest.approx(0.1346, abs=5e-4)
    assert value(r, "area") == pytest.approx(3.228e4, rel=5e-3)


def test_flow_patterns_rank_as_expected_and_balance():
    y = {}
    for flow in ("mixed", "cross", "counter"):
        r = run(AIR, **AIR_REQUEST, flow=flow, stage_cut=0.4)
        assert value(r, "stage_cut") == pytest.approx(0.4, abs=1e-6)
        y[flow] = column(r, "permeate")["o2"]
        assert 0.4 * y[flow] + 0.6 * column(r, "retentate")["o2"] == pytest.approx(0.209, abs=1e-6)
    assert y["mixed"] < y["cross"] < y["counter"]


def test_cross_flow_into_vacuum_follows_rayleigh():
    # Without back pressure dl_i/dA = −Q_i p x_i, so (l_a/f_a) = (l_b/f_b)^α.
    r = run(AIR, **{**AIR_REQUEST, "permeate_pressure": 1e-3}, flow="cross", stage_cut=0.5)
    left = {c: 1 - v for c, v in column(r, "recovery").items()}
    assert math.log(left["o2"]) / math.log(left["n2"]) == pytest.approx(10, rel=0.03)


def test_area_and_stage_cut_are_the_same_problem():
    first = run(AIR, **AIR_REQUEST, flow="counter", stage_cut=0.3)
    back = run(AIR, **AIR_REQUEST, flow="counter", area=value(first, "area"))
    assert value(back, "stage_cut") == pytest.approx(0.3, abs=1e-6)


def test_equal_permeances_do_not_separate():
    r = run(AIR, **{**AIR_REQUEST, "permeances": {"o2": PERMEANCE, "n2": PERMEANCE}}, flow="counter", stage_cut=0.5)
    assert column(r, "permeate")["o2"] == pytest.approx(0.209, abs=1e-6)


def test_huge_area_lets_everything_through():
    r = run(AIR, **AIR_REQUEST, flow="counter", area=1e9)
    assert value(r, "stage_cut") == pytest.approx(1)
    assert [i["code"] for i in r["issues"]] == ["membrane_all_permeates"]


def test_membrane_messages():
    assert codes(AIR, **{**AIR_REQUEST, "permeate_pressure": 1e7}, area=1.0) == ["membrane_pressure"]
    assert codes(AIR, **AIR_REQUEST) == ["invalid_option"]
    assert codes(document({"o2": 1.0}, vapor=0.5), **AIR_REQUEST, area=1.0) == ["separation_gas"]
    assert codes(AIR, **{**AIR_REQUEST, "permeances": {"o2": 1e-9}}, area=1.0) != []


# --- Adsorber --------------------------------------------------------------------------------------

def exact_linear(units, tau):
    """1 − ∫₀^N e^{−τ−s} I₀(2√(τ s)) ds, the solution of Anzelius for a linear isotherm."""
    from scipy.integrate import quad
    from scipy.special import ive

    return 1 - quad(lambda s: math.exp(-((math.sqrt(tau) - math.sqrt(s)) ** 2)) * ive(0, 2 * math.sqrt(tau * s)), 0, units)[0]


@pytest.mark.parametrize("units", [2.0, 20.0, 150.0])
def test_linear_isotherm_matches_the_exact_solution(units):
    tau, out = breakthrough_curve(units, 1.0, 2 * units)
    for share in (0.7, 1.0, 1.3):
        assert np.interp(share * units, tau, out) == pytest.approx(exact_linear(units, share * units), abs=2e-3)


@pytest.mark.parametrize("r", [1.0, 0.5, 0.05])
def test_the_bed_takes_up_its_capacity(r):
    tau, out = breakthrough_curve(30.0, r, 120.0)
    assert np.trapezoid(1 - out, tau) == pytest.approx(30.0, rel=5e-3)


def test_favourable_isotherm_sharpens_the_front():
    def width(r):
        tau, out = breakthrough_curve(100.0, r, 200.0)
        return np.interp(0.9, out, tau) - np.interp(0.1, out, tau)
    assert width(0.1) < 0.4 * width(1.0)


BED = {"type": "adsorber", "component": "voc", "capacity": 4.0, "half_pressure": 500.0, "rate": 0.01, "diameter": 1.0, "length": 2.0}
GAS = document({"voc": 0.005, "n2": 0.995}, flow=20.0, P=1.2e5)


def test_adsorber_times_by_hand():
    r = run(GAS, **BED)
    partial = 0.005 * 1.2e5
    loading = 4 * partial / (partial + 500)
    mass = 650 * math.pi / 4 * 2
    assert value(r, "loading") == pytest.approx(loading)
    assert value(r, "adsorbent_mass") == pytest.approx(mass)
    velocity = 20 * 8.314462618 * 300 / 1.2e5 / (math.pi / 4)
    assert value(r, "stoichiometric_time") == pytest.approx(mass * loading / 0.1 + 0.4 * 2 / velocity)
    assert 0 < value(r, "breakthrough_time") < value(r, "stoichiometric_time")
    assert value(r, "unused_length") == pytest.approx(2 * (1 - value(r, "used_fraction")))
    times, out = r["columns"]["time"]["values"], r["columns"]["outlet"]["values"]
    assert np.interp(value(r, "breakthrough_time"), times, out) == pytest.approx(0.05, abs=0.01)
    assert out[-1] > 0.98


def test_unused_length_does_not_depend_on_a_long_bed():  # constant pattern of a favourable isotherm
    a, b = (value(run(GAS, **{**BED, "length": L}), "unused_length") for L in (2.0, 4.0))
    assert a == pytest.approx(b, rel=0.03)


def test_adsorber_messages():
    assert codes(GAS, **{**BED, "component": "x"}) == ["adsorber_component"]
    assert codes(document({"voc": 1.0}, vapor=0.0), **BED) == ["separation_gas"]
    assert codes({"results": None}, **BED) == ["safety_need_results"]
    r = run(GAS, **{**BED, "rate": 1e-6})
    assert "adsorber_short" in [i["code"] for i in r["issues"]]


def test_json():
    assert json.loads(separation_json(json.dumps(GAS), json.dumps({"stream": "S1", **BED})))["ok"]
