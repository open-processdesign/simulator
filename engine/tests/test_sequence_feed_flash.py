"""D985 phase gate, topology and backwards compatibility."""
from copy import deepcopy
import hashlib
import json

import pytest

from opd_engine import runtime
from opd_engine.synthesis.contract import FeedFlashResult, Rigorous
from opd_engine.synthesis.evaluate import _design
from opd_engine.synthesis.feed_flash import _linked_document, study_flash
from opd_engine.synthesis.sequences import generate
from test_sequence_feeds_and_groups import d984_case
from test_sequences import SCHEMA


def gas_case(vf):
    ids = ["propane", "pentane", "hexane"]
    document = {"name": "D985 alkanes", "thermo": {"package": "PR"},
                "components": [{"id": c, "name": c, "cas": cas}
                               for c, cas in zip(ids, ("74-98-6", "109-66-0", "110-54-3"))]}
    request = {"feed": {"pressure": {"value": 500000, "unit": "Pa"},
                       "molar_flow": {"value": 100, "unit": "mol/s"},
                       "vapor_fraction": {"value": vf, "unit": "1"},
                       "mole_fractions": dict.fromkeys(ids, 1 / 3)},
               "targets": [{"component": c, "purity": 0.95, "recovery": 0.95} for c in ids],
               "feed_flash": {}}
    return document, request


@pytest.mark.parametrize("vf, expected", [(0.02, "offered"), (0.005, "refused"), (0, "refused")])
def test_phase_gate(vf, expected):
    doc, request = gas_case(vf)
    generated = runtime.distillation_sequences(doc, request)
    assert generated["ok"], generated["issues"]
    screened = runtime.screen_sequences(generated["comparison"])
    assert screened["ok"], screened["issues"]
    direct, indirect = screened["comparison"]["candidates"]
    assert direct["feed_flash"]["status"] == expected
    assert indirect["feed_flash"]["issues"] == ["requires_direct_light_cut"]
    assert direct["validation"] == indirect["validation"] == "not_validated"
    if expected == "offered":
        figures = {f["quantity"]: f["value"] for f in direct["feed_flash"]["figures"]}
        assert figures["vapor_fraction"] == pytest.approx(vf, abs=1e-6)
        assert figures["light_enrichment"] >= 1.25


def test_fixed_equal_pressure_required():
    doc, request = gas_case(0.02)
    request["pressure"] = 400000
    assert not runtime.distillation_sequences(doc, request)["ok"]


def test_flash_routes_both_phases_to_adjacent_column_trays():
    comparison = generate(*gas_case(0.02))
    candidate = comparison.candidates[0]
    baseline = _design(candidate, comparison.problem)
    linked = _linked_document(candidate, comparison.problem, Rigorous(document=baseline))
    SCHEMA.validate(linked)
    assert not runtime.validate(linked)
    streams = {s["id"]: s for s in linked["streams"]}
    assert streams["FLASH-VAPOR"]["to"] == {"unit": "T-1", "port": "in2"}
    assert streams["FLASH-LIQUID"]["to"] == {"unit": "T-1", "port": "in"}
    assert all(streams[s["id"]] == s for s in baseline["streams"] if s["id"] in candidate.products.values())
    specs = next(u["specs"] for u in linked["units"] if u["id"] == "T-1")
    assert specs.pop("feed_stage_in2")["value"] == specs["feed_stage"]["value"] - 1
    assert specs == next(u["specs"] for u in baseline["units"] if u["id"] == "T-1")


def test_flash_refuses_a_vapor_feed_to_the_total_condenser(monkeypatch):
    comparison = generate(*gas_case(0.02))
    offered = FeedFlashResult(status="offered")
    candidate = comparison.candidates[0].model_copy(update={"feed_flash": offered})
    document = _design(candidate, comparison.problem)
    first = next(u for u in document["units"] if u["id"] == "T-1")
    first["specs"]["feed_stage"]["value"] = 2
    baseline = Rigorous(document=document).model_copy(update={"status": "solved"})
    monkeypatch.setattr("opd_engine.synthesis.feed_flash._gate", lambda *_: offered)
    result = study_flash(candidate, comparison.problem, baseline)
    assert result.status == "refused"
    assert result.issues == ["no_vapor_feed_tray_above_liquid"]


def test_legacy_payload():
    document, request = d984_case()
    document["name"] = "D984 alkanes"
    generated = runtime.distillation_sequences(document, request)
    screened = runtime.screen_sequences(generated["comparison"])
    assert generated["ok"] and screened["ok"]
    payload = json.dumps(generated, sort_keys=True, separators=(",", ":")).encode()
    assert hashlib.sha256(payload).hexdigest() == "ac87630e4feaa3e28686db8da2efb9961788d8b65e93d236931ca5b960ca2ff4"
    before, after = (r["comparison"]["candidates"] for r in (generated, screened))
    for original, row in zip(before, after, strict=True):
        assert "feed_flash" not in row
        assert row["id"] == original["id"]
        assert row["document"] == original["document"]
    equivalent = deepcopy(request)
    equivalent["feed_flash"] = None
    explicit_null = runtime.distillation_sequences(document, equivalent)
    assert explicit_null == generated
    assert runtime.screen_sequences(explicit_null["comparison"]) == screened
