"""More batch cases against exact answers and separate integrations (T720 to T730)."""

import math

import numpy as np
import pytest

pytest.importorskip("thermo")

from scipy.integrate import quad, solve_ivp
from scipy.optimize import brentq

from opd_engine.calc import run
from opd_engine.runtime import batch
from test_batch import column as col, ok
from test_batch_column import BASE, BT, START, column, rectify, steps
from test_semibatch import BUT, JACKET, LIQUID, NONE, value


def rows(c, state):
    return state[:c.rows * 2].reshape(c.rows, 2)


def still_of(xD, R, alpha, N):
    """Still composition below N stages whose vapour is x_D, with constant molar overflow."""
    x = xD / (alpha - (alpha - 1) * xD)
    for _ in range(N):
        y = R / (R + 1) * x + xD / (R + 1)
        x = y / (alpha - (alpha - 1) * y)
    return x


# ---- rectifier (T720)
@pytest.mark.parametrize(("alpha", "stages"), [(1.3, 10), (4.0, 2), (1.8, 6)])
def test_fenske_at_other_volatilities(alpha, stages):
    c = column(alpha=alpha, stages=stages, each=0.5, drum=0.5)
    end = rows(c, c.simulate(steps({"reflux": "total", "until": "time", "value": 4000.0}))["states"][-1])
    assert end[0, 0] / end[0, 1] == pytest.approx(alpha ** (stages + 1) * end[stages + 1, 0] / end[stages + 1, 1], rel=1e-5)


@pytest.mark.parametrize(("R", "alpha", "stages"), [(1.0, 2.5, 4), (4.0, 1.8, 6), (8.0, 1.5, 8)])
def test_quasi_steady_batch_at_other_ratios(R, alpha, stages):
    c = column(alpha=alpha, stages=stages, each=1e-3, drum=1e-3)
    r = c.simulate(steps({"reflux": "total", "until": "time", "value": 5.0}, {"reflux": "ratio", "ratio": R, "until": "still_fraction", "component": "a", "value": 0.3}))
    top = lambda xW: brentq(lambda v: still_of(v, R, alpha, stages) - xW, xW, 1 - 1e-13)
    left = 1000 * math.exp(-quad(lambda x: 1 / (top(x) - x), 0.3, 0.5)[0])
    assert rows(c, r["states"][-1])[stages + 1].sum() == pytest.approx(left, rel=5e-4)


def test_more_reflux_gives_a_purer_product():
    found = [rectify(more=[{"reflux": "ratio", "ratio": R, "duty": 1e5, "until": "receiver_amount", "value": 2000.0}])[0] for R in (1.0, 3.0, 9.0)]
    assert found[0]["product_purity"] < found[1]["product_purity"] < found[2]["product_purity"]
    assert found[0]["batch_time"] < found[1]["batch_time"] < found[2]["batch_time"]
    for v in found:
        assert v["material_error"] < 1e-9 and abs(v["energy_error"]) < 1e-5


# ---- reflux over time (T721)
@pytest.mark.parametrize(("low", "high", "time"), [(1.0, 5.0, 300.0), (6.0, 2.0, 200.0)])
def test_ramped_reflux_draws_the_integral(low, high, time):
    """The still boils V = 1 mol/s; ∫ V/(R + 1) dt = V τ/(R₁ − R₀) ln[(R₁ + 1)/(R₀ + 1)]."""
    c = column(each=1e-3, drum=1e-3)
    r = c.simulate(steps({"reflux": "total", "until": "time", "value": 5.0}, {"reflux": "ratio", "ratio": low, "end_ratio": high, "ramp_time": time, "until": "time", "value": time}))
    drawn = rows(c, r["states"][-1])[c.N + 2].sum()
    assert drawn == pytest.approx(time / (high - low) * math.log((high + 1) / (low + 1)), rel=1e-4)


def test_two_steps_are_one_step():
    whole, _ = rectify(more=[{"reflux": "ratio", "ratio": 3.0, "duty": 1e5, "until": "time", "value": 3000.0}])
    parts, _ = rectify(more=[{"reflux": "ratio", "ratio": 3.0, "duty": 1e5, "until": "time", "value": 1100.0}, {"reflux": "ratio", "ratio": 3.0, "duty": 1e5, "until": "time", "value": 1900.0}])
    for key in ("product_amount", "product_purity", "still_left"):
        assert parts[key] == pytest.approx(whole[key], rel=1e-4)


