"""Gas drying with TEG (T354) against measured activity coefficients, dew points and boiling points."""

import pytest
from chemicals.iapws import Psat_IAPWS

from opd_engine.calc import run
from opd_engine.calc.glycol import _mole, _purity, dew_point, ice_pressure, reboiler_temperature, saturation, vapour_pressure, water_activity

BASE = {"gas_flow": 1000, "pressure": 6e6, "temperature": 308.15, "lean_glycol": 0.99, "glycol_ratio": 25}

# Activity coefficient of water at infinite dilution in TEG: measurements collected in table 2 of https://hrcak.srce.hr/file/83728.
DILUTE = [(300.43, 0.551), (311.71, 0.575), (313.0, 0.5786), (323.26, 0.590), (333.76, 0.617), (343.43, 0.624), (355.93, 0.636), (364.93, 0.669), (378.32, 0.692)]


def test_water_at_infinite_dilution():
    for T, gamma in DILUTE:
        assert water_activity(T, 1e-7) / 1e-7 == pytest.approx(gamma, rel=0.035)
    assert water_activity(477.15, 1e-7) / 1e-7 == pytest.approx(0.7435, rel=0.005)  # the authors' own value at 204 °C


def test_dew_points_of_the_literature():
    """Mass fraction, contact temperature, dew point (K) as reported in table 2 of https://core.ac.uk/download/158828048.pdf. Those charts hold for low pressure."""
    for w, T, dew in [(0.95, 303.15, 278.15), (0.97, 318.15, 284.65), (0.98, 333.15, 290.65), (0.99, 283.15, 243.15), (0.999, 303.15, 232.65), (0.9997, 283.15, 210.0), (0.9999, 303.15, 211.7)]:
        assert dew_point(saturation(T, 1e5, water_activity(T, _mole(w))), 1e5) == pytest.approx(dew, abs=2.0)


def test_boiling_points_with_much_water():
    """Pa, mole fraction of water, K: Chouireb et al., J. Chem. Eng. Data 63 (2018) 2394 and Mostafazadeh et al., 54 (2009) 876 (NIST ThermoML)."""
    for P, x, T in [(70e3, 0.918, 366.07), (70e3, 0.753, 371.85), (70e3, 0.601, 381.32), (70e3, 0.455, 393.15), (50e3, 0.939, 356.13), (50e3, 0.752, 363.25), (50e3, 0.543, 374.33),
                    (85e3, 0.543, 390.45), (85e3, 0.704, 380.15), (85e3, 0.826, 374.95), (85e3, 0.915, 371.55)]:
        assert reboiler_temperature(x, P) == pytest.approx(T, abs=2.0)


def test_the_two_boiling_point_series_disagree_with_little_water():
    """0.339 water at 70 kPa boils at 410.8 K in one series, 0.325 water at the higher pressure of 85 kPa at 403.95 K in the other; the model lies between or above."""
    assert reboiler_temperature(0.339, 70e3) - 410.80 == pytest.approx(-8.2, abs=0.3)
    assert reboiler_temperature(0.325, 85e3) - 403.95 == pytest.approx(6.6, abs=0.3)


def test_reboiler_of_a_plant():
    """At 204 °C and one atmosphere a reboiler without stripping gas gives 98.5 to 99 %: the usual statement of glycol manuals."""
    assert 0.985 < _purity(477.15, 101325.0) < 0.9915


def test_vapour_pressures():
    assert vapour_pressure(273.1499) == pytest.approx(Psat_IAPWS(273.15), rel=3e-4)
    assert ice_pressure(273.16) == pytest.approx(611.657, rel=2e-4)
    assert vapour_pressure(250.0) / ice_pressure(250.0) == pytest.approx(1.25, abs=0.02)
    assert vapour_pressure(233.15) == pytest.approx(18.9, rel=0.02)  # Smithsonian tables: 0.1891 mb over water at -40 °C


def test_absorber_balance_and_limits():
    a = run("glycol_drying", None, BASE)
    assert a["ok"], a["issues"]
    v = {k: x["value"] for k, x in a["values"].items()}
    dry = 1000 * (1 - v["water_in"])
    taken = dry * (v["water_in"] / (1 - v["water_in"]) - v["water_out"] / (1 - v["water_out"])) * 0.01801528
    assert v["removed_water"] == pytest.approx(taken, rel=1e-9) and v["circulation"] == pytest.approx(25 * taken, rel=1e-9)
    assert v["rich_glycol"] * (v["circulation"] + taken) == pytest.approx(0.99 * v["circulation"], rel=1e-9)
    assert v["best_dew_point"] < v["dew_point"] < v["frost_point"] < 273.15
    ideal = run("glycol_drying", None, {**BASE, "stages": 20, "glycol_ratio": 500})["values"]
    assert ideal["dew_point"]["value"] == pytest.approx(v["best_dew_point"], abs=0.05)
    dews = [run("glycol_drying", None, {**BASE, "glycol_ratio": r})["values"]["dew_point"]["value"] for r in (10, 20, 40, 80)]
    assert dews == sorted(dews, reverse=True)
    dews = [run("glycol_drying", None, {**BASE, "stages": n})["values"]["dew_point"]["value"] for n in (0.5, 1, 2, 4)]
    assert dews == sorted(dews, reverse=True)


def test_design_gives_its_dew_point_back():
    a = run("glycol_drying", None, {**BASE, "task": "find", "wanted_dew_point": 263.15})
    w = a["values"]["lean_glycol"]["value"]
    assert run("glycol_drying", None, {**BASE, "lean_glycol": w})["values"]["dew_point"]["value"] == pytest.approx(263.15, abs=1e-4)


@pytest.mark.parametrize(("change", "code"), [({"task": "find", "wanted_dew_point": 201.0}, "glycol_out_of_reach"), ({"task": "find", "wanted_dew_point": 305.0}, "glycol_no_need"), ({"temperature": 400.0}, "out_of_range"),
                                             ({"wet_gas": "given", "water_fraction": 1e-5}, "glycol_too_wet"), ({"wet_gas": "given", "water_fraction": 0.5}, "out_of_range"), ({"lean_glycol": 1.2}, "out_of_range")])
def test_refuses(change, code):
    a = run("glycol_drying", None, {**BASE, **change})
    assert not a["ok"] and a["issues"][0].code == code


def test_warns_where_glycol_breaks_down():
    assert "glycol_decomposes" in {i.code for i in run("glycol_drying", None, {**BASE, "lean_glycol": 0.997})["issues"]}
    assert "glycol_decomposes" not in {i.code for i in run("glycol_drying", None, {**BASE, "lean_glycol": 0.997, "reboiler_pressure": 2e4})["issues"]}
