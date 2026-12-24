"""Response of a flowsheet over time, with hold-up in chosen streams and PI controllers (T159F2).

    {"vessels": [{"stream", "residence_time"}],
     "changes": [{"variable": {"kind", "id", "field"}, "value", "time"?}],
     "controllers"?: [{"measure": {...}, "manipulate": {...}, "gain", "integral_time"?, "setpoint"?, "lower"?, "upper"?}],
     "outputs": [{"kind", "id", "field"}], "duration", "steps"?: 150}

Values are in SI units. The start is the steady state of the flowsheet with its Set, Adjust and
formulas; afterwards the adjusted inputs stay where they are.

Controllers (T232–T236) may add, each optionally:

    "measurement_time", "measurement_delay"   sensor: first-order lag and dead time of the measured value
    "actuator_time", "rate_limit"             actuator: first-order lag and largest change per second
    "feedforward": {"measure", "gain"}        u += K_ff (d − d₀) with d₀ the starting disturbance
    "master": {"measure", "gain", "integral_time"?, "setpoint"?, "lower"?, "upper"?}
                                              cascade: an outer PI loop that moves this controller's setpoint
    "ranges": [{"manipulate", "signal_low", "signal_high", "value_low", "value_high"}, ...]
                                              split range in place of "manipulate": the output is a signal
                                              from 0 to 1, and each input follows it over its own share

A change may take "ramp" seconds to reach its value (T237), so start-up and shut-down are a list of
ramps. Every output gets response measures (T238): the largest deviation, the integral of the
absolute error from its setpoint (or its final value), the overshoot past the final value (none for
a value that comes back to within a tenth of its largest deviation) and the time to settle within 2 % of the change after the last change.

Every vessel is well mixed and adiabatic, and its outflow is in proportion to its content, so each
component flow and the enthalpy flow leave with a first-order lag:

    τ dF_i/dt = F_i,in − F_i      τ dĤ/dt = Ĥ_in − Ĥ

The other units have no hold-up: the steady solver solves them at every step, with the contents of
the vessels fixed. The lags are integrated exactly for an inflow that changes linearly in a step
(exponential Adams–Bashforth of second order; one stage more where an input jumps, and one
more solution of the flowsheet where a controller moved an input). A stream with
a vessel stands for what leaves it. Controllers act once per step on the last measured value,
u = u₀ + K_c (e + ∫e dt/τ_I), and the integral stops at a limit.
"""

from __future__ import annotations

import copy
import math
import time
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, ValidationError, model_validator

from .adapter import EngineAdapter, Issue, Severity
from .adapters.study import StudyError, StudyRunner
from .models import Id, Study, StudyVariable, load

PROGRESS_INTERVAL = 0.25  # s of clock time between two reports


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Vessel(_Strict):
    stream: Id
    residence_time: FiniteFloat = Field(gt=0)


class Change(_Strict):
    variable: StudyVariable
    value: FiniteFloat
    time: FiniteFloat = Field(default=0.0, ge=0)
    ramp: FiniteFloat = Field(default=0.0, ge=0)


class Feedforward(_Strict):
    measure: StudyVariable
    gain: FiniteFloat


class Master(_Strict):
    measure: StudyVariable
    gain: FiniteFloat
    integral_time: FiniteFloat | None = Field(default=None, gt=0)
    setpoint: FiniteFloat | None = None
    lower: FiniteFloat | None = None
    upper: FiniteFloat | None = None

    @model_validator(mode="after")
    def _ordered(self) -> "Master":
        if self.lower is not None and self.upper is not None and self.lower >= self.upper:
            raise ValueError("lower must be below upper")
        return self


class Range(_Strict):
    manipulate: StudyVariable
    signal_low: FiniteFloat = Field(ge=0, le=1)
    signal_high: FiniteFloat = Field(ge=0, le=1)
    value_low: FiniteFloat
    value_high: FiniteFloat

    @model_validator(mode="after")
    def _ordered(self) -> "Range":
        if self.signal_low >= self.signal_high:
            raise ValueError("signal_low must be below signal_high")
        if self.value_low == self.value_high:
            raise ValueError("a range must move its input")
        return self

    def value(self, signal: float) -> float:
        share = min(max((signal - self.signal_low) / (self.signal_high - self.signal_low), 0.0), 1.0)
        return self.value_low + (self.value_high - self.value_low) * share


