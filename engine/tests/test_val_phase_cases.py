"""Flashes, two liquids, solids, brines and membranes in cases that no other test covers (T630 to T650).

`LETDOWN` and `BOILING_TOGETHER` come from the reference equations of the pure fluids in CoolProp 8.1.0, which the engine does not use.
The second takes hexane or toluene and water as wholly immiscible: each boils over its own liquid, so P = P_water(T) + P_oil(T).
"""

import math

import numpy as np
import pytest

pytest.importorskip("thermo")

from scipy.optimize import brentq
from test_calc_methane_hydrate import values as hydrate
from test_electrolyte_nrtl import _run as brine
from test_electrolytes import ask as electrolyte
from test_electrolytes import value
from test_gas_hydrate import model as hydrate_model
from test_membranes import BIOGAS, gas, solved
from test_multiphase import LIQUID_PORTS, separation
from test_separation import BED
from test_separation import document as gas_stream
from test_separation import run as separate
from test_solid_flash import BENZENE, NAPHTHALENE, fluid_of
from test_solid_liquid import BASE, DOC
from test_ternary import ACM, ATM, WAM, lines, ok, points, run
from test_ternary import thermo as ternary
from test_unit_models import simulate
from test_units_t09 import one_unit, q, st
from test_val_equations import CAS, method
from test_val_phases import _boil_two_liquids, components

from opd_engine.calc.solid_flash import flash as with_solids
from opd_engine.calc.solid_flash import freezing_point
from opd_engine.solid_liquid import solid_liquid

R = 8.31446261815324
CAS.update(ammonia="7664-41-7")


# ------------------------------------------------------------------ one liquid and a vapour


@pytest.mark.parametrize("package, names, P", [("SRK", ("propane", "pentane"), 5e5), ("NRTL", ("ethanol", "water"), ATM)])
def test_a_given_vapour_share_over_temperature(package, names, P):
    """T630. More vapour at one pressure means hotter; at one share, hotter means a higher pressure, and that pressure gives the temperature back."""
    th = method(package, *names)
    T = [th.flash_raw([.4, .6], P=P, VF=v).T for v in (0.0, .25, .5, .75, 1.0)]
    assert all(b > a for a, b in zip(T, T[1:]))
    pressures = [th.flash_raw([.4, .6], T=T[2] + d, VF=.5).P for d in (-10, 0, 10)]
    assert pressures == sorted(pressures) and pressures[1] == pytest.approx(P, rel=1e-5)
    assert th.flash_raw([.4, .6], P=pressures[2], VF=.5).T == pytest.approx(T[2] + 10, abs=1e-3)


# feed temperature of the boiling liquid, outlet pressure: outlet temperature and vapour share
LETDOWN = [("propane", 280.0, 2e5, 247.70, .1934), ("propane", 300.0, 2e5, 247.70, .3232), ("propane", 320.0, 2e5, 247.70, .4635),
           ("ammonia", 300.0, 2e5, 254.31, .1604), ("butane", 300.0, 5e4, 255.41, .2606)]


def valve(package, names, z, T, P, outlet):
    r = simulate(one_unit({"id": "U", "type": "valve", "specs": {"pressure": q(outlet, "Pa")}},
                          [{"id": n, "name": n, "cas": CAS[n]} for n in names], {"in": st(T, P, 1, dict(zip(names, z)))}, ["out"], package))
    assert r["converged"], r["issues"]
    s = r["document"]["results"]["streams"]["OUT0"]
    return s["temperature"]["value"], s["vapor_fraction"]["value"]


@pytest.mark.parametrize("name, T, P, Tout, share", LETDOWN)
def test_letdown_of_a_refrigerant(name, T, P, Tout, share):
    """T631. The valve of a refrigeration cycle, 0.5 K and 0.01 or 3 % in the vapour share: the heat capacity of a hot liquid is the weak side of
    a cubic equation. The feed is just below its boiling point."""
    feed = method("PRSV", name).flash_raw([1.0], T=T, VF=0.0).P * 1.001
    assert valve("PRSV", [name], [1.0], T, feed, P) == (pytest.approx(Tout, abs=.5), pytest.approx(share, abs=max(.01, .03 * share)))


