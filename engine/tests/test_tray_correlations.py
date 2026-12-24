import json

import pytest

from opd_engine.tray_correlations import (
    compare_tray_correlations,
    evaluate_tray_correlation,
    list_tray_correlations,
    list_tray_geometry,
)


POINT = {
    "id": "bennett_1983", "liquid_flow": 0.148 / 3600, "weir_height": 0.015,
    "weir_length": 0.1, "liquid_density": 1000,
    "gas_density": 2.5, "bubbling_velocity": 0.8222222222222222,
}


def test_clear_height_and_engine_comparison():
    # Q_L/W = 4.1111e-4 m²/s, density-corrected speed = 0.041163 m/s.
    # alpha ≈ exp(-0.68840) = 0.50238, C ≈ 0.55544.
    # Aerated crest ≈ 0.55544 × 0.00854 m, giving 0.50238 × (0.015 + 0.00475) m.
    # hydraulics._trays uses the Francis crest: 0.750 × 0.005529 ≈ 0.004147 m.
    result = compare_tray_correlations({**POINT, "baseline": 0.01914668})
    assert result["ok"]
    assert result["value"] == pytest.approx(0.009919796)
    assert result["difference"] == pytest.approx(-0.009226884)
    slower = evaluate_tray_correlation({**POINT, "bubbling_velocity": 0.5})
    assert result["value"] < slower["value"] < result["baseline"]
    json.dumps(result, allow_nan=False)


def test_catalog_and_range():
    result = list_tray_correlations({"tray_type": "sieve"})
    records = result["records"]
    assert len({record["id"] for record in records}) == len(records) == 10
    record = records[0]
    assert all(record["source"][key] for key in (
        "publisher", "title", "year", "url", "licence", "attribution", "locator"))
    assert record["geometry"]["hole_pitch"] == 6 / 1000
    outside = evaluate_tray_correlation({**POINT, "weir_height": 0.05, "liquid_flow": 0.001})
    assert outside["ok"] and outside["issues"] == []
    assert outside["value"] > evaluate_tray_correlation(POINT)["value"]
    assert "not verified" in outside["record"]["validity_basis"]
    assert not evaluate_tray_correlation({key: value for key, value in POINT.items()
                                          if key != "weir_height"})["ok"]
    assert list_tray_correlations({"tray_type": "valve"})["issues"][0]["params"]["available"] == ["any", "sieve", "sieve_or_valve"]


def test_typical_geometry():
    records = list_tray_geometry({})["records"]
    assert len({row["tray_type"] for row in records}) == len(records) == 2
    assert all(row["source"]["licence"] for row in records)
    # At 25.4 mm per inch, 4–7 inches is 101.6–177.8 mm.
    caps = list_tray_geometry({"tray_type": "bubble_cap"})["records"]
    assert caps[0]["range"] == [0.1016, 0.1778]
    assert not list_tray_geometry({"tray_type": "valve"})["ok"]
    json.dumps(records, allow_nan=False)


@pytest.mark.parametrize("request_value", [None, {}, {**POINT, "gas_density": float("nan")},
                                           {**POINT, "weir_length": True}])
def test_bad_input_is_json(request_value):
    result = evaluate_tray_correlation(request_value)
    assert not result["ok"] and result["issues"][0]["code"] == "invalid_option"
    json.dumps(result, allow_nan=False)

@pytest.mark.parametrize("key, inputs, expected", [
    # With thickness/diameter = 1, Cv = 0.074 + exp(-0.27) ≈ 0.83738.
    # Gas dynamic pressure = 100 Pa, divided by Cv squared.
    ("garcia_fair_2002", {"hole_area_fraction": 0.1, "tray_thickness": 0.005,
                         "hole_diameter": 0.005, "hole_velocity": 10, "gas_density": 2},
     142.6113),
    # 4 × 0.072 N/m / 0.004 m = 72 Pa.
    ("capillary_head", {"surface_tension": 0.072, "hole_diameter": 0.004}, 72),
    # A froth with one quarter liquid occupies four times the clear depth.
    ("bennett_1997_froth", {"clear_liquid_height": 0.03, "froth_liquid_fraction": 0.25}, 0.12),
    # 10 + 20 + 30 + 40 + 50 mm of head = 0.15 m of head.
    ("noll_2023_backup", {"feeding_tray_drop_head": 0.01, "receiving_clear_head": 0.02,
                          "crest_head": 0.03, "apron_loss_head": 0.04, "gradient_head": 0.05}, 0.15),
])
def test_additional_equations(key, inputs, expected):
    result = evaluate_tray_correlation({"id": key, **inputs})
    assert result["ok"]
    assert result["value"] == pytest.approx(expected, rel=1e-5)
    json.dumps(result, allow_nan=False)


KISTER = {"id": "kister_haas_1990", "hole_diameter": 0.005, "surface_tension": 0.01246, "liquid_density": 582,
          "gas_density": 0.523, "tray_spacing": 0.9, "clear_liquid_height": 0.013496}
