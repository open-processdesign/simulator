import json
import math

import pytest

from opd_engine.packed_bed import packed_bed


REACTION = {"stoichiometry": {"A": -1, "B": 1}, "k0": 1, "orders": {"A": 1}, "heat_of_reaction": -2000}
BED = {"length": 2.0, "diameter": math.sqrt(4 * 0.002 / math.pi), "particle_diameter": 0.01,
       "voidage": 0.5, "temperature": 300, "pressure": 100000, "mass_flow": 2,
       "viscosity": 0.001, "molar_cp": 40, "phase": "liquid", "density": 1000,
       "pressure_drop": False, "inlet_flows": {"A": 1, "B": 0}, "reactions": [REACTION]}


def solve(**changes):
    result = packed_bed({**BED, **changes})
    assert result["ok"], result
    json.dumps(result, allow_nan=False)
    return result


def test_isothermal_first_order_no_pressure_loss():
    result = solve(isothermal=True)
    profiles = result["profiles"]
    # 0.002 m² area and 0.002 m³/s give u=1 m/s. k=1/s gives F_A=e^(-x).
    assert result["conversion"]["A"] == pytest.approx(1 - math.exp(-2), rel=1e-8)
    for x, a, b in zip(profiles["position"], *profiles["flows"].values()):
        assert a == pytest.approx(math.exp(-x), abs=2e-9)
        assert a + b == pytest.approx(1)
    assert profiles["temperature"] == [300] * len(profiles["position"])
    assert result["outlet_pressure"] == 100000


@pytest.mark.parametrize("phase", ["liquid", "gas"])
def test_ergun_alone(phase):
    # Area=1 m², inlet u=0.2 m/s, rho=1000 kg/m³, dp=0.01 m, eps=1/2.
    # Ergun's viscous term is 600 Pa/m, its inertial term is 28000 Pa/m.
    # Liquid drops 28600 Pa in 1 m; gas gradient scales as P_in/P.
    ideal_vm = 8.314462618 * 300 / 100000
    flow = 0.2 / ideal_vm if phase == "gas" else 1
    result = solve(phase=phase, diameter=math.sqrt(4 / math.pi), length=1,
                   inlet_flows={"A": flow, "B": 0}, mass_flow=200, pressure_drop=True, reactions=[])
    expected = 71400 if phase == "liquid" else math.sqrt(100000**2 - 2 * 100000 * 28600)
    assert result["outlet_pressure"] == pytest.approx(expected)
    assert result["conversion"]["A"] == 0


def test_zero_pressure_reports_ergun_limit():
    result = packed_bed({**BED, "diameter": math.sqrt(4 / math.pi), "length": 4,
                         "mass_flow": 200, "pressure_drop": True, "reactions": []})
    assert not result["ok"]
    issue = result["issues"][0]
    assert issue["code"] == "reactor_not_converged"
    # With 28600 Pa/m loss the zero would occur at 100000/28600 = 3.49650 m.
    assert "pressure reaches zero at 3.4965" in issue["params"]["detail"]
    json.dumps(result, allow_nan=False)


def test_adiabatic_rise_and_zero_wall_exchange():
    adiabatic = solve()
    no_wall = solve(coolant={"temperature": 280, "ua_per_length": 0, "heat_capacity_flow": 20})
    # 2000 J/mol liberated times X mol/s reacted over 40 W/K gives 50 X K.
    end_temperature = 300 + 50 * (1 - math.exp(-2))
    assert adiabatic["hot_spot"] == pytest.approx({"temperature": end_temperature, "position": 2})
    assert no_wall["profiles"]["temperature"] == pytest.approx(adiabatic["profiles"]["temperature"])


def test_constant_coolant_and_interior_hot_spot():
    result = solve(coolant={"temperature": 300, "ua_per_length": 80})
    # Excess temperature θ obeys θ'+2θ=50e^-x with θ(0)=0. Thus
    # θ=50(e^-x-e^-2x), maximized at x=ln(2) with θ=12.5 K.
    assert result["hot_spot"] == pytest.approx({"temperature": 312.5, "position": math.log(2)}, rel=1e-7)
    assert result["profiles"]["coolant_temperature"][-1] == 300


def test_co_current_coolant_conserves_energy():
    result = solve(reactions=[], coolant={"temperature": 280, "ua_per_length": 40, "heat_capacity_flow": 40})
    T = result["profiles"]["temperature"][-1]
    Tc = result["profiles"]["coolant_temperature"][-1]
    # Equal heat-capacity flows pin the average at 290 K. Difference decays
    # with exponent -(40/40 + 40/40)*2 = -4, from an inlet difference of 20 K.
    assert (T + Tc) / 2 == pytest.approx(290)
    assert T - Tc == pytest.approx(20 * math.exp(-4), rel=1e-6)


def test_spherical_effectiveness_matches_direct_input():
    # k_pellet=1/(1-0.5)=2/s; R=0.005 m and D_eff=1.25e-5 m²/s give phi=2.
    # Sphere solution at phi=2 gives eta=0.805972081... and outlet F_A=e^(-2 eta).
    eta = 0.805972081091322
    direct = solve(isothermal=True, effectiveness=eta)
    diffusion = solve(isothermal=True, effective_diffusivity=1.25e-5)
    assert direct["conversion"]["A"] == pytest.approx(1 - math.exp(-2 * eta))
    assert diffusion["conversion"]["A"] == pytest.approx(direct["conversion"]["A"], rel=1e-8)
    assert solve(isothermal=True, effective_diffusivity=1e7)["conversion"]["A"] == pytest.approx(
        1 - math.exp(-2), rel=1e-8)


def test_eley_rideal_with_catalyst_mass():
    law = {"stoichiometry": {"A": -1, "B": -1, "C": 2}, "k0": 2e-6, "per": "catalyst_mass",
           "eley_rideal": {"adsorbed": "A", "fluid": "B", "K0": 0}}
    result = solve(isothermal=True, inlet_flows={"A": 1, "B": 1, "C": 0}, reactions=[law], catalyst_density=500)
    # F_A=F_B. The catalyst loading is 1 kg per metre of bed, and C_A=500 F_A.
    # Therefore dF_A/dx=-0.5 F_A², giving F_A=1/(1+0.5*2)=0.5 at the outlet.
    assert result["conversion"] == pytest.approx({"A": 0.5, "B": 0.5})
    assert result["profiles"]["flows"]["C"][-1] == pytest.approx(1)


@pytest.mark.parametrize("changes,code", [
    ({"voidage": 1}, "out_of_range"),
    ({"molar_cp": 0}, "out_of_range"),
    ({"inlet_flows": {"A": 0, "B": 0}}, "invalid_option"),
    ({"effectiveness": 1.1}, "out_of_range"),
    ({"coolant": {"temperature": 280, "ua_per_length": -10}}, "out_of_range"),
    ({"reactions": [{**REACTION, "orders": {"A": 2}}], "effective_diffusivity": 1e-5}, "invalid_option"),
])
def test_invalid_request(changes, code):
    result = packed_bed({**BED, **changes})
    assert not result["ok"]
    assert result["issues"][0]["code"] == code
    json.dumps(result, allow_nan=False)
