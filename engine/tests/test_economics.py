"""Annual project cash flows, profitability and depreciation."""

import json
import math

import pytest

from opd_engine.economics import after_tax, break_even, cash_flow, compare, depreciation, minimum_price, profitability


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
        assert set(row) == {"year", "phase", "salvage", *columns}
        assert row["salvage"] == 0
        assert row["year"] == year
        assert row["phase"] == ("construction" if year < 2 else "operation")
        assert [row[key] for key in columns] == pytest.approx(values)
        assert math.fsum(row[key] for key in money) == row["net_cash_flow"]
    assert result["totals"] == {"revenue": 1125, "variable_opex": -450, "fixed_opex": -150,
                                "fixed_capital": -1000, "land": 0, "working_capital": 0,
                                "salvage": 0, "net_cash_flow": -475}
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
    ({"salvage_value": -1}, "out_of_range", "salvage_value"),
    ({"salvage_value": float("inf")}, "out_of_range", "salvage_value"),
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
    check_issue(result, code, field)


def check_issue(result, code, field):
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


def test_salvage_cash_flow_and_profitability():
    request = {**_PROFIT, "annual_revenue": 40, "land": 10, "working_capital": 10,
               "salvage_value": 60, "discount_rate": 0.25}
    table = cash_flow(request)
    # Net flows are -100 - 10 - 10, 40, and 40 + 10 + 10 + 60.
    # At 25% these are worth -120, 32 and 76.8, for NPV of -11.2.
    assert [row["salvage"] for row in table["years"]] == [0, 0, 60]
    assert [row["net_cash_flow"] for row in table["years"]] == [-120, 40, 120]
    assert table["totals"]["salvage"] == 60 and table["totals"]["net_cash_flow"] == 40
    result = profitability(request)
    assert result["npv"]["value"] == table["npv"]["value"] == pytest.approx(-11.2)
    # -120*q**2 + 40*q + 120 = 0 gives q = (1 + sqrt(37)) / 6.
    assert result["irr"]["value"] == pytest.approx((1 + math.sqrt(37)) / 6 - 1)
    # ROI is (80 - 100 + 60) / 2 / 120. The two OCFs are below 100.
    assert result["roi"]["value"] == pytest.approx(40 / 240)
    assert result["payback"] == result["discounted_payback"] == {
        "value": None, "unit": "a", "status": "not_reached",
    }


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


@pytest.mark.parametrize("request_data,charges,books", [
    # Straight line: (120 - 30) / 3 = 30 each year.
    ({"basis": 120, "life": 3, "residual_value": 30}, [30, 30, 30], [90, 60, 30]),
    # Sum of years: 90 times 3/6, 2/6 and 1/6.
    ({"method": "sum_of_years", "basis": 120, "life": 3, "residual_value": 30}, [45, 30, 15], [75, 45, 30]),
    # Declining balance: 3/8 of 256 is 96, then 3/8 of 160 is 60.
    # In year 3, 100 / 2 = 50 exceeds 100 * 3/8. Charge 50 in both remaining years.
    ({"method": "declining_balance", "basis": 256, "life": 4, "factor": 1.5}, [96, 60, 50, 50], [160, 100, 50, 0]),
    # Declining balance: 100 * 2/3 would pass the floor, so charge only 100 - 75.
    ({"method": "declining_balance", "basis": 100, "life": 3, "residual_value": 75}, [25, 0, 0], [75, 75, 75]),
    # MACRS: 270 * 2/3 / 2 = 90, then 180 * 2/3 = 120. The next charge
    # is 60 * 2/3 = 60 / 1.5 = 40, leaving 20 for the final half year.
    ({"method": "macrs", "basis": 270, "life": 3}, [90, 120, 40, 20], [180, 60, 20, 0]),
])
def test_depreciation_by_hand(request_data, charges, books):
    result = depreciation(request_data)
    assert result == {"ok": True, "currency": "USD", "method": request_data.get("method", "straight_line"),
                      "years": [{"year": year, "charge": charge, "book_value": book}
                                for year, (charge, book) in enumerate(zip(charges, books), 1)],
                      "total": sum(charges), "issues": []}


@pytest.mark.parametrize("life,percentages", [
    (5, [20.00, 32.00, 19.20, 11.52, 11.52, 5.76]),
    (7, [14.29, 24.49, 17.49, 12.49, 8.93, 8.92, 8.93, 4.46]),
])
def test_macrs_irs_table(life, percentages):
    # IRS Publication 946, Table A-1, rounds and adjusts the percentages to sum to 100.
    result = depreciation({"method": "macrs", "basis": 100, "life": life})
    assert [row["charge"] for row in result["years"]] == pytest.approx(percentages, abs=0.011, rel=0)


@pytest.mark.parametrize("life,expected", [(15, [20, 38]), (20, [15, 28.875])])
def test_macrs_150_percent(life, expected):
    # On a basis of 400, charge half of 10% then 10% of 380 for 15 years,
    # or half of 7.5% then 7.5% of 385 for 20 years.
    result = depreciation({"method": "macrs", "basis": 400, "life": life})
    assert [row["charge"] for row in result["years"][:2]] == expected


@pytest.mark.parametrize("method,lives", [
    ("straight_line", (1, 3, 100)), ("sum_of_years", (1, 5, 100)),
    ("declining_balance", (1, 7, 100)), ("macrs", (3, 5, 7, 10, 15, 20)),
])
@pytest.mark.parametrize("basis", [0, 123.45, 1e9])
def test_depreciation_balances(method, lives, basis):
    residual = 0 if method == "macrs" else basis / 3
    for life in lives:
        result = depreciation({"currency": "TRY", "method": method, "life": life,
                               "basis": basis, "residual_value": residual})
        assert result["ok"] and result["currency"] == "TRY" and result["issues"] == []
        rows = result["years"]
        assert len(rows) == life + (method == "macrs")
        assert all(row["charge"] >= 0 and row["book_value"] >= residual for row in rows)
        assert math.fsum(row["charge"] for row in rows) == pytest.approx(basis - residual, rel=1e-12, abs=0)
        assert result["total"] == basis - residual
        assert rows[-1]["book_value"] == residual
        assert json.loads(json.dumps(result, allow_nan=False)) == result


