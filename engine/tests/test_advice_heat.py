"""Rules for heat recovery (T1425, D909)."""

import copy
import json

import pytest

pytest.importorskip("thermo")

from test_evidence_ranges import ROOT

from opd_engine.advice.check import CHECKS, ChangeError
from opd_engine.exchanger_network import synthesise
from opd_engine.runtime import advise, simulate, try_advice, validate


def example(name):
    return json.loads((ROOT / "examples" / f"{name}.opd.json").read_text(encoding="utf-8"))


def unit(doc, uid):
    return next(u for u in doc["units"] if u["id"] == uid)


def speaking(doc, rule):
    return [a for a in advise(doc)["advice"] if a["rule"] == rule]


@pytest.fixture(scope="module")
def loop():
    """Hot reactor effluent is cooled with water while the feed is heated with fuel."""
    return simulate(example("hda-recycle-loop"))["document"]


@pytest.fixture(scope="module")
def tried(loop):
    advice, = speaking(loop, "cooler_and_heater")
    return advice, try_advice(loop, {"change": advice["change"]})


def test_the_pinch_figures_are_those_of_the_network_tool(loop, tried):
    advice, _ = tried
    targets = synthesise({**loop, "approach": 10.0})["targets"]
    values = {k: v["value"] for k, v in advice["values"].items()}
    assert values["least_heating"] == pytest.approx(targets["heating"], abs=1e-3)
    assert values["heating"] == pytest.approx(loop["results"]["units"]["H-1"]["duty"]["value"])
    assert values["avoidable_share"] == pytest.approx(1 - targets["heating"] / values["heating"])


def test_the_solved_copy_confirms_the_saving(loop, tried):
    advice, answer = tried
    assert advice["units"] == ["H-2", "H-1"]
    old, new = loop["results"], answer["document"]["results"]
    added, = answer["added"]
    Q = added["duty"]["value"]
    # What the exchanger moves is missing at the heater and at the cooler; reactor and separation stay as they were.
    for uid, sign in (("H-1", 1), ("H-2", -1)):
        assert old["units"][uid]["duty"]["value"] - new["units"].get(uid, {}).get("duty", {"value": 0})["value"] == pytest.approx(sign * Q, rel=1e-3)
    assert new["units"]["F-1"]["duty"]["value"] == pytest.approx(old["units"]["F-1"]["duty"]["value"], rel=1e-3)
    assert answer["figures"]["heating"]["difference"] == pytest.approx(-Q, rel=1e-3)
    assert added["minimum_approach"]["value"] >= 9.9
    assert added["size"]["value"] == pytest.approx(new["units"]["HR-1"]["ua"]["value"] / 500) and added["cost"]["value"] > 0
    assert answer["outcome"] == "better" and all(p["kept"] for p in answer["products"])
    assert not [i for i in validate({k: v for k, v in answer["document"].items() if k != "results"}) if i["severity"] == "error"]


def test_the_advice_is_silent_once_it_is_followed(tried):
    assert speaking(tried[1]["document"], "cooler_and_heater") == []


def test_a_heater_with_a_given_duty_gets_no_advice(loop):
    doc = copy.deepcopy(loop)
    unit(doc, "H-1")["specs"] = {"duty": loop["results"]["units"]["H-1"]["duty"]}
    assert speaking(doc, "cooler_and_heater") == []


def column(feed=298.15):
    doc = example("benzene-toluene-column")
    next(s for s in doc["streams"] if s.get("state"))["state"]["temperature"] = {"value": feed, "unit": "K"}
    return simulate(doc)["document"]


def test_a_hot_product_preheats_the_feed_as_far_as_the_temperatures_allow():
    doc = column()
    advice, = speaking(doc, "hot_product")
    answer = try_advice(doc, {"change": advice["change"]})
    added, = answer["added"]
    # The heat capacity of the hot liquid is taken as constant for the estimate, which is too much here; the solved duty keeps the approach.
    assert added["duty"]["value"] <= advice["values"]["recoverable_duty"]["value"]
    assert added["duty"]["value"] == pytest.approx(advice["values"]["recoverable_duty"]["value"], rel=0.2)
    assert 9.9 <= added["minimum_approach"]["value"] <= 11.5
    f = answer["figures"]
    assert f["heating"]["difference"] == pytest.approx(-added["duty"]["value"], rel=1e-3) and f["cooling"]["difference"] == pytest.approx(0, abs=1)
    assert answer["outcome"] == "better" and answer["payback"] == pytest.approx(f["capital"]["difference"] / -f["running_cost"]["difference"])


def test_products_that_are_too_cold_are_left_alone():
    doc = column()
    for s in doc["streams"]:
        if s["to"]["unit"].startswith("PROD"):  # as if both products were cooled to 5 K above the feed
            doc["results"]["streams"][s["id"]]["temperature"]["value"] = 303.15
    assert speaking(doc, "hot_product") == []


def test_streams_that_cannot_exchange_heat_are_refused(loop):
    # The cold feed on the hot side and the hot effluent on the cold side.
    change = [{"op": "exchange", "hot": "S3", "cold": "S5", "duty": {"value": 1e5, "unit": "W"}, "approach": {"value": 10.0, "unit": "K"}}]
    with pytest.raises(ChangeError):
        CHECKS["solve_copy"](loop, change)
    answer = try_advice(loop, {"change": change})
    assert not answer["ok"] and answer["issues"][0]["code"] == "advice_change"
