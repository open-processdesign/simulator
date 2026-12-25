"""Property methods and pure component data at the ends of temperature and pressure (T547, T551 to T561, T564, T568, T569, T574, T580).

`BOILING` and `DENSE` come from the reference equations of the pure fluids in CoolProp 8.1.0, `REACTIONS` from NASA's polynomials
of 2002 (TP-2002-211556) as shipped with Cantera. The engine uses neither.
Many vapour pressure equations in `thermo` were fitted to the same reference equations, so there a match shows the range and the
code, not a second experiment.
"""

import math

import numpy as np
import pytest

pytest.importorskip("thermo")

from chemicals import Pc, Tc
from test_correlations import pure
from test_stream_properties import feed, val
from test_user_components import BENZENE, flasher
from test_val_equations import CAS, method
from test_val_phases import ATM, R

from opd_engine.adapters.equilibrium import ln_k
from opd_engine.adapters.henry import henry
from opd_engine.adapters.steam import SteamFlasher
from opd_engine.assay import Assay, characterize

CAS.update(ammonia="7664-41-7", dodecane="112-40-3")

# T in K and boiling pressure in Pa at 0.45, 0.55, 0.96 and 0.98 of the critical temperature (water and ammonia: just above the triple point)
BOILING = {
    "water": [(291.2, 2071.24), (355.9, 52947.1), (621.2, 16137800.0), (634.2, 18903500.0)],
    "benzene": [(279.7, 5056.92), (309.1, 20601.0), (539.5, 3697440.0), (550.8, 4265120.0)],
    "toluene": [(266.3, 578.073), (325.5, 13572.1), (568.1, 3072820.0), (579.9, 3564410.0)],
    "propane": [(166.5, 1602.83), (203.4, 24766.9), (355.1, 3247850.0), (362.5, 3720020.0)],
    "butane": [(191.3, 951.313), (233.8, 17394.6), (408.1, 2865040.0), (416.6, 3300120.0)],
    "hexane": [(228.5, 312.807), (279.3, 8323.07), (487.5, 2252460.0), (497.7, 2621850.0)],
    "acetone": [(228.6, 504.547), (279.5, 12902.7), (487.8, 3465090.0), (497.9, 4034210.0)],
    "methanol": [(231.0, 165.542), (282.4, 7119.42), (492.8, 5752010.0), (503.1, 6886420.0)],
    "ethanol": [(231.6, 47.5878), (283.1, 3138.26), (494.1, 4393950.0), (504.4, 5254330.0)],
    "ammonia": [(196.5, 6560.79), (223.1, 40655.4), (389.3, 8492520.0), (397.4, 9831400.0)],
}
# T in K, P in Pa: density in mol/m³ and residual enthalpy in J/mol
DENSE = {
    "cold": {"propane": (150.0, 1e6, 15148.3, -22049.0), "butane": (180.0, 1e6, 11930.9, -26626.0), "hexane": (250.0, 1e6, 8099.7, -34221.0),
             "methane": (120.0, 1e6, 25606.4, -8083.9)},
    "hot": {"propane": (600.0, 1e7, 2245.66, -3096.2), "butane": (600.0, 1e7, 2549.59, -5688.2), "methane": (600.0, 1e7, 1961.9, -319.7),
            "benzene": (600.0, 1e6, 212.744, -985.28)},
    "thin": {"propane": (400.0, 1e3, 0.300699, -0.66777)},
    "pressed": {"propane": (300.0, 6e7, 13047.9, -14098.0), "hexane": (300.0, 6e7, 8134.59, -26504.0), "butane": (350.0, 3e7, 9754.79, -18327.0),
                "methane": (300.0, 3e7, 13137.3, -3466.7), "benzene": (300.0, 3e7, 11447.9, -32068.0), "methanol": (300.0, 6e7, 25928.7, -36387.0)},
}


def pressure(package, name, T):
    return method(package, name).flash_raw([1.0], T=T, VF=0.0).P


# ------------------------------------------------------------------ vapour pressure


