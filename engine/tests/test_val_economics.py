"""Costs and economics against references that the modules do not use (T885 to T912).

Published results: OpenStax, Principles of Finance, section 16.6; the examples of Excel's IRR, SYD and DDB functions (Microsoft Support);
IRS Publication 946, table A-1. The rest is recomputed here by a second method: plain loops, the roots of a polynomial, or whole tables of flows.
"""

import math
import random

import numpy as np
import pytest

pytest.importorskip("thermo")

from opd_engine.calc import run as calculate
from opd_engine.cost_correlations import cost_correlations
from opd_engine.costing import _DATA
from opd_engine.economics import after_tax, break_even, cash_flow, compare, depreciation, minimum_price, profitability
from opd_engine.location import location
from opd_engine.price_records import Series
from opd_engine.runtime import costing, utilities
from test_costing import cost, rows, solved
from test_economics_open_data import CASE, price, risk

BAR = 1e5


def item(kind, results, equipment, specs=None, **request):
    pressure = request.pop("pressure", 101325.0)
    answer = costing(solved(kind, results, specs, pressure=pressure), request)
    return rows(answer)[equipment], answer


# ---- purchase and installed cost of single items (T885 to T890, T903 to T905)

# log10 C = K1 + K2 log10 A + K3 (log10 A)² worked out with a calculator, then C (B1 + B2 F_M) in carbon steel
BY_HAND = [
    ("pump", {"power": 10e3}, None, "centrifugal_pump", 3.5966, 1.89 + 1.35 * 1.6),
    ("pump", {"power": 100e3}, None, "centrifugal_pump", 4.1116, 1.89 + 1.35 * 1.6),
    ("compressor", {"power": 1000e3}, None, "centrifugal_compressor", 5.4466, 2.8),
    ("compressor", {"power": 1000e3}, None, "electric_drive", 5.0448, 1.5),
    ("expander", {"power": 100e3}, None, "axial_gas_turbine", 4.8743, 3.5),
    ("expander", {"power": 1000e3}, None, "axial_gas_turbine", 5.4261, 3.5),
    ("heat_exchanger", {"area": 10}, None, "fixed_tube_sheet", 4.1851, 3.29),
    ("heat_exchanger", {"area": 1000}, None, "fixed_tube_sheet", 4.8863, 3.29),
    ("cstr", {}, {"volume": {"value": 100.0, "unit": "m3"}}, "vertical_vessel", 4.8240, 4.07)]


@pytest.mark.parametrize("kind, results, specs, equipment, log_cost, factor", BY_HAND)
def test_one_item_by_hand(kind, results, specs, equipment, log_cost, factor):
    row, _ = item(kind, results, equipment, specs)
    assert cost(row) == pytest.approx(10**log_cost, rel=1e-9)
    assert cost(row, "bare_module_cost") == pytest.approx(10**log_cost * factor, rel=1e-9)


@pytest.mark.parametrize("kind, results, equipment, gauge, constants, bare, steel, stainless", [
    ("pump", {"power": 10e3}, "centrifugal_pump", 50, (-0.3935, 0.3957, -0.00226), (1.89, 1.35), 1.6, 2.3),
    ("heat_exchanger", {"area": 100}, "fixed_tube_sheet", 50, (0.03881, -0.11272, 0.08183), (1.63, 1.66), 1.0, 2.7)])
def test_pressure_and_material_factors(kind, results, equipment, gauge, constants, bare, steel, stainless):
    P = gauge * BAR + 101325
    s = math.log10(gauge)
    factor = 10 ** (constants[0] + constants[1] * s + constants[2] * s * s)
    assert factor > 1
    plain, _ = item(kind, results, equipment)
    pressed, _ = item(kind, results, equipment, pressure=P)
    alloy, _ = item(kind, results, equipment, pressure=P, materials={"U": "SS"})
    base = cost(plain, "bare_module_cost") / (bare[0] + bare[1] * steel)
    assert cost(pressed, "bare_module_cost") == pytest.approx(base * (bare[0] + bare[1] * steel * factor))
    assert cost(alloy, "bare_module_cost") == pytest.approx(base * (bare[0] + bare[1] * stainless * factor))
    assert cost(alloy, "base_module_cost") == cost(plain, "base_module_cost")  # the auxiliary facilities do not depend on it


