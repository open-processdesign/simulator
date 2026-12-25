"""Gas, two liquids and pure solids together against measurements and a linear program (T358, T665)."""

import math
import random

import numpy as np
import pytest
from scipy.optimize import linprog

from opd_engine.adapters.phase_split import equilibrium
from opd_engine.calc import run
from opd_engine.calc.solid_flash import Fluid, flash, freezing_point, heated
from opd_engine.calc.solved import thermo_of
from test_solid_flash import BENZENE, CO2, FROST, METHANE, NAPHTHALENE, NITROGEN, document, fluid_of

LAURIC, ETHANE = ("l", "Lauric acid", "143-07-7"), ("e", "Ethane", "74-84-0")
WATER, HEXANE, ETHANOL = ("w", "Water", "7732-18-5"), ("h", "Hexane", "110-54-3"), ("a", "Ethanol", "64-17-5")
CYCLOHEXANE, METHANOL, EICOSANE = ("y", "Cyclohexane", "110-82-7"), ("o", "Methanol", "67-56-1"), ("x", "Eicosane", "112-95-8")


def names(state):
    return ("V" if state.gas else "") + "L" * len(state.liquids) + "S" * len(state.solids)


# ---- lauric acid and carbon dioxide: Veronico-Sánchez et al., J. Chem. Eng. Data 61 (2016) 3448 (NIST ThermoML)

# kPa and K at which the acid freezes beside liquid and gas; every fourth of the 22 visual points, and the last
LINE = [(720, 315.43), (2480, 310.84), (3460, 307.58), (4530, 304.14), (5190, 301.55), (5830, 298.47), (5950, 297.33)]


@pytest.fixture(scope="module")
def acid():
    return fluid_of([CO2, LAURIC], "PSRK")


@pytest.mark.parametrize("P,T", LINE)
def test_acid_that_freezes_from_a_liquid_under_carbon_dioxide(acid, P, T):
    """PSRK, nothing fitted: within 1 K up to 5.5 MPa. Known difference: 1.7 to 2.6 K too high beyond, because the second liquid, which
    ends this line, appears 1.8 K higher than measured. A gas is there on both sides of the line."""
    found = freezing_point(acid, [0.95, 0.05], 1, P * 1e3, 285.0)
    assert found == pytest.approx(T, abs=1.0 if P < 5500 else 3.0)
    assert names(flash(acid, [0.95, 0.05], [1], found + 0.02, P * 1e3)) == "VL" and names(flash(acid, [0.95, 0.05], [1], found - 0.02, P * 1e3)) == "VS"


def test_four_phases_meet_at_one_temperature(acid):
    """Solid, two liquids and gas: measured at 296.6 K. With two components the point is where the line of solid, liquid and gas
    meets the second liquid. PSRK puts it at 298.4 K and 6.5 MPa."""
    def kinds(P):
        T = freezing_point(acid, [0.9, 0.1], 1, P, 285.0)
        return T, names(flash(acid, [0.9, 0.1], [1], T + 0.01, P))

    low, high = 6.0e6, 7.0e6
    assert kinds(low)[1] == "VL" and kinds(high)[1] == "LL"
    while high - low > 100:
        middle = (low + high) / 2
        low, high = (middle, high) if kinds(middle)[1] == "VL" else (low, middle)
    assert kinds(low)[0] == pytest.approx(kinds(high)[0], abs=1e-3)
    assert kinds(low)[0] == pytest.approx(296.6, abs=2.0)


# ---- dry ice in liquefied gas: Shen et al., J. Chem. Eng. Data 57 (2012) 2296 (NIST ThermoML): third component, share of methane
# in the solvent, K, kPa, mole fraction of CO2 in the liquid that has gas and dry ice beside it

LIQUEFIED = [(None, 1.0, 124.0, 241, 0.000823), (None, 1.0, 139.4, 617, 0.003678), (None, 1.0, 150.4, 1055, 0.008225), (None, 1.0, 169.9, 2315, 0.02896),
             (NITROGEN, 0.9, 139.4, 1146, 0.003768), (NITROGEN, 0.9, 169.9, 3150, 0.02521), (ETHANE, 0.9, 139.4, 548, 0.003946), (ETHANE, 0.9, 169.9, 2006, 0.03311)]


