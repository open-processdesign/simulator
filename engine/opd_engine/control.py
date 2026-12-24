"""PID control loop of a process with dead time: tuning, stability and response (T159F).

    {"gain", "time_constant", "second_time_constant"?, "dead_time"?, "mode": "P" | "PI" | "PID",
     "rule": "manual" | "ziegler_nichols" | "ultimate" | "cohen_coon" | "simc",
     "controller_gain"?, "integral_time"?, "derivative_time"?, "closed_loop_time"?,
     "setpoint_step"?, "load_step"?, "output_limit"?, "duration"?}

Process G(s) = K e^(−θs) / ((τ₁s + 1)(τ₂s + 1)), all signals as deviations from the steady state.
The load enters with the controller output, at half of the duration. Controller of the ideal form
u = K_c (e + ∫e dt/τ_I − τ_D dy_f/dt), derivative on the measurement, filtered with τ_D/10; the
integral stops while the output is at its limit.

Rules: Ziegler and Nichols (1942) from the reaction curve and from the ultimate gain; Cohen and Coon
(1953); SIMC (Skogestad, J. Process Control 13, 2003). The rules for one time constant get
τ₁ + τ₂/2 and θ + τ₂/2 (Skogestad's half rule). Stability is read from the frequency response.
"""

from __future__ import annotations

import cmath
import math
from typing import Any

from .adapter import Issue, Severity, Target
from .diagrams import DiagramError, _number
from .solids import _optional

_STEPS_MAX = 40000
_POINTS = 400
_RULES = ("manual", "ziegler_nichols", "ultimate", "cohen_coon", "simc")


def _q(value: float, unit: str) -> dict[str, Any]:
    return {"value": float(value), "unit": unit}


def _issue(severity: Severity, code: str, **params: Any) -> Issue:
    return Issue(severity, code, f"issues.{code}", Target("flowsheet", None), params)


def ultimate(gain: float, t1: float, t2: float, dead: float) -> tuple[float, float] | None:
    """(gain, period) at which a proportional controller oscillates; None when none does."""
    from scipy.optimize import brentq

    if dead <= 0:
        return None  # at most second order: the phase never reaches −180°

    def phase(w: float) -> float:
        return w * dead + math.atan(w * t1) + math.atan(w * t2) - math.pi

    w = float(brentq(phase, 1e-12 / dead, math.pi / dead, xtol=1e-14 / dead, rtol=1e-12))
    return math.hypot(1, w * t1) * math.hypot(1, w * t2) / abs(gain), 2 * math.pi / w


def _tune(rule: str, mode: str, gain: float, t1: float, t2: float, dead: float,
          request: dict[str, Any]) -> tuple[float, float, float]:
    """(K_c, τ_I, τ_D); τ_I = inf without integral action."""
    integral, derivative = mode != "P", mode == "PID"
    if rule == "manual":
        value = request.get("controller_gain")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value == 0:
            raise DiagramError("missing_spec", target="control", spec="controller_gain", type="control")
        return (float(value), _number(request, "integral_time") if integral else math.inf,
                _optional(request, "derivative_time", 0.0, math.inf) if derivative else 0.0)
    if rule == "ultimate":
        limit = ultimate(gain, t1, t2, dead)
        if limit is None:
            raise DiagramError("control_dead_time")
        ku, pu = math.copysign(limit[0], gain), limit[1]
        return {"P": (0.5 * ku, math.inf, 0.0), "PI": (0.45 * ku, pu / 1.2, 0.0), "PID": (0.6 * ku, pu / 2, pu / 8)}[mode]
    if rule == "simc" and derivative:  # series form with τ_D = τ₂, changed to the ideal form
        tc = _optional(request, "closed_loop_time", dead, math.inf) or dead
        if tc + dead <= 0:
            raise DiagramError("control_dead_time")
        kc, ti = t1 / (gain * (tc + dead)), min(t1, 4 * (tc + dead))
        f = 1 + t2 / ti
        return kc * f, ti * f, t2 / f
    tau, theta = t1 + t2 / 2, dead + t2 / 2
    if rule == "simc":
        tc = _optional(request, "closed_loop_time", theta, math.inf) or theta
        if tc + theta <= 0:
            raise DiagramError("control_dead_time")
        return tau / (gain * (tc + theta)), min(tau, 4 * (tc + theta)) if integral else math.inf, 0.0
    if theta <= 0:
        raise DiagramError("control_dead_time")
    r, k = theta / tau, tau / (gain * theta)
    if rule == "ziegler_nichols":
        return {"P": (k, math.inf, 0.0), "PI": (0.9 * k, theta / 0.3, 0.0), "PID": (1.2 * k, 2 * theta, theta / 2)}[mode]
    return {"P": (k * (1 + r / 3), math.inf, 0.0),
            "PI": (k * (0.9 + r / 12), theta * (30 + 3 * r) / (9 + 20 * r), 0.0),
            "PID": (k * (4 / 3 + r / 4), theta * (32 + 6 * r) / (13 + 8 * r), 4 * theta / (11 + 2 * r))}[mode]