@pytest.mark.parametrize("request_data,code,field", [
    (None, "invalid_option", "request"),
    ({"life": 3}, "out_of_range", "basis"),
    ({"basis": 10}, "out_of_range", "life"),
    ({"basis": 10, "life": 3, 0: 0}, "invalid_option", "request"),
    ({"basis": 10, "life": 3, "land": 0}, "invalid_option", "land"),
    ({"basis": 10, "life": 3, "currency": ""}, "invalid_option", "currency"),
    ({"basis": -1, "life": 3}, "out_of_range", "basis"),
    ({"basis": float("nan"), "life": 3}, "out_of_range", "basis"),
    ({"basis": 10, "life": 3, "method": []}, "invalid_option", "method"),
    ({"basis": 10, "life": True}, "out_of_range", "life"),
    ({"basis": 10, "life": 3.0}, "out_of_range", "life"),
    ({"basis": 10, "life": 101}, "out_of_range", "life"),
    ({"basis": 10, "life": 3, "residual_value": 11}, "out_of_range", "residual_value"),
    ({"basis": 10, "life": 3, "factor": 2}, "invalid_option", "factor"),
    ({"basis": 10, "life": 3, "method": "declining_balance", "factor": 0}, "out_of_range", "factor"),
    ({"basis": 10, "life": 3, "method": "declining_balance", "factor": 4}, "out_of_range", "factor"),
    ({"basis": 10, "life": 4, "method": "macrs"}, "invalid_option", "life"),
    ({"basis": 10, "life": 3.0, "method": "macrs"}, "invalid_option", "life"),
    ({"basis": 10, "life": 3, "method": "macrs", "residual_value": 1}, "invalid_option", "residual_value"),
    ({"basis": 10, "life": 3, "method": "macrs", "residual_value": -1}, "invalid_option", "residual_value"),
])
def test_depreciation_bad_input(request_data, code, field):
    result = depreciation(request_data)
    assert result["ok"] is False and result["years"] == [] and result["total"] is None
    check_issue(result, code, field)


_TAX = {**_PROFIT, "tax_rate": 0.25, "depreciation": {"life": 2}}
_LOAN = {"debt_share": 0.8, "interest_rate": 0.1, "term": 2}


def test_after_tax_cash_flows_by_hand():
    result = after_tax({**_TAX, "currency": "TRY", "annual_revenue": 90, "variable_opex": 20, "fixed_opex": 10,
                        "land": 12, "working_capital": 8, "salvage_value": 35, "discount_rate": 0.25,
                        "depreciation": {"life": 2, "residual_value": 20}})
    # Spend 100 + 12 + 8 up front. Operations earn 90 - 20 - 10 each year.
    # Charge (100 - 20) / 2 each year. Sale adds 35 - 20 to taxable income.
    # Taxes are 20 / 4 and 35 / 4. The last cash flow also recovers 12 + 8 and receives 35.
    columns = ("net_cash_flow", "depreciation", "gain_on_sale", "project_taxable_income", "project_tax",
               "project_cash_flow", "drawdown", "interest", "principal", "loan_balance",
               "equity_taxable_income", "equity_tax", "equity_cash_flow")
    expected = [
        (-120, 0, 0, 0, 0, -120, 0, 0, 0, 0, 0, 0, -120),
        (60, 40, 0, 20, 5, 55, 0, 0, 0, 0, 20, 5, 55),
        (115, 40, 15, 35, 8.75, 106.25, 0, 0, 0, 0, 35, 8.75, 106.25),
    ]
    assert result["ok"] and result["currency"] == "TRY" and result["issues"] == []
    assert len(result["years"]) == len(expected)
    for year, (row, values) in enumerate(zip(result["years"], expected)):
        assert row == {"year": year, "phase": "operation" if year else "construction", **dict(zip(columns, values))}

    # NPV = -120 + 55 / 1.25 + 106.25 / 1.25**2 = -8.
    # IRR solves -120*q**2 + 55*q + 106.25 = 0 for q = 1 + IRR.
    rate = (55 + math.sqrt(55**2 + 4 * 120 * 106.25)) / 240 - 1
    assert result["project"] == result["equity"] == {
        "npv": {"value": pytest.approx(-8), "unit": "TRY"},
        "irr": {"value": pytest.approx(rate, rel=1e-11), "unit": "1", "status": "ok"},
        "total_tax": {"value": 13.75, "unit": "TRY"},
    }
    assert json.loads(json.dumps(result, allow_nan=False)) == result


@pytest.mark.parametrize("losses,taxes", [
    ({}, [0, 0, 0]), ({"losses": "immediate"}, [0, -7.5, 7.5]), ({"losses": "none"}, [0, 0, 7.5]),
])
def test_after_tax_losses(losses, taxes):
    # After fixed costs of 20 and depreciation of 50, receipts of 40 and 100
    # yield -30 and +30. The first loss offsets the later profit, gives a refund
    # of 30 / 4 immediately, or expires unused, depending on the rule.
    result = after_tax({**_TAX, **losses, "annual_revenue": 100, "fixed_opex": 20, "production": [0.4]})
    assert [row["project_taxable_income"] for row in result["years"]] == [0, -30, 30]
    assert [row["project_tax"] for row in result["years"]] == taxes
    assert result["project"]["total_tax"]["value"] == sum(taxes)


