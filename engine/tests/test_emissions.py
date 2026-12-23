"""Annual air and water inventory on a solved document (T269)."""

import json

import pytest

from opd_engine.emissions import emissions
from opd_engine.runtime import footprint, utilities


def q(value, unit):
    return {"value": value, "unit": unit}


def plant():
    components = [{"id": name, "name": name, "cas": cas} for name, cas in (
        ("methane", "74-82-8"), ("carbon_dioxide", "124-38-9"), ("water", "7732-18-5"),
        ("hydrogen_sulfide", "7783-06-4"))]
    outlets = {"fuel": (2.0, {"methane": 0.5, "hydrogen_sulfide": 0.5}),
               "vent": (2.0, {"carbon_dioxide": 0.5, "methane": 0.5}),
               "drain": (2.0, {"water": 0.5, "methane": 0.5}), "product": (1.0, {"water": 1.0})}
    streams, states = [], {}
    for name, (flow, fractions) in outlets.items():
        streams.append({"id": name, "from": {"unit": "M", "port": name}, "to": {"unit": f"P_{name}", "port": "in"}})
        states[name] = {"molar_flow": q(flow, "mol/s"), "mole_fractions": fractions}
    units = [{"id": "M", "type": "splitter"}, {"id": "C", "type": "compressor"}]
    units.extend({"id": f"P_{name}", "type": "product"} for name in outlets)
    return {"name": "Release inventory", "thermo": {"package": "IDEAL"}, "components": components,
            "units": units, "streams": streams, "results": {"converged": True, "units": {"C": {"power": q(100, "W")}},
                                                            "streams": states}}


def test_release_balance_utility_factors_and_footprint_agreement():
    doc = plant()
    options = {"operating_time": 1000, "motor_efficiency": 1, "utilities": {"electricity": {"co2": 1e-7}},
               "outlets": {"P_fuel": "burned", "P_vent": "vented", "P_drain": "water"}, "factors": [
        {"kind": "unit", "id": "M", "medium": "air", "substance": "NOx", "factor": 0.001,
         "basis": "kg/s", "reference": "Site measurement"},
        {"kind": "stream", "id": "drain", "medium": "water", "substance": "tracer", "factor": 0.1,
         "basis": "kg/kg", "reference": "Site estimate"},
        {"kind": "unit", "id": "M", "medium": "water", "substance": "tracer", "factor": 0.2,
         "basis": "kg/kg", "basis_stream": "drain", "reference": "Additional site estimate"},
    ]}
    result = emissions(doc, options)
    assert result["ok"] and result["complete"]
    assert json.loads(json.dumps(result, allow_nan=False)) == result
    sources = {(s["source"], s["id"], s["medium"]): s for s in result["sources"]}
    burned = sources["burned", "fuel", "air"]["annual_mass"]
    vented = sources["vented", "vent", "air"]["annual_mass"]
    # 1000 mol CH4 + 1000 mol H2S yield 1000 mol CO2, 3000 mol H2O and 1000 mol SO2.
    assert burned["124-38-9"]["value"] == pytest.approx(44.01, rel=1e-4)
    assert burned["7732-18-5"]["value"] == pytest.approx(54.045, rel=1e-4)
    assert burned["7446-09-5"]["value"] == pytest.approx(64.06, rel=2e-4)
    assert sources["burned", "fuel", "air"]["total_mass"]["value"] == pytest.approx(162.115, rel=2e-4)
    air, water = result["totals"]["air"], result["totals"]["water"]
    # Drain: 1000 mol each of water and methane; tracer is 0.3 kg/kg of that combined mass.
    assert water["7732-18-5"]["value"] == pytest.approx(18.015, rel=1e-4)
    assert water["74-82-8"]["value"] == pytest.approx(16.0425, rel=1e-4)
    assert water["tracer"]["value"] == pytest.approx(10.21725, rel=1e-4)
    assert air["NOx"] == q(1.0, "kg")
    assert sources["factor", "M", "air"]["factors"][0]["reference"] == "Site measurement"
    # Electricity: 100 W * 1000 s * 1e-7 kg/J = 0.01 kg CO2.
    assert air["124-38-9"]["value"] == pytest.approx(88.03, rel=1e-4)
    utility = sources["utility", "electricity", "air"]["annual_mass"]["124-38-9"]
    assert utility["value"] == pytest.approx(0.01)
    assert utility == utilities(doc, options)["totals"]["annual_co2"]
    assert "combustion_dust_without_factor" in result["not_covered"]
    assert "dust" not in air

    footprint_options = {**options, "outlets": {**options["outlets"], "P_drain": "other"}}
    climate = {s["source"]: s["co2e"]["value"] for s in footprint(doc, footprint_options)["sources"]}
    assert burned["124-38-9"]["value"] == pytest.approx(climate["burned"])
    # IPCC AR6 fossil methane has GWP100 29.8. Remove its CO2e to isolate physical vent CO2.
    assert vented["124-38-9"]["value"] == pytest.approx(climate["vented"] - 29.8 * vented["74-82-8"]["value"])


def test_missing_stream_formula_and_factor_basis_are_named():
    doc = plant()
    doc["components"][0] = {"id": "methane", "name": "Unknown", "user": {
        "molar_mass_kg_mol": 0.016, "boiling_point_K": 140, "critical_temperature_K": 210,
        "critical_pressure_Pa": 4000000}}
    del doc["results"]["streams"]["drain"]
    options = {"outlets": {"P_fuel": "burned", "P_drain": "water"}, "factors": [
        {"kind": "stream", "id": "drain", "medium": "water", "substance": "extra", "factor": 1,
         "basis": "kg/kg", "reference": "Site register"}]}
    result = emissions(doc, options)
    assert result["ok"] and not result["complete"]
    assert {(m["source"], m["code"], m.get("field")) for m in result["missing"]} == {
        ("burned", "missing_formula", None), ("water", "missing_spec", "molar_flow"),
        ("factor", "missing_spec", "mass_flow")}
    assert "extra" not in result["totals"]["water"]


def test_direct_releases_without_utility_loads():
    doc = plant()
    doc["results"]["units"] = {}
    answer = emissions(doc, {"operating_time": 1000, "outlets": {"P_vent": "vented"}})
    assert answer["ok"] and answer["complete"]
    assert [s["source"] for s in answer["sources"]] == ["vented"]
    # The vent contains 1 mol/s CO2, about 44.01 kg over 1000 seconds.
    assert answer["totals"]["air"]["124-38-9"]["value"] == pytest.approx(44.01, rel=1e-4)


@pytest.mark.parametrize("options, code", [
    ([], "invalid_option"), ({"outlets": {"M": "vented"}}, "invalid_option"),
    ({"outlets": {"P_vent": "sky"}}, "invalid_option"), ({"operating_time": -1}, "out_of_range"),
    ({"factors": [{"kind": "stream", "id": "vent", "medium": "air", "substance": "CO", "factor": 1,
                   "basis": "kg/s"}]}, "invalid_option"),
    ({"factors": [{"kind": "unit", "id": "C", "medium": "air", "substance": "CO", "factor": 1,
                   "basis": "kg/kg", "basis_stream": "vent", "reference": "Test"}]}, "invalid_option"),
])
def test_bad_inputs(options, code):
    answer = emissions(plant(), options)
    assert not answer["ok"] and answer["issues"][0]["code"] == code
    json.dumps(answer, allow_nan=False)