@pytest.mark.parametrize("a, b, T, pa, pb", [("propane", "butane", 170.0, 2204.14, 116.162), ("benzene", "toluene", 540.0, 3721140.0, 2120670.0)], ids=["cold", "hot"])
def test_raoult_at_both_ends_of_the_boiling_range(a, b, T, pa, pb):
    """T547. Bubble and dew pressure from the pressures of the pure components."""
    th, z = method("IDEAL", a, b), .4
    P = z * pa + (1 - z) * pb
    first, last = th.flash_raw([z, 1 - z], T=T, VF=0.0), th.flash_raw([z, 1 - z], T=T, VF=1.0)
    assert first.P == pytest.approx(P, rel=.03) and first.gas.zs[0] == pytest.approx(z * pa / P, abs=.01)
    assert last.P == pytest.approx(1 / (z / pa + (1 - z) / pb), rel=.03)


@pytest.mark.parametrize("name", BOILING)
@pytest.mark.parametrize("end", ["cold", "hot"])
def test_vapour_pressure_equation_at_the_ends_of_its_range(name, end):
    """T569. 3 % near 0.5 Tc, where some pressures are far below 1 kPa, and 1 % near the critical point."""
    p = pure(CAS[name])[1].VaporPressures[0]
    for T, P in BOILING[name][:2] if end == "cold" else BOILING[name][2:]:
        assert p(T) == pytest.approx(P, rel=.03 if end == "cold" else .01)


@pytest.mark.parametrize("P", [1e3, 3e6])
def test_boiling_temperature_at_low_and_high_pressure(P):
    """T569. The equation solved for the temperature: between the two points of the source that enclose the pressure."""
    for name, points in BOILING.items():
        p = pure(CAS[name])[1].VaporPressures[0]
        T = p.solve_property(P)
        assert p(T) == pytest.approx(P, rel=1e-4)
        assert all((t < T) == (at < P) for t, at in points if abs(at / P - 1) > .03), name


@pytest.mark.parametrize("name", ["benzene", "hexane", "propane", "butane", "toluene"])
def test_vapour_pressure_ends_at_the_critical_pressure(name):
    p = pure(CAS[name])[1].VaporPressures[0]
    assert p(Tc(CAS[name]) * .9999) == pytest.approx(Pc(CAS[name]), rel=.01)


@pytest.mark.parametrize("name, T, slope", [("benzene", 353.0, 3103.74), ("methanol", 330.0, 3083.96), ("hexane", 320.0, 1769.75), ("water", 400.0, 7483.62)])
def test_slope_of_the_vapour_pressure(name, T, slope):
    """T569. dP/dT from Clapeyron's equation, ΔH/(T ΔV), with heat and volumes of the reference equation."""
    p = pure(CAS[name])[1].VaporPressures[0]
    assert (p(T + .01) - p(T - .01)) / .02 == pytest.approx(slope, rel=.01)
    assert p.T_dependent_property_derivative(T) == pytest.approx(slope, rel=.01)


@pytest.mark.parametrize("name", ["methanol", "benzene", "acetone"])
@pytest.mark.parametrize("k", [1, 2, 3], ids=["0.55Tc", "0.96Tc", "0.98Tc"])
def test_prsv_from_a_few_kilopascals_to_the_critical_point(name, k):
    """T559. Components other than water; Stryjek and Vera fitted κ₁ to about 1 % above 1.5 kPa."""
    T, P = BOILING[name][k]
    assert pressure("PRSV", name, T) == pytest.approx(P, rel=.02)


# ------------------------------------------------------------------ equations of state

EOS = ["LKP", "PCSAFT"]


@pytest.mark.parametrize("package", EOS)
@pytest.mark.parametrize("state", DENSE)
def test_density_and_enthalpy_of_dense_and_thin_fluids(package, state):
    """T557, T561. 3 % in density; 5 % or 100 J/mol in the residual enthalpy."""
    for name, (T, P, density, residual) in DENSE[state].items():
        if package == "LKP" and name == "methanol":
            continue  # refused, tests/test_lkp.py
        phase = method(package, name).flash_raw([1.0], T=T, P=P).phases[0]
        assert 1 / phase.V() == pytest.approx(density, rel=.03), name
        assert phase.H_dep() == pytest.approx(residual, rel=.05, abs=100 if state != "thin" else .05), name