def saturated(third, share, T, P, interaction=None):
    """Pressure (kPa) at which the last gas goes, and the CO2 in the liquid there."""
    comps = [METHANE, CO2, *([third] if third else [])]
    doc = {"components": [{"id": i, "name": n, "cas": c} for i, n, c in comps], "thermo": {"package": "PR"}}
    if interaction:
        doc["thermo"]["binary_parameters"] = [{"i": "m", "j": "c", "name": "kij", "value": interaction, "source": "user"}]
    fluid, n = Fluid(thermo_of(doc)), [share, 0.3, *([1 - share] if third else [])]
    low, high = 0.8e3 * P, 1.2e3 * P
    for _ in range(16):
        middle = (low + high) / 2
        low, high = (middle, high) if flash(fluid, n, [1], T, middle).gas else (low, middle)
    state = flash(fluid, n, [1], T, high)
    assert names(state) == "LS"
    return high / 1e3, state.liquids[0].xs[1]


@pytest.mark.parametrize("third,share,T,P,x", LIQUEFIED)
def test_dry_ice_beside_liquefied_gas(third, share, T, P, x):
    """The pressure agrees within 5 %. Known difference: 20 to 60 % too much CO2 dissolves, with the k_ij of the data base (0.0978)."""
    pressure, found = saturated(third, share, T, P)
    assert pressure == pytest.approx(P, rel=0.05)
    assert 1.15 < found / x < 1.62


def test_the_difference_comes_from_the_binary_parameter():
    """With k_ij = 0.12 between methane and CO2 the solubilities fit within 12 %, and the frost points of the gas do not move."""
    for third, share, T, P, x in LIQUEFIED[:4]:
        assert saturated(third, share, T, P, 0.12)[1] == pytest.approx(x, rel=0.13)
    points = FROST[::4]
    for k in (0.0978, 0.12):
        doc = {"components": [{"id": i, "name": n, "cas": c} for i, n, c in (METHANE, CO2)], "thermo": {"package": "PR", "binary_parameters": [{"i": "m", "j": "c", "name": "kij", "value": k, "source": "user"}]}}
        assert all(abs(freezing_point(Fluid(thermo_of(doc)), [1 - y, y], 1, P * 1e3, 154.0) - T) < 1.25 for y, P, T in points)


# ---- the search for the phases


def lowest_energy(fluid, n, solids, T, P):
    """Another way to the same state: the lowest Gibbs energy (over RT) of any mixture of gas, liquid and solids whose compositions
    lie on a grid, by linear programming. The grid leaves out compositions, so it cannot fall below the true value."""
    if len(n) == 2:
        tiny = np.geomspace(1e-7, 1e-2, 40)
        points = [[x, 1 - x] for x in np.concatenate([tiny, np.linspace(0.011, 0.989, 400), 1 - tiny])]
    else:
        inner, tiny = np.linspace(0.02, 0.96, 40), np.geomspace(1e-7, 0.05, 45)
        points = [[a, b, 1 - a - b] for a in inner for b in inner if 1 - a - b > 1e-3]
        points += [list(np.roll([1 - a - b, a, b], k)) for k in range(3) for a in tiny for b in tiny]
        points += [list(np.roll([a, x, 1 - a - x], k)) for k in range(3) for a in tiny[::6] for x in inner]
    columns, energies = [], []
    for model in (fluid.th.flasher.gas, fluid.th.flasher.liquids[0]):
        for x in points:
            columns.append(x)
            energies.append(float(np.dot(x, np.log(x) + np.array(model.to(T=T, P=P, zs=[float(v) for v in x]).lnphis()))))
    for i in solids:
        if T < fluid.melts_at(i):
            columns.append([float(k == i) for k in range(len(n))])
            energies.append(math.log(fluid.solid(i, T, P)[0] / P))
    return linprog(energies, A_eq=np.array(columns).T, b_eq=n, method="highs").fun


