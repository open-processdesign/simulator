"""Annual project cash flows and browser NPV parity (T241)."""

import json
import math

import pytest

from opd_engine.economics import cash_flow


_BROWSER = {"fixed_capital": 250_000, "annual_revenue": 120_000, "variable_opex": 20_000,
            "operating_years": 2, "discount_rate": 0.1}


@pytest.mark.parametrize("rate,expected", [
    (0.1, -250_000 + 100_000 / 1.1 + 100_000 / 1.21),
    (0, -50_000),
    (-0.5, 350_000),  # Future receipts are worth 200,000 and 400,000 today.
])
def test_npv(rate, expected):
    # Browser case: 100,000 * (600 / 500) * 2 + 10,000 = 250,000 in year 0.
    result = cash_flow({**_BROWSER, "discount_rate": rate})
    assert result["ok"] and result["issues"] == []
    assert result["currency"] == result["npv"]["unit"] == "USD"
    assert result["npv"]["value"] == pytest.approx(expected, abs=1e-6, rel=0)
    assert [row["net_cash_flow"] for row in result["years"]] == [-250_000, 100_000, 100_000]


def test_construction_recovery_and_production_ramp():
    result = cash_flow({
        "currency": "TRY", "fixed_capital": 1000, "construction": [0.60, 0.40],
        "operating_years": 3, "land": 100, "working_capital": 50,
        "annual_revenue": 500, "variable_opex": 200, "fixed_opex": 50,
        "production": [0.50, 0.75], "discount_rate": 0.25,
    })
    assert result["ok"] and result["issues"] == []
    money = ("revenue", "variable_opex", "fixed_opex", "fixed_capital", "land", "working_capital")
    columns = ("production", *money, "net_cash_flow", "cumulative_cash_flow",
               "discount_factor", "discounted_cash_flow", "cumulative_discounted_cash_flow")
    # Year 0: -600 capital and -100 land. Year 1: -400 capital and -50 working capital.
    # Year 2: 250 - 100 - 50 = 100. Year 3: 375 - 150 - 50 = 175.
    # Year 4: 500 - 200 - 50 + 100 + 50 = 400, including both recoveries.
    # Every year is worth 4/5 of the previous year's factor. The discounted flows
    # are -700, -360, 64, 89.60 and 163.84, which sum to -742.56.
    expected = [
        (0, 0, 0, 0, -600, -100, 0, -700, -700, 1, -700, -700),
        (0, 0, 0, 0, -400, 0, -50, -450, -1150, 0.8, -360, -1060),
        (0.50, 250, -100, -50, 0, 0, 0, 100, -1050, 0.64, 64, -996),
        (0.75, 375, -150, -50, 0, 0, 0, 175, -875, 0.512, 89.60, -906.40),
        (1, 500, -200, -50, 0, 100, 50, 400, -475, 0.4096, 163.84, -742.56),
    ]
    assert len(result["years"]) == len(expected)
    for year, (row, values) in enumerate(zip(result["years"], expected)):
        assert set(row) == {"year", "phase", *columns}
        assert row["year"] == year
        assert row["phase"] == ("construction" if year < 2 else "operation")
        assert [row[key] for key in columns] == pytest.approx(values)
        assert math.fsum(row[key] for key in money) == row["net_cash_flow"]
    assert result["totals"] == {"revenue": 1125, "variable_opex": -450, "fixed_opex": -150,
                                "fixed_capital": -1000, "land": 0, "working_capital": 0, "net_cash_flow": -475}
    assert result["currency"] == result["npv"]["unit"] == "TRY"
    assert result["npv"]["value"] == result["years"][-1]["cumulative_discounted_cash_flow"]
    assert json.loads(json.dumps(result, allow_nan=False)) == result


@pytest.mark.parametrize("changes,code,field", [
    ({"extra": 0}, "invalid_option", "extra"),
    ({"currency": ""}, "invalid_option", "currency"),
    ({"currency": 1}, "invalid_option", "currency"),
    ({"fixed_capital": -1}, "out_of_range", "fixed_capital"),
    ({"fixed_capital": True}, "out_of_range", "fixed_capital"),
    ({"fixed_capital": 10 ** 400}, "out_of_range", "fixed_capital"),
    ({"construction": (1,)}, "invalid_option", "construction"),
    ({"construction": []}, "out_of_range", "construction"),
    ({"construction": [1] + [0] * 20}, "out_of_range", "construction"),
    ({"construction": [0.8, 0.1]}, "out_of_range", "construction"),
    ({"construction": [1.1, -0.1]}, "out_of_range", "construction"),
    ({"construction": [True]}, "out_of_range", "construction"),
    ({"construction": [1e308, 1e308]}, "out_of_range", "construction"),
    ({"operating_years": False}, "out_of_range", "operating_years"),
    ({"operating_years": 1.5}, "out_of_range", "operating_years"),
    ({"operating_years": 2.0}, "out_of_range", "operating_years"),
    ({"operating_years": 0}, "out_of_range", "operating_years"),
    ({"operating_years": 101}, "out_of_range", "operating_years"),
    ({"land": -1}, "out_of_range", "land"),
    ({"working_capital": float("inf")}, "out_of_range", "working_capital"),
    ({"annual_revenue": float("nan")}, "out_of_range", "annual_revenue"),
    ({"variable_opex": "20"}, "out_of_range", "variable_opex"),
    ({"fixed_opex": -1}, "out_of_range", "fixed_opex"),
    ({"production": None}, "invalid_option", "production"),
    ({"production": [0, 0, 1]}, "out_of_range", "production"),
    ({"production": [1.1]}, "out_of_range", "production"),
    ({"production": [-0.1]}, "out_of_range", "production"),
    ({"production": [False]}, "out_of_range", "production"),
    ({"discount_rate": -1}, "out_of_range", "discount_rate"),
    ({"discount_rate": True}, "out_of_range", "discount_rate"),
    ({"discount_rate": 1e308}, "out_of_range", "discount_rate"),
    ({"discount_rate": -0.9999, "operating_years": 100}, "out_of_range", "discount_rate"),
    ({"discount_rate": -0.5, "annual_revenue": 1e308}, "out_of_range", "discount_rate"),
])
def test_bad_input(changes, code, field):
    check_failure(cash_flow({**_BROWSER, **changes}), code, field)


@pytest.mark.parametrize("field", ["fixed_capital", "annual_revenue", "operating_years", "discount_rate"])
def test_missing_required_field(field):
    check_failure(cash_flow({key: value for key, value in _BROWSER.items() if key != field}), "out_of_range", field)


def test_request_must_be_a_dict():
    check_failure(cash_flow(None), "invalid_option", "request")


def check_failure(result, code, field):
    assert result["ok"] is False
    assert result["years"] == [] and result["totals"] == {} and result["npv"] is None
    issue, = result["issues"]
    assert issue["code"] == code and issue["message_key"] == f"issues.{code}"
    params = issue["params"]
    if code == "out_of_range":
        assert set(params) == {"target", "spec", "min", "max"}
        assert params["target"] == params["spec"] == field
    else:
        assert params == {"target": "economics", "option": field}
    assert json.loads(json.dumps(result, allow_nan=False)) == result