@pytest.mark.parametrize("kind, key, equipment, unit", [("pump", "power", "centrifugal_pump", 1e3), ("compressor", "power", "centrifugal_compressor", 1e3),
                                                        ("expander", "power", "axial_gas_turbine", 1e3), ("heat_exchanger", "area", "fixed_tube_sheet", 1)])
def test_sizes_outside_the_range(kind, key, equipment, unit):
    low, high = (x * unit for x in _DATA[equipment]["range"])
    smallest, _ = item(kind, {key: low}, equipment)
    small, answer = item(kind, {key: low / 4}, equipment)
    assert cost(small) == pytest.approx(cost(smallest) * 0.25**0.6) and "cost_extrapolated" in {i["code"] for i in answer["issues"]}
    half, _ = item(kind, {key: high * 0.75}, equipment)
    two, answer = item(kind, {key: high * 1.5}, equipment)
    assert two["items"] == 2 and cost(two) == pytest.approx(2 * cost(half))
    assert costing(solved(kind, {key: 0.0}), {})["equipment"] == []  # no size, no price


def test_fired_heater_by_hand():
    """10 MW to 800 K: log C = 7.3488 − 1.1666·4 + 0.2028·16 = 5.9272; 50 bar gauge multiplies the installed cost."""
    document = lambda P: solved("heater", {"duty": 1e7}, T_in=300.0, T_out=800.0, pressure=P)  # noqa: E731
    plain = rows(costing(document(101325.0), {}))["fired_heater"]
    assert cost(plain) == pytest.approx(10**5.9272, rel=1e-9) and cost(plain, "bare_module_cost") == pytest.approx(2.1 * 10**5.9272, rel=1e-9)
    s = math.log10(50)
    pressed = rows(costing(document(50 * BAR + 101325), {}))["fired_heater"]
    assert cost(pressed, "bare_module_cost") / cost(plain, "bare_module_cost") == pytest.approx(10 ** (0.1347 - 0.2368 * s + 0.1021 * s * s))


def test_totals_of_a_plant_are_sums():
    parts = {"P": ("pump", {"power": 1e4}), "E": ("heat_exchanger", {"area": 100.0}), "K": ("compressor", {"power": 1e6})}
    whole = {"units": [], "streams": [], "results": {"converged": True, "units": {}, "streams": {}}}
    single = base = 0.0
    for uid, (kind, results) in parts.items():
        doc = solved(kind, results)
        alone = costing(doc, {"cepci": 800})
        single += alone["totals"]["bare_module_cost"]["value"]
        base += sum(cost(row, "base_module_cost") for row in alone["equipment"])
        whole["units"].append({**doc["units"][0], "id": uid})
        whole["results"]["units"][uid] = doc["results"]["units"]["U"]
        for s in doc["streams"]:
            sid = f"{uid}{s['id']}"
            whole["streams"].append({"id": sid, "from": {**s["from"], "unit": s["from"]["unit"].replace("U", uid)}, "to": {**s["to"], "unit": s["to"]["unit"].replace("U", uid)}})
            whole["results"]["streams"][sid] = doc["results"]["streams"][s["id"]]
    totals = {k: v["value"] for k, v in costing(whole, {"cepci": 800})["totals"].items()}
    assert totals["bare_module_cost"] == pytest.approx(single)
    assert totals["total_module_cost"] == pytest.approx(1.18 * single)
    assert totals["grassroots_cost"] == pytest.approx(1.18 * single + 0.5 * base)
    assert costing(whole, {"cepci": 400})["totals"]["grassroots_cost"]["value"] == pytest.approx(totals["grassroots_cost"] / 2)


