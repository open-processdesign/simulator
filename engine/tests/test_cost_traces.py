"""Steps of costs, utilities and economics (T1407): the numbers of the calculation, never a second one."""

import copy
import json
import math
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from test_costing import solved

from opd_engine.runtime import cash_flow, costing, simulate, utilities

ROOT = Path(__file__).parents[2]
PROJECT = {"fixed_capital": 1e6, "annual_revenue": 6e5, "variable_opex": 1e5, "fixed_opex": 5e4, "operating_years": 6, "discount_rate": 0.1,
           "construction": [0.4, 0.6], "production": [0.5], "working_capital": 5e4, "land": 2e4, "salvage_value": 3e4}


def steps(trace):
    return {s["key"]: {k: v["value"] for k, v in s.get("values", {}).items()} for s in trace["steps"]}


def column(step, name):
    k = [c["name"] for c in step["table"]["columns"]].index(name)
    return [row["values"][k] for row in step["table"]["rows"]]


@pytest.fixture(scope="module")
def plant():
    doc = json.loads((ROOT / "examples/benzene-toluene-rigorous-column.opd.json").read_text("utf-8"))
    result = simulate(doc)
    assert result["converged"], result["issues"]
    return result["document"]


def test_every_row_of_a_solved_flowsheet_has_its_steps(plant):
    answer = costing(plant, {"cepci": 800})
    assert {f"{r['unit']}/{r['equipment']}" for r in answer["equipment"]} | {"total"} == set(answer["traces"])
    for row in answer["equipment"]:
        found = steps(answer["traces"][f"{row['unit']}/{row['equipment']}"])
        assert found["cost.purchase"]["purchase_cost"] == row["purchase_cost"]["value"]
        assert found["cost.bare_module"]["bare_module_cost"] == row["bare_module_cost"]["value"]
    total = answer["traces"]["total"]
    for name in ("purchase_cost", "bare_module_cost", "base_module_cost"):
        assert math.fsum(column(total["steps"][0], name)) == total["steps"][0]["values"][name]["value"]
    for name in ("purchase_cost", "bare_module_cost"):
        assert total["steps"][0]["values"][name] == answer["totals"][name]
    assert steps(total)["cost.grassroots"]["grassroots_cost"] == answer["totals"]["grassroots_cost"]["value"]


def test_the_steps_of_a_price_can_be_followed_by_hand():
    # 5 m² is below the curve, 30 bar above the start of the pressure factor.
    trace = costing(solved("heat_exchanger", {"area": 5.0}, pressure=30e5), {"cepci": 794, "materials": {"U": "SS"}})["traces"]["U/fixed_tube_sheet"]
    s = steps(trace)
    c = s["cost.base_curve"]
    curve = 10 ** (c["K1"] + c["K2"] * math.log10(c["capacity_on_curve"]) + c["K3"] * math.log10(c["capacity_on_curve"]) ** 2)
    assert c["capacity_on_curve"] == 10 and c["curve_cost"] == pytest.approx(curve, rel=1e-12)
    assert s["cost.six_tenths"]["base_cost"] == pytest.approx(curve * 0.5 ** 0.6, rel=1e-12)
    p = s["cost.pressure_curve"]
    x = math.log10(p["gauge_pressure_bar"])
    assert p["pressure_factor"] == pytest.approx(10 ** (p["C1"] + p["C2"] * x + p["C3"] * x * x), rel=1e-12)
    b = s["cost.bare_module"]
    assert b["material_factor"] == 2.7
    assert b["bare_module_cost"] == pytest.approx(2 * curve * 0.5 ** 0.6 * (b["B1"] + b["B2"] * 2.7 * p["pressure_factor"]), rel=1e-12)


