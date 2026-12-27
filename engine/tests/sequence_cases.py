"""Invented comparisons of sequences for the tests of the report (T1375). All carry `origin: fixture`.

The numbers are made up to reach every kind of verdict; none is a result. `python tests/sequence_cases.py` writes the reports
of all cases to `data/sequence_reports.fixture.json`, which the tests of the web app read.
"""

import json
from pathlib import Path

from opd_engine import runtime
from opd_engine.synthesis.contract import REASONS

DATA = Path(__file__).parent / "data" / "sequence_reports.fixture.json"
MIXTURE = [("butane", "106-97-8"), ("isopentane", "78-78-4"), ("pentane", "109-66-0"), ("hexane", "110-54-3")]
UNITS = {"screening_measure": "USD/year", "best_measure": "USD/year", "temperature": "K", "pressure": "Pa", "annual_cost": "USD/year", "best_cost": "USD/year", "difference": "USD/year", "uncertainty": "USD/year"}


def figure(quantity, value=0.5, si=None, **place):
    return {"quantity": quantity, "value": value, "unit": si or UNITS.get(quantity, "1"),
            "source": {"kind": "calculation", "ref": "tests.sequence_cases:figure", **place}}


def reason(code, values=None, **params):
    names, quantities = REASONS[code]
    assert set(names) == set(params)
    return {"code": code, "params": params, "figures": [figure(q, (values or {}).get(q, 0.5)) for q in quantities]}


def generated(n=3):
    """A comparison as the generator makes it, marked as test data."""
    chosen = MIXTURE[-n:]
    doc = {"name": "Alkanes", "thermo": {"package": "PR"}, "components": [{"id": c, "name": c, "cas": cas} for c, cas in chosen]}
    request = {"feed": {"vapor_fraction": {"value": 0, "unit": "1"}, "pressure": {"value": 5e5, "unit": "Pa"},
                        "molar_flow": {"value": 100, "unit": "mol/s"}, "mole_fractions": {c: 1 / n for c, _ in chosen}},
               "targets": [{"component": c, "purity": 0.98, "recovery": 0.97} for c, _ in chosen]}
    return {**runtime.distillation_sequences(doc, request)["comparison"], "origin": "fixture"}


def solve(candidate, cost=None, uncertainty=None):
    candidate["screening"] = {"status": "kept", "reasons": [reason("within_screening_error", {"screening_measure": 1.05e5, "best_measure": 1e5, "screening_error": 0.3}, best="SEQ-1")]}
    candidate["rigorous"] = {"status": "solved", "reasons": [reason("targets_met")], "document": candidate["document"], "products": [
        {"component": c, "stream": s, "purity": figure("purity", 0.981, stream=s), "recovery": figure("recovery", 0.972, stream=s)}
        for c, s in candidate["products"].items()], "figures": [figure("reboiler_duty", 1.2e6, "W", unit="T-1")]}
    if cost is not None:
        candidate["cost"] = {"status": "costed", "annual_cost": figure("annual_cost", cost), "uncertainty": figure("uncertainty", uncertainty)}


BASIS = {"currency": "USD", "cost_year": 2020, "cost_index": figure("cost_index", 600), "operating_hours": figure("operating_hours", 8000, "h/year"),
         "capital_charge": figure("capital_charge", 0.2, "1/year"), "utility_prices": [figure("steam_price", 1e-8, "USD/J")]}


def costed(first, second, u=(3e4, 4e4)):
    data = generated()
    data["basis"] = BASIS
    data["search"] = {"budget": 100, "used": 40, "stopped": "finished"}
    for candidate, cost, uncertainty in zip(data["candidates"], (first, second), u):
        solve(candidate, cost, uncertainty)
    return data


def _not_converged():
    data = costed(5e5, 6e5)
    data["candidates"][1].update(rigorous={"status": "not_converged", "reasons": [reason("not_converged", unit="T-2", issue="column_not_converged")]}, cost={})
    return data


def _infeasible():
    data = costed(5e5, 6e5)
    data["candidates"][0].update(rigorous={"status": "infeasible", "reasons": [
        reason("purity_not_reached", {"required": 0.98, "reached": 0.97999}, component="pentane")]}, cost={})
    return data


def _eliminated():
    data = costed(5e5, 6e5)
    data["candidates"][1].update(rigorous={}, cost={}, screening={"status": "eliminated", "reasons": [
        reason("clearly_worse", {"screening_measure": 1.8e5, "best_measure": 1e5, "screening_error": 0.3}, best="SEQ-1")]})
    return data


def _halted():
    azeotrope = reason("azeotrope", {"temperature": 330.5, "pressure": 5e5}, components=["pentane", "hexane"])
    azeotrope["figures"] += [figure("x_pentane", 0.4), figure("x_hexane", 0.6)]  # more than the sentence has places for
    return {**generated(), "halted": [azeotrope]}


def _stopped():
    data = costed(5e5, 6e5)
    data["search"] = {"budget": 100, "used": 40, "stopped": "user"}
    data["candidates"][1].update(rigorous={"status": "not_solved", "reasons": [reason("stopped_by_user")]}, cost={})
    return data


CASES = {
    "costlier": lambda: costed(5e5, 6e5),
    "indistinguishable": lambda: costed(5.4e5, 5e5),
    "not_converged": _not_converged,
    "infeasible": _infeasible,
    "eliminated": _eliminated,
    "halted": _halted,
    "stopped": _stopped,
    "generated": generated,
    "four_components": lambda: generated(4),
}


def reports():
    return {name: runtime.sequence_report(make())["report"] for name, make in CASES.items()}


if __name__ == "__main__":
    DATA.write_text(json.dumps(reports(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
