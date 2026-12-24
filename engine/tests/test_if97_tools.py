"""Water and steam of the IF97 tables in the tools for lines, pumps, networks, tanks and relief valves (T1263), and the roughness they say they used (T1262).

Densities, viscosities and vapour pressures are those of the IAPWS releases (R7-97, R12-08); steam through a relief valve is compared with the equation
for steam of API 520 Part 1 (Napier's equation with the correction for superheat), which knows nothing of the tables.
"""

from __future__ import annotations

import math

import pytest

pytest.importorskip("thermo")

from chemicals.iapws import Psat_IAPWS, Tsat_IAPWS, iapws97_rho  # noqa: E402
from chemicals.viscosity import mu_IAPWS  # noqa: E402
from fluids.friction import friction_factor  # noqa: E402
from fluids.safety_valve import API520_A_steam  # noqa: E402

from opd_engine.adapters.steam import SteamFlasher  # noqa: E402
from opd_engine.calc.core import Problem  # noqa: E402
from opd_engine.calc.relief import relief_flow, relief_rating, rupture_disk  # noqa: E402
from opd_engine.networks import networks  # noqa: E402
from opd_engine.piping import piping  # noqa: E402
from opd_engine.pumps import pumps  # noqa: E402
from opd_engine.safety import safety  # noqa: E402

G, ATM = 9.80665, 101325.0


def water(T: float, P: float, mass_flow: float, vapor: float = 0.0) -> dict:
    """A solved flowsheet with one stream S of water."""
    rho = iapws97_rho(T, P)
    state = {"temperature": T, "pressure": P, "mass_flow": mass_flow, "vapor_fraction": vapor, "density": rho, "volumetric_flow": mass_flow / rho}
    return {"components": [{"id": "w", "name": "Water", "cas": "7732-18-5"}], "thermo": {"package": "IAPWS97"},
            "results": {"converged": True, "streams": {"S": {**{k: {"value": v} for k, v in state.items()}, "mole_fractions": {"w": 1.0}}}}}


COLD, HOT, STEAM = water(298.15, 3e5, 5.0), water(423.15, 1e6, 5.0), water(523.15, 1e6, 2.0, 1.0)


def values(result: dict) -> dict:
    assert result["ok"], result["issues"]
    return {k: v["value"] for k, v in result["values"].items()}


def friction(T: float, P: float, mass_flow: float, D: float, L: float, eps: float) -> float:
    """Pressure drop of the Darcy equation with the properties of the IAPWS releases."""
    rho = iapws97_rho(T, P)
    v = mass_flow / (rho * math.pi / 4 * D * D)
    return friction_factor(Re=rho * v * D / mu_IAPWS(T, rho), eD=eps / D) * L / D * rho * v * v / 2


@pytest.mark.parametrize("T,P,flow,vapor,diameter,limit", [(298.15, 3e5, 5.0, 0.0, 0.08, 2e-3), (423.15, 1e6, 5.0, 0.0, 0.08, 0.01), (523.15, 1e6, 2.0, 1.0, 0.15, 0.01)])
def test_line(T, P, flow, vapor, diameter, limit):
    found = values(piping(water(T, P, flow, vapor), {"type": "line", "stream": "S", "length": 40, "diameter": diameter}))
    assert found["pressure_drop"] == pytest.approx(friction(T, P, flow, diameter, 40, 4.6e-5), rel=limit)
    assert found["roughness"] == 4.6e-5  # an empty field of this tool is commercial steel


def test_pump_and_its_vapour_pressure():
    request = {"stream": "S", "curve": [{"flow": 0, "head": 40}, {"flow": 0.005, "head": 38}, {"flow": 0.01, "head": 32}], "static_head": 10,
               "line": {"length": 300, "diameter": 0.07, "roughness": 4.6e-5}, "suction": {"height": 2.0}}
    rho = iapws97_rho(423.15, 1e6)
    found = values(pumps(HOT, request))
    assert found["density"] == pytest.approx(rho, rel=1e-9)
    assert found["npsh_available"] == pytest.approx((1e6 - Psat_IAPWS(423.15)) / (rho * G) + 2.0, rel=1e-6)
    assert found["head"] == pytest.approx(10 + friction(423.15, 1e6, found["mass_flow"], 0.07, 300, 4.6e-5) / (rho * G), rel=0.01)
    assert found["roughness"] == 4.6e-5
    assert not pumps(STEAM, request)["ok"]


def test_network():
    line = {"id": "1", "from": "A", "to": "B", "length": 50, "diameter": 0.05}
    result = networks(COLD, {"type": "network", "stream": "S", "nodes": [{"id": "A", "elevation": 0, "pressure": 4e5}, {"id": "B", "elevation": 0, "demand": 0.004}], "pipes": [line]})
    rho = iapws97_rho(298.15, 3e5)
    assert values(result)["density"] == pytest.approx(rho, rel=1e-9)
    assert result["pipes"][0]["pressure_drop"]["value"] == pytest.approx(friction(298.15, 3e5, 0.004 * rho, 0.05, 50, 0.0), rel=2e-3)
    assert result["pipes"][0]["roughness"]["value"] == 0.0  # an empty field of this tool is a smooth wall
    assert not networks(STEAM, {"type": "network", "stream": "S", "nodes": [], "pipes": []})["ok"]


def test_economic_diameter():
    found = values(networks(COLD, {"type": "economic_diameter", "stream": "S", "length": 100, "hours": 8000, "pump_efficiency": 0.7, "power_price": 0.1, "cost_reference": 80,
                                   "reference_diameter": 0.1, "cost_exponent": 1.2, "rate": 0.1, "years": 10}))
    assert found["roughness"] == 4.6e-5
    assert found["pressure_drop"] == pytest.approx(friction(298.15, 3e5, 5.0, found["diameter"], 100, 4.6e-5), rel=2e-3)


