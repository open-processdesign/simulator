"""Mixtures whose liquids do not mix (T514).

What is right comes from outside the search: the lower convex hull of the Gibbs energy of mixing on a fine
grid, which needs no iteration, and the rule that liquids which do not dissolve in each other boil when their
vapour pressures add up to the pressure."""

import math

import numpy as np
import pytest
from test_checked_flash import document

import test_checked_flash
from opd_engine import runtime
from opd_engine.adapters.phase_split import closes, cold_pairs, equilibrium, split_pairs
from opd_engine.adapters.reference import _Thermo, _vapor_fraction
from opd_engine.models import load

test_checked_flash.CAS.update({"hexane": "110-54-3", "decane": "124-18-5", "methane": "74-82-8", "hydrogen": "1333-74-0", "nitrogen": "7727-37-9",
                                "ammonia": "7664-41-7", "ethane": "74-84-0"})
ATM = 101325.0


def model(package, **fractions):
    return _Thermo(load(document(package, fractions))), list(fractions.values())


def gibbs(z, ln_phi):
    return sum(x * (math.log(x) + p) for x, p in zip(z, ln_phi) if x > 0)


def hull(th, z, T, P):
    """Lowest Gibbs energy (over RT) that any phases of a binary can reach at overall composition z."""
    ends = np.logspace(-9, -2, 120)
    grid = np.concatenate([ends, np.linspace(0.0101, 0.9899, 1500), 1 - ends[::-1]])
    lowest = [min(gibbs([x, 1 - x], phase.to(T=T, P=P, zs=[float(x), float(1 - x)]).lnphis()) for phase in (th.flasher.gas, th.flasher.liquid)) for x in grid]
    corners: list[tuple[float, float]] = []
    for p in zip(grid, lowest):
        while len(corners) > 1 and (corners[-1][0] - corners[-2][0]) * (p[1] - corners[-2][1]) <= (corners[-1][1] - corners[-2][1]) * (p[0] - corners[-2][0]):
            corners.pop()
        corners.append(p)
    return float(np.interp(z, *zip(*corners)))


@pytest.mark.parametrize("package, z, T, P, phases", [
    ("PR", {"hexane": 0.6, "water": 0.4}, 350.0, 284775.0, "LL"),  # `thermo` alone: 74 % vapour
    ("PR", {"hexane": 0.6, "water": 0.4}, 372.0, 284775.0, "GL"),
    ("PR", {"hexane": 0.6, "water": 0.4}, 303.0, 3.9e6, "LL"),
    ("PR", {"hexane": 0.6, "water": 0.4}, 390.0, 284775.0, "G"),
    ("SRK", {"benzene": 0.5, "water": 0.5}, 300.0, ATM, "LL"),
    ("SRK", {"benzene": 0.5, "water": 0.5}, 345.0, ATM, "GL"),
    ("NRTL", {"butanol": 0.1, "water": 0.9}, 300.0, ATM, "LL"),
    ("NRTL", {"butanol": 0.1, "water": 0.9}, 368.0, ATM, "GL"),
    ("NRTL", {"butanol": 0.1, "water": 0.9}, 435.0, 998067.0, "LL"),  # a long step of the iteration once emptied a phase here
    ("NRTL", {"butanol": 0.002, "water": 0.998}, 300.0, ATM, "L"),
])
def test_the_phases_have_the_lowest_gibbs_energy(package, z, T, P, phases):
    th, zs = model(package, **z)
    found = th.flash_raw(zs, T=T, P=P)
    present = ([found.gas] if found.gas is not None else []) + list(found.liquids)
    assert "G" * (found.gas is not None) + "L" * len(found.liquids) == phases
    total = sum(b * gibbs(p.zs, p.lnphis()) for b, p in zip(found.betas, present))
    best = hull(th, zs[0], T, P)
    assert total <= best + 1e-9 and total == pytest.approx(best, abs=5e-6)
    assert np.dot(found.betas, [p.zs for p in present]) == pytest.approx(zs, abs=1e-9)


