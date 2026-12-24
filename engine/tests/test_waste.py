"""Waste balances and analytical limits on a solved document (T268)."""

import json

import pytest

from opd_engine.waste import waste


def q(value, unit):
    return {"value": value, "unit": unit}


def plant():
    return {"name": "Wash water", "thermo": {"package": "IDEAL"}, "components": [
        {"id": "methanol", "name": "Methanol", "cas": "67-56-1"},
        {"id": "water", "name": "Water", "cas": "7732-18-5"},
        {"id": "co2", "name": "Carbon dioxide", "cas": "124-38-9"},
    ], "units": [{"id": "F", "type": "feed"}, {"id": "P", "type": "product"}],
        "streams": [{"id": "W", "from": {"unit": "F", "port": "out"}, "to": {"unit": "P", "port": "in"}}],
        "results": {"converged": True, "streams": {"W": {
            "molar_flow": q(10.0, "mol/s"), "mole_fractions": {"methanol": 0.1, "water": 0.8, "co2": 0.1},
            "volumetric_flow": q(0.001, "m3/s"), "temperature": q(298.15, "K"),
            "pressure": q(300000, "Pa"), "vapor_fraction": q(0, "1"),
        }}}}


def test_bulk_balance_oxygen_carbon_and_limits():
    limits = [{"component": "methanol", "metric": "concentration", "max": 30},
              {"metric": "total_organic_carbon", "max": 11},
              {"metric": "annual_volume", "max": 3.6},
              {"component": "co2", "metric": "total_organic_carbon", "max": 0}]
    classification = {"list": "Site register", "code": "W-01"}
    answer = waste(plant(), {"operating_time": 3600, "outlets": {
        "P": {"type": "mixed", "classification": classification, "limits": limits}}})
    assert answer["ok"] and json.loads(json.dumps(answer, allow_nan=False)) == answer
    row, = answer["outlets"]
    total = row["totals"]
    assert (row["type"], total["phase"], row["classification"]) == ("mixed", "liquid", classification)
    assert (total["temperature"], total["pressure"]) == (q(298.15, "K"), q(300000, "Pa"))
    # 1 mol/s CH3OH, 8 mol/s H2O and 1 mol/s CO2: about 32.04 + 144.12 + 44.01 g/s.
    assert total["mass_flow"]["value"] == pytest.approx(0.22017, rel=1e-4)
    assert total["annual_mass"]["value"] == pytest.approx(792.61, rel=1e-4)
    assert total["volumetric_flow"] == q(0.001, "m3/s")
    assert total["annual_volume"] == q(3.6, "m3")
    assert total["concentration"]["value"] == pytest.approx(220.17, rel=1e-4)
    assert sum(c["mass_fraction"]["value"] for c in row["components"].values()) == pytest.approx(1)
    assert sum(c["concentration"]["value"] for c in row["components"].values()) == pytest.approx(220.17, rel=1e-4)
    # CH3OH + 1.5 O2 -> CO2 + 2 H2O: 48 g O2/s and 12.01 g organic C/s in 1 L/s.
    assert total["theoretical_oxygen_demand"]["value"] == pytest.approx(48, rel=1e-4)
    assert total["total_organic_carbon"]["value"] == pytest.approx(12.01, rel=1e-4)
    assert row["components"]["co2"]["total_organic_carbon"] == q(0, "kg/m3")
    assert total["higher_heating_value"]["value"] > 0
    assert len(answer["exceedances"]) == 2
    assert [c["exceeded"] for c in row["limits"]] == [True, True, False, False]
    assert "NH3" in answer["theoretical_oxygen_demand_definition"]


def test_ammonia_convention_and_missing_volume():
    doc = plant()
    doc["components"][0] = {"id": "methanol", "name": "Methylamine", "cas": "74-89-5"}
    state = doc["results"]["streams"]["W"]
    del state["volumetric_flow"]
    row, = waste(doc, {"outlets": {"P": {"type": "liquid", "limits": [
        {"metric": "concentration", "max": 1}]}}})["outlets"]
    # CH5N + 1.5 O2 -> CO2 + H2O + NH3. Methylamine flows at 1 mol/s.
    assert row["totals"]["theoretical_oxygen_demand_flow"]["value"] == pytest.approx(0.048, rel=1e-4)
    assert row["classification"] is None and row["limits"][0]["exceeded"] is None
    assert {"code": "missing_spec", "field": "volumetric_flow"} in row["missing"]


def test_user_component_has_no_formula_or_heating_value():
    doc = plant()
    doc["components"][0] = {"id": "methanol", "name": "Unknown solute", "user": {
        "molar_mass_kg_mol": 0.032, "boiling_point_K": 321, "critical_temperature_K": 490,
        "critical_pressure_Pa": 4000000}}
    row, = waste(doc, {"outlets": {"P": {"type": "liquid"}}})["outlets"]
    assert row["totals"]["higher_heating_value"] is None
    assert row["totals"]["total_organic_carbon"] is None
    assert {m["field"] for m in row["missing"] if m.get("component") == "methanol"} == {
        "formula", "higher_heating_value", "total_organic_carbon", "theoretical_oxygen_demand"}


@pytest.mark.parametrize("options, code", [
    (None, "invalid_option"), ({"outlets": {"F": {"type": "liquid"}}}, "invalid_option"),
    ({"outlets": {"P": {"type": "other"}}}, "invalid_option"),
    ({"outlets": {"P": {"type": "solid", "classification": {"code": "x"}}}}, "invalid_option"),
    ({"outlets": {"P": {"type": "solid", "limits": [{"metric": "concentration", "max": -1}]}}}, "out_of_range"),
    ({"operating_time": float("nan")}, "out_of_range"),
])
def test_bad_inputs(options, code):
    answer = waste(plant(), options)
    assert not answer["ok"] and answer["issues"][0]["code"] == code
    json.dumps(answer, allow_nan=False)


def test_requires_convergence():
    doc = plant()
    doc["results"]["converged"] = False
    assert waste(doc, {})["issues"][0]["code"] == "safety_need_results"
