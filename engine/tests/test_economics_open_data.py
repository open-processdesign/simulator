"""Open equipment prices, operating cost scenarios, economic uncertainty and the economic optimum (T502-T509)."""

import copy
import json
import math

import pytest

pytest.importorskip("thermo")

from opd_engine.calc import run
from opd_engine.calc.equipment_price import HIGH, LOW, PSI, base_costs
from opd_engine.calc.operating_cost import capital_recovery
from opd_engine.data.netl_costs import BULK_FACTORS, COLUMNS, CURVES, SI
from opd_engine.economics import profitability
from opd_engine.runtime import cost_correlations_json, costing, simulate

FT2 = 0.3048**2


def price(equipment, **request):
    answer = run("equipment_price", {}, {"equipment": equipment, **request})
    assert answer["ok"], answer["issues"]
    return {k: v["value"] for k, v in answer["values"].items()}, answer


def test_worked_example_of_the_report():
    """Appendix A: 5,000 ft² gas-gas exchanger, 62,000 USD bare, 150,245 USD installed by the factors; ICARUS 62,100 and 141,800."""
    values, answer = price("shell_and_tube", size_m2=5000 * FT2, temperature=616.5, design_pressure=101325 + 150 * PSI, process="gas")
    assert values["purchase_cost"] == pytest.approx(62100) and values["installed_cost"] == pytest.approx(141800)
    assert values["factored_installed_cost"] / 62100 * 62000 == pytest.approx(150245, abs=1)
    rows = {r[0]: r for r in answer["tables"]["installation"]["rows"]}
    printed = {"setting": 12400, "foundations": 3720 + 4948, "structural_steel": 4650, "buildings": 3720, "insulation": 3100, "instruments": 7595, "electrical": 5208, "piping": 37200, "painting": 1240, "miscellaneous": 4464}
    assert {k: r[3] / 62100 * 62000 for k, r in rows.items()} == pytest.approx(printed, abs=1)


def test_every_printed_point_comes_back_and_costs_rise_with_size():
    dips = []
    for name, (unit, points, *_) in CURVES.items():
        for row in points:
            for gauge, k in ((LOW, 1), (HIGH, 3)):
                if k < len(row):
                    bare, installed, _ = base_costs(name, row[0] * SI[unit][0], gauge)
                    assert bare == pytest.approx(row[k]) and (row[k + 1] is None or installed == pytest.approx(row[k + 1]))
                    assert row[k + 1] is None or row[k + 1] > row[k]
        dips += [(name, b[0]) for a, b in zip(points, points[1:]) if b[1] < a[1]]
    assert dips == [("spiral_plate_exchanger", 800)]  # printed so
    for name, columns in COLUMNS.items():
        for d, rows in columns.items():
            for n, *costs in rows:
                assert base_costs(name, d * 0.3048, LOW, n)[:2] == pytest.approx(costs[:2])
                assert base_costs(name, d * 0.3048, HIGH, n)[:2] == pytest.approx(costs[2:])
            assert all(b[k] > a[k] for a, b in zip(rows, rows[1:]) for k in (1, 3))
    assert all(len(v) == 4 for v in BULK_FACTORS.values())


def test_pressure_material_index_and_count():
    size = 1000 * SI["gal"][0]
    low, _ = price("vertical_vessel", size_m3=size)
    high, _ = price("vertical_vessel", size_m3=size, design_pressure=101325 + 150 * PSI)
    middle, _ = price("vertical_vessel", size_m3=size, design_pressure=101325 + 82.5 * PSI)
    assert high["pressure_factor"] == pytest.approx(15600 / 13000) and middle["purchase_cost"] == pytest.approx((low["purchase_cost"] + high["purchase_cost"]) / 2)
    alloy, _ = price("vertical_vessel", size_m3=size, material="ss316", index=779.0, count=3)
    assert alloy["purchase_cost"] == pytest.approx(6 * 2.9 * 13000)
    assert alloy["installed_cost"] == pytest.approx(6 * (96000 + 1.9 * 13000))
    too_high = run("equipment_price", {}, {"equipment": "vertical_vessel", "size_m3": size, "design_pressure": 2e6})
    assert too_high["issues"][0].code == "price_pressure"
    assert run("equipment_price", {}, {"equipment": "air_cooler", "size_m2": 50, "material": "ss316"})["issues"][0].code == "price_material"
    outside = run("equipment_price", {}, {"equipment": "air_cooler", "size_m2": 5})
    assert outside["issues"][0].code == "out_of_range"
    _, unprinted = price("furnace", size_W=1e6)
    assert "installed_cost" not in unprinted["values"] and unprinted["issues"][0].code == "price_not_printed"


