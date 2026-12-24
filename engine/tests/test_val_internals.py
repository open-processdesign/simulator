"""Published extractive columns, measured strippers, and trays and packings (T691, T702, T703, T705, T713 to T715, T717)."""

import math

import numpy as np
import pytest

pytest.importorskip("thermo")

from scipy.linalg import expm

from opd_engine.adapters.henry import _in_water, _ln
from opd_engine.diagrams import DiagramError
from opd_engine.hydraulics import _packing, flooding_coefficient, weep_constant
from opd_engine.mass_transfer import sheet_wetted_share
from opd_engine.runtime import simulate, validate
from opd_engine.stage_column import Specs, StageFeed
from opd_engine.rate_stage import solve_rates
from opd_engine.structured_packings import structured_packings
from opd_engine.tray_correlations import evaluate_tray_correlation, list_tray_correlations
from test_rate_stage import Air, packed, same
from test_unit_models import FULL, rate_based_column, solved, stage_column
from test_units_t09 import q, st

KMOL_H = 1 / 3.6


def n(x):
    return q(x, "1")


# ---- extractive distillation (T691)

SPECIES = {"et": ("Ethanol", "64-17-5"), "w": ("Water", "7732-18-5"), "eg": ("Ethylene glycol", "107-21-1"), "gl": ("Glycerol", "56-81-5")}
# Benyahia, Benyounes and Shen, Chem. Eng. Technol. 37 (2014) 987, table 1 (DECHEMA); the values are cal/mol, as usual there.
DECHEMA = [("et", "w", -109.634, 1332.31, 0.303), ("et", "eg", 284.029, 182.168, 0.37), ("w", "eg", 90.174, -170.17, 0.858),
           ("et", "gl", 716.741, -450.947, 0.30), ("w", "gl", -901.328, 490.664, 0.47)]
# table 2: stages, feed stage, solvent per feed, reflux ratio, ethanol in the distillate, reboiler duty in kJ per kmol of feed
BENYAHIA = {("eg", 35): (32, 0.95, 1.6, 0.9952, 68438.6), ("eg", 25): (22, 1.45, 1.7, 0.9952, 81287.2),
            ("gl", 35): (32, 0.32, 1.5, 0.9956, 57106.1), ("gl", 25): (22, 0.44, 1.6, 0.9954, 62571.1)}


def dehydration(solvent, stages, solvent_temperature=298.15, reflux=None, ratio=None):
    """100 kmol/h of ethanol and water, 1:1, boiling. The paper leaves out the distillate (here all the ethanol fed, 50 kmol/h) and
    the temperature of the solvent (here 25 °C)."""
    feed_stage, share, R, _, _ = BENYAHIA[solvent, stages]
    comps = [{"id": i, "name": SPECIES[i][0], "cas": SPECIES[i][1]} for i in ("et", "w", solvent)]
    doc = stage_column(FULL, comps, {"in": st(None, 101325, 100 * KMOL_H, {"et": 0.5, "w": 0.5}, 0.0), "in2": st(solvent_temperature, 101325, 100 * (ratio or share) * KMOL_H, {solvent: 1})},
                       "NRTL", number_of_stages=n(stages), feed_stage=n(feed_stage), feed_stage_in2=n(4), reflux_ratio=n(reflux or R), top_rate=q(50 * KMOL_H, "mol/s"))
    doc["thermo"]["binary_parameters"] = [{"i": a, "j": b, "name": name, "value": value, "source": "literature"}
                                          for i, j, A, B, alpha in DECHEMA if {i, j} <= {"et", "w", solvent}
                                          for a, b, name, value in ((i, j, "nrtl_b", A / 1.98721), (j, i, "nrtl_b", B / 1.98721), (i, j, "nrtl_alpha", alpha))]
    values, states, _ = solved(doc)
    return states["top"]["mole_fractions"]["et"], values["reboiler_duty"] / (100 * KMOL_H), values, states


@pytest.mark.parametrize("solvent,stages", BENYAHIA)
def test_extractive_columns_against_another_simulator(solvent, stages):
    """ProSimPlus: four columns with two solvents. The purity agrees within 0.005 and the duty within 4 %."""
    purity, duty, _, _ = dehydration(solvent, stages)
    *_, published_purity, published_duty = BENYAHIA[solvent, stages]
    assert purity == pytest.approx(published_purity, abs=0.005)
    assert duty == pytest.approx(published_duty, rel=0.04)


