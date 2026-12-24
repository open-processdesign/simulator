"""Batch rectifier: limits with exact answers, a published example, balances, control and the best cycle (T396-T403)."""

import math

import numpy as np
import pytest

pytest.importorskip("thermo")

from test_batch import CAS, document

from opd_engine.calc import run
from opd_engine.calc.batch_column import Column, read_steps
from opd_engine.calc.boiling import Boiling

CAS = CAS | {"oxylene": "95-47-6", "methanol": "67-56-1", "acetone": "67-64-1"}
ATM = 101325.0


class Constant:
    """Constant relative volatility and equal heats of vaporization: constant molar overflow."""

    error, active = (0.0, 0.0), [0, 1]

    def __init__(self, alpha):
        self.alpha = np.array([alpha, 1.0])

    def __call__(self, x, guesses=None):
        y = x * self.alpha
        n = len(x)
        return np.full(n, 300.0), y / y.sum(axis=1, keepdims=True), np.zeros(n), np.full(n, 30000.0), np.zeros_like(x)


def column(alpha=2.5, stages=4, charge=(500.0, 500.0), each=0.01, drum=0.01):
    return Column(Constant(alpha), np.array(charge), stages, {"kind": "constant", "moles": each}, drum, 1)


def steps(*rows, ids=("a", "b")):
    return read_steps([{"duty": 3e4, **r} for r in rows], list(ids))


def test_total_reflux_is_fenske():
    c = column(each=1.0, drum=1.0)
    last = c.simulate(steps({"reflux": "total", "until": "time", "value": 2000.0}))["states"][-1][:c.rows * 2].reshape(c.rows, 2)
    assert last[0, 0] / last[0, 1] == pytest.approx(2.5**5 * last[5, 0] / last[5, 1], rel=1e-6)


def test_small_holdup_at_constant_reflux_is_the_quasi_steady_integral():
    """ln(W0/W) = ∫ dx_W/(x_D − x_W), x_D by stepping equilibrium and operating line."""
    R, alpha, N = 2.0, 2.5, 4

    def still(xD):
        x = xD / (alpha - (alpha - 1) * xD)  # liquid of stage 1, whose vapour is the distillate
        for _ in range(N):
            y = R / (R + 1) * x + xD / (R + 1)
            x = y / (alpha - (alpha - 1) * y)
        return x

    c = column(each=1e-3, drum=1e-3)
    run_ = c.simulate(steps({"reflux": "total", "until": "time", "value": 5.0}, {"reflux": "ratio", "ratio": R, "until": "still_fraction", "component": "a", "value": 0.2}))
    end = run_["states"][-1][:c.rows * 2].reshape(c.rows, 2)
    from scipy.integrate import quad
    from scipy.optimize import brentq

    top = lambda xW: brentq(lambda v: still(v) - xW, xW, 1 - 1e-12)
    integral = quad(lambda x: 1 / (top(x) - x), 0.2, 0.5)[0]
    assert end[N + 1].sum() == pytest.approx(1000 * math.exp(-integral), rel=2e-4)
    # the still boils 1 mol/s, of which 1/(R + 1) is drawn
    assert run_["times"][-1] - 5.0 == pytest.approx((R + 1) * end[N + 2].sum(), rel=1e-4)


BT = document("IDEAL", "benzene", "toluene")
BASE = {"charge": {"benzene": 5000.0, "toluene": 5000.0}, "pressure": ATM, "stages": 8, "drum_holdup": 50.0, "stage_holdup": 20.0}
START = {"name": "start", "reflux": "total", "duty": 1e5, "until": "time", "value": 1200.0}


def rectify(doc=BT, more=(), base=BASE, **change):
    answer = run("batch_rectifier", doc, {**base, **change, "steps": [START, *more]})
    assert answer["ok"], answer["issues"]
    return {k: v["value"] for k, v in answer["values"].items()}, answer