def test_two_open_sources_stay_within_the_accuracy_of_the_estimate():
    """Turton's equation and the report: exchangers of 20 to 500 m² agree within +50/-30 %; vessels do not (docs/VALIDATION.md)."""
    for area in (20, 50, 100, 200, 300, 500):
        values, _ = price("shell_and_tube", size_m2=area)
        assert 0.7 < values["other_purchase_cost"] / values["purchase_cost"] < 1.5


def test_absorber_of_the_epa_manual():
    answer = json.loads(cost_correlations_json(json.dumps({"equipment": "packed_tower_absorber", "size": 836 * FT2})))
    assert answer["ok"]
    cost = {r["material"]: r["base_cost"] for r in answer["records"]}
    assert cost["frp"] == pytest.approx(96140) and cost["pvc"] == pytest.approx([48070, 86526])


def solids(kind):
    from test_unit_models import EXAMPLES

    found = simulate(EXAMPLES[kind]())
    assert found["converged"], found["issues"]
    return found["document"]


@pytest.mark.parametrize(("kind", "equipment"), [("bag_filter", "fabric_filter"), ("crusher", "gyratory_crusher"), ("ball_mill", "ball_mill"), ("rotary_dryer", "direct_rotary_dryer"),
                                                 ("batch_dryer", "tray_dryer"), ("multi_effect_evaporator", "vertical_tube_evaporator"), ("fired_heater", "fired_heater"), ("trickle_bed_reactor", "vertical_vessel")])
def test_newer_units_are_costed(kind, equipment):
    document = solids(kind)
    answer = costing(document, {"cepci": 389.5})
    row = next(r for r in answer["equipment"] if r["equipment"] == equipment)
    assert answer["complete"] and row["bare_module_cost"]["value"] > row["purchase_cost"]["value"] > 0
    double = costing(document, {"cepci": 779.0})
    assert double["totals"]["grassroots_cost"]["value"] == pytest.approx(2 * answer["totals"]["grassroots_cost"]["value"])


ABSORBER = [("Operators", "labour", "hour", 0.0625 * 15.64), ("Supervision", "labour", "hour", 0.0625 * 15.64 * 0.15), ("Water", "materials", "hour", 7.16 * 0.06 * 0.2),
            ("Caustic", "materials", "hour", 3.06 * 62 * 0.15 / 0.76), ("Waste water", "materials", "hour", 7.16 * 0.06 * 3.8), ("Maintenance", "maintenance", "hour", 0.0625 * 17.21),
            ("Spare parts", "maintenance", "hour", 0.0625 * 17.21), ("Electricity", "utilities", "hour", 36.4 * 0.0461), ("Overhead", "overhead", "labour", 0.6),
            ("Administration", "overhead", "capital", 0.02), ("Tax", "overhead", "capital", 0.01), ("Insurance", "overhead", "capital", 0.01)]


def operating(items=None, **request):
    rows = [dict(zip(("name", "group", "basis", "base"), r)) for r in ABSORBER] if items is None else items
    return run("operating_cost", {}, {"operating_time": 8000 * 3600, "capital": 317550, "interest_rate": 0.1, "recovery_years": 15, "items": rows, **request})


def test_yearly_cost_of_the_epa_absorber():
    """Table 1.6: 352,940 direct and 70,200 indirect, 423,140 USD a year before rounding."""
    answer = operating(sources="Operators: EPA\nTax: EPA")
    values = {k: v["value"] for k, v in answer["values"].items()}
    printed = [7820, 1170, 690, 299560, 13060, 8610, 8610, 13420, 15730, 6350, 3180, 3180]
    assert [r[3] for r in answer["tables"]["yearly"]["rows"][:-1]] == pytest.approx(printed, abs=11)
    assert values["variable_opex"] == pytest.approx(352940, abs=15) and values["capital_recovery"] == pytest.approx(41760, abs=15)
    assert values["total_annual_cost"] == pytest.approx(423140, rel=1e-4)
    assert answer["issues"][0].code == "operating_cost_source" and "Operators" not in answer["issues"][0].params["names"] and "Caustic" in answer["issues"][0].params["names"]


