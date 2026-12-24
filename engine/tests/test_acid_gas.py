"""Amines and sour water (T352, T353) against published measurements and the printed output of two other programs."""

import math
import random

import pytest

from opd_engine.calc import run
from opd_engine.calc.acid_gas import (AMINES, MDEA_POINTS, MW_CO2, MW_H2S, MW_NH3, MW_WATER, amine_constants, heat_of_absorption, loadings, pressures,
                                      sour_state)
from opd_engine.data.henry_water import HENRY
from opd_engine.electrolytes import electrolytes as run_electrolytes

MMHG = 133.322368
SWEET = {"amine": "mea", "amine_fraction": 0.2, "gas_flow": 1000, "pressure": 2e6, "co2_fraction": 0.03, "h2s_fraction": 0.01, "co2_target": 1e-3, "h2s_target": 4e-6,
         "lean_co2": 0.1, "lean_h2s": 0.002, "top_temperature": 313.15, "bottom_temperature": 333.15}

# H2S and CO2 per mol of amine; kPa of H2S measured and calculated by the authors' program, kPa of CO2 measured and calculated:
# dissertation at the Universidade Federal de São Carlos (address in the module), table 5 (Kent and Eisenberg's data, 15.3 % MEA, 40 °C) and
# table 6 (Lal, Otto and Mather's data, 2.0 mol/L DEA, 40 °C).
MEA = [(0.0164, 0.387, 0.15, 0.151, 0.19, 0.22), (0.0214, 0.424, 0.28, 0.302, 0.41, 0.505), (0.0056, 0.652, 1.16, 1.07, 57.86, 60.335), (0.314, 0.335, 14.4, 13.61, 2.47, 2.414),
       (0.351, 0.293, 10.19, 11.23, 1.04, 1.205), (0.0712, 0.620, 17.07, 15.10, 69.59, 66.585), (0.425, 0.406, 112.26, 110.29, 47.06, 55.76)]
DEA = [(0.055, 0.178, 0.329, 0.374, 0.224, 0.219), (0.090, 0.226, 0.784, 1.006, 0.470, 0.542), (0.105, 0.077, 0.524, 0.459, 0.057, 0.052), (0.154, 0.107, 0.897, 1.107, 0.114, 0.135),
       (0.247, 0.141, 3.185, 3.384, 0.332, 0.419)]


@pytest.mark.parametrize(("amine", "strength", "rows", "same"), [("mea", 2.53, MEA, 0.01), ("dea", 2.0, DEA, 0.012)])
def test_kent_and_eisenberg_as_another_program_calculates_it(amine, strength, rows, same):
    for h2s, co2, measured_s, printed_s, measured_c, printed_c in rows:
        c, s, _ = pressures(amine, 313.15, strength, co2, h2s)
        assert s / 1e3 == pytest.approx(printed_s, rel=same) and c / 1e3 == pytest.approx(printed_c, rel=same)
        assert s / 1e3 == pytest.approx(measured_s, rel=0.30) and c / 1e3 == pytest.approx(measured_c, rel=0.30)


# K, mol MEA per kg of water, mol CO2 per kg of water, kPa: Wagner et al., J. Chem. Eng. Data 58 (2013) 883, doi:10.1021/je301030z (NIST ThermoML).
WAGNER = [(313.16, 2.863, 1.417, 2.3), (313.18, 2.869, 1.585, 9.93), (313.16, 2.863, 1.732, 28.1), (313.18, 2.869, 1.840, 56.2), (353.16, 2.872, 0.750, 1.59), (353.17, 2.893, 1.029, 5.17),
          (353.17, 2.893, 1.226, 12.8), (353.17, 2.893, 1.364, 23.9), (353.16, 2.893, 1.531, 59.9), (393.20, 2.818, 0.205, 2.06), (393.17, 2.999, 0.439, 5.65), (393.18, 2.999, 0.753, 19.9),
          (393.18, 2.818, 1.020, 74.0)]


