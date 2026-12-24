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
    assert len({record["id"] for record in records}) == len(records) == 6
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
    assert list_tray_correlations({"tray_type": "valve"})["issues"][0]["params"]["available"] == ["sieve"]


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

@pytest.mark.parametrize("velocity, expected", [(0.1524, 0.03549018), (0.3048, 0.00566965)])
def test_weeping_branches(velocity, expected):
    # One inch of liquid and density ratio 1 give Fr = 0.373 × (0.5 or 1 ft/s)².
    # The two equations give about 52.26 and 8.35 gpm/ft², respectively.
    point = {"id": "lockett_banik_1986", "hole_velocity": velocity, "clear_liquid_height": 0.0254,
             "gas_density": 1, "liquid_density": 2, "pressure": 100000, "hole_diameter": 0.005}
    assert evaluate_tray_correlation(point)["value"] == pytest.approx(expected, rel=1e-6)
    outside = evaluate_tray_correlation({**point, "hole_diameter": 0.002})
    assert outside["ok"] and outside["value"] > 0 and outside["issues"][0]["code"] == "out_of_range"
