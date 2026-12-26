"""Kettle, thermosiphon and forced-circulation reboilers (T425 to T427)."""

import math

import pytest

from opd_engine.calc import run
from opd_engine.calc import reboiler as module
from opd_engine.calc.reboiler import balance, climb, pool_coefficient

# n-butane at 5.84 bar of the kettle example of Towler and Sinnott, Chemical Engineering Design, example 12.11;
# the vapour and liquid viscosity are not in the example (NIST WebBook order of magnitude, no effect on the kettle).
BUTANE = dict(saturation_temperature=329.25, pressure=5.84e5, critical_pressure=38e5, molar_mass=0.0581, latent_heat=326e3, density_liquid=550.0,
              density_vapor=12.6, viscosity_liquid=1.2e-4, viscosity_vapor=8.5e-6, conductivity_liquid=0.092, specific_heat_liquid=2510.0, surface_tension=9.7e-3)
TUBES = dict(fluid=BUTANE, heating_temperature=388.35, heating_coefficient=8000.0, fouling_heating=2e-4, fouling_process=1e-4, tubes=52,
             outer_diameter=0.03, inner_diameter=0.025, length=2.4, wall_conductivity=55.0)
KETTLE = dict(TUBES, service="kettle", pitch=0.045, shell_diameter=0.84, liquid_level=0.5, feed_temperature=273.15, duty=648.3e3)
LOOP = dict(TUBES, liquid_head=2.4, feed_diameter=0.15, feed_length=10.0, return_diameter=0.25, return_length=10.0)


def solved(request):
    answer = run("reboiler", None, request)
    assert answer["ok"], answer["issues"]
    return {k: v["value"] for k, v in answer["values"].items()}, answer


def test_kettle_of_towler_and_sinnott():
    v, answer = solved(KETTLE)
    # `ht` has 0.00417 for kPa, which is 0.100 for bar; the book prints 0.104, so its coefficient is 4 % higher
    assert pool_coefficient(BUTANE, "mostinski", 59.2e3) * 0.104 / 0.100 == pytest.approx(4855, rel=0.005)
    assert v["critical_heat_flux"] == pytest.approx(283224, rel=0.001)
    assert v["surface_velocity_limit"] == pytest.approx(1.3, abs=0.01)
    assert v["vapor_mass_flow"] == pytest.approx(5000 / 3600, rel=0.001)
    assert v["surface_velocity"] == pytest.approx(0.06, abs=0.005)
    # the example finds 1341 W/m2/K at the flux of its first estimate; at the flux these tubes really carry it is higher
    at_estimate = 1 / (1 / pool_coefficient(BUTANE, "mostinski", 59.2e3) + 1e-4 + 0.03 * math.log(30 / 25) / 110 + 1.2 * (2e-4 + 1 / 8000))
    assert at_estimate == pytest.approx(1341, rel=0.015)
    assert v["u_overall"] > at_estimate and v["duty_share"] > 1 and not answer["issues"]
    assert v["available_duty"] == pytest.approx(v["u_overall"] * v["area"] * (388.35 - 329.25))


def test_kettle_warnings():
    codes = {i.code for i in run("reboiler", None, dict(KETTLE, tubes=2000, heating_temperature=420.0, duty=3e8, liquid_level=0.7))["issues"]}
    assert {"near_critical_heat_flux", "kettle_entrainment", "kettle_freeboard", "reboiler_too_small"} <= codes


def test_thermosiphon_balances():
    v, answer = solved(dict(LOOP, service="thermosiphon"))
    losses = sum(v[k] for k in ("feed_line_drop", "static_drop", "friction_drop", "acceleration_drop", "return_line_drop"))
    assert losses == pytest.approx(v["liquid_head_pressure"], rel=1e-5)
    # the liquid leaves the column saturated, so the duty is the latent heat of the vapour, but for the small excess pressure at the outlet
    assert v["vapor_mass_flow"] * BUTANE["latent_heat"] == pytest.approx(v["available_duty"], rel=0.005)
    assert v["circulation"] * v["outlet_quality"] == pytest.approx(v["vapor_mass_flow"])
    heights, flux = (answer["columns"][k]["values"] for k in ("height", "local_flux"))
    assert sum(flux) * 2.4 / len(heights) * math.pi * 0.025 * 52 == pytest.approx(v["available_duty"])
    assert 0 < v["sensible_length"] < 0.6