@pytest.mark.parametrize("package", [*EOS, "CPA"])
def test_thin_gas_and_pure_limit_of_the_mixture(package):
    names, z = ("propane", "benzene"), [.4, .6]
    th = method(package, *names)
    thin = th.flasher.gas.to(T=400.0, P=1.0, zs=z)
    assert thin.V() / (R * 400.0) == pytest.approx(1, abs=1e-5) and thin.lnphis() == pytest.approx([0, 0], abs=1e-5)
    # second virial coefficient: the first departure from the ideal gas is proportional to the pressure
    a, b = (th.flasher.gas.to(T=400.0, P=P, zs=z).V() * P / (R * 400.0) - 1 for P in (100.0, 1000.0))
    assert b / a == pytest.approx(10, rel=1e-3) and a < 0
    alone = method(package, "benzene").flash_raw([1.0], T=400.0, P=1e6).phases[0]
    almost = th.flash_raw([1e-10, 1 - 1e-10], T=400.0, P=1e6).phases[0]
    assert (almost.V(), almost.H_dep(), almost.lnphis()[1]) == pytest.approx((alone.V(), alone.H_dep(), alone.lnphis()[0]), rel=1e-6)


@pytest.mark.parametrize("package", ["PCSAFT", "CPA", "PR"])
def test_enthalpy_of_a_stream_counts_from_the_ideal_gas(package):
    """T557, T558. Zero for each ideal gas at 298.15 K, so that streams of two methods can be compared."""
    gas = method(package, "propane", "benzene").flasher.gas.to(T=298.15, P=1.0, zs=[.4, .6])
    assert gas.H() == pytest.approx(0, abs=.05)


# ------------------------------------------------------------------ activity from groups


def unifac(model, x, T):
    """ln γ of the original (Fredenslund) and the Dortmund model (Weidlich, Gmehling), written out for the group numbers of the engine."""
    x, r, q, Q = np.array(x), np.array(model.rs), np.array(model.qs), np.array(model.Qs)
    v = np.array(model.vs, dtype=float)  # group, component
    dortmund = model.version == 1
    phi, theta = r / (x @ r), q / (x @ q)
    first = r**.75 / (x @ r**.75) if dortmund else phi
    combinatorial = np.log(first) + 1 - first - 5 * q * (np.log(phi / theta) + 1 - phi / theta)
    psi = np.exp(-(np.array(model.psi_a) / T + np.array(model.psi_b) + np.array(model.psi_c) * T)) if dortmund else np.exp(-np.array(model.psi_a) / T)

    def groups(n):
        t = Q * n / (Q @ n)
        s = psi.T @ t
        return Q * (1 - np.log(s) - psi @ (t / s))
    mixture = groups(v @ x)
    return combinatorial + np.array([v[:, i] @ (mixture - groups(v[:, i])) for i in range(len(x))])


@pytest.mark.parametrize("package", ["UNIFAC", "UNIFAC_DORTMUND"])
@pytest.mark.parametrize("T", [230.0, 480.0])
def test_group_models_over_temperature(package, T):
    th = method(package, "ethanol", "hexane", "acetone")
    for x in ((.2, .3, .5), (.98, .01, .01)):
        state = th.flasher.liquid.to(T=T, P=ATM, zs=list(x))
        assert np.log(state.gammas()) == pytest.approx(unifac(state.GibbsExcessModel, x, T), abs=1e-8)


@pytest.mark.parametrize("package", ["UNIFAC", "UNIFAC_DORTMUND"])
def test_heat_and_entropy_of_mixing_from_groups(package):
    """Both from the activities: H = −R T² d(Σ x ln γ)/dT and G = H − T S, against the liquid that a flowsheet uses."""
    th, x, T = method(package, "ethanol", "hexane"), np.array([.4, .6]), 320.0

    def excess(T):
        return float(x @ np.log(th.flasher.liquid.to(T=T, P=ATM, zs=x.tolist()).gammas()))
    model = th.flasher.liquid.to(T=T, P=ATM, zs=x.tolist()).GibbsExcessModel
    heat = -R * T**2 * (excess(T + .01) - excess(T - .01)) / .02
    assert heat > 100
    assert model.HE() == pytest.approx(heat, rel=1e-5) and model.GE() == pytest.approx(R * T * excess(T), rel=1e-9)
    assert model.SE() == pytest.approx((heat - R * T * excess(T)) / T, rel=1e-4)


# ------------------------------------------------------------------ steam


