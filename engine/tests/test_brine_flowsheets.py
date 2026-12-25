"""Flowsheets of salt solutions with recycles and heat, one unit after the other and all at once (T519, T347)."""

import copy

import jsonschema
import pytest

from opd_engine.adapters.brine import Salts
from opd_engine.adapters.reference import ReferenceAdapter
from opd_engine.calc.electrolyte_flash import electrolyte_flash
from opd_engine.models import load
from opd_engine.simultaneous import simultaneous
from test_flowsheet_solids import SCHEMA
from test_simultaneous_solids import BOTH, document, link, ref
from test_units_t09 import q, st

WATER, SALT, POTASH = ({"id": "w", "name": "water", "cas": "7732-18-5"}, {"id": "s", "name": "sodium chloride", "cas": "7647-14-5"},
                       {"id": "k", "name": "potassium chloride", "cas": "7447-40-7"})
MW = {"w": 0.01801528, "s": 0.05844277, "k": 0.0745513}
BRINE = {"w": 55 / 60, "s": 5 / 60}
MIXED = {"w": 0.88, "s": 0.07, "k": 0.05}


def run(doc):
    result = ReferenceAdapter().simulate(doc)
    assert result.converged, result.issues
    return result.document


def saltworks(back=0.9, feed=BRINE, removed=0.5, cold=300):
    """Evaporator, cooled crystalliser, filter; most of the mother liquor goes back."""
    parts = [WATER, SALT, POTASH] if "k" in feed else [WATER, SALT]
    return document(parts, [("F", "feed", {}), ("M", "mixer", {}), ("E", "evaporator", {"specs": {"water_fraction": q(removed, "1"), "temperature": q(370, "K")}}),
                            ("C", "crystallizer", {"specs": {"temperature": q(cold, "K")}}), ("X", "filter", {"specs": {"solids_recovery": q(0.98, "1"), "cake_liquid_fraction": q(0.03, "1")}}),
                            ("S", "splitter", {"specs": {"split_out1": q(back, "1")}}), ("K", "product", {}), ("L", "product", {}), ("V", "product", {})],
                    [link("A", "F", "out", "M", "in1", st(298.15, 1e5, 60, feed)), link("B", "M", "out", "E", "in"), link("G", "E", "vapor", "V", "in"), link("D", "E", "out", "C", "in"),
                     link("H", "C", "out", "X", "in"), link("I", "X", "cake", "K", "in"), link("J", "X", "filtrate", "S", "in"), link("R", "S", "out1", "M", "in2"),
                     link("Z", "S", "out2", "L", "in")], "PITZER")


def held(stream, cid):
    """mol/s of a component, dissolved and as crystals."""
    return stream["molar_flow"]["value"] * stream["mole_fractions"][cid] + stream.get("solids", {}).get(cid, {}).get("mass_flow", 0.0) / MW[cid]


def closes(doc, feed):
    streams = doc["results"]["streams"]
    for cid, z in feed.items():
        assert sum(held(streams[sid], cid) for sid in ("I", "Z", "G")) == pytest.approx(60 * z, rel=1e-7)


@pytest.mark.parametrize("feed", [BRINE, MIXED])
def test_the_loop_closes_and_is_the_same_all_at_once(feed):
    doc = saltworks(feed=feed)
    known = run(doc)
    load(known)
    jsonschema.validate(known, SCHEMA)
    closes(known, feed)
    for entry in (known["results"]["balance"]["overall"], *known["results"]["balance"]["units"].values()):
        assert abs(entry["mass_error"]["value"]) < 1e-8 and abs(entry["energy_error"]["value"]) < 1e-7
    for unknowns in ("tears", "streams"):
        answer = simultaneous(doc, {"unknowns": unknowns, "method": "newton"})
        assert answer["ok"], answer["issues"]
        for sid, state in known["results"]["streams"].items():
            found = answer["document"]["results"]["streams"][sid]
            for cid in feed:
                assert held(found, cid) == pytest.approx(held(state, cid), rel=1e-6, abs=1e-9)
            assert found["temperature"]["value"] == pytest.approx(state["temperature"]["value"], abs=1e-5)


