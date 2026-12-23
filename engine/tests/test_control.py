"""PID control loop (T159F)."""

import json
import math

import numpy as np
import pytest

pytest.importorskip("scipy")

from opd_engine.control import margins, ultimate
from opd_engine.runtime import control, control_json

LOOP = {"gain": 2.0, "time_constant": 10.0, "dead_time": 2.0}


def run(**request):
    r = control({**LOOP, **request})
    assert r["ok"], r["issues"]
    return {k: v["value"] for k, v in r["values"].items()}, r


def codes(**request):
    return [i["code"] for i in control({**LOOP, **request})["issues"]]


def series(r, name):
    return np.array(r["columns"][name]["values"])


def test_ultimate_gain_of_a_process_with_dead_time():
    ku, pu = ultimate(2.0, 10.0, 0.0, 2.0)
    w = 2 * math.pi / pu
    assert w * 2 + math.atan(10 * w) == pytest.approx(math.pi)
    assert ku == pytest.approx(math.sqrt(1 + (10 * w) ** 2) / 2)
    assert ultimate(2.0, 10.0, 3.0, 0.0) is None


@pytest.mark.parametrize("rule, mode, expected", [
    ("ziegler_nichols", "P", (2.5, None, None)),
    ("ziegler_nichols", "PI", (2.25, 2 / 0.3, None)),
    ("ziegler_nichols", "PID", (3.0, 4.0, 1.0)),
    ("cohen_coon", "PI", (2.5 * (0.9 + 0.2 / 12), 2 * 30.6 / 13, None)),
    ("cohen_coon", "PID", (2.5 * (4 / 3 + 0.05), 2 * 33.2 / 14.6, 8 / 11.4)),
    ("simc", "PI", (1.25, 10.0, None))])
def test_tuning_rules(rule, mode, expected):
    v, _ = run(rule=rule, mode=mode)
    assert v["controller_gain"] == pytest.approx(expected[0])
    for name, value in zip(("integral_time", "derivative_time"), expected[1:]):
        assert v.get(name) == (None if value is None else pytest.approx(value))


def test_half_rule_and_series_form_for_two_time_constants():
    v, _ = run(second_time_constant=4.0, rule="simc", mode="PI")
    assert v["controller_gain"] == pytest.approx(12 / (2 * 8))
    v, _ = run(second_time_constant=4.0, rule="simc", mode="PID")
    f = 1 + 4 / 10
    assert v["controller_gain"] == pytest.approx(10 / (2 * 4) * f)
    assert v["integral_time"] == pytest.approx(10 * f)
    assert v["derivative_time"] == pytest.approx(4 / f)


def test_proportional_response_of_a_first_order_process_is_exact():
    v, r = run(dead_time=0, rule="manual", mode="P", controller_gain=1.5, duration=20)
    k = 1.5 * 2
    t = series(r, "time")
    assert series(r, "measured") == pytest.approx(k / (1 + k) * (1 - np.exp(-(1 + k) * t / 10)), abs=2e-3)
    assert v["offset"] == pytest.approx(1 / (1 + k))
    assert "gain_margin" not in v


def test_integral_action_removes_setpoint_and_load_offset():
    _, r = run(load_step=0.5, duration=240)
    y, u = series(r, "measured"), series(r, "controller")
    assert y[len(y) // 2 - 1] == pytest.approx(1, abs=1e-3)
    assert y[-1] == pytest.approx(1, abs=5e-3)
    assert u[-1] == pytest.approx(0.5 - 0.5, abs=5e-3)
    assert y.max() > 1.1


def test_simc_on_its_own_model_has_known_margins():
    # PI cancels the lag: L = e^{−θs}/(2θs) → gain margin π, phase margin 90° − 28.6°.
    gm, pm = margins(2.0, 10.0, 0.0, 2.0, 1.25, 10.0, 0.0)
    assert gm == pytest.approx(math.pi, rel=1e-3)
    assert pm == pytest.approx(90 - math.degrees(0.5), abs=0.1)
    v, _ = run()
    assert v["overshoot"] == pytest.approx(0.04, abs=0.015)  # Skogestad (2003): about 4 %


def test_stability_agrees_with_the_simulation():
    ku = ultimate(2.0, 10.0, 0.0, 2.0)[0]
    _, calm = run(rule="manual", mode="P", controller_gain=0.9 * ku, duration=300)
    _, wild = run(rule="manual", mode="P", controller_gain=1.1 * ku, duration=300)
    swing = lambda r, a, b: np.ptp(series(r, "measured")[a:b])  # noqa: E731
    assert swing(calm, 300, 400) < 0.5 * swing(calm, 0, 100)
    assert swing(wild, 300, 400) > 2 * swing(wild, 0, 100)
    assert "control_unstable" in [i["code"] for i in wild["issues"]]
    assert "control_unstable" not in [i["code"] for i in calm["issues"]]


def test_dead_time_delays_the_response():
    _, r = run(duration=40)
    t, y = series(r, "time"), series(r, "measured")
    assert np.all(y[t < 1.98] == 0) and y[t > 2.2][0] > 0


def test_limit_without_windup():
    _, r = run(output_limit=0.6, rule="ziegler_nichols", mode="PI", duration=200)
    assert np.abs(series(r, "controller")).max() <= 0.6
    assert series(r, "measured").max() < 1.35


def test_negative_gain_gets_a_negative_controller():
    v, r = run(gain=-2.0)
    assert v["controller_gain"] == pytest.approx(-1.25)
    assert series(r, "measured")[-1] == pytest.approx(1, abs=1e-3)


def test_messages():
    assert codes(dead_time=0, rule="ziegler_nichols") == ["control_dead_time"]
    assert codes(dead_time=0, rule="simc") == ["control_dead_time"]
    assert codes(rule="manual", mode="P", controller_gain=-1.0) == ["control_sign"]
    assert codes(rule="manual") == ["missing_spec"]
    assert codes(mode="PD") == ["invalid_option"]
    assert run(dead_time=0, rule="simc", closed_loop_time=3.0)[0]["controller_gain"] == pytest.approx(10 / 6)


def test_json():
    assert json.loads(control_json(json.dumps(LOOP)))["ok"]
