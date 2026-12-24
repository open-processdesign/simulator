"""Validation cases of single loops, tuning rules and the dynamic flowsheet with controllers (T850-T863).

The reference is never the engine's own step scheme. Linear loops are compared with the inverse Laplace transform of their transfer
functions, which knows dead times exactly; loops at a limit with SciPy's integration of the written-out equations; settings, margins and
integrated errors with published numbers:

- Skogestad and Grimholt, "The SIMC method for smooth PID controller tuning", chapter 5 of "PID Control in the Third Millennium",
  tables of margins, of IAE-optimal settings and example E2 (skoge.folk.ntnu.no/vgprosessregulering/papers-pensum/PIDbook-chapter5.pdf);
- F.-L. Lian, lecture CS4D "Ziegler-Nichols tuning", National Taiwan University, examples 4.8 and 4.9 (a heat exchanger);
- zeroandspan.com/process/pid-tuning-calculator, worked example of the reaction-curve rules.
"""

from __future__ import annotations

import copy
import functools
import json
import math

import numpy as np
import pytest

pytest.importorskip("thermo")

from scipy.integrate import solve_ivp  # noqa: E402
from scipy.optimize import fsolve  # noqa: E402

from opd_engine.control import _tune, margins, ultimate  # noqa: E402
from opd_engine.dynamics import _metrics  # noqa: E402
from opd_engine.runtime import control, dynamics, dynamics_json, simulate  # noqa: E402


def invert(Y, t, fastest, points=60000):
    """f(t) from its transform Y(s): the Bromwich integral by the midpoint rule on a line right of every pole."""
    c, top = 3 / max(t), 300 / fastest
    w = (np.arange(points) + 0.5) * top / points
    F = Y(c + 1j * w)
    return np.array([math.exp(c * x) / math.pi * float(np.sum((F * np.exp(1j * w * x)).real)) * top / points for x in t])


# ---- T850-T853: one loop
LOOP = {"gain": 2.0, "time_constant": 10.0, "dead_time": 2.0}
LAGS = {"gain": 1.5, "time_constant": 8.0, "second_time_constant": 3.0, "dead_time": 1.0}


def numbers(request):
    r = control(request)
    assert r["ok"], r["issues"]
    return {k: q["value"] for k, q in r["values"].items()}, r


def column(r, name):
    return np.array(r["columns"][name]["values"])


def transform_of(request, v, end):
    K, t1, t2, dead = (request.get(k, 0.0) for k in ("gain", "time_constant", "second_time_constant", "dead_time"))
    kc, ti, td = v["controller_gain"], v.get("integral_time", math.inf), v.get("derivative_time", 0.0)
    step, load = request.get("setpoint_step", 1.0), request.get("load_step", 0.0)

    def Y(s):
        G = K * np.exp(-dead * s) / ((t1 * s + 1) * (t2 * s + 1))
        pi = kc * (1 + (1 / (ti * s) if math.isfinite(ti) else 0))
        late = load * np.exp(-s * end / 2) if load else 0
        return G * (pi * step + late) / (1 + G * (pi + kc * td * s / (td / 10 * s + 1))) / s

    return Y


def miss(request):
    """Largest difference from the exact response, in setpoint steps."""
    v, r = numbers(request)
    t = column(r, "time")[::8]
    fastest = min(x for x in (request["time_constant"], request.get("second_time_constant"), request.get("dead_time")) if x)
    return np.abs(column(r, "measured")[::8] - invert(transform_of(request, v, column(r, "time")[-1]), t, fastest)).max()


@pytest.mark.parametrize("process", ["one lag", "two lags"])
@pytest.mark.parametrize("rule", ["ziegler_nichols", "ultimate", "cohen_coon", "simc"])
@pytest.mark.parametrize("mode", ["P", "PI", "PID"])
def test_response_against_the_transform(mode, rule, process):
    """Setpoint step, and for two lags a load step after it. The filtered derivative needs the finest steps, so its error is the largest."""
    request = {**(LOOP if process == "one lag" else {**LAGS, "load_step": 0.7}), "mode": mode, "rule": rule}
    assert miss(request) < (0.02 if mode == "PID" else 0.005)


@pytest.mark.parametrize("rule", ["ziegler_nichols", "cohen_coon", "simc"])
def test_smaller_steps_come_closer(rule, monkeypatch):
    request = {**LOOP, "mode": "PI", "rule": rule}
    fine = miss(request)
    monkeypatch.setattr("opd_engine.control._STEPS_MAX", 1000)
    assert miss(request) > 5 * fine


def test_unstable_loop_grows_as_the_transform_says():
    ku = ultimate(2.0, 10.0, 0.0, 2.0)[0]
    request = {**LOOP, "mode": "P", "rule": "manual", "controller_gain": 1.05 * ku, "duration": 60.0}
    assert miss(request) < 0.06  # swings of up to three setpoint steps
    assert [i["code"] for i in control(request)["issues"]] == ["control_unstable"]


@pytest.mark.parametrize("T, settings, setpoint, load", [
    (1.0, (0.55, 1.15), 2.083, None), (1.0, (0.54, 1.10), 2.084, 2.037), (8.0, (4.0, 8.0), 2.169, 2.00),
    (8.0, (3.33, 3.65), None, 1.135), (8.0, (3.47, 4.0), 3.096, 1.164), (1.0, (0.67, 1.33), 1.99, 1.99), (8.0, (4.17, 8.0), 2.14, 1.92)])
def test_published_integrated_errors(T, settings, setpoint, load):
    """Skogestad and Grimholt: IAE of e^(-s)/(Ts + 1) with the settings printed to two or three digits, for a unit step of setpoint or load."""
    base = {"gain": 1.0, "time_constant": T, "dead_time": 1.0, "mode": "PI", "rule": "manual", "controller_gain": settings[0], "integral_time": settings[1]}
    if setpoint:
        assert numbers({**base, "duration": 60.0})[0]["iae"] == pytest.approx(setpoint, rel=0.02)
    if load:
        assert numbers({**base, "setpoint_step": 0.0, "load_step": 1.0, "duration": 120.0})[0]["iae"] == pytest.approx(load, rel=0.02)