@pytest.mark.parametrize(("unit", "results", "specs", "key"), [
    ("heat_exchanger", {"area": 2500.0}, {}, "cost.parallel_items"),
    ("heat_exchanger", {"ua": 5e4}, {}, "cost.area_from_ua"),
    ("flash", {"vessel_diameter": 2.0, "vessel_height": 6.0}, {}, "cost.vessel_volume"),
    ("cstr", {}, {"volume": {"value": 10.0, "unit": "m3"}}, "cost.reactor_vessel"),
    ("fired_heater", {"duty": 5e6}, {}, "cost.size_from_result"),
    ("crusher", {"power": 3e5}, {}, "cost.open_total"),
    ("distillation_column", {"column_diameter": 2.0, "column_active_height": 10.0}, {}, "cost.packing_volume"),
    ("distillation_column", {"column_diameter": 2.0, "column_active_height": 10.0, "column_actual_trays": 18.0}, {}, "cost.tray_area"),
])
def test_each_way_to_a_size_has_a_step(unit, results, specs, key):
    answer = costing(solved(unit, results, specs), {})
    assert any(key in steps(t) for t in answer["traces"].values()), (key, answer["issues"])


def test_vacuum_and_open_prices():
    vacuum = costing(solved("flash", {"vessel_diameter": 2.0, "vessel_height": 6.0}, pressure=2e4), {})["traces"]["U/vertical_vessel"]
    assert steps(vacuum)["cost.vessel_vacuum"]["pressure_factor"] == 1.25
    answer = costing(solved("bag_filter", {"filter_area": 20.0}), {"materials": {"U": "SS"}})
    row, found = answer["equipment"][0], steps(answer["traces"]["U/fabric_filter"])["cost.open_total"]
    assert found["purchase_cost"] == row["purchase_cost"]["value"] and found["bare_module_cost"] == row["bare_module_cost"]["value"]


def test_a_changed_input_changes_the_step(plant):
    a, b = (costing(plant, {"heat_transfer_coefficient": u})["traces"] for u in (500, 1000))
    name = next(k for k in a if k.endswith("/kettle_reboiler"))
    a, b = (steps(t[name])["cost.utility_exchanger"] for t in (a, b))
    assert b["capacity"] == pytest.approx(a["capacity"] / 2) and b["utility_lmtd"] == a["utility_lmtd"]
    a, b = (utilities(plant, {"operating_time": t}) for t in (1e7, 2e7))
    for load in a["loads"]:
        a_, b_ = (steps(r["traces"][load["id"]])["utility.annual_cost"] for r in (a, b))
        assert b_["annual_cost"] == pytest.approx(2 * a_["annual_cost"])


def test_utilities_add_up_and_name_only_sources_that_were_used(plant):
    answer = utilities(plant, {})
    assert set(answer["traces"]) == {row["id"] for row in answer["loads"]} | {"total"}
    for row in answer["loads"]:
        s = steps(answer["traces"][row["id"]])
        assert s["utility.annual_cost"]["annual_cost"] == row["annual_cost"]["value"]
        assert s["utility.annual_co2"]["annual_co2"] == row["annual_co2"]["value"]
    total = answer["traces"]["total"]["steps"][0]
    assert math.fsum(column(total, "annual_cost")) == answer["totals"]["annual_cost"]["value"]
    # The cheapest that fits stands first; a price of the user's own has no source.
    heating = next(r for r in answer["loads"] if r["kind"] == "heating")
    table = answer["traces"][heating["id"]]["steps"][0]["table"]
    assert table["rows"][0]["label"] == heating["utility"]
    own = utilities(plant, {"utilities": {heating["utility"]: {"price": 1e-9, "co2": 0.0}}})["traces"][heating["id"]]
    assert own["references"] == ["iapws_if97"]
    assert set(answer["traces"][heating["id"]]["references"]) == {"wvu_utilities", "ipcc_2006", "iapws_if97"}