def test_operating_cost_scenarios():
    items = [{"name": "Feed", "group": "materials", "basis": "product", "base": 0.5, "low": 0.4, "high": 0.7}, {"name": "Crew", "group": "labour", "basis": "year", "base": 1e6},
             {"name": "Plant overhead", "group": "overhead", "basis": "labour", "base": 0.5, "high": 0.6}]
    answer = operating(items, production=1.0, low_load=0.5)
    produced = 8000 * 3600
    assert answer["values"]["low_annual_opex"]["value"] == pytest.approx(0.4 * produced / 2 + 1.5e6)
    assert answer["values"]["high_annual_opex"]["value"] == pytest.approx(0.7 * produced + 1.6e6)
    assert answer["values"]["cost_per_product"]["value"] == pytest.approx((0.5 * produced + 1.5e6 + 317550 * capital_recovery(0.1, 15)) / produced)
    assert capital_recovery(0.0, 20) == pytest.approx(0.05) and capital_recovery(0.07, 15) == pytest.approx(0.1098, abs=5e-5)
    assert operating(items)["issues"][0].params["spec"] == "production"
    assert operating([{"name": "a", "group": "labour", "basis": "labour", "base": 1}])["issues"][0].code == "operating_cost_row"
    assert operating(high_load=1.2)["issues"][0].code == "operating_cost_hours"


def risk(items, **request):
    answer = run("economic_risk", {}, {"operating_years": 10, "discount_rate": 0.1, "items": [dict(zip(("name", "role", "low", "base", "high"), r)) for r in items], **request})
    assert answer["ok"], answer["issues"]
    return {k: v["value"] for k, v in answer["values"].items()}, answer


CASE = [("A", "capital", 80.0, 100.0, 150.0), ("B", "capital", 40.0, 50.0, 90.0), ("S", "revenue", 90.0, 100.0, 105.0), ("O", "operating_cost", 60.0, 65.0, 80.0)]


def test_distribution_against_exact_moments():
    """NPV is linear in the amounts, so its mean and variance follow from those of the triangles."""
    values, _ = risk(CASE, samples=5000)
    annuity = (1 - 1.1**-10) / 0.1
    mean = {n: (a + b + c) / 3 for n, _, a, b, c in CASE}
    variance = {n: (a * a + b * b + c * c - a * b - a * c - b * c) / 18 for n, _, a, b, c in CASE}
    assert values["npv_mean"] == pytest.approx(annuity * (mean["S"] - mean["O"]) - mean["A"] - mean["B"], abs=0.05)
    assert values["npv_deviation"] == pytest.approx(math.sqrt(annuity**2 * (variance["S"] + variance["O"]) + variance["A"] + variance["B"]), rel=0.02)
    assert values["base_npv"] == pytest.approx(35 * annuity - 150)


def test_correlated_estimates_widen_the_total():
    """With correlation 1 every quantile of the total is the sum of the quantiles; with 0 errors cancel."""
    def triangle(a, b, c, p):
        return a + math.sqrt(p * (c - a) * (b - a)) if p < (b - a) / (c - a) else c - math.sqrt((1 - p) * (c - a) * (c - b))

    together, _ = risk(CASE, correlation=1.0, samples=5000)
    apart, _ = risk(CASE, correlation=0.0, samples=5000)
    for p, key in ((0.1, "capital_p10"), (0.9, "capital_p90")):
        assert together[key] == pytest.approx(triangle(80, 100, 150, p) + triangle(40, 50, 90, p), rel=2e-3)
    assert apart["capital_p90"] < together["capital_p90"] and apart["capital_p10"] > together["capital_p10"]


def test_base_case_is_the_cash_flow_table():
    values, answer = risk([("Plant", "capital", 1e6, 1e6, 1e6), ("Sales", "revenue", 5e5, 5e5, 5e5), ("Cost", "operating_cost", 3e5, 3e5, 3e5)])
    table = profitability({"fixed_capital": 1e6, "operating_years": 10, "annual_revenue": 5e5, "fixed_opex": 3e5, "discount_rate": 0.1})
    assert values["base_npv"] == pytest.approx(table["npv"]["value"]) and values["npv_p10"] == pytest.approx(table["npv"]["value"])
    assert values["base_irr"] == pytest.approx(table["irr"]["value"], rel=1e-9) and values["base_payback"] == pytest.approx(5.0)
    assert values["loss_chance"] == 0 and "tables" not in answer
    bad = run("economic_risk", {}, {"operating_years": 10, "discount_rate": 0.1, "items": [{"name": "A", "role": "capital", "base": 5, "low": 6}]})
    assert bad["issues"][0].code == "risk_row"


def q(value, unit):
    return {"value": value, "unit": unit}


