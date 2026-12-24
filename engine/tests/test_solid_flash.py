"""Dry ice and other pure solids beside gas and liquid (T356, T357)."""

import math
import random

import pytest

from opd_engine.calc import run
from opd_engine.calc.solid_flash import P_TRIPLE, T_TRIPLE, V_DRY_ICE, Fluid, _slope, flash, freezing_point, sublimation_pressure
from opd_engine.calc.solved import thermo_of
from opd_engine.solid_liquid import solid_liquid

METHANE, CO2 = ("m", "Methane", "74-82-8"), ("c", "Carbon dioxide", "124-38-9")
NITROGEN, BENZENE, NAPHTHALENE = ("n", "Nitrogen", "7727-37-9"), ("b", "Benzene", "71-43-2"), ("p", "Naphthalene", "91-20-3")


def document(components, z, T, P, package="PR", flow=10.0):
    return {"components": [{"id": i, "name": n, "cas": c} for i, n, c in components], "thermo": {"package": package},
            "results": {"streams": {"S": {"temperature": {"value": T, "unit": "K"}, "pressure": {"value": P, "unit": "Pa"}, "molar_flow": {"value": flow, "unit": "mol/s"}, "mole_fractions": z}}}}


def fluid_of(components, package="PR"):
    return Fluid(thermo_of({"components": [{"id": i, "name": n, "cas": c} for i, n, c in components], "thermo": {"package": package}}))


# Mole fraction of CO2 in methane, kPa, K: Zhang et al., J. Chem. Eng. Data 56 (2011) 2971, doi:10.1021/je200261a (NIST ThermoML).
FROST = [(0.108, 1342.4, 197.5), (0.108, 2031, 200.5), (0.108, 4446.1, 205.3), (0.178, 497.3, 191.1), (0.178, 869.5, 197.4), (0.178, 1581.5, 205.1), (0.178, 2943.2, 210.3), (0.334, 307.1, 194.2), (0.334, 447.6, 199.5),
         (0.334, 572, 202.6), (0.334, 727, 203.8), (0.334, 1144, 209.5), (0.424, 293.1, 196.5), (0.424, 478.1, 202.5), (0.424, 854, 209.5), (0.542, 328.7, 202.7), (0.542, 567.8, 209.1)]


@pytest.mark.parametrize("package", ["PR", "SRK"])
def test_frost_points_of_co2_in_methane(package):
    fluid = fluid_of([METHANE, CO2], package)
    misses = [freezing_point(fluid, [1 - y, y], 1, P * 1e3, 154.0) - T for y, P, T in FROST]
    assert max(map(abs, misses)) < 1.25 and abs(sum(misses) / len(misses)) < 0.4


def test_sublimation_pressure():
    """The authors' value at the normal sublimation point, and Giauque and Egan's measurements (1937) as an Antoine equation in the NIST WebBook, 154.26 to 195.89 K."""
    assert sublimation_pressure(194.6855) == pytest.approx(101325, rel=1e-5) and sublimation_pressure(T_TRIPLE) == P_TRIPLE
    for T in (155.0, 165.0, 175.0, 185.0, 195.0):
        assert sublimation_pressure(T) == pytest.approx(1e5 * 10 ** (6.81228 - 1301.679 / (T - 3.494)), rel=0.012)
    for T in (160.0, 200.0, 216.0):
        assert _slope(T) == pytest.approx((math.log(sublimation_pressure(T + 1e-3)) - math.log(sublimation_pressure(T - 1e-3))) / 2e-3, rel=1e-6)


def test_sublimation_pressure_below_154_kelvin():
    """Equation 3.12 ends at 154 K. The polynomial of Fray and Schmitt (2009) goes on from there without a step, and agrees with
    ln (p / hPa) = 23.3494 − 3182.48/T (Mars, 1992, p. 959, for 120 to 160 K), which was not used."""
    assert sublimation_pressure(153.999999) == pytest.approx(sublimation_pressure(154.0), rel=1e-6)
    assert _slope(153.999) == pytest.approx(_slope(154.0), rel=0.01)
    for T in (120, 130, 140, 150):
        assert sublimation_pressure(T) == pytest.approx(100 * math.exp(23.3494 - 3182.48 / T), rel=0.02)
        assert _slope(T) == pytest.approx((math.log(sublimation_pressure(T + 0.01)) - math.log(sublimation_pressure(T - 0.01))) / 0.02, rel=1e-6)


