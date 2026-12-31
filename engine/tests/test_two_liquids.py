"""Stages with two liquids (T1290): the split itself, single stages, whole columns and the example with a decanter."""

import json
import math
from pathlib import Path

import numpy as np
import pytest
from opd_engine.adapters.column import _confirmed_bubble
from opd_engine.adapters.reference import _Thermo
from opd_engine.liquid_stability import splits
from opd_engine.models import load
from opd_engine.runtime import simulate
from opd_engine.stage_column import Specs, StageFeed, _Stages
from opd_engine.two_liquids import split
from test_unit_models import stage_column
from test_units_t09 import one_unit, q, st

COMPONENTS = {"w": ("Water", "7732-18-5"), "e": ("Ethanol", "64-17-5"), "b": ("Benzene", "71-43-2"), "bu": ("1-Butanol", "71-36-3")}
EXAMPLE = Path(__file__).parents[2] / "examples" / "butanol-water-decanter.opd.json"


def nrtl(*pairs):
    """Parameters b_ij, b_ji (K) and α of every pair."""
    return [{"i": i, "j": j, "name": name, "value": value, "source": "user"} for a, b, ab, ba, alpha in pairs
            for i, j, name, value in ((a, b, "nrtl_b", ab), (b, a, "nrtl_b", ba), (a, b, "nrtl_alpha", alpha))]


# Fitted to the measured solubilities at 25 °C, x = 0.0191 and 0.488 (as in test_val_columns.py).
BUTANOL = nrtl(("bu", "w", -56.13948499, 1224.10866077, 0.3))
# Wyczesany, https://www.czasopisma.pan.pl//Content/105871/PDF/12-paper-Wyczesany.pdf, in cal/mol there.
R = 1.98721
BENZENE = nrtl(("e", "b", 775.7625 / R, 1118.9759 / R, 0.6268), ("e", "w", -109.6339 / R, 1332.3134 / R, 0.3031), ("b", "w", 1522.2402 / R, 1821.8322 / R, 0.3547))


def column(ids, parameters, feeds, liquids="two", condenser="total", **specs):
    options = {"condenser": condenser, "reboiler": "kettle", "liquid_phases": liquids}
    doc = stage_column(options, [{"id": i, "name": COMPONENTS[i][0], "cas": COMPONENTS[i][1]} for i in ids], feeds, "NRTL",
                       pressure=q(101325, "Pa"), **{k: v if isinstance(v, dict) else q(v, "1") for k, v in specs.items()})
    doc["thermo"]["binary_parameters"] = parameters
    return doc


def benzene_column(liquids="two"):
    return column("ebw", BENZENE, {"in": st(340, 101325, 100, {"e": 0.2, "b": 0.4, "w": 0.4})}, liquids,
                  number_of_stages=12, feed_stage=6, reflux_ratio=2, top_rate=q(60, "mol/s"))


def margules(A):
    """ln γ of a symmetric mixture: ln γ1 = A x2²."""
    return lambda x: A * (1 - np.asarray(x)) ** 2


@pytest.mark.parametrize("A", [2.1, 2.5, 3.0, 5.0])
def test_split_of_the_symmetric_mixture(A):
    """Equal liquids mirror each other, so the binodal follows from ln(x/(1 − x)) = A (2x − 1), found here by bisection."""
    low, high = 1e-9, 0.5 - 1e-6
    for _ in range(200):
        x = 0.5 * (low + high)
        low, high = (x, high) if math.log(x / (1 - x)) - A * (2 * x - 1) < 0 else (low, x)
    share, first, second = split(margules(A), [0.45, 0.55])
    assert sorted([first[0], second[0]]) == pytest.approx([x, 1 - x], rel=1e-7)
    assert (1 - share) * first[0] + share * second[0] == pytest.approx(0.45, abs=1e-12)
    assert split(margules(A), [0.9 * x, 1 - 0.9 * x]) is None


def test_a_miscible_mixture_does_not_split():
    """Below A = 2 the symmetric mixture is one liquid at every composition."""
    assert all(split(margules(1.95), [x, 1 - x]) is None for x in (0.01, 0.2, 0.5, 0.8))


