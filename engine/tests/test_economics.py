"""Annual project cash flows and browser NPV parity (T241)."""

import json
import math

import pytest

from opd_engine.economics import cash_flow, profitability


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


_PROFIT = {"fixed_capital": 100, "annual_revenue": 60, "operating_years": 2, "discount_rate": 0}


def test_profitability_quadratic_irr_and_discount_rate():
    result = profitability(_PROFIT)
    # -100 + 60 / q + 60 / q**2 = 0 gives 5*q**2 - 3*q - 3 = 0.
    rate = (3 + math.sqrt(69)) / 10 - 1
    assert result["irr"] == {"value": pytest.approx(rate, rel=1e-11), "unit": "1", "status": "ok"}
    assert cash_flow({**_PROFIT, "discount_rate": result["irr"]["value"]})["npv"]["value"] == pytest.approx(0, abs=1e-9)
    # ROI is (120 - 100) / 2 / 100. Payback is one year plus the remaining 40 / 60.
    assert result["roi"] == {"value": 0.1, "unit": "1", "status": "ok"}
    assert result["payback"] == {"value": pytest.approx(1 + 40 / 60), "unit": "a", "status": "ok"}
    assert result["discounted_payback"] == result["payback"]
    discounted = profitability({**_PROFIT, "discount_rate": 0.5})
    assert discounted["irr"] == result["irr"] and discounted["roi"] == result["roi"]
    # The two discounted receipts are 40 and 80 / 3, together below 100.
    assert discounted["discounted_payback"] == {"value": None, "unit": "a", "status": "not_reached"}


def test_profitability_annuity_irr():
    result = profitability({**_PROFIT, "fixed_capital": 300, "operating_years": 10})
    rate = result["irr"]["value"]
    # Summing the geometric series of ten receipts of 60 gives this present value.
    assert 60 * (1 - (1 + rate) ** -10) / rate == pytest.approx(300, abs=1e-8, rel=0)


def test_profitability_construction_and_ramp():
    result = profitability({
        "currency": "TRY", "fixed_capital": 96, "construction": [0.5, 0.5],
        "operating_years": 2, "land": 12, "working_capital": 12,
        "annual_revenue": 800, "variable_opex": 32, "fixed_opex": 152,
        "production": [0.25], "discount_rate": 0.25,
    })
    # OCF is 768 / 4 - 152 = 40 and 768 - 152 = 616. Net flows are
    # -60, -60, 40, 640. At 25% they are worth -60, -48, 25.6, 327.68.
    # At IRR = 1 they are worth -60, -30, 10, 80, which sum to zero.
    # ROI = (40 + 616 - 96) / 2 / 120. After one operating year, payback
    # requires 96 - 40 more, or 48 + 38.4 - 25.6 in year-0 money.
    assert result["ok"] and result["issues"] == []
    assert result["npv"] == {"value": pytest.approx(245.28), "unit": "TRY"}
    assert result["irr"]["value"] == pytest.approx(1, rel=1e-11)
    assert result["roi"]["value"] == pytest.approx(560 / 2 / 120)
    assert result["payback"]["value"] == pytest.approx(1 + 56 / 616)
    assert result["discounted_payback"]["value"] == pytest.approx(1 + 60.8 / (616 * 0.512))
    assert json.loads(json.dumps(result, allow_nan=False)) == result


def test_profitability_negative_irr_and_no_payback():
    result = profitability({**_PROFIT, "operating_years": 1})
    # -100 + 60 / (1 + r) = 0 at r = -0.4. The only receipt falls short of 100.
    assert result["irr"] == {"value": pytest.approx(-0.4, rel=1e-11), "unit": "1", "status": "ok"}
    assert result["payback"] == result["discounted_payback"] == {
        "value": None, "unit": "a", "status": "not_reached",
    }


def test_profitability_payback_at_year_end():
    result = profitability({**_PROFIT, "annual_revenue": 50})
    # The two receipts of 50 cover 100 exactly at the second year end, so IRR is zero.
    assert result["irr"]["value"] == 0
    assert result["payback"] == result["discounted_payback"] == {"value": 2, "unit": "a", "status": "ok"}


