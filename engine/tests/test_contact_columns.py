"""Countercurrent isothermal gas–liquid contactors through the OPD adapter."""

import math

import pytest

from opd_engine.adapters.reference import ReferenceAdapter, _Thermo
from opd_engine.models import load
from test_multiphase import BUTANOL, ETHANOL, WATER


def q(value, unit):
    return {"value": value, "unit": unit}


def contactor(kind, stages=1):
    pressure = 150000
    temperature = 310
    gas = {"nitrogen": 0.97, "methanol": 0.03} if kind == "absorber" else {"nitrogen": 1.0}
    liquid = {"water": 1.0} if kind == "absorber" else {"water": 0.95, "methanol": 0.05}

    def feed(name, port, flow, z):
        return {"id": name, "from": {"unit": name, "port": "out"}, "to": {"unit": "tower", "port": port},
                "state": {"temperature": q(temperature, "K"), "pressure": q(pressure, "Pa"),
                          "molar_flow": q(flow, "mol/s"), "mole_fractions": z}}

    def product(port):
        return {"id": port, "from": {"unit": "tower", "port": port}, "to": {"unit": port, "port": "in"}}

    return {"format": "opd-flowsheet", "version": "0.1", "name": kind, "thermo": {"package": "PR"},
            "components": [{"id": "nitrogen", "name": "Nitrogen", "cas": "7727-37-9"},
                           {"id": "methanol", "name": "Methanol", "cas": "67-56-1"},
                           {"id": "water", "name": "Water", "cas": "7732-18-5"}],
            "units": [{"id": "gas", "type": "feed"}, {"id": "solvent", "type": "feed"},
                      {"id": "tower", "type": kind, "specs": {"temperature": q(temperature, "K"),
                                                               "number_of_stages": q(stages, "1")}},
                      {"id": "vapor", "type": "product"}, {"id": "liquid", "type": "product"}],
            "streams": [feed("gas", "gas_in", 10, gas), feed("solvent", "liquid_in", 30, liquid),
                        product("vapor"), product("liquid")]}


def solve(doc):
    result = ReferenceAdapter().simulate(doc)
    assert result.converged, result.issues
    return result.document["results"]


@pytest.mark.parametrize("kind", ["absorber", "stripper"])
def test_one_stage_matches_mixed_feed_flash(kind):
    doc = contactor(kind)
    result = solve(doc)
    feeds = [s["state"] for s in doc["streams"][:2]]
    th = _Thermo(load(doc))
    z = [sum(s["molar_flow"]["value"] * s["mole_fractions"].get(cid, 0) for s in feeds) / 40 for cid in th.ids]
    mixed = th.flash(z, T=310, P=150000)
    assert result["streams"]["vapor"]["molar_flow"]["value"] == pytest.approx(40 * mixed.VF)
    inlet_enthalpy = sum(s["molar_flow"]["value"] * th.flash(
        [s["mole_fractions"].get(cid, 0) for cid in th.ids], T=310, P=150000).H for s in feeds)
    assert result["units"]["tower"]["duty"]["value"] == pytest.approx(40 * mixed.H - inlet_enthalpy, abs=0.01)


@pytest.mark.parametrize(("kind", "port"), [("absorber", "liquid"), ("stripper", "vapor")])
def test_more_stages_increase_transfer_and_conserve_components(kind, port):
    single = solve(contactor(kind))["streams"]
    result = solve(contactor(kind, stages=4))
    streams = result["streams"]

    def rate(stream, cid):
        return stream["molar_flow"]["value"] * stream["mole_fractions"].get(cid, 0)

    assert rate(streams[port], "methanol") > rate(single[port], "methanol")
    for cid in ("methanol", "nitrogen", "water"):
        assert sum(rate(streams[k], cid) for k in ("vapor", "liquid")) == pytest.approx(
            sum(rate(streams[k], cid) for k in ("gas", "solvent")), abs=4e-8)
    assert result["profiles"]["tower"]["axis"]["values"] == [1, 2, 3, 4]
    assert math.isfinite(result["units"]["tower"]["duty"]["value"])


def test_rejects_feeds_on_the_wrong_ports():
    doc = contactor("absorber")
    doc["streams"][0]["to"]["port"], doc["streams"][1]["to"]["port"] = "liquid_in", "gas_in"
    result = ReferenceAdapter().simulate(doc)
    assert not result.converged
    assert any(issue.code == "column_contact_phase" for issue in result.issues)


def extractor(stages, ternary=False):
    doc = contactor("absorber", stages=stages)
    doc["units"][2]["type"] = "liquid_liquid_extractor"
    doc["units"][2]["specs"]["temperature"] = q(298.15, "K")
    doc["components"] = [BUTANOL, WATER, *([ETHANOL] if ternary else [])]
    doc["thermo"] = {"package": "UNIFAC_DORTMUND"} if ternary else {"package": "NRTL", "binary_parameters": [
        {"i": "butanol", "j": "water", "name": "nrtl_b", "value": -56.13948499, "source": "regression"},
        {"i": "water", "j": "butanol", "name": "nrtl_b", "value": 1224.10866077, "source": "regression"},
        {"i": "butanol", "j": "water", "name": "nrtl_alpha", "value": 0.3, "source": "regression"},
    ]}
    for stream, port, composition in zip(doc["streams"][:2], ("light_liquid_in", "heavy_liquid_in"),
                                          ({"butanol": 1}, {"water": .95, "ethanol": .05} if ternary else {"water": 1})):
        stream["to"]["port"] = port
        stream["state"].update(temperature=q(298.15, "K"), pressure=q(1e5, "Pa"), mole_fractions=composition)
    for stream, port in zip(doc["streams"][2:], ("light_liquid", "heavy_liquid")):
        stream["id"] = port
        stream["from"]["port"] = port
    return doc


def test_one_extraction_stage_matches_the_measured_binary_tie_line():
    result = solve(extractor(1))["streams"]
    for port, endpoint in (("light_liquid", 0.488), ("heavy_liquid", 0.0191)):
        assert result[port]["mole_fractions"]["butanol"] == pytest.approx(endpoint, abs=1e-6)
        assert result[port]["vapor_fraction"]["value"] == 0


def test_countercurrent_extractor_increases_solute_recovery_and_conserves_components():
    single = solve(extractor(1, ternary=True))["streams"]
    result = solve(extractor(3, ternary=True))
    streams = result["streams"]

    def rate(stream, cid):
        return stream["molar_flow"]["value"] * stream["mole_fractions"].get(cid, 0)

    assert rate(streams["light_liquid"], "ethanol") > rate(single["light_liquid"], "ethanol")
    for cid in ("butanol", "water", "ethanol"):
        assert sum(rate(streams[k], cid) for k in ("light_liquid", "heavy_liquid")) == pytest.approx(
            sum(rate(streams[k], cid) for k in ("gas", "solvent")), abs=4e-8)
    assert result["profiles"]["tower"]["axis"]["values"] == [1, 2, 3]


def test_extractor_detects_reversed_feeds_and_requires_two_liquid_phases():
    doc = extractor(1)
    a, b = doc["streams"][:2]
    a["to"]["port"], b["to"]["port"] = b["to"]["port"], a["to"]["port"]
    result = ReferenceAdapter().simulate(doc)
    assert not result.converged
    assert any(issue.code == "column_extraction_density" for issue in result.issues)
    doc = extractor(1)
    doc["streams"][0]["state"]["molar_flow"] = q(0.1, "mol/s")
    result = ReferenceAdapter().simulate(doc)
    assert not result.converged
    assert any(issue.code == "column_extraction_split" for issue in result.issues)
