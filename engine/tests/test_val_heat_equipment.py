"""Heat transfer equipment against references that the modules do not use (T776 to T807).

Films against `ht`, whose code is separate from ours where a module has its own formula; fluid properties against
Wolfram ThermodynamicData (reference equations, read on 24 December 2026); beams, integrals and temperatures by an
independent numerical method; published examples where the source gives every input.
"""

import copy
import json
import math
import random
from pathlib import Path

import pytest

pytest.importorskip("thermo")

import ht
import numpy as np

from opd_engine.adapters.hx_geometry import Fluid, f_correction, parse, shell_side, tube_side
from opd_engine.calc import run
from opd_engine.calc.double_pipe import channel
from opd_engine.calc.reboiler import climb
from opd_engine.cooling_tower import cooling_tower, humidity_from_wet_bulb, saturation_ratio
from opd_engine.exchanger_network import synthesise
from opd_engine.heat_equipment import _air_side, _sensible
from opd_engine.plate_exchanger import plate_exchanger, side
from opd_engine.runtime import evaporator, shell_tube, simulate
from opd_engine.shell_tube import added_mass
from test_calc_double_pipe import OIL, WATER as COLD_WATER
from test_calc_phase_change import STEAM, solve as film
from test_calc_reboiler import BUTANE, KETTLE, LOOP, TUBES
from test_exchanger_types import BUNDLE, EXAMPLE
from test_heat_equipment import COOL, HEAT, run as equipment
from test_shell_and_tube import GEOM
from test_shell_tube import GEOMETRY, KEROSENE
from test_units_t09 import one_unit, q, st
from test_unit_models import evaporator as evaporator_unit, multistream, solved as unit

ATM = 101325.0
MU, K, CP, RHO = 5.767625e-4, 0.6371, 4180.068, 989.5136  # water at 320 K and 0.3 MPa, Wolfram ThermodynamicData


def tubes(re, **change):
    """Tube side of the test bundle with water at 320 K and a given Reynolds number."""
    g = parse({**GEOM, **change})
    flow = re * MU * math.pi * g.tube_inner_diameter / 4 * g.tube_count / g.tube_passes
    return tube_side(Fluid(flow, RHO, CP, MU, K), g, heating=change.get("tube_side", "cold") == "cold"), g


# ---- shell and tube (T776, T777)


@pytest.mark.parametrize("re", [2500, 4000, 7000, 9900])
def test_transitional_tube_film_is_gnielinski(re):
    r, g = tubes(re)
    fd = (0.790 * math.log(re) - 1.64) ** -2  # Petukhov
    assert r["reynolds"] == pytest.approx(re)
    assert r["h"] == pytest.approx(ht.turbulent_Gnielinski(Re=re, Pr=CP * MU / K, fd=fd) * K / g.tube_inner_diameter, rel=1e-9)


@pytest.mark.parametrize(("re", "length"), [(2000, 1.0), (800, 0.5), (2200, 4.88)])
def test_laminar_tube_film_is_sieder_and_tate(re, length):
    r, g = tubes(re, tube_length=length)
    expected = ht.laminar_entry_Seider_Tate(Re=re, Pr=CP * MU / K, L=length, Di=g.tube_inner_diameter)
    assert expected > 3.66 and r["h"] == pytest.approx(expected * K / g.tube_inner_diameter, rel=1e-9)


def test_long_laminar_tube_has_the_developed_film():
    r, g = tubes(50, tube_length=20.0)
    assert r["h"] * g.tube_inner_diameter / K == pytest.approx(ht.laminar_T_const())  # 3.66


@pytest.mark.parametrize("side_", ["hot", "cold"])
def test_turbulent_film_of_heated_and_cooled_water(side_):
    r, g = tubes(50000, tube_side=side_)
    assert r["h"] == pytest.approx(ht.turbulent_Dittus_Boelter(Re=50000, Pr=CP * MU / K, heating=side_ == "cold", revised=True) * K / g.tube_inner_diameter, rel=1e-9)


def test_laminar_tube_pressure_drop_is_poiseuille_and_returns():
    """32 µ v L/d² per pass, with 1.6 heads of return loss in several passes and 0.9 in one."""
    for passes, loss in ((1, 0.9), (2, 1.6), (4, 1.6)):
        r, g = tubes(1000, tube_passes=passes)
        v = r["velocity"]
        assert r["pressure_drop"] == pytest.approx(passes * (32 * MU * v * g.tube_length / g.tube_inner_diameter**2 + loss * RHO * v * v / 2))


def test_equivalent_diameters_of_both_layouts():
    """Four times the free area over the wetted perimeter; Kern rounds √3/2 to 0.86 for triangles."""
    do, pt = 0.01905, 0.0254  # 3/4 in tubes on a 1 in pitch
    water = Fluid(10.0, RHO, CP, MU, K)
    for name, cell, perimeter, limit in (("square", pt * pt - math.pi * do**2 / 4, math.pi * do, 1e-12),
                                         ("triangular", math.sqrt(3) / 4 * pt * pt - math.pi * do**2 / 8, math.pi * do / 2, 0.02)):
        g = parse({**GEOM, "tube_outer_diameter": do, "pitch": pt, "layout": name})
        assert shell_side(water, g)["equivalent_diameter"] == pytest.approx(4 * cell / perimeter, rel=limit)