# ---- operating cost (T891, T909)


def test_yearly_operating_cost_by_hand():
    """1 MW of heating for 8,000 h at the price of the catalogue, and the same bill at another price and other hours."""
    document = solved("heater", {"duty": 1e6}, T_in=300.0, T_out=420.0)
    first = utilities(document, {})
    load, = first["loads"]
    unit_price = load["annual_cost"]["value"] / (1e6 * 8000 * 3600)
    from opd_engine.utilities import default_utilities

    assert unit_price == pytest.approx(default_utilities()[load["utility"]]["price"], rel=1e-9)
    half = utilities(document, {"operating_time": 4000 * 3600.0})
    assert half["totals"]["annual_cost"]["value"] == pytest.approx(first["totals"]["annual_cost"]["value"] / 2)


# ---- cash flow, NPV, IRR (T892, T893)


def test_ten_equal_years_of_a_textbook():
    """800,000 for 150,000 a year over ten years: NPV 121,685.07 at 10 %, IRR 13.43 %."""
    r = profitability({"fixed_capital": 800000, "operating_years": 10, "annual_revenue": 150000, "discount_rate": 0.10})
    assert r["npv"]["value"] == pytest.approx(121685.07, abs=0.005)
    assert r["irr"]["value"] == pytest.approx(0.1343, abs=5e-5)
    assert r["payback"]["value"] == pytest.approx(800 / 150)


def rising(capital, receipts, rate):
    top = max(receipts)
    return {"fixed_capital": capital, "operating_years": len(receipts), "annual_revenue": top, "production": [r / top for r in receipts], "discount_rate": rate}


def test_rising_receipts_of_a_textbook():
    """30,000 for 6,000 to 18,000 over seven years at 9 %: NPV 26,947, IRR 27.7 %."""
    r = profitability(rising(30000, [6000, 8000, 10000, 12000, 14000, 16000, 18000], 0.09))
    assert r["npv"]["value"] == pytest.approx(26947, abs=0.5) and r["irr"]["value"] == pytest.approx(0.277, abs=5e-4)


@pytest.mark.parametrize("years, rate", [(5, 0.087), (4, -0.021), (2, -0.444)])
def test_internal_rate_of_the_excel_example(years, rate):
    r = profitability(rising(70000, [12000, 15000, 18000, 21000, 26000][:years], 0.1))
    assert r["irr"]["value"] == pytest.approx(rate, abs=5e-4)


def random_plant(k):
    rnd = random.Random(k)
    building, years = rnd.randint(1, 3), rnd.randint(3, 20)
    shares = [rnd.random() for _ in range(building)]
    return {"fixed_capital": rnd.uniform(1e6, 1e8), "construction": [s / sum(shares) for s in shares], "operating_years": years, "land": rnd.uniform(0, 1e6), "working_capital": rnd.uniform(0, 1e7),
            "annual_revenue": rnd.uniform(3e7, 9e7), "variable_opex": rnd.uniform(0, 1e7), "fixed_opex": rnd.uniform(0, 5e6), "salvage_value": rnd.uniform(0, 5e6), "production": [0.4, 0.8], "discount_rate": rnd.uniform(0, 0.3)}


