"""D989 conversion of T253 duties to solved OPD equipment."""

import json
from copy import deepcopy
from math import hypot

import pytest

from opd_engine.adapters.reference import ReferenceAdapter
from opd_engine.design import heat_recovery
from opd_engine.design.heat_recovery import _Basis, _legs, _trial
from opd_engine.exchanger_network import synthesise
from opd_engine.runtime import candidate_heat_recovery, candidate_heat_recovery_json

BASIS = {"operating_hours": 8000, "capital_charge": 0.2, "relative_uncertainty": 0.1}


def q(value, unit):
    return {"value": value, "unit": unit}


def solved_document(second_cold=False, flow_factor=1):
    doc = {"format": "opd-flowsheet", "version": "0.1", "name": "Heat recovery test",
           "components": [{"id": "nitrogen", "name": "Nitrogen", "cas": "7727-37-9"}],
           "thermo": {"package": "IDEAL"}, "units": [], "streams": []}
    legs = [("Hot", 570, 340, 10), ("Cold", 300, 420, 5)]
    if second_cold:
        legs.append(("ColdB", 300, 420, 5))
    for uid, supply, target, flow in legs:
        doc["units"].extend([
            {"id": f"{uid}Feed", "type": "feed"},
            {"id": uid, "type": "heater", "specs": {"temperature": q(target, "K")}},
            {"id": f"{uid}Product", "type": "product"},
        ])
        doc["streams"].extend([
            {"id": f"{uid}-in", "from": {"unit": f"{uid}Feed", "port": "out"}, "to": {"unit": uid, "port": "in"},
             "state": {"temperature": q(supply, "K"), "pressure": q(101325, "Pa"),
                       "molar_flow": q(flow * flow_factor, "mol/s"), "mole_fractions": {"nitrogen": 1}}},
            {"id": f"{uid}-out", "from": {"unit": uid, "port": "out"}, "to": {"unit": f"{uid}Product", "port": "in"}},
        ])
    simulation = ReferenceAdapter().simulate(doc)
    assert simulation.converged, simulation.issues
    return simulation.document


def test_recovers_heat_through_solved_opd_and_prices_both_cases():
    baseline = solved_document()
    original = deepcopy(baseline)
    result = json.loads(candidate_heat_recovery_json(json.dumps(baseline), json.dumps(BASIS)))
    assert baseline == original
    assert result["ok"], result
    assert result["status"] == "not validated"
    doc = result["document"]
    [match] = result["matches"]
    uid, duty = match["unit"], match["duty"]
    assert next(u for u in doc["units"] if u["id"] == uid)["type"] == "heat_exchanger"
    assert doc["results"]["converged"]
    assert duty == pytest.approx(baseline["results"]["units"]["Cold"]["duty"]["value"])
    assert match["minimum_approach"] >= 10
    for sid in ("Hot-out", "Cold-out"):
        assert doc["results"]["streams"][sid]["temperature"] == baseline["results"]["streams"][sid]["temperature"]
    for key in ("heating", "cooling"):
        assert (result["before"]["screened_utility_duty"][key] -
                result["after"]["screened_utility_duty"][key]) == pytest.approx(duty, abs=1)
    assert result["after"]["annual_utility_cost"] < result["before"]["annual_utility_cost"]
    [equipment] = [row for row in result["after"]["equipment"] if row["unit"] == uid]
    assert equipment["size"]["value"] == pytest.approx(match["area"])
    assert result["difference_uncertainty"] == pytest.approx(hypot(
        result["before"]["annual_uncertainty"], result["after"]["annual_uncertainty"]))
    assert result["after"]["complete"] and result["before"]["complete"]
    assert result["endpoint_changes"]["temperature"] < 1e-6


def test_parallel_bank_is_split_and_recombined_by_solver():
    baseline = solved_document(second_cold=True)
    legs, excluded = _legs(baseline)
    assert not excluded
    hot = legs["Hot"]
    duty = 12000.0  # use a partial load so both cold utility trims are exercised
    hot_end = hot.supply - 2 * duty / hot.screen("Hot")["heat_capacity_flow"]
    rows = []
    for cold_id in ("Cold", "ColdB"):
        cold = legs[cold_id]
        cold_end = cold.supply + duty / cold.screen(cold_id)["heat_capacity_flow"]
        rows.extend([
            {"hot": "Hot", "cold": cold_id, "duty": duty,
             "hot_in": hot.supply, "hot_out": hot_end, "cold_in": cold.supply, "cold_out": cold_end},
            {"hot": None, "cold": cold_id, "duty": cold.duty - duty, "cold_in": cold_end, "cold_out": cold.target},
        ])
    rows.append({"hot": "Hot", "cold": None, "duty": -hot.duty - 2 * duty, "hot_in": hot_end, "hot_out": hot.target})
    doc, matches, _, balance, _, _ = _trial(baseline, legs, rows, {0: 1, 2: 1}, _Basis(**BASIS),
                                           {leg.outlet for leg in legs.values()})
    assert len(matches) == 2
    [split] = [u for u in doc["units"] if u["type"] == "splitter"]
    [mixer] = [u for u in doc["units"] if u["type"] == "mixer"]
    assert doc["results"]["units"][split["id"]]["split_out1"]["value"] == pytest.approx(0.5)
    branch_flows = [doc["results"]["streams"][s["id"]]["molar_flow"]["value"]
                    for s in doc["streams"] if s["to"]["unit"] == mixer["id"]]
    assert branch_flows == pytest.approx([5, 5])
    assert balance["energy"] < 1e-6


def test_double_flow_doubles_recovered_duty_at_same_temperatures():
    first = candidate_heat_recovery(solved_document(), BASIS)
    second = candidate_heat_recovery(solved_document(flow_factor=2), BASIS)
    assert first["ok"] and second["ok"]
    one, two = first["matches"][0], second["matches"][0]
    assert two["duty"] == pytest.approx(2 * one["duty"])
    assert two["area"] == pytest.approx(2 * one["area"])
    assert two["minimum_approach"] == pytest.approx(one["minimum_approach"])


def test_reduces_a_match_that_fails_the_physical_approach(monkeypatch):
    # Force an optimistic T253 proposal to isolate the physical acceptance check.
    monkeypatch.setattr(heat_recovery, "synthesise", lambda request: synthesise(request | {"approach": 10}))
    baseline = solved_document()
    result = candidate_heat_recovery(baseline, BASIS | {"approach": 220})
    assert result["ok"], result
    [match] = result["matches"]
    [omitted] = result["omissions"]
    assert match["minimum_approach"] == pytest.approx(220, abs=0.3)
    assert match["duty"] + omitted["omitted_duty"] == pytest.approx(
        baseline["results"]["units"]["Cold"]["duty"]["value"])
    assert "approach" in omitted["reason"]
    assert result["attempts"][0]["matches"] == {1: 1.0}


def test_refuses_unconverged_or_open_balance_and_invalid_basis():
    baseline = solved_document()
    valid = deepcopy(baseline)
    baseline["results"]["converged"] = False
    assert "converged reference" in candidate_heat_recovery(baseline, BASIS)["issues"][0]["reason"]
    baseline = deepcopy(valid)
    baseline["results"]["balance"]["overall"]["energy_error"] = q(0.01, "1")
    assert "Balance limits" in candidate_heat_recovery(baseline, BASIS)["issues"][0]["reason"]
    assert "relative_uncertainty" in candidate_heat_recovery(
        valid, BASIS | {"relative_uncertainty": float("nan")})["issues"][0]["reason"]