def test_co2_over_mea_at_three_temperatures():
    """15 % by weight; mol/L taken as the molality times 0.85 (density 1000 kg/m³). Best at a pressure above 10 kPa, a third of the measurement at the leanest hot point."""
    ratio = {(T, p): pressures("mea", T, 0.85 * m, c / m, 0.0)[0] / 1e3 / p for T, m, c, p in WAGNER}
    assert all(0.80 < r < 1.06 for (T, p), r in ratio.items() if p > 9)
    assert all(0.30 < r < 0.95 for (T, p), r in ratio.items() if p <= 9)
    for T, m, c, p in WAGNER:  # the loading is much closer than the pressure
        assert loadings("mea", T, 0.85 * m, p * 1e3, 0.0)[0] == pytest.approx(c / m, abs=0.05)


def test_hydrogen_sulfide_over_mea_and_dea():
    """IUPAC Solubility Data Series 32: Lee, Otto and Mather (2.5 mol/L MEA; smoothed values for 2.0 mol/L DEA), Lawson and Garst (15.2 % MEA)."""
    for T, p, x in [(313.15, 154.4, 0.93), (313.15, 18.4, 0.78), (313.15, 1.5, 0.373), (313.15, 0.073, 0.0789), (373.15, 1379.6, 1.04)]:
        assert loadings("mea", T, 2.5, 0.0, p * 1e3)[1] == pytest.approx(x, abs=0.13)
    for p, x in [(0.218, 0.068), (0.689, 0.136), (2.18, 0.230), (6.89, 0.382), (21.8, 0.562), (68.9, 0.730), (218, 0.875)]:
        assert loadings("dea", 323.2, 2.0, 0.0, p * 1e3)[1] == pytest.approx(x, abs=0.12)
    assert loadings("dea", 323.2, 2.0, 0.0, 689e3)[1] - 1.002 == pytest.approx(0.17, abs=0.01)  # too high above 2 bar, where the gas dissolves physically


def test_mdea_against_measurements_that_were_not_fitted():
    """2.56 mol/kg at 40 °C, quoted in table 12 of Suleman et al. (2021); the loading is up to 12 % low."""
    for p, x, low in [(101e3, 0.866, 0.88), (294e3, 0.99, 0.92), (640e3, 1.083, 0.93), (2360e3, 1.204, 1.0)]:
        assert low < loadings("mdea", 313.15, 1.96, p, 0.0)[0] / x < 1.07


def test_mdea_constant_is_the_fit_it_claims_to_be():
    """Solve each measured point for the constant and draw the line again."""
    from scipy.optimize import brentq
    from scipy.stats import linregress

    molar, own, none = AMINES["mdea"]
    points = []
    try:
        for T, strength, loading, p in MDEA_POINTS:
            def miss(ln_k: float) -> float:
                AMINES["mdea"] = (molar, lambda _: math.exp(ln_k), none)
                return pressures("mdea", T, strength, loading, 0.0)[0] - p
            points.append((1 / T, brentq(miss, -26, -10)))
    finally:
        AMINES["mdea"] = (molar, own, none)
    # The same source prints 1.233e-9 to 5.970e-8 for these points.
    assert [math.exp(v) for _, v in points] == pytest.approx([1.233e-9, 3.614e-9, 8.204e-9, 2.143e-8, 5.970e-8], rel=0.003)
    line = linregress(*zip(*points))
    for T in (298.15, 343.15, 393.15):
        assert math.log(own(T)) == pytest.approx(line.intercept + line.slope / T, abs=2e-5)


def test_heats_of_absorption_have_the_usual_size():
    """GPSA-type design values: MEA about 85, DEA about 70 kJ per mol of CO2; H2S less than CO2."""
    for amine, low, high in (("mea", 75e3, 95e3), ("dea", 60e3, 78e3), ("mdea", 40e3, 62e3)):
        co2, h2s = heat_of_absorption(amine, 313.15, 2.5, 0.3, 0.05)
        assert low < co2 < high and 25e3 < h2s < co2