@pytest.mark.parametrize("life,charges,gain,last_income", [(4, [20, 20], -25, 15), (1, [80, 0], 15, 75)])
def test_after_tax_depreciation_life(life, charges, gain, last_income):
    # At sale for 35 after two years, book is 100 - 2 * 20 = 60 for life 4,
    # or 20 for life 1. Last taxable income is 60 less the last charge plus the gain.
    result = after_tax({**_TAX, "salvage_value": 35, "depreciation": {"life": life, "residual_value": 20}})
    assert [row["depreciation"] for row in result["years"]] == [0, *charges]
    assert [row["gain_on_sale"] for row in result["years"]] == [0, 0, gain]
    assert result["years"][-1]["project_taxable_income"] == last_income


def test_after_tax_equal_principal_by_hand():
    result = after_tax({**_TAX, "construction": [0.25, 0.75], "losses": "immediate",
                        "financing": {**_LOAN, "repayment": "equal_principal"}})
    # Borrow 80% of 25 and 75 at year end. Opening balances 0, 20, 80, 40
    # cost 10% each year. Pay 80 / 2 in each operating year.
    # Equity income is 0 - 0, 0 - 2, 60 - 50 - 8, 60 - 50 - 4.
    # Subtract one quarter of that income in tax. Year 1 equity flow is
    # -75 + 60 - 2 + 0.5. Year 2 is 60 - 8 - 40 - 0.5 and year 3 is 60 - 4 - 40 - 1.5.
    columns = ("drawdown", "interest", "principal", "loan_balance", "equity_taxable_income", "equity_tax",
               "equity_cash_flow")
    assert [tuple(row[key] for key in columns) for row in result["years"]] == [
        (20, 0, 0, 20, 0, 0, -5),
        (60, 2, 0, 80, -2, -0.5, -16.5),
        (0, 8, 40, 40, 2, 0.5, 11.5),
        (0, 4, 40, 0, 6, 1.5, 14.5),
    ]


@pytest.mark.parametrize("rate,payment", [(0.1, 80 * 0.1 / (1 - 1.1**-2)), (0, 40)])
def test_after_tax_annuity(rate, payment):
    # Discount two equal payments back to the last construction year to get 80.
    # First interest is 80*r. Second interest is r times the balance after the first payment.
    result = after_tax({**_TAX, "financing": {**_LOAN, "interest_rate": rate}})
    first_principal = payment - 80 * rate
    balance = 80 - first_principal
    first, second = result["years"][1:]
    assert (first["interest"], first["principal"], first["loan_balance"]) == pytest.approx((80 * rate, first_principal, balance))
    assert (second["interest"], second["principal"], second["loan_balance"]) == pytest.approx((balance * rate, balance, 0))


@pytest.mark.parametrize("construction,rate,tax_rate,repayment", [
    ([1], 0, 0.25, "annuity"), ([0.25, 0.75], 0.1, 0, "annuity"),
    ([0.2, 0.3, 0.5], 0.08, 0.4, "equal_principal"), ([0.75, 0.25], 0.2, 1, "annuity"),
])
def test_after_tax_invariants(construction, rate, tax_rate, repayment):
    base = {**_PROFIT, "construction": construction, "discount_rate": rate * (1 - tax_rate),
            "land": 14, "working_capital": 12, "salvage_value": 24, "production": [0.25]}
    before_tax = cash_flow(base)
    # At zero tax, debt-free project and equity flows both reduce to the original cash flows.
    unlevered = after_tax({**base, "tax_rate": 0, "depreciation": {"life": 3}})
    zero_debt = after_tax({**base, "tax_rate": 0, "depreciation": {"life": 3}, "financing": {**_LOAN, "debt_share": 0}})
    assert unlevered == zero_debt
    assert unlevered["project"] == unlevered["equity"]
    assert unlevered["project"]["npv"] == before_tax["npv"]

    result = after_tax({**base, "tax_rate": tax_rate, "losses": "immediate", "depreciation": {"life": 3},
                        "financing": {**_LOAN, "interest_rate": rate, "repayment": repayment}})
    rows = result["years"]
    assert rows[-1]["loan_balance"] == 0
    assert math.fsum(row["drawdown"] for row in rows) == pytest.approx(80)
    assert math.fsum(row["principal"] for row in rows) == pytest.approx(80)
    # Draws less principal equal each balance increment. Less after-tax interest,
    # that increment discounts to the change in discounted balance, which telescopes to zero.
    assert result["equity"]["npv"]["value"] == pytest.approx(result["project"]["npv"]["value"], abs=1e-10)
    # The project earns 15 + 60 + 24 - 100 over its life, with both recoveries cancelling their costs.
    assert result["project"]["total_tax"]["value"] == pytest.approx(tax_rate * (15 + 60 + 24 - 100))
    assert json.loads(json.dumps(result, allow_nan=False)) == result


def test_after_tax_equity_discount_rate():
    # Flows are -100 and two receipts of 60 - (60 - 50) / 4 = 57.5.
    result = after_tax({**_TAX, "equity_discount_rate": 0.25})
    assert result["project"]["npv"]["value"] == 15
    assert result["equity"]["npv"]["value"] == pytest.approx(-100 + 57.5 / 1.25 + 57.5 / 1.25**2)
    assert result["project"]["irr"] == result["equity"]["irr"]