def test_power_and_a_chosen_utility():
    pump = utilities(solved("pump", {"power": 9500.0}), {})["traces"]["U/power"]
    assert steps(pump)["utility.motor"]["consumption"] == pytest.approx(1e4) and pump["references"] == ["wvu_utilities", "ember_2025"]
    turbine = utilities(solved("expander", {"power": 1000.0}), {})["traces"]["U/power"]
    assert steps(turbine)["utility.generator"]["consumption"] == pytest.approx(-950)
    chosen = utilities(solved("heater", {"duty": 1e6}, T_out=420.0), {"assignments": {"U/duty": "hp_steam"}})["traces"]["U/duty"]
    assert [r["label"] for r in chosen["steps"][0]["table"]["rows"]] == ["hp_steam"] and chosen["steps"][0]["key"] == "utility.chosen"


def test_present_value_adds_up_and_follows_the_rate():
    answer = cash_flow(PROJECT)
    yearly, discounting = answer["traces"]["npv"]["steps"]
    assert column(yearly, "net_cash_flow") == [y["net_cash_flow"] for y in answer["years"]]
    assert discounting["values"]["npv"]["value"] == answer["npv"]["value"] == pytest.approx(math.fsum(column(discounting, "discounted_cash_flow")), rel=1e-12)
    parts = [row["values"] for row in yearly["table"]["rows"]]
    assert all(math.fsum(p[:-1]) == pytest.approx(p[-1]) for p in parts)
    other = cash_flow({**PROJECT, "discount_rate": 0.2})["traces"]["npv"]["steps"][1]
    assert other["values"]["discount_rate"]["value"] == 0.2 and other["values"]["npv"]["value"] < answer["npv"]["value"]


def test_return_and_payback():
    answer = cash_flow(PROJECT)
    r = steps(answer["traces"]["roi"])["economics.roi"]
    assert r["roi"] == answer["measures"]["roi"]["value"] == pytest.approx(
        (r["operating_cash_flow"] - r["fixed_capital"] + r["salvage"]) / r["operating_years"] / r["investment"])
    for name in ("payback", "discounted_payback"):
        step = answer["traces"][name]["steps"][0]
        covered = column(step, "covered")
        invested = step["values"]["fixed_capital" if name == "payback" else "discounted_capital"]["value"]
        years = step["values"][name]["value"]
        assert years == answer["measures"][name]["value"]
        assert covered[-2] < invested <= covered[-1] and len(covered) == math.ceil(years)
    never = cash_flow({**PROJECT, "annual_revenue": 1e5})
    assert never["measures"]["payback"]["value"] is None and "payback" not in never["traces"]


def test_after_tax_values_add_up():
    taxes = {"tax_rate": 0.25, "depreciation": {"life": 5}, "financing": {"debt_share": 0.5, "interest_rate": 0.08, "term": 4}, "equity_discount_rate": 0.15}
    answer = cash_flow({**PROJECT, "taxes": taxes})
    for view, rate in (("project", 0.1), ("equity", 0.15)):
        tax, discounting = answer["traces"][f"{view}_npv"]["steps"]
        assert discounting["values"]["npv"]["value"] == answer["after_tax"][view]["npv"]["value"] == pytest.approx(math.fsum(column(discounting, "discounted_cash_flow")))
        assert discounting["values"]["discount_rate"]["value"] == rate
        assert math.fsum(column(tax, f"{view}_tax")) == pytest.approx(answer["after_tax"][view]["total_tax"]["value"])


def test_a_refused_request_has_no_steps(plant):
    assert costing({**copy.deepcopy(plant), "results": {}}, {})["traces"] == {}
    assert utilities({**plant, "results": {}}, {})["traces"] == {}
    assert not cash_flow({**PROJECT, "discount_rate": -2})["ok"]


def test_a_price_curve_brings_the_range_of_its_source(plant):
    answer = costing(plant, {})
    curves = [s for trace in answer["traces"].values() for s in trace["steps"] if s["key"] in ("cost.base_curve", "cost.open_curve")]
    assert curves
    for s in curves:
        low, high = s["limits"]["capacity_on_curve"]
        assert low <= s["values"]["capacity_on_curve"]["value"] <= high  # a size outside is split or scaled in a step of its own
