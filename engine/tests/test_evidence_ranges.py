"""What the published cases cover, read from their files (T1400)."""

import copy
import json
from pathlib import Path

import pytest

from opd_engine.evidence.ranges import component_key, describe, index
from opd_engine.runtime import evidence_index, evidence_index_json

ROOT = Path(__file__).resolve().parents[2]
CASES = {p.name.removesuffix(".case.json"): json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "validation").glob("*.case.json"))}
EXAMPLES = {c["example"]: json.loads((ROOT / "examples" / c["example"]).read_text(encoding="utf-8")) for c in CASES.values() if "example" in c}
ENTRIES = index(CASES.values(), EXAMPLES)


def of(case, subject=None, unit=None):
    return [e for e in ENTRIES if e["case"] == case and subject in (None, e["subject"]) and unit in (None, e["unit"])]


def test_every_case_file_is_in_the_index():
    assert {e["case"] for e in ENTRIES} == set(CASES)
    # Every compared value is counted once; the equilibrium of a drum repeats the values of the drum.
    for name, case in CASES.items():
        checks = sum(len(r["checks"]) for r in case.get("runs") or [case]) if case["kind"] != "bubble" else sum(1 + len(p["y"]) for p in case["points"])
        assert sum(e["points"] for e in of(name) if case["kind"] != "flowsheet" or e["subject"] != "equilibrium") == checks, name


def test_a_case_that_cannot_be_read_stops_the_index():
    with pytest.raises(ValueError, match="unknown kind"):
        describe({**CASES["ethanol-water-1atm"], "kind": "other"})
    with pytest.raises(ValueError, match="is missing"):
        index([CASES["hda-chemcad"]], {})


def test_every_entry_says_what_it_is_and_marks_what_is_unknown():
    for e in ENTRIES:
        assert e["evidence"] == CASES[e["case"]]["source"]["kind"] and e["source"]["text"]
        for field in ("temperature", "pressure"):
            assert e[field] is None or 0 < e[field][0] <= e[field][1], e
        for low, high in (e["composition"] or {}).values():
            assert 0 <= low <= high <= 1
        assert set(e["composition"] or {}) <= set(e["components"] or {})
        assert e["subject"] != "equilibrium" or e["phases"]


def test_measured_boiling_points():
    (entry,) = of("ethanol-water-1atm")
    case = CASES["ethanol-water-1atm"]
    boiling = [p["temperature"] for p in case["points"]]
    assert entry["temperature"] == [min(boiling), max(boiling)] and entry["pressure"] == [101300, 101300]
    assert entry["methods"] == case["models"] and set(entry["components"]) == {"64-17-5", "7732-18-5"}
    x, y = ([p[side]["ethanol"] for p in case["points"]] for side in "xy")
    assert entry["composition"]["64-17-5"] == [min(x + y), max(x + y)]
    # The vapour is printed for ethanol only; the rest is water.
    assert entry["composition"]["7732-18-5"] == pytest.approx([1 - max(x + y), 1 - min(x + y)])


def test_two_liquids_that_boil_together_are_an_entry_of_their_own():
    assert [e["phases"] for e in of("water-ethanol-hexane-vlle")] == [["vapour-liquid", "liquid-liquid"]]
    mixed = copy.deepcopy(CASES["water-ethanol-hexane-vlle"])
    del mixed["points"][0]["liquids"]
    assert [e["phases"] for e in describe(mixed)] == [["vapour-liquid"], ["vapour-liquid", "liquid-liquid"]]


def test_the_phase_equilibrium_of_a_drum_is_not_at_the_state_of_its_feed():
    (unit,), (equilibrium,) = of("natural-gas-dew-points", "unit", "DEW1"), of("natural-gas-dew-points", "equilibrium", "DEW1")
    assert unit["temperature"] == [243.4, 300] and equilibrium["temperature"] == [243.4, 243.4]


def test_a_unit_gets_the_components_that_can_reach_it():
    # The splitting drum of the plant sees the products of the reactor, the compressor of the fresh gas does not.
    assert set(of("hda-chemcad", "unit", "K-2")[0]["components"]) == {"1333-74-0", "74-82-8"}
    assert "71-43-2" in of("hda-chemcad", "unit", "F-9")[0]["components"]
    # A feed of pure water in a flowsheet with three components.
    assert set(of("heating-nrtl", "unit", "H_water_400")[0]["components"]) == {"7732-18-5"}
    # The product of a reaction is not in the feed.
    assert "7664-41-7" in of("ammonia-equilibrium", "unit", "R450")[0]["components"]


def test_what_a_case_does_not_state_is_unknown():
    inner = of("two-stage-co2-membranes", "unit", "GM-1")[0]
    assert inner["temperature"] is None and inner["composition"] is None
    vessel, = of("vessel-thickness")
    assert (vessel["components"], vessel["methods"], vessel["temperature"], vessel["composition"]) == (None, None, None, None)
    # Names in a request are no registry numbers.
    bed, = of("ammonia-packed-bed")
    assert bed["components"] is None and bed["labels"] == ["h2", "n2", "nh3"]


def test_a_printed_temperature_replaces_the_starting_value_of_a_calculation():
    frost, = of("co2-frost-points")
    printed = [c["reference"] for r in CASES["co2-frost-points"]["runs"] for c in r["checks"]]
    assert frost["temperature"] == [min(printed), max(printed)]
    glycol, = of("glycol-boiling-points")
    pressures = [r["request"]["reboiler_pressure"] for r in CASES["glycol-boiling-points"]["runs"]]
    assert glycol["pressure"] == [min(pressures), max(pressures)]
    assert of("sour-water-sweq")[0]["pressure"] is None  # the partial pressures are the answer


def test_units_of_the_source_are_converted():
    absorber, = of("oil-absorber-232psia")
    assert absorber["pressure"][0] == pytest.approx(232 * 6894.757, rel=1e-3)


def test_a_component_without_a_registry_number_is_known_by_its_properties():
    a = {"id": "a", "name": "A", "user": {"molar_mass_kg_mol": 0.1}}
    assert component_key(a) == component_key({**a, "id": "b", "name": "B"}) != component_key({**a, "user": {"molar_mass_kg_mol": 0.2}})


def test_the_app_gets_the_same_index():
    request = {"cases": list(CASES.values()), "examples": EXAMPLES}
    assert evidence_index(request)["entries"] == ENTRIES
    assert json.loads(evidence_index_json(json.dumps(request))) == {"ok": True, "entries": json.loads(json.dumps(ENTRIES)), "issues": []}