def test_a_neighbouring_split_gives_the_same_liquids():
    cold, warm = split(margules(2.6), [0.4, 0.6]), split(margules(2.5), [0.4, 0.6])
    share, first, second = split(margules(2.5), [0.4, 0.6], near=cold[1:])
    assert (1 - share) * first == pytest.approx((1 - warm[0]) * warm[1]) or share * second == pytest.approx((1 - warm[0]) * warm[1])


@pytest.mark.parametrize("real", [1.0, 0.6])
def test_derivatives_of_a_stage_with_two_liquids(real):
    """The combined derivatives of both liquids against central differences of the split mixture."""
    stages = _Stages(_Thermo(load(benzene_column())), [StageFeed(1, 1.0, [0.2, 0.4, 0.4], 0.0, [0, 0, 0], 300.0)], [1e5, 1e5],
                     Specs(2, reboiler=True, given={"boilup_ratio": 1.0}, two_liquids=True), None, None)
    stages.real = real
    flows, T, step = np.array([0.2, 0.4, 0.4]), 338.0, 1e-4
    ln, H, d_ln, d_H = stages.derived(True, 0, T, flows)
    assert stages.near[0] is not None and ln == pytest.approx(stages.phase(True, 0, T, flows)[0], abs=1e-9)
    for k in range(4):
        up, down = (stages.phase(True, 0, T + s * (k == 0), flows + s * (np.arange(3) == k - 1)) for s in (step, -step))
        assert d_ln[:, k] == pytest.approx((up[0] - down[0]) / (2 * step), abs=3e-4)
        assert d_H[k] == pytest.approx((up[1] - down[1]) / (2 * step), abs=3e-4)


@pytest.fixture(scope="module")
def split_column():
    result = simulate(benzene_column())
    assert result["converged"], result["issues"]
    return result


def test_stages_agree_with_the_three_phase_flash(split_column):
    """The liquid of a stage in units with a code of their own: the decanter finds the same amounts of both liquids, and the
    three-phase flash makes the first vapour within 0.1 K above the temperature of the stage (it overlooks
    traces of vapour closer to the boiling point, where Σ y of both liquids of the stage is 1 within 1e-9)."""
    series = {k: s["values"] for k, s in split_column["document"]["results"]["profiles"]["U"]["series"].items()}
    second = series["second_liquid"]
    assert sum(s > 0.1 for s in second) >= 6 and min(second[:4]) == 0
    assert not [i for i in split_column["issues"] if i["code"] == "column_two_liquids"]
    thermo = _Thermo(load(benzene_column()))
    for j in (6, 10):
        x = {i: series[f"x_{i}"][j] for i in "ebw"}

        def flows(kind, T, P, ports):
            doc = one_unit({"id": "D", "type": kind, "specs": {"temperature": q(T, "K"), "pressure": q(P, "Pa")}},
                           benzene_column()["components"], {"in": st(330, P, 1, x)}, ports, "NRTL")
            doc["thermo"]["binary_parameters"] = BENZENE
            streams = simulate(doc)["document"]["results"]["streams"]
            return [streams[f"OUT{k}"]["molar_flow"]["value"] for k in range(len(ports))]

        T, liquids = series["temperature"][j], ["light_liquid", "heavy_liquid"]

        def ln_phi(z):
            return np.array(thermo.flasher.liquid.to(T=T, P=101325, zs=[float(a) for a in z]).lnphis())

        for liquid in split(ln_phi, [x[i] for i in thermo.ids])[1:]:
            assert (liquid * np.exp(ln_phi(liquid))).sum() == pytest.approx(1, abs=1e-9)
        assert min(flows("decanter", T, 1.2 * 101325, liquids)) == pytest.approx(second[j], rel=2e-3)
        assert flows("three_phase_flash", T - 0.01, 101325, ["vapor", *liquids])[0] == pytest.approx(0, abs=1e-9)
        assert flows("three_phase_flash", T + 0.1, 101325, ["vapor", *liquids])[0] > 1e-3