class Controller(_Strict):
    measure: StudyVariable
    manipulate: StudyVariable | None = None
    ranges: list[Range] = Field(default_factory=list, max_length=3)
    gain: FiniteFloat
    integral_time: FiniteFloat | None = Field(default=None, gt=0)
    setpoint: FiniteFloat | None = None
    lower: FiniteFloat | None = None
    upper: FiniteFloat | None = None
    measurement_time: FiniteFloat | None = Field(default=None, gt=0)
    measurement_delay: FiniteFloat = Field(default=0.0, ge=0)
    actuator_time: FiniteFloat | None = Field(default=None, gt=0)
    rate_limit: FiniteFloat | None = Field(default=None, gt=0)
    feedforward: Feedforward | None = None
    master: Master | None = None

    @model_validator(mode="after")
    def _ordered(self) -> "Controller":
        if self.lower is not None and self.upper is not None and self.lower >= self.upper:
            raise ValueError("lower must be below upper")
        if (self.manipulate is None) == (not self.ranges) or len(self.ranges) == 1:
            raise ValueError("give one input to manipulate, or two or three ranges")
        if self.ranges and (self.lower is not None or self.upper is not None):
            raise ValueError("a split-range signal is limited to 0..1")
        if self.master is not None and self.setpoint is not None:
            raise ValueError("in a cascade the master sets the setpoint")
        return self

    @property
    def inputs(self) -> list[StudyVariable]:
        return [r.manipulate for r in self.ranges] if self.ranges else [self.manipulate]  # type: ignore[list-item]


class Request(_Strict):
    vessels: list[Vessel] = Field(min_length=1, max_length=8)
    changes: list[Change] = Field(min_length=1, max_length=8)
    controllers: list[Controller] = Field(default_factory=list, max_length=4)
    outputs: list[StudyVariable] = Field(min_length=1, max_length=6)
    duration: FiniteFloat = Field(gt=0)
    steps: int = Field(default=150, ge=10, le=1000)


def _lag(content: list[float], now: list[float], slope: list[float], ratio: float) -> list[float]:
    """Outflow after one step of `ratio` = Δt/τ, for an inflow now + slope·t/Δt."""
    decay = math.exp(-ratio)
    ramp = 1 - (1 - decay) / ratio
    return [decay * c + (1 - decay) * g + ramp * s for c, g, s in zip(content, now, slope)]


def dynamics(doc: dict[str, Any], request: dict[str, Any], engine: EngineAdapter,
             progress: Callable[[dict[str, Any]], object] | None = None) -> dict[str, Any]:
    """Result with `ok`, `columns` (time, output_k, manipulated_k) and `issues`.

    `progress` is called while the response is calculated (T239), at most every `PROGRESS_INTERVAL` seconds of clock time,
    with {"step", "steps", "columns"}; its columns hold only the rows that were not sent before."""
    def failed(code: str, **params: Any) -> dict[str, Any]:
        return {"ok": False, "columns": {}, "issues": [Issue(Severity.ERROR, code, f"issues.{code}", params=params)]}

    try:
        ask = Request.model_validate(request)
        study = Study.model_validate({k: v for k, v in (doc.get("study") or {}).items() if k in ("sets", "adjust", "formulas")})
    except ValidationError as exc:
        return failed("dynamics_request", detail=exc.errors()[0]["msg"])
    errors = [i for i in engine.validate({k: v for k, v in doc.items() if k != "study"}) if i.severity is Severity.ERROR]
    if errors:
        return {**failed("dynamics_request"), "issues": errors}
    try:
        return _run(doc, ask, study, engine, progress)
    except StudyError as exc:
        return failed("dynamics_request", detail=str(exc))