def test_correction_factor_against_ht():
    rng, seen = random.Random(0), 0
    while seen < 40:
        hot, cold = sorted((rng.uniform(300, 500), rng.uniform(300, 500)), reverse=True)
        hot_out, cold_out = rng.uniform(cold, hot), rng.uniform(cold, hot)
        ours = f_correction(hot, hot_out, cold, cold_out, 2)
        if ours is None or ours < 0.5:
            continue
        assert ours == pytest.approx(ht.F_LMTD_Fakheri(Tci=cold, Tco=cold_out, Thi=hot, Tho=hot_out, shells=1), rel=1e-6)
        seen += 1


def test_rated_bundle_has_the_effectiveness_of_one_shell_and_two_passes():
    """ε = 2/(1 + C + E (1 + e^−Γ)/(1 − e^−Γ)), E = √(1 + C²), Γ = N E (Kays and London)."""
    doc = copy.deepcopy(EXAMPLE)
    exchanger = next(u for u in doc["units"] if u["id"] == "E-101")
    exchanger["options"], exchanger["specs"] = {"geometry": {**BUNDLE, "tube_passes": 2}}, {}
    answer = simulate(doc)
    assert answer["converged"], answer["issues"]
    results = answer["document"]["results"]
    r = {k: v["value"] for k, v in results["units"]["E-101"].items() if isinstance(v, dict) and "value" in v}
    ends = {p["port"]: results["streams"][s["id"]]["temperature"]["value"] for s in doc["streams"] for p in (s["from"], s["to"]) if p["unit"] == "E-101"}
    rates = [r["duty"] / abs(ends["hot_in"] - ends["hot_out"]), r["duty"] / abs(ends["cold_in"] - ends["cold_out"])]
    c, n = min(rates) / max(rates), r["u_overall"] * r["area"] / min(rates)
    e = math.sqrt(1 + c * c)
    decay = math.exp(-n * e)
    expected = 2 / (1 + c + e * (1 + decay) / (1 - decay))
    assert r["duty"] / min(rates) / (ends["hot_in"] - ends["cold_in"]) == pytest.approx(expected, abs=0.01)
    more = copy.deepcopy(doc)
    next(u for u in more["units"] if u["id"] == "E-101")["options"]["geometry"]["tube_count"] = int(1.2 * BUNDLE["tube_count"])
    assert simulate(more)["document"]["results"]["units"]["E-101"]["duty"]["value"] > r["duty"]


# ---- Bell and Delaware, vibration (T778, T779)


def bell(geometry=None, fluid=None, **request):
    r = shell_tube({"geometry": {**GEOMETRY, **(geometry or {})}, "shell_fluid": {**KEROSENE, **(fluid or {})}, **request})
    assert r["ok"], r["issues"]
    return {k: x["value"] for k, x in r["values"].items()}, r


def test_viscous_shell_side_by_hand():
    """Below Re 100: 4.5 in the bypass exponent and the laminar window of Taborek."""
    v, _ = bell(fluid={"viscosity": 0.05, "mass_flow": 5.0})
    assert v["reynolds"] < 100
    assert v["rb"] == pytest.approx(math.exp(-4.5 * v["bundle_bypass_fraction"]))
    gw = 5.0 / math.sqrt(v["crossflow_area"] * v["window_area"])
    perimeter = math.pi * 0.02 * 918 * v["window_tube_fraction"] + 0.894 * math.acos(0.5)
    window = 26 * 0.05 * gw / 730 * (v["window_rows"] / 0.005 + 0.356 / (4 * v["window_area"] / perimeter) ** 2) + gw**2 / 730
    assert v["window_drop"] == pytest.approx(13 * window * v["rl"], rel=1e-9)
    assert v["jr"] < 1


def test_seal_strips_by_hand():
    v, _ = bell({"seal_strips": 2})
    ratio = 2 / v["crossflow_rows"]
    assert v["rb"] == pytest.approx(math.exp(-3.7 * v["bundle_bypass_fraction"] * (1 - (2 * ratio) ** (1 / 3))))
    many, _ = bell({"seal_strips": 12})  # half the rows and more: no bypass is left
    assert many["rb"] == 1.0


def test_no_leakage_and_no_bypass_leave_the_ideal_bank():
    v, _ = bell({"shell_baffle_clearance": 0, "tube_baffle_clearance": 0, "bundle_clearance": 0})
    assert v["jl"] == v["jb"] == v["rl"] == v["rb"] == 1.0
    assert v["h"] == pytest.approx(v["ideal_h"] * v["jc"] * v["jr"])


def test_natural_frequency_is_that_of_a_pinned_beam():
    """EI y'''' = m ω² y with finite differences; the module uses (π/2L²) √(EI/m)."""
    v, r = bell()
    inertia = math.pi / 64 * (0.02**4 - 0.016**4)
    for span in r["shell_tube"]["spans"]:
        n, length = 400, span["length"]["value"]
        second = (np.diag(np.full(n - 1, -2.0)) + np.diag(np.ones(n - 2), 1) + np.diag(np.ones(n - 2), -1)) / (length / n) ** 2
        lowest = np.linalg.eigvalsh(second @ second)[0]
        assert span["natural_frequency"]["value"] == pytest.approx(math.sqrt(2e11 * inertia / v["mass_per_length"] * lowest) / (2 * math.pi), rel=1e-4)