@pytest.mark.parametrize("changes,code,field", [
    ({"extra": 1}, "invalid_option", "extra"),
    ({"tax_rate": None}, "out_of_range", "tax_rate"),
    ({"tax_rate": 1.1}, "out_of_range", "tax_rate"),
    ({"losses": []}, "invalid_option", "losses"),
    ({"depreciation": None}, "invalid_option", "depreciation"),
    ({"depreciation": {"life": 2.0}}, "out_of_range", "life"),
    ({"depreciation": {"life": 2, "method": []}}, "invalid_option", "method"),
    ({"depreciation": {"life": 2, "basis": 100}}, "invalid_option", "basis"),
    ({"depreciation": {"life": 2, "currency": "USD"}}, "invalid_option", "currency"),
    ({"depreciation": {"life": 2, "residual_value": 101}}, "out_of_range", "residual_value"),
    ({"depreciation": {"life": 2, "factor": 2}}, "invalid_option", "factor"),
    ({"financing": []}, "invalid_option", "financing"),
    ({"financing": {}}, "out_of_range", "debt_share"),
    ({"financing": {**_LOAN, "interest_rate": float("inf")}}, "out_of_range", "interest_rate"),
    ({"financing": {**_LOAN, "term": True}}, "out_of_range", "term"),
    ({"financing": {**_LOAN, "term": 3}}, "out_of_range", "term"),
    ({"financing": {**_LOAN, "repayment": []}}, "invalid_option", "repayment"),
    ({"financing": {**_LOAN, "extra": 1}}, "invalid_option", "extra"),
    ({"financing": {**_LOAN, "interest_rate": 1e308}}, "out_of_range", "equity_taxable_income"),
    ({"equity_discount_rate": -1}, "out_of_range", "equity_discount_rate"),
    ({"equity_discount_rate": 1e308}, "out_of_range", "equity_discount_rate"),
])
def test_after_tax_bad_input(changes, code, field):
    result = after_tax({**_TAX, **changes})
    assert result["ok"] is False and result["years"] == []
    assert result["project"] is None and result["equity"] is None
    check_issue(result, code, field)


_PRICE = {"fixed_capital": 100, "operating_years": 2, "quantity": 20, "target_rate": 0.25}
_PROJECT_PRICE = {**_PRICE, "view": "project", "tax_rate": 0.25, "depreciation": {"life": 2}}


def test_minimum_price_before_tax_by_hand_and_irr():
    base = {"fixed_capital": 100, "operating_years": 2, "fixed_opex": 10,
            "variable_opex": 20, "production": [0.5], "currency": "TRY"}
    result = minimum_price({**base, "quantity": 20, "quantity_unit": "t",
                            "byproduct_revenue": 30, "target_rate": 0.25})
    # For full-production revenue R, NPV = -100 + (0.5*(R-20)-10)*0.8
    # + (R-20-10)*0.64 = 1.04*(R-20) - 114.4. Thus R = 130 and price = (130-30)/20.
    assert result["ok"] and result["issues"] == []
    assert result["price"] == {"value": pytest.approx(5), "unit": "TRY/t", "status": "ok"}
    assert result["annual_revenue"] == {"value": pytest.approx(130), "unit": "TRY"}
    assert result["npv"] == {"value": pytest.approx(0, abs=1e-10), "unit": "TRY"}
    metrics = profitability({**base, "annual_revenue": result["annual_revenue"]["value"], "discount_rate": 0.25})
    assert metrics["irr"]["value"] == pytest.approx(0.25, abs=1e-11)
    assert json.loads(json.dumps(result, allow_nan=False)) == result


def test_minimum_price_immediate_losses_by_hand():
    result = minimum_price({**_PROJECT_PRICE, "fixed_opex": 20, "production": [0.5], "losses": "immediate"})
    # Depreciation is 50 a year. Taxable incomes are 0.5*R-70 and R-70.
    # The first is negative at the root and gives a same-year refund. Cash flows
    # after 25% tax are 0.375*R-2.5 and 0.75*R-2.5. NPV = 0.78*R - 103.6.
    expected = 103.6 / 0.78
    assert result["ok"] and result["issues"] == []
    assert result["price"] == {"value": pytest.approx(expected / 20, rel=1e-10), "unit": "USD/kg", "status": "ok"}
    assert result["annual_revenue"]["value"] == pytest.approx(expected, rel=1e-10)
    assert 0 <= result["npv"]["value"] < 1e-8


def test_minimum_price_carry_forward_by_hand():
    result = minimum_price({**_PROJECT_PRICE, "fixed_opex": 20, "production": [0.4], "losses": "carry_forward"})
    # For 100 < R < 175, year 1 carries forward its loss of 70-0.4*R.
    # Year 2 pays 25% of (R-70) - (70-0.4*R). NPV = -100
    # + 0.8*(0.4*R-20) + 0.64*(R-20-0.25*(1.4*R-140)) = 0.736*R - 106.4.
    expected = 106.4 / 0.736
    assert result["ok"] and result["issues"] == []
    assert result["price"]["value"] == pytest.approx(expected / 20, rel=1e-10)
    assert result["annual_revenue"]["value"] == pytest.approx(expected, rel=1e-10)
    assert 0 <= result["npv"]["value"] < 1e-8


def test_minimum_price_equity_with_loan():
    base = {"fixed_capital": 100, "operating_years": 2, "tax_rate": 0.25,
            "depreciation": {"life": 2}, "financing": {**_LOAN, "repayment": "equal_principal"}}
    result = minimum_price({**base, "view": "equity", "quantity": 20, "target_rate": 0.25})
    # The 80 draw leaves an initial equity cost of 20. Repay 40 twice, with
    # interest of 8 and 4. At the root, positive taxable income in both years
    # gives cash flows 0.75*R-33.5 and 0.75*R-30.5. NPV = 1.08*R - 66.32.
    assert result["ok"] and result["issues"] == []
    price = result["price"]["value"]
    assert price == pytest.approx(66.32 / 1.08 / 20, rel=1e-10)
    at_price = after_tax({**base, "annual_revenue": price * 20, "discount_rate": 0.25})
    below_price = after_tax({**base, "annual_revenue": price * 20 * (1 - 1e-8), "discount_rate": 0.25})
    assert at_price["equity"]["npv"] == result["npv"]
    assert 0 <= result["npv"]["value"] < 1e-8
    assert below_price["equity"]["npv"]["value"] < 0


