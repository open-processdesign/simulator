import json
from copy import deepcopy
from pathlib import Path

import pytest

from opd_engine.runtime import compare_absorber_json
from opd_engine.synthesis import absorber


@pytest.fixture
def request_data():
    root = Path(__file__).resolve().parents[2]
    return json.loads((root / "validation/t1517/request.json").read_text(encoding="utf-8"))


def test_water_cooled_column_refuses_before_solvent_solve(request_data, monkeypatch):
    request_data.update(feed_temperature=400, feed_pressure=1_800_000)
    request_data["ordinary"].update(pressure=1_800_000, stages=5, feed_stage=3, reflux_min=1.5, reflux_max=5)

    def unexpected(_):
        pytest.fail("solvent flowsheet built after the refrigeration gate refused")

    monkeypatch.setattr(absorber, "_alternative", unexpected)
    answer = json.loads(compare_absorber_json(json.dumps(request_data)))
    assert answer["status"] == "refused"
    assert not answer["offered"]
    assert answer["issues"] == ["no_refrigeration_needed"]
    assert answer["validation"] == "not_validated"
    assert "absorber" not in answer and "cost" not in answer
    condenser, *_ = answer["ordinary"]["utilities"]["loads"]
    assert condenser["utility"] == "cooling_water"
    assert condenser["low_temperature"]["value"] >= 323.15


@pytest.mark.parametrize("service, status", [("refrigeration", "offered"), ("refrigerated_water", "offered"),
                                            ("cooling_water", "refused"), (None, "unresolved")])
def test_gate_reads_condenser_service(service, status):
    row = {"id": "COLUMN/condenser_duty", "kind": "cooling", "utility": service}
    assert absorber._gate({"loads": [row]})[0] == status
    assert absorber._gate({"loads": []})[0] == "unresolved"


def test_bad_solvent_or_pressure_is_rejected_before_simulation(request_data, monkeypatch):
    request_data["solvent"] = request_data["components"][0]
    monkeypatch.setattr(absorber, "_load_engine", lambda _: pytest.fail("invalid request reached the engine"))
    answer = absorber.compare(request_data)
    assert not answer["ok"] and answer["status"] == "invalid"
    assert answer["issues"] == ["invalid_request"]
    request_data["solvent"] = {"id": "decane", "name": "n-Decane", "cas": "124-18-5"}
    request_data["stripper_pressure"] = request_data["absorber_pressure"] - 1
    assert not absorber.compare(request_data)["ok"]


def test_flowsheets_preserve_fresh_feed_and_do_not_discard_solvent(request_data):
    spec = absorber.AbsorberRequest.model_validate(request_data)
    ordinary, alternative = absorber._ordinary(spec), absorber._alternative(spec)
    a, b = (doc["streams"][0]["state"] for doc in (ordinary, alternative))
    assert {**a, "mole_fractions": {**a["mole_fractions"], "decane": 0}} == b
    assert len(ordinary["components"]) == 2 and len(alternative["components"]) == 3
    streams = {s["id"]: s for s in alternative["streams"]}
    assert streams["RECYCLE"]["from"]["unit"] == "LET-DOWN"
    assert streams["RECYCLE"]["to"]["unit"] == streams["MAKEUP-IN"]["to"]["unit"] == "MIX"
    assert streams["RECOVERED"]["to"]["unit"] == "COOLER"
    assert streams["LEAN"]["to"]["unit"] == "ABS"
    assert streams["RICH"]["to"]["unit"] == "PUMP"
    assert streams["HEAVY-OUT"]["from"]["unit"] == "STRIP"


def test_solvent_counts_against_full_product_purity_and_matching(request_data):
    spec = absorber.AbsorberRequest.model_validate(request_data)
    states = {"LIGHT-OUT": {"molar_flow": {"value": 32, "unit": "mol/s"},
                            "mole_fractions": {"propane": 0.92, "pentane": 0.08}},
              "HEAVY-OUT": {"molar_flow": {"value": 18, "unit": "mol/s"},
                            "mole_fractions": {"pentane": 0.70, "propane": 0.30}}}
    baseline = absorber._products({"streams": states}, spec)
    assert absorber._products_check(baseline, baseline, spec)
    diluted = deepcopy(states)
    diluted["LIGHT-OUT"]["mole_fractions"] = {"propane": 0.914, "pentane": 0.08, "decane": 0.006}
    products = absorber._products({"streams": diluted}, spec)
    assert products["propane"]["purity"]["value"] == 0.914
    assert products["propane"]["solvent_loss"]["value"] == pytest.approx(0.192)
    assert not absorber._products_check(baseline, products, spec)


def test_component_balance_can_fail_despite_closed_mass_and_energy():
    closed = {"mass_error": {"value": 0}, "energy_error": {"value": 0}}
    balance = {"overall": closed, "units": {"STRIP": closed},
               "components": {"decane": {"in": {"value": 0.1}, "error": {"value": 0.00002}}}}
    assert absorber._balance_failures(balance) == ["component_balance_open"]


def test_cost_requires_price_and_complete_utilities(request_data):
    spec = absorber.AbsorberRequest.model_validate({**request_data, "operating_hours": 1, "solvent_price": None})
    ordinary = {"complete": True, "totals": {"annual_cost": {"value": 1100}}}
    alternative = {"complete": True, "totals": {"annual_cost": {"value": 1000}}}
    solvent = {"makeup": {"value": 0.1}}
    assert absorber._operating_cost(ordinary, alternative, solvent, spec)["reason"] == "solvent_price_missing"
    priced = spec.model_copy(update={"solvent_price": 2.0})
    assert absorber._operating_cost(ordinary, {**alternative, "complete": False}, solvent, priced)["reason"] == (
        "utility_coverage_incomplete"
    )
    result = absorber._operating_cost(ordinary, alternative, solvent, priced)
    assert result["makeup"]["value"] == pytest.approx(720)
    assert result["difference"]["value"] == pytest.approx(620)
    assert result["uncertainty"]["value"] == pytest.approx((110**2 + 172**2)**0.5)
    assert result["status"] == "ordinary_lower"
    free = spec.model_copy(update={"solvent_price": 0.0})
    assert absorber._operating_cost(ordinary, alternative, solvent, free)["status"] == "cannot_be_distinguished"
