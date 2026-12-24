import json

import pytest

from opd_engine.data.emission_factors import FACTORS
from opd_engine.emission_factors import find_factors


@pytest.mark.parametrize(("region", "year", "activity", "gas", "expected"), [
    # 53.06 kg per 1.05505585262 billion J.
    ("US", 2025, "natural_gas", "CO2", 5.02911764038e-8),
    # 1 g is 0.001 kg per 1.05505585262 billion J.
    ("US", 2025, "natural_gas", "CH4", 9.47817120313e-13),
    # 771.5 lb is 349.946513455 kg per 3.6 billion J.
    ("US", 2023, "electricity", "CO2", 9.72073648486e-8),
    # 0.17700 kg CO2e per 3.6 million J.
    ("UK", 2023, "electricity", "CO2e", 4.91666666667e-8),
])
def test_si(region, year, activity, gas, expected):
    request = dict(region=region, year=year, activity=activity, gas=gas, boundary="generation")
    if year == 2025:
        request["boundary"] = "scope_1_combustion"
    result = find_factors(request)
    assert result["ok"]
    row, = result["factors"]
    assert row["value_kg_per_j"] == pytest.approx(expected, rel=1e-10, abs=0)
    assert json.loads(json.dumps(result, allow_nan=False)) == result


def test_catalogue():
    keys = ("region", "year", "activity", "gas", "boundary")
    assert len(FACTORS) == len({tuple(row[k] for k in keys) for row in FACTORS}) == 125
    for row in FACTORS:
        assert set(keys) | {"value", "unit", "heating_value_basis", "source"} == row.keys()
        assert row["value"] > 0
        assert all(row["source"][field] for field in
                   ("publisher", "title", "edition", "url", "licence", "attribution", "table"))
        assert row["heating_value_basis"] == ("HHV" if row["year"] == 2025 else None)
    json.dumps(FACTORS, allow_nan=False)


def test_subregion_and_boundaries():
    result = find_factors({"region": "CAMX", "year": 2023})
    assert result["ok"]
    assert {row["gas"]: row["value"] for row in result["factors"]} == {
        "CO2": 436.7, "CH4": 0.025, "N2O": 0.003,
    }
    uk = find_factors({"region": "UK", "year": 2023})
    by_boundary = {row["boundary"]: row["value_kg_per_j"] for row in uk["factors"]}
    # DESNZ Table 9 consumed total includes both generation and network losses.
    assert sum(by_boundary.values()) * 3.6e6 == pytest.approx(0.19553)
    assert 0 < by_boundary["transmission_losses"] < by_boundary["generation"]
    unavailable = find_factors({"region": "UK", "year": 2023, "boundary": "upstream"})
    assert not unavailable["ok"]
    assert unavailable["choices"]["boundary"] == ["generation", "transmission_losses"]


@pytest.mark.parametrize(("request_data", "option", "available"), [
    ({"year": 2023}, "region", "UK"),
    ({"region": "US"}, "year", 2025),
    ({"region": "UK", "year": 2025}, "year", 2023),
    ({"region": "CAMX", "year": 2023, "activity": "natural_gas"}, "activity", "electricity"),
    ({"region": "US", "year": 2025, "gas": ["CO2"]}, "gas", "CO2"),
    ({"region": "US", "year": True}, "year", 2023),
    ({"region": "US", "year": float("nan")}, "year", 2023),
])
def test_invalid_choices(request_data, option, available):
    result = find_factors(request_data)
    assert not result["ok"]
    assert result["factors"] == []
    issue, = result["issues"]
    assert issue["code"] == "invalid_option"
    assert issue["params"] == {"target": "emission_factors", "option": option}
    assert available in result["choices"][option]
    json.dumps(result, allow_nan=False)


def test_bad_request():
    assert not find_factors([])["ok"]
    assert not find_factors({"region": "US", "year": 2023, "boundry": "upstream"})["ok"]
    missing = find_factors({})
    assert {issue["params"]["option"] for issue in missing["issues"]} == {"region", "year"}
    assert find_factors({"year": 2025})["choices"]["region"] == ["US"]


def test_caller_gwp():
    request = dict(region="US", year=2025, activity="natural_gas")
    assert "co2e" not in find_factors(request)
    request.update(gwp={"CO2": 1, "CH4": 28, "N2O": 265}, gwp_report="IPCC AR5, 100 years")
    result = find_factors(request)
    assert result["ok"]
    assert result["gwp_report"] == request["gwp_report"]
    total, = result["co2e"]
    # 53.06 kg + 1 g x 28 + 0.1 g x 265 = 53.1145 kg CO2e/mmBtu.
    assert total["value_kg_per_j"] == pytest.approx(5.03428324369e-8, rel=1e-10, abs=0)
    json.dumps(result, allow_nan=False)
    assert not find_factors(dict(request, gwp={"CH4": 28}))["ok"]
    assert not find_factors(dict(request, gwp_report=""))["ok"]
    for number in (True, float("inf"), float("nan"), -1, 10**1000):
        bad = find_factors(dict(request, gwp=dict(request["gwp"], CH4=number)))
        assert not bad["ok"]
        json.dumps(bad, allow_nan=False)