def test_minimum_price_zero():
    result = minimum_price({**_PRICE, "byproduct_revenue": 80})
    # The by-product alone yields -100 + 80*(0.8+0.64) = 15.2.
    assert result == {"ok": True, "price": {"value": 0, "unit": "USD/kg", "status": "ok"},
                      "annual_revenue": {"value": 80, "unit": "USD"},
                      "npv": {"value": pytest.approx(15.2), "unit": "USD"}, "issues": []}


@pytest.mark.parametrize("changes", [
    {"production": [0, 0]},
    {"view": "project", "tax_rate": 1, "depreciation": {"life": 2}},
])
def test_minimum_price_not_reached(changes):
    # No production leaves NPV at -100. At 100% tax the yearly receipts cannot
    # exceed the 50 depreciation charge, so NPV cannot reach zero at 25%.
    result = minimum_price({**_PRICE, **changes})
    assert result == {"ok": True, "price": {"value": None, "unit": "USD/kg", "status": "not_reached"},
                      "annual_revenue": None, "npv": None, "issues": []}
    assert json.loads(json.dumps(result, allow_nan=False)) == result


@pytest.mark.parametrize("data,code,field", [
    (None, "invalid_option", "request"),
    ({}, "out_of_range", "quantity"),
    ({**_PRICE, "quantity": 0}, "out_of_range", "quantity"),
    ({**_PRICE, "quantity": True}, "out_of_range", "quantity"),
    ({**_PRICE, "target_rate": -1}, "out_of_range", "target_rate"),
    ({**_PRICE, "target_rate": float("nan")}, "out_of_range", "target_rate"),
    ({**_PRICE, "byproduct_revenue": -1}, "out_of_range", "byproduct_revenue"),
    ({**_PRICE, "quantity_unit": ""}, "invalid_option", "quantity_unit"),
    ({**_PRICE, "view": []}, "invalid_option", "view"),
    ({**_PRICE, "tax_rate": 0}, "invalid_option", "tax_rate"),
    ({**_PRICE, "losses": "none"}, "invalid_option", "losses"),
    ({**_PRICE, "depreciation": {"life": 2}}, "invalid_option", "depreciation"),
    ({**_PRICE, "financing": None}, "invalid_option", "financing"),
    ({**_PROJECT_PRICE, "target_rate": -0.1}, "out_of_range", "target_rate"),
    ({**_PROJECT_PRICE, "discount_rate": 0}, "invalid_option", "discount_rate"),
    ({**_PROJECT_PRICE, "equity_discount_rate": 0}, "invalid_option", "equity_discount_rate"),
    ({**_PROJECT_PRICE, "annual_revenue": 0}, "invalid_option", "annual_revenue"),
    ({**_PROJECT_PRICE, "depreciation": {"life": 0}}, "out_of_range", "life"),
])
def test_minimum_price_bad_input(data, code, field):
    result = minimum_price(data)
    assert result["ok"] is False
    assert result["price"] is result["annual_revenue"] is result["npv"] is None
    check_issue(result, code, field)


def test_the_app_gets_the_same_table_as_json():
    import json

    from opd_engine.runtime import cash_flow_json

    request = {"fixed_capital": 1e6, "annual_revenue": 5e5, "operating_years": 3, "discount_rate": 0.1}
    answer = json.loads(cash_flow_json(json.dumps(request)))
    measures = profitability(request)
    assert answer.pop("measures") == {k: measures[k] for k in ("irr", "roi", "payback", "discounted_payback")}
    assert answer.pop("traces") == measures["traces"]
    assert answer == cash_flow(request)
    assert json.loads(cash_flow_json("{}"))["issues"][0]["severity"] == "error"


_BREAK_EVEN = {"fixed_capital": 100, "operating_years": 2, "quantity": 20, "price": 7,
               "discount_rate": 0.25, "byproduct_revenue": 30, "fixed_opex": 10,
               "variable_opex": 20, "production": [0.5], "currency": "TRY", "quantity_unit": "t"}


def test_break_even_before_tax_by_hand():
    result = break_even(_BREAK_EVEN)
    assert result["ok"] and result["issues"] == []
    # Full-rate contribution = 7*20 + 30 - 20 = 150. Allocate 100/2 per year
    # for the write-off. At either point contribution covers the stated cost.
    for key, expected in (("cash", 10 / 150), ("with_writeoff", 60 / 150)):
        assert result["yearly"][key] == {
            "value": pytest.approx(expected), "unit": "1", "status": "ok",
            "margin_of_safety": pytest.approx(1 - expected),
        }

    # The two operating years discount to 0.8 and 0.64. The ramp contributes
    # 0.5*0.8 + 0.64 = 1.04, and fixed costs count for 1.44.
    # Base NPV = 150*1.04 - 10*1.44 - 100 = 41.6. In turn, set
    # 156*f = 114.4, (20*p+30-20)*1.04 = 114.4, K = 156-14.4,
    # (170-v)*1.04 = 114.4, and 1.44*F = 156-100.
    assert result["npv"] == {"value": pytest.approx(41.6), "unit": "TRY"}
    for key, base, expected, unit in (
        ("production_factor", 1, 114.4 / 156, "1"), ("price", 7, 5, "TRY/t"),
        ("fixed_capital", 100, 141.6, "TRY"), ("variable_opex", 20, 60, "TRY"),
        ("fixed_opex", 10, 56 / 1.44, "TRY"),
    ):
        assert result["project"][key] == {
            "value": pytest.approx(expected), "relative_change": pytest.approx(expected / base - 1),
            "unit": unit, "status": "ok",
        }
    assert json.loads(json.dumps(result, allow_nan=False)) == result