def test_forced_circulation_at_the_natural_rate_needs_no_pump():
    natural, _ = solved(dict(LOOP, service="thermosiphon"))
    same, _ = solved(dict(LOOP, service="forced", circulation=natural["circulation"]))
    more, _ = solved(dict(LOOP, service="forced", circulation=1.5 * natural["circulation"]))
    assert same["pump_pressure"] == pytest.approx(0, abs=1)
    assert same["available_duty"] == pytest.approx(natural["available_duty"], rel=1e-6)
    assert more["pump_pressure"] > 1000 and more["outlet_quality"] < natural["outlet_quality"]


def test_circulation_responds_to_head_and_lines():
    rate = {name: solved(dict(LOOP, service="thermosiphon", **change))[0]["circulation"]
            for name, change in {"base": {}, "head": {"liquid_head": 3.0}, "return": {"return_diameter": 0.18}, "feed": {"feed_diameter": 0.08}}.items()}
    assert rate["head"] > rate["base"] > max(rate["return"], rate["feed"])


def test_weight_of_a_homogeneous_boiling_column(monkeypatch):
    """With the void of homogeneous flow and a uniform flux the weight is g L ln(v2/v1)/(v2 − v1), as in Kern's method."""
    import ht

    monkeypatch.setattr(module, "_void", lambda x, f, m, D: 0.0 if x <= 0 else x / f["density_vapor"] / (x / f["density_vapor"] + (1 - x) / f["density_liquid"]))
    monkeypatch.setattr(ht, "Liu_Winterton", lambda **k: 1e5)  # nearly no film resistance, so nearly uniform flux
    fluid = dict(BUTANE, latent_heat=3.26e6)  # hardly any change of the saturation temperature with pressure
    g = {**{k: v for k, v in LOOP.items() if k != "fluid"}, "duty": None, "roughness": 0.0, "liquid_head": 1e-3, "fouling_process": 5e-3, "heating_temperature": 600.0}
    out = climb(fluid, g, 5.0)
    v1, v2 = 1 / 550, out["quality"] / 12.6 + (1 - out["quality"]) / 550
    assert out["quality"] > 0.02
    assert out["static"] == pytest.approx(9.80665 * 2.4 * math.log(v2 / v1) / (v2 - v1), rel=0.02)


def test_steps_are_fine_enough(monkeypatch):
    g = {**{k: v for k, v in LOOP.items() if k != "fluid"}, "duty": None, "roughness": 4.6e-5}
    coarse = balance(BUTANE, g)
    monkeypatch.setattr(module, "_STEPS", 4 * module._STEPS)
    fine = balance(BUTANE, g)
    assert coarse["circulation"] == pytest.approx(fine["circulation"], rel=0.01)
    assert coarse["duty"] == pytest.approx(fine["duty"], rel=0.01)


@pytest.mark.parametrize(("change", "code"), [
    ({"heating_temperature": 320.0}, "heating_too_cold"), ({"inner_diameter": 0.03}, "out_of_range"), ({"pitch": 0.02}, "out_of_range"),
    ({"liquid_level": 0.9}, "out_of_range"), ({"feed_temperature": 340.0}, "out_of_range"), ({"tubes": 2.5}, "out_of_range"),
    ({"service": "falling"}, "invalid_option"), ({"shell_diameter": None}, "missing_spec"),
    ({**LOOP, "service": "thermosiphon", "liquid_head": 0.05, "heating_temperature": 330.0, "return_diameter": 0.01}, "no_circulation"),
    ({**LOOP, "service": "forced", "circulation": 0.5}, "tubes_run_dry"),
])
def test_input_it_cannot_use(change, code):
    answer = run("reboiler", None, {**KETTLE, **change})
    assert not answer["ok"] and answer["issues"][0].code == code
