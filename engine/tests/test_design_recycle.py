"""D986 topology, numerical closure and independent sharp HDA balance."""

import json
import runpy
from pathlib import Path

import pytest

from opd_engine.design.changes import same_structure
from opd_engine.runtime import recycle_candidates, recycle_candidates_json

REPLAY = runpy.run_path(str(Path(__file__).resolve().parents[2] / "validation/t1535/replay.py"))


def test_hda_known_structure_is_one_of_two_solvable_candidates():
    request = REPLAY["hda_request"]()
    before = json.dumps(request)
    result = recycle_candidates(request)
    assert result["ok"] and result["issues"] == []
    assert json.dumps(request) == before
    direct, indirect = result["candidates"]
    assert [direct["id"], indirect["id"]] == ["direct", "indirect"]
    known = REPLAY["known_hda"](request)
    assert same_structure(direct["document"], known)
    assert not same_structure(indirect["document"], known)
    assert direct["decisions"]["liquid_recycle"] == ["toluene"]
    assert direct["decisions"]["removed_condensable_byproducts"] == ["biphenyl"]
    assert direct["validation"] == "not validated"
    for candidate in (direct, indirect):
        REPLAY["solve"](request, candidate["document"])


def test_sharp_candidate_reproduces_published_material_balance_through_json_api():
    request = REPLAY["hand_request"]()
    result = json.loads(recycle_candidates_json(json.dumps(request)))
    assert result["ok"]
    document = result["candidates"][0]["document"]
    assert next(u["type"] for u in document["units"] if u["id"] == "PhaseSplit") == "component_splitter"
    case = REPLAY["solve"](request, document)
    REPLAY["sharp_comparison"](case)


def test_one_reaction_yields_one_liquid_cut():
    request = REPLAY["hda_request"]()
    request["reactions"].pop()
    request["roles"].pop("biphenyl")
    request["components"].pop()
    for feed in ("gas_feed", "liquid_feed"):
        request[feed]["mole_fractions"].pop("biphenyl")
    request["thermo"]["binary_parameters"] = [
        pair for pair in request["thermo"]["binary_parameters"] if "biphenyl" not in (pair["i"], pair["j"])
    ]
    result = recycle_candidates(request)
    assert result["ok"]
    [candidate] = result["candidates"]
    assert candidate["decisions"]["first_liquid_cut"] == [["benzene"], ["toluene"]]
    assert candidate["decisions"]["removed_condensable_byproducts"] == []


@pytest.mark.parametrize(("change", "reason"), [
    (lambda r: r.update(purge_fraction=0.0), "purge_fraction"),
    (lambda r: r.update(purge_fraction=float("nan")), "purge_fraction"),
    (lambda r: r.update(separator_temperature=1000.0), "colder separator"),
    (lambda r: r["gas_feed"]["molar_flow"].update(value=1.0), "stoichiometric demand"),
    (lambda r: r["roles"]["methane"].update(valuable=True), "separate recovery"),
    (lambda r: r["roles"]["methane"].update(light=False), "condensable groups"),
    (lambda r: r["reactions"][0]["stoichiometry"].update(hydrogen=-1.1), "conserve each element"),
    (lambda r: r["reactions"][0].update(reversible=True), "irreversible primary reaction"),
    (lambda r: r["gas_feed"]["molar_flow"].update(unit="kmol/h"), "explicit SI states"),
])
def test_unsupported_inputs_identify_the_limitation(change, reason):
    request = REPLAY["hda_request"]()
    change(request)
    result = recycle_candidates(request)
    assert not result["ok"] and result["candidates"] == []
    assert reason in result["issues"][0]["reason"]
