"""Which published cases speak about a solved flowsheet (T1401, rule in D901)."""

import copy
import json
from functools import cache

import pytest

pytest.importorskip("thermo")

from test_evidence_ranges import CASES, ENTRIES, EXAMPLES

from opd_engine.evidence.match import match, summary
from opd_engine.runtime import evidence_match, evidence_match_json, simulate

FLOWSHEETS = sorted(n for n, c in CASES.items() if c["kind"] == "flowsheet")


@cache
def solved(name):
    case = CASES[name]
    doc = copy.deepcopy(case.get("document") or EXAMPLES[case["example"]])
    doc["thermo"]["package"] = case.get("package", doc["thermo"]["package"])
    answer = simulate(doc)
    assert answer["converged"]
    return answer["document"]


def item(rows, unit, subject="unit"):
    return next(r for r in rows if r["unit"] == unit and r["subject"] == subject)


def drum(package="PR", components=(("benzene", "71-43-2"), ("toluene", "108-88-3")), x=(0.5, 0.5), T=365.0, P=101325.0, **thermo):
    doc = {"format": "opd-flowsheet", "version": "0.1", "name": "drum", "thermo": {"package": package, **thermo},
           "components": [{"id": n, "name": n, "cas": cas} for n, cas in components],
           "units": [{"id": "IN", "type": "feed"}, {"id": "F", "type": "flash", "specs": {"temperature": {"value": T, "unit": "K"}, "pressure": {"value": P, "unit": "Pa"}}},
                     {"id": "V", "type": "product"}, {"id": "L", "type": "product"}],
           "streams": [{"id": "S1", "from": {"unit": "IN", "port": "out"}, "to": {"unit": "F", "port": "in"},
                        "state": {"temperature": {"value": T, "unit": "K"}, "pressure": {"value": P, "unit": "Pa"}, "molar_flow": {"value": 1.0, "unit": "mol/s"},
                                  "mole_fractions": dict(zip([n for n, _ in components], x, strict=True))}},
                       {"id": "S2", "from": {"unit": "F", "port": "vapor"}, "to": {"unit": "V", "port": "in"}},
                       {"id": "S3", "from": {"unit": "F", "port": "liquid"}, "to": {"unit": "L", "port": "in"}}]}
    answer = simulate(doc)
    assert answer["converged"], answer["issues"]
    return answer["document"]


ETHANOL_WATER = (("ethanol", "64-17-5"), ("water", "7732-18-5"))


@pytest.mark.parametrize("name", FLOWSHEETS)
def test_the_flowsheet_of_a_case_finds_its_case(name):
    doc = solved(name)
    rows = match(doc, ENTRIES)
    compared = {e["unit"] for e in ENTRIES if e["case"] == name and e["subject"] == "unit"}
    for unit in compared:
        found = item(rows, unit)
        assert found["verdict"] == "covered" and found["cases"][0]["own"] and found["cases"][0]["case"] == name
    # After a change that has no influence on what the unit is, the case is still found, now with what it differs by or leaves open.
    changed = copy.deepcopy(doc)
    changed["components"].append({"id": "unused", "name": "Argon", "cas": "7440-37-1"})
    for unit in compared:
        case = next(c for c in item(match(changed, ENTRIES), unit)["cases"] if c["case"] == name)
        assert not case["own"] and not {"method", "parameters"} & {d["what"] for d in case["differences"]}


def test_a_component_that_no_case_has_is_no_evidence():
    rows = match(drum(components=(("benzene", "71-43-2"), ("styrene", "100-42-5"))), ENTRIES)
    assert {r["verdict"] for r in rows} == {"none"}
    assert all(r["without_case"] == ["styrene"] and r["cases"] == [] for r in rows)


def test_a_drum_inside_the_measured_range_is_covered():
    found = item(match(drum("NRTL", ETHANOL_WATER, (0.4, 0.6), T=353.5, P=101300.0), ENTRIES), "F", "equilibrium")
    assert found["verdict"] == "covered"
    assert (found["cases"][0]["case"], found["cases"][0]["evidence"], found["cases"][0]["own"]) == ("ethanol-water-1atm", "experiment", False)


