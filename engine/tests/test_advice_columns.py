"""Rules for columns (T1426, D910)."""

import json

import pytest

pytest.importorskip("thermo")

from test_evidence_ranges import ROOT

from opd_engine.advice.columns import _inverse, _rigorous, gilliland
from opd_engine.advice.find import Plant
from opd_engine.runtime import advise, simulate, try_advice

LIGHT = {"benzene": "propane", "toluene": "n-butane", "71-43-2": "74-98-6", "108-88-3": "106-97-8"}


def column(kind="rigorous-column", gases=False, feed=None, **specs):
    text = (ROOT / "examples" / f"benzene-toluene-{kind}.opd.json").read_text(encoding="utf-8")
    for old, new in LIGHT.items() if gases else ():
        text = text.replace(f'"{old}"', f'"{new}"')
    doc = json.loads(text)
    given = next(u for u in doc["units"] if u["id"] == "T-1")["specs"]
    for name, value in specs.items():
        given[name] = {"value": value, "unit": "Pa" if name == "pressure" else "1"}
    for s in doc["streams"]:
        if feed and "state" in s:
            s["state"] |= {"temperature": {"value": feed, "unit": "K"}, "pressure": {"value": specs["pressure"], "unit": "Pa"}}
    solved = simulate(doc)
    assert solved["converged"], solved["issues"]
    return solved["document"]


def advice(doc, rule):
    return next((a for a in advise(doc)["advice"] if a["rule"] == rule), None)


def products(doc):
    state = doc["results"]["streams"]
    ends = {s["from"]["port"]: s["id"] for s in doc["streams"] if s["from"]["unit"] == "T-1"}
    return [(state[ends[p]]["molar_flow"]["value"], state[ends[p]]["mole_fractions"]) for p in ("distillate", "bottoms")]


def same_products(before, after):
    """Purity and recovery of both products, to four figures."""
    for (flow, x), (other, y) in zip(products(before), products(after)):
        assert other == pytest.approx(flow, rel=1e-4)
        for c in x:
            assert y[c] == pytest.approx(x[c], abs=1e-4)


def test_gilliland_goes_back_and_forth():
    for x in (0.01, 0.1, 0.4, 0.8):
        assert _inverse(gilliland(x)) == pytest.approx(x, rel=1e-6)


def test_the_minimum_reflux_is_near_the_lowest_that_works():
    """The estimate against the engine itself: far more stages, and the reflux that then gives the same product."""
    doc = column()
    _, found = next(iter(_rigorous(Plant(doc))))
    purity = products(doc)[0][1]["benzene"]
    many = {"number_of_stages": 45, "feed_stage": 23}
    assert products(column(**many, reflux_ratio=0.8 * found["minimum_reflux_ratio"]))[0][1]["benzene"] < purity
    assert products(column(**many, reflux_ratio=1.15 * found["minimum_reflux_ratio"]))[0][1]["benzene"] > purity


def test_more_stages_give_the_same_products_with_less_heat():
    doc = column(number_of_stages=15, feed_stage=8, reflux_ratio=5.0)
    found = advice(doc, "few_stages")
    answer = try_advice(doc, {"change": found["change"]})
    assert answer["outcome"] == "better"
    same_products(doc, answer["document"])
    results = answer["document"]["results"]["units"]["T-1"]
    assert results["reflux_ratio"]["value"] < 3 and next(u for u in answer["document"]["units"] if u["id"] == "T-1")["specs"]["number_of_stages"]["value"] > 15
    # A first number: within a fifth of what is solved.
    assert answer["figures"]["heating"]["difference"] == pytest.approx(found["estimate"]["heating"]["value"], rel=0.2)


@pytest.mark.parametrize("stage", [4, 17])
def test_a_feed_at_the_wrong_stage_is_moved(stage):
    doc = column(feed_stage=stage, reflux_ratio=3.5)
    found = advice(doc, "feed_stage")
    assert found["values"]["proposed_stage"]["value"] == 11 and found["estimate"] == {}
    answer = try_advice(doc, {"change": found["change"]})
    assert answer["outcome"] == "better" and answer["figures"]["heating"]["difference"] < 0
    same_products(doc, answer["document"])


def test_a_sound_column_is_left_alone():
    doc = column(pressure=101325.0)
    assert not [a for a in advise(doc)["advice"] if a["rule"] in ("few_stages", "feed_stage", "high_pressure", "cold_condenser")]


def test_cooling_water_instead_of_refrigeration():
    doc = column("column", gases=True, feed=290.0, pressure=8e5)
    found = advice(doc, "cold_condenser")
    answer = try_advice(doc, {"change": found["change"]})
    T = next(s["id"] for s in doc["streams"] if s["from"] == {"unit": "T-1", "port": "distillate"})
    assert answer["document"]["results"]["streams"][T]["temperature"]["value"] == pytest.approx(328.15, abs=0.2)
    same_products(doc, answer["document"])
    from opd_engine.utilities import utilities
    used = [next(row["utility"] for row in utilities(d, {})["loads"] if row["id"] == "T-1/condenser_duty") for d in (doc, answer["document"])]
    assert used == ["refrigeration", "cooling_water"] or used == ["refrigerated_water", "cooling_water"]
    assert answer["figures"]["running_cost"]["difference"] < 0 and answer["figures"]["heating"]["difference"] > 0


def test_a_product_that_the_new_pressure_cannot_give_is_the_answer():
    doc = column(gases=True, feed=290.0, pressure=8e5, reflux_ratio=2.5)  # 99.8 % at 8 bar, out of reach at 19 bar with these stages
    answer = try_advice(doc, {"change": advice(doc, "cold_condenser")["change"]})
    assert answer["outcome"] == "not_solved" and answer["issues"][0]["code"] == "column_target_unreachable"


def test_a_lower_pressure_keeps_the_products():
    doc = column(pressure=4e5)
    found = advice(doc, "high_pressure")
    answer = try_advice(doc, {"change": found["change"]})
    same_products(doc, answer["document"])
    new = next(u for u in answer["document"]["units"] if u["id"] == "T-1")["specs"]["pressure"]["value"]
    assert new == pytest.approx(101325, rel=1e-3)  # the top would be colder still, but not below the atmosphere
    assert answer["figures"]["heating"]["difference"] < 0 and answer["outcome"] == "better"


def test_columns_that_the_equations_do_not_describe_are_left_out():
    doc = simulate(json.loads((ROOT / "examples" / "ethanol-extractive-distillation.opd.json").read_text(encoding="utf-8")))["document"]
    assert not [a for a in advise(doc)["advice"] if a["rule"] in ("few_stages", "feed_stage", "cold_condenser", "high_pressure")]