def test_a_flat_ramp_is_a_constant_ratio():
    one, _ = rectify(more=[{"reflux": "ratio", "ratio": 2.5, "duty": 1e5, "until": "time", "value": 2000.0}])
    two, _ = rectify(more=[{"reflux": "ratio", "ratio": 2.5, "end_ratio": 2.5, "ramp_time": 700.0, "duty": 1e5, "until": "time", "value": 2000.0}])
    assert two["product_amount"] == pytest.approx(one["product_amount"], rel=1e-9)


# ---- constant purity (T722)
@pytest.mark.parametrize("purity", [0.90, 0.95, 0.98])
def test_constant_purity_follows_the_balance(purity):
    """With x_D held, W = W₀ (x_D − x₀)/(x_D − x_W); the reflux at the end is the one that the stages need for that x_W."""
    values, answer = rectify(more=[{"reflux": "purity", "component": "benzene", "purity": purity, "duty": 1e5, "until": "still_fraction", "value": 0.25}], stages=12, drum_holdup=2.0, stage_holdup=1.0)
    held = values["still_left"]
    assert held == pytest.approx(10000 * (purity - 0.5) / (purity - 0.25), rel=0.01)
    assert values["product_purity"] == pytest.approx(purity, abs=0.006) and values["material_error"] < 1e-9
    assert answer["columns"]["reflux"]["values"][-1] > 1


def test_purity_out_of_reach_ends_at_total_reflux():
    """Two stages cannot give 99.9 %: the controller closes the product line, and next to nothing is drawn."""
    values, _ = rectify(more=[{"reflux": "purity", "component": "benzene", "purity": 0.999, "duty": 1e5, "until": "time", "value": 2000.0}], stages=2)
    free, _ = rectify(more=[{"reflux": "ratio", "ratio": 3.0, "duty": 1e5, "until": "time", "value": 2000.0}], stages=2)
    assert values["product_amount"] < 0.15 * free["product_amount"]


# ---- liquid held (T723, T724)
def test_liquid_on_the_stages_changes_the_cut():
    """More liquid held is not always worse: here it damps the front, and the cut comes out purer."""
    step = {"reflux": "ratio", "ratio": 3.0, "duty": 1e5, "until": "receiver_amount", "value": 3500.0}
    small, large = (rectify(more=[step], stage_holdup=h)[0] for h in (2.0, 100.0))
    assert large["product_purity"] - small["product_purity"] == pytest.approx(0.003, abs=0.002)
    assert small["column_left"] == pytest.approx(8 * 2 + 50) and large["column_left"] == pytest.approx(8 * 100 + 50)


@pytest.mark.parametrize("height", [0.03, 0.08])
def test_weir_height_sets_the_liquid(height):
    step = {"reflux": "ratio", "ratio": 3.0, "duty": 1e5, "until": "time", "value": 300.0}
    _, a = rectify(more=[step], stage_liquid="weir", tray_area=0.2, weir_length=0.4, weir_height=height)
    crest = (2.3e-4 / (1.84 * 0.4)) ** (2 / 3)
    assert [r[2] for r in a["tables"]["profile"]["rows"][1:-1]] == pytest.approx([0.2 * (height + crest) / 1.0e-4] * 8, rel=0.12)


def test_heat_of_still_and_condenser():
    """Heat put in less heat removed is the enthalpy gained by still, column and receivers: the energy error is that gap over the heat."""
    for duty, time in ((5e4, 4000.0), (2e5, 1000.0)):
        values, _ = rectify(more=[{"reflux": "ratio", "ratio": 3.0, "duty": duty, "until": "time", "value": time}])
        assert values["heat_in"] == pytest.approx(1e5 * 1200 + duty * time, rel=1e-9) and abs(values["energy_error"]) < 1e-5
        assert 0.97 < values["heat_out"] / values["heat_in"] < 1.01


def test_a_larger_drum_answers_later():
    step = {"reflux": "total", "duty": 1e5, "until": "time", "value": 1.0}
    seen = []
    for drum in (20.0, 400.0):
        _, a = rectify(more=[step], drum_holdup=drum)
        t, x = (np.array(a["columns"][k]["values"]) for k in ("time", "drum_benzene"))
        seen.append(float(np.interp(200.0, t, x)))
    assert seen[1] < seen[0] - 0.05