def preheated(outlet=400.0, study=None, economics=True):
    """A warm effluent preheats a feed before its heater: a larger exchanger saves steam."""
    doc = {"format": "opd-flowsheet", "version": "0.1", "name": "Feed preheat", "components": [{"id": "toluene", "name": "Toluene", "cas": "108-88-3"}], "thermo": {"package": "IDEAL"},
           "units": [{"id": "COLD", "type": "feed"}, {"id": "HOT", "type": "feed"}, {"id": "E", "type": "heat_exchanger", "specs": {"cold_outlet_temperature": q(outlet, "K")}},
                     {"id": "H", "type": "heater", "specs": {"temperature": q(430.0, "K"), "pressure_drop": q(0.0, "Pa")}}, {"id": "P1", "type": "product"}, {"id": "P2", "type": "product"}],
           "streams": [{"id": "S1", "from": {"unit": "COLD", "port": "out"}, "to": {"unit": "E", "port": "cold_in"}, "state": {"temperature": q(300.0, "K"), "pressure": q(1.5e6, "Pa"), "molar_flow": q(5.0, "mol/s"), "mole_fractions": {"toluene": 1.0}}},
                       {"id": "S2", "from": {"unit": "HOT", "port": "out"}, "to": {"unit": "E", "port": "hot_in"}, "state": {"temperature": q(430.0, "K"), "pressure": q(1.5e6, "Pa"), "molar_flow": q(5.0, "mol/s"), "mole_fractions": {"toluene": 1.0}}},
                       {"id": "S3", "from": {"unit": "E", "port": "cold_out"}, "to": {"unit": "H", "port": "in"}}, {"id": "S4", "from": {"unit": "E", "port": "hot_out"}, "to": {"unit": "P1", "port": "in"}},
                       {"id": "S5", "from": {"unit": "H", "port": "out"}, "to": {"unit": "P2", "port": "in"}}]}
    if economics:
        doc["economics"] = {"estimate_cepci": 800.0, "discount_rate": 0.1, "operating_years": 10}
    if study:
        doc["study"] = study
    return doc


COST = {"kind": "plant", "id": "economics", "field": "annualised_cost"}
OUTLET = {"kind": "unit", "id": "E", "field": "cold_outlet_temperature"}


def yearly(outlet):
    from opd_engine.runtime import utilities

    solved = simulate(preheated(outlet))
    assert solved["converged"], solved["issues"]
    document = solved["document"]
    capital = costing(document, {})["totals"]["total_module_cost"]["value"]
    return utilities(document, {})["totals"]["annual_cost"]["value"] + capital * capital_recovery(0.1, 10), document["results"]["units"]["E"]


def optimum(**limits):
    spec = {"goal": "minimize", "objective": COST, "variables": [{"variable": OUTLET, "lower": 340.0, "upper": 425.0}], **limits}
    solved = simulate(preheated(study={"optimize": spec}))
    assert solved["converged"], solved["issues"]
    return solved


def test_size_of_an_exchanger_at_the_economic_optimum():
    """The optimiser finds the outlet temperature that a scan of independently summed costs finds (T509)."""
    scan = {T: yearly(T)[0] for T in range(340, 426, 5)}
    best = min(scan, key=scan.get)
    assert 345 < best < 420  # the optimum is inside, not at a limit
    cost, near = min((yearly(best + d)[0], best + d) for d in (-4, -3, -2, -1, 0, 1, 2, 3, 4))
    unit = optimum()["document"]["results"]
    found = unit["streams"]["S3"]["temperature"]["value"]
    assert found == pytest.approx(near, abs=1.0) and yearly(found)[0] <= cost * (1 + 1e-6)
    size = yearly(found)[1]["ua"]["value"]
    held = optimum(constraints=[{"observe": {"kind": "unit", "id": "E", "field": "ua"}, "upper": 0.6 * size}])["document"]["results"]
    assert held["units"]["E"]["ua"]["value"] == pytest.approx(0.6 * size, rel=0.02)  # the limit on the size binds
    assert yearly(held["streams"]["S3"]["temperature"]["value"])[0] > cost


def test_annualised_cost_needs_rate_and_years():
    study = {"optimize": {"goal": "minimize", "objective": COST, "variables": [{"variable": OUTLET, "lower": 340.0, "upper": 425.0}]}}
    solved = simulate(copy.deepcopy(preheated(study=study, economics=False)))
    assert not solved["converged"] and "discount rate" in json.dumps([i.params if hasattr(i, "params") else i for i in solved["issues"]])