def test_balances_and_mass_action_of_random_solutions():
    rng = random.Random(0)
    for _ in range(40):
        amine, T, strength = rng.choice(list(AMINES)), rng.uniform(298.15, 413.15), rng.uniform(0.5, 6)
        c, s = rng.choice([0.0, rng.uniform(0.001, 0.9)]), rng.choice([0.0, rng.uniform(0.001, 0.6)])
        p_c, p_s, z = pressures(amine, T, strength, c, s)
        k = amine_constants(amine, T)[0]
        assert z.carbon == pytest.approx(c * strength, abs=1e-10) and z.sulfur == pytest.approx(s * strength, abs=1e-10) and z.nitrogen == pytest.approx(strength, rel=1e-10)
        assert abs(z.charge()) < 1e-9
        assert z.free * z.h / z.protonated == pytest.approx(k.base, rel=1e-9) and z.h * z.hydroxide == pytest.approx(k.water, rel=1e-9)
        if s:
            assert z.bisulfide * z.h / z.h2s == pytest.approx(k.sulfide, rel=1e-9)
        if c:
            assert z.bicarbonate * z.h / z.co2 == pytest.approx(k.first, rel=1e-6)
            assert loadings(amine, T, strength, p_c, p_s)[:2] == pytest.approx((c, s), abs=1e-6)


def test_absorber_closes_its_balance_and_meets_its_approach():
    a = run("amine_sweetening", None, SWEET)
    assert a["ok"], a["issues"]
    v = {k: x["value"] for k, x in a["values"].items()}
    treated = 1000 * 0.96 / (1 - 1e-3 - 4e-6)
    assert v["treated_flow"] == pytest.approx(treated)
    assert v["amine_flow"] * (v["rich_co2"] - 0.1) == pytest.approx(30 - treated * 1e-3, rel=1e-8)
    assert v["amine_flow"] * (v["rich_h2s"] - 0.002) == pytest.approx(10 - treated * 4e-6, rel=1e-8)
    assert max(v["rich_co2_pressure"] / 6e4, v["rich_h2s_pressure"] / 2e4) == pytest.approx(0.8, rel=1e-6)
    assert v["circulation"] * 0.2 / 0.0610831 == pytest.approx(v["amine_flow"])
    doubled = run("amine_sweetening", None, {**SWEET, "gas_flow": 2000})["values"]
    assert doubled["circulation"]["value"] == pytest.approx(2 * v["circulation"], rel=1e-8) and doubled["rich_co2"]["value"] == pytest.approx(v["rich_co2"], rel=1e-8)
    assert run("amine_sweetening", None, {**SWEET, "approach": 0.4})["values"]["circulation"]["value"] > v["circulation"]
    codes = {i.code for i in run("amine_sweetening", None, {**SWEET, "lean_co2": 0.4, "lean_h2s": 0.05})["issues"]}
    assert "amine_target_unreachable" in codes
    assert run("amine_sweetening", None, {**SWEET, "amine": "mdea"})["ok"]


@pytest.mark.parametrize(("change", "code"), [({"lean_co2": 0.9}, "amine_lean_too_rich"), ({"co2_target": 0.5}, "out_of_range"), ({"bottom_temperature": 450.0}, "out_of_range"), ({"amine": "tea"}, "invalid_option"),
                                             ({"co2_fraction": 0.0, "h2s_fraction": 0.0, "co2_target": 0.0, "h2s_target": 0.0}, "missing_spec"), ({"gas_flow": -1}, "out_of_range")])
def test_sweetening_refuses(change, code):
    a = run("amine_sweetening", None, {**SWEET, **change})
    assert not a["ok"] and a["issues"][0].code == code


# mol per kg of solution of NH3, CO2, H2S at 80 °C and mm Hg of NH3 as the SWEQ program of the EPA report prints it (table 24).
SWEQ = [(5.606, 1.485, 3.000, 108.5), (1.963, 0.027, 0.165, 195.9), (4.101, 1.999, 1.487, 47.4), (1.048, 0.204, 0.083, 73.8), (0.542, 0.460, 0.093, 4.3)]


def test_sour_water_as_the_epa_report_prints_it():
    for nh3, co2, h2s, printed in SWEQ:
        assert sour_state(353.15, nh3, co2, h2s).pressure["nh3"] / MMHG == pytest.approx(printed, abs=0.11)