def energy(fluid, state):
    return sum(p.amount * float(np.dot(p.xs, np.log(p.xs) + np.array(p.phase.lnphis()))) for p in state.fluids) + sum(
        s * math.log(fluid.solid(i, state.T, state.P)[0] / state.P) for i, s in state.solids.items())


@pytest.mark.parametrize("components,package,n,solids,T,P,phases", [
    ([CO2, LAURIC], "PSRK", [0.7, 0.3], [1], 290, 4e6, "VS"), ([CO2, LAURIC], "PSRK", [0.7, 0.3], [1], 297, 6.8e6, "LS"), ([CO2, LAURIC], "PSRK", [0.7, 0.3], [1], 303, 7.5e6, "LL"),
    ([WATER, BENZENE, NAPHTHALENE], "UNIFAC", [0.4, 0.4, 0.2], [0, 1, 2], 285, 1e5, "LLS"), ([WATER, BENZENE, NAPHTHALENE], "UNIFAC", [0.4, 0.4, 0.2], [0, 1, 2], 300, 1.2e4, "VLS"),
    ([WATER, BENZENE, NAPHTHALENE], "UNIFAC", [0.4, 0.4, 0.2], [0, 1, 2], 340, 5e4, "VLL"), ([WATER, BENZENE, NAPHTHALENE], "UNIFAC", [0.4, 0.4, 0.2], [0, 1, 2], 268, 1e5, "SSS"),
])
def test_no_other_phases_have_less_energy(components, package, n, solids, T, P, phases):
    fluid = fluid_of(components, package)
    state = flash(fluid, n, solids, T, P)
    assert names(state) == phases
    assert -1e-9 < lowest_energy(fluid, n, solids, T, P) - energy(fluid, state) < 0.01


@pytest.mark.parametrize("components,package,solids,warm,pressures,seen", [
    ([CO2, LAURIC], "PSRK", [1], (285, 320), (1e6, 9e6), {"VS", "LS", "VL", "LL"}),
    ([WATER, BENZENE, NAPHTHALENE], "UNIFAC", [0, 1, 2], (230, 340), (5e3, 2e5), {"LLS", "SSS", "VLS", "VLL"}),
    ([WATER, HEXANE, ETHANOL, NAPHTHALENE], "UNIFAC", [0, 1, 2, 3], (170, 340), (5e3, 2e5), {"LLSS", "LLS", "LSSS", "VLS"}),
    ([WATER, CYCLOHEXANE, ETHANOL], "NRTL", [0, 1, 2], (200, 340), (5e3, 2e5), {"LSS", "LL", "LS"}),
    ([METHANOL, CYCLOHEXANE, EICOSANE], "UNIFAC", [0, 1, 2], (230, 320), (5e3, 2e5), {"LSS", "LLS", "VLS"}),
    ([METHANE, CO2, ETHANE, NITROGEN], "PR", [1], (155, 215), (1e5, 6e6), {"VLS", "VS", "LS"}),
])
def test_random_mixtures_are_in_equilibrium(components, package, solids, warm, pressures, seen):
    """Material, equal fugacities in all phases, the solid at the same fugacity, and no solid left out."""
    rng, fluid, found = random.Random(3), fluid_of(components, package), set()
    for _ in range(60):
        n = [-math.log(rng.random()) for _ in components]
        T, P = rng.uniform(*warm), math.exp(rng.uniform(*map(math.log, pressures)))
        state = flash(fluid, n, solids, T, P)
        found.add(names(state))
        for i, amount in enumerate(n):
            assert sum(p.amount * p.xs[i] for p in state.fluids) + state.solids.get(i, 0.0) == pytest.approx(amount, rel=1e-9, abs=1e-12)
        levels = [np.log(p.xs) + np.array(p.phase.lnphis()) for p in state.fluids]
        for level in levels:
            assert level == pytest.approx(levels[0], abs=1e-8)
            for i in solids:
                if T < fluid.melts_at(i):
                    gap = level[i] - math.log(fluid.solid(i, T, P)[0] / P)
                    assert abs(gap) < 1e-8 if i in state.solids else gap < 1e-9
    assert found >= seen


