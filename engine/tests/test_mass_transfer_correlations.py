import json

import pytest

from opd_engine.mass_transfer_correlations import catalogue, compare, evaluate


@pytest.mark.parametrize(("name", "re", "sc", "sh"), [
    ("frossling", 25, 1, 4.76),               # 2 + 0.552 * 5
    ("ranz_marshall", 25, 1, 5.0),           # 2 + 0.6 * 5
    ("wakao_funazkri", 32, 8, 19.6),         # 2 + 1.1 * 8 * 2
    ("flat_plate_laminar", 100, 8, 13.28),   # 0.664 * 10 * 2
    ("flat_plate_turbulent", 2**20, 8, 4849.664),  # 0.037 * 65536 * 2
    ("tube_laminar", 1000, 1, 3.66),         # Fully developed constant-wall solution
    ("tube_turbulent", 2**20, 32, 6029.312),  # 0.023 * 65536 * 4
])
def test_hand_calculations(name, re, sc, sh):
    result = evaluate(dict(correlation=name, Re=re, Sc=sc, length=0.01, diffusivity=0.0001))
    assert result["ok"] and result["valid"] and result["issues"] == []
    assert (result["Re"], result["Sc"], result["Sh"], result["k"]) == pytest.approx((re, sc, sh, sh / 100))
    json.dumps(result, allow_nan=False)


def test_physical_inputs_and_comparison():
    # nu = 1e-5, so U*d/nu = 25 and nu/D = 1. The same case admits both sphere equations.
    case = dict(geometry="sphere", density=1, viscosity=1e-5, velocity=0.025,
                length=0.01, diffusivity=1e-5)
    comparison = compare(case)
    assert comparison["ok"] and not comparison["issues"]
    rows = comparison["results"]
    assert {row["correlation"] for row in rows} == {"frossling", "ranz_marshall"}
    for row in rows:
        assert (row["Re"], row["Sc"]) == pytest.approx((25, 1))
    json.dumps(comparison, allow_nan=False)


def test_stationary_sphere_and_extrapolation():
    case = dict(geometry="sphere", Re=0, Sc=1, length=0.01, diffusivity=1e-5)
    result = evaluate(dict(case, correlation="frossling"))
    assert result["Sh"] == 2 and not result["valid"]
    assert result["issues"][0]["params"] == dict(target="frossling", spec="Re", min=2, max=800)
    comparison = compare(case)
    assert [row["Sh"] for row in comparison["results"]] == [2]
    assert comparison["issues"][0]["severity"] == "warning"
    bed = evaluate(dict(correlation="wakao_funazkri", Re=32, Sc=8, length=0.03, diffusivity=1e-5))
    assert bed["issues"][0]["params"]["spec"] == "length"
    transition = compare(dict(case, geometry="smooth_circular_tube", Re=4000))
    assert transition["results"] == [] and len(transition["issues"]) == 2


@pytest.mark.parametrize("overrides", [
    {"correlation": []}, {"geometry": "packed_bed"}, {"length": 0}, {"Re": -1},
    {"Sc": None}, {"Sc": True}, {"Sc": float("nan")}, {"diffusivity": float("inf")},
    {"velocity": 1}, {"length": 10**400},
])
def test_invalid_input(overrides):
    case = dict(correlation="ranz_marshall", Re=25, Sc=1, length=0.01, diffusivity=1e-5)
    result = evaluate(case | overrides)
    assert not result["ok"] and result["issues"][0]["code"] == "invalid_option"
    json.dumps(result, allow_nan=False)


def test_catalogue_copy_and_json():
    entries = catalogue({})["correlations"]
    assert len(entries) == 7
    entries["frossling"]["ranges"]["Re"]["min"] = None
    assert catalogue()["correlations"]["frossling"]["ranges"]["Re"]["min"] == 2
    json.dumps(catalogue(), allow_nan=False)
