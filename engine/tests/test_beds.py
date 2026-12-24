"""Catalytic beds and the gas–liquid reactor on the flowsheet (T407 to T411, T417)."""

import math

import pytest

from opd_engine.fluidised_bed import fluidised_bed
from opd_engine.packed_bed import packed_bed
from opd_engine.runtime import simulate
from opd_engine.trickle_bed import trickle_bed
from opd_engine.unit_models.beds import enhancement, pellet_effectiveness
from test_unit_models import EXAMPLES, HYDROGENATION, fluidised, gas_liquid, packed, solved, trickle
from test_units_t09 import one_unit, q, st

R = 8.314462618


def codes(doc):
    return {i["code"] for i in simulate(doc)["issues"]}


# ---- packed bed (T407)

OCTENE = [{"id": "a", "name": "1-Octene", "cas": "111-66-0"}, {"id": "r", "name": "Ethylene", "cas": "74-85-1"}]


def test_expanding_gas_of_levenspiel():
    """Chemical Reaction Engineering, 3rd ed., example 18.4: A → 4 R, k = 96 L/(h kg), C_A0 = 0.1 mol/L, 2000 mol/h:
    140 kg of catalyst for 35 %. Octene and ethylene stand for A and R, whose masses fit."""
    T, W = 600.0, ((4 * math.log(1 / 0.65) - 3 * 0.35) * 2000 / (96 * 0.1))
    assert W == pytest.approx(140, abs=0.5)
    specs = {"temperature": q(T, "K"), "bed_length": q(1, "m"), "bed_diameter": q(math.sqrt(4 * W / 800 / math.pi), "m"), "particle_diameter": q(0.02, "m"), "catalyst_density": q(800, "kg/m3")}
    unit = {"id": "U", "type": "packed_bed_reactor", "specs": specs,
            "options": {"reactions": [{"stoichiometry": {"a": -1, "r": 4}, "k0": 96e-3 / 3600, "Ea": 0, "orders": {"a": 1}, "per": "catalyst_mass"}]}}
    values, states, _ = solved(one_unit(unit, OCTENE, {"in": st(T, 100 * R * T, 2000 / 3600, {"a": 1})}, ["out"], "IDEAL"))
    assert values["bed_pressure_drop"] < 1e-4 * 100 * R * T
    assert values["conversion"] == pytest.approx(0.35, abs=5e-4)
    assert values["catalyst_mass"] == pytest.approx(W)


def test_packed_bed_agrees_with_the_calculator():
    """Same bed with constant properties in `packed_bed.py`, whose own tests hold its exact cases."""
    for change in ({"temperature": q(450, "K")}, {"coolant_temperature": q(440, "K")}):
        values, states, _ = solved(packed(**change))
        cooled = "coolant_temperature" in change
        feed = {"b": 0.03 * 0.2, "h2": 0.5 * 0.2, "n2": 0.47 * 0.2, "c6": 0.0}
        mass = sum(f * m for f, m in zip(feed.values(), (0.0781118, 0.00201588, 0.0280134, 0.08415948)))
        same = packed_bed({"length": 0.5, "diameter": 0.05, "particle_diameter": 0.004, "voidage": 0.4, "inlet_flows": feed, "temperature": 450, "pressure": 1e6, "mass_flow": mass,
                           "viscosity": 2.1e-5, "molar_cp": 32.6, "isothermal": not cooled, "catalyst_density": 900, "reactions": [{**HYDROGENATION, "heat_of_reaction": -2.155e5}],
                           **({"coolant": {"temperature": 440, "ua_per_length": 50 * math.pi * 0.05}} if cooled else {})})
        assert same["ok"], same
        assert values["conversion"] == pytest.approx(same["conversion"]["b"], rel=0.03)
        # constant heat capacity and heat of reaction there; the rise of 190 K differs by 5 %
        assert values["hot_spot_temperature"] - 450 == pytest.approx(same["hot_spot"]["temperature"] - 450, rel=0.07, abs=0.1)
        assert values["bed_pressure_drop"] == pytest.approx(1e6 - same["outlet_pressure"], rel=0.05)


def test_adiabatic_bed_ends_at_the_temperature_of_the_balance():
    values, states, result = solved(packed())
    assert values["duty"] == pytest.approx(0, abs=1e-3)
    assert values["hot_spot_temperature"] == pytest.approx(states["out"]["temperature"]["value"], abs=1)
    assert "bed_enthalpy" not in {i["code"] for i in result["issues"]}
    profile = result["document"]["results"]["profiles"]["U"]
    assert profile["axis"]["values"][-1] == pytest.approx(0.5) and profile["series"]["temperature"]["values"][0] == 450