def test_letdown_makes_vapour_only_past_the_bubble_point():
    """T631. A subcooled liquid stays liquid and hardly changes its temperature until the pressure is that of its first bubble."""
    th, z = method("SRK", "propane", "butane"), [.5, .5]
    T = 290.0
    bubble = th.flash_raw(z, T=T, VF=0.0).P
    T1, above = valve("SRK", ("propane", "butane"), z, T, 5e6, 1.05 * bubble)
    T2, below = valve("SRK", ("propane", "butane"), z, T, 5e6, .90 * bubble)
    assert above == 0 and abs(T1 - T) < 2
    assert 0 < below < .1 and T2 < T1


@pytest.mark.parametrize("package, names", [("PR", ("propane", "butane")), ("NRTL", ("ethanol", "water")), ("IDEAL", ("benzene", "toluene"))])
def test_slopes_of_bubble_and_dew_line_are_reciprocal(package, names):
    """T632, T633. (dT/dP) along the line at a given pressure times (dP/dT) at a given temperature is one; both lines rise."""
    th, z, P = method(package, *names), [.4, .6], 5e5
    for share in (0.0, 1.0):
        T, h = th.flash_raw(z, P=P, VF=share).T, .05
        dT = (th.flash_raw(z, P=P * 1.001, VF=share).T - th.flash_raw(z, P=P * .999, VF=share).T) / (.002 * P)
        dP = (th.flash_raw(z, T=T + h, VF=share).P - th.flash_raw(z, T=T - h, VF=share).P) / (2 * h)
        assert dT > 0 and dT * dP == pytest.approx(1, abs=2e-3)


def test_no_bubble_pressure_above_the_critical_temperature():
    """T633. A drum that shall boil propane and butane at 450 K gets an error and no number."""
    r = simulate(one_unit({"id": "U", "type": "flash", "specs": {"temperature": q(450.0, "K"), "vapor_fraction": q(.5, "1")}}, components(["propane", "butane"]),
                          {"in": st(300, 2e6, 1, {"propane": .5, "butane": .5})}, ["vapor", "liquid"], "PR"))
    assert not r["converged"] and [i for i in r["issues"] if i["severity"] == "error"]


# ------------------------------------------------------------------ two liquids

# temperature at which water and an insoluble oil boil together, and the water in that vapour
BOILING_TOGETHER = {"hexane": {5e4: (315.93, .171), 101325.0: (334.55, .210), 3e5: (368.06, .2811)},
                    "toluene": {5e4: (339.35, .5283), 101325.0: (357.46, .5558), 3e5: (389.97, .5983)}}


@pytest.mark.parametrize("oil", BOILING_TOGETHER)
@pytest.mark.parametrize("P", [5e4, 101325.0, 3e5])
def test_water_and_oil_boil_together(oil, P):
    """T634. Steam distillation: 1 K and 0.02 in the vapour, although UNIFAC lets a little of each dissolve in the other."""
    T, water = BOILING_TOGETHER[oil][P]
    state = _boil_two_liquids(method("UNIFAC", oil, "water"), [.4, .6], P)
    assert state.T == pytest.approx(T, abs=1.0) and state.gas.zs[1] == pytest.approx(water, abs=.02)


COMPOSITION = {"butanol": .25, "water": .70, "ethanol": .05}


def outlets(unit, package="UNIFAC", composition=COMPOSITION, T=361.0, P=86250.0, **specs):
    doc = separation(unit, package, composition, temperature=T, pressure=P)
    if specs:
        doc["units"][1]["specs"] = {"pressure": q(P, "Pa"), **specs}
    r = simulate(doc)
    assert r["converged"], r["issues"]
    results = r["document"]["results"]
    ports = LIQUID_PORTS if unit == "decanter" else ["vapor", *LIQUID_PORTS]
    return {p: results["streams"][p] for p in ports}, {k: v["value"] for k, v in results["units"]["D"].items()}