def test_more_mother_liquor_back_gives_more_salt():
    dry = [run(saltworks(back=share))["results"] for share in (0.0, 0.5, 0.9, 1.0)]
    cake = [held(r["streams"]["I"], "s") for r in dry]
    assert cake == sorted(cake)
    assert cake[-1] == pytest.approx(5, rel=1e-7)  # nothing else leaves then
    for r in dry:
        assert r["units"]["E"]["duty"]["value"] > r["streams"]["G"]["molar_flow"]["value"] * 40600  # evaporation at 370 K, and heating


@BOTH
def test_a_design_target(unknowns):
    doc = saltworks()
    doc["study"] = {"adjust": [{"variable": ref("unit", "E", "water_fraction"), "observe": ref("unit", "C", "crystal_flow"), "target": q(0.2, "kg/s"), "lower": 0.2, "upper": 0.7}]}
    known = run(doc)
    answer = simultaneous(doc, {"unknowns": unknowns})
    assert answer["ok"], answer["issues"]
    (row,) = answer["simultaneous"]["adjusted"]
    assert row["observed"]["value"] == pytest.approx(0.2, rel=1e-8)
    assert row["value"]["value"] == pytest.approx(known["results"]["study"]["adjustments"][0]["value"]["value"], rel=1e-4)


def test_crystals_appear_in_a_stream_that_had_none():
    """The first passes see no crystals: the target lies on the other side of saturation."""
    doc = saltworks(removed=0.05, back=0.1)
    assert run(doc)["results"]["units"]["C"]["crystal_flow"]["value"] == 0
    doc["study"] = {"adjust": [{"variable": ref("unit", "E", "water_fraction"), "observe": ref("stream", "I", "molar_flow"), "target": q(1.0, "mol/s"), "lower": 0.05, "upper": 0.8}]}
    answer = simultaneous(doc)
    assert answer["ok"], answer["issues"]
    assert answer["document"]["results"]["units"]["C"]["crystal_flow"]["value"] > 0


def test_only_potash_settles_when_a_mixed_brine_cools():
    """The hot leaching of potash: sodium chloride is hardly less soluble in the cold."""
    doc = document([WATER, SALT, POTASH], [("F", "feed", {}), ("C", "crystallizer", {"specs": {"temperature": q(298.15, "K")}}), ("P", "product", {})],
                   [link("A", "F", "out", "C", "in", st(368, 1e5, 100, {"w": 0.855, "s": 0.075, "k": 0.07})), link("B", "C", "out", "P", "in")], "PITZER")
    solids = run(doc)["results"]["streams"]["B"]["solids"]
    assert set(solids) == {"k"}
    assert solids["k"]["mass_flow"] > 0.15


# ------------------------------------------------------------------ heat


def salts():
    return Salts(load(saltworks(feed=MIXED)))


@pytest.mark.parametrize("cid, measured", [("s", 3880), ("k", 17220)])
def test_heat_of_solution(cid, measured):
    """CRC Handbook, enthalpy of solution at infinite dilution and 25 °C, J/mol."""
    th = salts()
    k = th.ids.index(cid)
    assert -th.solid0[k] == pytest.approx(measured, rel=0.07)  # from the solubility product; 6 % high for KCl
    water = 55508.0
    dissolved = th.enthalpy([(water if i == th.water else float(i == k)) / (water + 1) for i in range(3)], 298.15) * (water + 1)
    assert dissolved == pytest.approx(0, abs=100)  # the state that the heat counts from