def test_break_even_capital_with_construction_and_salvage():
    # A 50/50 spend discounts to 0.5 + 0.5*0.8 = 0.9 per unit of capital;
    # salvage is 20% of capital in year 3. Operating inflows are 65 and 140
    # in years 2 and 3. Thus NPV = 113.28 - 0.7976*K.
    result = break_even({**_BREAK_EVEN, "construction": [0.5, 0.5], "salvage_value": 20})
    assert result["ok"]
    assert result["project"]["fixed_capital"]["value"] == pytest.approx(113.28 / 0.7976)
    assert result["yearly"]["with_writeoff"]["value"] == pytest.approx(60 / 150)


@pytest.mark.parametrize("view", ["before_tax", "project", "equity"])
def test_break_even_price_matches_minimum_price(view):
    data = {**_BREAK_EVEN, "view": view}
    if view != "before_tax":
        data.update(tax_rate=0.25, depreciation={"life": 2}, financing=_LOAN)
    other = {key: value for key, value in data.items() if key not in ("price", "discount_rate")}
    minimum = minimum_price({**other, "target_rate": data["discount_rate"]})
    result = break_even(data)
    assert result["ok"] and minimum["ok"]
    assert result["project"]["price"]["value"] == pytest.approx(minimum["price"]["value"], rel=1e-9)


@pytest.mark.parametrize("view", ["project", "equity"])
def test_break_even_after_tax_zeros_each_npv(view):
    data = {**_BREAK_EVEN, "view": view, "tax_rate": 0.25, "salvage_value": 20,
            "depreciation": {"life": 2, "residual_value": 10}, "financing": _LOAN}
    result = break_even(data)
    assert result["ok"] and json.loads(json.dumps(result, allow_nan=False)) == result
    tax_inputs = {key: value for key, value in data.items() if key not in
                  ("price", "quantity", "quantity_unit", "byproduct_revenue", "view")}
    tax_inputs["annual_revenue"] = 170
    for field, point in result["project"].items():
        assert point["status"] == "ok"
        value = point["value"]
        varied = tax_inputs.copy()
        if field == "production_factor":
            varied["production"] = [0.5 * value, value]
        elif field == "price":
            varied["annual_revenue"] = 20 * value + 30
        else:
            varied[field] = value
            if field == "fixed_capital":
                varied.update(salvage_value=0.2 * value, depreciation={"life": 2, "residual_value": 0.1 * value})
        check = after_tax(varied)
        assert check["ok"]
        assert check[view]["npv"]["value"] == pytest.approx(0, abs=1e-8)


def test_break_even_statuses_and_zero_base():
    result = break_even({**_BREAK_EVEN, "price": 0, "variable_opex": 30})
    assert result["ok"]
    assert result["yearly"]["cash"] == {
        "value": None, "unit": "1", "status": "no_positive_contribution", "margin_of_safety": None,
    }
    assert result["yearly"]["with_writeoff"] == result["yearly"]["cash"]
    assert result["project"]["production_factor"]["status"] == "not_reached"
    assert result["project"]["production_factor"]["value"] is None
    assert result["project"]["price"]["status"] == "ok"
    assert result["project"]["price"]["relative_change"] is None

    result = break_even({**_BREAK_EVEN, "price": 1})
    assert result["yearly"]["with_writeoff"]["value"] == pytest.approx(2)
    assert result["yearly"]["with_writeoff"]["margin_of_safety"] == pytest.approx(-1)
    assert result["project"]["production_factor"]["status"] == "not_reached"

    result = break_even({**_BREAK_EVEN, "byproduct_revenue": 200})
    assert result["project"]["price"]["status"] == "not_reached"
    assert result["project"]["price"]["value"] is None

    for losses in ("immediate", "carry_forward"):
        result = break_even({**_BREAK_EVEN, "view": "project", "tax_rate": 1,
                             "depreciation": {"life": 2}, "losses": losses})
        assert result["project"]["price"]["status"] == "not_reached"
        assert result["project"]["price"]["value"] is None

    result = break_even({**_BREAK_EVEN, "production": [0, 0], "fixed_capital": 0, "fixed_opex": 0})
    assert result["project"]["price"]["status"] == "indeterminate"
    assert result["project"]["price"]["value"] is None


@pytest.mark.parametrize("data,code,field", [
    (None, "invalid_option", "request"),
    ({key: value for key, value in _BREAK_EVEN.items() if key != "price"}, "out_of_range", "price"),
    ({**_BREAK_EVEN, "price": float("inf")}, "out_of_range", "price"),
    ({**_BREAK_EVEN, "price": -1}, "out_of_range", "price"),
    ({**_BREAK_EVEN, "discount_rate": -1}, "out_of_range", "discount_rate"),
    ({**_BREAK_EVEN, "quantity": 0}, "out_of_range", "quantity"),
    ({**_BREAK_EVEN, "view": []}, "invalid_option", "view"),
    ({**_BREAK_EVEN, "target_rate": 0}, "invalid_option", "target_rate"),
    ({**_BREAK_EVEN, "production": [1.2]}, "out_of_range", "production"),
    ({**_BREAK_EVEN, "view": "project", "discount_rate": -0.1}, "out_of_range", "discount_rate"),
    ({**_BREAK_EVEN, "view": "equity", "tax_rate": 0.25,
      "depreciation": {"life": 2, "residual_value": 101}}, "out_of_range", "residual_value"),
])
def test_break_even_bad_input(data, code, field):
    result = break_even(data)
    assert not result["ok"]
    assert result["yearly"] is result["project"] is result["npv"] is None
    check_issue(result, code, field)