def test_pellet_and_film_limits():
    # Levenspiel, example 22.1: half order, modulus 64.4, effectiveness 0.0155
    modulus = 5e-3 / 6 * math.sqrt(1.5 * 2.35e-3 * 4500 * (101325 / 36845) ** -0.5 / (2 * 8e-10))
    assert modulus == pytest.approx(64.4, abs=0.1)
    assert pellet_effectiveness(modulus) == pytest.approx(0.0155, abs=1e-4)
    assert pellet_effectiveness(1e-5) == pytest.approx(1) and pellet_effectiveness(1e-3 / 3 * 1.001) == pytest.approx(pellet_effectiveness(1e-3 / 3 * 0.999), rel=1e-6)
    slow = dict(gas_diffusivity=q(3e-6, "m2/s"), effective_diffusivity=q(5e-7, "m2/s"), temperature=q(450, "K"))
    plain, *_ = solved(packed(temperature=q(450, "K")))
    limited, *_ = solved(packed({"transfer": "film_and_pores"}, **slow))
    free, *_ = solved(packed({"transfer": "film_and_pores"}, **{**slow, "particle_diameter": q(5e-4, "m")}, k0=1.0))
    base, *_ = solved(packed(temperature=q(450, "K"), particle_diameter=q(5e-4, "m"), k0=1.0))
    assert limited["effectiveness_inlet"] < 0.4 and limited["conversion"] < plain["conversion"]
    assert free["effectiveness_inlet"] == pytest.approx(1, abs=0.01) and free["conversion"] == pytest.approx(base["conversion"], rel=0.01)
    # a very fast reaction is limited by the film alone: X = 1 − exp(−k_c a V/Q)
    fast, _, _ = solved(packed({"transfer": "film_and_pores"}, k0=1e12, **{**slow, "bed_length": q(0.05, "m")}))
    speed, dp = fast["superficial_velocity"], 0.004
    Vm = R * 450 / 1e6
    rho = (0.03 * 0.0781118 + 0.5 * 0.00201588 + 0.47 * 0.0280134) / Vm
    mu = 2.1e-5
    sherwood = 2 + 1.1 * (rho * speed * dp / mu) ** 0.6 * (mu / (rho * 3e-6)) ** (1 / 3)
    assert fast["conversion"] == pytest.approx(1 - math.exp(-sherwood * 3e-6 / dp * 6 * 0.6 / dp * 0.05 / speed), rel=0.05)


def test_activity_of_the_catalyst_slows_the_bed():
    """T417: first order in a dilute gas, so ln(1 − X) falls in proportion to the activity."""
    fresh, *_ = solved(packed(temperature=q(450, "K"), k0=20.0))
    for order, share in ((1.0, math.exp(-0.5)), (2.0, 1 / 1.5)):
        aged, *_ = solved(packed(temperature=q(450, "K"), k0=20.0, time_on_stream=q(5e6, "s"), decay_rate=q(1e-7, "1/s"), decay_order=q(order, "1")))
        assert aged["catalyst_activity"] == pytest.approx(share)
        assert math.log(1 - aged["conversion"]) / math.log(1 - fresh["conversion"]) == pytest.approx(share, rel=0.01)


def test_packed_bed_problems():
    assert "bed_pressure" in codes(packed(particle_diameter=q(5e-5, "m"), bed_length=q(50, "m")))
    assert "missing_spec" in codes(packed({"transfer": "film_and_pores"}))
    doc = packed()
    del doc["units"][0]["specs"]["catalyst_density"]
    assert "missing_spec" in codes(doc)
    doc = packed()
    doc["units"][0]["options"]["reactions"] = []
    assert "missing_spec" in codes(doc)
    doc = packed()
    doc["units"][0]["options"]["reactions"] = [{**HYDROGENATION, "stoichiometry": {"b": -1, "c6": 1}}]
    assert "unbalanced_reaction" in codes(doc)


# ---- fluidised bed (T408)


def test_fluidised_bed_uses_the_state_of_its_feed():
    values, states, _ = solved(fluidised())
    Vm = R * 450 / 2e5
    rho = (0.01 * 0.0781118 + 0.1 * 0.00201588 + 0.89 * 0.0280134) / Vm
    area = math.pi / 4
    k = HYDROGENATION["k0"] * math.exp(-HYDROGENATION["Ea"] / (R * 450))
    direct = fluidised_bed({"superficial_velocity": 10 * Vm / area, "bed_height": 2, "bed_area": area, "particle_diameter": 1e-4, "bubble_diameter": 0.1, "particle_density": 1500, "gas_density": rho,
                            "gas_viscosity": 2.45e-5, "minimum_voidage": 0.45, "rate_constant": k, "gas_diffusivity": 2e-5})
    assert values["conversion"] == pytest.approx(direct["conversion"], rel=0.01)
    assert values["catalyst_mass"] == pytest.approx(direct["catalyst_mass"], rel=0.01)
    assert states["out"]["pressure"]["value"] == pytest.approx(2e5 - direct["pressure_drop"], rel=0.001)
    assert states["out"]["molar_flow"]["value"] == pytest.approx(10 - 3 * 10 * 0.01 * values["conversion"], rel=1e-9)