def test_added_mass_of_a_single_tube_and_of_a_square_bank():
    for layout in ("triangular", "square"):
        assert added_mass(200.0, layout) == pytest.approx(1.0, abs=1e-6)  # potential flow around one cylinder
    # A tube in a concentric tube of diameter D has (D² + d²)/(D² − d²); Blevins gives D for a bank.
    d = (1.07 + 0.56 * 1.5) * 1.5
    assert added_mass(1.5, "square") == pytest.approx((d * d + 1) / (d * d - 1))


def test_resonance_and_margin_are_reported():
    v, r = bell()
    span = r["shell_tube"]["spans"][0]
    strouhal = span["natural_frequency"]["value"] * 0.02 / v["velocity"]
    assert "vortex_shedding_resonance" in {i["code"] for i in bell(strouhal=strouhal)[1]["issues"]}
    assert "vortex_shedding_resonance" not in {i["code"] for i in r["issues"]}
    worst = max(s["velocity_ratio"]["value"] for s in r["shell_tube"]["spans"])
    assert "fluidelastic_instability" in {i["code"] for i in bell(instability_margin=0.99 * worst)[1]["issues"]}
    assert "fluidelastic_instability" not in {i["code"] for i in bell(instability_margin=1.01 * worst)[1]["issues"]}


# ---- plates (T780, T781, T797)


@pytest.fixture(scope="module")
def cooler():
    doc = copy.deepcopy(EXAMPLE)
    exchanger = next(u for u in doc["units"] if u["id"] == "E-101")
    exchanger["options"], exchanger["specs"] = {}, {"hot_outlet_temperature": q(320.0, "K")}
    answer = simulate(doc)
    assert answer["converged"], answer["issues"]
    return answer["document"]


def test_enlargement_and_hydraulic_diameter_of_a_plate(cooler):
    """φ is the length of a sine wave over its pitch; the exact elliptic integral differs from Martin's three points by less than 1 %."""
    for depth, pitch in ((0.003, 0.010), (0.002, 0.008), (0.004, 0.012)):
        r = plate_exchanger(cooler, {"unit": "E-101", "plates": 60, "corrugation_depth": depth, "corrugation_pitch": pitch, "max_pressure_drop": 1e7})
        x = (np.arange(20000) + 0.5) / 20000
        length = np.mean(np.sqrt(1 + (math.pi * depth / pitch * np.cos(2 * math.pi * x)) ** 2))
        assert r["values"]["enlargement_factor"]["value"] == pytest.approx(length, rel=0.01)
        assert r["values"]["hydraulic_diameter"]["value"] == pytest.approx(2 * depth / length, rel=0.01)


def test_given_plates_follow_the_scaling_of_the_pack(cooler):
    """Double the channels: half the velocity, U lower, U·A higher; ports keep their loss."""
    small, large = (plate_exchanger(cooler, {"unit": "E-101", "plates": n, "max_pressure_drop": 1e7}) for n in (41, 81))
    for name in ("hot", "cold"):
        a, b = small["sides"][name], large["sides"][name]
        assert b["velocity"]["value"] == pytest.approx(a["velocity"]["value"] / 2)
        assert b["port_pressure_drop"]["value"] == pytest.approx(a["port_pressure_drop"]["value"])
        assert 2 < a["channel_pressure_drop"]["value"] / b["channel_pressure_drop"]["value"] < 4  # laminar and rough limits
        head = 1.4 * a["density"]["value"] * a["port_velocity"]["value"] ** 2 / 2
        assert a["port_pressure_drop"]["value"] == pytest.approx(head)
    assert large["values"]["u_overall"]["value"] < small["values"]["u_overall"]["value"]
    assert large["values"]["overdesign"]["value"] > small["values"]["overdesign"]["value"]
    for r in (small, large):
        v = {k: x["value"] for k, x in r["values"].items()}
        assert v["overdesign"] == pytest.approx(v["area"] / v["area_required"] - 1)


def test_plate_warnings_outside_the_correlation(cooler):
    codes = {i.code for i in plate_exchanger(cooler, {"unit": "E-101", "plates": 900})["issues"]}
    assert "plate_exchanger_velocity_hot" in codes and "plate_exchanger_velocity_cold" in codes
    codes = {i.code for i in plate_exchanger(cooler, {"unit": "E-101", "plates": 3, "max_pressure_drop": 1e7})["issues"]}
    assert "plate_exchanger_undersized" in codes and "plate_exchanger_reynolds_cold" in codes


# ---- air cooler (T782, T799)

# T, viscosity and conductivity of air at 1 atm, Wolfram ThermodynamicData
AIR = [(280, 1.755980e-5, 0.0248827), (300, 1.853734e-5, 0.0263845), (320, 1.948787e-5, 0.0278542), (350, 2.086715e-5, 0.0300033), (380, 2.219559e-5, 0.0320917)]