@pytest.mark.parametrize("T, ti, gm, pm", [(5.0, 5.0, 3.14, 61.4), (1e7, 8.0, 2.96, 46.9)])
def test_published_margins(T, ti, gm, pm):
    """SIMC with a closed-loop time equal to the dead time: a first-order and an integrating process (here a lag of 10^7 dead times)."""
    found = margins(1.0, T, 0.0, 1.0, 0.5 * T, ti, 0.0)
    assert found == (pytest.approx(gm, abs=0.006), pytest.approx(pm, abs=0.06))


@pytest.mark.parametrize("process, settings", [
    ({"gain": 0.994, "time_constant": 3.0, "dead_time": 1.67}, (0.904, 3.0, None)),
    ({"gain": 1.0, "time_constant": 2.5, "dead_time": 1.47}, (0.850, 2.5, None)),
    ({"gain": 1.0, "time_constant": 2.0, "second_time_constant": 1.2, "dead_time": 0.77}, (2.078, 3.2, 0.75))])
def test_published_simc_settings(process, settings):
    """Example E2. The PID controller is printed in series form, 1.299 (1 + 1/2s)(1 + 1.2s): the ideal form has the gain 1.299 (1 + 1.2/2)."""
    v, _ = numbers({**process, "rule": "simc", "mode": "PID" if settings[2] else "PI"})
    assert (v["controller_gain"], v["integral_time"], v.get("derivative_time")) == (
        pytest.approx(settings[0], abs=6e-4), pytest.approx(settings[1]), settings[2] and pytest.approx(settings[2]))


@pytest.mark.parametrize("closed_loop_time, integral", [(1.0, 10.0), (0.25, 9.0)])
def test_simc_with_a_chosen_speed(closed_loop_time, integral):
    """A load response is not left slow: the integral time is at most 4 (closed-loop time + dead time)."""
    v, _ = numbers({**LOOP, "rule": "simc", "mode": "PI", "closed_loop_time": closed_loop_time})
    assert v["controller_gain"] == pytest.approx(10 / (2 * (closed_loop_time + 2)))
    assert v["integral_time"] == pytest.approx(integral)


def test_simc_margins_do_not_depend_on_the_process():
    for T, dead in ((3.0, 0.5), (40.0, 10.0), (200.0, 30.0)):
        v, _ = numbers({"gain": 0.7, "time_constant": T, "dead_time": dead, "rule": "simc", "mode": "PI"})
        assert (v["gain_margin"], v["phase_margin"]) == (pytest.approx(math.pi, rel=2e-3), pytest.approx(90 - math.degrees(0.5), abs=0.1))


def test_published_reaction_curve_settings():
    """Example 4.8: slope 1/90 per second and a dead time of 13 s; a slope K/T is all that the rule needs."""
    steep = {"gain": 1.0, "time_constant": 90.0, "dead_time": 13.0, "rule": "ziegler_nichols"}
    assert numbers({**steep, "mode": "P"})[0]["controller_gain"] == pytest.approx(6.92, abs=0.005)
    pi = numbers({**steep, "mode": "PI"})[0]
    assert (pi["controller_gain"], pi["integral_time"]) == (pytest.approx(6.22, abs=0.012), pytest.approx(43.3, abs=0.05))


def test_published_ultimate_gain_settings(monkeypatch):
    """Example 4.9: oscillation at the gain 15.3 with a period of 42 s."""
    monkeypatch.setattr("opd_engine.control.ultimate", lambda *_: (15.3, 42.0))
    assert _tune("ultimate", "P", 1.0, 1.0, 0.0, 1.0, {})[0] == pytest.approx(7.65)
    assert _tune("ultimate", "PI", 1.0, 1.0, 0.0, 1.0, {})[:2] == (pytest.approx(6.885), pytest.approx(35.0))


@pytest.mark.parametrize("rule, settings", [("ziegler_nichols", (3.00, 20.0, 5.0)), ("cohen_coon", (3.46, 22.7, 3.5))])
def test_worked_example_of_the_reaction_curve_rules(rule, settings):
    v, _ = numbers({"gain": 2.0, "time_constant": 50.0, "dead_time": 10.0, "mode": "PID", "rule": rule})
    assert [v[k] for k in ("controller_gain", "integral_time", "derivative_time")] == [pytest.approx(x, abs=0.05) for x in settings]


@pytest.mark.parametrize("ratio", [0.1, 0.2, 0.5])
def test_cohen_and_coon_aim_at_quarter_decay(ratio):
    """What the rule was made for: the slowest oscillation of the proportional loop shrinks to about a quarter in each period."""
    v, _ = numbers({"gain": 1.0, "time_constant": 1.0, "dead_time": ratio, "mode": "P", "rule": "cohen_coon"})

    def characteristic(x):
        s = complex(x[0], x[1])
        z = s + 1 + v["controller_gain"] * np.exp(-ratio * s)
        return [z.real, z.imag]

    a, w = fsolve(characteristic, [-0.5 / ratio, 1.5 / ratio], xtol=1e-12)
    assert np.hypot(*characteristic([a, w])) < 1e-9
    assert math.exp(2 * math.pi * a / abs(w)) == pytest.approx(0.25, abs=0.03)


@pytest.mark.parametrize("rule", ["ziegler_nichols", "cohen_coon", "simc"])
def test_settings_scale_with_gain_and_time(rule):
    """Another unit of time or of the measured value changes nothing but the units of the settings."""
    first = numbers({**LOOP, "mode": "PID", "rule": rule})[0]
    other = numbers({"gain": 2.0 * 5, "time_constant": 600.0, "dead_time": 120.0, "mode": "PID", "rule": rule})[0]
    assert other["controller_gain"] * 5 == pytest.approx(first["controller_gain"])
    assert other["integral_time"] == pytest.approx(60 * first["integral_time"])
    assert (other["gain_margin"], other["overshoot"]) == (pytest.approx(first["gain_margin"], rel=1e-3), pytest.approx(first["overshoot"], rel=1e-3))
    assert other["iae"] == pytest.approx(60 * first["iae"], rel=1e-3)


