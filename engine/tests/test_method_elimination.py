"""Methods that are left out, and why (T1415)."""

import json
import re
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from test_method_parameters import CAS, doc

from opd_engine import runtime
from opd_engine.methods import catalogue, elimination as module
from opd_engine.methods.parameters import _Data
from opd_engine.methods.variant import draft
from opd_engine.models import load

CAS.update(carbon_dioxide="124-38-9", butane="106-97-8", cyclohexane="110-82-7", dimethyl_ether="115-10-6")
QUICK = ["IDEAL", "PR", "SRK", "NRTL", "WILSON", "UNIQUAC", "UNIFAC_DORTMUND", "REGULAR", "GRAYSON"]


def answer(flowsheet, methods=QUICK, **request):
    """All methods are judged; only `methods` are asked for their phase behaviour, to save time."""
    found = runtime.method_behaviour(flowsheet, {"methods": list(methods)})
    result = runtime.eliminate_methods(flowsheet, {"behaviour": found["methods"], **request})
    assert result["ok"], result
    return result


def reasons(result):
    return {m["method"]: [r["code"] for r in m["reasons"]] for m in result["methods"]}


def test_water_and_butanol():
    """All fitted methods give a second liquid, but no measured solubility says so: Wilson is warned of, Raoult's law has no azeotrope."""
    result = answer(doc("water", "butanol"))
    (fact,) = result["facts"]
    assert fact["split"] is None and fact["azeotrope"] is True and fact["likely_split"] == ["NRTL", "UNIQUAC", "UNIFAC_DORTMUND"]
    why = reasons(result)
    assert why["IDEAL"] == ["no_azeotrope"] and not why["WILSON"] and not why["NRTL"] and not why["UNIQUAC"]
    cautions = {m["method"]: [c["code"] for c in m["cautions"]] for m in result["methods"]}
    assert "second_liquid_likely" in cautions["WILSON"] and "second_liquid_likely" not in cautions["NRTL"]
    assert result["conclusion"] == "remaining" and result["open"] == []


def test_a_measured_solubility_makes_the_second_liquid_a_fact():
    result = answer(doc("water", "benzene"))
    (fact,) = result["facts"]
    assert fact["split"] is True and fact["solubility"]["x"] < module.SPARING
    wilson = next(m for m in result["methods"] if m["method"] == "WILSON")
    (reason,) = [r for r in wilson["reasons"] if r["code"] == "one_liquid"]
    assert catalogue()["sources"][reason["source"]]["text"].startswith("Wilson")


def test_ethanol_and_water():
    """Peng–Robinson has no k_ij for the pair and splits a mixture that mixes completely; Raoult's law has no azeotrope."""
    why = reasons(answer(doc("ethanol", "water")))
    assert why["PR"] == why["SRK"] == ["false_second_liquid"] and why["IDEAL"] == ["no_azeotrope"]
    assert not any(why[m] for m in ("NRTL", "WILSON", "UNIQUAC", "UNIFAC_DORTMUND"))


def test_doubt_leaves_nothing_out():
    """NRTL and UNIQUAC split hexane and ethanol, Dortmund UNIFAC does not: the second liquid stays open, the azeotrope is known."""
    result = answer(doc("hexane", "ethanol"))
    (fact,) = result["facts"]
    assert fact["split"] is None and fact["azeotrope"] is True
    why = reasons(result)
    assert not why["WILSON"] and not why["NRTL"] and why["IDEAL"] == ["no_azeotrope"]


def test_alike_components_keep_every_method_that_has_their_data():
    result = answer(doc("benzene", "toluene"))
    assert set(sum(reasons(result).values(), [])) == {"no_data"}


def test_gases_need_henrys_law_or_an_equation_of_state():
    result = answer(doc("water", "hydrogen", "carbon_dioxide"))
    why = reasons(result)
    assert "supercritical" in why["UNIQUAC"] and "supercritical" in why["IDEAL"] and not why["NRTL"] and not why["PR"]
    nrtl = next(m for m in result["methods"] if m["method"] == "NRTL")
    assert {"code": "henry", "source": "opd_engine", "components": ["carbon_dioxide", "hydrogen"]} in nrtl["cautions"]
    assert result["conclusion"] == "nothing_known" and {f["why_open"] for f in result["open"]} == {"gas"}


def test_salts_leave_pitzer_only():
    why = reasons(answer(doc("water", "salt")))
    assert [m for m, codes in why.items() if not codes] == ["PITZER"]


def test_nothing_remains_is_said():
    assert answer(doc("water", "salt", "ethanol"))["conclusion"] == "none_remains"