# Gil, García and Rodríguez, Braz. J. Chem. Eng. 31 (2014) 259, table 1: τ_ij = a + b/T.
WITH_CONSTANT = [("w", "et", 3.4578, -0.8009, -586.0809, 246.18, 0.3), ("w", "gl", -1.2515, -0.7318, 272.6075, 170.9167, 0.3), ("w", "eg", 0.3479, -0.0567, 34.8234, -147.1373, 0.3),
                 ("et", "gl", 0.0, 0.0, 442.713, 36.139, 0.3), ("et", "eg", 14.842, -0.1115, -4664.4058, 157.5937, 0.47), ("gl", "eg", 0.0, 0.0, -347.5824, 298.1435, 0.3)]
# table 4: feed stage, reflux ratio, feed temperature (K) or vapour fraction, then reboiler and condenser duty (kJ per kg of ethanol) and ethanol in the distillate
ASPEN = [(12, 0.5, 293.15, 1797, 1268, 0.99926), (16, 0.5, 293.15, 1799, 1268, 0.9998), (16, 0.4, 293.15, 1714, 1184, 0.9997), (16, 0.4, 351.35, 1526, 1184, 0.9997)]


def two_solvents(feed_stage, reflux, temperature):
    """20 stages, 100 kmol/h with 88 % ethanol, 80 kmol/h of ethylene glycol and glycerol (6:4) at 75 °C on stage 4."""
    comps = [{"id": i, "name": SPECIES[i][0], "cas": SPECIES[i][1]} for i in ("w", "et", "gl", "eg")]
    doc = stage_column(FULL, comps, {"in": st(temperature, 101325, 100 * KMOL_H, {"et": 0.88, "w": 0.12}), "in2": st(348.15, 101325, 80 * KMOL_H, {"eg": 0.6, "gl": 0.4})}, "NRTL",
                       number_of_stages=n(20), feed_stage=n(feed_stage), feed_stage_in2=n(4), reflux_ratio=n(reflux), top_rate=q(86.8 * KMOL_H, "mol/s"), pressure=q(101325, "Pa"))
    doc["thermo"]["binary_parameters"] = [{"i": x, "j": y, "name": name, "value": value, "source": "literature"} for i, j, aij, aji, bij, bji, alpha in WITH_CONSTANT
                                          for x, y, name, value in ((i, j, "nrtl_a", aij), (j, i, "nrtl_a", aji), (i, j, "nrtl_b", bij), (j, i, "nrtl_b", bji), (i, j, "nrtl_alpha", alpha))]
    values, states, _ = solved(doc)
    ethanol = states["top"]["molar_flow"]["value"] * states["top"]["mole_fractions"]["et"] * 0.046069  # kg/s
    return values["reboiler_duty"] / ethanol / 1000, values["condenser_duty"] / ethanol / 1000, values, states


@pytest.mark.parametrize("feed_stage,reflux,temperature,boiled,condensed,purity", ASPEN)
def test_a_column_with_two_solvents_against_another_simulator(feed_stage, reflux, temperature, boiled, condensed, purity):
    """Aspen Plus: duties within 4 %, purity within 0.0005."""
    reboiler, condenser, _, states = two_solvents(feed_stage, reflux, temperature)
    assert reboiler == pytest.approx(boiled, rel=0.04) and abs(condenser) == pytest.approx(condensed, rel=0.04)
    assert states["top"]["mole_fractions"]["et"] == pytest.approx(purity, abs=0.0005)


def test_bottom_product_with_two_solvents():
    """The same paper: 156.72 °C and the composition of the bottoms."""
    *_, values, states = two_solvents(12, 0.5, 293.15)
    assert values["bottom_temperature"] == pytest.approx(156.724 + 273.15, abs=1.0)
    assert states["bottom"]["mole_fractions"] == pytest.approx({"et": 0.0131, "w": 0.1286, "eg": 0.5149, "gl": 0.3433}, abs=0.001)