@pytest.mark.parametrize("package, oil, states", [
    ("SRK", "benzene", [(2.209e-6, 366.287, 200061.7), (0.4, 420.0, 9e5)]),  # traces that still make a phase of their own
    ("PR", "hexane", [(2.6086e-6, 445.7233, 1661442.0), (1 - 1e-5, 300.0, 1e5)]),
])
def test_a_trace_can_be_a_phase(package, oil, states):
    th, _ = model(package, **{oil: 0.5, "water": 0.5})
    for x, T, P in states:
        found = th.flash_raw([x, 1 - x], T=T, P=P)
        assert sum(b * gibbs(p.zs, p.lnphis()) for b, p in zip(found.betas, found.phases)) <= hull(th, x, T, P) + 1e-8


@pytest.mark.parametrize("package, oil", [("PR", "hexane"), ("SRK", "hexane"), ("PR", "benzene"), ("PR", "toluene")])
def test_liquids_that_do_not_mix_boil_when_their_vapour_pressures_add_up(package, oil):
    from scipy.optimize import brentq

    th, zs = model(package, **{oil: 0.5, "water": 0.5})
    pressures = [_Thermo(load(document(package, {c: 1.0}))) for c in (oil, "water")]
    sums = lambda T: sum(p.flash_raw([1.0], T=T, VF=0.0).P for p in pressures)
    expected = brentq(lambda T: sums(T) - ATM, 300.0, 372.0)
    # What little dissolves lowers each pressure by its share, and the vapour is not ideal: below 0.2 K.
    assert th.flash(zs, P=ATM, VF=0.0).T == pytest.approx(expected, abs=0.2)


def test_energy_flash_follows_the_three_phases():
    """Two components with three phases boil at one temperature. H decides how much of each there is."""
    th, zs = model("PR", hexane=0.6, water=0.4)
    bubble, dew = (th.flash_raw(zs, P=ATM, VF=v) for v in (0.0, 1.0))
    assert len(bubble.liquids) == 2
    seen = []
    for share in (-0.2, 0.05, 0.3, 0.6, 0.9, 1.1):
        H = bubble.H() + share * (dew.H() - bubble.H())
        found = th.flash_raw(zs, P=ATM, H=H)
        assert found.H() == pytest.approx(H, abs=1e-3)
        assert th.flash_raw(zs, P=ATM, S=found.S()).H() == pytest.approx(H, abs=1e-2)
        seen.append((_vapor_fraction(found), len(found.liquids), found.T))
    assert [v for v, _, _ in seen] == sorted(v for v, _, _ in seen)
    assert [n for _, n, _ in seen] == [2, 2, 2, 2, 1, 0]
    assert seen[1][2] == pytest.approx(seen[3][2], abs=1e-5) == pytest.approx(bubble.T, abs=1e-5)


def test_three_phases_with_a_gas_and_four_components():
    th, zs = model("PR", water=0.3, hexane=0.3, decane=0.2, methane=0.2)
    parts = equilibrium(th.flasher.gas, th.flasher.liquid, zs, 330.0, 1e6)
    assert [p.gas for p in parts] == [True, False, False] and sum(p.amount for p in parts) == pytest.approx(1)
    logs = [[math.log(x) + f for x, f in zip(p.xs, p.phase.lnphis())] for p in parts]
    assert logs[0] == pytest.approx(logs[1], abs=1e-7) and logs[0] == pytest.approx(logs[2], abs=1e-7)


def test_only_pairs_that_can_split_are_searched():
    names = {"benzene": 0.25, "toluene": 0.25, "water": 0.25, "methane": 0.25}
    th, _ = model("PR", **names)
    assert split_pairs(th.flasher.liquid, th.constants.Tcs, [False] * 4) == [(0, 2), (1, 2)]
    assert not th.flasher.concerns([0.5, 0.5, 0.0, 0.0]) and th.flasher.concerns([0.0, 0.1, 0.1, 0.8])
    miscible, _ = model("NRTL", ethanol=0.5, water=0.5)
    assert miscible.flasher.pairs == []


