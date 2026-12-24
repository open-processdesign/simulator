"""User-defined components (T149A)."""

import copy

import jsonschema
import pytest

pytest.importorskip("thermo")

from test_wilson_henry import SCHEMA

from opd_engine.adapters.reference import _Thermo
from opd_engine.models import Flowsheet
from opd_engine.runtime import component_properties, simulate

ACETONE = {"id": "a", "name": "acetone", "user": {"joback_groups": {"-CH3": 2, ">C=O (nonring)": 1}}}
BENZENE = {"molar_mass_kg_mol": 0.07811184, "boiling_point_K": 353.23, "critical_temperature_K": 562.05,
           "critical_pressure_Pa": 4.895e6, "acentric_factor": 0.2103}
TOLUENE = {"id": "tol", "name": "toluene", "cas": "108-88-3"}


def q(value, unit):
    return {"value": value, "unit": unit}


def values(component):
    (row,) = component_properties({"components": [component]})
    assert row["error"] is None, row["error"]
    return {p["name"]: p["value"] for p in row["properties"]}, {p["name"]: p["source"] for p in row["properties"]}


def flasher(components, package="PR", parameters=()):
    return _Thermo(Flowsheet.model_validate({"format": "opd-flowsheet", "version": "0.1", "name": "t", "units": [],
                                             "streams": [], "components": components,
                                             "thermo": {"package": package, "binary_parameters": list(parameters)}}))


def test_joback_example_for_acetone():
    # Published worked example: Tb 322.11 K, Tc 500.559 K, Pc 48.025 bar, Vc 209.5 cm³/mol,
    # Hf −217.83 kJ/mol, Gf −154.54 kJ/mol, Cp(300 K) 75.33 J/(mol·K).
    v, source = values(ACETONE)
    assert v["boiling_point"] == pytest.approx(322.11, abs=0.01)
    assert v["critical_temperature"] == pytest.approx(500.559, abs=0.01)
    assert v["critical_pressure"] == pytest.approx(48.025e5, rel=1e-4)
    assert v["critical_volume"] == pytest.approx(209.5e-6, rel=1e-6)
    assert v["heat_of_formation"] == pytest.approx(-217830, abs=1)
    assert v["gibbs_of_formation"] == pytest.approx(-154540, abs=1)
    assert v["molar_mass"] == pytest.approx(0.05808, abs=1e-5)
    assert source["critical_temperature"] == "joback" and source["acentric_factor"] == "correlation"
    assert flasher([ACETONE]).props.HeatCapacityGases[0](300.0) == pytest.approx(75.33, abs=0.02)


def test_an_entered_value_wins_over_an_estimate():
    v, source = values({**ACETONE, "user": {**ACETONE["user"], "boiling_point_K": 329.2}})
    assert v["boiling_point"] == 329.2 and source["boiling_point"] == "user"
    assert v["critical_temperature"] == pytest.approx(500.559 * 329.2 / 322.11, rel=1e-4)


def test_a_user_copy_of_benzene_behaves_like_the_database_component():
    user = flasher([{"id": "b", "name": "b", "user": BENZENE}, TOLUENE])
    # The database pair has a small k_ij, which the user component cannot have.
    known = flasher([{"id": "b", "name": "b", "cas": "71-43-2"}, TOLUENE],
                    parameters=[{"i": "b", "j": TOLUENE["id"], "name": "kij", "value": 0.0, "source": "user"}])
    a, b = (th.flash_raw([0.5, 0.5], T=370.0, P=101325.0) for th in (user, known))
    assert [i.code for i in user.issues] == ["missing_binary_parameter"]
    assert a.VF == pytest.approx(b.VF, abs=0.02)
    assert a.gas.zs[0] == pytest.approx(b.gas.zs[0], abs=0.005)


def test_entered_heat_capacity_and_antoine_equation():
    component = {"id": "b", "name": "b", "user": {
        **BENZENE, "gas_heat_capacity": {"coefficients": [10.0, 0.25], "T_min": 280, "T_max": 600},
        "antoine": {"A": 9.0, "B": 1200.0, "C": -50.0, "T_min": 280, "T_max": 400}}}
    th = flasher([component, TOLUENE], "IDEAL")
    assert th.props.HeatCapacityGases[0](400.0) == pytest.approx(110.0)
    assert th.flash_raw([1.0, 0.0], T=350.0, VF=0.0).P == pytest.approx(10 ** (9.0 - 1200.0 / 300.0), rel=1e-6)


