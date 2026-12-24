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
from opd_engine.adapters.phase_split import equilibrium, split_pairs
from opd_engine.adapters.reference import _Thermo, _vapor_fraction
from opd_engine.models import load

test_checked_flash.CAS.update({"hexane": "110-54-3", "decane": "124-18-5", "methane": "74-82-8"})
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
