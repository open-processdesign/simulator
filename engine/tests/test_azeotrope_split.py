"""D994 tests through the runtime request and the reference flowsheet engine."""

import json
from pathlib import Path
import runpy

import pytest

from opd_engine.models import check_references, load
from opd_engine.runtime import azeotrope_split, azeotrope_split_json

CASES = runpy.run_path(str(Path(__file__).resolve().parents[2] / "validation/t1519/replay.py"))
FORM_REQUESTS = json.loads(Path(CASES["ROOT"], "validation/t1519/form-requests.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("mode", ["extractive", "decanter"])
def test_form_screen_and_solve_replay(mode):
    doc, _ = CASES[f"{mode}_case"]()
    request = FORM_REQUESTS[mode]
    screen = json.loads(azeotrope_split_json(json.dumps(doc), json.dumps(request)))
    assert screen["status"] == "candidate", screen["issues"]
    assert "results" not in screen["document"]
    answer = json.loads(azeotrope_split_json(json.dumps(doc), json.dumps({**request, "solve": True})))
    assert answer["status"] == "solved", answer["issues"]
    assert answer["validation"] == "not_validated"
    assert len(answer["products"]) == 2
    assert all(product[metric]["value"] + 5e-6 >= request[metric]
               for product in answer["products"].values() for metric in ("purity", "recovery"))
    assert answer["solved_recycle"]["value"] > 0
    assert not check_references(load(answer["document"]))


def test_extractive_screen_generates_two_columns_and_closed_solvent_path():
    doc, req = CASES["extractive_case"]()
    req["solve"] = False
    result = azeotrope_split(doc, req)
    assert result["status"] == "candidate", result["issues"]
    assert result["validation"] == "not_validated"
    assert len(result["evidence"]["curves"]) >= 2
    candidate = result["document"]
    assert "results" not in candidate
    assert not check_references(load(candidate))
    streams = {s["id"]: s for s in candidate["streams"]}
    assert streams["Transfer"]["from"] == {"unit": "C1", "port": "bottom"}
    assert streams["Recycle"]["to"] == {"unit": "MIX", "port": "in2"}
    assert streams["Solvent"]["to"] == {"unit": "C1", "port": "in2"}
    assert streams["P2"]["from"] == {"unit": "C2", "port": "top"}
    json.dumps(result, allow_nan=False)


def test_decanter_uses_opposite_residue_branches_and_solves():
    doc, req = CASES["decanter_case"]()
    snapshot = json.dumps(doc, sort_keys=True)
    result = azeotrope_split(doc, req)
    assert result["status"] == "solved", result["issues"]
    assert result["validation"] == "not_validated"
    a = result["evidence"]["azeotrope_fraction"]["value"]
    split = result["evidence"]["cooled_azeotrope"]
    assert split["heavy_key_fraction"]["value"] < a < split["light_key_fraction"]["value"]
    assert all(p["recovery"]["value"] >= req["recovery"] for p in result["products"].values())
    assert all(abs(item["residual"]["value"]) <= item["limit"]["value"]
               for unit in result["component_balances"].values() for item in unit.values())
    assert not check_references(load(result["document"]))
    assert json.dumps(doc, sort_keys=True) == snapshot
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize(("patch", "reason"), [
    ({"decanter_temperature": 380}, "decanter_not_subcooled"),
    ({"pressure": 9999}, "invalid_input"),
    ({"key": "missing"}, "invalid_input"),
    ({"mode": "automatic"}, "invalid_input"),
])
def test_refusals_never_call_solver(monkeypatch, patch, reason):
    import opd_engine.synthesis.azeotrope_split as module

    def fail(*_args, **_kwargs):
        pytest.fail("A refused screen must end before the flowsheet solver.")

    monkeypatch.setattr(module.ReferenceAdapter, "simulate", fail)
    doc, req = CASES["decanter_case"]()
    result = azeotrope_split(doc, {**req, **patch})
    assert not result["ok"]
    assert result["reason"] == reason
    assert "document" not in result


def test_missing_pair_cannot_support_a_design():
    doc, req = CASES["decanter_case"]()
    doc["components"][0].update(name="Helium", cas="7440-59-7")
    doc["thermo"]["binary_parameters"] = []
    result = azeotrope_split(doc, req)
    assert result["reason"] == "missing_pair_data"
    assert "document" not in result



def test_extractive_loop_solves_with_explicit_makeup():
    doc, req = CASES["extractive_case"]()
    result = azeotrope_split(doc, req)
    assert result["status"] == "solved", result["issues"]
    assert result["products"]["et"]["purity"]["value"] > 0.99
    assert abs(result["solvent_loss"]["makeup_minus_loss"]["value"]) <= 1e-4 * req["makeup_rate"]
    assert result["solved_recycle"]["value"] == pytest.approx(req["recycle_rate"])
    assert not check_references(load(result["document"]))
    json.dumps(result, allow_nan=False)


def test_decanter_reversed_component_order_and_doubled_feed():
    doc, req = CASES["decanter_case"]()
    base = azeotrope_split(doc, req)
    doc["components"].reverse()
    req["feed"]["molar_flow"]["value"] *= 2
    doubled = azeotrope_split(doc, req)
    assert doubled["status"] == "solved", doubled["issues"]
    for cid, product in base["products"].items():
        scaled = doubled["products"][cid]
        assert scaled["molar_flow"]["value"] == pytest.approx(2 * product["molar_flow"]["value"], rel=1e-7)
        assert scaled["purity"]["value"] == pytest.approx(product["purity"]["value"], abs=1e-7)