def _run(doc: dict[str, Any], ask: Request, study: Study, engine: EngineAdapter,
         progress: Callable[[dict[str, Any]], object] | None) -> dict[str, Any]:
    from .adapters.reference import _Thermo

    steady = StudyRunner(doc, study)
    start = steady._solve(steady.base, engine.simulate)
    if not start.converged:
        raise StudyError("the steady state did not converge")
    _check(ask, steady, start)

    # Each vessel cuts its stream: what enters ends in a product, what leaves starts at a feed.
    base = copy.deepcopy({k: v for k, v in start.document.items() if k not in ("results", "study")})
    taken = {e["id"] for e in base["units"] + base["streams"]}
    leaving: dict[str, str] = {}
    for k, vessel in enumerate(ask.vessels):
        ids = []
        for part in ("in", "out", "leaving"):
            name = f"vessel-{k}-{part}"
            while name in taken:
                name += "-x"
            taken.add(name)
            ids.append(name)
        stream = next(s for s in base["streams"] if s["id"] == vessel.stream)
        base["units"] += [{"id": ids[0], "type": "product"}, {"id": ids[1], "type": "feed"}]
        base["streams"].append({"id": ids[2], "from": {"unit": ids[1], "port": "out"}, "to": stream["to"], "state": {}})
        stream["to"] = {"unit": ids[0], "port": "in"}
        leaving[vessel.stream] = ids[2]

    def after(v: StudyVariable) -> StudyVariable:
        return v.model_copy(update={"id": leaving[v.id]}) if v.kind == "stream" and v.id in leaving else v

    formulas = [f if f.destination is not None else f.model_copy(update={"variables": {n: after(v) for n, v in f.variables.items()}})
                for f in study.formulas]
    th = _Thermo(load(base))
    dt = ask.duration / ask.steps

    def inflow(result: Any) -> list[list[float]]:
        """Component flows, enthalpy flow and pressure at the inlet of every vessel."""
        out = []
        for vessel in ask.vessels:
            state = result.document["results"]["streams"][vessel.stream]
            flow = state["molar_flow"]["value"]
            fractions = state.get("mole_fractions")
            if not fractions or flow <= 0:
                raise StudyError(f"stream {vessel.stream} has no flow")
            out.append([flow * fractions.get(c, 0.0) for c in th.ids] + [flow * state["molar_enthalpy"]["value"], state["pressure"]["value"]])
        return out

    def feed(content: list[float]) -> dict[str, Any]:
        """State of the outflow; a two-phase one is given by its vapour fraction, which also holds for a pure stream."""
        flows, enthalpy, pressure = [max(f, 0.0) for f in content[:-2]], content[-2], content[-1]
        total = math.fsum(flows)
        zs = [f / total for f in flows]
        try:
            flash = th.flash_raw(zs, P=pressure, H=enthalpy / total)
        except Exception as exc:  # noqa: BLE001 — any failure of the property package
            raise StudyError(f"the state of a vessel could not be calculated ({type(exc).__name__})") from exc
        state = {"pressure": {"value": pressure, "unit": "Pa"}, "molar_flow": {"value": total, "unit": "mol/s"},
                 "mole_fractions": dict(zip(th.ids, zs))}
        if flash.VF is not None and 0 < flash.VF < 1:
            return {**state, "vapor_fraction": {"value": flash.VF, "unit": "1"}}
        return {**state, "temperature": {"value": flash.T, "unit": "K"}}

    contents = inflow(start)
    for stream in base["streams"]:
        for vessel, content in zip(ask.vessels, contents):
            if stream["id"] == leaving[vessel.stream]:
                stream["state"] = feed(content)
                was, now = (s.get("temperature", {}).get("value") for s in (start.document["results"]["streams"][vessel.stream], stream["state"]))
                if was is not None and now is not None and abs(was - now) > 0.05:
                    raise StudyError(f"the enthalpy of stream {vessel.stream} does not give back its temperature")
    runner = StudyRunner(base, Study(sets=study.sets, formulas=formulas))

    def solve(point: dict[str, Any], held: list[list[float]]) -> Any:
        doc = copy.deepcopy(point)
        states = {leaving[v.stream]: feed(c) for v, c in zip(ask.vessels, held)}
        for stream in doc["streams"]:
            if stream["id"] in states:
                stream["state"] = states[stream["id"]]
        result = runner._solve(doc, engine.simulate)
        if not result.converged:
            detail = next((i.code for i in result.issues if i.severity is Severity.ERROR), "")
            raise StudyError(f"the flowsheet did not converge {detail}".strip())
        return result

    def read(result: Any) -> list[dict[str, Any]]:
        return [runner._output(result, after(v)) for v in ask.outputs]

    units = [q["unit"] for q in (steady._output(start, v) for v in ask.outputs)]
    point = copy.deepcopy(base)
    loops = [_Loop(c, runner, steady, start, point, after, dt) for c in ask.controllers]
    waiting = sorted(ask.changes, key=lambda c: c.time)
    ramps: list[tuple[StudyVariable, float, float, float, float]] = []  # variable, from, to, start, end
    kink = False
    times, found = [0.0], [[steady._output(start, v)["value"] for v in ask.outputs]]
    traces = [[loop.trace()] for loop in loops]
    issues: list[Issue] = []

    def table(begin: int) -> dict[str, Any]:
        """The rows from `begin` on."""
        values = zip(*found[begin:len(times)])
        columns: dict[str, Any] = {"time": {"unit": "s", "values": times[begin:]},
                                   **{f"output_{n}": {"unit": u, "values": list(c)} for n, (u, c) in enumerate(zip(units, values))}}
        for n, (loop, trace) in enumerate(zip(loops, traces)):
            rows = trace[begin:len(times)]
            c = loop.c
            columns[f"manipulated_{n}"] = {"unit": "1" if c.ranges else loop.units[0], "values": [r["applied"] for r in rows]}
            for j, r in enumerate(c.ranges):
                columns[f"range_{n}_{j}"] = {"unit": loop.units[j], "values": [r.value(row["applied"]) for row in rows]}
            if c.measurement_time or c.measurement_delay:
                columns[f"measured_{n}"] = {"unit": loop.measure_unit, "values": [row["measured"] for row in rows]}
            if c.master is not None:
                columns[f"setpoint_{n}"] = {"unit": loop.measure_unit, "values": [row["setpoint"] for row in rows]}
        return columns

    sent, clock = 0, -math.inf

    def report() -> None:
        nonlocal sent, clock
        if progress is not None and time.monotonic() - clock >= PROGRESS_INTERVAL:
            progress({"step": len(times) - 1, "steps": ask.steps, "columns": table(sent)})
            sent, clock = len(times), time.monotonic()

    report()
    # Inflow at the start of a step with the inputs of that step, at the start of the last one, and at its end with the inputs it had.
    entering, before, arrived = contents, None, contents
    moved = False
    try:
        for k in range(ask.steps):
            now = k * dt
            jump = False
            while waiting and waiting[0].time <= now + 1e-9 * dt:
                change = waiting.pop(0)
                field = runner._input(point, change.variable)
                if change.ramp > 0:
                    ramps = [r for r in ramps if r[0].key() != change.variable.key()]
                    ramps.append((change.variable, field["value"], change.value, change.time, change.time + change.ramp))
                else:
                    field["value"] = change.value
                jump = True
            def ramp_to(at: float) -> None:
                for variable, low, high, begin, finish in ramps:
                    share = min(max((at - begin) / (finish - begin), 0.0), 1.0)
                    runner._input(point, variable)["value"] = low + (high - low) * share

            ramping = bool(ramps)
            ramp_to(now)
            if jump or k == 0 or ramping or kink:
                entering, before = inflow(solve(point, contents)), None
            elif moved:  # the inflow jumps with the controllers; its slope is that of the last step
                entering = inflow(solve(point, contents))
            kink = ramping  # the slope of the inflow changes where a ramp ends
            if ramping:
                # The inputs move linearly within the step, so the inflow does too: its slope comes from the end.
                ramp_to(now + dt)
                ramps = [r for r in ramps if r[4] > now + dt + 1e-9 * dt]

            def advance(slopes: list[list[float]]) -> list[list[float]]:
                return [_lag(c[:-1], g[:-1], s[:-1], dt / v.residence_time) + [g[-1] + s[-1]]
                        for v, c, g, s in zip(ask.vessels, contents, entering, slopes)]

            if before is None:
                trial = advance([[0.0] * len(g) for g in entering])
                ahead = inflow(solve(point, trial))
                slopes = [[b - a for a, b in zip(g, h)] for g, h in zip(entering, ahead)]
            else:
                slopes = [[a - b for a, b in zip(g, h)] for g, h in zip(arrived, before)]
            contents = advance(slopes)
            result = solve(point, contents)
            before, arrived = entering, inflow(result)
            entering, moved = arrived, False
            times.append((k + 1) * dt)
            found.append([q["value"] for q in read(result)])
            for n, loop in enumerate(loops):
                for variable, value in zip(loop.c.inputs, loop.step(result)):
                    held = runner._input(point, variable)
                    moved = moved or abs(value - held["value"]) > 1e-12 * max(1.0, abs(value))
                    held["value"] = value
                traces[n].append(loop.trace())
            report()
    except StudyError as exc:
        if len(times) < 2:
            raise
        issues.append(Issue(Severity.WARNING, "dynamics_stopped", "issues.dynamics_stopped", params={"time": times[-1], "detail": str(exc)}))
    del found[len(times):]
    if min(v.residence_time for v in ask.vessels) < 2 * dt:
        issues.append(Issue(Severity.WARNING, "dynamics_coarse", "issues.dynamics_coarse"))
    columns = table(0)
    setpoint_series = {n: [row["setpoint"] for row in trace[: len(times)]] for n, trace in enumerate(traces)}
    first = min((c.time for c in ask.changes), default=0.0)
    last = max((c.time + c.ramp for c in ask.changes), default=0.0)
    metrics = []
    for n, v in enumerate(ask.outputs):
        values = columns[f"output_{n}"]["values"]
        held = next((k for k, c in enumerate(ask.controllers) if c.measure.key() == v.key()), None)
        reference = setpoint_series[held] if held is not None else [values[-1]] * len(values)
        metrics.append(_metrics(times, values, reference, first, last, units[n]))
    return {"ok": True, "issues": issues, "setpoints": [loop.setpoints[0] for loop in loops], "metrics": metrics,
            "columns": columns}