def flows(streams):
    return [s["molar_flow"]["value"] for s in streams.values()]


@pytest.mark.parametrize("unit, T, P", [("three_phase_flash", 361.0, 86250.0), ("decanter", 300.0, 2e5)])
def test_phases_of_the_unit_are_in_equilibrium_and_add_up(unit, T, P):
    """T634, T635. Equal activities in both liquids, and with the vapour equal fugacities; nothing is lost."""
    streams, _ = outlets(unit, T=T, P=P)
    ids = list(COMPOSITION)
    th = method("UNIFAC", *ids)
    x = [np.array([s["mole_fractions"].get(c, 0) for c in ids]) for s in streams.values()]
    n = flows(streams)
    assert min(n) > .01 and sum(f * a for f, a in zip(n, x)) == pytest.approx([COMPOSITION[c] for c in ids], abs=1e-7)
    liquid = [a * np.exp(th.flasher.liquid.to(T=T, P=P, zs=a.tolist()).lnphis()) for a in x[-2:]]
    assert liquid[0] == pytest.approx(liquid[1], rel=1e-4)
    if len(x) == 3:
        assert x[0] * np.exp(th.flasher.gas.to(T=T, P=P, zs=x[0].tolist()).lnphis()) == pytest.approx(liquid[0], rel=1e-4)


def test_the_duty_gives_the_temperature_back():
    """T634. The same split when the heat is given in place of the temperature."""
    _, values = outlets("three_phase_flash")
    heated, more = outlets("three_phase_flash", duty=q(values["duty"] + 500.0, "W"))
    back, _ = outlets("three_phase_flash", temperature=q(more["temperature"], "K"))
    assert more["temperature"] > 361.0 and flows(back) == pytest.approx(flows(heated), abs=2e-4)


def test_a_decanter_without_a_temperature_takes_that_of_the_feed():
    """T635. Given by the loss of pressure alone it splits like one with temperature and pressure."""
    doc = separation("decanter", "UNIFAC", COMPOSITION, temperature=300.0, pressure=3e5)
    doc["units"][1]["specs"] = {"pressure_drop": q(1e5, "Pa")}
    r = simulate(doc)
    assert r["converged"], r["issues"]
    streams = {p: r["document"]["results"]["streams"][p] for p in LIQUID_PORTS}
    given, _ = outlets("decanter", T=300.0, P=2e5)
    assert flows(streams) == pytest.approx(flows(given), abs=1e-6)
    assert [s["temperature"]["value"] for s in streams.values()] == [300.0] * 2 and streams["heavy_liquid"]["pressure"]["value"] == 2e5


def test_phases_vanish_one_after_the_other():
    """T634. From cold to hot: two liquids, three phases, vapour with one liquid, vapour alone; each amount changes without a jump."""
    seen = []
    for T in np.arange(355.0, 375.0, .5):
        streams, _ = outlets("three_phase_flash", T=float(T))
        kinds = "".join(k for k, f in zip("VOW", flows(streams)) if f > 1e-9)
        if not seen or seen[-1] != kinds:
            seen.append(kinds)
    assert seen[0] == "OW" and "VOW" in seen and seen[-1] == "V"
    assert seen.index("VOW") == 1 and len(seen) == 4


def test_ethanol_closes_the_gap_of_a_decanter():
    """T635. The two liquids come closer and one of them vanishes at the edge of the gap, with all that was fed in the other."""
    distance, last = [], None
    for ethanol in (0.0, .04, .08, .12, .16, .25):
        z = {"butanol": .2, "water": .8 - ethanol, "ethanol": ethanol}
        streams, _ = outlets("decanter", composition=z, T=300.0, P=1e5)
        n = flows(streams)
        if min(n) > 1e-9:
            distance.append(streams["light_liquid"]["mole_fractions"]["butanol"] - streams["heavy_liquid"]["mole_fractions"]["butanol"])
            assert last is None or last > 1
        last = sum(f > 1e-9 for f in n)
        if last == 1:
            assert sum(n) == pytest.approx(1, abs=1e-9)
    assert last == 1 and len(distance) >= 2 and distance == sorted(distance, reverse=True)