def cooler(outlet):
    """A vapour of hexane and water condensed at 1 bar, then a drum."""
    doc = document("PR", {"hexane": 0.6, "water": 0.4})
    number = lambda v, u: {"value": v, "unit": u}
    doc["units"] = [{"id": "F", "type": "feed"}, {"id": "C", "type": "heater", "specs": {"temperature": number(outlet, "K")}}, {"id": "D", "type": "decanter"},
                    {"id": "A", "type": "product"}, {"id": "B", "type": "product"}]
    link = lambda sid, a, out, b: {"id": sid, "from": {"unit": a, "port": out}, "to": {"unit": b, "port": "in"}}
    doc["streams"] = [{**link("S1", "F", "out", "C"), "state": {"temperature": number(380.0, "K"), "pressure": number(ATM, "Pa"), "molar_flow": number(1.0, "mol/s"),
                                                                 "mole_fractions": {"hexane": 0.6, "water": 0.4}}},
                      link("S2", "C", "out", "D"), link("S3", "D", "light_liquid", "A"), link("S4", "D", "heavy_liquid", "B")]
    return doc


def test_condensed_steam_and_hydrocarbon_on_the_flowsheet():
    answer = runtime.simulate(cooler(310.0))
    assert answer["converged"], answer["issues"]
    results = answer["document"]["results"]["streams"]
    assert results["S2"]["vapor_fraction"]["value"] == 0.0 and "viscosity" not in results["S2"]
    assert results["S3"]["mole_fractions"]["hexane"] > 0.999 and results["S4"]["mole_fractions"]["water"] > 0.9999
    assert results["S4"]["molar_flow"]["value"] == pytest.approx(0.4, abs=1e-3)
    assert not [i for i in answer["issues"] if i["code"] == "two_liquid_phases"]  # the decanter is there for it
    doc = cooler(310.0)
    doc["units"] = [u for u in doc["units"] if u["id"] not in "BD"]
    doc["streams"] = [doc["streams"][0], {**doc["streams"][1], "to": {"unit": "A", "port": "in"}}]
    assert [i["params"]["streams"] for i in runtime.simulate(doc)["issues"] if i["code"] == "two_liquid_phases"] == ["S2"]


@pytest.mark.parametrize("package, z, T, P, phases", [
    ("PR", {"nitrogen": 0.6, "ammonia": 0.4}, 75.0, 1e6, "LL"),
    ("PR", {"nitrogen": 0.6, "ammonia": 0.4}, 110.0, 1e6, "GL"),
    ("SRK", {"nitrogen": 0.3, "ammonia": 0.7}, 70.0, 1e7, "LL"),  # liquid ammonia: P V/RT = 0.46, and yet no gas
    ("PR", {"nitrogen": 0.6, "ethane": 0.4}, 115.0, 3e6, "LL"),
])
def test_cold_mixtures_of_a_light_gas_have_two_liquids(package, z, T, P, phases):
    th, zs = model(package, **z)
    found = th.flash_raw(zs, T=T, P=P)
    assert "G" * (found.gas is not None) + "L" * len(found.liquids) == phases and closes(found)
    total = sum(b * gibbs(p.zs, p.lnphis()) for b, p in zip(found.betas, found.phases))
    assert total == pytest.approx(hull(th, zs[0], T, P), abs=5e-6)


@pytest.mark.parametrize("package", ["PR", "SRK"])
@pytest.mark.parametrize("T, P, liquids", [(65.0, 1e6, 2), (75.0, 1e6, 2), (85.0, 1e7, 2), (95.0, 1e6, 1), (180.0, 1e7, 1)])
def test_hydrogen_nitrogen_and_ammonia(package, T, P, liquids):
    """T1070: `thermo` alone leaves the nitrogen in the gas, 0.45 RT above the equilibrium. No phase may be missing."""
    th, zs = model(package, hydrogen=0.74, nitrogen=0.24, ammonia=0.02)
    found = th.flash_raw(zs, T=T, P=P)
    assert found.gas is not None and len(found.liquids) == liquids and closes(found)
    fugacities = [np.array(p.lnfugacities()) for p in found.phases]
    trace = [min(p.zs[i] for p in found.phases) for i in range(3)]
    assert all(abs(f[i] - fugacities[0][i]) < 1e-6 for f in fugacities for i in range(3) if trace[i] > 1e-12)
    # The tangent plane lies below both models everywhere on a grid of compositions.
    grid = np.linspace(0.005, 0.99, 24)
    for a in grid:
        for b in grid[grid < 0.999 - a]:
            x = np.array([a, b, 1 - a - b])
            for phase in (th.flasher.gas, th.flasher.liquid):
                assert float(x @ (np.log(x * P) + phase.to(T=T, P=P, zs=list(x)).lnphis() - fugacities[0])) > -1e-7