@pytest.mark.parametrize(("T", "viscosity", "conductivity"), AIR)
def test_air_side_with_reference_properties(T, viscosity, conductivity, monkeypatch):
    """The film coefficient of the bundle, with the properties of air put in from outside the module."""
    from fluids.geometry import AirCooledExchanger

    from opd_engine.heat_equipment import _TUBE

    h, ratio, drop = _air_side(4, 1, 3.0, T)
    bank = AirCooledExchanger(tube_rows=4, tube_passes=1, tubes_per_row=50, tube_length=1.0, **_TUBE)
    face, rho = 50 * 0.0635, ATM * 0.0289652 / (8.314462618 * T)
    m = 1.2 * 3.0 * face
    ours = ht.h_Briggs_Young(m=m, A=bank.A, A_min=bank.A_min, A_increase=bank.A_increase, A_fin=bank.A_fin, A_tube_showing=bank.A_tube_showing,
                             tube_diameter=0.0254, fin_diameter=bank.fin_diameter, bare_length=bank.bare_length, fin_thickness=0.0004, rho=rho, Cp=1007.0,
                             mu=viscosity, k=conductivity, k_fin=205.0)
    assert h == pytest.approx(ours, rel=0.01)
    assert ratio == pytest.approx(4 * math.pi * 0.0254 / 0.0635)  # four bare tubes per 63.5 mm of face
    assert drop == pytest.approx(ht.dP_ESDU_high_fin(m=m, A_min=bank.A_min, A_increase=bank.A_increase, flow_area_contraction_ratio=bank.flow_area_contraction_ratio,
                                                     tube_diameter=0.0254, pitch_parallel=bank.pitch_parallel, pitch_normal=0.0635, tube_rows=4, rho=rho, mu=viscosity), rel=0.005)


def test_fan_power_and_width_by_hand():
    v, _ = equipment(COOL, type="air_cooler", fan_efficiency=0.5, tube_length=6.0, air_temperature=300.0)
    volume = v["air_flow"] / 0.0289652 * 8.314462618 * 300.0 / ATM  # ideal gas at the fan, before the bundle
    assert v["fan_power"] == pytest.approx(v["air_pressure_drop"] * volume / 0.5)
    assert v["width"] == pytest.approx(v["face_area"] / 6.0)
    assert v["tubes"] == 4 * math.ceil(v["width"] / 0.0635)
    assert v["available_area"] == pytest.approx(v["tubes"] * math.pi * 0.0254 * 6.0) and v["available_area"] >= v["area"]


# ---- fired heater (T783, T806)


def test_flue_gas_enthalpy_against_reference_equations():
    """J/kg from 298.15 to 473.15 and 800 K at 1 kPa, Wolfram ThermodynamicData."""
    for gas, mass, cold, warm, hot in (("N2", 0.0280134, 309491.6, 492197.1, 846593.7), ("O2", 0.0319988, 271257.7, 435432.1, 766176.9),
                                       ("CO2", 0.0440095, 506770.7, 668581.1, 1025132.5), ("H2O", 0.01801528, 2547546.2, 2880009.1, 3547248.3)):
        assert _sensible({gas: 1 / mass}, 473.15) == pytest.approx(warm - cold, rel=0.01)
        assert _sensible({gas: 1 / mass}, 800.0) == pytest.approx(hot - cold, rel=0.01)


@pytest.mark.parametrize(("fuel", "c", "h"), [("methane", 1, 4), ("ethane", 2, 6), ("propane", 3, 8), ("hydrogen", 0, 2)])
def test_combustion_by_atoms(fuel, c, h):
    excess, stack = 0.25, 450.0
    v, _ = equipment(HEAT, type="fired_heater", fuel=fuel, excess_air=excess, stack_temperature=stack, heat_loss=0)
    mass = c * 12.0107 + h * 1.00794
    oxygen = (c + h / 4) * (1 + excess)
    assert v["air_flow"] / v["fuel_flow"] == pytest.approx(oxygen * (31.9988 + 79 / 21 * 28.0134) / mass)
    assert v["co2_flow"] / v["fuel_flow"] == pytest.approx(c * 44.0095 / mass)
    assert v["flue_flow"] == pytest.approx(v["fuel_flow"] + v["air_flow"])
    dry = c + (c + h / 4) * excess + oxygen * 79 / 21
    assert v["flue_oxygen"] == pytest.approx((c + h / 4) * excess / dry)
    assert v["casing_loss"] == 0 and v["duty"] + v["stack_loss"] == pytest.approx(v["fuel_energy"])
    # The water in the flue gas condenses where IF97 has its partial pressure .
    from chemicals.iapws import Tsat_IAPWS

    assert v["dew_temperature"] == pytest.approx(Tsat_IAPWS(ATM * h / 2 / (dry + h / 2)), abs=1e-6)
    assert 320 < v["dew_temperature"] < 345


# ---- cooling tower (T784)

TOWER = {"water_flow": 100.0, "hot_water_temperature": 315.15, "cold_water_temperature": 303.15, "wet_bulb_temperature": 297.15, "dry_bulb_temperature": 303.15}