def margins(gain: float, t1: float, t2: float, dead: float, kc: float, ti: float, td: float) -> tuple[float, float | None]:
    """(gain margin, phase margin in degrees) of the open loop; inf and None when there is no crossing."""
    import numpy as np

    parts = [t for t in (t1, t2, dead, td / 10) if t > 0]
    low, high = 1e-4 / max(parts), max(1e5 / max(parts), 10 / min(parts))  # from the slowest to past the fastest part
    w = np.geomspace(low, high, max(20000, round(2200 * math.log10(high / low))))
    s = 1j * w
    loop = gain * kc * np.exp(-s * dead) / ((t1 * s + 1) * (t2 * s + 1)) \
        * (1 + (0 if math.isinf(ti) else 1 / (ti * s)) + td * s / (td / 10 * s + 1))
    phase, size = np.unwrap(np.angle(loop)), np.abs(loop)
    phase -= 2 * np.pi * np.round((phase[0] - cmath.phase(loop[0])) / (2 * np.pi))
    down = np.nonzero((phase[:-1] > -np.pi) & (phase[1:] <= -np.pi))[0]
    gm = min((1 / float(np.interp(-np.pi, [phase[k + 1], phase[k]], [size[k + 1], size[k]])) for k in down), default=math.inf)
    over = np.nonzero((size[:-1] > 1) & (size[1:] <= 1))[0]
    pm = min((180 + math.degrees(float(phase[k])) for k in over), default=None)
    return gm, pm


def control(request: dict[str, Any]) -> dict[str, Any]:
    """Result with `ok`, `values`, `columns` and `issues`; never raises for bad input."""
    try:
        return _control(request)
    except DiagramError as exc:
        return {"ok": False, "values": {}, "issues": [_issue(Severity.ERROR, exc.code, **exc.params)]}


