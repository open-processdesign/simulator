"""D992 request, project validity, and bounded partial results."""

import json
from pathlib import Path
import runpy

import pytest

from opd_engine.design import study
from opd_engine.models import load
from opd_engine.runtime import design_study_json

REPLAY = runpy.run_path(str(Path(__file__).resolve().parents[2] / "validation/t1539/replay.py"))
BRIEF = REPLAY["BRIEF"]


def test_zero_budget_preserves_both_projects():
    result = REPLAY["run"](max_solves=0)
    assert result["termination"] == "solve_budget"
    assert result["solves"] == 0
    assert result["distinct_cut_orders"]
    assert result["validation"] == "not_validated"
    assert [c["id"] for c in result["candidates"]] == ["direct", "indirect"]
    assert all(c["reason"] and c["cost"] is None for c in result["candidates"])


def test_stop_after_first_order_preserves_cost_and_comparison(monkeypatch):
    calls = 0
    simulate = study.ReferenceAdapter.simulate

    def counted(self, doc):
        nonlocal calls
        calls += 1
        return simulate(self, doc)

    monkeypatch.setattr(study.ReferenceAdapter, "simulate", counted)
    result = REPLAY["run"](stop=lambda: calls == 2)
    assert result["termination"] == "user"
    assert result["solves"] == calls == 2
    assert result["best_so_far"] == "direct"
    direct, indirect = result["candidates"]
    assert direct["status"] == "feasible"
    assert direct["product"]["capacity_mol_s"] == pytest.approx(BRIEF["capacity"], rel=0.005)
    assert direct["product"]["purity"] >= BRIEF["purity"]
    assert direct["cost"]["annual_total"] > 0
    assert direct["cost_verdict"]["status"] == "undecided"
    assert "Stabilizer" in direct["cost"]["capital_gaps"]
    assert direct["published_comparison"]["outlets"]["benzene"]["reference"] == 265
    assert indirect["status"] == "skipped" and indirect["reason"]
    assert direct["steps"]["material"]["solves"] == 2
    assert direct["steps"]["size_price"]["solves"] == 0


def test_invalid_brief_and_budget_refuse_without_solves():
    for request in ({"brief": BRIEF, "max_solves": True},
                    {"brief": BRIEF | {"capacity": 0}},
                    {"brief": BRIEF | {"cost_basis": {"currency": "USD", "year": 2025}}}):
        result = json.loads(design_study_json(json.dumps(request)))
        assert not result["ok"] and result["issues"]
        assert result["solves"] == 0


def test_time_budget_prevents_solve(monkeypatch):
    from itertools import count

    monkeypatch.setattr(study, "monotonic", count().__next__)
    result = REPLAY["run"](max_seconds=1)
    assert result["termination"] == "time_budget"
    assert result["solves"] == 0


def test_shortcut_replaces_both_cuts_with_existing_opd_columns():
    result = REPLAY["run"](max_solves=0)
    _, specs = study._hda_inputs(REPLAY["ROOT"] / "examples")
    for candidate in result["candidates"]:
        seed = candidate["document"] | {"results": {"streams": {}}}
        converted = study._columns(seed, candidate["id"], specs)
        assert load(converted)
        column = next(u for u in converted["units"] if u["id"] == "LiquidCut1")
        expected = ("benzene", "toluene") if candidate["id"] == "direct" else ("toluene", "biphenyl")
        assert column["type"] == "shortcut_column"
        assert (column["options"]["light_key"], column["options"]["heavy_key"]) == expected
        assert not [i for i in study.ReferenceAdapter().validate(converted) if i.severity == "error"]


def test_column_seed_uses_first_qualifying_reflux_and_separate_projects():
    from types import SimpleNamespace

    result = REPLAY["run"](max_solves=5)
    candidate = result["candidates"][0]
    seed = candidate["document"]
    _, specs = study._hda_inputs(REPLAY["ROOT"] / "examples")
    attempts = []

    class SeedBudget:
        def solve(self, doc):
            load(doc)
            column = next(u for u in doc["units"] if u["type"] == "distillation_column")
            feed = next(s for s in doc["streams"] if s["from"]["unit"] == "SeedFeed")
            expected = seed["results"]["streams"][feed["id"]]
            assert feed["state"]["mole_fractions"] == expected["mole_fractions"]
            reflux = column["specs"]["reflux_ratio"]["value"]
            attempts.append((column["id"], reflux))
            component = "benzene" if column["id"] == "LiquidCut1" else "toluene"
            purity = 0.99 if len(attempts) == 1 else 0.999
            states = {
                stream["id"]: {
                    **seed["results"]["streams"][stream["id"]],
                    "mole_fractions": {component: purity, "biphenyl": 1 - purity},
                }
                for stream in doc["streams"] if stream["from"]["unit"] == column["id"]
            }
            return SimpleNamespace(converged=True, document=doc | {"results": {"streams": states}})

    candidate["trials"] = []
    coupled = study._seed_columns(seed, candidate, specs, SeedBudget(), BRIEF)
    assert attempts == [("LiquidCut1", 1.25), ("LiquidCut1", 1.10), ("LiquidCut2", 1.25)]
    assert [t["status"] for t in candidate["trials"]] == ["rejected", "screened", "screened"]
    assert study._unit(coupled, "LiquidCut1")["specs"]["reflux_ratio"]["value"] == 1.10
    assert study._unit(coupled, "LiquidCut1")["specs"]["number_of_stages"]["value"] == 24
    assert all(t["solves"] == 1 for t in candidate["trials"])