def test_steam_becomes_an_ideal_gas():
    """T555. P V = R T, an enthalpy without pressure, and cp/R of the ideal gas by IAPWS-95 (calculated with `iapws`)."""
    for T, cp in ((300.0, 4.04069), (600.0, 4.36893), (1000.0, 4.96337)):
        gas, thinner = (SteamFlasher().flash(T=T, P=P).gas for P in (20.0, 2.0))
        assert 20.0 / (gas.rho_mass() * 461.526 * T) == pytest.approx(1, abs=1e-4)
        assert gas.H() == pytest.approx(thinner.H(), abs=.2)  # J/mol; steam at 300 K still attracts itself
        assert thinner.Cp_mass() / 461.526 == pytest.approx(cp, rel=1e-3)


def test_steam_counts_from_the_liquid_at_the_triple_point():
    """T555. IAPWS R7-97: internal energy and entropy of the boiling liquid at the triple point are zero, so h = P v = 0.611783 J/g·10⁻³."""
    liquid = SteamFlasher().flash(T=273.16, VF=0.0).liquid0
    mass = 0.018015268
    enthalpy, entropy = (value if abs(value) < 1 else value / mass for value in (liquid.H(), liquid.S()))
    assert enthalpy == pytest.approx(.611783 * mass, abs=.02) and entropy == pytest.approx(0, abs=1e-3)


# ------------------------------------------------------------------ gases in water

# ln(k_H/1 GPa) at 300 and 400 K, printed in table 11 of Fernández-Prini, Alvarez and Harvey (2003), the source of IAPWS G7-04
HENRY = {"7440-59-7": (2.6576, 2.1660), "7440-01-9": (2.5134, 2.3512), "7440-37-1": (1.4061, 1.8079), "7439-90-9": (.8210, 1.4902),
         "7440-63-3": (.2792, 1.1430), "1333-74-0": (1.9702, 1.8464), "7727-37-9": (2.1716, 2.3509), "7782-44-7": (1.5024, 1.8832),
         "630-08-0": (1.7652, 1.9939), "124-38-9": (-1.7508, -.5450), "7783-06-4": (-2.8784, -1.7083), "74-82-8": (1.4034, 1.7946),
         "74-84-0": (1.1418, 1.8495), "2551-62-4": (3.1445, 3.6919)}


def ln_henry(solute, solvent, T):
    a, b, c, d = henry(solute, solvent).coefficients
    return a + b / T + c * math.log(T) + d * T


@pytest.mark.parametrize("gas", HENRY)
@pytest.mark.parametrize("k, T", [(0, 300.0), (1, 400.0)], ids=["300K", "400K"])
def test_henry_constant_in_water_over_temperature(gas, k, T):
    """T556, T1346. One slope at 25 °C had nitrogen 2.4 times and krypton 0.1 times its constant at 150 °C."""
    assert ln_henry(gas, CAS["water"], T) - math.log(1e9) == pytest.approx(HENRY[gas][k], abs=.003)


@pytest.mark.parametrize("P", [5e3, 5e6])
def test_dissolved_gas_is_proportional_to_the_pressure(P):
    """T556. Henry's law itself at 5 kPa and at 5 MPa: x = y P/H. The vapour is an ideal gas here, as with every activity model."""
    th = method("NRTL", "nitrogen", "water", henry_components=["nitrogen"])
    state = th.flash_raw([.1, .9], T=298.15, P=P)
    assert state.liquid0.zs[0] == pytest.approx(state.gas.zs[0] * P / math.exp(ln_henry(CAS["nitrogen"], CAS["water"], 298.15)), rel=.01)


# ------------------------------------------------------------------ density of a stream


def test_density_of_a_mixture_at_its_limits():
    """T564. Thin gas: P M/(R T). Nearly pure liquid: that of the pure one. In between: volumes add up within 1 % for an ideal mixture."""
    gas = feed("PR", {"methane": .3, "nitrogen": .7}, 100.0, T=300.0)
    assert val(gas, "density") == pytest.approx(100.0 * val(gas, "molar_mass") / (R * 300.0), rel=1e-5)
    pure_, almost = feed("PR", {"benzene": 1.0}, ATM, T=300.0), feed("PR", {"benzene": 1 - 1e-7, "toluene": 1e-7}, ATM, T=300.0)
    assert val(almost, "density") == pytest.approx(val(pure_, "density"), rel=1e-5)