_SMALL = {"fixed_capital": 100, "annual_revenue": 140, "operating_years": 1, "discount_rate": 0.8}
_LARGE = {**_SMALL, "fixed_capital": 300, "annual_revenue": 390}
_COMPARISON = {"discount_rate": 0.1, "scenarios": [{"name": "Small", "request": _SMALL},
                                                 {"name": "Large", "request": _LARGE}]}


def test_compare_ranking_conflict_and_crossover():
    result = compare(_COMPARISON)
    assert result["ok"] and result["base"] == "Small"
    small, large = result["scenarios"]
    # IRRs are 140/100 - 1 and 390/300 - 1. Incremental flows are -200, +250,
    # so the NPVs are equal at 250/200 - 1 = 25%. At 10%, Large has higher NPV.
    assert small["metrics"]["irr"]["value"] == pytest.approx(0.4)
    assert large["metrics"]["irr"]["value"] == pytest.approx(0.3)
    assert small["incremental_irr"]["status"] == "no_sign_change"
    assert large["incremental_irr"]["value"] == pytest.approx(0.25)
    assert small["metrics"]["npv"]["value"] == pytest.approx(140 / 1.1 - 100)
    assert large["deltas"]["npv"]["value"] == pytest.approx(250 / 1.1 - 200)
    assert large["deltas"]["capital"]["value"] == 200
    assert large["deltas"]["irr"]["value"] == pytest.approx(-0.1)
    # One-year paybacks use capital / receipts, at face value and discounted.
    payback_delta = 300 / 390 - 100 / 140
    assert large["deltas"]["payback"]["value"] == pytest.approx(payback_delta)
    assert large["deltas"]["discounted_payback"]["value"] == pytest.approx(1.1 * payback_delta)
    assert large["deltas"]["roi"]["value"] == pytest.approx(90 / 300 - 40 / 100)
    assert result["rankings"] == {"npv": ["Large", "Small"], "equivalent_annual_value": ["Large", "Small"]}
    assert result["irr_npv_conflicts"] == [{"higher_npv": "Large", "higher_irr": "Small"}]
    at_crossover = compare({**_COMPARISON, "discount_rate": 0.25, "base": "Large"})
    assert at_crossover["scenarios"][0]["deltas"]["npv"]["value"] == pytest.approx(0)
    assert at_crossover["scenarios"][0]["incremental_irr"]["value"] == pytest.approx(0.25)
    json.dumps(result, allow_nan=False)


def test_compare_unequal_lives_and_zero_padding():
    result = compare({"discount_rate": 0, "scenarios": [
        {"name": "Short", "request": {**_SMALL, "annual_revenue": 130}},
        {"name": "Long", "request": {**_SMALL, "annual_revenue": 75, "operating_years": 2}},
    ]})
    assert result["ok"]
    short, long = result["scenarios"]
    # NPVs are 30 and 50, worth respectively 30/1 and 50/2 per year.
    assert short["metrics"]["equivalent_annual_value"]["value"] == 30
    assert long["metrics"]["equivalent_annual_value"]["value"] == 25
    assert long["deltas"]["equivalent_annual_value"]["value"] == -5
    assert result["rankings"] == {"npv": ["Long", "Short"], "equivalent_annual_value": ["Short", "Long"]}
    # Incremental flows are 0, -55, +75, so the crossover is 75/55 - 1.
    assert long["incremental_irr"]["value"] == pytest.approx(75 / 55 - 1)


def test_compare_annualizes_elapsed_construction_time():
    multi = {**_SMALL, "construction": [0.5, 0.5]}
    result = compare({**_COMPARISON, "scenarios": [_COMPARISON["scenarios"][0],
                                                   {"name": "Two construction years", "request": multi}]})
    project = result["scenarios"][1]
    # -50 at year 0, -50 at year 1 and +140 at year 2, annualized over years 1–2.
    assert project["project_years"] == 2
    assert project["metrics"]["equivalent_annual_value"]["value"] == pytest.approx(
        (-50 - 50 / 1.1 + 140 / 1.21) / (1 / 1.1 + 1 / 1.21))


def test_compare_incremental_irr_uses_ambiguity_rule():
    base = {**_SMALL, "fixed_capital": 0, "annual_revenue": 132, "operating_years": 2, "production": [0, 1]}
    data = {"discount_rate": 0, "scenarios": [
        {"name": "Base", "request": base},
        {"name": "Alternative", "request": {**_SMALL, "annual_revenue": 230,
                                             "operating_years": 2, "production": [1, 0]}},
    ]}
    # Difference [-100, 230, -132] has roots 10% and 20%.
    assert compare(data)["scenarios"][1]["incremental_irr"]["status"] == "ambiguous"


def test_compare_converts_currency_and_requires_rate():
    eur = {"name": "EUR plant", "request": {**_SMALL, "currency": "EUR"}}
    request = {**_COMPARISON, "scenarios": [_COMPARISON["scenarios"][0], eur]}
    missing = compare(request)
    assert not missing["ok"]
    assert missing["issues"][0]["code"] == "missing_spec"
    assert missing["issues"][0]["params"] == {"target": "EUR plant", "spec": "exchange_rates.EUR"}
    result = compare({**request, "exchange_rates": {"EUR": 2}})
    scenario = result["scenarios"][1]
    # USD cash flows are -200 and +280, versus -100 and +140 for the base.
    assert scenario["metrics"]["capital"] == {"value": 200, "unit": "USD", "status": "ok"}
    assert scenario["metrics"]["npv"]["value"] == pytest.approx(280 / 1.1 - 200)
    assert scenario["deltas"]["roi"]["value"] == 0
    assert scenario["incremental_irr"]["value"] == pytest.approx(0.4)
    json.dumps(missing, allow_nan=False)


