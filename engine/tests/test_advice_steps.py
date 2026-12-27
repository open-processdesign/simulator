"""Rules for utilities and unnecessary steps (T1428, D911)."""

import copy
import json

import pytest

pytest.importorskip("thermo")

from test_advice_pressure import advice, line, q
from test_evidence_ranges import ROOT

from opd_engine.runtime import simulate, try_advice, validate


def example(name):
    return simulate(json.loads((ROOT / "examples" / f"{name}.opd.json").read_text(encoding="utf-8")))["document"]


def duty(doc, unit):
    return doc["results"]["units"][unit]["duty"]["value"]


def test_cooling_water_takes_the_first_part_of_a_cold_cooler():
    doc = line("nitrogen", 500.0, 1e6, 1000.0, ("E-1", "heater", {"temperature": (285.0, "K")}))
    found = advice(doc, "one_utility_level")
    # Cooling water comes at 30 °C and keeps 10 K, so it reaches 40 °C.
    assert found["values"]["split_temperature"]["value"] == pytest.approx(313.15)
    assert found["values"]["cheaper_share"]["value"] == pytest.approx((500 - 313.15) / (500 - 285))
    answer = try_advice(doc, {"change": found["change"]})
    new = answer["document"]
    assert duty(new, "ADD-1") + duty(new, "E-1") == pytest.approx(duty(doc, "E-1"), rel=1e-6)
    # By hand: the part above 40 °C costs 0.354 instead of 7.89 (refrigeration) USD/GJ, for 8000 h.
    saved = -duty(new, "ADD-1") * 8000 * 3600 * (7.89 - 0.354) / 1e9
    assert -answer["figures"]["running_cost"]["difference"] == pytest.approx(saved, rel=1e-3)
    assert -found["estimate"]["running_cost"]["value"] == pytest.approx(saved, rel=0.03)
    assert answer["outcome"] == "better" and answer["added"][0]["type"] == "heater"
    assert new["results"]["streams"]["S1"]["temperature"]["value"] == pytest.approx(285.0)
    # Between 40 and 20 °C refrigerated water is still cheaper than a refrigerant.
    assert advice(new, "one_utility_level")["values"]["split_temperature"]["value"] == pytest.approx(293.15)


def test_a_cooler_that_needs_its_utility_throughout_is_left_alone():
    assert advice(line("nitrogen", 300.0, 1e6, 1000.0, ("E-1", "heater", {"temperature": (285.0, "K")})), "one_utility_level") is None
    assert advice(line("nitrogen", 300.0, 1e6, 1000.0, ("E-1", "heater", {"temperature": (400.0, "K")})), "one_utility_level") is None  # the cheapest steam already


def test_heating_and_cooling_again():
    doc = line("water", 300.0, 5e5, 100.0, ("H-1", "heater", {"temperature": (350.0, "K"), "pressure_drop": (2e4, "Pa")}), ("H-2", "heater", {"temperature": (320.0, "K"), "pressure_drop": (1e4, "Pa")}))
    found = advice(doc, "heated_then_cooled")
    assert found["units"] == ["H-1", "H-2"]
    answer = try_advice(doc, {"change": found["change"]})
    new = answer["document"]
    assert [u["id"] for u in new["units"]] == ["F", "H-2", "P"]
    assert duty(new, "H-2") == pytest.approx(duty(doc, "H-1") + duty(doc, "H-2"), rel=1e-4)
    old_end, new_end = (d["results"]["streams"][s["id"]] for d in (doc, new) for s in d["streams"] if s["to"]["unit"] == "P")
    for name in ("temperature", "pressure", "molar_flow"):
        assert new_end[name]["value"] == pytest.approx(old_end[name]["value"])
    assert answer["outcome"] == "better"
    both = line("water", 300.0, 5e5, 100.0, ("H-1", "heater", {"temperature": (320.0, "K")}), ("H-2", "heater", {"temperature": (350.0, "K")}))
    assert advice(both, "heated_then_cooled") is None


def test_a_unit_without_effect_and_one_that_is_needed():
    doc = line("water", 300.0, 5e5, 100.0, ("V-1", "valve", {"pressure_drop": (0.0, "Pa")}), ("V-2", "valve", {"pressure_drop": (1e5, "Pa")}))
    found = advice(doc, "no_effect")
    assert found["units"] == ["V-1"]
    answer = try_advice(doc, {"change": found["change"]})
    assert answer["outcome"] == "simpler" and advice(answer["document"], "no_effect") is None
    assert not [i for i in validate({k: v for k, v in answer["document"].items() if k != "results"}) if i["severity"] == "error"]


def test_a_unit_that_other_parts_of_the_file_name_is_not_removed():
    doc = copy.deepcopy(line("water", 300.0, 5e5, 100.0, ("V-1", "valve", {"pressure_drop": (0.0, "Pa")})))
    doc["study"] = {"sensitivity": {"variable": {"kind": "unit", "id": "V-1", "field": "pressure_drop"}, "values": [q(0.0, "Pa")["value"]], "observe": []}}
    answer = try_advice(doc, {"change": [{"op": "remove", "unit": "V-1"}]})
    assert not answer["ok"] and "V-1" in answer["issues"][0]["params"]["reason"]


def test_the_acetone_example_solves_with_two_coolers():
    doc = example("acetone-absorber-stripper")  # needed T1452
    answer = try_advice(doc, {"change": advice(doc, "one_utility_level")["change"]})
    assert answer["outcome"] == "better" and all(p["kept"] for p in answer["products"])