def test_decanter_over_temperature_and_pressure():
    """T635. Two liquids know no pressure. With the temperature the solubilities move, and the tie line stays that of a separate flash."""
    z = {"butanol": .25, "water": .75}
    low, high = (outlets("decanter", composition=z, T=310.0, P=P)[0] for P in (1e5, 1e6))
    assert flows(low) == pytest.approx(flows(high), rel=1e-3)
    seen = []
    for T in (290.0, 320.0, 350.0):
        streams, _ = outlets("decanter", composition=z, T=T, P=3e5)
        res = method("UNIFAC", "butanol", "water").multiphase_flash([.25, .75], T, 3e5)
        expected = sorted(p.zs[0] for p in (res.liquid0, res.liquid1))
        found = sorted(s["mole_fractions"]["butanol"] for s in streams.values())
        assert found == pytest.approx(expected, abs=1e-6)
        seen.append(found[0])
    assert max(seen) - min(seen) > 1e-3


# ------------------------------------------------------------------ diagrams


def test_ternary_gap_over_temperature_against_an_own_solution():
    """T640. Tie lines at two temperatures solved here from equal activities; the balance along the tie line gives the shares of a flash."""
    from scipy.optimize import least_squares

    for T in (298.15, 330.0):
        a, b = lines(ok(run("UNIFAC", WAM, "ternary_lle", temperature=T, pressure=5 * ATM)), WAM)
        model = ternary("UNIFAC", *WAM).flasher.liquid.GibbsExcessModel
        k = len(a) // 3

        def unequal(v):
            x, y = np.array([v[0], a[k][1], 1 - v[0] - a[k][1]]), np.array([v[1], v[2], 1 - v[1] - v[2]])
            return np.log(x * model.to_T_xs(T, x.tolist()).gammas()) - np.log(y * model.to_T_xs(T, y.tolist()).gammas())
        found = least_squares(unequal, [a[k][0] * .97, b[k][0] * .99, b[k][1] * .9], bounds=(1e-9, 1), xtol=1e-14, ftol=1e-14, gtol=1e-14).x
        assert found == pytest.approx([a[k][0], b[k][0], b[k][1]], abs=1e-5)
        for share in (.2, .7):
            z = share * a[k] + (1 - share) * b[k]
            res = ternary("UNIFAC", *WAM).multiphase_flash(z.tolist(), T, 5 * ATM)
            assert min(abs(np.array(res.betas) - share)) < 1e-3


@pytest.mark.parametrize("P", [3e4, 3e5])
def test_residue_map_at_other_pressures(P):
    """T641. Every fixed point is a boiling point of the same liquid: vapour and liquid alike; pure components boil at their own temperature."""
    p = points(ok(run("NRTL", ACM, "residue_curves", pressure=P)), ACM)
    th = ternary("NRTL", *ACM)
    assert {(n,) for n in ACM} <= set(p)
    for key, v in p.items():
        x = [v["composition"][n]["value"] for n in ACM]
        state = th.flash_raw(x, P=P, VF=0.0)
        assert state.T == pytest.approx(v["temperature"]["value"], abs=.05), key
        assert state.gas.zs == pytest.approx(x, abs=2e-3), key


def test_residue_curve_through_a_given_point():
    """T641. A curve asked for at a point passes through it, and ends at the hottest and the coldest corner of its region."""
    names = ("benzene", "toluene", "xylene")
    start = [.2, .5, .3]
    c = ok(run("IDEAL", names, "residue_curves", pressure=ATM, starts=[start]))["curves"][0]["columns"]
    x = np.array([c[f"x_{n}"]["values"] for n in names]).T
    assert min(np.abs(x - start).max(axis=1)) < 1e-6
    ends = sorted((x[0], x[-1]), key=lambda v: v[0])
    assert ends[0][2] > .9 and ends[1][0] > .9


