"""Rules for recycles, balances and data (T1429, D912)."""

import copy
import json

import pytest

pytest.importorskip("thermo")

from test_evidence_ranges import ROOT

from opd_engine.advice.loops import loop_of
from opd_engine.diagnostics import diagnose
from opd_engine.runtime import advise, simulate, try_advice


def loop(purge=None):
    doc = json.loads((ROOT / "examples" / "hda-recycle-loop.opd.json").read_text(encoding="utf-8"))
    if purge:
        next(u for u in doc["units"] if u["id"] == "SP-1")["specs"]["split_out1"]["value"] = purge
    return simulate(doc)["document"]


def advice(doc, rule):
    return [a for a in advise(doc)["advice"] if a["rule"] == rule]


def tried(doc, a):
    return try_advice(doc, {"change": a["change"], "check": a["check"]})


@pytest.fixture(scope="module")
def tight():
    return loop(0.03)


def test_the_loop_is_found():
    doc = loop()
    assert set(loop_of(doc)) == {"M-1", "H-1", "R-1", "H-2", "F-1", "SP-1", "C-1"}


def test_a_slow_recycle_starts_from_its_solution(tight):
    found, = advice(tight, "slow_recycle")
    assert found["values"]["passes"]["value"] == diagnose(tight, {})["loops"][0]["passes"] > 30
    answer = tried(tight, found)
    facts = answer["facts"]["passes"]
    assert (answer["outcome"], answer["facts"]["best"]) == ("faster", "start") and facts["start"] < 5 < facts["now"]
    # The copy with the starting values has the same solution.
    again = simulate(answer["document"])["document"]["results"]["streams"]
    for sid, state in tight["results"]["streams"].items():
        assert again[sid]["molar_flow"]["value"] == pytest.approx(state["molar_flow"]["value"], rel=1e-5)
    assert advice(loop(), "slow_recycle") == []


def test_methane_builds_up_and_the_purge_has_its_price(tight):
    found, = advice(tight, "build_up")
    assert found["about"] == "methane" and found["units"] == ["SP-1"]
    # A purge of 3 % lets a component that stays in the gas go round about 1/0.03 times.
    assert found["values"]["turns"]["value"] == pytest.approx(1 / 0.03, rel=0.05)
    answer = tried(tight, found)
    new = answer["document"]
    assert next(u for u in new["units"] if u["id"] == "SP-1")["specs"]["split_out1"]["value"] == pytest.approx(0.045)
    assert answer["outcome"] == "trade_off"
    state = [d["results"]["streams"]["S10"] for d in (tight, new)]
    benzene = [s["molar_flow"]["value"] * s["mole_fractions"]["benzene"] for s in state]
    assert answer["facts"]["lost"]["benzene"]["value"] == pytest.approx((benzene[0] - benzene[1]) * 0.07811 * 8000 * 3600, rel=1e-3)
    assert answer["facts"]["break_even"]["value"] == pytest.approx(answer["facts"]["saved"]["value"] / answer["facts"]["lost"]["benzene"]["value"])
    assert advice(loop(0.4), "build_up") == []


def test_an_open_balance_is_closed_or_named():
    doc = loop()
    assert advice(doc, "open_balance") == []
    doc["results"]["balance"]["units"]["H-1"]["energy_error"]["value"] = 5e-4
    found, = advice(doc, "open_balance")
    assert found["units"] == ["H-1"] and found["values"]["share_of_limit"]["value"] == pytest.approx(5)
    answer = tried(doc, found)
    assert answer["outcome"] == "closes" and answer["facts"]["open"] == []  # solved again, further, it closes


def test_whether_an_uncertain_parameter_matters():
    doc = loop()
    pairs = {a["about"]: a for a in advice(doc, "uncertain_pair")}
    assert {"toluene–hydrogen", "hydrogen–methane"} <= set(pairs)  # estimated
    step, = pairs["toluene–hydrogen"]["change"]
    assert step["value"] == pytest.approx(pairs["toluene–hydrogen"]["values"]["value"]["value"] + 0.03)
    before = copy.deepcopy(doc)
    answer = tried(doc, pairs["toluene–hydrogen"])
    assert doc == before and answer["outcome"] == "does_not_matter" and max(answer["facts"]["moved"].values()) < 0.01
    # In a column the pair of the two products does matter.
    column = simulate(json.loads((ROOT / "examples" / "benzene-toluene-rigorous-column.opd.json").read_text(encoding="utf-8")))["document"]
    step = {"op": "pair", "i": "benzene", "j": "toluene", "name": "kij", "value": 0.028}
    answer = try_advice(column, {"change": [step], "check": "other_value"})
    new = simulate({**{k: v for k, v in column.items() if k != "results"}, "thermo": {**column["thermo"], "binary_parameters": [{k: step[k] for k in ("i", "j", "name", "value")} | {"source": "user"}]}})
    duty = [d["results"]["units"]["T-1"]["reboiler_duty"]["value"] + d["results"]["units"]["H-1"]["duty"]["value"] for d in (column, new["document"])]
    assert answer["outcome"] == "matters" and answer["figures"]["heating"]["difference"] == pytest.approx(duty[1] - duty[0], rel=1e-3)


def test_a_check_that_is_not_known_is_refused(tight):
    assert try_advice(tight, {"change": [], "check": "guess"})["issues"][0]["code"] == "advice_change"