def test_cold_mixture_with_its_vapour_fraction_or_enthalpy():
    th, zs = model("PR", hydrogen=0.74, nitrogen=0.24, ammonia=0.02)
    for T in (68.0, 75.0):
        state = th.flash_raw(zs, T=T, P=1e6)
        for spec in ({"VF": _vapor_fraction(state)}, {"H": state.H()}, {"S": state.S()}):
            assert th.flash_raw(zs, P=1e6, **spec).T == pytest.approx(T, abs=1e-4)


def test_a_vapour_fraction_can_hold_at_many_temperatures():
    """All ammonia is liquid and all the rest is gas from 85 to 130 K: a P–VF flash may return any of these temperatures."""
    th, zs = model("PR", hydrogen=0.74, nitrogen=0.24, ammonia=0.02)
    fractions = [_vapor_fraction(th.flash_raw(zs, T=T, P=1e5)) for T in (85.0, 95.0, 105.0, 115.0)]
    assert max(fractions) - min(fractions) < 1e-6 and fractions[0] == pytest.approx(0.98, abs=1e-6)
    found = th.flash_raw(zs, P=1e5, VF=fractions[0])
    assert closes(found) and 80.0 < found.T < 130.0
    assert _vapor_fraction(th.flash_raw(zs, T=found.T, P=1e5)) == pytest.approx(0.98, abs=1e-6)


@pytest.mark.parametrize("package", ["PR", "SRK"])
def test_the_vapour_fraction_of_a_dense_gas(package):
    """`thermo` 0.6.1 returns phases that do not add up to the mixture here, tens of kelvin from the answer."""
    th, zs = model(package, hydrogen=0.6, nitrogen=0.2, ammonia=0.2)
    for T in (200.0, 240.0):
        VF = _vapor_fraction(th.flash_raw(zs, T=T, P=1e7))
        found = th.flash_raw(zs, P=1e7, VF=VF)
        assert found.T == pytest.approx(T, abs=1e-3) and closes(found)


def test_a_light_gas_counts_only_where_it_can_be_a_liquid():
    th, zs = model("PR", nitrogen=0.1, methane=0.7, ethane=0.2)
    assert th.flasher.pairs == [] and not th.flasher.concerns(zs)
    limit = th.flasher.cold_below(zs)
    assert limit == pytest.approx(1.05 * 126.2, abs=0.2)  # nitrogen beside ethane; methane mixes with both
    assert th.flasher.concerns(zs, 0.99 * limit) and not th.flasher.concerns(zs, 1.01 * limit)
    assert th.flasher.cold_below([0.3, 0.7, 0.0]) == 0.0
    assert set(cold_pairs(th.flasher.liquid, th.constants.Tcs, [False] * 3)) == {(0, 2)}


@pytest.mark.parametrize("z, T, P", [  # hexane, water, methane with NRTL
    ((0.003980177, 0.077566705, 0.918453118), 163.36346288, 25851.349),  # went back and forth between two states
    ((0.526998192, 0.129789392, 0.343212416), 166.0292429, 323024.28),  # stopped by the round-off of the amounts
    ((0.3951565393754071, 0.268147244795956, 0.3366962158286369), 165.40591272366996, 374037.2782191907),  # two slow directions
])
def test_the_search_settles_where_liquids_are_close_to_mixing(z, T, P):
    th, zs = model("NRTL", **dict(zip(("hexane", "water", "methane"), (z[0], z[1], 1 - z[0] - z[1]))))
    parts = equilibrium(th.flasher.gas, th.flasher.liquid, zs, T, P)
    assert sum(p.amount * np.array(p.xs) for p in parts) == pytest.approx(np.array(zs), abs=1e-7)
    logs = [np.log(p.xs) + p.phase.lnphis() for p in parts]
    assert len(parts) >= 2 and all(np.abs(a - logs[0]).max() < 1e-6 for a in logs)