def test_profitability_ambiguous_irr():
    result = profitability({**_PROFIT, "annual_revenue": 650, "fixed_opex": 300, "production": [1, 0]})
    # -100 + 350*x - 300*x**2 = 0 at x = 1/2 and x = 2/3. Cumulative flows
    # are -100, 250, -50, so Norstrom's criterion does not select either root.
    assert result["irr"] == {"value": None, "unit": "1", "status": "ambiguous"}
    # The first receipt pays back capital after 100 / 350 years, before the loss.
    assert result["payback"]["value"] == pytest.approx(100 / 350)


def test_profitability_norstrom_irr():
    result = profitability({**_PROFIT, "fixed_capital": 50, "annual_revenue": 120, "fixed_opex": 20,
                            "operating_years": 3, "production": [1, 0, 0.5]})
    # Cumulative flows -50, 50, 30, 70 change sign once. At r = 1 the
    # discounted flows -50, 50, -5, 5 sum to zero.
    assert result["irr"] == {"value": pytest.approx(1, rel=1e-11), "unit": "1", "status": "ok"}


def test_profitability_norstrom_with_zero_total():
    request_data = {**_PROFIT, "production": [1, 0]}
    # Net flows -100, 300, -200 give (1 - x) * (-100 + 200*x), with r = 1
    # strictly positive. Net flows -100, 150, -50 give (1 - x) * (-100 + 50*x),
    # whose second root is x = 2 (r = -0.5).
    positive = profitability({**request_data, "annual_revenue": 500, "fixed_opex": 200})
    assert positive["irr"]["value"] == pytest.approx(1, rel=1e-11)
    negative = profitability({**request_data, "annual_revenue": 200, "fixed_opex": 50})
    assert negative["irr"] == {"value": None, "unit": "1", "status": "ambiguous"}


def test_profitability_irr_at_extreme_scales():
    request_data = {**_PROFIT, "fixed_capital": 1, "operating_years": 1, "annual_revenue": 1e300}
    # For one receipt, r = revenue / capital - 1. Making capital 1e-300
    # gives a rate of about 1e600, outside the floating-point range.
    assert profitability(request_data)["irr"]["value"] == pytest.approx(1e300, rel=1e-11)
    result = profitability({**request_data, "fixed_capital": 1e-300})
    assert result["ok"] and result["irr"] == result["roi"] == {"value": None, "unit": "1", "status": "out_of_range"}
    assert json.loads(json.dumps(result, allow_nan=False)) == result


@pytest.mark.parametrize("land,roi,status", [(0, None, "no_investment"), (30, 2, "ok")])
def test_profitability_zero_fixed_capital(land, roi, status):
    result = profitability({**_PROFIT, "fixed_capital": 0, "land": land})
    # With land, -30 + 60*x + 90*x**2 = 0 at x = 1/3, and ROI is 60 / 30.
    # With no land, the only nonzero flows are the two positive receipts.
    expected_irr = {"value": pytest.approx(2, rel=1e-11), "unit": "1", "status": "ok"} if land else {
        "value": None, "unit": "1", "status": "no_sign_change",
    }
    assert result["irr"] == expected_irr
    assert result["roi"] == {"value": roi, "unit": "1", "status": status}
    assert result["payback"] == result["discounted_payback"] == {"value": 0, "unit": "a", "status": "ok"}


@pytest.mark.parametrize("request_data", [None, {}, {**_PROFIT, "discount_rate": -1}])
def test_profitability_bad_input(request_data):
    result = profitability(request_data)
    assert result["ok"] is False and result["npv"] is None
    assert result["issues"] == cash_flow(request_data)["issues"]
    for key, unit in (("irr", "1"), ("roi", "1"), ("payback", "a"), ("discounted_payback", "a")):
        assert result[key] == {"value": None, "unit": unit, "status": "invalid_input"}
    assert json.loads(json.dumps(result, allow_nan=False)) == result


def test_the_app_gets_the_same_table_as_json():
    import json

    from opd_engine.runtime import cash_flow_json

    request = {"fixed_capital": 1e6, "annual_revenue": 5e5, "operating_years": 3, "discount_rate": 0.1}
    answer = json.loads(cash_flow_json(json.dumps(request)))
    measures = profitability(request)
    assert answer.pop("measures") == {k: measures[k] for k in ("irr", "roi", "payback", "discounted_payback")}
    assert answer == cash_flow(request)
    assert json.loads(cash_flow_json("{}"))["issues"][0]["severity"] == "error"