# ------------------------------------------------------------------ solids


def liquidus(x, tm, h):
    return 1 / (1 / tm - R / h * math.log(x))


@pytest.mark.parametrize("a, b", [((353.43, 19010.0), (342.1, 18570.0)), ((278.68, 9866.0), (353.43, 19010.0)), ((400.0, 12000.0), (250.0, 5000.0))])
def test_eutectic_of_other_pairs(a, b):
    """T642. Melting points and heats entered by hand, 250 K apart to nearly equal; the point where both liquidus lines cross."""
    r = solid_liquid(DOC, {**BASE, "type": "eutectic", "t_min": 150, "points": 5, "activity": "ideal",
                           "fusion": {"a": dict(zip(("tm", "hfus"), a)), "b": dict(zip(("tm", "hfus"), b))}})
    assert r["ok"], r
    x = brentq(lambda x: liquidus(x, *a) - liquidus(1 - x, *b), 1e-6, 1 - 1e-6)
    eutectic = r["eutectic"]
    assert eutectic["temperature"] == pytest.approx(liquidus(x, *a), abs=1e-4)
    assert eutectic["temperature"] < min(a[0], b[0])


def test_solids_come_and_go_with_the_amounts_of_the_lever_rule():
    """T642, T643. Naphthalene and benzene cooled: liquid alone, one solid beside a liquid on the liquidus, both solids below the eutectic."""
    fluid, z = fluid_of([NAPHTHALENE, BENZENE], "IDEAL"), [.6, .4]
    start = freezing_point(fluid, z, 0, ATM, 260.0)
    assert not with_solids(fluid, z, [0, 1], start + .01, ATM).solids
    last = 0.0
    for T in np.linspace(start - .01, 280.0, 6):
        state = with_solids(fluid, z, [0, 1], float(T), ATM)
        (liquid,) = state.liquids
        x, solid = liquid.xs, state.solids[0]
        # everything that froze is naphthalene: benzene stays in the liquid
        assert list(state.solids) == [0] and liquid.amount * x[1] == pytest.approx(z[1], abs=1e-9)
        assert solid + liquid.amount == pytest.approx(1, abs=1e-9) and solid == pytest.approx((z[0] - x[0]) / (1 - x[0]), abs=1e-7)
        assert solid > last
        last = solid
    frozen = with_solids(fluid, z, [0, 1], 250.0, ATM)
    assert not frozen.liquids and len(frozen.solids) == 2


def test_solubility_in_a_solvent_mixture_and_of_nothing():
    """T643. Ideal solubility does not know the solvent; without solvent the solid melts at its own melting point; far below it dissolves little."""
    request = {**BASE, "type": "solubility", "t_min": 200, "t_max": 400, "points": 5, "activity": "ideal"}
    x = solid_liquid(DOC, request)["columns"]["x"]["values"]
    T = np.linspace(200, 400, 5)
    assert x == pytest.approx([math.exp(-12000 / R * (1 / t - 1 / 400)) for t in T], rel=1e-9)
    assert x[-1] == 1 and x[0] < .03
    # the other way round: the temperature that dissolves this share
    for t, share in zip(T[:-1], x):
        back = solid_liquid(DOC, {**BASE, "type": "saturation", "activity": "ideal", "t_min": 150, "mole_fractions": [share, 1 - share]})
        assert back["temperature"] == pytest.approx(t, abs=1e-6)


# ------------------------------------------------------------------ brines


def test_ph_of_strong_acid_and_base():
    """T644. Ten millimolal acid and base at 25 °C against the limiting law with Davies' term, and a neutral mixture of both."""
    def ph(*substances):
        return value(electrolyte("activity", *substances), "ph")
    gamma = 10 ** (-.509 * (.1 / 1.1 - .3 * .01))
    assert ph(("HCl", .01)) == pytest.approx(-math.log10(.01 * gamma), abs=.02)
    assert ph(("NaOH", .01)) == pytest.approx(14.0 + math.log10(.01 * gamma), abs=.02)
    assert ph(("HCl", .01), ("NaOH", .01)) == pytest.approx(7.0, abs=.05)


