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


def test_coupled_start_after_a_purge_change_closes_the_whole_loop():
    # Sharp cuts stand in for the columns here: the start values must be the solution, whatever makes the split.
    candidate = REPLAY["run"](max_solves=2)["candidates"][0]
    doc = candidate["document"]
    purge = study._unit(doc, "Bleed")["specs"]["split_out1"]
    assert purge["value"] == 0.15
    purge["value"] = 0.16
    budget = study._Budget(study._Request(brief=BRIEF), None)
    start = study._couple(doc, budget, 40)
    assert budget.count <= 2 * study._COUPLING_PASSES
    passes = []
    adapter = study.ReferenceAdapter(max_iterations=3, tolerance=1e-7)
    adapter.recorder = lambda *_: passes.append(1)
    solved = adapter.simulate(start)
    assert solved.converged and len(passes) <= 3
    plain = study.ReferenceAdapter(tolerance=1e-9).simulate(study._warm(doc))
    for sid, state in plain.document["results"]["streams"].items():
        assert solved.document["results"]["streams"][sid]["molar_flow"]["value"] == pytest.approx(
            state["molar_flow"]["value"], rel=1e-5, abs=1e-5)


@pytest.mark.parametrize("cost, points, best", [
    (lambda p: 5.0 - p, [0.15, 0.16, 0.17], 0.17),
    (lambda p: (p - 0.157) ** 2, [0.15, 0.16, 0.17, 0.157], 0.157),
    (lambda p: (p - 0.1384) ** 2, [0.15, 0.16, 0.14, 0.13, 0.1384], 0.1384),
    (lambda p: None if p == 0.16 else p, [0.15, 0.16, 0.14, 0.13], 0.13),
])
def test_purge_search_with_columns_steps_downhill(monkeypatch, cost, points, best):
    doc = {"units": [{"id": "Bleed", "specs": {"split_out1": {"value": 0.15}}}]}
    row = lambda value: {"annual_total": value, "capital_gaps": [], "utility_gaps": []}  # noqa: E731

    def solve(trial, candidate, *_args, **_kwargs):
        value = cost(trial["units"][0]["specs"]["split_out1"]["value"])
        candidate["trials"].append({"reason": "Solved" if value is not None else "recycle_not_converged"})
        return None if value is None else type("Solved", (), {"document": trial})

    def price(trial, *_):
        return trial, row(cost(trial["units"][0]["specs"]["split_out1"]["value"]))

    monkeypatch.setattr(study, "_couple", lambda doc, *_: doc)
    monkeypatch.setattr(study, "_solve", solve)
    monkeypatch.setattr(study, "_recover", lambda *_: None)
    monkeypatch.setattr(study, "_timed_price", price)
    monkeypatch.setattr(study, "_product", lambda *_: {})
    candidate = {"cost": row(cost(0.15)), "trials": [], "document": doc, "steps": {}}
    study._optimise_columns(candidate, doc, study._Budget(study._Request(brief=BRIEF), None), {}, {}, None, 20)
    found = candidate["optimisation"]
    assert [p["purge"] for p in found["points"]] == pytest.approx(points)
    assert found["purge"] == pytest.approx(best) and found["at_limit"] == (best in study._PURGE_LIMITS)
    assert study._unit(candidate["document"], "Bleed")["specs"]["split_out1"]["value"] == pytest.approx(best)