@pytest.mark.parametrize("k", range(12))
def test_cash_flow_rebuilt_by_a_second_program(k):
    p = random_plant(k)
    m, n = len(p["construction"]), p["operating_years"]
    flows = [-p["fixed_capital"] * s for s in p["construction"]] + [(p["annual_revenue"] - p["variable_opex"]) * load - p["fixed_opex"] for load in ([0.4, 0.8] + [1.0] * n)[:n]]
    flows[0] -= p["land"]
    flows[m - 1] -= p["working_capital"]
    flows[-1] += p["land"] + p["working_capital"] + p["salvage_value"]
    r = profitability(p)
    assert [row["net_cash_flow"] for row in cash_flow(p)["years"]] == pytest.approx(flows)
    assert r["npv"]["value"] == pytest.approx(np.polyval(flows[::-1], 1 / (1 + p["discount_rate"])), rel=1e-9)
    # the rates of return are the positive roots of the polynomial of the flows
    roots = np.roots(flows[::-1])
    real = [1 / x.real - 1 for x in roots if abs(x.imag) < 1e-9 and x.real > 0]
    if r["irr"]["status"] == "ok":
        assert min(abs(r["irr"]["value"] - x) for x in real) < 1e-7


# ---- depreciation (T894, T895)


def test_sum_of_years_and_double_declining_of_excel():
    years = depreciation({"method": "sum_of_years", "basis": 30000, "life": 10, "residual_value": 7500})["years"]
    assert years[0]["charge"] == pytest.approx(4090.91, abs=0.005) and years[-1]["charge"] == pytest.approx(409.09, abs=0.005)
    declining = depreciation({"method": "declining_balance", "basis": 2400, "life": 10, "residual_value": 300})["years"]
    assert declining[0]["charge"] == pytest.approx(480) and declining[1]["charge"] == pytest.approx(384)
    assert sum(y["charge"] for y in declining) == pytest.approx(2100)


MACRS = {3: [33.33, 44.45, 14.81, 7.41], 10: [10, 18, 14.40, 11.52, 9.22, 7.37, 6.55, 6.55, 6.56, 6.55, 3.28],
         15: [5, 9.5, 8.55, 7.7, 6.93, 6.23, 5.9, 5.9, 5.91, 5.9, 5.91, 5.9, 5.91, 5.9, 5.91, 2.95],
         20: [3.75, 7.219, 6.677, 6.177, 5.713, 5.285, 4.888, 4.522, *[4.462, 4.461] * 6, 2.231]}


@pytest.mark.parametrize("life", MACRS)
def test_every_other_class_of_the_irs_table(life):
    found = [y["charge"] for y in depreciation({"method": "macrs", "basis": 100, "life": life})["years"]]
    assert found == pytest.approx(MACRS[life], abs=0.0151) and sum(found) == pytest.approx(100)


def test_faster_depreciation_is_worth_more():
    """The charges add up to the same; only their time differs, so the order of the NPVs follows."""
    base = {"fixed_capital": 1e6, "operating_years": 10, "annual_revenue": 4e5, "discount_rate": 0.1, "tax_rate": 0.3}
    npv, tax = {}, set()
    for method in ("straight_line", "sum_of_years", "declining_balance"):
        r = after_tax({**base, "depreciation": {"method": method, "life": 10}})
        npv[method] = r["project"]["npv"]["value"]
        tax.add(round(r["project"]["total_tax"]["value"], 4))
        worth = sum(0.3 * y["charge"] / 1.1 ** y["year"] for y in depreciation({"method": method, "basis": 1e6, "life": 10})["years"])
        assert npv[method] == pytest.approx(0.7 * cash_flow({k: v for k, v in base.items() if k != "tax_rate"})["npv"]["value"] - 0.3e6 + worth)
    assert len(tax) == 1 and npv["straight_line"] < npv["declining_balance"] < npv["sum_of_years"]


# ---- tax, loans, prices, places and indices (T896 to T899)


