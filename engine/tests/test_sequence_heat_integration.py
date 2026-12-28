"""Fast D983 checks for allocation, endpoint limits and sequence wiring."""
from copy import deepcopy
from types import SimpleNamespace

import pytest

from opd_engine.runtime import distillation_sequences, evaluate_sequences
from opd_engine.synthesis import heat_integration
from opd_engine.synthesis.contract import Comparison, Reason, Rigorous, Screening
from opd_engine.synthesis.report import report
from opd_engine.synthesis.sequences import generate
from test_sequences import case


def point(hot, available, required):
    doc, request = case(3)
    comparison = generate(doc, request)
    candidate = comparison.candidates[0]
    solved = deepcopy(candidate.document)
    _, donor = candidate.columns
    receiver = candidate.columns[0]
    ports = {(s["from"]["unit"], s["from"]["port"]): s["id"] for s in solved["streams"]}
    states = {s["id"]: {"molar_flow": {"value": 0}, "mole_fractions": {}} for s in solved["streams"]}
    states[ports[donor.unit, "distillate"]]["temperature"] = {"value": hot}
    states[ports[receiver.unit, "bottoms"]]["temperature"] = {"value": 350.0}
    units = {receiver.unit: {"condenser_duty": {"value": -650}, "reboiler_duty": {"value": required}},
             donor.unit: {"condenser_duty": {"value": -available}, "reboiler_duty": {"value": 900}}}
    net = required - available + 250
    solved["results"] = {
        "units": units, "streams": states, "balance": {"overall": {
            "enthalpy_in": {"value": 1000}, "enthalpy_out": {"value": 1000 + net},
            "work": {"value": 0}, "heat": {"value": net}, "mass_error": {"value": 0}}},
    }
    return candidate, comparison.problem, solved, donor.unit, receiver.unit


@pytest.mark.parametrize("available,required,cooling,heating", [(900, 500, 400, 0),
                                                               (500, 900, 0, 400),
                                                               (500, 500, 0, 0)])
def test_duty_splits_close_at_minimum_approach(available, required, cooling, heating):
    candidate, problem, solved, donor, receiver = point(360.0, available, required)
    before = deepcopy(solved)
    external, figures, issue = heat_integration._external(candidate, problem, solved, donor, receiver)
    values = {f.quantity: f.value for f in figures}
    assert issue is None
    assert solved == before
    assert values["approach_a"] == values["approach_b"] == 10
    assert values["trim_cooler_duty"] == cooling
    assert values["trim_heater_duty"] == heating
    assert values["recovered_duty"] == min(available, required)
    assert values["pair_energy_residual"] == 0
    assert external["results"]["units"][donor]["condenser_duty"]["value"] == -cooling
    assert external["results"]["units"][receiver]["reboiler_duty"]["value"] == heating


def test_refuses_insufficient_approach_and_unclosed_energy():
    assert heat_integration._external(*point(359.999, 900, 500))[2] == "temperature_approach"
    args = point(362, 900, 500)
    args[2]["results"]["balance"]["overall"]["enthalpy_out"]["value"] += 20
    assert heat_integration._external(*args)[2] == "energy_balance"


def test_pressure_trials_respect_critical_and_equilibrium_bounds(monkeypatch):
    thermo = SimpleNamespace(constants=SimpleNamespace(Pcs=[250_000]),
                             flash_raw=lambda _, *, T, VF: SimpleNamespace(
                                 P=200_000 if T == 361 else 250_000, gas=True, liquid0=True))
    problem = SimpleNamespace(components=["a", "b", "c"])
    monkeypatch.setattr(heat_integration, "obstacles", lambda *_: ([], []))
    assert list(heat_integration._pressures(None, thermo, problem, [1, 0, 0], 350, 101325)) == [200_000]
    monkeypatch.setattr(heat_integration, "obstacles", lambda *_: ([], ["diagram_no_equilibrium"]))
    assert not list(heat_integration._pressures(None, thermo, problem, [1, 0, 0], 350, 101325))


def test_default_contract_and_invalid_options():
    doc, request = case(3)
    baseline = distillation_sequences(doc, request)
    assert baseline == distillation_sequences(doc, {**request, "heat_integration": None})
    assert "heat_integration" not in baseline["comparison"]["problem"]
    for bad in (True, [], {"donor": "third"}):
        assert not distillation_sequences(doc, {**request, "heat_integration": bad})["ok"]
    doc, request = case(4)
    assert not distillation_sequences(doc, {**request, "heat_integration": {}})["ok"]


def test_failed_baseline_is_reported_for_requested_direction(monkeypatch):
    from opd_engine.synthesis import evaluate

    doc, request = case(3)
    comparison = generate(doc, {**request, "heat_integration": {"donor": "first"}})
    candidate = comparison.candidates[0]
    reason = Reason(code="screening_not_possible", params={"issue": "fixture"})
    candidate.screening = Screening(status="kept", reasons=[reason])
    failure = Reason(code="not_converged", params={"unit": candidate.columns[0].unit, "issue": "fixture"})
    monkeypatch.setattr(evaluate, "_match", lambda *_: Rigorous(status="not_converged", reasons=[failure]))
    response = evaluate_sequences(comparison.to_dict(), {"candidate": candidate.id})
    assert response["ok"]
    restored = Comparison.model_validate(response["comparison"])
    link = report(restored)["candidates"][0]["heat_integration"]
    assert link["status"] == "unresolved"
    assert link["donor"] == candidate.columns[0].unit
    assert link["receiver"] == candidate.columns[1].unit
    assert link["issues"] == ["baseline_unsolved"]
    assert report(restored)["validation"] == "not_validated"
