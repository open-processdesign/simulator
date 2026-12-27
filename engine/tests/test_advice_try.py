"""Trying a change on a copy (T1424, D908)."""

import copy
import json

import pytest

pytest.importorskip("thermo")

from test_evidence_ranges import ROOT

from opd_engine import costing, hydraulics, utilities
from opd_engine.advice.compare import compare, products
from opd_engine.runtime import simulate, try_advice, try_advice_json, validate


def example(name):
    return json.loads((ROOT / "examples" / f"{name}.opd.json").read_text(encoding="utf-8"))


def spec(unit, **values):
    return [{"op": "spec", "unit": unit, "name": k, "value": {"value": v, "unit": u}} for k, (v, u) in values.items()]


@pytest.fixture(scope="module")
def column():
    return simulate(example("benzene-toluene-rigorous-column"))["document"]


def test_the_figures_are_those_of_the_two_solutions(column):
    before = json.dumps(column)
    answer = try_advice(column, {"change": spec("T-1", reflux_ratio=(4.0, "1"))})
    assert json.dumps(column) == before, "the original must stay as it is"
    old, new = column, answer["document"]
    f = answer["figures"]
    for side, doc in (("before", old), ("after", new)):
        units = doc["results"]["units"]
        assert f["heating"][side] == pytest.approx(units["T-1"]["reboiler_duty"]["value"] + units["H-1"]["duty"]["value"], rel=1e-9)
        plan = utilities.utilities(doc, {})
        assert f["running_cost"][side] == pytest.approx(plan["totals"]["annual_cost"]["value"]) and f["co2"][side] == pytest.approx(plan["totals"]["annual_co2"]["value"])
        # The column without internals gets the size of its own rating.
        size = hydraulics.hydraulics(doc, {"unit": "T-1"})["values"]
        with_size = copy.deepcopy(doc)
        with_size["results"]["units"]["T-1"] |= {"column_diameter": size["diameter"], "column_active_height": size["height"], "column_actual_trays": size["actual_trays"]}
        assert f["capital"][side] == pytest.approx(costing.costing(with_size, {})["totals"]["total_module_cost"]["value"])
        charge = 0.1 / (1 - 1.1**-10)
        assert f["annual_cost"][side] == pytest.approx(f["running_cost"][side] + charge * f["capital"][side])
    assert answer["economics"] == {"discount_rate": 0.1, "operating_years": 10.0, "assumed": True}
    assert (answer["outcome"], answer["payback"]) == ("no_gain", None)  # purer, but dearer in both


def test_a_lost_product_is_the_answer(column):
    answer = try_advice(column, {"change": spec("T-1", reflux_ratio=(2.0, "1"))})
    assert answer["outcome"] == "product_lost" and answer["figures"]["annual_cost"]["difference"] < 0
    assert [r["kept"] for r in answer["products"]] == [False, False]
    assert answer["document"], "the copy can still be opened"


def test_a_copy_that_does_not_solve_is_the_answer(column):
    answer = try_advice(column, {"change": spec("T-1", distillate_rate=(400.0, "mol/s"))})
    assert answer["ok"] and answer["outcome"] == "not_solved" and answer["issues"] and answer["document"] is None


def test_the_copy_is_a_flowsheet_that_can_be_edited(column):
    answer = json.loads(try_advice_json(json.dumps(column), json.dumps({"change": spec("T-1", reflux_ratio=(3.0, "1"))})))
    new = {k: v for k, v in answer["document"].items() if k != "results"}
    assert not [i for i in validate(new) if i["severity"] == "error"]
    expected = {k: v for k, v in copy.deepcopy(column).items() if k != "results"}
    next(u for u in expected["units"] if u["id"] == "T-1")["specs"]["reflux_ratio"] = {"value": 3.0, "unit": "1"}
    assert new == expected


def test_economics_of_the_document_are_used():
    doc = example("benzene-toluene-rigorous-column")
    doc["economics"] = {"discount_rate": 0.05, "operating_years": 20}
    solved = simulate(doc)["document"]
    answer = compare(solved, solved)
    assert answer["economics"] == {"discount_rate": 0.05, "operating_years": 20, "assumed": False}
    f = answer["figures"]
    assert f["annual_cost"]["after"] == pytest.approx(f["running_cost"]["after"] + f["capital"]["after"] * 0.05 / (1 - 1.05**-20))
    assert answer["outcome"] == "no_gain" and all(x["difference"] == 0 for x in f.values())


def test_what_has_no_price_is_said_and_not_counted_as_zero():
    doc = example("benzene-toluene-column")  # a shortcut column has no diameter
    next(u for u in doc["units"] if u["id"] == "T-1")["specs"]["reflux_ratio_factor"]["value"] = 2.0
    solved = simulate(doc)["document"]
    answer = try_advice(solved, {"change": spec("T-1", reflux_ratio_factor=(1.25, "1"))})
    assert answer["outcome"] == "running_cost_lower" and answer["missing"]["equipment"] == ["T-1"]
    assert answer["figures"]["capital"]["difference"] is None and answer["figures"]["annual_cost"]["difference"] is None and answer["payback"] is None
    # The same gap on both sides does not matter while the change does not reach the unit.
    far = try_advice(solved, {"change": spec("H-1", pressure_drop=(0.0, "Pa"))})
    assert far["missing"]["equipment"] == [] and far["figures"]["capital"]["difference"] is not None


def test_products_are_held_to_flow_and_impurity(column):
    for flow, impurity, kept in ((1.0, 1.0, True), (0.9995, 1.005, True), (0.998, 1.0, False), (1.0, 1.02, False)):
        other = copy.deepcopy(column)
        state = other["results"]["streams"][next(s["id"] for s in column["streams"] if s["to"]["unit"] == "PROD-1")]
        x = state["mole_fractions"]["benzene"]
        new = 1 - (1 - x) * impurity
        state["mole_fractions"] = {"benzene": new, "toluene": 1 - new}
        state["molar_flow"] = {"value": state["molar_flow"]["value"] * x / new * flow, "unit": "mol/s"}
        assert next(r for r in products(column, other) if r["product"] == "PROD-1")["kept"] is kept


def test_an_outdated_change_and_an_unsolved_flowsheet_are_refused(column):
    answer = try_advice(column, {"change": spec("T-9", reflux_ratio=(3.0, "1"))})
    assert not answer["ok"] and answer["issues"][0]["code"] == "advice_change"
    assert try_advice(example("flash-drum"), {"change": []})["issues"][0]["code"] == "advice_need_results"