def test_tank_takes_the_vapour_pressure_of_the_tables():
    assert values(safety(COLD, {"type": "tank", "stream": "S", "time": 3600}))["vapor_pressure"] == pytest.approx(Psat_IAPWS(298.15), rel=1e-9)
    hot = safety(HOT, {"type": "tank", "stream": "S", "time": 3600})
    assert hot["roof"] == "pressure"


@pytest.mark.parametrize("P,T", [(5e5, 450.0), (1e6, 523.15), (4e6, 623.15), (8e6, 723.15)])
def test_superheated_steam_through_a_valve(P, T):
    relieving = ATM + 1.1 * (P - ATM)
    steam = API520_A_steam(m=2.0, T=T, P1=relieving)
    stream = water(T, 0.9 * P, 2.0, 1.0)
    sized = values(safety(stream, {"type": "relief", "stream": "S", "case": "gas", "set_pressure": P, "temperature": T}))
    integrated = values(relief_flow(stream, {"stream": "S", "set_pressure": P, "temperature": T}))
    assert sized["compressibility"] == pytest.approx(relieving * 0.01801528 / (iapws97_rho(T, relieving) * 8.314462618 * T), rel=1e-6)
    assert sized["area"] == pytest.approx(steam, rel=0.04)
    assert integrated["discharge_coefficient"] == 0.975
    assert integrated["area"] == pytest.approx(steam, rel=0.03)


@pytest.mark.parametrize("P", [5e5, 1e6, 4e6])
def test_saturated_steam_through_a_valve(P):
    relieving = ATM + 1.1 * (P - ATM)
    found = values(relief_flow(COLD, {"stream": "S", "set_pressure": P, "condition": "quality", "quality": 1.0}))
    assert found["relieving_temperature"] == pytest.approx(Tsat_IAPWS(relieving), rel=1e-9)
    assert found["area"] == pytest.approx(API520_A_steam(m=5.0, T=Tsat_IAPWS(relieving), P1=relieving), rel=0.03)


def test_water_through_a_valve():
    """Cold water follows Bernoulli's equation; water near its boiling point flashes in the nozzle and passes less."""
    request = {"stream": "S", "set_pressure": 1e6}
    relieving = ATM + 1.1 * (1e6 - ATM)
    cold = values(relief_flow(COLD, request))
    assert cold["mass_flux"] == pytest.approx(math.sqrt(2 * iapws97_rho(298.15, relieving) * (relieving - ATM)), rel=1e-3)
    assert values(safety(COLD, {"type": "relief", "case": "liquid", **request}))["area"] == pytest.approx(cold["area"], rel=1e-3)
    warm = values(relief_flow(COLD, {**request, "temperature": 440.0}))
    assert warm["throat_pressure"] == pytest.approx(Psat_IAPWS(440.0), rel=2e-3)
    assert warm["mass_flux"] == pytest.approx(math.sqrt(2 * iapws97_rho(440.0, relieving) * (relieving - Psat_IAPWS(440.0))), rel=2e-3)


def test_fire_takes_the_latent_heat_of_the_tables():
    found = values(safety(COLD, {"type": "relief", "stream": "S", "case": "fire", "set_pressure": 1e6, "wetted_area": 20.0}))
    T = found["temperature"]  # equation of Clausius and Clapeyron
    slope = (Psat_IAPWS(T + 0.01) - Psat_IAPWS(T - 0.01)) / 0.02
    latent = T * slope * (1 / iapws97_rho(T, found["relieving_pressure"] - 1.0) - 1 / iapws97_rho(T, found["relieving_pressure"] + 1.0))
    assert found["latent_heat"] == pytest.approx(latent, rel=1e-3)
    assert found["heat_input"] == pytest.approx(43200 * 20.0**0.82, rel=1e-9)


def test_lines_of_a_relief_device_take_dry_steam_only():
    dry = water(700.0, 1e6, 2.0, 1.0)
    lines = {"inlet_length": 1.0, "inlet_diameter": 0.08, "outlet_length": 5.0, "outlet_diameter": 0.1}
    found = values(relief_rating(dry, {"stream": "S", "set_pressure": 1e6, "orifice": "J", **lines}))
    assert found["capacity"] == pytest.approx(2.0 * 0.00083032092 / API520_A_steam(m=2.0, T=700.0, P1=ATM + 1.1 * (1e6 - ATM)), rel=0.03)
    assert found["roughness"] == 4.5e-5
    assert values(rupture_disk(dry, {"stream": "S", "design_pressure": 1e6, "diameter": 0.05, "inlet_length": 1.0, "outlet_length": 3.0}))["roughness"] == 4.5e-5
    with pytest.raises(Problem, match="relief_two_phase_line"):  # 250 °C would become wet on the way to the atmosphere
        relief_rating(STEAM, {"stream": "S", "set_pressure": 1e6, "orifice": "J", **lines})


def test_saturation_from_a_temperature():
    state = SteamFlasher().flash(T=373.15, VF=0.25)
    assert state.P == pytest.approx(Psat_IAPWS(373.15), rel=1e-12) and state.VF == 0.25 and state.T == pytest.approx(373.15, abs=1e-6)
    for wrong in ({"T": 700.0, "VF": 0.0}, {"T": 300.0}, {"VF": 0.5}):
        with pytest.raises(ValueError):
            SteamFlasher().flash(**wrong)
