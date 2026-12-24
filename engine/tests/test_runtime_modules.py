"""The functions the app calls for the engine modules of 24 December 2026.

Each case is one small request. The numbers themselves are checked in the
tests of each module; here the answer has to come back whole through JSON.
"""

import json
import math

import pytest

pytest.importorskip("thermo")

from opd_engine import runtime


def q(value, unit):
    return {"value": value, "unit": unit}


def _feed():
    return {"name": "Methanol and water", "thermo": {"package": "IDEAL"}, "components": [
        {"id": "water", "name": "Water", "cas": "7732-18-5"}, {"id": "methanol", "name": "Methanol", "cas": "67-56-1"}],
        "units": [{"id": "F", "type": "feed"}, {"id": "H", "type": "heater", "specs": {"temperature": q(330, "K")}},
                  {"id": "P", "type": "product"}],
        "streams": [{"id": "S1", "from": {"unit": "F", "port": "out"}, "to": {"unit": "H", "port": "in"},
                     "state": {"temperature": q(300, "K"), "pressure": q(101325, "Pa"), "molar_flow": q(10, "mol/s"),
                               "mole_fractions": {"water": 0.8, "methanol": 0.2}}},
                    {"id": "S2", "from": {"unit": "H", "port": "out"}, "to": {"unit": "P", "port": "in"}}]}


_T = {"kind": "unit", "id": "H", "field": "temperature"}
_DUTY = {"kind": "unit", "id": "H", "field": "duty"}
_T2 = {"kind": "stream", "id": "S2", "field": "temperature"}
_STREAMS = [
    {"id": "H1", "side": "hot", "supply_temperature": 450, "target_temperature": 350, "heat_capacity_flow": 2000},
    {"id": "C1", "side": "cold", "supply_temperature": 300, "target_temperature": 420, "heat_capacity_flow": 1500}]
_STEAM = {"headers": [{"id": "HP", "pressure": 1e6, "balance": "B"}],
          "boilers": [{"id": "B", "header": "HP", "efficiency": 0.8, "heating_value": 50e6}],
          "users": [{"id": "U", "header": "HP", "duty": 2e6, "condensate_temperature": 300, "return_share": 0.75}],
          "deaerator": {"pressure": 1e6, "temperature": 300, "makeup_temperature": 300}}

_GAS = {"name": "Ethane and propane", "thermo": {"package": "PR"}, "units": [], "streams": [], "components": [
    {"id": "ethane", "name": "Ethane", "cas": "74-84-0"}, {"id": "propane", "name": "Propane", "cas": "74-98-6"}]}