def _metrics(times: list[float], values: list[float], reference: list[float], first: float, last: float,
             unit: str) -> dict[str, Any]:
    """Response measures of one output (T238)."""
    start, end = values[0], values[-1]
    change = end - start
    deviation = max(abs(y - start) for y in values)
    iae = math.fsum(0.5 * (abs(a - ra) + abs(b - rb)) * (t1 - t0)
                    for t0, t1, a, b, ra, rb in zip(times, times[1:], values, values[1:], reference, reference[1:]))
    overshoot = None
    if abs(change) > max(1e-9 * max(1.0, abs(start)), 0.1 * deviation):  # none for a value that comes back to its start
        overshoot = max(0.0, max((y - end) * math.copysign(1.0, change) for y in values) / abs(change))
    band = 0.02 * max(abs(change), deviation)
    outside = [t for t, y in zip(times, values) if abs(y - end) > band and t >= first]
    settled = 0.0
    if outside:
        after = next((t for t in times if t > outside[-1]), times[-1])
        settled = max(0.0, after - last)
    return {"final": {"value": end, "unit": unit}, "max_deviation": {"value": deviation, "unit": unit},
            "iae": {"value": iae, "unit": f"{unit}*s"}, "overshoot": None if overshoot is None else {"value": overshoot, "unit": "1"},
            "settling_time": {"value": settled, "unit": "s"}}