# ---- cuts and conditions (T725, T726)
@pytest.mark.parametrize(("until", "level", "read"), [
    ("time", 900.0, lambda v, a: a["tables"]["steps_done"]["rows"][1][2]), ("receiver_amount", 1234.0, lambda v, a: v["product_amount"]), ("still_amount", 8000.0, lambda v, a: v["still_left"]),
    ("drum_fraction", 0.93, lambda v, a: a["columns"]["drum_benzene"]["values"][-1]), ("receiver_fraction", 0.96, lambda v, a: v["product_purity"]),
    ("still_fraction", 0.4, lambda v, a: a["columns"]["still_benzene"]["values"][-1]), ("still_temperature", 370.0, lambda v, a: a["columns"]["bottom_temperature"]["values"][-1])])
def test_every_condition_ends_the_step_there(until, level, read):
    values, answer = rectify(more=[{"reflux": "ratio", "ratio": 2.0, "duty": 1e5, "component": "benzene", "until": until, "value": level}], stages=6)
    assert read(values, answer) == pytest.approx(level, rel=1e-6)


def test_cut_times_follow_from_the_boil_up():
    """1 mol/s boiled: a cut of A mol at the ratio R takes (R + 1) A seconds."""
    c = column(each=1e-3, drum=1e-3)
    r = c.simulate(steps({"reflux": "total", "until": "time", "value": 5.0}, {"reflux": "ratio", "ratio": 1.0, "until": "receiver_amount", "value": 100.0},
                         {"reflux": "ratio", "ratio": 4.0, "until": "time", "value": 250.0}))
    assert r["times"][-1] == pytest.approx(5 + 200 + 250, rel=1e-6)
    assert rows(c, r["states"][-1])[c.N + 2].sum() == pytest.approx(150.0, rel=1e-4)


# ---- best cycle (T727)
CYCLE = {**BASE, "duty": 1e5, "component": "benzene", "product_purity": 0.97, "turnaround": 1800.0}


def cycle(**change):
    a = run("batch_cycle", BT, {**CYCLE, **change})
    assert a["ok"], a["issues"]
    return {k: x["value"] for k, x in a["values"].items()}


def test_no_neighbour_is_better():
    v = cycle()
    for factor in (0.8, 1.25):
        step = {"reflux": "ratio", "ratio": factor * v["best_ratio"], "duty": 1e5, "until": "receiver_fraction", "component": "benzene", "value": 0.97}
        a = run("batch_rectifier", BT, {**BASE, "steps": [{**START, "value": v["start_up_time"]}, step]})
        w = {k: x["value"] for k, x in a["values"].items()}
        assert w["product_amount"] / (w["batch_time"] + 1800.0) < v["product_rate"]


def test_a_longer_turnaround_asks_for_more_product_per_batch():
    short, long = cycle(turnaround=600.0), cycle(turnaround=7200.0)
    assert long["product_amount"] > short["product_amount"] and long["product_rate"] < short["product_rate"]


def test_purer_product_costs_time():
    a, b = cycle(product_purity=0.95), cycle(product_purity=0.99)
    assert b["best_ratio"] > a["best_ratio"] and b["product_rate"] < a["product_rate"]


# ---- reactors (T728 to T730)
def density(names=("nbutane", "ibutane")):
    from test_batch import thermo

    return thermo("IDEAL", *names)


def test_second_order_with_a_feed_against_scipy():
    """A fed into B at constant temperature: dn_A/dt = F − k n_A n_B/V with the volume of the ideal mixture."""
    law = {"stoichiometry": {"nbutane": -1, "ibutane": 1}, "k0": 2e-6, "orders": {"nbutane": 1, "ibutane": 1}}
    r = ok(batch(BUT, {**LIQUID, "charge": {"ibutane": 100.0}, "time": 500.0, "reactions": [law], "feeds": [{"flows": {"nbutane": 0.3}, "temperature": 300.0}]}))
    th = density()
    v = [th.flasher.liquid.to(T=300.0, P=3e5, zs=z).V() for z in ([1.0, 0.0], [0.0, 1.0])]

    def f(t, n):
        rate = 2e-6 * n[0] * n[1] / (n[0] * v[0] + n[1] * v[1])
        return [0.3 - rate, rate]

    s = solve_ivp(f, (0, 500), [0.0, 100.0], rtol=1e-10, atol=1e-10)
    assert [col(r, f"n_{x}")[-1] for x in ("nbutane", "ibutane")] == pytest.approx(list(s.y[:, -1]), rel=2e-3)