def test_petroleum_and_bonding():
    cut = {"id": "cut", "name": "cut", "petroleum": {"normal_boiling_point": 400.0, "specific_gravity": .8}}
    flowsheet = {"components": [cut, *doc("hexane")["components"]], "thermo": {"package": "PR"}}
    result = runtime.eliminate_methods(flowsheet, {"behaviour": []})
    if result["ok"]:  # the pure data of a cut may be refused; then the answer says so
        assert {m for m, codes in reasons(result).items() if "no_petroleum" not in codes} <= {"PR", "SRK", "GERG2008", "IAPWS97", "PITZER"}
    why = reasons(answer(doc("methanol", "water"), ["IDEAL", "NRTL", "REGULAR"]))
    assert "no_association" in why["LKP"] and "nonpolar_only" in why["REGULAR"]


def test_families_are_those_of_the_suggestion():
    names = ["water", "hydrogen", "methane", "carbon_dioxide", "hexane", "ethanol", "acetone", "acetic_acid", "salt", "dimethyl_ether"]
    of = module.families(_Data(load(draft(doc(*names)))))
    assert of == {"water": {"water"}, "hydrogen": {"light_gas"}, "methane": {"light_gas"}, "carbon_dioxide": {"light_gas"}, "hexane": {"hydrocarbon"},
                  "ethanol": {"polar", "associating"}, "acetone": {"polar"}, "acetic_acid": {"polar", "associating", "acid"}, "salt": {"electrolyte"},
                  "dimethyl_ether": {"polar"}}


def test_reasons_and_cautions_have_a_source_and_no_score():
    result = answer(doc("ethanol", "water", "benzene"))
    text = json.dumps(result).lower()
    assert not any(word in text for word in ("score", "confidence", "rank"))
    for m in result["methods"]:
        assert m["verdict"] == ("left_out" if m["reasons"] else "remains")
        assert all(r["source"] in catalogue()["sources"] for r in m["reasons"] + m["cautions"])
    assert [m["method"] for m in result["methods"]] == list(catalogue()["methods"])


def test_the_method_of_an_example_is_never_left_out():
    """The examples are checked against measurements, textbooks or other simulators with the method they use."""
    folder = Path(__file__).resolve().parents[2] / "examples"
    for name in ("butanol-water-decanter", "methanol-water-column-nrtl", "benzene-toluene-column", "hda-benzene-plant-template", "acetone-absorber-stripper"):
        flowsheet = json.loads((folder / f"{name}.opd.json").read_text(encoding="utf-8"))
        own = flowsheet["thermo"]["package"]
        why = reasons(answer(flowsheet, dict.fromkeys(["NRTL", "UNIQUAC", "UNIFAC_DORTMUND", own])))
        assert not why[own], (name, own, why[own])


@pytest.mark.parametrize("flowsheet, request_", [({"components": 3}, {}), (doc("water"), {"behaviour": 3}), (doc("water"), {"behaviour": [{"method": "X"}]}),
                                                 (doc("water"), {"methods": ["X"]}), (doc("water", "ethanol"), {"behaviour": [{"method": "PR", "pairs": [{}]}]})])
def test_bad_input_is_an_answer(flowsheet, request_):
    result = runtime.eliminate_methods(flowsheet, request_)
    assert not result["ok"] and result["issues"]


@pytest.mark.parametrize("call", ["method_parameters", "method_behaviour", "eliminate_methods"])
def test_the_page_gets_the_same_answer_as_text(call):
    request_ = {"methods": ["NRTL", "IDEAL"]}
    flowsheet = doc("ethanol", "water", package="NRTL")
    text = json.loads(getattr(runtime, f"{call}_json")(json.dumps(flowsheet), json.dumps(request_)))
    answer_ = json.loads(json.dumps(getattr(runtime, call)(flowsheet, request_)))
    assert text["ok"] and text == answer_


def test_the_site_has_a_text_for_every_code():
    root = Path(__file__).resolve().parents[2]
    texts = json.loads((root / "web/locales/tools.json").read_text(encoding="utf-8"))["method_search"]
    source = (root / "engine/opd_engine/methods/elimination.py").read_text(encoding="utf-8")
    methods = catalogue()["methods"].values()
    codes = {limit["code"] for m in methods for limit in m["limits"]} | set(re.findall(r'"code": "(\w+)"', source))
    codes |= {"estimated_pair", "completed_pair"}
    codes -= {"listed_components"}  # said as missing data
    assert codes == set(texts["codes"])
    assert {n for m in methods for n in m["needs"]} | {"solubility_parameter"} == set(texts["needs"])
    assert set(re.findall(r'"why_open": "(\w+)"', source)) | {"gas", "unfinished", "failed"} == set(texts["why_open"])
