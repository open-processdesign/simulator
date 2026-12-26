"""Independent checks of the fusion relation and liquidus geometry (T194)."""

import json
import math

import pytest
from scipy.optimize import brentq

from opd_engine.solid_liquid import solid_liquid

R = 8.31446261815324
DOC = {"components": [{"id": "a", "name": "benzene", "cas": "71-43-2"},
                      {"id": "b", "name": "toluene", "cas": "108-88-3"}]}
BASE = {"components": ["a", "b"], "fusion": {"a": {"tm": 400, "hfus": 12000},
                                            "b": {"tm": 350, "hfus": 9000}}}


def test_ideal_solubility_and_heat_capacity():
    request = {**BASE, "type": "solubility", "t_min": 300, "t_max": 400, "points": 3}
    result = solid_liquid(DOC, request)
    assert result["ok"], result
    x = result["columns"]["x"]["values"]
    # 1/300 - 1/400 = 1/1200, so ln(x) = -10/R.
    assert x[0] == pytest.approx(math.exp(-10 / R))
    assert 0 < x[0] < x[1] < x[2] == 1
    assert result["fusion"]["a"]["hfus"]["source"] == "input"
    assert result["fusion"]["a"]["delta_cp"]["source"] == "neglected"

    request["fusion"] = {"a": {"tm": 400, "hfus": 12000, "delta_cp": 30}}
    corrected = solid_liquid(DOC, request)
    assert corrected["ok"], corrected
    # At 300 K, Hfus(T) = 9000 J/mol and Sfus(T) = 30 + 30 ln(3/4).
    # The negative fusion Gibbs energy divided by RT gives ln(x).
    gibbs = 9000 - 300 * (30 + 30 * math.log(0.75))
    assert corrected["columns"]["x"]["values"][0] == pytest.approx(math.exp(-gibbs / (R * 300)))
    json.dumps(corrected, allow_nan=False)


def test_saturation_inverts_the_curve_and_has_pure_endpoint():
    request = {**BASE, "type": "saturation", "t_min": 250}
    # x = exp(-10/R) comes from T = 300 K with the data above.
    x = math.exp(-10 / R)
    result = solid_liquid(DOC, {**request, "mole_fractions": [x, 1 - x]})
    assert result["ok"], result
    assert result["temperature"] == pytest.approx(300.0)
    pure = solid_liquid(DOC, {**request, "mole_fractions": [1, 0]})
    assert pure["ok"], pure
    assert pure["temperature"] == 400.0


def test_binary_eutectic_against_inverted_liquidus_equations():
    result = solid_liquid(DOC, {**BASE, "type": "eutectic", "t_min": 200, "points": 5})
    assert result["ok"], result

    def liquidus(x, tm, h):
        # Rearrange ln(x) = -(H/R)(1/T - 1/Tm) for the reciprocal T.
        return 1 / (1 / tm - R / h * math.log(x))

    x = brentq(lambda x: liquidus(x, 400, 12000) - liquidus(1 - x, 350, 9000), 0.01, 0.99)
    eu = result["eutectic"]
    assert eu["temperature"] == pytest.approx(liquidus(x, 400, 12000))
    assert eu["mole_fractions"] == pytest.approx([x, 1 - x])
    for cid, tm, h, endpoint in (("a", 400, 12000, 1), ("b", 350, 9000, 0)):
        branch = result["branches"][cid]
        xs, temperatures = branch["x"]["values"], branch["temperature"]["values"]
        assert (xs[0], temperatures[0]) == (eu["mole_fractions"][0], eu["temperature"])
        assert (xs[-1], temperatures[-1]) == (endpoint, tm)
        assert temperatures == pytest.approx([liquidus(y if cid == "a" else 1 - y, tm, h) for y in xs])
    json.dumps(result, allow_nan=False)