@pytest.mark.parametrize("ratio", [0.8, 1.0, 1.2])
def test_merkel_number_by_chebyshev(ratio):
    """The four points of the Cooling Technology Institute, 0.1, 0.4, 0.6 and 0.9 of the range, instead of Simpson's rule."""
    from chemicals.iapws import Psat_IAPWS

    v = {k: x["value"] for k, x in cooling_tower({**TOWER, "liquid_gas_ratio": ratio})["values"].items()}

    def saturated(T):
        p = Psat_IAPWS(T)
        w = 0.621945 * p / (ATM - p)
        return 1.006 * (T - 273.15) + w * (2501 + 1.86 * (T - 273.15))

    total = sum(1 / (saturated(303.15 + 12 * s) - (v["inlet_enthalpy"] / 1e3 + ratio * 4.186 * 12 * s)) for s in (0.1, 0.4, 0.6, 0.9))
    assert v["merkel_number"] == pytest.approx(4.186 * 12 * total / 4, rel=0.01)


def test_wet_bulb_by_the_adiabatic_saturator():
    """Air that evaporates water of the wet bulb temperature until it is saturated: solved for its humidity."""
    from scipy.optimize import brentq

    for dry, wet in ((35.0, 24.0), (30.0, 15.0), (45.0, 28.0)):
        ws = saturation_ratio(wet + 273.15, ATM)
        steam = lambda t: 2501 + 1.86 * t  # noqa: E731
        w = brentq(lambda w: 1.006 * dry + w * steam(dry) + (ws - w) * 4.186 * wet - (1.006 * wet + ws * steam(wet)), 0, ws)
        assert humidity_from_wet_bulb(dry + 273.15, wet + 273.15, ATM) == pytest.approx(w, rel=1e-3)


def test_air_volume_and_makeup_by_hand():
    v = {k: x["value"] for k, x in cooling_tower({**TOWER, "cycles": 5.0, "drift": 0.001})["values"].items()}
    moles = v["air_flow"] * (1 / 0.028966 + v["inlet_humidity"] / 0.01801528)
    assert v["air_volume_flow"] == pytest.approx(moles * 8.314462618 * 303.15 / ATM, rel=1e-3)
    assert v["air_flow"] * (v["outlet_enthalpy"] - v["inlet_enthalpy"]) == pytest.approx(v["heat_load"])
    assert v["evaporation"] == pytest.approx(v["air_flow"] * (v["outlet_humidity"] - v["inlet_humidity"]))
    # Salt leaves with blowdown and drift at five times the strength of the makeup.
    assert v["makeup"] == pytest.approx(5.0 * (v["blowdown"] + v["drift_loss"]))
    assert v["evaporation"] / 100 == pytest.approx(4.186 * 12 / 2430, rel=0.25)  # most of the heat is latent


# ---- evaporators (T785, T786, T807)

# Two effects, 0.5 kg/s from 10 to 50 % solids, product from the first: worked example in "Chapter 7 Evaporation",
# Universiti Teknologi Malaysia, https://people.utm.my/zalilah/wp-content/uploads/sites/863/2016/06/Chapter-7-Evaporation.pdf
BACKWARD = {"arrangement": "backward", "feed": {"mass_flow": 0.5, "temperature": 300.15, "solute_fraction": 0.1}, "product_fraction": 0.5,
            "steam_pressure": 375e3, "last_pressure": 13.5e3, "heat_transfer_coefficients": [2000.0, 1700.0]}


def test_backward_feed_of_the_utm_example():
    r = evaporator(BACKWARD)
    assert r["ok"], r["issues"]
    assert r["values"]["steam"]["value"] == pytest.approx(0.257, rel=0.01)
    assert [e["evaporation"]["value"] for e in r["effects"]] == pytest.approx([0.216, 0.184], rel=0.01)
    assert [e["liquid"]["value"] for e in r["effects"]] == pytest.approx([0.1, 0.316], rel=0.01)
    # The notes stop at 5.871 and 6.47 m²; the mean is 6.17 m² and equal areas lie between them.
    assert r["values"]["area"]["value"] == pytest.approx(6.1705, rel=0.03)
    assert 5.871 < r["values"]["area"]["value"] < 6.47


def test_one_effect_does_not_know_a_direction_and_flows_scale():
    base = {**BACKWARD, "heat_transfer_coefficients": [2000.0]}
    forward, backward = (evaporator({**base, "arrangement": a})["values"] for a in ("forward", "backward"))
    assert forward["area"]["value"] == pytest.approx(backward["area"]["value"], rel=1e-9)
    double = evaporator({**BACKWARD, "feed": {**BACKWARD["feed"], "mass_flow": 1.0}})["values"]
    for name in ("area", "steam", "evaporation"):
        assert double[name]["value"] == pytest.approx(2 * evaporator(BACKWARD)["values"][name]["value"], rel=1e-6)