def test_sour_water_sample_run():
    """Table 17 of the report: 20 psia, pH 8.5 held with caustic, traces of the gases. K-values 11.03, 57.78 and 13.62; the printed amount of CO2 has two digits,
    and the acid of the sample (0.05 %) adds an ionic strength that this model does not have, so CO2 is looser."""
    x = {"nh3": 0.00091e-2 / MW_NH3, "co2": 0.00017e-2 / MW_CO2, "h2s": 0.00073e-2 / MW_H2S}
    s = sour_state(382.026, x["nh3"], x["co2"], x["h2s"], ph=8.5)
    P = 20 * 6894.757
    assert s.pressure["water"] == pytest.approx(P, rel=3e-4)
    k = {g: s.pressure[g] / P / (x[g] * MW_WATER) for g in x}
    assert k["nh3"] == pytest.approx(11.03, rel=0.003) and k["h2s"] == pytest.approx(13.62, rel=0.003) and k["co2"] == pytest.approx(57.78, rel=0.11)


def test_sour_water_hand_example():
    """Section 5 of the report, worked by hand at 100 °C: 2.15 mol NH3 and 0.0096/0.0384 of that of H2S per kg give pH 8.38, 1.68 mol free ammonia at 6.72 psia."""
    s = sour_state(373.15, 2.118, 0.0, 0.5295)
    assert s.species.pH == pytest.approx(8.38, abs=0.02)
    assert s.pressure["nh3"] / s.species.free / 6894.757 == pytest.approx(6.72 / 1.68, rel=0.025)


@pytest.mark.parametrize(("gas", "cas", "ph"), [("nh3", "7664-41-7", 13.0), ("co2", "124-38-9", 2.0), ("h2s", "7783-06-4", 2.0)])
def test_dilute_limit_is_henrys_law(gas, cas, ph):
    """Sander's compilation, mol/(m³ Pa) at 25 °C, for the gas that is not ionised."""
    amounts = {"nh3": 0.0, "co2": 0.0, "h2s": 0.0, gas: 1e-6}
    assert 1e-3 / sour_state(298.15, **amounts, ph=ph).pressure[gas] == pytest.approx(HENRY[cas][0], rel=0.10)


def test_sour_water_balances():
    rng = random.Random(0)
    for _ in range(30):
        n, c, s, b = rng.uniform(0.05, 4), rng.uniform(0, 1.5), rng.uniform(0, 1.5), rng.choice([0.0, 0.3])
        z = sour_state(rng.uniform(293.15, 413.15), n, c, s, b).species
        assert (z.nitrogen, z.carbon, z.sulfur) == pytest.approx((n, c, s), abs=1e-9) and abs(z.charge(b)) < 1e-9


def test_boiling_point_gives_the_pressure_back():
    w = {"nh3_fraction": 0.02, "co2_fraction": 0.005, "h2s_fraction": 0.02}
    a = run("sour_water", None, {"given": "pressure", "pressure": 1.5e5, **w})
    T = a["values"]["boiling_temperature"]["value"]
    back = run("sour_water", None, {"temperature": T, **w})
    assert back["values"]["total_pressure"]["value"] == pytest.approx(1.5e5, rel=1e-7)
    assert sum(r[3] for r in back["tables"]["volatility"]["rows"]) == pytest.approx(1)
    water = run("sour_water", None, {"given": "pressure", "pressure": 101325})
    assert water["values"]["boiling_temperature"]["value"] == pytest.approx(373.15, abs=0.1)
    # Pure water at 100 °C is neutral at pH 6.13 by the ion product that the salt tool uses.
    neutral = run_electrolytes({"type": "activity", "substances": [{"formula": "NaCl", "molality": 1e-6}], "temperature": 373.15})
    assert water["values"]["ph"]["value"] == pytest.approx(neutral["values"]["ph"]["value"], abs=0.03)
    assert run("sour_water", None, {"given": "pressure", "pressure": 1e8, **w})["issues"][0].code == "sour_no_boiling"
    assert not run("sour_water", None, {"temperature": 450.0, **w})["ok"]
    assert "sour_high_pressure" in {i.code for i in run("sour_water", None, {"temperature": 413.15, **w})["issues"]}


def test_caustic_frees_ammonia_and_holds_the_acids():
    w = {"temperature": 353.15, "nh3_fraction": 0.02, "co2_fraction": 0.005, "h2s_fraction": 0.02}
    plain, basic = (run("sour_water", None, {**w, "caustic_fraction": x})["values"] for x in (0.0, 0.02))
    assert basic["ph"]["value"] > plain["ph"]["value"] and basic["free_ammonia"]["value"] > plain["free_ammonia"]["value"] and basic["free_h2s"]["value"] < plain["free_h2s"]["value"]
