"""Gnielinski and Ergun are written once (T1330), and every calculation that uses them gives what it gave before.

`data/flow_correlations_before.json` holds the results of main at 65f3a4d, when each caller had its own copy. The file is
a record, not a reference; its `reboiler` part was renewed when the liquid film there went from the rough to the smooth
wall (T1331, D766). Whether the equations are right is tested by the tests of the calculations themselves.
"""

import json
import math
from pathlib import Path

import pytest

from opd_engine.adapters.hx_geometry import Fluid, parse, tube_side
from opd_engine.calc.double_pipe import channel
from opd_engine.calc.reboiler import climb
from opd_engine.fluidised_bed import fluidised_bed
from opd_engine.packed_bed import packed_bed
from test_unit_models import packed, solved
from test_units_t09 import q

RECORD = Path(__file__).parent / "data" / "flow_correlations_before.json"
TUBES = {"tube_outer_diameter": 0.02, "tube_inner_diameter": 0.016, "tube_length": 4.0, "tube_count": 100, "tube_passes": 2,
         "pitch": 0.025, "shell_inner_diameter": 0.4, "baffle_spacing": 0.1}
BUTANE = {"pressure": 5e5, "saturation_temperature": 323.0, "critical_pressure": 3.796e6, "molar_mass": 0.05812, "latent_heat": 3.36e5,
          "density_liquid": 542.0, "density_vapor": 12.5, "viscosity_liquid": 1.25e-4, "viscosity_vapor": 8.2e-6,
          "specific_heat_liquid": 2580.0, "conductivity_liquid": 0.095, "surface_tension": 0.0088}
REBOILER = {"outer_diameter": 0.025, "inner_diameter": 0.021, "length": 3.0, "tubes": 50, "wall_conductivity": 45.0, "fouling_process": 1e-4,
            "fouling_heating": 1e-4, "heating_coefficient": 8000.0, "heating_temperature": 345.0, "liquid_head": 3.0, "feed_diameter": 0.15,
            "feed_length": 10.0, "return_diameter": 0.25, "return_length": 8.0}


def _fluid(re: float, pr: float, diameter: float, share: float = 1.0) -> Fluid:
    """A fluid with this Re in a round tube that takes `share` of the flow."""
    mu, k = 1e-3, 0.5
    return Fluid(m=re * mu * math.pi * diameter / 4 / share, rho=900.0, cp=pr * k / mu, mu=mu, k=k)


def shell_and_tube() -> dict[str, float]:
    g = parse(TUBES)
    return {f"Re {re} Pr {pr}": tube_side(_fluid(re, pr, 0.016, 2 / 100), g, True)["h"]
            for re in (2200, 2350, 2700, 3000, 4000, 6500, 9990, 10010) for pr in (0.7, 1.0, 5.0, 60.0, 900.0)}


def double_pipe() -> dict[str, float]:
    d, D = 0.03, 0.05
    out = {}
    for re in (1000, 2400, 3000, 3900, 4100, 1e4, 1e5, 1e6):
        for pr in (0.7, 5.0, 60.0, 900.0):
            out[f"tube Re {re:g} Pr {pr}"] = channel(_fluid(re, pr, d), math.pi / 4 * d * d, d, 12.0, 1.5, 4.6e-5, None)["h"]
            # annulus: m = Re mu A / D_h with A = pi/4 (D² - d²), so the round tube of the helper has diameter D + d
            out[f"annulus Re {re:g} Pr {pr}"] = channel(_fluid(re, pr, D + d), math.pi / 4 * (D * D - d * d), D - d, 12.0, 1.5, 4.6e-5, d / D)["h"]
    return out


def reboiler() -> dict[str, float]:
    out = {}
    for flow in (0.2, 0.32, 0.5, 2.0, 5.0, 20.0):  # total kg/s: Re 1940 to 194 000 in a tube
        for roughness in (0.0, 4.6e-5, 5e-4):
            r = climb(BUTANE, {**REBOILER, "roughness": roughness}, flow)
            out[f"{flow} kg/s roughness {roughness:g} h"] = r["rows"][0][4]
            out[f"{flow} kg/s roughness {roughness:g} duty"] = r["duty"]
    return out


def packed_bed_tool() -> dict[str, float]:
    reaction = {"stoichiometry": {"A": -1, "B": 1}, "k0": 0.02, "orders": {"A": 1}}
    out = {}
    for phase in ("gas", "liquid"):
        for particle in (0.001, 0.004, 0.01):
            for voidage in (0.36, 0.42, 0.5):
                bed = {"length": 2.0, "diameter": 0.1, "particle_diameter": particle, "voidage": voidage, "temperature": 450, "pressure": 1e6,
                       "mass_flow": 0.008 if phase == "gas" else 0.08, "viscosity": 2e-5 if phase == "gas" else 8e-4, "molar_cp": 40, "phase": phase,
                       "density": 800, "isothermal": True, "inlet_flows": {"A": 0.1, "B": 0.0, "I": 0.1}, "reactions": [reaction]}
                r = packed_bed(bed)
                assert r["ok"], r
                out[f"{phase} dp {particle} eps {voidage} pressure"] = 1e6 - r["outlet_pressure"]
                out[f"{phase} dp {particle} eps {voidage} conversion"] = r["conversion"]["A"]
    return out


def fluidised_bed_tool() -> dict[str, float]:
    return {f"dp {dp:g} eps {eps} gas {rho}": fluidised_bed(
        {"superficial_velocity": 0.5, "bed_height": 2, "bed_area": 1, "particle_diameter": dp, "bubble_diameter": 0.05, "particle_density": 1800,
         "gas_density": rho, "gas_viscosity": 2.5e-5, "minimum_voidage": eps, "rate_constant": 1e-4, "gas_diffusivity": 2e-5})["minimum_fluidisation_velocity"]
            for dp in (5e-5, 2e-4, 1e-3, 3e-3) for eps in (0.4, 0.45, 0.55) for rho in (0.6, 1.2, 25.0)}


def packed_bed_reactor() -> dict[str, float]:
    out = {}
    for name, change in {"adiabatic": {}, "isothermal": {"temperature": q(450, "K")}, "cooled": {"coolant_temperature": q(440, "K")}}.items():
        for particle in (0.0015, 0.004):
            values, *_ = solved(packed(k0=5.0, **change, particle_diameter=q(particle, "m")))
            for key in ("bed_pressure_drop", "conversion", "hot_spot_temperature"):
                out[f"{name} dp {particle} {key}"] = values[key]
    return out


CALLERS = {f.__name__: (f, tolerance) for f, tolerance in (
    (shell_and_tube, 1e-13), (double_pipe, 1e-13), (reboiler, 1e-10), (fluidised_bed_tool, 1e-13),
    # integrated over the length by LSODA to a relative 1e-9 and 1e-8: the last digits depend on the machine
    (packed_bed_tool, 1e-8), (packed_bed_reactor, 1e-7))}


@pytest.mark.parametrize("name", CALLERS)
def test_results_are_those_of_the_separate_copies(name):
    calculate, tolerance = CALLERS[name]
    before, now = json.loads(RECORD.read_text())[name], calculate()
    assert now.keys() == before.keys()
    for case, value in now.items():
        assert value == pytest.approx(before[case], rel=tolerance, abs=0), case


if __name__ == "__main__":  # writes the record; run it only on the version whose results are to be kept
    RECORD.write_text(json.dumps({name: f() for name, (f, _) in CALLERS.items()}, indent=1) + "\n")