def test_published_ethanol_water_batch():
    """50 kmol with 32 % ethanol, still and two stages, L/D = 2/3, to 4.5 % in the still: 27.21 kmol left, graphically with constant molar
    overflow (Wankat's example as solved in the course notes of the University of Trieste)."""
    doc = document("NRTL", "ethanol", "water")
    step = {"reflux": "ratio", "ratio": 2 / 3, "duty": 1e6, "until": "still_fraction", "component": "ethanol", "value": 0.045}
    values, _ = rectify(doc, [step], charge={"ethanol": 16000.0, "water": 34000.0}, stages=2, drum_holdup=5.0, stage_holdup=5.0)
    assert values["still_left"] == pytest.approx(27210, rel=0.01)


def test_cuts_transitions_and_balances():
    doc = {**document("IDEAL", "benzene", "toluene"), "components": [*BT["components"], {"id": "oxylene", "name": "o-Xylene", "cas": "95-47-6"}]}
    more = [{"name": "first", "reflux": "ratio", "ratio": 3.0, "duty": 1e5, "until": "receiver_fraction", "component": "benzene", "value": 0.98},
            {"name": "slop", "reflux": "ratio", "ratio": 4.0, "end_ratio": 8.0, "ramp_time": 3600.0, "duty": 1e5, "receiver": 2, "until": "drum_fraction", "component": "toluene", "value": 0.95},
            {"name": "second", "reflux": "purity", "component": "toluene", "purity": 0.93, "duty": 8e4, "receiver": 3, "until": "still_temperature", "value": 408.0}]
    values, answer = rectify(doc, more, charge={"benzene": 3000.0, "toluene": 3000.0, "oxylene": 3000.0}, stages=6)
    assert values["material_error"] < 1e-9 and abs(values["energy_error"]) < 1e-5
    cuts = {row[0]: row for row in answer["tables"]["cuts"]["rows"]}
    assert cuts["receiver_1"][3] == pytest.approx(0.98, abs=1e-6)
    assert sum(row[1] for row in cuts.values()) == pytest.approx(9000.0)
    assert sum(row[1] * (row[4] or 0) for row in cuts.values()) == pytest.approx(3000.0)
    done = answer["tables"]["steps_done"]["rows"]
    assert [row[0] for row in done] == ["start", "first", "slop", "second"] and all(b[1] == pytest.approx(a[1] + a[2]) for a, b in zip(done, done[1:]))
    assert done[2][4] == pytest.approx(min(4 + 4 * done[2][2] / 3600, 8), rel=1e-6)
    assert answer["columns"]["bottom_temperature"]["values"][-1] == pytest.approx(408.0, abs=1e-6)
    heat = 1e5 * (done[0][2] + done[1][2] + done[2][2]) + 8e4 * done[3][2]
    assert values["heat_in"] == pytest.approx(heat, rel=1e-9)
    held = [v for t, v in zip(answer["columns"]["time"]["values"], answer["columns"]["drum_toluene"]["values"]) if t > done[3][1] + 0.25 * done[3][2]]
    assert max(abs(v - 0.93) for v in held) < 0.003  # the controller holds the purity
    reflux = answer["columns"]["reflux"]["values"]
    assert reflux[-1] > reflux[-30]  # and needs more and more reflux


def test_liquid_on_trays_and_in_packing():
    step = {"reflux": "ratio", "ratio": 3.0, "duty": 1e5, "until": "receiver_amount", "value": 1500.0}
    fixed, _ = rectify(more=[step])
    trays, answer = rectify(more=[step], stage_liquid="weir", tray_area=0.2, weir_length=0.4, weir_height=0.05)
    amounts = [row[2] for row in answer["tables"]["profile"]["rows"][1:-1]]
    # Francis: 50 mm of weir and the crest of a flow of about 2.3 mol/s, benzene and toluene at 95 to 105 cm³/mol
    crest = (2.3 * 1.0e-4 / (1.84 * 0.4)) ** (2 / 3)
    assert amounts == pytest.approx([0.2 * (0.05 + crest) / 1.0e-4] * 8, rel=0.12)
    packed, answer = rectify(more=[step], stage_liquid="packing", column_area=0.2, packed_height=0.5, packing_area=250.0)
    film = (12 * 2.6e-4 * 2.3 * 1.0e-4 / 0.2 * 250**2 / (790 * 9.81)) ** (1 / 3)
    assert [row[2] for row in answer["tables"]["profile"]["rows"][1:-1]] == pytest.approx([0.1 * film / 1.0e-4] * 8, rel=0.15)
    for values in (fixed, trays, packed):
        assert abs(values["energy_error"]) < 1e-5 and values["product_amount"] == pytest.approx(1500.0)
    assert trays["product_purity"] != pytest.approx(fixed["product_purity"], abs=1e-6)