def test_without_solids_it_is_the_flash_of_the_streams():
    fluid = fluid_of([WATER, HEXANE, ETHANOL], "UNIFAC")
    z = [0.4, 0.4, 0.2]
    parts = equilibrium(fluid.th.flasher.gas, fluid.th.flasher.liquids[0], z, 330.0, 101325.0)
    state = flash(fluid, z, [0], 330.0, 101325.0)  # ice cannot be there
    assert [p.amount for p in state.fluids if p.gas] == pytest.approx([p.amount for p in parts if p.gas])
    assert sorted(p.amount for p in state.liquids) == pytest.approx(sorted(p.amount for p in parts if not p.gas))


# ---- limits


def test_a_pure_component_and_a_trace():
    """Pure CO2 becomes dry ice completely. A trace of naphthalene in water and benzene lowers the freezing point of benzene hardly."""
    fluid = fluid_of([METHANE, CO2])
    assert flash(fluid, [0.0, 2.0], [1], 190.0, 1e6).solids == {1: pytest.approx(2.0)}
    three = fluid_of([WATER, BENZENE, NAPHTHALENE], "UNIFAC")
    with_trace, without = (freezing_point(three, [1.0, 1.0, x], 1, 101325.0, 250.0) for x in (1e-9, 0.0))
    assert with_trace == pytest.approx(without, abs=1e-5)


def test_heat_at_an_invariant_point():
    """Two components at their eutectic take up heat at one temperature: half of it melts half of the solids that melt there."""
    fluid, n = fluid_of([BENZENE, NAPHTHALENE], "IDEAL"), [6.0, 4.0]
    low, high = 250.0, 279.0
    while high - low > 1e-9:
        middle = (low + high) / 2
        low, high = (middle, high) if len(flash(fluid, n, [0, 1], middle, 101325.0).solids) == 2 else (low, middle)
    cold, warm = flash(fluid, n, [0, 1], low, 101325.0), flash(fluid, n, [0, 1], high, 101325.0)
    assert names(cold) == "SS" and names(warm) == "LS"
    half = heated(fluid, n, [0, 1], (cold.enthalpy + warm.enthalpy) / 2, 101325.0, 200.0, 300.0)
    assert half.T == pytest.approx(low, abs=1e-6) and names(half) == "LSS"
    assert half.liquids[0].amount == pytest.approx(warm.liquids[0].amount / 2, rel=1e-3)
    assert half.solids[0] == pytest.approx(3.0, rel=1e-3)
    assert half.enthalpy == pytest.approx((cold.enthalpy + warm.enthalpy) / 2, rel=1e-9)


def test_answer_shows_both_liquids():
    doc = document([WATER, BENZENE, NAPHTHALENE], {"w": 0.4, "b": 0.4, "p": 0.2}, 330.0, 101325.0, "UNIFAC")
    cooled = run("solid_flash", doc, {"stream": "S", "solids": "all", "temperature": 285.0})
    values = {k: v["value"] for k, v in cooled["values"].items()}
    assert "solid_two_liquids" in {i.code for i in cooled["issues"]}
    assert 0 < values["second_liquid_flow"] < values["liquid_flow"]
    table = cooled["tables"]["phases"]
    keys = [c["key"] for c in table["columns"]]
    for row in table["rows"]:
        r = dict(zip(keys, row))
        assert r["feed"] == pytest.approx(r["in_gas"] + r["in_liquid"] + r["in_second_liquid"] + r["in_solid"], rel=1e-9)
    assert dict(zip(keys, table["rows"][0]))["in_second_liquid"] == pytest.approx(values["second_liquid_flow"], rel=0.01)  # water is the heavier one
    back = run("solid_flash", doc, {"stream": "S", "solids": "all", "given": "duty", "duty": values["heat"]})
    assert back["values"]["end_temperature"]["value"] == pytest.approx(285.0, abs=1e-5)