@pytest.mark.parametrize("rule", ["ziegler_nichols", "ultimate", "cohen_coon", "simc"])
def test_no_dead_time_no_rule(rule):
    r = control({"gain": 1.0, "time_constant": 5.0, "rule": rule, "mode": "PI"})
    assert not r["ok"] and [i["code"] for i in r["issues"]] == ["control_dead_time"]


@pytest.mark.parametrize("rule", ["ziegler_nichols", "cohen_coon", "simc"])
def test_margin_is_where_the_loop_starts_to_swing(rule):
    """The gain margin read from the frequency response, tried out: 3 % below it the swings shrink, 3 % above they grow."""
    v, _ = numbers({**LOOP, "mode": "PI", "rule": rule})
    swings = []
    for share in (0.97, 1.03):
        _, r = numbers({**LOOP, "mode": "PI", "rule": "manual", "controller_gain": share * v["gain_margin"] * v["controller_gain"],
                        "integral_time": v["integral_time"], "duration": 200.0})
        y = column(r, "measured")
        swings.append(np.ptp(y[300:]) / np.ptp(y[100:200]))
    assert swings[0] < 0.9 and swings[1] > 1.1


def test_loop_without_dead_time_is_a_second_order_system():
    """PI on one lag: damping and frequency follow from the settings, and with them the response to a load."""
    K, T, kc, ti = 2.0, 10.0, 1.0, 2.0
    _, r = numbers({"gain": K, "time_constant": T, "mode": "PI", "rule": "manual", "controller_gain": kc, "integral_time": ti,
                    "setpoint_step": 0.0, "load_step": 1.0, "duration": 100.0})
    wn = math.sqrt(K * kc / (T * ti))
    zeta = (1 + K * kc) / (2 * wn * T)
    wd = wn * math.sqrt(1 - zeta**2)
    t = column(r, "time") - 50.0
    exact = np.where(t > 0, K / (T * wd) * np.exp(-zeta * wn * t) * np.sin(wd * t), 0.0)
    assert column(r, "measured") == pytest.approx(exact, abs=3e-3)


# ---- T854-T863: a flowsheet that is linear in its flows. A and B enter mixer M, which leads through vessel s1 (20 s) to mixer N; D joins
# there, and vessel s2 (100 s) follows.
def q(value, unit):
    return {"value": value, "unit": unit}


def var(id_, field="molar_flow"):
    return {"kind": "stream", "id": id_, "field": field}


def feed(flow, T=300.0):
    return {"temperature": q(T, "K"), "pressure": q(101325.0, "Pa"), "molar_flow": q(flow, "mol/s"), "mole_fractions": {"w": 1.0}}


def line(id_, start, end, port="in", **more):
    a, _, b = start.partition(".")
    return {"id": id_, "from": {"unit": a, "port": b or "out"}, "to": {"unit": end, "port": port}, **more}


def document(units, streams):
    return {"format": "opd-flowsheet", "version": "0.1", "name": "linear", "components": [{"id": "w", "name": "Water", "cas": "7732-18-5", "formula": "H2O"}],
            "thermo": {"package": "IDEAL"}, "units": units, "streams": streams}


PLANT = document([{"id": x, "type": "feed"} for x in "ABD"] + [{"id": "M", "type": "mixer"}, {"id": "N", "type": "mixer"}, {"id": "P", "type": "product"}],
                 [line("a", "A", "M", "in1", state=feed(50.0)), line("b", "B", "M", "in2", state=feed(30.0)), line("s1", "M", "N", "in1"),
                  line("d", "D", "N", "in2", state=feed(20.0)), line("s2", "N", "P")])
START = {"a": 50.0, "b": 30.0, "d": 20.0, "s1": 80.0, "s2": 100.0}
VESSELS = [{"stream": "s1", "residence_time": 20.0}, {"stream": "s2", "residence_time": 100.0}]
PI = {"measure": var("s2"), "manipulate": var("a"), "gain": 3.0, "integral_time": 80.0}
CASCADE = {"measure": var("s1"), "manipulate": var("a"), "gain": 4.0, "integral_time": 20.0,
           "master": {"measure": var("s2"), "gain": 2.0, "integral_time": 100.0}}
AHEAD = {"measure": var("s2"), "manipulate": var("a"), "gain": 0.0, "feedforward": {"measure": var("d"), "gain": -1.0}}
FIRST = {"manipulate": var("a"), "signal_low": 0.0, "signal_high": 0.5, "value_low": 40.0, "value_high": 60.0}
SECOND = {"manipulate": var("b"), "signal_low": 0.5, "signal_high": 1.0, "value_low": 30.0, "value_high": 50.0}
SPLIT = {"measure": var("s2"), "ranges": [FIRST, SECOND], "gain": 0.075, "integral_time": 80.0}  # 40 mol/s for the whole signal
LOOPS = {
    "no controller": None,
    "PI": PI, "P": {**PI, "integral_time": None}, "slow PI": {**PI, "gain": 1.0, "integral_time": 200.0},
    "cascade": CASCADE, "P in P": {**CASCADE, "integral_time": None, "master": {"measure": var("s2"), "gain": 2.0}},
    "hard cascade": {**CASCADE, "gain": 5.0},
    "feedforward": AHEAD, "half feedforward": {**AHEAD, "feedforward": {"measure": var("d"), "gain": -0.5}},
    "feedforward and PI": {**PI, "feedforward": {"measure": var("d"), "gain": -1.0}},
    "split": SPLIT, "split P": {**SPLIT, "integral_time": None},
    "slow actuator": {**PI, "gain": 1.5, "actuator_time": 30.0}, "slower actuator": {**PI, "gain": 1.0, "actuator_time": 60.0},
    "slow sensor": {**PI, "gain": 1.5, "measurement_time": 30.0}, "late sensor": {**PI, "gain": 1.5, "measurement_delay": 24.0},
    "slow and late sensor": {**PI, "gain": 1.0, "integral_time": 120.0, "measurement_time": 20.0, "measurement_delay": 36.0},
}


def lag(tau, s):
    return 1 / (tau * s + 1)