@pytest.mark.parametrize("arrangement", ["forward", "backward"])
def test_every_effect_carries_its_heat(arrangement):
    r = evaporator({**BACKWARD, "arrangement": arrangement, "boiling_point_rise": [10.0], "heat_transfer_coefficients": [2000.0, 1700.0, 1200.0]})
    area = r["values"]["area"]["value"]
    for e in r["effects"]:
        assert e["heat_transfer_coefficient"]["value"] * area * e["driving_force"]["value"] == pytest.approx(e["duty"]["value"], rel=1e-6)
        assert e["temperature"]["value"] - e["saturation"]["value"] == pytest.approx(10 * e["fraction"]["value"], rel=1e-9)


def test_evaporator_unit_in_backward_feed_agrees_with_the_calculator():
    specs = {"product_fraction": q(0.4, "1"), "effects": q(2, "1")}
    forward, *_ = unit(evaporator_unit(**specs))
    backward, *_ = unit(evaporator_unit({"arrangement": "backward"}, **specs))
    assert backward["evaporated_mass_flow"] == pytest.approx(forward["evaporated_mass_flow"], rel=1e-9)
    assert backward["steam_mass_flow"] < forward["steam_mass_flow"]  # cold feed


# ---- targets (T787 to T789)

PUBLISHED = [
    # Towler and Sinnott, figure 3.28, as on processdesign.mccormick.northwestern.edu/index.php/Pinch_analysis (kW, °C)
    (20, [("hot", 180, 40, 40), ("hot", 150, 60, 30), ("cold", 30, 180, 60), ("cold", 80, 160, 20)], 2900, 600, (100, 80)),
    # NPTEL 103107094, module 4, lecture 4, tables 4.4 to 4.9; its cascade reaches −105 kW at the shifted level of 80 °C
    (20, [("hot", 150, 60, 2.5), ("hot", 90, 60, 8.0), ("cold", 20, 125, 3.0), ("cold", 25, 100, 3.0)], 105, 30, (90, 70)),
]


def table(rows):
    return [{"id": str(k), "side": s, "supply_temperature": a + 273.15, "target_temperature": b + 273.15, "heat_capacity_flow": cp * 1e3} for k, (s, a, b, cp) in enumerate(rows)]


@pytest.mark.parametrize(("approach", "rows", "heating", "cooling", "pinch"), PUBLISHED)
def test_published_targets(approach, rows, heating, cooling, pinch):
    r = synthesise({"approach": approach, "streams": table(rows)})
    assert r["ok"], r["issues"]
    assert (r["utilities"]["heating"], r["utilities"]["cooling"]) == pytest.approx((heating * 1e3, cooling * 1e3))
    assert (r["targets"]["pinches"][0]["hot"] - 273.15, r["targets"]["pinches"][0]["cold"] - 273.15) == pytest.approx(pinch)


def test_targets_against_shifting_the_composite_curves():
    """The least heating is the largest deficit of hot against cold heat above any temperature, scanned on a fine grid."""
    rng = random.Random(3)
    for _ in range(15):
        rows = [(s, *(sorted((rng.randint(20, 100), rng.randint(110, 200)), reverse=s == "hot")), rng.uniform(1, 5)) for s in ("hot", "hot", "cold", "cold")]
        approach = rng.randint(5, 30)
        levels = np.linspace(0, 240, 2401)  # every shifted temperature lies on the grid of 0.1 K or halfway

        def above(T):
            total = 0.0
            for s, a, b, cp in rows:
                low, high, shift = min(a, b), max(a, b), -approach / 2 if s == "hot" else approach / 2
                total += (1 if s == "cold" else -1) * cp * max(0.0, high + shift - max(T, low + shift))
            return total

        heating = max(0.0, max(above(T) for T in levels))
        r = synthesise({"approach": approach, "streams": table(rows)})
        assert r["utilities"]["heating"] / 1e3 == pytest.approx(heating, abs=1e-6)
        assert r["utilities"]["cooling"] / 1e3 == pytest.approx(heating - above(-100), abs=1e-6)


# ---- double pipe (T793)


def test_overall_coefficient_of_a_double_pipe_by_hand():
    request = {"hot": OIL, "cold": COLD_WATER, "hairpins": 4, "tube_side": "cold", "fouling_tube": 2e-4, "fouling_annulus": 3e-4,
               "tube_inner_diameter": 0.025, "tube_outer_diameter": 0.030, "pipe_inner_diameter": 0.045, "wall_conductivity": 50.0, "max_pressure_drop": 1e7}
    answer = run("double_pipe", None, request)
    assert answer["ok"], answer["issues"]
    inner, outer = answer["sides"]["cold"]["h"]["value"], answer["sides"]["hot"]["h"]["value"]
    resistance = (1 / inner + 2e-4) * 0.030 / 0.025 + 0.030 * math.log(0.030 / 0.025) / 100 + 3e-4 + 1 / outer
    assert answer["values"]["u_overall"]["value"] == pytest.approx(1 / resistance)
    assert answer["values"]["area"]["value"] == pytest.approx(math.pi * 0.030 * 2 * 6.0 * 4)
    clean = run("double_pipe", None, {**request, "fouling_tube": 0, "fouling_annulus": 0})["values"]["u_overall"]["value"]
    assert 1 / answer["values"]["u_overall"]["value"] - 1 / clean == pytest.approx(2e-4 * 1.2 + 3e-4)