def _signal(ranges: list[Range], values: list[float]) -> float:
    """Split-range signal that gives the starting inputs; StudyError if there is none."""
    low, high = 0.0, 1.0
    for r, v in zip(ranges, values):
        lo, hi = sorted((r.value_low, r.value_high))
        if v < lo - 1e-9 * max(1.0, abs(lo)) or v > hi + 1e-9 * max(1.0, abs(hi)):
            raise StudyError("a split-range input starts outside its range")
        share = (v - r.value_low) / (r.value_high - r.value_low)
        if 1e-9 < share < 1 - 1e-9:
            exact = r.signal_low + share * (r.signal_high - r.signal_low)
            low, high = max(low, exact), min(high, exact)
        elif share <= 1e-9:
            high = min(high, r.signal_low)
        else:
            low = max(low, r.signal_high)
    if low > high + 1e-9:
        raise StudyError("the split-range inputs do not match one signal at the start")
    signal = 0.5 * (low + high)
    for r, v in zip(ranges, values):
        if abs(r.value(signal) - v) > 1e-6 * max(1.0, abs(v)):
            raise StudyError("the split-range inputs do not match one signal at the start")
    return signal


class _Loop:
    """One controller with its sensor, actuator, feedforward and cascade master between steps."""

    def __init__(self, c: Controller, runner: StudyRunner, steady: StudyRunner, start: Any, point: dict[str, Any],
                 after: Any, dt: float) -> None:
        self.c, self.runner, self.after, self.dt = c, runner, after, dt
        fields = [runner._input(point, v) for v in c.inputs]
        self.units = [f["unit"] for f in fields]
        starting = [f["value"] for f in fields]
        self.measure_unit = steady._output(start, c.measure)["unit"] if c.measure.kind != "formula" else ""
        self.y0 = steady._value(start, c.measure)
        self.setpoint = c.setpoint if c.setpoint is not None else self.y0
        self.setpoints = [self.setpoint]
        self.measured = self.y0
        self.history: list[float] = []
        self.lag = c.measurement_delay / dt
        self.integral = 0.0
        self.applied = _signal(c.ranges, starting) if c.ranges else starting[0]
        self.rest = self.applied
        self.d0 = steady._value(start, c.feedforward.measure) if c.feedforward else 0.0
        if c.master is not None:
            m = c.master
            self.m_setpoint = m.setpoint if m.setpoint is not None else steady._value(start, m.measure)
            self.m_rest, self.m_integral = self.setpoint, 0.0

    def trace(self) -> dict[str, float]:
        return {"applied": self.applied, "measured": self.measured, "setpoint": self.setpoint}

    @staticmethod
    def _pi(rest: float, gain: float, error: float, integral: float, integral_time: float | None, dt: float,
            low: float, high: float, extra: float = 0.0) -> tuple[float, float]:
        total = integral + (error * dt / integral_time if integral_time else 0.0)
        raw = rest + gain * (error + total) + extra
        value = min(max(raw, low), high)
        if value == raw or (raw - value) * gain * error < 0:
            integral = total  # no wind-up against a limit
        return value, integral

    def step(self, result: Any) -> list[float]:
        c, dt = self.c, self.dt
        self.history.append(self.runner._value(result, self.after(c.measure)))
        at = len(self.history) - self.lag  # in steps since the start, where the value was y0
        k, share = math.floor(at), at - math.floor(at)
        early, late = (self.history[j - 1] if j > 0 else self.y0 for j in (k, k + 1 if share else k))
        delayed = early + share * (late - early)
        if c.measurement_time:
            self.measured += (1 - math.exp(-dt / c.measurement_time)) * (delayed - self.measured)
        else:
            self.measured = delayed
        if c.master is not None:
            m = c.master
            error = self.m_setpoint - self.runner._value(result, self.after(m.measure))
            self.setpoint, self.m_integral = self._pi(
                self.m_rest, m.gain, error, self.m_integral, m.integral_time, dt,
                m.lower if m.lower is not None else -math.inf, m.upper if m.upper is not None else math.inf)
        extra = 0.0
        if c.feedforward is not None:
            extra = c.feedforward.gain * (self.runner._value(result, self.after(c.feedforward.measure)) - self.d0)
        low, high = (0.0, 1.0) if c.ranges else (c.lower if c.lower is not None else -math.inf,
                                                c.upper if c.upper is not None else math.inf)
        command, self.integral = self._pi(self.rest, c.gain, self.setpoint - self.measured, self.integral,
                                          c.integral_time, dt, low, high, extra)
        applied = command
        if c.actuator_time:
            applied = self.applied + (1 - math.exp(-dt / c.actuator_time)) * (command - self.applied)
        if c.rate_limit:
            applied = self.applied + min(max(applied - self.applied, -c.rate_limit * dt), c.rate_limit * dt)
        self.applied = applied
        return [r.value(applied) for r in c.ranges] if c.ranges else [applied]


def _check(ask: Request, steady: StudyRunner, start: Any) -> None:
    streams = [s["id"] for s in steady.base["streams"]]
    chosen = [v.stream for v in ask.vessels]
    if len(set(chosen)) != len(chosen) or not set(chosen) <= set(streams):
        raise StudyError("every vessel needs a stream of its own")
    written = {d.key() for d, _, _ in steady.sets}
    handled = [v.key() for c in ask.controllers for v in c.inputs]
    if len(set(handled)) != len(handled) or written & set(handled):
        raise StudyError("a controlled input can have no other writer")
    for change in ask.changes:
        if change.variable.key() in written | set(handled):
            raise StudyError("a changed input can have no other writer")
        if change.time >= ask.duration:
            raise StudyError("a change comes after the end")
        steady._input(steady.base, change.variable)
    for c in ask.controllers:
        for v in c.inputs:
            steady._input(steady.base, v)
        steady._output(start, c.measure)
        for extra in (c.feedforward, c.master):
            if extra is not None:
                steady._output(start, extra.measure)
        if c.measurement_delay > ask.duration:
            raise StudyError("a measurement delay is longer than the run")
    for v in ask.outputs:
        steady._output(start, v)