def _signed(request: dict[str, Any], name: str, default: float) -> float:
    value = request.get(name, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise DiagramError("out_of_range", target=name, spec=name, min=None, max=None)
    return float(value)


def _control(request: dict[str, Any]) -> dict[str, Any]:
    gain = _signed(request, "gain", 1.0)
    if gain == 0:
        raise DiagramError("out_of_range", target="gain", spec="gain", min=None, max=None)
    t1, t2 = _number(request, "time_constant"), _optional(request, "second_time_constant", 0.0, math.inf)
    t1, t2 = max(t1, t2), min(t1, t2)
    dead = _optional(request, "dead_time", 0.0, math.inf)
    mode, rule = request.get("mode", "PI"), request.get("rule", "simc")
    if mode not in ("P", "PI", "PID"):
        raise DiagramError("invalid_option", target="control", option="mode")
    if rule not in _RULES:
        raise DiagramError("invalid_option", target="control", option="rule")
    kc, ti, td = _tune(rule, mode, gain, t1, t2, dead, request)
    if kc * gain < 0:
        raise DiagramError("control_sign")
    step, load = _signed(request, "setpoint_step", 1.0), _signed(request, "load_step", 0.0)
    limit = _optional(request, "output_limit", math.inf, math.inf) or math.inf
    slow = max(t1 + t2 + dead, 0.0 if math.isinf(ti) else ti)
    end = _optional(request, "duration", 0.0, math.inf) or (4 * slow + 15 * dead) * (2 if load else 1)

    fast = min(x for x in (t1, t2 or t1, dead or t1, td / 10 or t1, t1 / max(abs(kc * gain), 1e-9)) if x > 0)
    n = int(min(max(end / fast * 100, 10000), _STEPS_MAX))
    dt = end / n
    lag = round(dead / dt)
    a1, a2 = math.exp(-dt / t1), math.exp(-dt / t2) if t2 > 0 else 0.0
    af = math.exp(-dt * 10 / td) if td > 0 else 0.0
    y = x1 = yf = total = 0.0
    history = [0.0] * (lag + 1)  # controller output plus load, the oldest value is used
    ys, us, iae = [0.0], [0.0], 0.0
    diverged = False
    for k in range(n):
        t = k * dt
        error = step - y
        slope = (y - yf) * 10 / td if td > 0 else 0.0
        raw = kc * (error + total - td * slope)
        u = min(max(raw, -limit), limit)
        if not math.isinf(ti) and (u == raw or (raw - u) * kc * error < 0):
            total += error * dt / ti
        history[k % (lag + 1)] = u + (load if t >= end / 2 and load else 0.0)
        drive = history[(k + 1) % (lag + 1)] if lag else history[0]
        if k < lag:
            drive = 0.0
        previous = x1
        x1 = a1 * x1 + (1 - a1) * gain * drive
        y = a2 * y + (1 - a2) * 0.5 * (previous + x1) if t2 > 0 else x1
        yf = af * yf + (1 - af) * y if td > 0 else y
        iae += abs(step - y) * dt
        if k == 0:
            us[0] = u
        ys.append(y)
        us.append(u)
        if abs(y) > 1e6 * max(abs(step), abs(load * gain), 1e-12):
            diverged = True
            break

    gm, pm = margins(gain, t1, t2, dead, kc, ti, td)
    issues = []
    if gm <= 1 or diverged:
        issues.append(_issue(Severity.WARNING, "control_unstable"))
    elif gm < 1.7 or (pm is not None and pm < 30):
        issues.append(_issue(Severity.WARNING, "control_tight", margin=round(gm, 2)))
    values = {"controller_gain": _q(kc, "1"), "gain_margin": _q(min(gm, 1e9), "1") if math.isfinite(gm) else None,
              "phase_margin": _q(pm, "1") if pm is not None else None,
              "integral_time": None if math.isinf(ti) else _q(ti, "s"), "derivative_time": _q(td, "s") if td > 0 else None}
    top = ultimate(gain, t1, t2, dead)
    if top:
        values.update(ultimate_gain=_q(math.copysign(top[0], gain), "1"), ultimate_period=_q(top[1], "s"))
    if step and gm > 1 and not diverged:
        part = ys[: n // 2 + 1] if load else ys
        final = step if not math.isinf(ti) else step * kc * gain / (1 + kc * gain)
        peak = max(v / final for v in part)
        outside = [k for k, v in enumerate(part) if abs(v - final) > 0.05 * abs(final)]
        settled = outside[-1] + 1 if outside else 0
        values.update(overshoot=_q(max(peak - 1, 0.0), "1"), offset=_q(step - final, "1"),
                      settling_time=_q(settled * dt, "s") if settled < len(part) else None)
    if not diverged:
        values["iae"] = _q(iae, "s")
    pick = sorted({round(k * (len(ys) - 1) / _POINTS) for k in range(_POINTS + 1)})
    return {"ok": True, "issues": issues, "values": {k: v for k, v in values.items() if v is not None}, "columns": {
        "time": {"unit": "s", "values": [k * dt for k in pick]},
        "measured": {"unit": "1", "values": [ys[k] for k in pick]},
        "setpoint": {"unit": "1", "values": [step] * len(pick)},
        "controller": {"unit": "1", "values": [us[k] for k in pick]}}}