@pytest.mark.parametrize("salt, molality, T", [("NaCl", 5.0, 350.0), ("NaCl", 2.0, 280.0), ("KCl", 4.0, 360.0), ("KCl", 6.0, 298.15)])
def test_heat_agrees_with_the_flash_of_the_analysis_page(salt, molality, T):
    """That tool goes another way: it lets the salt settle at the end temperature, with the heat of Pitzer's model there."""
    cid = {"NaCl": "s", "KCl": "k"}[salt]
    start, n = (345.0, molality / 10), 5.550844
    doc = document([WATER, {"s": SALT, "k": POTASH}[cid]], [("F", "feed", {}), ("C", "crystallizer", {"specs": {"temperature": q(T, "K")}}), ("P", "product", {})],
                   [link("A", "F", "out", "C", "in", st(start[0], 1e5, n + n / 55.50844 * molality, {"w": 55.50844 / (55.50844 + molality), cid: molality / (55.50844 + molality)})),
                    link("B", "C", "out", "P", "in")], "PITZER")
    duty = run(doc)["results"]["units"]["C"]["duty"]["value"]
    tool = electrolyte_flash({}, {"substances": [{"formula": salt, "molality": molality}], "water_flow": 0.1, "feed_temperature": start[0], "pressure": 1e6, "given": "temperature", "temperature": T})
    assert duty == pytest.approx(tool["values"]["heat"]["value"], rel=0.03)


@pytest.mark.parametrize("celsius, latent", [(40, 2406.0), (90, 2282.5)])
def test_an_evaporator_of_nearly_pure_water(celsius, latent):
    """The duty is the latent heat of the steam tables, kJ/kg."""
    doc = document([WATER, SALT], [("F", "feed", {}), ("E", "evaporator", {"specs": {"water_fraction": q(0.5, "1"), "temperature": q(celsius + 273.15, "K")}}), ("V", "product", {}), ("L", "product", {})],
                   [link("A", "F", "out", "E", "in", st(celsius + 273.15, 1e5, 10, {"w": 1 - 1e-5, "s": 1e-5})), link("B", "E", "vapor", "V", "in"), link("C", "E", "out", "L", "in")], "PITZER")
    results = run(doc)["results"]
    assert results["units"]["E"]["duty"]["value"] / results["streams"]["B"]["mass_flow"]["value"] / 1000 == pytest.approx(latent, rel=1e-3)


def test_a_duty_gives_the_temperature_back():
    doc = saltworks()
    known = run(doc)["results"]
    unit = next(u for u in doc["units"] if u["id"] == "C")
    unit["type"], unit["specs"] = "heater", {"duty": known["units"]["C"]["duty"]}
    again = run(doc)["results"]
    assert again["streams"]["H"]["temperature"]["value"] == pytest.approx(300, abs=1e-4)
    assert again["streams"]["H"]["solids"]["s"]["mass_flow"] == pytest.approx(known["streams"]["H"]["solids"]["s"]["mass_flow"], rel=1e-6)


def test_dissolving_potash_cools_the_water():
    """The heat of solution comes from the water: 1 mol KCl in 1 kg takes about 17 kJ of 4.2 kJ/K."""
    doc = document([WATER, POTASH], [("F", "feed", {}), ("N", "feed", {}), ("M", "mixer", {}), ("P", "product", {})],
                   [link("A", "F", "out", "M", "in1", st(298.15, 1e5, 50.0, {"w": 1.0, "k": 0.0})),
                    link("N1", "N", "out", "M", "in2", {**st(298.15, 1e5, 5.508, {"w": 1.0, "k": 0.0}), "solids": {"k": {"mass_flow": 0.074551}}}), link("B", "M", "out", "P", "in")], "PITZER")
    # The crystals of the second feed dissolve there already, at its temperature; what is left dissolves in the mixer.
    assert 294 < run(doc)["results"]["streams"]["B"]["temperature"]["value"] < 298.15


@pytest.mark.parametrize("unit, change", [("X", {"solids_recovery": q(1.2, "1")}), ("S", {"split_out1": q(-0.1, "1")}), ("C", {"temperature": q(400, "K")}), ("X", {"cake_liquid_fraction": q(0, "1")})])
def test_what_cannot_be_calculated_is_named(unit, change):
    doc = copy.deepcopy(saltworks())
    next(u for u in doc["units"] if u["id"] == unit)["specs"].update(change)
    result = ReferenceAdapter().simulate(doc)
    assert not result.converged and result.issues[-1].target.id == unit
