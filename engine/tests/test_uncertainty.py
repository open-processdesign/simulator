"""Monte Carlo uncertainty (T159I)."""

import json
import math
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine.runtime import uncertainty, uncertainty_json
from opd_engine.uncertainty import UncertainInput, latin_hypercube, rank_correlation

FLASH = json.loads((Path(__file__).parents[2] / "examples" / "flash-drum.opd.json").read_text(encoding="utf-8"))


def var(id_, field, kind="stream"):
    return {"kind": kind, "id": id_, "field": field}


def given(id_, field, lower, upper, distribution="uniform", kind="stream"):
    return {"variable": var(id_, field, kind), "distribution": distribution, "lower": lower, "upper": upper}


def codes(r):
    return [i["code"] for i in r["issues"]]


def test_every_stratum_is_drawn_once():
    rows = latin_hypercube(50, 3, seed=4)
    for column in zip(*rows):
        assert sorted(int(p * 50) for p in column) == list(range(50))
    assert rows == latin_hypercube(50, 3, seed=4) != latin_hypercube(50, 3, seed=5)


def test_limits_of_a_normal_input_hold_95_percent():
    entry = UncertainInput.model_validate(given("S1", "x", 90, 110, "normal"))
    assert entry.quantile(0.025) == pytest.approx(90) and entry.quantile(0.5) == pytest.approx(100)


def test_rank_correlation():
    a = [1.0, 2.0, 3.0, 4.0]
    assert rank_correlation(a, [math.exp(v) for v in a]) == pytest.approx(1)
    assert rank_correlation(a, [-v for v in a]) == pytest.approx(-1)
    assert rank_correlation(a, [1.0, 1.0, 1.0, 1.0]) is None
    assert rank_correlation(a, [1.0, 2.0, 2.0, 3.0]) == pytest.approx(3 / math.sqrt(10))


def test_a_proportional_result_spreads_like_its_input():
    # The product flows follow the feed flow; the drum temperature stays as given.
    r = uncertainty(FLASH, {"inputs": [given("S1", "molar_flow", 90.0, 110.0)], "samples": 40,
                            "outputs": [var("S2", "molar_flow"), var("S2", "temperature")]})
    assert r["ok"] and not r["issues"]
    feed, vapour = (r["columns"][k]["values"] for k in ("input_0", "output_0"))
    share = vapour[0] / feed[0]
    assert vapour == pytest.approx([share * f for f in feed], rel=1e-6)
    flow, temperature = r["statistics"]
    assert flow["mean"] == pytest.approx(100 * share, rel=2e-3)
    assert flow["deviation"] == pytest.approx(share * 20 / math.sqrt(12), rel=0.05)
    assert flow["low"] == pytest.approx(91 * share, rel=0.01) and flow["high"] == pytest.approx(109 * share, rel=0.01)
    assert flow["correlation"] == [pytest.approx(1)] and flow["unit"] == "mol/s"
    assert temperature["correlation"] == [None] and temperature["deviation"] == pytest.approx(0, abs=1e-9)


def test_correlation_names_the_input_that_matters():
    r = uncertainty(FLASH, {"inputs": [given("F-101", "temperature", 366.0, 370.0, "normal", "unit"),
                                       given("S1", "temperature", 340.0, 350.0)], "samples": 30,
                            "outputs": [var("S2", "molar_flow")]})
    drum, feed = r["statistics"][0]["correlation"]
    assert drum > 0.99 and abs(feed) < 0.5


def test_failed_samples_are_counted():
    wide = uncertainty(FLASH, {"inputs": [given("F-101", "pressure", -2e4, 1.4e5, kind="unit")], "samples": 20,
                               "outputs": [var("S2", "pressure")]})
    assert wide["ok"] and codes(wide) == ["uncertainty_some_failed"]
    assert len(wide["columns"]["input_0"]["values"]) == 20 - wide["issues"][0]["params"]["failed"]
    bad = uncertainty(FLASH, {"inputs": [given("F-101", "pressure", -2e5, -1e5, kind="unit")], "samples": 10,
                              "outputs": [var("S2", "pressure")]})
    assert not bad["ok"] and codes(bad) == ["uncertainty_failed"]


@pytest.mark.parametrize("request_", [
    {"inputs": [], "outputs": [var("S2", "molar_flow")]},
    {"inputs": [given("S1", "molar_flow", 2.0, 1.0)], "outputs": [var("S2", "molar_flow")]},
    {"inputs": [given("S2", "molar_flow", 1.0, 2.0)], "outputs": [var("S2", "molar_flow")]},
    {"inputs": [given("S1", "molar_flow", 1.0, 2.0)] * 2, "outputs": [var("S2", "molar_flow")]},
    {"inputs": [given("S1", "molar_flow", 1.0, 2.0)], "outputs": [var("S9", "molar_flow")]},
])
def test_wrong_requests_are_reported(request_):
    r = json.loads(uncertainty_json(json.dumps(FLASH), json.dumps(request_)))
    assert not r["ok"] and codes(r) == ["uncertainty_request"]