def test_slow_feed_keeps_the_reactant_low():
    """The point of semi-batch operation: fed over a longer time, less reactant collects."""
    law = {"stoichiometry": {"nbutane": -1, "ibutane": 1}, "k0": 0.01, "orders": {"nbutane": 1}}
    peaks = []
    for end in (100.0, 400.0):
        r = ok(batch(BUT, {**LIQUID, "charge": {"ibutane": 100.0}, "time": 500.0, "reactions": [law], "feeds": [{"flows": {"nbutane": 200.0 / end}, "temperature": 300.0, "end": end}]}))
        peaks.append(max(col(r, "n_nbutane")))
        assert peaks[-1] == pytest.approx(200.0 / end / 0.01 * (1 - math.exp(-0.01 * end)), rel=2e-3)
    assert peaks[1] < 0.5 * peaks[0]


@pytest.mark.parametrize("inlet", [270.0, 330.0])
def test_contents_go_to_the_coolant_temperature(inlet):
    r = ok(batch(BUT, {**LIQUID, "charge": {"nbutane": 200.0}, "time": 20000.0, "energy": "duty", "reactions": NONE, "jacket": {**JACKET, "inlet_temperature": inlet}}))
    assert col(r, "temperature")[-1] == pytest.approx(inlet, abs=0.02) and col(r, "duty")[-1] == pytest.approx(0, abs=5)


def test_a_larger_area_cools_faster():
    T = [col(ok(batch(BUT, {**LIQUID, "charge": {"nbutane": 500.0}, "time": 300.0, "energy": "duty", "reactions": NONE, "jacket": {**JACKET, "area": A}})), "temperature")[-1] for A in (1.0, 2.0, 4.0)]
    assert T[0] > T[1] > T[2] > 280


def test_reaction_while_the_vessel_is_drained():
    """n_A = n₀ (1 − q t/V₀) e^(−kt) if both isomers had one volume; with their own volumes the same balance is integrated separately."""
    law = {"stoichiometry": {"nbutane": -1, "ibutane": 1}, "k0": 0.004, "orders": {"nbutane": 1}}
    th = density()
    v = [th.flasher.liquid.to(T=300.0, P=3e5, zs=z).V() for z in ([1.0, 0.0], [0.0, 1.0])]
    q = 100 * v[0] / 1000
    r = ok(batch(BUT, {**LIQUID, "charge": {"nbutane": 100.0}, "time": 400.0, "reactions": [law], "withdrawal": {"rate": q}}))

    def f(t, n):
        out = q / (n[0] * v[0] + n[1] * v[1])
        return [-0.004 * n[0] - out * n[0], 0.004 * n[0] - out * n[1]]

    s = solve_ivp(f, (0, 400), [100.0, 0.0], rtol=1e-10, atol=1e-10)
    assert [col(r, f"n_{x}")[-1] for x in ("nbutane", "ibutane")] == pytest.approx(list(s.y[:, -1]), rel=1e-3)
    assert s.y[0, -1] == pytest.approx(60 * math.exp(-1.6), rel=0.02) and abs(value(r, "mass_error")) < 1e-9


def test_feed_and_withdrawal_at_different_times():
    """Volumes add up: fed for 100 s from the start, drained for 100 s from 200 s on."""
    th = density()
    v = th.flasher.liquid.to(T=300.0, P=3e5, zs=[1.0, 0.0]).V()
    r = ok(batch(BUT, {**LIQUID, "charge": {"nbutane": 100.0}, "time": 400.0, "reactions": NONE, "feeds": [{"flows": {"nbutane": 0.5}, "temperature": 300.0, "end": 100.0}], "withdrawal": {"rate": 0.2 * v, "start": 200.0, "end": 300.0}}))
    n = dict(zip(col(r, "time"), col(r, "n_nbutane")))
    assert [n[t] for t in (100.0, 200.0, 300.0, 400.0)] == pytest.approx([150.0, 150.0, 130.0, 130.0], rel=1e-6)
    assert col(r, "volume")[-1] == pytest.approx(130 * v, rel=1e-6)


def test_vessel_that_boils_over_says_so():
    r = ok(batch(BUT, {**LIQUID, "charge": {"nbutane": 100.0}, "time": 400.0, "reactions": NONE, "feeds": [{"flows": {"nbutane": 0.5}, "temperature": 300.0}], "vessel_volume": 0.012}))
    assert [i["code"] for i in r["issues"]] == ["semibatch_overflow"]