@pytest.mark.parametrize("view,capital,receipt", [("project", 200, 192.5), ("equity", 100, 85)])
def test_compare_tax_views_and_capital_cost_index(view, capital, receipt):
    taxed = {**_SMALL, "annual_revenue": 150, "salvage_value": 20, "tax_rate": 0.25,
             "equity_discount_rate": 0.6, "losses": "immediate",
             "depreciation": {"life": 1, "residual_value": 20},
             "financing": {"debt_share": 0.5, "term": 1, "interest_rate": 0.1}}
    data = {**_COMPARISON, "view": view, "cost_index": 200, "scenarios": [
        {"name": "Base", "request": taxed, "cost_index": 200},
        {"name": "Rebased", "request": taxed, "cost_index": 100},
    ]}
    result = compare(data)
    assert result["ok"]
    metrics = result["scenarios"][1]["metrics"]
    # Index doubles capital, salvage and residual. Depreciation is 160,
    # book value and sale are both 40. Project tax refunds 2.5 on a loss of 10.
    # Equity borrows 100, repays 100 + 10 interest and gets a refund of 5.
    assert metrics["capital"]["value"] == capital
    assert metrics["npv"]["value"] == pytest.approx(receipt / 1.1 - capital)
    assert metrics["irr"]["value"] == pytest.approx(receipt / capital - 1)
    assert set(metrics) == {"capital", "npv", "irr", "equivalent_annual_value"}
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("request_changes,scenario_changes,target,field", [
    ({}, {"request": {**_LARGE, "operating_years": 0}}, "Large", "operating_years"),
    ({}, {"request": {**_LARGE, "fixed_capital": math.inf}}, "Large", "fixed_capital"),
    ({}, {"name": "Small"}, "Small", "name"),
    ({}, {"name": []}, "scenarios[2]", "name"),
    ({"base": "Absent"}, {}, "economics", "base"),
    ({"view": []}, {}, "economics", "view"),
])
def test_compare_bad_input(request_changes, scenario_changes, target, field):
    first, second = _COMPARISON["scenarios"]
    result = compare({**_COMPARISON, "scenarios": [first, {**second, **scenario_changes}], **request_changes})
    assert not result["ok"] and result["scenarios"] == []
    params = result["issues"][0]["params"]
    assert params["target"] == target
    assert params.get("spec", params.get("option")) == field
    json.dumps(result, allow_nan=False)


def test_the_app_gets_taxes_depreciation_and_minimum_price_in_one_answer():
    """T243, T244, T248 in the app: the optional parts give the same numbers as the engine functions."""
    import json

    from opd_engine.runtime import cash_flow_json

    request = {"fixed_capital": 100, "annual_revenue": 40, "fixed_opex": 10, "operating_years": 10,
               "discount_rate": 0.1, "currency": "EUR"}
    taxes = {"tax_rate": 0.25, "depreciation": {"method": "sum_of_years", "life": 5},
             "financing": {"debt_share": 0.5, "interest_rate": 0.06, "term": 5}, "equity_discount_rate": 0.12}
    selling = {"quantity": 1000, "quantity_unit": "t", "target_rate": 0.08, "view": "equity"}
    answer = json.loads(cash_flow_json(json.dumps({**request, "taxes": taxes, "selling_price": selling})))
    assert answer["ok"] is True
    taxed = after_tax({**request, **taxes})
    assert answer["after_tax"] == json.loads(json.dumps({k: taxed[k] for k in ("years", "project", "equity")}))
    schedule = depreciation({**taxes["depreciation"], "basis": 100, "currency": "EUR"})
    assert answer["depreciation"]["years"] == schedule["years"]
    assert answer["depreciation"]["total"] == 100
    # The minimum price uses the target rate, not the discount rates of the table.
    inputs = {k: v for k, v in request.items() if k not in ("annual_revenue", "discount_rate")}
    price = minimum_price({**inputs, **{k: v for k, v in taxes.items() if k != "equity_discount_rate"}, **selling})
    assert answer["minimum_price"]["price"] == price["price"]
    assert answer["minimum_price"]["price"]["unit"] == "EUR/t"
    # Before tax, the price makes the year-0 NPV zero at the target rate: R = 10 + 100 / annuity factor.
    plain = json.loads(cash_flow_json(json.dumps({**request, "selling_price": {"quantity": 1000, "target_rate": 0.1}})))
    annuity = (1 - 1.1 ** -10) / 0.1
    assert plain["minimum_price"]["annual_revenue"]["value"] == pytest.approx(10 + 100 / annuity, rel=1e-9)
    assert "after_tax" not in plain


@pytest.mark.parametrize("part", [{"taxes": {"tax_rate": 2, "depreciation": {"life": 5}}},
                                  {"taxes": {"tax_rate": 0.2}},
                                  {"selling_price": {"quantity": 0, "target_rate": 0.1}},
                                  {"taxes": 3}])
def test_the_app_reports_bad_tax_and_price_inputs(part):
    import json

    from opd_engine.runtime import cash_flow_json

    request = {"fixed_capital": 100, "annual_revenue": 40, "operating_years": 10, "discount_rate": 0.1, **part}
    answer = json.loads(cash_flow_json(json.dumps(request)))
    assert answer["ok"] is False
    assert answer["issues"][0]["severity"] == "error"