def flowsheet(unit, package="PR", user=BENZENE):
    return {"format": "opd-flowsheet", "version": "0.1", "name": "t", "thermo": {"package": package},
            "components": [{"id": "b", "name": "b", "user": copy.deepcopy(user)}, TOLUENE],
            "units": [{"id": "F", "type": "feed"}, unit, {"id": "P", "type": "product"}],
            "streams": [{"id": "S1", "from": {"unit": "F", "port": "out"}, "to": {"unit": "U", "port": "in"}, "state": {
                "temperature": q(330.0, "K"), "pressure": q(2e5, "Pa"), "molar_flow": q(1.0, "mol/s"),
                "mole_fractions": {"b": 0.5, "tol": 0.5}}},
                {"id": "S2", "from": {"unit": "U", "port": "out"}, "to": {"unit": "P", "port": "in"}}]}


@pytest.mark.parametrize("package", ["IDEAL", "PR", "NRTL", "WILSON"])
def test_heater_with_a_user_component(package):
    out = simulate(flowsheet({"id": "U", "type": "heater", "specs": {"temperature": q(360.0, "K")}}, package))
    assert out["converged"], out["issues"]
    jsonschema.validate(out["document"], SCHEMA)
    # heat capacities of liquid benzene and toluene from their data; the user's benzene has only estimates
    data = flasher([{"id": "b", "name": "b", "cas": "71-43-2"}, TOLUENE]).props.HeatCapacityLiquids
    expected = 30.0 * sum(0.5 * cp(345.0) for cp in data)
    assert expected == pytest.approx(4760, rel=0.01)
    assert out["document"]["results"]["units"]["U"]["duty"]["value"] == pytest.approx(expected, rel=0.15)


def test_a_reactor_needs_the_formation_enthalpy():
    reactor = {"id": "U", "type": "yield_reactor", "specs": {"temperature": q(400.0, "K")}, "options": {"yields": {"b": 0.5, "tol": 0.5}}}
    out = simulate(flowsheet(reactor))
    assert not out["converged"] and "missing_formation_data" in {i["code"] for i in out["issues"]}
    assert simulate(flowsheet(reactor, user={**BENZENE, "heat_of_formation_J_mol": 82900.0}))["converged"]


@pytest.mark.parametrize("user,text", [
    ({"boiling_point_K": 350.0}, "molar mass, critical temperature, critical pressure"),
    ({"joback_groups": {"CH9": 1}}, "unknown Joback group"),
    ({**BENZENE, "critical_temperature_K": 300.0}, "above the boiling point"),
])
def test_incomplete_or_wrong_data(user, text):
    component = {"id": "b", "name": "b", "user": user}
    assert text in component_properties({"components": [component]})[0]["error"]
    out = simulate(flowsheet({"id": "U", "type": "heater", "specs": {"temperature": q(360.0, "K")}}, user=user))
    assert not out["converged"] and "unknown_component_data" in {i["code"] for i in out["issues"]}


def test_exactly_one_kind_of_component():
    doc = flowsheet({"id": "U", "type": "heater", "specs": {"temperature": q(360.0, "K")}})
    doc["components"][0]["cas"] = "71-43-2"
    assert "invalid_document" in {i["code"] for i in simulate(doc)["issues"]}


def test_app_lists_every_joback_group():
    from pathlib import Path

    from opd_engine.adapters.user_component import GROUPS

    listed = (Path(__file__).resolve().parents[2] / "web" / "src" / "pages" / "jobackGroups.ts").read_text(encoding="utf-8")
    assert [line.strip()[1:-2] for line in listed.splitlines() if line.startswith('  "')] == list(GROUPS)


@pytest.mark.parametrize("data,code", [
    ({"user": {"boiling_point_K": 300}}, "incomplete"),
    ({"user": {"joback_groups": {"-XX": 1}}}, "group"),
    ({"formula": "??", "user": BENZENE}, "formula"),
    ({"formula": "Xx2", "user": BENZENE}, "formula"),
    ({"user": {**BENZENE, "boiling_point_K": 600}}, "critical"),
    ({"user": {**BENZENE, "critical_pressure_Pa": 10}}, "invalid"),
])
def test_form_problems_have_codes(data, code):
    (row,) = component_properties({"components": [{"id": "x", "name": "x", **data}]})
    assert row["code"] == code and row["properties"] == []
