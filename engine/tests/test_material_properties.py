import json

import pytest

from opd_engine.material_properties import material_properties


def test_material_catalogue():
    result = material_properties({})
    assert result["ok"]
    records = result["records"]
    assert {row["material"] for row in records} == {"stainless_steel_srm_735", "stainless_steel_304", "stainless_steel_316"}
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
    # 110 °C = 383.15 K. The midpoint of 0.149 and 0.155 W/(cm K) is 15.2 W/(m K).
    result = material_properties({"material": "stainless_steel_316", "temperature": 383.15})
    assert result["ok"] and result["records"][0]["value"] == pytest.approx(15.2)
    # SRM 735: halfway from 12.20 at 200 K to 13.31 at 250 K.
    result = material_properties({"material": "stainless_steel_srm_735", "temperature": 225})
    assert result["records"][0]["value"] == pytest.approx(12.755)


def test_range_and_missing_choice():
    # 304 ends at 150 °C, SRM 735 at 600 K: the warning of one record keeps the others.
    result = material_properties({"temperature": 500})
    values = {row["material"]: row["value"] for row in result["records"]}
    assert result["ok"] and values["stainless_steel_304"] is None
    assert values["stainless_steel_srm_735"] == pytest.approx(17.78)
    issue, = result["issues"]
    assert (issue["severity"], issue["code"]) == ("warning", "out_of_range")
    assert issue["params"]["max"] == pytest.approx(423.15)
    result = material_properties({"material": "stainless_steel_304", "property": "density"})
    assert not result["ok"] and result["issues"][0]["params"]["available"] == ["thermal_conductivity"]
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("request_data", [[], {"material": {}}, {"temperature": None}, {"temperature": True},
                                          {"temperature": float("nan")}, {"temperature": float("inf")}])
def test_bad_material_input(request_data):
    result = material_properties(request_data)
    assert not result["ok"]
    json.dumps(result, allow_nan=False)