@pytest.mark.parametrize("k", range(6))
def test_loan_and_tax_rebuilt_by_a_second_program(k):
    """One building year, annuity loan, losses carried forward: rebuilt in one loop."""
    rnd = random.Random(100 + k)
    capital, years, revenue, opex, rate, tax, share, interest = rnd.uniform(1e6, 1e7), rnd.randint(5, 12), rnd.uniform(2e6, 5e6), rnd.uniform(5e5, 1.9e6), rnd.uniform(0.05, 0.15), 0.25, rnd.uniform(0.2, 0.8), rnd.uniform(0.03, 0.1)
    term, load = 5, 0.5
    debt = share * capital
    payment = debt * interest / (1 - (1 + interest) ** -term)
    equity, project, balance, lost, lost_project = [debt - capital], [-capital], debt, 0.0, 0.0
    for year in range(1, years + 1):
        operating = (load if year == 1 else 1) * revenue - opex
        cost_of_loan = balance * interest
        paid = payment - cost_of_loan if year <= term else 0.0
        due = []
        for income, carried in ((operating - capital / years, lost_project), (operating - capital / years - cost_of_loan, lost)):
            net = income - carried
            due.append((max(net, 0) * tax, max(-net, 0)))
        (tax_project, lost_project), (tax_equity, lost) = due
        project.append(operating - tax_project)
        equity.append(operating - cost_of_loan - paid - tax_equity)
        balance -= paid
    r = after_tax({"fixed_capital": capital, "operating_years": years, "annual_revenue": revenue, "fixed_opex": opex, "production": [load], "discount_rate": rate, "tax_rate": tax,
                   "depreciation": {"life": years}, "financing": {"debt_share": share, "interest_rate": interest, "term": term}})
    assert [y["project_cash_flow"] for y in r["years"]] == pytest.approx(project) and [y["equity_cash_flow"] for y in r["years"]] == pytest.approx(equity)
    assert r["equity"]["npv"]["value"] == pytest.approx(sum(f / (1 + rate) ** t for t, f in enumerate(equity)), abs=1e-3)


def test_places_in_a_ring():
    """Three moves that end where they began leave the cost as it was."""
    places = [{"country": c, "basis": "2025 installed", "currency": m, "factor": f} for c, m, f in (("US", "USD", 1.0), ("TR", "TRY", 0.8), ("DE", "EUR", 1.1))]
    exchange, amount = {("USD", "TRY"): 40.0, ("TRY", "EUR"): 1 / 44.0, ("EUR", "USD"): 1.1}, 1e6
    for a, b in zip(places, places[1:] + places[:1]):
        r = location({"capital_cost": amount, "origin": a, "target": b, "exchange_rate": exchange[a["currency"], b["currency"]]})
        assert r["capital_cost"] == pytest.approx(amount * b["factor"] / a["factor"] * exchange[a["currency"], b["currency"]])
        amount = r["capital_cost"]
    assert amount == pytest.approx(1e6)


def test_index_in_two_steps_or_one():
    series = Series([{"date": "2010", "value": 550.8}, {"date": "2015", "value": 556.8}, {"date": "2020", "value": 596.2}], "example")
    step = lambda a, b: series.at(b)[0] / series.at(a)[0]  # noqa: E731
    assert step("2010", "2015") * step("2015", "2020") == pytest.approx(step("2010", "2020"))
    assert step("2015", "2010") == pytest.approx(1 / step("2010", "2015"))
    assert series.at("2012")[0] == pytest.approx(550.8 + 0.4 * 6.0, abs=0.01)


# ---- lowest price, break-even, scenarios (T900 to T902)


@pytest.mark.parametrize("k", range(6))
def test_lowest_price_brings_the_wanted_return(k):
    p = random_plant(k)
    p.pop("annual_revenue"), p.pop("discount_rate")
    answer = minimum_price({**p, "quantity": 5e7, "target_rate": 0.12, "byproduct_revenue": 1e6})
    revenue = answer["price"]["value"] * 5e7 + 1e6
    check = profitability({**p, "annual_revenue": revenue, "discount_rate": 0.12})
    assert answer["annual_revenue"]["value"] == pytest.approx(revenue) and check["npv"]["value"] == pytest.approx(0, abs=1e-3)
    assert check["irr"]["value"] == pytest.approx(0.12, abs=1e-9)
    at_price = break_even({**p, "quantity": 5e7, "price": answer["price"]["value"], "byproduct_revenue": 1e6, "discount_rate": 0.12})
    assert at_price["project"]["price"]["value"] == pytest.approx(answer["price"]["value"]) and at_price["project"]["production_factor"]["value"] == pytest.approx(1)


