"""Hand calculations for user-supplied capital-cost factors."""

import json

import pytest

from opd_engine.location import location


_ORIGIN = {"country": "US", "basis": "2025 installed", "currency": "USD", "factor": 1.2}
_TARGET = {"country": "TR", "basis": "2025 installed", "currency": "TRY", "factor": 1.5}
_TRANSFER = {"capital_cost": 120, "origin": _ORIGIN, "target": _TARGET, "exchange_rate": 30}
_SPLIT = {
    "capital_cost": 1000,
    "origin": {**{key: _ORIGIN[key] for key in ("country", "basis", "currency")},
               "factors": {"equipment": 1, "labour": 2, "bulk_materials": 1}},
    "target": {**{key: _TARGET[key] for key in ("country", "basis", "currency")},
               "factors": {"equipment": 1.2, "labour": 1, "bulk_materials": 2}},
    "shares": {"equipment": 0.5, "labour": 0.3, "bulk_materials": 0.2},
    "exchange_rate": 2,
}


def test_location_total_and_reverse():
    result = location(_TRANSFER)
    # 120 * (1.5 / 1.2) = 150 USD, then 150 * 30 = 4500 TRY.
    assert result["ok"] and result["status"] == "estimate"
    assert result["location_factor"] == 1.25
    assert result["adjusted_cost"] == 150
    assert result["capital_cost"] == 4500
    assert result["currency"] == "TRY"
    reverse = location({"capital_cost": result["capital_cost"], "origin": _TARGET,
                        "target": _ORIGIN, "exchange_rate": 1 / 30})
    assert reverse["capital_cost"] == pytest.approx(120)
    assert reverse["currency"] == "USD"
    json.dumps(result, allow_nan=False)


def test_location_split_duty_and_freight():
    result = location({**_SPLIT, "imported_share": 0.25, "import_duty": 0.2, "freight": 0.1})
    assert result["ok"]
    # Equipment: 500 * 1.2 = 600. Labour: 300 * 0.5 = 150. Bulk: 200 * 2 = 400.
    # Total 1150 converts to 2300. The imported 575 adds 115 in duty and 57.5 in freight.
    assert [row["adjusted_cost"] for row in result["components"].values()] == [600, 150, 400]
    assert result["location_factor"] == pytest.approx(1.15)
    assert result["converted_cost"] == pytest.approx(2300)
    assert result["imported_cost"] == pytest.approx(575)
    assert result["duty_cost"] == pytest.approx(115)
    assert result["freight_cost"] == pytest.approx(57.5)
    assert result["capital_cost"] == pytest.approx(2472.5)
    assert sum(row["target_share"] for row in result["components"].values()) == pytest.approx(1)
    reverse = location({"capital_cost": result["converted_cost"], "origin": _SPLIT["target"],
                        "target": _SPLIT["origin"], "exchange_rate": 0.5,
                        "shares": {key: row["target_share"] for key, row in result["components"].items()}})
    assert reverse["capital_cost"] == pytest.approx(1000)


def test_location_identity_and_change_of_basis_in_one_country():
    place = {"country": "US", "basis": "2025 installed", "currency": "USD"}
    same = location({"capital_cost": 50, "origin": place, "target": place})
    assert same["location_factor"] == 1 and same["capital_cost"] == 50
    assert same["components"]["total"]["target_factor"] is None
    changed = location({"capital_cost": 50, "origin": {**place, "factor": 1},
                        "target": {**place, "basis": "2026 installed", "factor": 1.5}})
    # Same country and currency, but the entered basis ratio gives 50 * 1.5.
    assert changed["capital_cost"] == 75


@pytest.mark.parametrize("data,target,spec", [
    ({**_TRANSFER, "target": {key: _TARGET[key] for key in ("country", "basis", "currency")}}, "TR", "target.factor"),
    ({key: value for key, value in _TRANSFER.items() if key != "exchange_rate"}, "TR", "exchange_rate"),
    ({**_SPLIT, "origin": {**_SPLIT["origin"], "factors": {"equipment": 1}}}, "US", "origin.factors.labour"),
])
def test_location_names_missing_data(data, target, spec):
    result = location(data)
    assert not result["ok"]
    assert result["issues"][0]["code"] == "missing_spec"
    assert result["issues"][0]["params"] == {"target": target, "spec": spec}
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("data", [
    None,
    {**_TRANSFER, "capital_cost": -1},
    {**_TRANSFER, "target": {**_TARGET, "factor": 0}},
    {**_TRANSFER, "exchange_rate": float("inf")},
    {**_TRANSFER, "imported_share": 1.1},
    {**_TRANSFER, "import_duty": -0.1},
    {**_TRANSFER, "freight": True},
    {**_SPLIT, "shares": {"equipment": 0.2, "labour": 0.3}},
    {**_SPLIT, "target": {**_SPLIT["target"], "factors": []}},
    {**_TRANSFER, "capital_cost": 1e308},
])
def test_location_bad_input(data):
    result = location(data)
    assert not result["ok"] and result["issues"]
    json.dumps(result, allow_nan=False)