def test_balances_of_the_column_close(split_column):
    streams = split_column["document"]["results"]["streams"]
    out = [streams[k] for k in streams if k.startswith("OUT")]
    for i, fed in (("e", 20), ("b", 40), ("w", 40)):
        assert sum(s["molar_flow"]["value"] * s["mole_fractions"][i] for s in out) == pytest.approx(fed, rel=1e-6)


def test_one_liquid_is_kept_unless_two_are_asked_for():
    """Files without the option keep their warning, and `one` is the same."""
    doc = benzene_column("one")
    given = simulate(doc)
    del doc["units"][0]["options"]["liquid_phases"]
    old = simulate(doc)
    assert old["converged"] and "column_two_liquids" in {i["code"] for i in old["issues"]}
    assert given["document"]["results"]["profiles"] == old["document"]["results"]["profiles"]


def test_two_liquids_change_nothing_where_the_liquid_stays_one():
    feeds = {"in": st(360, 101325, 100, {"bu": 0.01, "w": 0.99})}
    specs = {"condenser": "none", "number_of_stages": 6, "feed_stage": 1, "boilup_ratio": 0.3}
    one, two = (simulate(column(["bu", "w"], BUTANOL, feeds, liquids, **specs))["document"]["results"] for liquids in ("one", "two"))
    assert max(two["profiles"]["U"]["series"]["second_liquid"]["values"]) == 0
    for i in ("bu", "w"):
        assert two["profiles"]["U"]["series"][f"x_{i}"]["values"] == pytest.approx(one["profiles"]["U"]["series"][f"x_{i}"]["values"], abs=1e-8)


def test_two_boiling_liquids_have_the_vapour_of_the_azeotrope():
    """Phase rule: with two components and two liquids the temperature at a pressure is fixed, whatever their amounts."""
    found = []
    for z, top in ((0.05, 25), (0.08, 35)):
        r = simulate(column(["bu", "w"], BUTANOL, {"in": st(350, 101325, 100, {"bu": z, "w": 1 - z})}, number_of_stages=6, feed_stage=3,
                            reflux_ratio=1, top_rate=q(top, "mol/s")))
        assert r["converged"], r["issues"]
        series = r["document"]["results"]["profiles"]["U"]["series"]
        found += [T for T, s in zip(series["temperature"]["values"], series["second_liquid"]["values"]) if s > 1e-6]
    assert len(found) >= 2 and max(found) - min(found) < 1e-3


def test_butanol_water_keeps_full_bubbles_and_reports_two_liquids():
    doc = column(["bu", "w"], BUTANOL, {"in": st(350, 101325, 100, {"bu": 0.08, "w": 0.92})},
                 number_of_stages=6, feed_stage=3, reflux_ratio=1, top_rate=q(35, "mol/s"))
    thermo = _Thermo(load(doc))
    assert thermo.column_bubble_candidate() is None
    # Even if the pair screen missed this mixture, the final check rejects the one-liquid bubble.
    unsplit = thermo.one_liquid()
    composition = [0.08, 0.92]
    bubble = unsplit.flash_raw(composition, P=101325.0, VF=0.0)
    assert len(bubble.liquids) == 1
    assert splits(unsplit.flasher.liquid, bubble.T, bubble.P, composition)
    assert not _confirmed_bubble(unsplit, bubble.T, bubble.P, composition, list(bubble.gas.zs))
    result = simulate(doc)
    assert result["converged"], result["issues"]
    series = result["document"]["results"]["profiles"]["U"]["series"]
    assert max(series["second_liquid"]["values"]) > 0.01


def test_example_splits_the_azeotrope():
    """Two columns and a decanter give both products pure, although neither column can pass the azeotrope alone."""
    result = simulate(json.loads(EXAMPLE.read_text()))
    assert result["converged"], result["issues"]
    streams = result["document"]["results"]["streams"]
    assert streams["S9"]["mole_fractions"]["butanol"] > 0.999 and streams["S10"]["mole_fractions"]["water"] > 0.999
    assert streams["S9"]["molar_flow"]["value"] == pytest.approx(40, abs=0.1)