def test_break_even_load_seen_from_below_and_above():
    p = {"fixed_capital": 1e7, "operating_years": 10, "variable_opex": 2e6, "fixed_opex": 1e6, "discount_rate": 0.1}
    load = break_even({**p, "quantity": 1e6, "price": 6.0})["project"]["production_factor"]["value"]
    signs = [cash_flow({**p, "annual_revenue": 6e6, "production": [load * s] * 10})["npv"]["value"] for s in (0.99, 1, 1.01)]
    assert signs[0] < 0 < signs[2] and signs[1] == pytest.approx(0, abs=1e-3)


def test_scenarios_are_the_single_calculations():
    plants = {f"plant {k}": {**random_plant(k), "discount_rate": 0.1} for k in range(4)}
    answer = compare({"discount_rate": 0.1, "scenarios": [{"name": n, "request": p} for n, p in plants.items()]})
    alone = {n: profitability(p)["npv"]["value"] for n, p in plants.items()}
    assert {s["name"]: s["metrics"]["npv"]["value"] for s in answer["scenarios"]} == pytest.approx(alone)
    assert answer["rankings"]["npv"] == sorted(alone, key=alone.get, reverse=True)


# ---- open price tables, installation, uncertainty (T904 to T910)


def test_unknown_names_and_sizes_are_named():
    for request, code in (({"equipment": "warp_drive"}, "invalid_option"), ({"equipment": "vertical_vessel"}, "missing_spec"), ({"equipment": "vertical_vessel", "size_m3": 1e4}, "out_of_range"),
                          ({"equipment": "vertical_vessel", "size_m3": 5, "size_kg": 2}, "invalid_option"), ({"equipment": "vertical_vessel", "size_m3": 5, "count": 1.5}, "out_of_range")):
        answer = calculate("equipment_price", {}, request)
        assert not answer["ok"] and answer["issues"][0].code == code, request


def test_shares_of_piping_and_instruments():
    """Piping and instruments of tables 2 to 5: the rows of the installation table, and part of the whole."""
    cold, a = price("vertical_vessel", size_m3=5, process="gas")
    hot, b = price("vertical_vessel", size_m3=5, process="gas", temperature=600, design_pressure=101325 + 150 * 6894.757)
    for values, answer in ((cold, a), (hot, b)):
        rows_ = {r[0]: r for r in answer["tables"]["installation"]["rows"]}
        assert values["piping_cost"] == pytest.approx(rows_["piping"][3]) and values["instrument_cost"] == pytest.approx(rows_["instruments"][3])
        assert values["factored_installed_cost"] == pytest.approx(values["purchase_cost"] + sum(r[3] for r in rows_.values()))
        assert values["piping_cost"] + values["instrument_cost"] < values["factored_installed_cost"] - values["purchase_cost"]


def test_records_name_their_source_and_currency():
    for record in cost_correlations({})["records"]:
        assert record["currency"] == "USD" and record["source"]["url"].startswith("https://") and record["unit"] in {"m", "m2", "m3/s"}


def test_uncertainty_against_random_sampling():
    values, _ = risk(CASE, samples=5000)
    rng = np.random.default_rng(1)
    annuity = (1 - 1.1**-10) / 0.1
    draw = {n: rng.triangular(a, b, c, 400000) for n, _, a, b, c in CASE}
    npv = annuity * (draw["S"] - draw["O"]) - draw["A"] - draw["B"]
    assert values["npv_p10"] == pytest.approx(np.quantile(npv, 0.1), abs=2.0) and values["npv_p90"] == pytest.approx(np.quantile(npv, 0.9), abs=2.0)
    assert values["loss_chance"] == pytest.approx(np.mean(npv < 0), abs=0.01)