def test_nrtl_unity_activity_matches_ideal():
    # With tau_ij = 0, every NRTL ln(gamma) term is zero, whatever alpha.
    nrtl = {"package": "NRTL", "binary_parameters": [
        {"i": i, "j": j, "name": "nrtl_b", "value": 0.0, "source": "user"} for i, j in (("a", "b"), ("b", "a"))
    ] + [{"i": "a", "j": "b", "name": "nrtl_alpha", "value": 0.3, "source": "user"}]}
    request = {**BASE, "type": "solubility", "t_min": 300, "t_max": 400, "points": 3}
    ideal = solid_liquid(DOC, request)
    with_model = solid_liquid({**DOC, "thermo": nrtl}, request)
    assert ideal["ok"] and with_model["ok"], with_model
    assert with_model["activity_model"] == "NRTL"
    assert with_model["columns"]["x"]["values"] == pytest.approx(ideal["columns"]["x"]["values"])
    json.dumps(with_model, allow_nan=False)


def test_engine_fusion_data_with_one_input_override():
    result = solid_liquid(DOC, {"type": "saturation", "components": ["a"], "mole_fractions": [1],
                                "t_min": 100, "fusion": {"a": {"hfus": 12000}}})
    assert result["ok"], result
    values = result["fusion"]["a"]
    assert result["temperature"] == values["tm"]["value"]
    assert values["tm"]["source"].endswith(".Tms")
    assert values["hfus"]["source"] == "input"


@pytest.mark.parametrize(("change", "code"), [
    ({"t_min": float("nan")}, "out_of_range"),
    ({"fusion": {"a": {"tm": 400, "hfus": -1}}}, "out_of_range"),
    ({"mole_fractions": [0, 1]}, "out_of_range"),
    ({"mole_fractions": [0.3, 0.3]}, "invalid_option"),
    ({"components": ["a", "missing"]}, "unknown_component"),
    ({"t_min": 390}, "calculation_failed"),
])
def test_bad_request_returns_json_issue(change, code):
    result = solid_liquid(DOC, {**BASE, "type": "saturation", "t_min": 200,
                                "mole_fractions": [0.5, 0.5], **change})
    assert result["ok"] is False
    assert result["issues"][0]["code"] == code
    json.dumps(result, allow_nan=False)

def test_nrtl_nonunit_activity_changes_solubility():
    # With alpha = 0 and both tau = 120/T, NRTL reduces to the symmetric
    # two-suffix Margules form ln(gamma_a) = (240/T) * (1 - x_a)**2.
    nrtl = {"package": "NRTL", "binary_parameters": [
        {"i": i, "j": j, "name": "nrtl_b", "value": 120.0, "source": "user"}
        for i, j in (("a", "b"), ("b", "a"))
    ] + [{"i": "a", "j": "b", "name": "nrtl_alpha", "value": 0.0, "source": "user"}]}
    request = {**BASE, "type": "solubility", "t_min": 300, "t_max": 400, "points": 3}
    result = solid_liquid({**DOC, "thermo": nrtl}, request)
    assert result["ok"], result
    x = result["columns"]["x"]["values"][0]
    assert 0 < x < math.exp(-10 / R)
    assert math.log(x) + 0.8 * (1 - x)**2 == pytest.approx(-10 / R)


def test_equation_of_state_is_refused_with_the_method_to_use():
    result = solid_liquid({**DOC, "thermo": {"package": "PR"}}, {**BASE, "type": "eutectic", "t_min": 200, "t_max": 400})
    assert result["issues"][0]["code"] == "ternary_method"
    assert result["issues"][0]["params"]["package"] == "PR"


def test_a_lowest_temperature_above_the_melting_point_names_that_point():
    result = solid_liquid(DOC, {**BASE, "type": "eutectic", "t_min": 5000})
    issue = result["issues"][0]
    assert issue["code"] == "above_melting"
    assert issue["params"]["kelvin"] == pytest.approx(issue["params"]["celsius"] + 273.15, abs=0.11)
