import json

import pytest

from opd_engine.cost_correlations import cost_correlations


def test_cost_catalogue():
    result = cost_correlations({})
    assert result["ok"]
    records = result["records"]
    assert len({(r["equipment"], r["material"]) for r in records}) == len(records) > 0
    for row in records:
        assert all(row[key] for key in ("basis", "pressure", "indices", "unit", "size_variable",
                                        "currency", "base_date", "equation"))
        assert all(row["source"][key] for key in ("publisher", "title", "year", "url", "licence",
                                                 "attribution", "location"))
        assert 0 < row["size_range"][0] < row["size_range"][1]
    json.dumps(result, allow_nan=False)


def test_purchase_cost_and_escalation():
    # 0.4719474432 m³/s = 1000 actual ft³/min. Jet cost is 4.5 × 1000 + 19000 = 23500 USD.
    request = {"equipment": "packaged_jet_venturi", "material": "carbon_steel", "size": 0.4719474432}
    base = cost_correlations(request)
    assert base["ok"]
    row, = base["records"]
    assert row["base_cost"] == pytest.approx(23500)
    assert row["target_cost"] == row["base_cost"]
    # A hypothetical index increase from 400 to 600 is 50%, giving 35250 USD.
    result = cost_correlations({**request, "target_date": "2024", "index": {"name": "CEPCI", "base": 400, "target": 600}})
    assert result["ok"]
    assert result["records"][0]["target_cost"] == pytest.approx(35250)
    # 2500 actual ft³/min has square root 50, giving 900 × 50 = 45000 USD.
    result = cost_correlations({"equipment": "low_energy_venturi", "material": "alloy_c276", "size": 1.179868608})
    assert result["ok"] and result["records"][0]["base_cost"] == pytest.approx(45000)


def test_limits_and_index_required():
    request = {"equipment": "packaged_jet_venturi"}
    low, high = cost_correlations(request)["records"][0]["size_range"]
    assert cost_correlations({**request, "size": low})["ok"]
    assert cost_correlations({**request, "size": high})["ok"]
    result = cost_correlations({**request, "size": high + 0.01})
    assert result["ok"] and result["records"][0]["base_cost"] is None
    issue, = result["issues"]
    assert (issue["severity"], issue["code"]) == ("warning", "out_of_range")
    result = cost_correlations({**request, "size": low, "target_date": "2024"})
    row, = result["records"]
    assert not result["ok"] and row["target_cost"] is None and row["base_cost"] is not None


@pytest.mark.parametrize("request_data", [[], {"material": []}, {"equipment": "missing"}, {"size": True},
                                          {"size": float("nan")}, {"size": float("inf")},
                                          {"size": 1, "target_date": "bad"}])
def test_bad_cost_input(request_data):
    result = cost_correlations(request_data)
    assert not result["ok"] and result["issues"][0]["code"] == "invalid_option"
    assert result["issues"][0]["params"]["available"]
    json.dumps(result, allow_nan=False)


def test_equipment_size_units():
    assert not cost_correlations({"size": 1})["ok"]
    request = {"equipment": "duct_elbow", "material": "frp", "size": 0.254}
    assert not cost_correlations({**request, "unit": "m2"})["ok"]
    result = cost_correlations({**request, "unit": "m"})
    row, = result["records"]
    # 0.254 m is 10 in. EPA elbow cost is 34.9 × exp(0.841) ≈ 80.92 USD.
    assert result["ok"] and row["base_date"] == "1993-Q2"
    assert row["base_cost"] == pytest.approx(80.92, abs=0.02)


def test_venturi_material_factor_bounds():
    # 2500 acfm gives a carbon-steel high-energy reference of about $13,603.
    # Table 2.6 scales this by 1.25–1.40 for 316L.
    result = cost_correlations({"equipment": "high_energy_venturi", "material": "stainless_steel_316l",
                                "size": 1.179868608})
    row, = result["records"]
    assert result["ok"]
    assert row["base_cost"] == pytest.approx([17004, 19044], rel=0.002)