# name: (needs a document, or the document itself, request, a key that must be in the answer)
CASES = {
    "material_schedule": (True, {"rows": [
        {"node": {"kind": "unit", "id": "H"}, "part": "shell", "material": "Example alloy", "grade": "Example grade",
         "corrosion_allowance": 0, "design_temperature": 350, "design_pressure": 150000, "status": "proposed",
         "reference": {"document": "Example specification", "edition": "1", "page": "7"}}]}, "rows"),
    "sankey": (True, {"mode": "mass"}, "links"),
    "exchanger_network": (True, {"approach": 10, "streams": _STREAMS}, None),
    "pareto": (True, {"variables": [{"variable": _T, "lower": 310, "upper": 330}], "divisions": 2,
                      "objectives": [{"objective": _DUTY, "goal": "minimize"}, {"objective": _T2, "goal": "maximize"}]}, "points"),
    "kinetic_regression": (False, {
        "reaction": {"stoichiometry": {"A": -1, "B": 1}, "k0": 0.2, "Ea": 0, "orders": {"A": 1}},
        "experiments": [{"temperature": 300, "initial": {"A": 6, "B": 0}, "points": [
            {"time": t, "concentrations": {"A": 6 * math.exp(-0.1 * t)}} for t in (2, 5, 10, 20)]}],
        "fit": ["k0"]}, "parameters"),
    "waste": (True, {"operating_time": 28800000, "outlets": {"P": {"type": "liquid", "limits": [
        {"metric": "total_organic_carbon", "max": 11}]}}}, "outlets"),
    "emissions": (True, {"operating_time": 28800000, "outlets": {"P": "water"}}, "totals"),
    "sds_links": (True, {"as_of": "2024-03-01", "max_age_days": 365, "records": [
        {"cas": "67-56-1", "supplier": "Example supplier", "product_name": "Example product", "language": "en",
         "jurisdiction": "Example", "revision_date": "2024-02-29", "version": "2", "url": "https://example.invalid/sds.pdf"}]}, None),
    "ghs": (True, {"records": [
        {"cas": "67-56-1", "jurisdiction": "Example", "hazard_class": "Example class", "category": "2", "h_code": "H225",
         "pictogram": "GHS02", "signal_word": "Danger", "source": "Example", "date": "2024-02-29"}]}, "jurisdictions"),
    "compatibility": (True, {"records": [
        {"kind": "component", "pair": ["water", "methanol"], "result": "caution", "hazard_text": "Example text",
         "evidence": {"source": "Example", "date": "2024-02-29"},
         "review": {"name": "Example reviewer", "date": "2024-03-01", "status": "reviewed"}}]}, None),
    "packed_bed": (False, {
        "length": 2.0, "diameter": 0.3, "particle_diameter": 0.01, "voidage": 0.45, "temperature": 300, "pressure": 300000,
        "mass_flow": 2, "viscosity": 0.001, "molar_cp": 40, "phase": "liquid", "density": 1000, "inlet_flows": {"A": 1, "B": 0},
        "reactions": [{"stoichiometry": {"A": -1, "B": 1}, "k0": 1, "orders": {"A": 1}, "heat_of_reaction": -2000}]}, "conversion"),
    "fluidised_bed": (False, {
        "superficial_velocity": 0.005, "bed_height": 3, "bed_area": 2, "particle_diameter": 0.001, "bubble_diameter": 0.01,
        "particle_density": 101, "gas_density": 1, "gas_viscosity": 0.001, "minimum_voidage": 0.5, "rate_constant": 0.00002,
        "gas_diffusivity": 1e-5}, "conversion"),
    "trickle_bed": (False, {
        "length": 1, "bed_area": 1, "gas_flow": 1, "liquid_flow": 1, "gas_concentration": 1, "liquid_concentration": 0,
        "temperature": 300, "henry_constant": 2500, "k_gl_a": 2, "k_ls_a": 12, "catalyst_density": 2, "rate_constant": 12,
        "wetting_efficiency": 0.5, "effectiveness_factor": 0.5}, "conversion"),
    "reactive_distillation": (False, {
        "feed": {"A": 1, "B": 1}, "relative_volatilities": {"A": 2, "B": 1}, "stages": 2, "feed_stage": 2, "distillate_rate": 1,
        "reflux_ratio": 1, "reaction": {"stoichiometry": {"A": -1, "B": 1}},
        "reactive_stages": [{"stage": 2, "equilibrium_constant": 2}]}, "conversion"),
    "steam_network": (False, _STEAM, "totals"),
    "optimise_steam_network": (False, {**_STEAM, "prices": {"fuel": 1e-8, "water": 0.002, "buy_power": 3e-8, "sell_power": 2e-8}}, "totals"),
    "agitator": (False, {"density": 1000, "viscosity": 1, "speed": 2, "liquid_volume": 2, "impellers": [
        {"diameter": 0.5, "power_number": 4, "laminar_constant": 125, "laminar_reynolds_max": 150}],
        "gear_efficiency": 0.9, "motor_efficiency": 0.8, "margin": 0.2, "motor_sizes": [1000, 1500, 2000]}, "motor_size"),
    "parallel": (False, {"document": _feed(), "cases": [{"inputs": [{"variable": _T, "value": 320}]}]}, "results"),
    "solid_liquid": (True, {"type": "solubility", "components": ["water", "methanol"], "t_min": 253, "t_max": 273, "points": 5}, "columns"),
    "envelope_lines": (_GAS, {"mole_fractions": {"ethane": 0.5, "propane": 0.5}, "qualities": [0, 0.5, 1],
                              "critical_locus": True, "locus_points": 11}, "critical_locus"),
    "prsv": (_GAS, {"compounds": {"ethane": {"kappa1": 0.02, "temperatures": [220]}, "propane": {"kappa1": 0.03}},
                    "mixture": {"mole_fractions": {"ethane": 0.5, "propane": 0.5}, "temperatures": [260]}}, "mixture"),
    "gerg2008": (False, {"temperature": 300, "pressure": 5e6, "composition": {"methane": 0.9, "ethane": 0.06, "nitrogen": 0.04}}, "z"),
    "find_emission_factors": (False, {"region": "CAMX", "year": 2023}, "factors"),
    "list_mass_transfer_correlations": (False, {}, "correlations"),
    "evaluate_mass_transfer_correlation": (False, {"correlation": "ranz_marshall", "Re": 25, "Sc": 1,
        "length": 0.01, "diffusivity": 0.0001}, "Sh"),
    "compare_mass_transfer_correlations": (False, {"geometry": "sphere", "Re": 25, "Sc": 1, "length": 0.01,
        "diffusivity": 0.0001}, "results"),
    "electrolyte_nrtl": (False, {"substances": [{"formula": "NaCl", "molality": 1}]}, "water_activity"),
    "kinetics_library": (False, {"component": "111-82-0", "temperature": 350}, "records"),
    "fouling": (False, {"side": "tube", "temperature": 303.15, "velocity": 0.265258}, "records"),
    "diffusion_data": (False, {"a": "7440-37-1", "b": "7440-59-7"}, "records"),
    "material_properties": (False, {"material": "stainless_steel_316", "temperature": 383.15}, "records"),
    "cost_correlations": (False, {"equipment": "packaged_jet_venturi", "material": "carbon_steel",
        "size": 0.4719474432}, "records"),
    "list_tray_correlations": (False, {"tray_type": "sieve"}, "records"),
    "list_tray_geometry": (False, {}, "records"),
    "structured_packings": (False, {}, "records"),
    "evaluate_tray_correlation": (False, {"id": "bennett_1983", "liquid_flow": 0.00004111111111111111,
        "weir_height": 0.015, "weir_length": 0.1, "liquid_density": 1000, "gas_density": 2.5, "bubbling_velocity": 0.8222222222222222}, "value"),
    "compare_tray_correlations": (False, {"id": "bennett_1983", "liquid_flow": 0.00004111111111111111,
        "weir_height": 0.015, "weir_length": 0.1, "liquid_density": 1000, "gas_density": 2.5, "bubbling_velocity": 0.8222222222222222, "baseline": 0.01914668}, "difference"),
    "catalyst_data": (False, {}, "records"),
}


def answer(name, request, doc):
    call = getattr(runtime, f"{name}_json")
    needs = CASES[name][0]
    args = [json.dumps(needs if isinstance(needs, dict) else doc)] if needs else []
    return json.loads(call(*args, json.dumps(request)))


@pytest.fixture(scope="module")
def solved():
    result = json.loads(runtime.simulate_json(json.dumps(_feed())))
    assert result["converged"], result["issues"]
    return result["document"]


@pytest.mark.parametrize("name", CASES)
def test_answer_through_json(name, solved):
    _, request, key = CASES[name]
    result = answer(name, request, solved)
    assert result["ok"], result
    assert key is None or result[key]


@pytest.mark.parametrize("name", CASES)
def test_empty_request_gives_issues(name, solved):
    result = answer(name, {}, solved)
    if not result["ok"]:
        issue = result["issues"][0]
        assert issue["severity"] == "error" and issue["message_key"] == f"issues.{issue['code']}"


def test_exchanger_network_from_the_document_and_its_check(solved):
    assert answer("exchanger_network", {"approach": 10}, solved)["ok"]
    request = CASES["exchanger_network"][1]
    network = answer("exchanger_network", request, solved)
    assert answer("exchanger_network", {**request, "network": network}, None)["ok"]