@pytest.mark.parametrize(("package", "names"), [("IDEAL", ("benzene", "toluene", "ethanol")), ("NRTL", ("methanol", "ethanol", "water")), ("PR", ("benzene", "toluene"))])
def test_fast_equilibrium_against_the_flash(package, names):
    from test_batch import thermo

    import test_batch

    test_batch.CAS.update(CAS)
    th = thermo(package, *names)
    fast = Boiling(th, ATM, list(range(len(names))))
    rng = np.random.default_rng(7)
    for z in rng.dirichlet(np.ones(len(names)), 6):
        exact = th.flash_raw(list(z), P=ATM, VF=0.0)
        T, y, h, H, g = fast(z[None, :])
        assert T[0] == pytest.approx(exact.T, abs=0.05)
        assert y[0] == pytest.approx(exact.gas.zs, abs=2e-3)
        assert (h[0], H[0]) == pytest.approx((exact.liquid0.H(), exact.gas.H()), abs=60)
        move = np.zeros(len(names))
        move[0], move[-1] = 1e-4, -1e-4
        up, down = (fast((z + s * move)[None, :])[2][0] for s in (1, -1))
        assert g[0] @ move == pytest.approx((up - down) / 2, abs=0.02)


def test_best_cycle():
    request = {**BASE, "duty": 1e5, "component": "benzene", "product_purity": 0.99, "turnaround": 1800.0}
    answer = run("batch_cycle", BT, request)
    assert answer["ok"], answer["issues"]
    v = {k: x["value"] for k, x in answer["values"].items()}
    assert v["average_purity"] == pytest.approx(0.99, abs=1e-6)
    assert v["product_rate"] == pytest.approx(v["product_amount"] / (v["batch_time"] + 1800.0))
    rows = answer["tables"]["runs"]["rows"]
    assert v["product_rate"] == max(r[4] for r in rows) and rows[0][0] < v["best_ratio"] < rows[-1][0]
    # the same batch in the other tool, with the same time at total reflux
    step = {"reflux": "ratio", "ratio": v["best_ratio"], "duty": 1e5, "until": "receiver_fraction", "component": "benzene", "value": 0.99}
    again = run("batch_rectifier", BT, {**BASE, "steps": [{**START, "value": v["start_up_time"]}, step]})
    assert again["values"]["product_amount"]["value"] == pytest.approx(v["product_amount"], rel=1e-3)
    held = run("batch_cycle", BT, {**request, "lowest_recovery": 0.85})
    w = {k: x["value"] for k, x in held["values"].items()}
    assert w["product_recovery"] == pytest.approx(0.85, abs=5e-3) and w["product_rate"] < v["product_rate"]
    assert w["best_ratio"] > v["best_ratio"]


@pytest.mark.parametrize(("change", "code"), [
    ({"charge": {"benzene": 1.0}}, "batch_mixture"), ({"charge": {}}, "batch_mixture"), ({"stage_holdup": 2000.0}, "batch_holdup"), ({"stages": 0}, "out_of_range"),
    ({"steps": []}, "missing_spec"), ({"steps": [{**START, "until": "receiver_amount"}]}, "batch_step_end"),
    ({"steps": [START, {"reflux": "ratio", "ratio": 1.0, "duty": 1e5, "until": "receiver_amount", "value": 9800.0}]}, "batch_step_dry"),
])
def test_input_problems(change, code):
    answer = run("batch_rectifier", BT, {**BASE, "steps": [START], **change})
    assert not answer["ok"] and answer["issues"][0].code == code