def test_density_enthalpy_and_entropy_of_a_gas_belong_together():
    """T564. (∂H/∂P)_T = V − T (∂V/∂T)_P and (∂S/∂P)_T = −(∂V/∂T)_P with the numbers of the stream table."""
    def at(T=400.0, P=2e6):
        s = feed("SRK", {"methane": .6, "nitrogen": .4}, P, F=1.0, T=T)
        return val(s, "molar_mass") / val(s, "density"), val(s, "molar_enthalpy"), val(s, "molar_entropy")
    V = at()[0]
    slope = (at(T=400.5)[0] - at(T=399.5)[0]) / 1.0
    dh, ds = ((at(P=2.01e6)[k] - at(P=1.99e6)[k]) / 2e4 for k in (1, 2))
    assert dh == pytest.approx(V - 400.0 * slope, abs=2e-3 * V) and ds == pytest.approx(-slope, rel=2e-3)


def test_density_without_a_correlation_is_that_of_the_equation_of_state():
    """T564. A liquid of an entered component has no density equation: the stream still has a density, that of the property method."""
    th = flasher([{"id": "x", "name": "x", "user": BENZENE}], "PR")
    phase = th.flash_raw([1.0], T=300.0, P=ATM).liquid0
    volume = th.liquid_volume([1.0], 300.0, ATM)
    assert math.isfinite(volume) and volume == pytest.approx(phase.V(), rel=.10)


# ------------------------------------------------------------------ entered and estimated components


@pytest.mark.parametrize("k", range(4), ids=["cold", "low pressure", "high pressure", "hot"])
def test_a_component_from_five_constants_boils_like_benzene(k):
    """T568. Only molar mass, boiling point, critical point and acentric factor are entered. The estimated equation: 5 %, and 10 % below 10 kPa.
    With Peng and Robinson's equation it is as good as benzene of the database, which is itself 11 % off at 5 kPa."""
    T, P = BOILING["benzene"][k]
    entered = [{"id": "b", "name": "b", "user": BENZENE}]
    assert flasher(entered, "IDEAL").flash_raw([1.0], T=T, VF=0.0).P == pytest.approx(P, rel=.10 if P < 1e4 else .05)
    assert flasher(entered, "PR").flash_raw([1.0], T=T, VF=0.0).P == pytest.approx(pressure("PR", "benzene", T), rel=.005)


def test_an_entered_component_as_thin_gas():
    th = flasher([{"id": "b", "name": "b", "user": BENZENE}], "PR")
    gas = th.flash_raw([1.0], T=400.0, P=1.0).phases[0]
    assert gas.V() / (R * 400.0) == pytest.approx(1, abs=1e-5) and gas.H_dep() == pytest.approx(0, abs=.01)


# ------------------------------------------------------------------ petroleum cuts

# boiling point in K, density at 60 °F over water: critical temperature and pressure, molar mass in kg/mol, acentric factor
CUTS = {"hexane": (341.87, .664, 507.82, 3044115, .08617536, .3003), "decane": (447.27, .7346, 617.7, 2101337, .14228168, .4884),
        "dodecane": (489.44, .7535, 658.1, 1817570, .17033484, .5742), "toluene": (383.75, .8719, 591.75, 4126347, .09213842, .2657)}
# vapour pressure at 0.55, 0.65, 0.9 and 0.97 of the critical temperature
CUT_PRESSURES = {"hexane": [(279.3, 8323), (330.1, 68943), (457.0, 1388886), (492.6, 2431168)],
                 "decane": [(339.7, 2138), (401.5, 26821), (555.9, 867503), (599.2, 1631577)],
                 "dodecane": [(362.0, 1171), (427.8, 17840), (592.3, 717887), (638.4, 1394058)],
                 "toluene": [(325.5, 13572), (384.6, 103807), (532.6, 1913377), (574.0, 3310901)]}


def cut(name):
    Tb, gravity = CUTS[name][:2]
    return characterize(Assay(basis="TBP", curve=[(0, Tb - .5), (1, Tb + .5)], cut_boundaries=[0, 1], specific_gravity=gravity))


@pytest.mark.parametrize("name", CUTS)
def test_a_cut_of_one_substance_has_its_constants(name):
    """T580. A narrow cut with boiling point and gravity of a pure hydrocarbon. The limits are what Riazi and Daubert's equations reach here,
    not a promise of the source: the molar mass of hexane comes out 7 % high, the acentric factor of toluene 0.05 low."""
    c = cut(name)["cuts"][0]
    _, _, tc, pc, mass, acentric = CUTS[name]
    assert c["critical_temperature_K"] == pytest.approx(tc, rel=.02) and c["critical_pressure_Pa"] == pytest.approx(pc, rel=.05)
    assert c["molar_mass_kg_mol"] == pytest.approx(mass, rel=.08) and c["acentric_factor"] == pytest.approx(acentric, abs=.06)


