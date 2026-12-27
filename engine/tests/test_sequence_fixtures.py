"""Invented comparisons for the tests of the screen (T1376), made and checked with the shared data of T1371.

    python engine/tests/test_sequence_fixtures.py    writes them again after a change of the contract

They are marked `origin: fixture`, and the app refuses to show such data (web/src/synthesis/session.ts).
"""

import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine.synthesis.contract import REASONS, Comparison
from opd_engine.synthesis.sequences import generate

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "web" / "src" / "synthesis" / "fixtures"
MIXTURE = [("butane", "n-Butane", "106-97-8"), ("pentane", "n-Pentane", "109-66-0"), ("hexane", "n-Hexane", "110-54-3"), ("heptane", "n-Heptane", "142-82-5")]


def q(value, unit):
    return {"value": value, "unit": unit}


def figure(quantity, value, si="1", **source):
    return {"quantity": quantity, "value": value, "unit": si, "source": {"kind": "calculation", "ref": "invented for a test", **source}}


def reason(code, params=None, **values):
    names, quantities = REASONS[code]
    assert set(params or {}) == set(names) and set(values) == set(quantities)
    units = {"temperature": "K", "pressure": "Pa", "annual_cost": "USD/year", "best_cost": "USD/year", "difference": "USD/year", "uncertainty": "USD/year"}
    return {"code": code, "params": params or {}, "figures": [figure(k, v, units.get(k, "1")) for k, v in values.items()]}


def start(n):
    chosen = MIXTURE[-n:]
    doc = {"name": "Alkanes", "thermo": {"package": "PR"}, "components": [{"id": c, "name": name, "cas": cas} for c, name, cas in chosen]}
    feed = {"vapor_fraction": q(0, "1"), "pressure": q(2e5, "Pa"), "molar_flow": q(100, "mol/s"), "mole_fractions": {c: 1 / n for c, *_ in chosen}}
    data = generate(doc, {"feed": feed, "targets": [{"component": c, "purity": 0.98, "recovery": 0.97} for c, *_ in chosen]}).to_dict()
    return {**data, "origin": "fixture"}


def solved(candidate):
    products = [{"component": c, "stream": s, "purity": figure("purity", 0.981, stream=s), "recovery": figure("recovery", 0.972, stream=s)}
                for c, s in candidate["products"].items()]
    document = json.loads(json.dumps(candidate["document"]))
    document["name"] = "Rigorous version"
    return {"status": "solved", "reasons": [reason("targets_met")], "products": products, "document": document,
            "figures": [figure("reboiler_duty", 4.25e6, "W", unit="T-1")]}


def ternary():
    """All steps done: the second sequence is cheaper, the first one costlier by more than the uncertainty."""
    data = start(3)
    basis = {"currency": "USD", "cost_year": 2024, "cost_index": figure("cost_index", 800), "operating_hours": figure("operating_hours", 8000, "h/year"),
             "capital_charge": figure("capital_charge", 0.2, "1/year"), "utility_prices": [figure("steam_price", 8, "USD/GJ")]}
    for candidate, cost, verdict in zip(data["candidates"], (1.4e6, 1.1e6), (
            {"status": "rejected", "reasons": [reason("costlier", {"best": "SEQ-2"}, annual_cost=1.4e6, best_cost=1.1e6, difference=3e5, uncertainty=1e5)]},
            {"status": "accepted", "reasons": [reason("lowest_cost", annual_cost=1.1e6)]})):
        candidate.update(
            screening={"status": "kept", "reasons": [reason("best_of_screening", screening_measure=2.5)], "figures": [figure("screening_measure", 2.5)]},
            rigorous=solved(candidate), verdict=verdict,
            cost={"status": "costed", "annual_cost": figure("annual_cost", cost, "USD/year"), "uncertainty": figure("uncertainty", 1e5, "USD/year"), "reasons": [], "figures": []})
    return {**data, "basis": basis, "search": {"budget": 60, "used": 60, "stopped": "budget"}}


def failures():
    """One sequence that did not converge and one whose purity cannot be reached: neither has a cost."""
    data = start(3)
    first, second = data["candidates"]
    kept = {"status": "kept", "reasons": [reason("shortcut_failed", {"unit": "T-1", "issue": "calculation_failed"})]}
    first.update(screening=kept, rigorous={"status": "not_converged", "reasons": [reason("not_converged", {"unit": "T-2", "issue": "calculation_failed"})]},
                 verdict={"status": "undecided", "reasons": [reason("not_converged", {"unit": "T-2", "issue": "calculation_failed"})]})
    reached = reason("purity_not_reached", {"component": "hexane"}, required=0.98, reached=0.91)
    second.update(screening=kept, rigorous={"status": "infeasible", "reasons": [reached]}, verdict={"status": "rejected", "reasons": [reached]})
    return data


def screened():
    """Four components after the screening: one sequence left out, the others kept."""
    data = start(4)
    for k, candidate in enumerate(data["candidates"]):
        out = k == 1
        numbers = {"screening_measure": 9.0 if out else 5.0, "best_measure": 5.0, "screening_error": 0.3}
        candidate["screening"] = {"status": "eliminated" if out else "kept",
                                  "reasons": [reason("clearly_worse" if out else "within_screening_error", {"best": "SEQ-1"}, **numbers)]}
    return data


def halted():
    data = start(3)
    data["halted"] = [reason("azeotrope", {"components": ["pentane", "hexane"]}, temperature=330.0, pressure=2e5)]
    return data


CASES = {"ternary": ternary, "failures": failures, "screened": screened, "halted": halted}


@pytest.mark.parametrize("name", CASES)
def test_fixture_fits_the_contract(name):
    written = json.loads((FOLDER / f"{name}.json").read_text(encoding="utf-8"))
    assert written["origin"] == "fixture"
    assert Comparison.model_validate(written).to_dict() == written
    assert Comparison.model_validate(CASES[name]()).to_dict() == written, "run this file to write the fixtures again"


def test_fixtures_stay_out_of_the_app():
    """Only tests may read them."""
    users = [p.name for p in (ROOT / "web" / "src").rglob("*.ts*") if "synthesis/fixtures" in p.read_text(encoding="utf-8") or "./fixtures/" in p.read_text(encoding="utf-8")]
    assert users and all(".test." in name for name in users), users


if __name__ == "__main__":
    FOLDER.mkdir(exist_ok=True)
    for name, make in CASES.items():
        (FOLDER / f"{name}.json").write_text(json.dumps(Comparison.model_validate(make()).to_dict(), indent=1) + "\n", encoding="utf-8")
    sys.exit(0)
