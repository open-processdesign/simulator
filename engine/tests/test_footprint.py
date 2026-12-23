"""Carbon footprint, cradle to gate (T159I2)."""

import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine.runtime import footprint, footprint_json, simulate, utilities

EXAMPLES = Path(__file__).parents[2] / "examples"
YEAR = 8000 * 3600


def stream(sid, start, end, fractions, flow):
    return {"id": sid, "from": {"unit": start, "port": "out"}, "to": {"unit": end, "port": "in"}}, {
        "molar_flow": {"value": flow, "unit": "mol/s"}, "mole_fractions": fractions}


def plant(*outlets):
    """Feeds and outlets of a solved flowsheet, without utilities."""
    components = [{"id": i, "name": i, "cas": c} for i, c in (
        ("methane", "74-82-8"), ("co2", "124-38-9"), ("water", "7732-18-5"), ("propane", "74-98-6"))]
    pairs = [stream("F", "FEED", "M", {"methane": 1.0}, 10.0)] + [stream(f"S{k}", "M", f"P{k}", x, n) for k, (x, n) in enumerate(outlets)]
    units = [{"id": "FEED", "type": "feed"}, {"id": "M", "type": "splitter"}] + [{"id": f"P{k}", "type": "product"} for k in range(len(outlets))]
    return {"format": "opd-flowsheet", "version": "0.1", "name": "t", "components": components, "thermo": {"package": "IDEAL"},
            "units": units, "streams": [s for s, _ in pairs],
            "results": {"converged": True, "units": {"M": {}}, "streams": {s["id"]: state for s, state in pairs}}}


def codes(r):
    return [i["code"] for i in r["issues"]]


def by_source(r):
    return {s["source"]: s["co2e"]["value"] for s in r["sources"]}


METHANE = ({"methane": 1.0}, 1.0)


def test_burned_methane():
    """16.04 g of methane give 44.01 g of CO2."""
    r = footprint(plant(METHANE, METHANE), {"feeds": {"FEED": 0}, "outlets": {"P1": "burned"}})
    assert r["ok"] and not r["issues"]
    assert by_source(r)["burned"] == pytest.approx(0.0440095 * YEAR, rel=1e-4)
    assert r["totals"]["intensity"]["value"] == pytest.approx(44.0095 / 16.0425, rel=1e-4)


def test_vented_gases():
    mixed = ({"methane": 0.5, "co2": 0.3, "water": 0.1, "propane": 0.1}, 2.0)
    r = footprint(plant(METHANE, mixed), {"feeds": {"FEED": 0}, "outlets": {"P1": "vented"}})
    assert by_source(r)["vented"] == pytest.approx((1.0 * 0.0160425 * 29.8 + 0.6 * 0.0440095) * YEAR, rel=1e-4)
    assert codes(r) == ["footprint_vent_ignored"] and r["issues"][0]["params"]["components"] == ["propane"]


def test_feeds_and_allocation():
    doc = plant(METHANE, ({"methane": 1.0}, 3.0), ({"water": 1.0}, 5.0))
    request = {"feeds": {"FEED": 0.5}, "outlets": {"P2": "other"}}
    r = footprint(doc, request)
    total = 10 * 0.0160425 * 0.5 * YEAR
    assert r["totals"]["co2e"]["value"] == pytest.approx(total, rel=1e-4)
    assert [p["share"]["value"] for p in r["products"]] == pytest.approx([0.25, 0.75])
    one = footprint(doc, {**request, "allocation": "P0"})
    assert [p["co2e"]["value"] for p in one["products"]] == pytest.approx([total, 0.0], rel=1e-4)
    assert one["totals"]["intensity"]["value"] == pytest.approx(4 * r["totals"]["intensity"]["value"])


def test_missing_feed_is_named():
    r = footprint(plant(METHANE), {})
    assert r["ok"] and not r["complete"] and codes(r) == ["footprint_feed_missing"]


def test_solved_example_takes_the_utilities():
    doc = simulate(json.loads((EXAMPLES / "hda-recycle-loop.opd.json").read_text()))["document"]
    request = {"feeds": {"FEED-1": 1.0, "FEED-2": 2.0}, "outlets": {"PROD-1": "burned"}, "operating_time": 1e7}
    r = json.loads(footprint_json(json.dumps(doc), json.dumps(request)))
    assert r["ok"] and r["complete"]
    supply = utilities(doc, {"operating_time": 1e7})["totals"]["annual_co2"]["value"]
    assert sum(s["co2e"]["value"] for s in r["sources"] if s["source"] == "utility") == pytest.approx(supply)
    assert r["totals"]["co2e"]["value"] == pytest.approx(sum(s["co2e"]["value"] for s in r["sources"]))
    assert [p["id"] for p in r["products"]] == ["PROD-2"]


@pytest.mark.parametrize("request_, code", [
    ({"feeds": {"P0": 1.0}}, "invalid_option"), ({"feeds": {"FEED": "x"}}, "out_of_range"), ({"outlets": {"P0": "x"}}, "invalid_option"),
    ({"outlets": {"P0": "burned"}}, "footprint_no_product"), ({"allocation": "P9"}, "footprint_no_product"),
    ({"operating_time": -1}, "out_of_range")])
def test_refusals(request_, code):
    r = footprint(plant(METHANE), request_)
    assert not r["ok"] and codes(r) == [code]


def test_needs_results():
    doc = plant(METHANE)
    del doc["results"]
    assert codes(footprint(doc, {})) == ["utilities_need_results"]