def pi(c, s):
    return c["gain"] * (1 + (1 / (c["integral_time"] * s) if c.get("integral_time") else 0))


def transform(name, disturbance, size, output):
    """Deviation of one stream after a step of feed `disturbance`, with every element of the loop as its transfer function."""
    c = LOOPS[name]

    def Y(s):
        G1, G2 = lag(20.0, s), lag(100.0, s)
        b, d = (size / s if disturbance == x else 0 for x in "bd")
        if c is None:
            K1 = K2 = ahead = 0
        elif "master" in c:  # u = C1 (C2 (0 - s2) - s1)
            K1 = pi(c, s)
            K2, ahead = K1 * pi(c["master"], s), 0
        else:
            unit = 40.0 if c.get("ranges") else 1.0
            moving = lag(c.get("actuator_time", 0.0), s)
            K1, K2 = 0, unit * pi(c, s) * moving * lag(c.get("measurement_time", 0.0), s) * np.exp(-c.get("measurement_delay", 0.0) * s)
            ahead = c.get("feedforward", {}).get("gain", 0.0) * moving
        # s1 = G1 (u + b), s2 = G2 (s1 + d), u = -K1 s1 - K2 s2 + ahead d
        s2 = G2 * (G1 * (b + ahead * d) / (1 + K1 * G1) + d) / (1 + K2 * G1 * G2 / (1 + K1 * G1))
        s1 = G1 * (b + ahead * d - K2 * s2) / (1 + K1 * G1)
        return {"s1": s1, "s2": s2, "u": -K1 * s1 - K2 * s2 + ahead * d}[output]

    return Y


@functools.lru_cache(maxsize=None)
def _run(text):
    return dynamics(PLANT, json.loads(text))


def ask(name=None, disturbance="d", size=6.0, steps=150, duration=600.0, **more):
    controllers = [LOOPS[name]] if name and LOOPS[name] else []
    return {"vessels": VESSELS, "changes": [{"variable": var(disturbance), "value": START[disturbance] + size}], "controllers": controllers,
            "outputs": [var("s1"), var("s2")], "duration": duration, "steps": steps, **more}


def run(name=None, **more):
    r = _run(json.dumps(ask(name, **more), sort_keys=True))
    assert r["ok"] and not r["issues"], r["issues"]
    return r


def col(r, name):
    return np.array(r["columns"][name]["values"])