@pytest.mark.parametrize("re", [5000, 2e4, 1e5])
def test_turbulent_pipe_of_a_double_pipe(re):
    d, length, bends = 0.02, 12.0, 3.0
    area = math.pi * d * d / 4
    r = channel(Fluid(re * MU / d * area, RHO, CP, MU, K), area, d, length, bends, 0.0, None)
    blasius = 0.316 * re**-0.25  # smooth pipe, up to Re 1e5 within 3 %
    head = RHO * r["velocity"] ** 2 / 2
    assert r["pressure_drop"] == pytest.approx(head * (blasius * length / d + bends), rel=0.04)
    assert r["h"] * d / K == pytest.approx(ht.turbulent_Gnielinski_smooth_2(re, CP * MU / K) if re < 1e4 else ht.turbulent_Petukhov_Kirillov_Popov(
        Re=re, Pr=CP * MU / K, fd=(1.82 * math.log10(re) - 1.64) ** -2), rel=0.20 if re < 1e4 else 0.10)


def test_laminar_pipe_of_a_double_pipe_loses_what_poiseuille_says():
    d, length = 0.02, 12.0
    area = math.pi * d * d / 4
    r = channel(Fluid(1000 * MU / d * area, RHO, CP, MU, K), area, d, length, 0.0, 1e-4, None)
    assert r["pressure_drop"] == pytest.approx(32 * MU * r["velocity"] * length / d**2)


# ---- several streams (T794, T795)


def test_multistream_heat_by_hand_and_order_of_the_ports():
    base, states, _ = unit(multistream())
    swapped = json.loads(json.dumps(multistream()).replace("hot_1", "hot_x").replace("hot_2", "hot_1").replace("hot_x", "hot_2"))
    again, *_ = unit(swapped)
    assert again["ua"] == pytest.approx(base["ua"], rel=1e-6) and again["exchanged_heat"] == pytest.approx(base["exchanged_heat"], rel=1e-9)
    assert base["mean_temperature_difference"] == pytest.approx(base["exchanged_heat"] / base["ua"])
    assert base["minimum_approach"] <= min(base["approach_cold_end"], base["approach_warm_end"]) + 1e-9


def cold_box(feeds, package="GERG2008", **specs):
    comps = [{"id": "c3", "name": "Propane", "cas": "74-98-6"}, {"id": "n2", "name": "Nitrogen", "cas": "7727-37-9"}]
    return one_unit({"id": "U", "type": "multistream_exchanger", "specs": specs}, comps, feeds, [f"{name}_out" for name in feeds], package)


CONDENSING = st(None, 3e5, 10.0, {"c3": 1.0, "n2": 0.0}, VF=1.0)


def test_propane_condensing_in_a_cold_box():
    """The hot side stays at the saturation temperature, so U·A = C ln(ΔT₁/ΔT₂); heat from the reference equation of propane."""
    feeds = {"hot_1": CONDENSING, "cold_1": st(200.0, 2e5, 120.0, {"c3": 0.0, "n2": 1.0})}
    doc = cold_box(feeds)
    doc["units"][0]["specs"] = {"outlet_temperature_cold_1": q(240.0, "K")}
    values, states, _ = unit(doc)
    warm = 258.95  # K, propane at 3 bar: end of the flash in THROTTLING of reference_fluids.py
    assert states["hot_1_out"]["temperature"]["value"] == pytest.approx(warm, abs=0.3) and 0 < states["hot_1_out"]["vapor_fraction"]["value"] < 1
    capacity = values["exchanged_heat"] / 40.0
    assert values["ua"] == pytest.approx(capacity * math.log((warm - 200) / (warm - 240)), rel=0.01)
    assert values["minimum_approach"] == pytest.approx(warm - 240, abs=0.3)


def test_streams_of_one_kind_can_be_split():
    """Two cold streams of 48 and 72 mol/s are one stream of 120 mol/s."""
    cold = {"c3": 0.0, "n2": 1.0}
    one, *_ = unit(cold_box({"hot_1": CONDENSING, "cold_1": st(200.0, 2e5, 120.0, cold)}, outlet_temperature_cold_1=q(240.0, "K")))
    two, *_ = unit(cold_box({"hot_1": CONDENSING, "cold_1": st(200.0, 2e5, 48.0, cold), "cold_2": st(200.0, 2e5, 72.0, cold)},
                            outlet_temperature_cold_1=q(240.0, "K"), outlet_temperature_cold_2=q(240.0, "K")))
    assert two["ua"] == pytest.approx(one["ua"], rel=1e-6) and two["exchanged_heat"] == pytest.approx(one["exchanged_heat"], rel=1e-9)


def test_a_cross_at_the_dew_point_is_found():
    """Superheated propane that condenses: both ends are open, but the cold gas passes the dew point inside."""
    feeds = {"hot_1": st(330.0, 3e5, 10.0, {"c3": 1.0, "n2": 0.0}), "cold_1": st(250.0, 2e5, 130.0, {"c3": 0.0, "n2": 1.0})}
    answer = simulate(cold_box(feeds, outlet_temperature_cold_1=q(300.0, "K")))
    assert not answer["converged"] and [i["code"] for i in answer["issues"] if i["severity"] == "error"] == ["multistream_cross"]


