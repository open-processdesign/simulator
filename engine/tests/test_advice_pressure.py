"""Rules for pressure (T1427)."""

import json

import pytest

pytest.importorskip("thermo")

from test_evidence_ranges import ROOT

from opd_engine.runtime import advise, simulate, try_advice

CAS = {"water": "7732-18-5", "nitrogen": "7727-37-9"}


def q(value, unit):
    return {"value": value, "unit": unit}


def line(component, T, P, flow, *units):
    """Feed, the given units one after another, product."""
    chain = [{"id": "F", "type": "feed"}, *({"id": i, "type": t, "specs": {k: q(*v) for k, v in s.items()}} for i, t, s in units), {"id": "P", "type": "product"}]
    streams = [{"id": f"S{k}", "from": {"unit": a["id"], "port": "out"}, "to": {"unit": b["id"], "port": "in"}} for k, (a, b) in enumerate(zip(chain, chain[1:]))]
    streams[0]["state"] = {"temperature": q(T, "K"), "pressure": q(P, "Pa"), "molar_flow": q(flow, "mol/s"), "mole_fractions": {component: 1.0}}
    run = simulate({"format": "opd-flowsheet", "version": "0.1", "name": "line", "components": [{"id": component, "name": component, "cas": CAS[component]}],
                    "thermo": {"package": "PR"}, "units": chain, "streams": streams})
    assert run["converged"], run["issues"]
    return run["document"]


def advice(doc, rule):
    return next((a for a in advise(doc)["advice"] if a["rule"] == rule), None)


def power(doc, unit):
    return doc["results"]["units"][unit]["power"]["value"]


@pytest.mark.parametrize(("pump", "valve"), [({"pressure": (1.1e6, "Pa")}, {"pressure": (3e5, "Pa")}), ({"pressure_increase": (1e6, "Pa")}, {"pressure_drop": (8e5, "Pa")})])
def test_a_pump_in_front_of_a_valve(pump, valve):
    doc = line("water", 300.0, 1e5, 1000.0, ("P-1", "pump", pump), ("H-1", "heater", {"temperature": (320.0, "K")}), ("V-1", "valve", valve))
    found = advice(doc, "throttled_pressure")
    assert found["units"] == ["P-1", "V-1"]
    # 8 bar are throttled, 10 psi stay for the control: 7.31 of the 10 bar of the pump are not needed.
    assert found["values"]["wasted_share"]["value"] == pytest.approx((8e5 - 68950) / 1e6)
    answer = try_advice(doc, {"change": found["change"]})
    after = answer["document"]
    assert power(after, "P-1") == pytest.approx(power(doc, "P-1") * (1 - 0.73105), rel=2e-3)  # a liquid: power follows the pressure
    assert answer["figures"]["power"]["difference"] == pytest.approx(found["estimate"]["power"]["value"], rel=2e-3)
    out = [d["results"]["streams"]["S3"]["pressure"]["value"] for d in (doc, after)]
    assert out[0] == pytest.approx(out[1]) == pytest.approx(3e5) and answer["outcome"] == "better"
    assert advice(after, "throttled_pressure") is None


def test_a_valve_that_is_needed_is_left_alone():
    small = line("water", 300.0, 1e5, 1000.0, ("P-1", "pump", {"pressure": (1.1e6, "Pa")}), ("V-1", "valve", {"pressure_drop": (1.2e5, "Pa")}))
    assert advice(small, "throttled_pressure") is None
    held = line("water", 300.0, 1e5, 1000.0, ("P-1", "pump", {"pressure": (1.1e6, "Pa")}), ("H-1", "heater", {"temperature": (400.0, "K"), "pressure": (1.0e6, "Pa")}), ("V-1", "valve", {"pressure": (3e5, "Pa")}))
    assert advice(held, "throttled_pressure") is None  # the heater wants its pressure


def test_a_hot_compressor_gets_stages():
    doc = line("nitrogen", 300.0, 1e5, 1000.0, ("K-1", "compressor", {"pressure": (1.6e6, "Pa"), "efficiency": (0.8, "1")}))
    found = advice(doc, "hot_compressor")
    answer = try_advice(doc, {"change": found["change"]})
    new = next(u for u in answer["document"]["units"] if u["id"] == "K-1")
    assert new["type"] == "multistage_compressor" and new["specs"]["number_of_stages"]["value"] == found["values"]["stages"]["value"] == 3
    # By hand for an ideal gas: n steps of r^(1/n), all but the first from 323.15 K, cp = 3.5 R.
    T, k, eta, n = 300.0, 1 / 3.5, 0.8, 3
    hand = 1000 * 3.5 * 8.314 * (16 ** (k / n) - 1) / eta * (T + (n - 1) * 323.15)
    assert power(answer["document"], "K-1") == pytest.approx(hand, rel=0.03)
    assert answer["figures"]["power"]["difference"] == pytest.approx(found["estimate"]["power"]["value"], rel=0.05)
    assert answer["document"]["results"]["streams"]["S1"]["temperature"]["value"] < 450 and answer["outcome"] == "better"
    assert advice(line("nitrogen", 300.0, 1e5, 1000.0, ("K-1", "compressor", {"pressure": (2.5e5, "Pa")})), "hot_compressor") is None


def test_a_large_gas_valve_could_drive_a_machine():
    doc = line("nitrogen", 400.0, 1e6, 1000.0, ("V-1", "valve", {"pressure": (2e5, "Pa")}))
    found = advice(doc, "valve_with_power")
    answer = try_advice(doc, {"change": found["change"]})
    hand = 0.75 * 1000 * 3.5 * 8.314 * 400 * (1 - 5 ** (-1 / 3.5))
    assert -answer["figures"]["power"]["difference"] == pytest.approx(hand, rel=0.03) and -found["estimate"]["power"]["value"] == pytest.approx(hand, rel=0.05)
    assert answer["document"]["results"]["streams"]["S1"]["temperature"]["value"] < 310 and answer["outcome"] == "better"
    assert advice(line("nitrogen", 400.0, 1e6, 20.0, ("V-1", "valve", {"pressure": (2e5, "Pa")})), "valve_with_power") is None
    assert advice(line("water", 300.0, 1e6, 9000.0, ("V-1", "valve", {"pressure": (2e5, "Pa")})), "valve_with_power") is None


def test_the_examples_of_the_repository():
    doc = simulate(json.loads((ROOT / "examples" / "hda-chemcad-validation.opd.json").read_text(encoding="utf-8")))["document"]
    found = advice(doc, "hot_compressor")
    answer = try_advice(doc, {"change": found["change"]})
    # The hot hydrogen goes to a furnace: what the compressor saves, the furnace has to add. The calculation says so, the rule could not know.
    assert answer["outcome"] == "no_gain" and answer["figures"]["power"]["difference"] < 0 < answer["figures"]["heating"]["difference"]