def test_purity_follows_the_solvent_and_the_solvent_heat():
    base, duty, values, states = dehydration("eg", 25)
    assert dehydration("eg", 25, ratio=0.7)[0] < base - 0.002  # half the solvent, less dry ethanol
    _, hot, warm, _ = dehydration("eg", 25, solvent_temperature=351.0)
    # a solvent 53 K warmer saves its own heat, 1.45 kmol per kmol of feed with 155 to 166 J/(mol K) between 25 and 78 °C
    saved = 1.45 * 0.160 * (351.0 - 298.15) * 1000
    assert duty - hot == pytest.approx(saved, rel=0.05)
    assert warm["condenser_duty"] == pytest.approx(values["condenser_duty"], rel=0.01)
    glycol = 145 * KMOL_H
    assert states["bottom"]["molar_flow"]["value"] * states["bottom"]["mole_fractions"]["eg"] == pytest.approx(glycol, rel=1e-3)


# ---- packed columns with several feeds (T703)


def test_two_liquid_feeds_against_the_linear_equations():
    """Dilute absorber with pure water on top and a second, loaded liquid half way down: the two linear differential equations of each
    half are solved here with matrix exponentials."""
    m, V, slices = 1.4, 10.0, 60
    top, second, x2, y_in = 12.0, 10.0, 2e-7, 1e-6
    units = {"gas": 5.0, "liquid": 9.0}  # conductances of the whole bed, over V
    overall = V / (1 / units["gas"] + m / units["liquid"])  # mol/s of gas per unit of y − m x
    feeds = [StageFeed(slices, V, [1 - y_in, y_in, 0], 0.0, [V * (1 - y_in), V * y_in, 0.0], 298.15, 0.0), StageFeed(1, top, [0, 0, 1], 0.0, [0.0] * 3, 298.15),
             StageFeed(slices // 2 + 1, second, [0, x2, 1 - x2], 0.0, [0.0] * 3, 298.15)]
    found, _ = solve_rates(Air([1e6, m, 1e-9]), feeds, [1e5] * slices, Specs(slices, temperatures=[298.15] * slices),
                           same(units["gas"] * V / slices, units["liquid"] * V / slices, 1e4), plug=0.5)

    def half(L):  # d(y, x)/dz downwards over half of the bed
        return expm(0.5 * overall * np.array([[1 / V, -m / V], [1 / L, -m / L]]))

    upper, lower = half(top), half(top + second)

    def bottom(y_out):
        y, x = upper @ [y_out, 0.0]
        return lower @ [y, (top * x + second * x2) / (top + second)]

    zero, one = bottom(0.0), bottom(1e-6)
    y_out = 1e-6 * (y_in - zero[0]) / (one[0] - zero[0])
    assert found.v[0][1] / V == pytest.approx(y_out, rel=0.003)
    assert found.l[-1][1] / (top + second) == pytest.approx(bottom(y_out)[1], rel=0.003)


FEEDS = {"in": st(365, 1.2e5, 50, {"benzene": 0.5, "toluene": 0.5}), "in2": st(380, 1.1e5, 30, {"benzene": 0.7, "toluene": 0.3}), "in3": st(330, 1.3e5, 20, {"benzene": 0.2, "toluene": 0.8})}


def test_heat_of_three_feeds_reaches_the_products():
    values, states, result = solved(packed(8, feeds=FEEDS, feed_stage_in2=n(6), feed_stage_in3=n(14)))
    entering = sum(s["enthalpy_flow"]["value"] for k, s in result["document"]["results"]["streams"].items() if k.startswith("IN"))
    leaving = sum(s["enthalpy_flow"]["value"] for s in states.values())
    assert entering + values["condenser_duty"] + values["reboiler_duty"] == pytest.approx(leaving, abs=1e-5 * values["reboiler_duty"])


def test_limits_of_the_feeds():
    """A feed without flow changes nothing; a stage outside the column and a missing stage are named; there is no fourth feed."""
    alone = solved(packed(5))[1]["top"]["mole_fractions"]["benzene"]
    empty = {"in": st(365, 1.2e5, 100, {"benzene": 0.5, "toluene": 0.5}), "in2": st(380, 1.1e5, 0.0, {"benzene": 0.7, "toluene": 0.3})}
    assert solved(packed(5, feeds=empty, feed_stage_in2=n(9)))[1]["top"]["mole_fractions"]["benzene"] == pytest.approx(alone, abs=1e-6)
    two = {k: FEEDS[k] for k in ("in", "in2")}
    assert {i["params"].get("spec") for i in simulate(packed(5, feeds=two, feed_stage_in2=n(13)))["issues"]} >= {"feed_stage_in2"}
    assert {i["params"].get("spec") for i in simulate(packed(5, feeds=two))["issues"]} >= {"feed_stage_in2"}
    assert validate(packed(5, feeds={**FEEDS, "in4": FEEDS["in"]}, feed_stage_in2=n(6), feed_stage_in3=n(9)))


# ---- stripping (T705)

STRIPPING = [{"id": "w", "name": "Water", "cas": "7732-18-5"}, {"id": "tce", "name": "Trichloroethylene", "cas": "79-01-6"},
             {"id": "n2", "name": "Nitrogen", "cas": "7727-37-9"}, {"id": "o2", "name": "Oxygen", "cas": "7782-44-7"}]


def vapour_pressure(T):
    """Water, Pa: Buck (1981)."""
    t = T - 273.15
    return 611.21 * math.exp((18.678 - t / 234.5) * t / (257.14 + t))


def stripper(celsius, water=0.857, air=6.4, height=2.2, humid=True, slices=20):
    """Gossett's column of 0.19 m, 5/8-inch plastic Pall rings; water in m³ and air in standard m³ per m² and minute.
    15 mm rings have 350 m²/m³ and 88 % voids (Raschig, brochure 701); polyethylene and polypropylene are wetted at 33 mN/m (Onda)."""
    T, section = celsius + 273.15, math.pi / 4 * 0.19**2
    L, G = water / 60 * section * 998 / 0.018015, air / 60 * section * 101325 / 8.314462618 / 273.15
    y = vapour_pressure(T) / 101325 if humid else 0.0
    doc = rate_based_column({"internals": "random"}, STRIPPING, {"in": st(T, 101325, G / (1 - y), {"n2": 0.79 * (1 - y), "o2": 0.21 * (1 - y), "w": y}), "in2": st(T, 101325, L, {"tce": 1e-7, "w": 1 - 1e-7})}, "NRTL",
                            number_of_stages=n(slices), feed_stage=n(slices), feed_stage_in2=n(1), column_diameter=q(0.19, "m"), stage_packing_height=q(height / slices, "m"),
                            packing_area=q(350, "1/m"), packing_size=q(0.0159, "m"), critical_tension=q(0.033, "N/m"))
    doc["thermo"]["henry_components"] = ["tce", "n2", "o2"]
    _, states, _ = solved(doc)
    return 1e-7 / states["bottom"]["mole_fractions"]["tce"], states, L, G


def volatility(T):
    """Concentration in the gas over that in the water, trichloroethylene."""
    return math.exp(_ln(_in_water("79-01-6").coefficients, T)) / (998 / 0.018015) / (8.314462618 * T)


def test_volatility_against_the_measured_one():
    """Gossett (1983): ln H = 9.703 − 4308/T in m³ atm/mol. The compilation used here (Sander 2023) lies 10 to 20 % higher."""
    for T in (283.15, 293.15, 303.15):
        assert 1.10 < volatility(T) / (math.exp(9.703 - 4308 / T) / (8.2057e-5 * T)) < 1.20


def transfer_coefficient(celsius, water=0.857, air=6.4, height=2.2):
    """K_L a in 1/min from the removal, as Gossett evaluates it, with the volatility that the column was calculated with."""
    T = celsius + 273.15
    removal, *_ = stripper(celsius, water, air, height)
    S = volatility(T) * air * T / 273.15 / water
    return S / (S - 1) * math.log((removal * (S - 1) + 1) / S) * water / height


def measured(celsius):
    return math.exp(8.518 - 2515 / (celsius + 273.15))


@pytest.mark.parametrize("celsius", [10, 20, 30])
def test_measured_air_stripping_of_trichloroethylene(celsius):
    """Gossett (1983), Air Force report ESL-TR-81-38, table 2: K_L a of 0.691, 0.936 and 1.243 per minute at 10, 20 and 30 °C.
    Known difference: Onda's equations give 14 to 33 % more. The packing in the report has no stated area."""
    assert 1.10 < transfer_coefficient(celsius) / measured(celsius) < 1.40


def test_air_rate_hardly_matters_and_water_rate_does():
    """Gossett found no effect of the air between 3.17 and 12.49 m/min, as here (2 %), and none of the water between 0.635 and
    1.160 m/min, where Onda's equations rise by 60 %. That is a known difference."""
    base = transfer_coefficient(30)
    for air in (3.17, 12.49):
        assert transfer_coefficient(30, air=air) == pytest.approx(base, rel=0.03)
    assert transfer_coefficient(30, water=1.16) / transfer_coefficient(30, water=0.635) == pytest.approx(1.6, abs=0.1)


def test_removal_grows_with_the_bed_as_transfer_units_do():
    """The same K_L a comes from a bed of half and of twice the height."""
    assert transfer_coefficient(20, height=1.1) == pytest.approx(transfer_coefficient(20, height=4.4), rel=0.02)


def test_dry_air_cools_the_water_by_its_evaporation():
    """Heat balance by hand with 2454 kJ/kg of water at 20 °C, 75.4 J/(mol K) for water and 29.1 for air. The water comes without
    gases, so nitrogen and oxygen dissolve and give off 1300 R and 1500 R (Sander 2023), 3 % of the evaporation."""
    _, states, L, G = stripper(20, humid=False)
    _, humid, _, _ = stripper(20)
    evaporated = states["top"]["molar_flow"]["value"] * states["top"]["mole_fractions"]["w"]
    T_gas, T_water = (states[k]["temperature"]["value"] for k in ("top", "bottom"))
    assert states["top"]["mole_fractions"]["w"] == pytest.approx(vapour_pressure(T_gas) / 101325, rel=0.03)  # leaves saturated
    dissolved = states["bottom"]["molar_flow"]["value"] * 8.314 * sum(states["bottom"]["mole_fractions"][k] * b for k, b in (("n2", 1300), ("o2", 1500)))
    assert L * 75.4 * (293.15 - T_water) == pytest.approx(evaporated * 0.018015 * 2.454e6 - dissolved + G * 29.1 * (T_gas - 293.15), rel=0.02)
    assert humid["bottom"]["temperature"]["value"] == pytest.approx(293.15, abs=0.05)


# ---- trays (T713 to T715)


def tray(key, **inputs):
    result = evaluate_tray_correlation({"id": key, **inputs})
    assert result["ok"], result
    return result["value"]


def test_flooding_on_fairs_chart_against_a_published_reading():
    """Ujile and Iminabo (2014), top tray: 0.133 m/s read at a flow parameter of 0.05147 and 0.9 m, 0.121 m/s for 12.46 mN/m."""
    assert flooding_coefficient(0.9, 0.05147, 0.020) == pytest.approx(0.133, abs=0.001)
    assert flooding_coefficient(0.9, 0.05147, 0.01246) == pytest.approx(0.121, abs=0.001)


def test_critical_liquid_load_of_the_system_limit():
    """Stupin and Kister give the load where their two limits meet:
    L = 0.2/(1 + 1.4 √(Δρ/ρ_G)) · 0.445 (σ Δρ/ρ_G²)^¼; below it the limit no longer depends on the liquid."""
    for tension, liquid, gas in ((0.005, 450, 40), (0.020, 700, 5), (0.060, 960, 0.6)):
        rest = liquid - gas
        load = 0.2 / (1 + 1.4 * math.sqrt(rest / gas)) * 0.445 * (1000 * tension * rest / gas**2) ** 0.25
        inputs = {"surface_tension": tension, "liquid_density": liquid, "gas_density": gas}
        flat, at, above = (tray("stupin_kister_2002", liquid_load=f * load, **inputs) for f in (0.0, 1.0, 1.5))
        assert at == pytest.approx(flat, rel=1e-9)
        assert flat - above == pytest.approx(1.4 * 0.5 * load, rel=1e-9)


def test_tray_types_without_an_equation_are_not_answered():
    """Valve and bubble-cap flooding and entrainment have no source that can be opened: only equations for every tray are listed."""
    listed = list_tray_correlations({})["records"]
    assert {r["tray_type"] for r in listed if r["quantity"] in ("flooding_coefficient", "fractional_entrainment", "entrainment")} == {"sieve"}
    assert {r["id"] for r in listed if r["tray_type"] == "any"} == {"stupin_kister_2002"}
    assert not list_tray_correlations({"tray_type": "bubble_cap"})["ok"]


# Souza, Bagajewicz and Costa (2025), table 13: mean error in % of the fit of Ogboja and Kuye against the chart, by share of flooding
CHART_ERRORS = {0.9: 9.02, 0.8: 34.37, 0.7: 36.24, 0.6: 19.27, 0.5: 7.18, 0.45: 8.26, 0.4: 5.69, 0.35: 1.54, 0.3: 23.63}


@pytest.mark.parametrize("share", CHART_ERRORS)
def test_both_fits_of_the_entrainment_chart(share):
    """The new fit follows the chart within 3 %, so the distance of the old one from it must be the published error. The range of the
    flow parameter behind each error is not printed; 0.01 to 1 is taken here, which leaves some 10 percentage points open."""
    grid = np.geomspace(0.01, 1.0, 40)
    old, new = (np.array([tray(key, flow_parameter=float(f), flooding_fraction=share) for f in grid]) for key in ("ogboja_kuye_1990", "souza_2025"))
    assert 100 * np.mean(abs(old / new - 1)) == pytest.approx(CHART_ERRORS[share], abs=10)


def test_entrainment_read_from_the_chart_in_a_textbook():
    """Treybal, illustration 6.3: 0.05 at 80 % of flooding and a flow parameter of 0.0622, read to one digit."""
    assert 0.04 < tray("souza_2025", flow_parameter=0.0622, flooding_fraction=0.8) < 0.055
    assert 0.045 < tray("ogboja_kuye_1990", flow_parameter=0.0622, flooding_fraction=0.8) < 0.06


def test_new_chart_fit_by_hand_and_its_seams():
    """ln F = −1, F below half of flooding: −7.903 + 0.454 + 0.073 + 0.8264 + (−0.647 + 1.7236 − 1.64816 + 0.531712)."""
    assert tray("souza_2025", flow_parameter=math.exp(-1), flooding_fraction=0.4) == pytest.approx(math.exp(-6.589448), rel=1e-9)
    # F = 0.1 at 80 %: −7.395 + 0.2592 + 1.7908 · 2.302585 + (0.146 − 0.344 + 0.14976 − 0.078336) · 5.301898
    assert tray("souza_2025", flow_parameter=0.1, flooding_fraction=0.8) == pytest.approx(math.exp(-7.1358 + 1.7908 * 2.302585 - 0.126576 * 5.301898), rel=1e-6)
    # F = e at 60 %: −7.743 + 0.162 − (−0.170 + 1.8006) + (0.927 − 2.2836 + 1.69416 − 0.478872)
    assert tray("souza_2025", flow_parameter=math.e, flooding_fraction=0.6) == pytest.approx(math.exp(-7.581 - 1.6306 - 0.141312), rel=1e-9)
    for share in (0.5, 0.6, 0.7, 0.8, 0.9):  # the seam at 0.15 is smaller than twice the largest error of the fit
        assert tray("souza_2025", flow_parameter=0.15, flooding_fraction=share) == pytest.approx(tray("souza_2025", flow_parameter=0.1500001, flooding_fraction=share), rel=0.12)
    for share in (0.29, 0.91):
        assert evaluate_tray_correlation({"id": "souza_2025", "flow_parameter": 0.1, "flooding_fraction": share})["issues"][0]["params"]["target"] == "flooding_fraction"


# Keskinen, Ahlfors and Aittamaa (IChemE Symp. Ser. 152, 2006, 920): sieve trays with air and water. Hole diameter and share, weir height
# (m), air velocity (m/s) and water per weir length (m³/(h·m)) where weeping began.
WEEP_POINTS = [(0.003, 0.106, 0.031, 0.48, 3.6), (0.003, 0.106, 0.050, 0.64, 1.8), (0.005, 0.101, 0.031, 0.48, 2.8), (0.005, 0.101, 0.050, 0.56, 3.6)]


@pytest.mark.parametrize("hole,share,weir,velocity,water", WEEP_POINTS)
def test_weeping_limits_lie_above_the_measured_weep_points(hole, share, weir, velocity, water):
    """All three limits ask for more vapour than the trays needed: a tray that meets them does not weep. The paper does not say to which
    area the air velocity refers; over the bubbling area the holes have 4.5 to 6 m/s, over the whole tray 1.85 times as much."""
    densities = {"gas_density": 1.19, "liquid_density": 998}
    clear = tray("bennett_1983", liquid_flow=water / 3600, weir_length=1.0, weir_height=weir, bubbling_velocity=velocity, **densities)
    holes = velocity / share
    froude = tray("hole_froude", hole_velocity=holes, clear_liquid_height=clear, **densities)
    assert 0.28 < froude < 0.5  # the limit is 0.5
    dry = tray("garcia_fair_2002", gas_density=1.19, hole_velocity=holes, hole_area_fraction=share, tray_thickness=0.003, hole_diameter=hole)
    assert 0.25 < tray("summers_2010", dry_drop_head=dry / 998 / 9.80665, clear_liquid_height=clear) < 0.6  # the limit is 0.6
    depth = weir + 0.75 * (water / 3600) ** (2 / 3)
    limit = (weep_constant(depth) - 0.90 * (25.4 - 1000 * hole)) / math.sqrt(1.19)  # of the tray hydraulics (Sinnott)
    assert 1.4 < limit / holes < 2.2
    assert 0.75 < limit / (holes * 0.0438 / 0.0237) < 1.2


def test_weeping_limits_follow_their_equations():
    """Four times the head at the same Froude number needs twice the hole velocity; the stability factor grows with √(dry drop)."""
    base = {"liquid_density": 998, "gas_density": 1.19}
    assert tray("hole_froude", hole_velocity=8, clear_liquid_height=0.08, **base) == pytest.approx(tray("hole_froude", hole_velocity=4, clear_liquid_height=0.02, **base), rel=1e-9)
    assert tray("summers_2010", dry_drop_head=0.04, clear_liquid_height=0.03) == pytest.approx(2 * tray("summers_2010", dry_drop_head=0.01, clear_liquid_height=0.03), rel=1e-9)
    assert not evaluate_tray_correlation({"id": "summers_2010", "dry_drop_head": 0.01, "clear_liquid_height": 0})["ok"]


# ---- structured packings from the catalogue in the hydraulics and the mass transfer (T702, T717)

ROWS = structured_packings({})["records"]
WITH_VOIDS = [r for r in ROWS if r["voidage"]]


def test_sheet_thickness_follows_from_area_and_voids():
    """2 (1 − ε)/a: 0.1 mm for steel sheets (B1 and Mellapak 2X), up to 0.35 mm for the others."""
    thickness = {r["name"]: 2000 * (1 - r["voidage"]) / r["specific_area"] for r in WITH_VOIDS}
    for name in ("Montz-Pak B1-250", "Montz-Pak B1-500", "Mellapak 500.Y", "Mellapak 2X"):
        assert thickness[name] == pytest.approx(0.1, abs=0.005)
    assert all(0.09 < t < 0.35 for t in thickness.values())


def test_shape_used_with_the_measured_heights_is_the_one_in_the_catalogue():
    """`test_val_columns.py` compares Montz B1-250 with measured heights; its corrugations are those of the record."""
    row = structured_packings({"name": "Montz-Pak B1-250"})["records"][0]
    height = 2 * math.sqrt(2) / 250
    assert (row["corrugation_height"], row["corrugation_base"]) == (pytest.approx(height, rel=0.01), pytest.approx(2 * height, rel=0.01))
    assert row["specific_area"] == 250


CONSTANTS = {"c1": 5.0, "c2": 3.0, "c3": 0.45, "hetp": 0.4, "flooding_target": 0.7}  # of the friction factor; free here, no open source has them (T299)


def stage(gas=1.5, liquid=0.004):
    """One stage of water and air on 1 m², velocities in m/s."""
    return [{"stage": 1.0, "vapor": gas * 1.2, "liquid": liquid * 1000, "rho_v": 1.2, "rho_l": 1000.0, "mu_v": 1.8e-5}]


@pytest.mark.parametrize("row", WITH_VOIDS, ids=lambda r: r["name"])
def test_catalogue_values_reach_the_pressure_drop(row):
    """Stichlmair, Bravo and Fair (1989) by hand: the drop found must return itself through the holdup and the narrowed channels."""
    settings, diameter = {"specific_area": row["specific_area"], "voidage": row["voidage"], **CONSTANTS}, math.sqrt(4 / math.pi)
    _, columns, totals, _ = _packing(stage(), settings, diameter)
    found, a, e = columns["pressure_gradient"]["values"][0], row["specific_area"], row["voidage"]
    d = 6 * (1 - e) / a
    Re = 1.2 * 1.5 * d / 1.8e-5
    friction = 5 / Re + 3 / math.sqrt(Re) + 0.45
    dry = 0.75 * friction * (1 - e) / e**4.65 * 1.2 * 1.5**2 / d
    exponent = (2 + (-5 / Re - 1.5 / math.sqrt(Re)) / friction) / 3
    holdup = 0.555 * (0.004**2 * a / (9.80665 * e**4.65)) ** (1 / 3) * (1 + 20 * (found / (1000 * 9.80665)) ** 2)
    assert found == pytest.approx(dry * ((1 - e + holdup) / (1 - e)) ** exponent * (e / (e - holdup)) ** 4.65, rel=1e-6)
    assert totals["pressure_drop"][0] == pytest.approx(0.4 * found, rel=1e-9)
    lighter = _packing(stage(liquid=0.002), settings, diameter)[1]
    assert dry < lighter["pressure_gradient"]["values"][0] < found and lighter["flooding"]["values"][0] < columns["flooding"]["values"][0]


def test_a_packing_without_liquid_is_an_error_with_a_name():
    """The flooding velocity has no solution near zero liquid. The solver of `fluids` then raises an exception of its own class."""
    with pytest.raises(DiagramError, match="packing_hydraulics"):
        _packing(stage(liquid=1e-9), {"specific_area": 250, "voidage": 0.98, **CONSTANTS}, 1.2)


def test_finer_packing_floods_earlier_and_separates_better():
    """Montz B1-500 against B1-250 with everything else equal: more of the flooding velocity, and less acetone left in the gas."""
    from test_rate_stage import acetone

    flood, left = {}, {}
    for name in ("Montz-Pak B1-250", "Montz-Pak B1-500"):
        row = structured_packings({"name": name})["records"][0]
        shape = {"packing_area": q(row["specific_area"], "1/m"), "voidage": n(row["voidage"]), "corrugation_height": q(row["corrugation_height"], "m"),
                 "corrugation_base": q(row["corrugation_base"], "m"), "corrugation_angle": q(row["corrugation_angle"], "rad")}
        _, states, _ = solved(acetone(options={"internals": "structured", "packing_surface": "steel"}, stage_packing_height=q(0.2, "m"), **shape))
        left[name] = states["top"]["mole_fractions"]["ac"]
        flood[name] = _packing(stage(), {**{k: row[k] for k in ("specific_area", "voidage")}, **CONSTANTS}, 1.2)[1]["flooding"]["values"][0]
    coarse, fine = flood
    assert flood[fine] > 1.1 * flood[coarse]
    assert left[fine] < 0.9 * left[coarse]


def test_sheets_are_fully_wetted_at_common_loads_only():
    """Song, Seibert and Rochelle: a share near 1 for 250 m²/m³ and less for finer packings, more with more water."""
    shares = {r["name"]: sheet_wetted_share(0.007, 998, 0.072, r["specific_area"]) for r in ROWS}
    assert shares["Mellapak 125.X"] > shares["Mellapak 250.Y"] > shares["Mellapak 500.Y"] > shares["Montz-Pak B1-750"]
    assert shares["Mellapak 125.X"] / shares["Mellapak 500.Y"] == pytest.approx(4 ** (1.5 * 0.138), rel=1e-9)
    assert shares["Mellapak 250.Y"] == pytest.approx(0.82, abs=0.03)