# ---- boiling and condensing (T796, T800 to T804)


def test_wavy_film_by_hand():
    """Re = (3.70 k L ΔT / (µ h' (ν²/g)^⅓) + 4.8)^0.82, Incropera et al., eq. 10.43, and the sum of heat and condensate."""
    _, v = film("condensing_wall", length=1.0, temperature_difference=10.0)
    rho, mu, k = 957.9, 279e-6, 0.680
    latent = 2.257e6 + 0.68 * 4217 * 10
    re = (3.70 * k * 1.0 * 10 / (mu * latent * ((mu / rho) ** 2 / 9.80665) ** (1 / 3)) + 4.8) ** 0.82
    assert 30 < v["film_reynolds"] < 1800 and v["film_reynolds"] == pytest.approx(re)
    assert v["condensation_rate"] * latent == pytest.approx(v["heat_flux"]) and v["film_reynolds"] == pytest.approx(4 * v["condensation_rate"] / mu)
    answer, high = film("condensing_wall", length=8.0, temperature_difference=30.0)
    assert high["film_reynolds"] > 1800 and "film_turbulent" in {i.code for i in answer["issues"]}


def test_rows_of_tubes_follow_the_fourth_root():
    one, many = (film("condensing_tubes", diameter=0.02, rows=n, temperature_difference=10.0)[1]["h"] for n in (1, 16))
    assert one / many == pytest.approx(2.0)
    # a tube of 2.83 diameters of wall height: Nusselt's ratio of horizontal tube and vertical wall of the same length
    wall = film("condensing_wall", length=0.02 * (0.943 / 0.729) ** 4, temperature_difference=0.1)[1]["h"]
    single = film("condensing_tubes", diameter=0.02, rows=1, temperature_difference=0.1)[1]["h"]
    assert single == pytest.approx(wall, rel=1e-9)


def test_boiling_film_in_the_liquid_limit():
    """Almost no vapour and almost no flux: Liu and Winterton's film goes to Dittus and Boelter's."""
    m, D = 0.2, 0.02
    _, v = film("boiling_tube", mass_flow=m, diameter=D, length=1.0, quality_in=1e-6, quality_out=2e-6, heat_flux=1.0)
    re = 4 * m / (math.pi * D * 279e-6)
    pr = 4217 * 279e-6 / 0.680
    assert v["h"] == pytest.approx(0.023 * re**0.8 * pr**0.4 * 0.680 / D, rel=0.03)


@pytest.mark.parametrize("roughness", [0.0, 4.6e-5, 5e-4])
def test_liquid_film_in_the_tubes_of_a_reboiler(roughness):
    """The film is that of a smooth wall at any roughness, as in the two exchangers (D766)."""
    g = {**{k: v for k, v in LOOP.items() if k != "fluid"}, "roughness": roughness}
    pr = 2510.0 * 1.2e-4 / 0.092
    for circulation, expected in ((20.0, None), (0.12, 4.36)):
        r = climb({**BUTANE, "saturation_temperature": 380.0}, {**g, "heating_temperature": 380.5, "liquid_head": 40.0}, circulation)
        re = r["mass_flux"] * 0.025 / 1.2e-4
        if expected is None:
            expected = ht.turbulent_Gnielinski(Re=re, Pr=pr, fd=(0.79 * math.log(re) - 1.64) ** -2)
        assert r["rows"][0][4] * 0.025 / 0.092 == pytest.approx(expected, rel=1e-6)


def test_roughness_of_a_reboiler_acts_on_the_pressure_alone():
    g = {k: v for k, v in LOOP.items() if k != "fluid"}
    smooth, rough = (climb(BUTANE, {**g, "roughness": e}, 20.0) for e in (0.0, 5e-4))
    assert rough["rows"][0][4] == smooth["rows"][0][4]
    assert rough["friction"] > 1.5 * smooth["friction"] and rough["feed_loss"] > smooth["feed_loss"]


def test_kettle_limit_of_a_triangular_bundle_and_with_fewer_tubes():
    def limit(**change):
        r = run("reboiler", None, {**KETTLE, **change})
        assert r["ok"], r["issues"]
        return r["values"]["critical_heat_flux"]["value"]

    assert limit(layout="triangular") / limit() == pytest.approx(0.41 / 0.44)
    assert limit(tubes=208) / limit() == pytest.approx(0.5)


def test_kettle_carries_the_heat_through_every_resistance():
    r = run("reboiler", None, {**KETTLE, "boiling_method": "cooper"})
    v = {k: x["value"] for k, x in r["values"].items()}
    flux = v["heat_flux"]
    drops = flux / v["h_boiling"] + flux * (1e-4 + 0.03 * math.log(1.2) / 110 + 1.2 * (2e-4 + 1 / 8000))
    assert drops == pytest.approx(TUBES["heating_temperature"] - BUTANE["saturation_temperature"], rel=1e-6)
    assert v["h_boiling"] == pytest.approx(55 * (5.84 / 38) ** 0.12 * (-math.log10(5.84 / 38)) ** -0.55 * 58.1**-0.5 * flux**0.67, rel=0.02)  # Cooper, smooth surface 1 µm
