import json

import pytest

from opd_engine.material_properties import corrosion_rates, material_properties


def test_material_catalogue():
    result = material_properties({})
    assert result["ok"]
    records = result["records"]
    assert len({(row["material"], row["property"]) for row in records}) == len(records) > 0
    for row in records:
        assert all(row[key] for key in ("unit", "conditions", "points"))
        assert all(row["source"][key] for key in ("publisher", "title", "year", "url", "licence",
                                                 "attribution", "location"))
        temperatures = [point[0] for point in row["points"]]
        assert sorted(set(temperatures)) == temperatures
        assert row["temperature_range"] == [temperatures[0], temperatures[-1]]
        assert all(point[1] > 0 for point in row["points"])
    json.dumps(result, allow_nan=False)


def test_interpolation_and_units():
    # NBS copper RRR 100: halfway from 401 at 250 K to 397 at 300 K gives 399 W/(m K).
    result = material_properties({"material": "copper_rrr_100", "temperature": 275})
    assert result["ok"] and len(result["records"]) == 1
    assert result["records"][0]["value"] == 399
    # NIST A242: 20 °C = 293.15 K. 59 ksi × 6.89476 MPa/ksi ≈ 406.791 MPa.
    result = material_properties({"material": "low_alloy_steel_a242", "temperature": 293.15})
    yield_value, tensile = [row["value"] for row in result["records"]]
    assert result["ok"] and yield_value == pytest.approx(406.791e6, rel=1e-5)
    assert tensile > yield_value


def test_range_and_missing_choice():
    query = {"material": "low_alloy_steel_a242", "property": "yield_strength", "temperature": 294}
    result = material_properties(query)
    assert result["ok"] and result["records"][0]["value"] is None
    issue, = result["issues"]
    assert (issue["severity"], issue["code"]) == ("warning", "out_of_range")
    assert issue["params"]["min"] == issue["params"]["max"] == 293.15
    json.dumps(result, allow_nan=False)

    result = material_properties({**query, "property": "density"})
    assert not result["ok"] and result["issues"][0]["code"] == "invalid_option"
    assert result["issues"][0]["params"]["available"] == ["tensile_strength", "yield_strength"]


def test_conductivity_conversion_and_specific_heat():
    # 110 °C = 383.15 K. The midpoint of 0.149 and 0.155 W/(cm K) is 15.2 W/(m K).
    result = material_properties({"material": "stainless_steel_316", "property": "thermal_conductivity", "temperature": 383.15})
    assert result["ok"] and result["records"][0]["value"] == pytest.approx(15.2)
    # At 25 °C the correction is zero. 0.0917 cal20/(g K) × 4181.9 ≈ 383.48 J/(kg K).
    result = material_properties({"material": "copper_nbs_calorimetry", "temperature": 298.15})
    assert result["ok"] and result["records"][0]["value"] == pytest.approx(383.48, abs=0.01)
    # At 500 °C, 0.1364 cal/(g K) × 4184 gives about 570.70 J/(kg K).
    result = material_properties({"material": "stainless_steel_316", "temperature": 773.15})
    assert result["ok"] and result["records"][1]["value"] == pytest.approx(570.70, abs=0.01)


@pytest.mark.parametrize("request_data", [[], {"material": {}}, {"temperature": None}, {"temperature": True},
                                          {"temperature": float("nan")}, {"temperature": float("inf")}])
def test_bad_material_input(request_data):
    result = material_properties(request_data)
    assert not result["ok"]
    json.dumps(result, allow_nan=False)


def test_corrosion_service_records():
    result = corrosion_rates({"medium": "aqueous_sodium_chloride"})
    assert result["ok"]
    rows = result["records"]
    assert len({(r["material"], r["medium"]) for r in rows}) == len(rows) == 10
    for row in rows:
        assert row["temperature_range"][0] < row["temperature"] < row["temperature_range"][1]
        assert row["concentration_mass_fraction"] == 0.03
        assert row["duration"] == 5616000 and row["conditions"] and row["unit"] == "kg/(m2 s)"
        assert all(row["source"][key] for key in ("publisher", "title", "year", "url", "licence",
                                                 "attribution", "location"))
    json.dumps(result, allow_nan=False)

    # 1.630 g lost from about 0.015484 m² over 5,616,000 s gives 1.874e-8 kg/(m² s).
    query = {"material": "fe_cr_1a", "temperature": 293.15}
    result = corrosion_rates(query)
    row, = result["records"]
    assert result["ok"] and row["rate"] == pytest.approx(1.874e-8, rel=0.001)
    result = corrosion_rates({**query, "temperature": 310})
    assert result["ok"] and result["records"][0]["rate"] is None
    assert result["issues"][0]["severity"] == "warning"
    result = corrosion_rates({**query, "medium": []})
    assert not result["ok"]
    assert result["issues"][0]["params"]["available"] == ["aqueous_sodium_chloride"]
    json.dumps(result, allow_nan=False)
