"""The independent pressure-swing request, T1372 screen and OPD recycle."""

import json

import pytest

from opd_engine.models import check_references, load
from opd_engine.runtime import pressure_swing
from opd_engine.synthesis.pressure_swing import _order


def quantity(value, unit):
    return {"value": value, "unit": unit}


def case(components=(("acetone", "67-64-1"), ("methanol", "67-56-1")),
         package="UNIQUAC", pressures=(100000, 1000000)):
    doc = {"name": "Pressure swing", "components": [
        {"id": name, "name": name, "cas": cas} for name, cas in components],
        "thermo": {"package": package}, "units": [], "streams": []}
    request = {"feed": {"temperature": quantity(298.15, "K"), "pressure": quantity(pressures[0], "Pa"),
                        "molar_flow": quantity(100 / 3.6, "mol/s"),
                        "mole_fractions": dict.fromkeys((name for name, _ in components), 0.5)},
               "columns": [{"pressure": p, "stages": n, "feed_stage": f, "reflux_ratio": r}
                           for p, n, f, r in zip(pressures, (16, 20), (8, 10), (6, 4))],
               "recycle_stage": 8, "purity": 0.995, "recovery": 0.995, "circulation_factor": 2.5, "solve": False}
    return doc, request


def test_recycle_component_balance_and_column_order():
    first = _order(0, (0.8, 0.3), 100, 0.5, 0.99)
    reverse = _order(1, (0.8, 0.3), 100, 0.5, 0.99)
    assert first is not None and reverse is not None
    assert first.rates == pytest.approx((50, 50))
    assert first.recycle == pytest.approx(19)
    assert reverse.recycle == pytest.approx(29)
    assert _order(0, (0.8, 0.3), 100, 0.995, 0.99) is None


def test_minimum_azeotrope_rigorous_closed_recycle():
    doc, request = case()
    request["solve"] = True
    before = json.dumps(doc, sort_keys=True)
    result = pressure_swing(doc, request)
    assert result["status"] == "solved", result["issues"]
    assert result["validation"] == "not_validated"
    assert result["shift"]["value"] == pytest.approx(-0.43776, abs=1e-4)
    assert result["feed_pressure"]["value"] == 100000
    assert result["recycle_port"] == "distillate"
    assert result["solved_recycle"]["value"] == pytest.approx(result["design_recycle"]["value"])
    assert all(p["purity"]["value"] >= 0.995 and p["recovery"]["value"] >= 0.995
               for p in result["products"].values())
    assert any(i["code"] == "recycle_converged" for i in result["issues"])
    assert all(abs(c["residual"]["value"]) < c["limit"]["value"]
               for boundary in result["component_balances"].values() for c in boundary.values())
    assert result["failures"] == []
    assert not check_references(load(result["document"]))
    assert json.dumps(doc, sort_keys=True) == before
    json.dumps(result, allow_nan=False)


def test_maximum_azeotrope_sends_bottoms_and_feeds_high_pressure():
    doc, request = case((("acetone", "67-64-1"), ("chloroform", "67-66-3")), "NRTL", (77000, 1000000))
    result = pressure_swing(doc, request)
    assert result["status"] == "candidate"
    assert [e["kind"] for e in result["endpoints"]] == ["maximum", "maximum"]
    assert result["feed_pressure"]["value"] == 1000000
    assert result["recycle_port"] == "bottoms"
    streams = {s["id"]: s for s in result["document"]["streams"]}
    assert streams["Transfer"]["from"] == {"unit": "C1", "port": "bottoms"}
    assert streams["Recycle"]["to"] == {"unit": "C1", "port": "in2"}
    assert streams["P1"]["from"]["port"] == "distillate"
    assert streams["Recycle"]["state"]["molar_flow"] == result["design_recycle"]


@pytest.mark.parametrize("components, package, pressures, reason", [
    ((("ethanol", "64-17-5"), ("water", "7732-18-5")), "WILSON", (90000, 101325), "shift_too_small"),
    ((("benzene", "71-43-2"), ("toluene", "108-88-3")), "WILSON", (100000, 200000), "no_azeotrope"),
    ((("water", "7732-18-5"), ("butanol", "71-36-3")), "NRTL", (100000, 200000), "second_liquid"),
])
def test_refused_equilibrium_cases(components, package, pressures, reason):
    result = pressure_swing(*case(components, package, pressures))
    assert result["status"] == reason, result
    assert not result["ok"]
    assert "document" not in result
    if reason == "shift_too_small":
        assert result["shift"]["value"] == pytest.approx(-0.003235, abs=1e-5)


def test_missing_pair_is_refused():
    assert pressure_swing(*case((("helium", "7440-59-7"), ("water", "7732-18-5")), "NRTL"))[
        "status"] == "missing_pair_data"


@pytest.mark.parametrize("pressures", [(9999, 100000), (100000, 1000001), (100000, 100000)])
def test_pressure_bounds(pressures):
    assert pressure_swing(*case(pressures=pressures))["status"] == "invalid_input"


@pytest.mark.parametrize("stage", [1, 16])
def test_end_stages_cannot_receive_a_feed(stage):
    doc, request = case()
    request["columns"][0]["feed_stage"] = stage
    assert pressure_swing(doc, request)["status"] == "invalid_input"
