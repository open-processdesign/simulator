"""D982 pressure mode through the ordinary sequence pipeline."""

import pytest

from opd_engine.synthesis.contract import Comparison, PressureSelection
from opd_engine.synthesis.evaluate import _design, evaluate
from opd_engine.synthesis.pressure import _candidate_pressures, rigorous_limits
from opd_engine.synthesis.report import report
from opd_engine.synthesis.screening import screen
from opd_engine.synthesis.sequences import generate
from test_sequences import case


def test_pressure_mode_uses_column_pressures_for_rigorous_design():
    document, request = case(3)
    fixed = screen(generate(document, request))
    assert "pressure_selection" not in fixed.to_dict()["problem"]
    assert fixed.to_dict() == screen(generate(document, {**request, "pressure_selection": None})).to_dict()

    selected = screen(generate(document, {**request, "pressure_selection": {}}))
    restored = Comparison.model_validate(selected.to_dict())
    assert not restored.halted
    evidence = report(restored)
    assert evidence["validation"] == "not_validated"
    assert evidence["pressure_selection"] == {"decomposition_temperature": None}
    assert any(f["quantity"] == "trial_pressure" for f in evidence["problem"])
    for candidate in restored.candidates:
        assert candidate.validation == "not_validated"
        assert candidate.screening.status == "kept"
        pressures = {f.source.unit: f.value for f in candidate.screening.figures if f.quantity == "pressure"}
        assert len(pressures) == 2
        assert min(pressures.values()) >= 101325
        assert any(p != fixed.problem.pressure for p in pressures.values())
        rigorous = _design(candidate, restored.problem)
        assert {u["id"]: u["specs"]["pressure"]["value"] for u in rigorous["units"]
                if u["type"] == "distillation_column"} == pressures


def test_decomposition_limit_leaves_candidates_unresolved():
    document, request = case(3)
    comparison = screen(generate(document, {**request, "pressure_selection": {"decomposition_temperature": 250}}))
    assert not comparison.halted
    for candidate in evaluate(comparison).candidates:
        assert candidate.screening.reasons
        assert candidate.rigorous.status == "not_solved"


@pytest.mark.parametrize("bad", [-1, float("nan"), True, "400"])
def test_invalid_decomposition_limit(bad):
    from opd_engine.synthesis.sequences import sequences

    document, request = case(3)
    assert not sequences(document, {**request, "pressure_selection": {"decomposition_temperature": bad}})["ok"]


def test_pressure_candidates_enforce_vacuum_and_critical_limits():
    assert _candidate_pressures([50_000, 200_000, 300_000, float("nan")], 400_000, 300_000) == [
        101_325, 150_662.5, 200_000,
    ]


def test_rigorous_point_checks_both_ends_and_interior_stages():
    def q(value, unit):
        return {"value": value, "unit": unit}

    unit = {"id": "T-1", "type": "distillation_column"}
    values = {"condenser_duty": q(-10_000, "W"), "reboiler_duty": q(10_000, "W"),
              "top_temperature": q(330, "K"), "bottom_temperature": q(375, "K")}
    temperatures = [330, 385, 375]
    doc = {"units": [unit], "results": {"converged": True, "units": {"T-1": values}, "profiles": {
        "T-1": {"series": {"temperature": {"values": temperatures}}},
    }}}
    assert not list(rigorous_limits(doc, PressureSelection()))
    assert list(rigorous_limits(doc, PressureSelection(decomposition_temperature=385))) == [("T-1", "out_of_range")]
    values["top_temperature"] = q(260, "K")
    assert list(rigorous_limits(doc, PressureSelection())) == [("T-1", "no_utility")]
    values["top_temperature"] = q(330, "K")
    values["bottom_temperature"] = q(550, "K")
    assert list(rigorous_limits(doc, PressureSelection())) == [("T-1", "no_utility")]