def test_a_salt_that_dissolved_does_not_come_back_until_it_is_saturated():
    """T646. Sodium chloride of 6 mol/kg: nothing precipitates at 25 °C, 7 mol/kg leaves its surplus and the solution at the solubility."""
    def solid(m):
        column = electrolyte("temperature", ("NaCl", m), T=298.15, end_temperature=299.15)["columns"].get("solid_0")
        return column["values"][0] if column else 0.0
    assert solid(6.0) == 0
    first, second = solid(6.5), solid(7.5)
    assert first > .2 and second - first == pytest.approx(1.0, abs=1e-6)


@pytest.mark.parametrize("m, gamma", [(1, .604), (4, .577)])
def test_electrolyte_nrtl_of_potassium_chloride(m, gamma):
    """T647. Robinson and Stokes (1959), appendix 8.10; 4 % as for sodium chloride."""
    assert brine(("KCl", m))["mean_activity_coefficients"]["KCl"]["molality"] == pytest.approx(gamma, rel=.04)


def test_electrolyte_nrtl_with_parameters_of_another_temperature():
    """T647. The fitted parameters hold at 25 °C; given for 60 °C, water keeps Gibbs and Duhem's relation with the salt."""
    def state(m):
        r = brine(("NaCl", m), temperature=333.15, tau={"NaCl": [8.9, -4.5]})
        return math.log(r["water_activity"]), math.log(r["mean_activity_coefficients"]["NaCl"]["molality"] * m)
    water, h = 1 / .01801528, 1e-3
    for m in (.5, 2.0, 5.0):
        (w1, s1), (w0, s0) = state(m + h), state(m - h)
        assert water * (w1 - w0) + 2 * m * (s1 - s0) == pytest.approx(0, abs=1e-6)


def test_hydrate_line_between_the_points_against_the_cage_model():
    """T648. The interpolated line of measured methane points and van der Waals and Platteeuw's model of `gas_hydrate`, 10 % in pressure."""
    for T in (275.0, 280.0, 286.0):
        assert hydrate(temperature=T)["hydrate_pressure"] == pytest.approx(hydrate_model(methane=1.0).pressure(T), rel=.10)


# ------------------------------------------------------------------ membranes and beds


def test_membrane_over_pressure_and_temperature():
    """T649. The flux is Q (x P − y p): twice both pressures needs half the area for the same cut, whatever the pattern of flow.
    The permeances are given, so the temperature of the feed changes neither area nor composition."""
    for flow in ("counter", "cross", "mixed"):
        def area(P=4e6, p=2e5, T=310.0):
            values, states, _ = solved(gas(cut=.3, flow=flow, feed=st(T, P, 100, {"co2": .4, "ch4": .6}), comps=BIOGAS, permeances={"co2": 3e-8, "ch4": 1e-9}, permeate=p))
            return values["membrane_area"], states["permeate"]["mole_fractions"]["co2"]
        one = area()
        assert area(8e6, 4e5) == (pytest.approx(one[0] / 2, rel=1e-6), pytest.approx(one[1], rel=1e-6))
        assert area(T=350.0) == pytest.approx(one, rel=1e-6)
        assert area(p=1e5)[1] > one[1]  # a deeper vacuum separates better


def test_breakthrough_over_pressure():
    """T650. At twice the pressure and the same molar flow the bed holds more, by Langmuir's isotherm, and lasts as much longer."""
    def bed(P):
        r = separate(gas_stream({"voc": .005, "n2": .995}, flow=20.0, P=P), **BED)
        return r["values"]["loading"]["value"], r["values"]["stoichiometric_time"]["value"], r["values"]["breakthrough_time"]["value"]
    (low, t1, b1), (high, t2, b2) = bed(1.2e5), bed(2.4e5)
    assert (low, high) == pytest.approx((4 * 600 / 1100, 4 * 1200 / 1700))
    assert t2 / t1 == pytest.approx(high / low, rel=.01) and b2 > b1