def test_heat_of_sublimation():
    """25.2 kJ/mol at 195 K from Giauque and Egan's calorimeter. The 26.1 kJ/mol at 207 K of Stephenson and Malanowski (both in the NIST WebBook) come from
    vapour pressures with an ideal gas, and the slope of our curve gives the same; with the real gas volume the heat is 4.5 % lower."""
    fluid = fluid_of([METHANE, CO2])
    heat = {T: float(fluid.phase(1, T, sublimation_pressure(T), False).H()) - fluid.solid(1, T, sublimation_pressure(T))[1] for T in (194.7, 207.0)}
    assert heat[194.7] == pytest.approx(25.2e3, rel=0.02)
    assert 8.314462618 * 207.0**2 * _slope(207.0) == pytest.approx(26.1e3, rel=0.01) and heat[207.0] == pytest.approx(24.9e3, rel=0.01)
    assert V_DRY_ICE == pytest.approx(28.16e-6, rel=1e-3)


@pytest.mark.parametrize(("z", "T", "P", "phases"), [({"m": 0.8, "c": 0.2}, 190.0, 2e6, "SV"), ({"m": 0.9, "c": 0.1}, 165.0, 2e6, "SL"), ({"m": 0.7, "c": 0.3}, 205.0, 2.5e6, "SV")])
def test_equilibrium_material_and_order(z, T, P, phases):
    fluid = fluid_of([METHANE, CO2])
    n = [10 * z["m"], 10 * z["c"]]
    found = flash(fluid, n, [1], T, P)
    s = found.solids.get(1, 0.0)
    assert s > 0 and sum(p.amount * p.xs[1] for p in found.fluids) + s == pytest.approx(n[1], rel=1e-14)
    assert ("V" if found.gas else "L") == phases[1]
    assert float(found.fluids[0].phase.fugacities()[1]) == pytest.approx(fluid.solid(1, T, P)[0], rel=1e-8)


def test_three_phases_at_once():
    """Between the frost line and the solid–liquid line a mixture has gas, liquid and solid: with two components only at one temperature for each pressure, with three over a range."""
    fluid = fluid_of([METHANE, CO2, NITROGEN])
    found = None
    for T in [150 + 0.5 * k for k in range(10, 60)]:
        trial = flash(fluid, [6.0, 2.0, 2.0], [1], T, 3e6)
        if trial.solids and trial.gas and trial.liquids and 0.2 < trial.gas.amount < 9.8:
            found = trial
            break
    assert found is not None
    f_solid = fluid.solid(1, found.T, 3e6)[0]
    assert float(found.gas.phase.fugacities()[1]) == pytest.approx(f_solid, rel=1e-7) and float(found.liquids[0].phase.fugacities()[1]) == pytest.approx(f_solid, rel=1e-6)


def test_heat_gives_the_temperature_back_and_counts_the_solid():
    doc = document([METHANE, CO2], {"m": 0.8, "c": 0.2}, 250.0, 2e6)
    a = run("solid_flash", doc, {"stream": "S", "temperature": 190.0})
    v = {k: x["value"] for k, x in a["values"].items()}
    b = run("solid_flash", doc, {"stream": "S", "given": "duty", "duty": v["heat"]})
    assert b["values"]["end_temperature"]["value"] == pytest.approx(190.0, abs=1e-5) and b["values"]["solid_flow"]["value"] == pytest.approx(v["solid_flow"], rel=1e-5)
    # The same path by hand: cool the gas that stays, sublimate the rest at its own low pressure (gas parts by the flasher).
    th = thermo_of(doc)
    stays = 10 - v["solid_flow"]
    left = [8 / stays, (2 - v["solid_flow"]) / stays]
    by_hand = stays * th.flash_raw(left, T=190.0, P=2e6).H() + v["solid_flow"] * Fluid(th).solid(1, 190.0, 2e6)[1] - 10 * th.flash_raw([0.8, 0.2], T=250.0, P=2e6).H()
    assert v["heat"] == pytest.approx(by_hand, rel=1e-9)
    assert sum(r[4] for r in a["tables"]["phases"]["rows"]) == pytest.approx(v["solid_flow"])
    for row in a["tables"]["phases"]["rows"]:
        assert row[1] == pytest.approx(row[2] + row[3] + row[4], rel=1e-9)