def error(name, disturbance, size, steps, duration=600.0):
    r = run(name, disturbance=disturbance, size=size, steps=steps, duration=duration)
    t = col(r, "time")[steps // 50::steps // 50]
    return max(np.abs(col(r, f"output_{k}")[steps // 50::steps // 50] - START[s] - invert(transform(name, disturbance, size, s), t, 10.0)).max()
               for k, s in enumerate(("s1", "s2")))


@pytest.mark.parametrize("disturbance, size", [("d", 6.0), ("b", -8.0)])
@pytest.mark.parametrize("name", LOOPS)
def test_flowsheet_against_the_transform(name, disturbance, size):
    """A controller of the flowsheet acts once per step on the last value, so its first move comes one step late: at steps of 6 s the
    faster vessel is off by up to 12 % of the disturbance for a moment, and by next to nothing without a controller."""
    if disturbance == "b" and "split" in name:
        disturbance, size = "d", -8.0  # the loop moves feed B itself
    assert error(name, disturbance, size, 200, 1200.0 if disturbance == "d" else 600.0) < (0.02 if name == "no controller" else 0.13 * abs(size))


@pytest.mark.parametrize("name", LOOPS)
def test_smaller_steps_of_the_flowsheet_come_closer(name):
    """The error falls in proportion to the step with a controller and faster without one."""
    step = ("d", 6.0) if "split" in name else ("b", -8.0)
    assert error(name, *step, 100) > 1.7 * error(name, *step, 200)


@pytest.mark.parametrize("name", LOOPS)
def test_vessels_keep_the_material(name):
    """What a vessel holds is its residence time times its outflow; the feeds minus the outflow must give the change."""
    r = run(name, duration=1200.0, steps=200)
    t, s1, s2 = col(r, "time"), col(r, "output_0"), col(r, "output_1")
    dt = t[1]
    c = LOOPS[name]
    fed = 80.0 * np.ones(len(t) - 1)
    if c is not None:
        fed += (col(r, "range_0_0") + col(r, "range_0_1") - 80.0 if c.get("ranges") else col(r, "manipulated_0") - 50.0)[:-1]
    held = 20.0 * (s1 - s1[0]) + 100.0 * (s2 - s2[0])
    out = np.concatenate([[0.0], np.cumsum((s2[1:] + s2[:-1]) / 2 * dt)])
    balance = np.concatenate([[0.0], np.cumsum((fed + 26.0) * dt)]) - out - held
    assert np.abs(balance).max() < 1e-4 * out[-1]


@pytest.mark.parametrize("name", LOOPS)
def test_flowsheet_ends_where_the_steady_solver_is(name):
    """The last inputs of a long run, given to the steady solver, give the last outputs."""
    r = run(name, duration=1200.0, steps=200)
    doc = copy.deepcopy(PLANT)
    flows = {s["id"]: s["state"]["molar_flow"] for s in doc["streams"] if "state" in s}
    flows["d"]["value"] = 26.0
    c = LOOPS[name]
    if c is not None:
        for k, item in enumerate(c.get("ranges") or [c]):
            flows[item["manipulate"]["id"]]["value"] = col(r, f"range_0_{k}" if c.get("ranges") else "manipulated_0")[-1]
    found = simulate(doc)["document"]["results"]["streams"]
    assert [col(r, "output_0")[-1], col(r, "output_1")[-1]] == [pytest.approx(found[s]["molar_flow"]["value"], abs=0.05) for s in ("s1", "s2")]


@pytest.mark.parametrize("name", ["no controller", "PI", "cascade", "feedforward and PI", "split", "slow actuator", "slow and late sensor"])
def test_flowsheet_run_repeats(name):
    request = ask(name, steps=100)
    first = dynamics(PLANT, request)
    assert first == dynamics(PLANT, request) and first == json.loads(dynamics_json(json.dumps(PLANT), json.dumps(request)))


@pytest.mark.parametrize("tau", [20.0, 100.0])
def test_hold_up_of_the_first_order(tau):
    """One vessel, a step at a chosen time: 63.2 % of the change after one residence time."""
    r = dynamics(PLANT, ask(changes=[{"variable": var("a"), "value": 65.0, "time": 60.0}], vessels=[{"stream": "s1", "residence_time": tau}]))
    t = col(r, "time")
    assert col(r, "output_0") == pytest.approx(80 + 15 * np.where(t > 60, 1 - np.exp(-(t - 60) / tau), 0.0), rel=1e-9)


def test_hold_up_of_heat():
    """Equal flows of hot and cold water: the enthalpy of the outflow lags, so the temperature passes half of its way when the enthalpy does."""
    r = dynamics(PLANT, ask(changes=[{"variable": var("a", "temperature"), "value": 340.0}], vessels=[VESSELS[0]],
                            outputs=[var("s1", "temperature"), var("s1", "molar_enthalpy")], duration=200.0, steps=50))
    assert r["ok"], r["issues"]
    t, T, h = col(r, "time"), col(r, "output_0"), col(r, "output_1")
    assert h == pytest.approx(h[0] + (h[-1] - h[0]) / (1 - math.exp(-10)) * (1 - np.exp(-t / 20)), abs=1e-3 * abs(h[-1] - h[0]))
    doc = copy.deepcopy(PLANT)
    doc["streams"][0]["state"]["temperature"]["value"] = 340.0
    assert T[-1] == pytest.approx(simulate(doc)["document"]["results"]["streams"]["s1"]["temperature"]["value"], abs=0.01)


RECYCLE = document([{"id": "A", "type": "feed"}, {"id": "M", "type": "mixer"}, {"id": "K", "type": "splitter", "specs": {"split_out1": q(0.4, "1")}},
                    {"id": "P", "type": "product"}],
                   [line("a", "A", "M", "in1", state=feed(50.0)), line("m", "M", "K"), line("p", "K.out1", "P"), line("r", "K.out2", "M", "in2")])


@pytest.mark.parametrize("target", [60.0, 35.0])
def test_recycle_makes_a_vessel_slower(target):
    """60 % of the flow returns through a vessel of 40 s: tau dr/dt = 0.6 (a + r) - r, so the lag is 40/0.4 = 100 s and r ends at 1.5 a."""
    r = dynamics(RECYCLE, {"vessels": [{"stream": "r", "residence_time": 40.0}], "changes": [{"variable": var("a"), "value": target}],
                           "outputs": [var("r"), var("p")], "duration": 500.0, "steps": 100})
    assert r["ok"] and not r["issues"], r["issues"]
    exact = 1.5 * (target + (50.0 - target) * np.exp(-col(r, "time") / 100))
    assert col(r, "output_0") == pytest.approx(exact, abs=0.02)
    assert col(r, "output_1")[1:] == pytest.approx(0.4 * (target + exact[1:]), abs=0.02)


def held_by_scipy(controller, d, end, low, high, to_flow):
    """PI loop on the plant with an output that stops at its limits, integrated by SciPy; the integral waits at a limit."""
    k, ti, u0 = controller["gain"], controller["integral_time"], controller["u0"]

    def signal(x):
        raw = u0 + k * (100.0 - x[1]) + x[2]
        return raw, min(max(raw, low), high)

    def rates(t, x):
        raw, u = signal(x)
        push = k / ti * (100.0 - x[1])
        return [(to_flow(u) - x[0]) / 20, (x[0] + d - x[1]) / 100, push if raw == u or (raw - u) * push < 0 else 0.0]

    return solve_ivp(rates, (0, end), [80.0, 100.0, 0.0], max_step=0.5, rtol=1e-8, atol=1e-8, dense_output=True)


@pytest.mark.parametrize("limit, size", [("upper", -15.0), ("lower", 15.0)])
def test_controller_at_its_limit(limit, size):
    """The feed can give 8 mol/s of the 15 that are missing: the rest stays as an offset."""
    low, high = (42.0, math.inf) if limit == "lower" else (-math.inf, 58.0)
    c = {**PI, limit: 42.0 if limit == "lower" else 58.0}
    r = run(size=size, controllers=[c])
    x = held_by_scipy({**PI, "u0": 50.0}, 20.0 + size, 600.0, low, high, lambda u: u + 30.0).sol(col(r, "time"))
    assert col(r, "output_1") == pytest.approx(x[1], abs=0.25)
    assert col(r, "manipulated_0")[-1] == c[limit]
    assert col(r, "output_1")[-1] == pytest.approx(100 + size - math.copysign(8.0, size), abs=0.05)


def test_controller_leaves_its_limit_without_wind_up():
    """After a while at the limit the disturbance goes away: SciPy with a waiting integral and the engine come back together."""
    c = {**PI, "upper": 58.0}
    changes = [{"variable": var("d"), "value": 5.0}, {"variable": var("d"), "value": 20.0, "time": 400.0}]
    r = run(controllers=[c], changes=changes, duration=1200.0, steps=300)
    x1 = held_by_scipy({**PI, "u0": 50.0}, 5.0, 400.0, -math.inf, 58.0, lambda u: u + 30.0)

    def back(t, x):
        raw = 50.0 + 3.0 * (100.0 - x[1]) + x[2]
        push = 3.0 / 80.0 * (100.0 - x[1])
        return [(min(raw, 58.0) + 30 - x[0]) / 20, (x[0] + 20 - x[1]) / 100, push if raw <= 58.0 or push < 0 else 0.0]

    x2 = solve_ivp(back, (400, 1200), x1.y[:, -1], max_step=0.5, rtol=1e-8, atol=1e-8, dense_output=True)
    t = col(r, "time")
    exact = np.where(t <= 400, x1.sol(np.minimum(t, 400))[1], x2.sol(np.maximum(t, 400))[1])
    assert col(r, "output_1") == pytest.approx(exact, abs=0.4)
    assert col(r, "output_1").max() < 104.5


# ---- cascade and feedforward
def deviation(name, disturbance):
    return next(m["max_deviation"]["value"] for m in run(name, disturbance=disturbance, size=-8.0)["metrics"][1:])


def test_cascade_stops_an_inner_disturbance():
    """What a cascade is for: a disturbance inside the inner loop hardly reaches the outer value; the exact ratio is that of the transforms."""
    t = np.linspace(5, 600, 200)
    exact = [np.abs(invert(transform(n, "b", -8.0, "s2"), t, 10.0)).max() for n in ("cascade", "P")]
    assert deviation("cascade", "b") / deviation("P", "b") == pytest.approx(exact[0] / exact[1], rel=0.15)
    assert deviation("cascade", "b") < 0.6 * deviation("P", "b")


def test_cascade_setpoint_stays_in_its_limits():
    c = {**CASCADE, "master": {**CASCADE["master"], "lower": 78.0, "upper": 82.0}}
    inner = col(run(size=-10.0, controllers=[c]), "setpoint_0")
    assert inner[0] == 80.0 and inner.max() == 82.0


@pytest.mark.parametrize("change", [{"setpoint": 81.0}, {"master": {**CASCADE["master"], "lower": 90.0, "upper": 80.0}},
                                    {"master": {**CASCADE["master"], "measure": var("nope")}}])
def test_cascades_that_are_refused(change):
    r = dynamics(PLANT, ask(controllers=[{**CASCADE, **change}]))
    assert not r["ok"] and [i["code"] for i in r["issues"]] == ["dynamics_request"]


def test_feedforward_leaves_the_part_it_does_not_measure():
    """Final offsets: none with the full gain, half of the disturbance with half of it, all of another disturbance."""
    ends = [col(run(n, disturbance=d, size=6.0, duration=2400.0, steps=300), "output_1")[-1] - 100
            for n, d in (("feedforward", "d"), ("half feedforward", "d"), ("feedforward", "b"))]
    assert ends == pytest.approx([0.0, 3.0, 6.0], abs=1e-3)


def test_feedforward_stops_at_the_limit():
    r = run(size=20.0, controllers=[{**AHEAD, "lower": 35.0}], duration=2400.0, steps=300)
    assert col(r, "manipulated_0")[1:] == pytest.approx(35.0)
    assert col(r, "output_1")[-1] == pytest.approx(105.0, abs=1e-3)


def test_feedforward_measures_a_real_stream():
    r = dynamics(PLANT, ask(controllers=[{**AHEAD, "feedforward": {"measure": var("nope"), "gain": 1.0}}]))
    assert not r["ok"]


# ---- split range
def split_flow(second):
    def flow(signal):
        return 40 + 40 * min(max(signal, 0), 0.5) + 30 + second * min(max(signal - 0.5, 0), 0.5)
    return flow


@pytest.mark.parametrize("top", [50.0, 40.0])
def test_split_range_against_scipy(top):
    """The second feed takes over at half of the signal; with half of its span the loop has half of its gain there."""
    c = {**SPLIT, "ranges": [FIRST, {**SECOND, "value_high": top}]}
    r = run(size=-15.0, controllers=[c], duration=900.0, steps=225)
    x = held_by_scipy({"gain": 0.075, "integral_time": 80.0, "u0": 0.25}, 5.0, 900.0, 0.0, 1.0, split_flow((top - 30) * 2)).sol(col(r, "time"))
    assert col(r, "output_1") == pytest.approx(x[1], abs=0.4)
    signal, a, b = col(r, "manipulated_0"), col(r, "range_0_0"), col(r, "range_0_1")
    assert signal.max() > 0.55
    assert a == pytest.approx(40 + 40 * np.minimum(signal, 0.5)) and b == pytest.approx(30 + (top - 30) * 2 * np.maximum(signal - 0.5, 0))


def test_split_range_with_a_gap():
    """Between 0.4 and 0.6 nothing moves."""
    c = {**SPLIT, "ranges": [{**FIRST, "signal_high": 0.4}, {**SECOND, "signal_low": 0.6}]}
    r = run(size=-15.0, controllers=[c])
    signal = col(r, "manipulated_0")
    gap = (signal > 0.4) & (signal < 0.6)
    assert gap.any() and np.all(col(r, "range_0_0")[gap] == 60.0) and np.all(col(r, "range_0_1")[gap] == 30.0)


def test_split_range_at_the_end_of_both():
    """19 mol/s are missing and the feeds have 10 and 5 to give: 4 remain."""
    r = run(size=-19.0, controllers=[{**SPLIT, "ranges": [FIRST, {**SECOND, "value_high": 35.0}]}], duration=2400.0, steps=300)
    assert col(r, "manipulated_0").max() == 1.0
    assert col(r, "output_1")[-1] == pytest.approx(100 - 19 + 10 + 5, abs=0.01)


@pytest.mark.parametrize("ranges", [[FIRST], [FIRST, {**SECOND, "value_high": 30.0}], [FIRST, {**SECOND, "signal_low": 1.0}], [FIRST, {**SECOND, "value_low": 35.0}]])
def test_split_ranges_that_are_refused(ranges):
    r = dynamics(PLANT, ask(controllers=[{**SPLIT, "ranges": ranges}]))
    assert not r["ok"] and [i["code"] for i in r["issues"]] == ["dynamics_request"]


# ---- actuator and sensor by themselves
@pytest.mark.parametrize("tau", [15.0, 60.0])
def test_actuator_follows_with_its_lag(tau):
    """An order that steps by -6 one step after the start: the feed goes there with the actuator's time constant."""
    r = run(controllers=[{**AHEAD, "actuator_time": tau}])
    t = col(r, "time")
    assert col(r, "manipulated_0") == pytest.approx(50 - 6 * (1 - np.exp(-t / tau)), rel=1e-9)


@pytest.mark.parametrize("rate", [0.05, 0.2])
def test_actuator_moves_no_faster_than_its_rate(rate):
    r = run(controllers=[{**AHEAD, "rate_limit": rate}])
    assert col(r, "manipulated_0") == pytest.approx(np.maximum(50 - rate * col(r, "time"), 44.0), rel=1e-9)


def test_actuator_with_lag_and_rate():
    """At the rate limit until the lag alone would be slower: (command - u)/tau = rate."""
    r = run(controllers=[{**AHEAD, "rate_limit": 0.05, "actuator_time": 60.0}], steps=300)
    t = col(r, "time")
    switch = (6.0 - 0.05 * 60.0) / 0.05
    exact = np.where(t < switch, 50 - 0.05 * t, 44 + 3.0 * np.exp(-(t - switch) / 60))
    assert col(r, "manipulated_0") == pytest.approx(exact, abs=0.05)


@pytest.mark.parametrize("change", [{"actuator_time": 0.0}, {"rate_limit": -1.0}])
def test_actuators_that_are_refused(change):
    assert not dynamics(PLANT, ask(controllers=[{**PI, **change}]))["ok"]


def watching(**sensor):
    return {**PI, "gain": 0.0, "integral_time": None, **sensor}


@pytest.mark.parametrize("sensor", [{"measurement_time": 30.0}, {"measurement_delay": 40.0}, {"measurement_time": 50.0, "measurement_delay": 20.0}])
def test_sensor_shows_the_value_late(sensor):
    """The controller only looks: the shown value is that of the transfer function of vessels, dead time and sensor."""
    r = run(controllers=[watching(**sensor)], steps=300)
    t = col(r, "time")[::10]

    def Y(s):
        return lag(100.0, s) * lag(sensor.get("measurement_time", 0.0), s) * np.exp(-s * sensor.get("measurement_delay", 0.0)) * 6 / s

    assert col(r, "measured_0")[::10][1:] == pytest.approx(100 + invert(Y, t, 10.0)[1:], abs=0.06)


def test_sensor_error_falls_with_the_step():
    exact = 100 + 6 * (1 - 1 / 0.7 * math.exp(-1.2) + 0.3 / 0.7 * math.exp(-4.0))  # two lags of 100 and 30 s after 120 s
    found = [np.interp(120.0, col(r, "time"), col(r, "measured_0")) for r in
             (run(controllers=[watching(measurement_time=30.0)], steps=n) for n in (60, 180))]
    assert abs(found[0] - exact) > 2.5 * abs(found[1] - exact)


def test_sensor_delay_longer_than_the_run_is_refused():
    assert not dynamics(PLANT, ask(controllers=[watching(measurement_delay=700.0)]))["ok"]


# ---- start-up and shut-down
def after_ramps(points, tau, t):
    """First-order lag behind a feed that goes from point to point (time, flow) on straight lines."""
    out = []
    for x in t:
        y = points[0][1]
        for (t0, f0), (t1, f1) in zip(points, points[1:] + [(math.inf, points[-1][1])]):
            if x <= t0:
                break
            h = min(x, t1) - t0
            slope = (f1 - f0) / (t1 - t0)
            y = f0 + slope * (h - tau) + (y - f0 + slope * tau) * math.exp(-h / tau)
        out.append(y)
    return np.array(out)


def ramps(points, feed_="a"):
    return [{"variable": var(feed_), "value": f1, "time": t0, "ramp": t1 - t0} for (t0, _), (t1, f1) in zip(points, points[1:]) if t1 > t0]


SCHEDULES = {
    "start-up": [(0.0, 50.0), (120.0, 50.0), (360.0, 170.0)],
    "shut-down": [(0.0, 50.0), (60.0, 50.0), (300.0, 2.0)],
    "up, hold, down": [(0.0, 50.0), (100.0, 150.0), (300.0, 150.0), (400.0, 20.0)],
    "in stages": [(0.0, 50.0), (100.0, 70.0), (152.0, 70.0), (252.0, 110.0), (300.0, 110.0), (420.0, 90.0)],
}


@pytest.mark.parametrize("name", SCHEDULES)
def test_ramps_of_a_schedule(name):
    points = SCHEDULES[name]
    r = run(changes=[c for c in ramps(points)], steps=150)
    assert col(r, "output_0") == pytest.approx(30 + after_ramps(points, 20.0, col(r, "time")), rel=1e-6)


def test_two_feeds_ramp_at_once():
    a, b = [(0.0, 50.0), (200.0, 90.0)], [(0.0, 30.0), (100.0, 30.0), (400.0, 6.0)]
    r = run(changes=ramps(a) + ramps(b, "b"))
    t = col(r, "time")
    assert col(r, "output_0") == pytest.approx(after_ramps(a, 20.0, t) + after_ramps(b, 20.0, t), rel=1e-6)


def test_ramp_between_two_steps():
    """Ramps that begin and end inside a step cost a little accuracy, less with smaller steps."""
    points = [(0.0, 50.0), (33.0, 50.0), (157.0, 95.0)]
    misses = []
    for steps in (100, 300):
        r = run(changes=ramps(points), steps=steps)
        misses.append(np.abs(col(r, "output_0") - 30 - after_ramps(points, 20.0, col(r, "time"))).max())
    assert misses[0] < 0.8 and misses[1] < misses[0]


def test_ramp_keeps_the_material():
    points = SCHEDULES["up, hold, down"]
    r = run(changes=ramps(points))
    t, s1, s2 = col(r, "time"), col(r, "output_0"), col(r, "output_1")
    fed = np.trapezoid(np.interp(t, *zip(*points)), t) + 50.0 * t[-1]
    assert fed - np.trapezoid(s2, t) - 20 * (s1[-1] - s1[0]) - 100 * (s2[-1] - s2[0]) == pytest.approx(0, abs=2e-4 * fed)


def test_shut_down_to_nothing_is_reported():
    """A vessel without any inflow has no composition: the run stops there and says when."""
    doc = document([{"id": "A", "type": "feed"}, {"id": "V", "type": "mixer"}, {"id": "P", "type": "product"}],
                   [line("a", "A", "V", "in1", state=feed(50.0)), line("s1", "V", "P")])
    r = dynamics(doc, {"vessels": [{"stream": "s1", "residence_time": 20.0}], "changes": [{"variable": var("a"), "value": 0.0, "ramp": 100.0}],
                       "outputs": [var("s1")], "duration": 200.0, "steps": 50})
    assert r["ok"] and [i["code"] for i in r["issues"]] == ["dynamics_stopped"]
    assert 90 <= r["issues"][0]["params"]["time"] <= 104


# ---- response measures
def measured(y, end, setpoint=None, n=20000, first=0.0):
    t = np.linspace(0, end, n + 1)
    values = [float(v) for v in y(t)]
    reference = [values[-1] if setpoint is None else setpoint] * len(values)
    return _metrics(list(t), values, reference, first, first, "K")


@pytest.mark.parametrize("zeta", [0.2, 0.4, 0.7])
def test_measures_of_a_second_order_response(zeta):
    """Overshoot exp(-pi zeta/sqrt(1 - zeta^2)); the time to settle is the last crossing of the 2 % band, found here on the formula itself."""
    wd = math.sqrt(1 - zeta**2)

    def y(t):
        return 300 + 10 * (1 - np.exp(-zeta * t) * (np.cos(wd * t) + zeta / wd * np.sin(wd * t)))

    m = measured(y, 100.0, 310.0)
    assert m["overshoot"]["value"] == pytest.approx(math.exp(-math.pi * zeta / wd), rel=1e-4)
    assert m["max_deviation"]["value"] == pytest.approx(10 * (1 + math.exp(-math.pi * zeta / wd)), rel=1e-4)
    fine = np.linspace(0, 100, 2_000_001)
    band = 0.02 * m["max_deviation"]["value"]
    assert m["settling_time"]["value"] == pytest.approx(fine[np.nonzero(np.abs(y(fine) - 310) > band)[0][-1]], abs=0.006)


def test_integrated_error_of_an_oscillation():
    """|e| = 10 e^(-a t) |cos w t| over many swings: the sum of its half waves in closed form."""
    a, w = 0.1, 2.0
    m = measured(lambda t: 300 - 10 * np.exp(-a * t) * np.cos(w * t), 200.0, 300.0)
    half = math.exp(-a * math.pi / w)
    first = (a + w * math.exp(-a * math.pi / (2 * w))) / (a**2 + w**2)
    wave = w * (1 + half) / (a**2 + w**2) * math.exp(-a * math.pi / (2 * w))
    assert m["iae"]["value"] == pytest.approx(10 * (first + wave / (1 - half)), rel=1e-5)


def test_integrated_error_falls_in_with_the_step():
    exact = 10 * 5.0 * (1 - math.exp(-20.0))
    errors = [abs(measured(lambda t: 310 - 10 * np.exp(-t / 5.0), 100.0, 310.0, n)["iae"]["value"] - exact) for n in (50, 100, 200)]
    assert errors[0] > 3.5 * errors[1] > 12 * errors[2]


def test_value_that_comes_back_has_no_overshoot():
    m = measured(lambda t: 300 + 5 * t * np.exp(-t), 30.0, 300.0)
    assert m["overshoot"] is None
    assert (m["max_deviation"]["value"], m["iae"]["value"]) == (pytest.approx(5 / math.e, rel=1e-4), pytest.approx(5.0, rel=1e-4))


def test_measures_of_a_loop():
    """The measures of the controlled flowsheet against those of the transform."""
    r = run("slow PI", steps=300, duration=1200.0)
    t = np.linspace(2, 1200, 600)
    y = invert(transform("slow PI", "d", 6.0, "s2"), t, 10.0)
    m = r["metrics"][1]
    assert m["max_deviation"]["value"] == pytest.approx(np.abs(y).max(), rel=0.02)
    assert m["iae"]["value"] == pytest.approx(np.trapezoid(np.abs(y), t), rel=0.02)
    assert m["overshoot"] is None


# ---- time series
@pytest.mark.parametrize("duration, steps", [(600.0, 150), (1.0, 10), (86400.0, 1000)])
def test_time_grid(duration, steps):
    """Equal steps from zero to the end, and a row of every column for each."""
    slow = [{**v, "residence_time": duration / 5} for v in VESSELS]
    r = dynamics(PLANT, ask("feedforward", vessels=slow, duration=duration, steps=steps))
    assert r["ok"], r["issues"]
    assert col(r, "time") == pytest.approx(np.linspace(0, duration, steps + 1), rel=1e-12)
    assert {len(c["values"]) for c in r["columns"].values()} == {steps + 1}


def test_same_times_from_two_grids():
    """Without a controller a grid of twice the steps passes through the same values."""
    coarse, fine = run(steps=100), run(steps=200)
    assert col(fine, "time")[::2] == pytest.approx(col(coarse, "time"))
    for k in (0, 1):
        assert col(fine, f"output_{k}")[::2] == pytest.approx(col(coarse, f"output_{k}"), abs=2e-3)


def test_columns_name_their_units():
    r = run("split", steps=100, controllers=[{**SPLIT, "measurement_time": 10.0}])
    units = {k: c["unit"] for k, c in r["columns"].items()}
    assert units == {"time": "s", "output_0": "mol/s", "output_1": "mol/s", "manipulated_0": "1", "range_0_0": "mol/s", "range_0_1": "mol/s",
                     "measured_0": "mol/s"}
    assert all(math.isfinite(v) for c in r["columns"].values() for v in c["values"])


def test_first_row_is_the_steady_state():
    r = run("cascade", steps=100)
    assert [c["values"][0] for k, c in r["columns"].items() if k != "time"] == pytest.approx([80.0, 100.0, 50.0, 80.0])


def test_stopped_run_keeps_its_rows():
    """The feed turns negative on the way: every column ends at the same time."""
    r = dynamics(PLANT, ask("PI", changes=[{"variable": var("d"), "value": 5.0}, {"variable": var("b"), "value": -500.0, "time": 300.0}]))
    assert r["ok"] and [i["code"] for i in r["issues"]] == ["dynamics_stopped"]
    assert {len(c["values"]) for c in r["columns"].values()} == {76} and col(r, "time")[-1] == pytest.approx(300.0)


@pytest.mark.parametrize("change", [{"steps": 9}, {"steps": 1001}, {"duration": 0.0}, {"outputs": []}, {"outputs": [var("s1", "colour")]}])
def test_grids_that_are_refused(change):
    assert not dynamics(PLANT, ask(**change))["ok"]