def test_fluidised_bed_problems():
    assert "fluidised_velocity" in codes(fluidised(bed_diameter=q(20, "m")))
    doc = fluidised()
    doc["units"][0]["options"]["reactions"] = [{**HYDROGENATION, "orders": {"b": 1, "h2": 1}}]
    assert "bed_first_order" in codes(doc)


# ---- trickle bed (T409)


def test_trickle_bed_takes_solubility_from_the_flash():
    values, states, _ = solved(trickle())
    area = math.pi / 4 * 0.25
    direct = trickle_bed({"length": 5, "bed_area": area, "gas_flow": values["gas_velocity"] * area, "liquid_flow": values["liquid_velocity"] * area, "gas_concentration": 10 / (values["gas_velocity"] * area),
                          "liquid_concentration": 0, "temperature": 400, "henry_constant": values["henry_volume_constant"], "k_gl_a": 0.05, "k_ls_a": 0.1, "catalyst_density": 800,
                          "rate_constant": 3e-4, "effectiveness_factor": 1, "wetting_efficiency": 1})
    assert values["conversion"] == pytest.approx(direct["conversion"], rel=1e-6)
    assert values["extent_1"] == pytest.approx(10 * values["conversion"] / 3)
    assert values["resistance_gas_liquid"] + values["resistance_liquid_solid"] + values["resistance_reaction"] == pytest.approx(1)
    # hydrogen in benzene and cyclohexane near 400 K: H of 10 to 20 kPa m³/mol is x of about 0.013 to 0.026 at 2 MPa
    assert 1e4 < values["henry_volume_constant"] < 2e4
    assert "bed_excess" in codes(trickle(bed_length=q(500, "m"), liquid=8))


# ---- gas–liquid reactor (T410)


def test_enhancement_limits():
    assert enhancement(0.01, 100) == pytest.approx(1, abs=1e-4)
    assert enhancement(3.0, 1e9) == pytest.approx(3 / math.tanh(3), rel=1e-6)
    assert enhancement(1e5, 12) == pytest.approx(12, rel=1e-3)
    # Levenspiel, example 24.6: Ha 15.84 far below E_i 556.6, taken there as E = Ha; at the end 5.01 and 56.6
    assert enhancement(15.84, 556.6) == pytest.approx(15.84, rel=0.02)
    assert enhancement(5.01, 56.6) == pytest.approx(5.01, rel=0.05)


def test_gas_liquid_reactor_regimes():
    kla, volume = 0.05, 2.0
    slow, states, _ = solved(gas_liquid(k0=1e-8))
    # kinetic regime: rate = k C_A* C_B, C_A* = p/H
    p = states["vapor"]["mole_fractions"]["h2"] * 2e6
    assert slow["reaction_rate_volume"] == pytest.approx(3e-8 * p / slow["henry_volume_constant"] * slow["liquid_reactant_concentration"], rel=0.01)
    assert slow["resistance_film"] < 0.01
    quick, states, _ = solved(gas_liquid(k0=1e-6))
    p = states["vapor"]["mole_fractions"]["h2"] * 2e6
    film = quick["henry_volume_constant"] / (kla * quick["enhancement_factor"])
    bulk = quick["henry_volume_constant"] / (3e-6 * quick["liquid_reactant_concentration"])
    assert quick["reaction_rate_volume"] == pytest.approx(p / (film + bulk), rel=1e-6)
    assert quick["reaction_rate_volume"] * volume == pytest.approx(3 * quick["extent_1"], rel=1e-6)  # what is transferred is what reacts
    assert quick["hatta_number"] == pytest.approx(math.sqrt(3e-6 * quick["liquid_reactant_concentration"] * 1e-8) / (kla / 200), rel=1e-9)
    assert quick["conversion_liquid_reactant"] == pytest.approx(quick["extent_1"] / 6)


def test_gas_liquid_reactor_that_uses_all_the_gas():
    values, states, result = solved(gas_liquid(k0=1e-3, gas=10))
    assert "gas_liquid_gas_gone" in {i["code"] for i in result["issues"]}
    assert values["conversion_gas_reactant"] > 0.999 and states["vapor"]["molar_flow"]["value"] == 0
    doc = gas_liquid()
    doc["units"][0]["options"]["reactions"][0]["orders"] = {"h2": 1}
    assert "gas_liquid_law" in codes(doc)


def test_examples_cover_the_reactors():
    assert {"packed_bed_reactor", "fluidised_bed_reactor", "trickle_bed_reactor", "gas_liquid_reactor"} <= set(EXAMPLES)