BENNETT = {"hole_diameter": 0.01, "hole_velocity": 10, "hole_area_fraction": 0.1, "liquid_density": 1010, "gas_density": 10, "tray_spacing": 0.5}
ETHANOL = {"clear_liquid_height": 0.0173, "hole_diameter": 5e-3, "hole_velocity": 18.48, "liquid_density": 986, "gas_density": 1.923}


@pytest.mark.parametrize("request_value,expected,rel", [
    # Ujile and Iminabo (2014): 0.104 m/s at the top of their column.
    (KISTER, 0.104, 0.01),
    # Benitez, example 4.8 (FOSSEE): 0.05 kg of liquid per kg of vapour; weeping insignificant, Fr far above 0.5.
    ({"id": "bennett_entrainment", **ETHANOL, "hole_area_fraction": 0.101, "tray_spacing": 0.5}, 0.05, 0.03),
    ({"id": "hole_froude", **{k: v for k, v in ETHANOL.items() if k != "hole_diameter"}}, 18.48 * (1.923 / (986 * 9.80665 * 0.0173)) ** 0.5, 1e-9),
    # d_h²σ/ρ_L = 1 and S/h = 25: 0.0277 · 0.001^0.1 · 5.
    ({"id": "kister_haas_1990", "hole_diameter": 0.01, "surface_tension": 0.01, "liquid_density": 1000, "gas_density": 1, "tray_spacing": 0.5,
      "clear_liquid_height": 0.02}, 0.0694144, 1e-5),
    # Load 0.1 m/s, so the liquid share is e^(−12.55 · 0.1^0.91) = 0.21353. h = d: froth 0.04683 + 2.93892 m, exponent 0.57444;
    # h = 2d: froth 0.09366 + 1.08406 m, exponent 0.18210. Then 0.00335 (froth/0.5)^1.1 √101 (h/froth)^exponent.
    ({"id": "bennett_entrainment", **BENNETT, "clear_liquid_height": 0.01}, 0.0091017, 1e-4),
    ({"id": "bennett_entrainment", **BENNETT, "clear_liquid_height": 0.02}, 0.041131, 1e-4),
    # √(Δρ/ρ_G) = 10 gives a gas share of 14/15, and σ/Δρ = 16/1000 in the units of the paper.
    ({"id": "stupin_kister_2002", "surface_tension": 0.016, "liquid_density": 1010, "gas_density": 10, "liquid_load": 0.05},
     0.445 * 14 / 15 * 0.016**0.25 - 0.07, 1e-9),
    # Without liquid the second limit, 0.356 instead of 0.445, holds.
    ({"id": "stupin_kister_2002", "surface_tension": 0.016, "liquid_density": 1010, "gas_density": 10, "liquid_load": 0},
     0.356 * 14 / 15 * 0.016**0.25, 1e-9),
    # Equal to e^(−7.9196 + 1.0891) where the logarithm of the flow parameter is 0.
    ({"id": "ogboja_kuye_1990", "flow_parameter": 1, "flooding_fraction": 1}, 0.0010803, 1e-4),
    # ln F = −1 and F = 0.5: −7.9196 + 0.54455 + 1.1663 + (0.046 − 0.3025 + 0.316725 − 0.1195375) = −6.2680625.
    ({"id": "ogboja_kuye_1990", "flow_parameter": 0.36787944117, "flooding_fraction": 0.5}, 0.0018959, 1e-4),
    ({"id": "summers_2010", "dry_drop_head": 0.018, "clear_liquid_height": 0.05}, 0.6, 1e-9),
])
def test_flooding_entrainment_and_weeping(request_value, expected, rel):
    result = evaluate_tray_correlation(request_value)
    assert result["ok"], result
    assert result["value"] == pytest.approx(expected, rel=rel)


def test_trends_of_entrainment():
    def fair(line, share):
        return evaluate_tray_correlation({"id": "ogboja_kuye_1990", "flow_parameter": line, "flooding_fraction": share})["value"]
    assert fair(0.1, 0.5) < fair(0.1, 0.7) < fair(0.1, 0.9)
    assert fair(0.02, 0.8) > fair(0.1, 0.8) > fair(0.5, 0.8)


@pytest.mark.parametrize("request_value,target", [
    ({**KISTER, "clear_liquid_height": 0}, "clear_liquid_height"), ({**KISTER, "gas_density": 582}, "gas_density"),
    ({"id": "ogboja_kuye_1990", "flow_parameter": 0, "flooding_fraction": 0.5}, "flow_parameter"),
    ({"id": "ogboja_kuye_1990", "flow_parameter": 0.1, "flooding_fraction": 1.2}, "flooding_fraction"),
])
def test_limits_of_the_new_equations(request_value, target):
    result = evaluate_tray_correlation(request_value)
    assert not result["ok"] and result["issues"][0]["params"]["target"] == target