def test_twice_the_flow_and_other_order():
    z, found = {"m": 0.5, "c": 0.3, "n": 0.2}, []
    for components in ([METHANE, CO2, NITROGEN], [NITROGEN, CO2, METHANE]):
        one, two = (run("solid_flash", document(components, z, 230.0, 1.5e6, flow=f), {"stream": "S", "temperature": 195.0})["values"] for f in (5.0, 10.0))
        assert two["solid_flow"]["value"] == pytest.approx(2 * one["solid_flow"]["value"], rel=1e-8) and two["heat"]["value"] == pytest.approx(2 * one["heat"]["value"], rel=1e-8)
        found.append((one["solid_flow"]["value"], one["first_solid"]["value"]))
    assert found[0] == pytest.approx(found[1], rel=1e-7) and found[0][0] > 0


def test_solubility_agrees_with_the_solid_liquid_tool():
    """Naphthalene in benzene, ideal liquid: the temperature at which it starts to freeze against `solid_liquid`."""
    doc = document([BENZENE, NAPHTHALENE], {"b": 0.6, "p": 0.4}, 350.0, 101325.0, "IDEAL")
    a = run("solid_flash", doc, {"stream": "S", "solids": "all", "temperature": 290.0})
    assert a["ok"], a["issues"]
    full = {"format": "opd-flowsheet", "version": "0.1", "name": "t", "components": doc["components"], "thermo": doc["thermo"], "units": [], "streams": []}
    line = solid_liquid(full, {"type": "saturation", "components": ["p", "b"], "mole_fractions": [0.4, 0.6], "t_min": 250.0, "activity": "ideal"})
    assert line["ok"], line["issues"]
    reference = line["temperature"]
    assert a["values"]["first_solid"]["value"] == pytest.approx(reference, abs=1e-5)


def test_both_solids_at_the_eutectic():
    """Above the eutectic, on either side, only the component in excess."""
    fluid = fluid_of([BENZENE, NAPHTHALENE], "IDEAL")
    rich = flash(fluid, [9.5, 0.5], [0, 1], 273.0, 101325.0)
    assert set(rich.solids) == {0}
    assert set(flash(fluid, [6.0, 4.0], [0, 1], 279.0, 101325.0).solids) == {1}


def test_random_mixtures_close():
    rng = random.Random(0)
    fluid = fluid_of([METHANE, CO2, NITROGEN])
    for _ in range(12):
        n = [rng.uniform(1, 8), rng.uniform(0.2, 5), rng.choice([0.0, rng.uniform(0.1, 4)])]
        T, P = rng.uniform(165, 214), rng.uniform(2e5, 4e6)
        found = flash(fluid, n, [1], T, P)
        s = found.solids.get(1, 0.0)
        gap = math.log(float(found.fluids[0].phase.fugacities()[1]) / fluid.solid(1, T, P)[0])
        assert abs(gap) < 1e-7 if s else gap < 1e-9


@pytest.mark.parametrize(("components", "z", "package", "request_", "code"), [
    ([METHANE, NITROGEN], {"m": 0.5, "n": 0.5}, "PR", {}, "solid_no_co2"),
    ([METHANE, CO2], {"m": 0.5, "c": 0.5}, "IDEAL", {}, "solid_package"),
    ([METHANE, CO2], {"m": 0.5, "c": 0.5}, "PR", {"temperature": 80.0}, "out_of_range"),
    ([METHANE, CO2], {"m": 0.5, "c": 0.5}, "PR", {"stream": "X"}, "solve_first"),
    ([METHANE, CO2], {"m": 0.5, "c": 0.5}, "PR", {"given": "duty", "duty": -1e9}, "solid_too_cold"),
])
def test_refuses(components, z, package, request_, code):
    a = run("solid_flash", document(components, z, 250.0, 1e6, package), {"stream": "S", "temperature": 190.0, **request_})
    assert not a["ok"] and a["issues"][0].code == code


def test_a_component_with_no_flow_changes_nothing():
    a = run("solid_flash", document([METHANE, CO2, NITROGEN], {"m": 0.8, "c": 0.2, "n": 0.0}, 250.0, 2e6), {"stream": "S", "temperature": 190.0})
    b = run("solid_flash", document([METHANE, CO2], {"m": 0.8, "c": 0.2}, 250.0, 2e6), {"stream": "S", "temperature": 190.0})
    assert a["values"]["solid_flow"]["value"] == pytest.approx(b["values"]["solid_flow"]["value"], rel=1e-9)
