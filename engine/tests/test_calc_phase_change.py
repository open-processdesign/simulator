"""Condensing and boiling coefficients (T421, T428, T429) against textbook examples."""

import copy
import json
import math
from pathlib import Path

import pytest

from opd_engine.calc import run
from opd_engine.runtime import simulate

STEAM = {"saturation_temperature": 373.15, "pressure": 101325.0, "critical_pressure": 22.064e6, "molar_mass": 0.018015, "latent_heat": 2.257e6,
         "density_liquid": 957.9, "density_vapor": 0.596, "viscosity_liquid": 279e-6, "viscosity_vapor": 12.3e-6, "conductivity_liquid": 0.680,
         "specific_heat_liquid": 4217.0, "surface_tension": 0.0589}
TUBE = {"mass_flow": 0.02, "diameter": 0.02, "length": 3.0}
PLATE = {"mass_flow": 0.01, "plate_width": 0.3, "length": 1.0, "gap": 0.003, "corrugation_pitch": 0.01, "chevron_angle": 45.0, "heat_flux": 25000.0}


def solve(service, fluid=STEAM, **sizes):
    answer = run("phase_change", None, {"service": service, "fluid": fluid, **sizes})
    assert answer["ok"], answer["issues"]
    return answer, {k: v["value"] for k, v in answer["values"].items()}


def test_vertical_cylinder_of_incropera_example_10_3():
    film = {**STEAM, "density_liquid": 975.0, "viscosity_liquid": 375e-6, "conductivity_liquid": 0.668, "specific_heat_liquid": 4193.0}
    _, v = solve("condensing_wall", film, length=1.0, temperature_difference=50.0)
    assert v["film_reynolds"] == pytest.approx(1177, rel=0.005)
    assert v["heat_flux"] * math.pi * 0.08 == pytest.approx(66.6e3, rel=0.002)


def test_condenser_tubes_of_incropera_example_10_4():
    """400 tubes in a square: 0.463 kg/s per metre of tube."""
    film = {**STEAM, "density_liquid": 992.0, "density_vapor": 0.098, "latent_heat": 2.373e6, "viscosity_liquid": 663e-6, "conductivity_liquid": 0.631,
            "specific_heat_liquid": 4178.0}
    _, v = solve("condensing_tubes", film, diameter=0.006, rows=20, temperature_difference=29.0)
    assert 400 * v["condensation_rate"] * math.pi * 0.006 == pytest.approx(0.463, rel=0.003)


def test_nusselt_film_by_hand_and_no_jump_of_more_than_the_wavy_equation_has():
    film = {**STEAM, "conductivity_liquid": 0.1, "viscosity_liquid": 1e-3}
    _, v = solve("condensing_wall", film, length=0.05, temperature_difference=2.0)
    latent = 2.257e6 + 0.68 * 4217 * 2
    hand = 0.943 * (9.80665 * 957.9 * (957.9 - 0.596) * 0.1**3 * latent / (1e-3 * 2 * 0.05)) ** 0.25
    assert v["film_reynolds"] < 30 and v["h"] == pytest.approx(hand, rel=1e-12)


def test_critical_heat_flux_of_incropera_example_10_1():
    answer, v = solve("boiling_pool", heat_flux=1.0e6)
    assert v["critical_heat_flux"] == pytest.approx(1.26e6, rel=0.003)
    assert "near_critical_heat_flux" in {i.code for i in answer["issues"]}
    assert "near_critical_heat_flux" not in {i.code for i in solve("boiling_pool", heat_flux=5e5)[0]["issues"]}


def test_local_values_are_those_of_the_library():
    """The examples of `ht` for Boyko–Kruzhilin follow Hewitt, Shires and Bott, p. 589."""
    fluid = {**STEAM, "density_vapor": 6.36, "density_liquid": 582.9, "conductivity_liquid": 0.098, "viscosity_liquid": 159e-6, "specific_heat_liquid": 2520.0}
    answer, _ = solve("condensing_tube", fluid, mass_flow=500 * math.pi / 4 * 0.03**2, diameter=0.03, length=2.0, quality_in=0.8500001, quality_out=0.8499999)
    assert answer["columns"]["boyko"]["values"][10] == pytest.approx(10598.657, rel=1e-6)


@pytest.mark.parametrize("service", ["boiling_tube", "boiling_plate"])
def test_wall_superheat_meets_the_heat_flux(service):
    sizes = {**TUBE, "heat_flux": 1.5e5} if service == "boiling_tube" else PLATE
    _, v = solve(service, quality_in=0.05, quality_out=0.6, **sizes)
    assert v["superheat"] * v["h"] == pytest.approx(sizes["heat_flux"], rel=1e-9)
    assert v["pressure_drop"] == pytest.approx(v["friction_drop"] + v["acceleration_drop"], rel=1e-12)


def test_condensation_gives_back_the_acceleration_of_boiling():
    down = solve("condensing_tube", quality_in=0.7, quality_out=0.1, **TUBE)[1]
    up = solve("boiling_tube", quality_in=0.1, quality_out=0.7, heat_flux=1.5e5, **TUBE)[1]
    assert down["acceleration_drop"] == pytest.approx(-up["acceleration_drop"], rel=1e-12) and up["acceleration_drop"] > 0
    assert down["friction_drop"] == pytest.approx(up["friction_drop"], rel=1e-9)


def test_heat_balance_of_the_quality_change_is_checked():
    answer, v = solve("boiling_tube", quality_in=0.0, quality_out=0.5, heat_flux=1e4, **TUBE)
    assert v["heat_flux_from_balance"] == pytest.approx(0.02 * 0.5 * 2.257e6 / (math.pi * 0.02 * 3), rel=1e-12)
    assert "heat_flux_balance" in {i.code for i in answer["issues"]}


@pytest.fixture(scope="module")
def flash():
    doc = json.loads((Path(__file__).resolve().parents[2] / "examples" / "flash-drum.opd.json").read_text(encoding="utf-8"))
    solved = simulate(copy.deepcopy(doc))
    assert solved["converged"]
    return solved["document"]


def test_a_stream_gives_its_saturated_fluid(flash):
    stream = flash["streams"][0]["id"]
    answer = run("phase_change", flash, {"service": "boiling_pool", "stream": stream, "heat_flux": 2e4})
    assert answer["ok"], answer["issues"]
    assert "phase_change_mixture" in {i.code for i in answer["issues"]}
    pressure = flash["results"]["streams"][stream]["pressure"]["value"]
    assert 340 < answer["values"]["saturation_temperature"]["value"] < 420 and pressure > 0
    assert 3e5 < answer["values"]["latent_heat"]["value"] < 5e5  # benzene and toluene


@pytest.mark.parametrize(("change", "code"), [
    ({"service": "melting"}, "invalid_option"), ({"quality_out": 1.0, "quality_in": 0.0}, "quality_direction"), ({"quality_in": 1.2}, "out_of_range"),
    ({"diameter": None}, "missing_spec"), ({"fluid": {**STEAM, "pressure": 3e7}}, "no_saturation"), ({"fluid": {"pressure": 1e5}}, "missing_spec")])
def test_bad_input(change, code):
    request = {"service": "condensing_tube", "fluid": STEAM, "quality_in": 1.0, "quality_out": 0.0, **TUBE, **change}
    assert run("phase_change", None, request)["issues"][0].code == code