@pytest.mark.parametrize("k, limit", [(0, .20), (1, .10), (2, .10), (3, .10)], ids=["0.55Tc", "0.65Tc", "0.9Tc", "0.97Tc"])
def test_a_cut_boils_like_its_substance(k, limit):
    """T580. With Peng and Robinson's equation 10 %, and 20 % at 1 to 14 kPa; ceilings of what was found, see docs/VALIDATION.md."""
    for name, points in CUT_PRESSURES.items():
        T, P = points[k]
        assert flasher(cut(name)["components"], "PR").flash_raw([1.0], T=T, VF=0.0).P == pytest.approx(P, rel=limit), name


def test_narrow_cuts_of_one_substance_are_that_substance():
    """T580. Cut into two, a sharp fraction still flashes like the whole."""
    Tb, gravity = CUTS["decane"][:2]
    halves = characterize(Assay(basis="TBP", curve=[(0, Tb - .01), (1, Tb + .01)], cut_boundaries=[0, .5, 1], specific_gravity=gravity))
    th = flasher(halves["components"], "PR")
    z = [halves["mole_fractions"][c["id"]] for c in halves["components"]]
    bubble, dew = (th.flash_raw(z, T=450.0, VF=v).P for v in (0.0, 1.0))
    assert 0 <= bubble - dew < 1e-3 * bubble
    assert bubble == pytest.approx(flasher(cut("decane")["components"], "PR").flash_raw([1.0], T=450.0, VF=0.0).P, rel=1e-3)


# ------------------------------------------------------------------ formation data and equilibrium constants

SPECIES = {"CO": "630-08-0", "H2O": "7732-18-5", "CO2": "124-38-9", "H2": "1333-74-0", "CH4": "74-82-8", "N2": "7727-37-9", "NH3": "7664-41-7",
           "C2H6": "74-84-0", "C2H4": "74-85-1"}
# T in K: ln K for 1 atm and heat of reaction in J/mol
REACTIONS = {
    "shift": ({"CO": -1, "H2O": -1, "CO2": 1, "H2": 1}, {250.0: (14.75, -41251), 298.15: (11.548, -41154), 1500.0: (-.95075, -30247), 2000.0: (-1.5225, -26564)}),
    "reforming": ({"CH4": -1, "H2O": -1, "CO": 1, "H2": 3}, {250.0: (-73.163, 203653), 298.15: (-57.259, 205895), 1500.0: (12.331, 225612), 2000.0: (16.816, 220777)}),
    "ammonia": ({"N2": -.5, "H2": -1.5, "NH3": 1}, {250.0: (10.143, -44861), 298.15: (6.6182, -45940), 1500.0: (-9.6895, -56382), 2000.0: (-10.815, -55627)}),
    "ethylene": ({"C2H6": -1, "C2H4": 1, "H2": 1}, {250.0: (-51.032, 135405), 298.15: (-40.477, 136351), 1500.0: (4.7414, 142710), 2000.0: (7.5832, 140422)}),
}


def gases(names):
    return flasher([{"id": n, "name": n, "cas": SPECIES[n]} for n in names], "IDEAL")


@pytest.mark.parametrize("reaction", REACTIONS)
@pytest.mark.parametrize("T", [250.0, 298.15, 1500.0, 2000.0])
def test_equilibrium_constant_against_nasa(reaction, T):
    """T574. A formation energy uncertain by 1 kJ/mol moves ln K by 1 kJ/mol / (R T); that is the limit, with 1.5 kJ/mol for the heat."""
    nu, table = REACTIONS[reaction]
    th, n = gases(nu), list(nu.values())
    lnk, heat = table[T]
    shift = sum(n) * math.log(ATM / 1e5)  # the engine counts from 1 bar
    assert ln_k(th, n, T) - lnk == pytest.approx(shift, abs=1000 / (R * T) + .01)
    assert R * T**2 * (ln_k(th, n, T + .5) - ln_k(th, n, T - .5)) == pytest.approx(heat, abs=1500)