def differences(rows, case, unit="F", subject="equilibrium"):
    found = next(c for c in item(rows, unit, subject)["cases"] if c["case"] == case)
    return {d["what"]: d for d in found["differences"]}


def test_every_difference_is_named_with_both_sides():
    far = differences(match(drum("NRTL", ETHANOL_WATER, (0.4, 0.6), T=385.0, P=303975.0), ENTRIES), "ethanol-water-1atm")
    assert set(far) == {"temperature", "pressure"}
    assert far["pressure"]["case"] == [101300, 101300] and far["pressure"]["here"] == [303975, 303975]
    dilute = differences(match(drum("NRTL", ETHANOL_WATER, (0.01, 0.99), T=371.5, P=101300.0), ENTRIES), "ethanol-water-1atm")
    assert "composition" in dilute
    own = {"binary_parameters": [{"i": "ethanol", "j": "water", "name": "nrtl_b", "value": 10.0, "source": "user"}]}
    entered = differences(match(drum("NRTL", ETHANOL_WATER, (0.4, 0.6), T=354.0, P=101300.0, **own), ENTRIES), "ethanol-water-1atm")
    assert entered["parameters"]["here"] == [["pair", "64-17-5", "7732-18-5", "nrtl_b", 10.0]] and entered["parameters"]["case"] == []


def test_an_equilibrium_calculated_with_another_method_is_no_evidence_but_a_hint():
    found = item(match(drum("REGULAR", (("methanol", "67-56-1"), ("acetonitrile", "75-05-8")), T=338.5), ENTRIES), "F", "equilibrium")
    assert found["verdict"] == "none" and found["without_case"] == [] and "NRTL" in found["other_methods"]


def test_a_mixture_shows_which_of_its_pairs_were_measured():
    three = (("propane", "74-98-6"), ("butane", "106-97-8"), ("pentane", "109-66-0"))
    found = item(match(drum("LKP", three, (0.3, 0.3, 0.4), T=320.0, P=600000.0), ENTRIES), "F", "equilibrium")
    pairs = {frozenset(p["names"]): p["cases"] for p in found["pairs"]}
    assert found["verdict"] == "none" and len(pairs) == 3
    assert pairs[frozenset({"propane", "butane"})] == ["propane-butane-273k", "propane-butane-313k"]
    assert pairs[frozenset({"propane", "pentane"})] == pairs[frozenset({"butane", "pentane"})] == []


def test_the_stages_of_a_column_count_as_conditions():
    doc = solved("depropanizer-24-stages")
    stages = doc["results"]["profiles"]["U"]["series"]
    found = item(match(doc, ENTRIES), "U", "equilibrium")
    assert found["temperature"] == pytest.approx([min(stages["temperature"]["values"]), max(stages["temperature"]["values"])], abs=0.5)
    propane = [max(max(stages[f"{side}_c3"]["values"]) for side in "xy"), found["composition"]["74-98-6"][1]]
    assert propane[1] >= propane[0]


def test_every_verdict_follows_from_the_facts():
    for name in ("hda-chemcad", "dwsim-heater-valve-drum", "two-stage-co2-membranes"):
        rows = match(solved(name), ENTRIES)
        for r in rows:
            clean = any(not c["differences"] and not c["unknown"] for c in r["cases"])
            assert r["verdict"] == ("covered" if clean else "partly" if r["cases"] else "none")
            assert not r["without_case"] or not r["cases"]
        counts = summary(rows)
        assert sum(map(sum, (c.values() for c in counts.values()))) == len(rows)


def test_the_app_gets_the_same_answer_and_is_told_to_solve_first():
    doc = solved("dwsim-heater-valve-drum")
    answer = evidence_match(doc, {"entries": ENTRIES})
    assert answer["ok"] and answer["items"] == match(doc, ENTRIES)
    assert json.loads(evidence_match_json(json.dumps(doc), json.dumps({"entries": ENTRIES})))["counts"] == answer["counts"]
    unsolved = {k: v for k, v in doc.items() if k != "results"}
    assert [i["code"] for i in evidence_match(unsolved, {"entries": ENTRIES})["issues"]] == ["evidence_need_results"]
