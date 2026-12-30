"""What stands around the stages of the rigorous column: drum, pumps, heat loss (T1554, D1007).

No published example was found for these inputs, so the checks are balances and exact relations.
Limits, set before the comparison: 1e-6 of the larger duty for the energy balance and the duties, 1e-6 K,
and equality for inputs of zero.
"""
from __future__ import annotations

import pytest

pytest.importorskip("thermo")

from opd_engine.adapters.reference import ReferenceAdapter  # noqa: E402
from test_distillation_column import column_doc, q  # noqa: E402

P = 150000.0


def solve(extra=None, options=None, ok=True):
    doc = column_doc(options=options)
    doc["units"][1]["specs"] |= extra or {}
    result = ReferenceAdapter().simulate(doc)
    assert result.converged is ok, result.issues
    return result.document["results"] if ok else [(i.code, (i.params or {}).get("spec")) for i in result.issues if i.severity == "error"]


def closes(results):
    """Enthalpy of the reported streams against the reported duties, pump work and heat loss."""
    unit, balance = results["units"]["T-1"], results["balance"]["units"]["T-1"]
    given = sum(unit[k]["value"] for k in ("condenser_duty", "reboiler_duty", "power", "surroundings_duty") if k in unit)
    change = balance["enthalpy_out"]["value"] - balance["enthalpy_in"]["value"]
    assert change == pytest.approx(given, abs=1e-6 * unit["reboiler_duty"]["value"])
    assert abs(balance["energy_error"]["value"]) < 1e-6 and abs(balance["mass_error"]["value"]) < 1e-9
    return unit


def of(unit, name):
    return unit[name]["value"]


@pytest.fixture(scope="module")
def plain():
    return solve()


def test_zero_changes_nothing(plain):
    zero = solve({"condenser_subcooling": q(0, "K"), "condenser_pressure_drop": q(0, "Pa")})
    assert zero["streams"] == plain["streams"] and zero["units"] == plain["units"]


def test_subcooled_reflux_condenses_vapour_inside_the_column(plain):
    results = solve({"condenser_subcooling": q(20, "K")})
    unit, before = closes(results), closes(plain)
    # Below the bubble point of its own liquid, which hardly moves.
    assert of(unit, "top_temperature") == pytest.approx(of(before, "top_temperature") - 20, abs=0.5)
    assert results["streams"]["S2"]["temperature"]["value"] == pytest.approx(of(unit, "top_temperature"), abs=1e-6)
    liquid, vapour = (results["profiles"]["T-1"]["series"][k]["values"] for k in ("liquid_flow", "vapor_flow"))
    old = plain["profiles"]["T-1"]["series"]["liquid_flow"]["values"]
    assert liquid[0] == pytest.approx(old[0]) and liquid[1] > old[1] * 1.05 and vapour[2] > vapour[1]
    assert of(unit, "reboiler_duty") > of(before, "reboiler_duty")


def test_condenser_drop_and_pumps(plain):
    results = solve({"condenser_pressure_drop": q(20000, "Pa"), "reflux_pump_pressure": q(400000, "Pa"), "bottoms_pump_pressure": q(500000, "Pa")})
    unit, s = closes(results), results["streams"]
    assert (s["S2"]["pressure"]["value"], s["S3"]["pressure"]["value"]) == (400000, 500000)
    assert of(unit, "top_temperature") < of(plain["units"]["T-1"], "top_temperature") - 3
    # W = F V ΔP/η with the pump's default of 75 %; benzene and toluene take about 9.3e-5 and 1.2e-4 m3/mol here.
    assert of(unit, "power") == pytest.approx((3.4 * 40 * 9.5e-5 * 270000 + 60 * 1.2e-4 * 350000) / 0.75, rel=0.05)
    only_drop = solve({"condenser_pressure_drop": q(20000, "Pa")})
    assert only_drop["streams"]["S2"]["pressure"]["value"] == P - 20000 and "power" not in closes(only_drop)


def test_heat_loss_is_u_a_times_the_mean_difference(plain):
    area, coefficient, ambient = 60.0, 5.0, 290.0
    results = solve({"heat_loss_area": q(area, "m2"), "heat_loss_coefficient": q(coefficient, "W/m2/K"), "ambient_temperature": q(ambient, "K")})
    unit = closes(results)
    stages = results["profiles"]["T-1"]["series"]["temperature"]["values"][1:-1]
    assert of(unit, "surroundings_duty") == pytest.approx(-area * coefficient * (sum(stages) / len(stages) - ambient), rel=1e-6)
    assert of(unit, "reboiler_duty") > of(plain["units"]["T-1"], "reboiler_duty")


def test_partial_condenser_pumps_only_the_reflux():
    results = solve({"reflux_pump_pressure": q(400000, "Pa"), "condenser_pressure_drop": q(5000, "Pa")}, {"condenser_type": "partial"})
    assert closes(results) and results["streams"]["S2"]["pressure"]["value"] == P - 5000


def test_refusals():
    assert solve({"condenser_subcooling": q(5, "K")}, {"condenser_type": "partial"}, ok=False) == [("unknown_spec", "condenser_subcooling")]
    assert solve({"heat_loss_area": q(5, "m2")}, ok=False) == [("missing_spec", "heat_loss_coefficient"), ("missing_spec", "ambient_temperature")]
    assert solve({"reflux_pump_pressure": q(P - 1, "Pa")}, ok=False) == [("out_of_range", "reflux_pump_pressure")]
    assert solve({"condenser_pressure_drop": q(P, "Pa")}, ok=False) == [("out_of_range", "condenser_pressure_drop")]
