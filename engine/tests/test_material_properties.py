import json

import pytest

from opd_engine.material_properties import material_properties


def test_material_catalogue():
    result = material_properties({})
    assert result["ok"]
    records = result["records"]
    assert len(records) == 28
    assert len({(row["material"], row["property"], row["source"]["url"]) for row in records}) == len(records)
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
    result = material_properties({"material": "stainless_steel_316", "property": "thermal_conductivity", "temperature": 383.15})
    assert result["ok"] and result["records"][0]["value"] == pytest.approx(15.2)
    # SRM 735: halfway from 12.20 at 200 K to 13.31 at 250 K.
    result = material_properties({"material": "stainless_steel_srm_735", "temperature": 225})
    assert result["records"][0]["value"] == pytest.approx(12.755)


def test_range_and_missing_choice():
    # 304 ends at 150 °C, SRM 735 at 600 K: the warning of one record keeps the others.
    result = material_properties({"temperature": 500})
    values = {(row["material"], row["temperature_range"][1]): row["value"] for row in result["records"]}
    assert result["ok"] and values["stainless_steel_304", 423.15] is None
    assert values["stainless_steel_srm_735", 600] == pytest.approx(17.78)
    issue = next(i for i in result["issues"] if i["params"]["target"] == "stainless_steel_304")
    assert (issue["severity"], issue["code"]) == ("warning", "out_of_range")
    assert issue["params"]["max"] == pytest.approx(423.15)
    result = material_properties({"material": "stainless_steel_304", "property": "density"})
    assert not result["ok"] and result["issues"][0]["params"]["available"] == [
        "elastic_modulus", "specific_heat", "thermal_conductivity", "thermal_expansion"]
    json.dumps(result, allow_nan=False)


def _value(material, prop, temperature, publisher=None):
    rows = material_properties({"material": material, "property": prop, "temperature": temperature})["records"]
    return next(row["value"] for row in rows if row["value"] is not None and publisher in (None, row["source"]["publisher"]))


def test_equations_against_printed_numbers():
    # Table 5 of Douglas and Victor prints 0.1282, 0.1325 and 0.151 cal/(g °C) for type 316 at 300, 400 and 900 °C.
    for celsius, printed in ((300, 0.1282), (400, 0.1325), (900, 0.151)):
        assert _value("stainless_steel_316", "specific_heat", celsius + 273.15) == pytest.approx(printed * 4184, rel=3e-3)
    # TN 1714, equation 6 by hand at 200 °C: 206 − 8.652 − 1.4008 − 0.52736 = 195.41984 GPa.
    assert _value("structural_steel", "elastic_modulus", 473.15) == pytest.approx(195.41984e9)
    # TN 1714, equation 1 by hand at 20 + 580 °C: exp(−½·(580/590)^5.708 − ½·580/919) = exp(−0.453463 − 0.315560).
    assert _value("structural_steel", "yield_strength_ratio", 873.15) == pytest.approx(0.463466, rel=1e-4)


def test_two_sources_agree():
    """Independent NBS and NIST data for the same steel, where their ranges meet."""
    # Conductivity of type 304 at 293.15 K: 14.8 W/(m K) measured in 1968; the NIST fit is good to 2 %.
    assert _value("stainless_steel_304", "thermal_conductivity", 293.15, "NIST") == pytest.approx(14.8, rel=0.025)
    # Specific heat of type 316 at 280 K: drop calorimeter against the NIST fit (2 % each).
    old = _value("stainless_steel_316", "specific_heat", 280, "National Bureau of Standards")
    assert _value("stainless_steel_316", "specific_heat", 280, "NIST") == pytest.approx(old, rel=0.04)


def test_expansion_is_a_mean_coefficient_from_293_k():
    # NIST, 304 at 100 K by hand: 10⁵·ΔL/L = −295.54 − 39.811 + 92.683 − 20.261 + 1.7127 = −261.2163, over −193 K.
    assert _value("stainless_steel_304", "thermal_expansion", 100) == pytest.approx(261.2163e-5 / 193, rel=1e-4)


@pytest.mark.parametrize("request_data", [[], {"material": {}}, {"temperature": None}, {"temperature": True},
                                          {"temperature": float("nan")}, {"temperature": float("inf")}])
def test_bad_material_input(request_data):
    result = material_properties(request_data)
    assert not result["ok"]
    json.dumps(result, allow_nan=False)
