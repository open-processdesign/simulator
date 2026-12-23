"""Response of a flowsheet over time, with hold-up in chosen streams and PI controllers (T159F2).

    {"vessels": [{"stream", "residence_time"}],
     "changes": [{"variable": {"kind", "id", "field"}, "value", "time"?}],
     "controllers"?: [{"measure": {...}, "manipulate": {...}, "gain", "integral_time"?, "setpoint"?, "lower"?, "upper"?}],
     "outputs": [{"kind", "id", "field"}], "duration", "steps"?: 150}

Values are in SI units. The start is the steady state of the flowsheet with its Set, Adjust and
formulas; afterwards the adjusted inputs stay where they are.

Every vessel is well mixed and adiabatic, and its outflow is in proportion to its content, so each
component flow and the enthalpy flow leave with a first-order lag:

    τ dF_i/dt = F_i,in − F_i      τ dĤ/dt = Ĥ_in − Ĥ

The other units have no hold-up: the steady solver solves them at every step, with the contents of
the vessels fixed. The lags are integrated exactly for an inflow that changes linearly in a step
(exponential Adams–Bashforth of second order; one stage more where an input jumps). A stream with
a vessel stands for what leaves it. Controllers act once per step on the last measured value,
u = u₀ + K_c (e + ∫e dt/τ_I), and the integral stops at a limit.
"""

from __future__ import annotations

import copy
import math
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, ValidationError, model_validator

from .adapter import EngineAdapter, Issue, Severity
from .adapters.study import StudyError, StudyRunner
from .models import Id, Study, StudyVariable, load


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Vessel(_Strict):
    stream: Id
    residence_time: FiniteFloat = Field(gt=0)


class Change(_Strict):
    variable: StudyVariable
    value: FiniteFloat
    time: FiniteFloat = Field(default=0.0, ge=0)


class Controller(_Strict):
    measure: StudyVariable
    manipulate: StudyVariable
    gain: FiniteFloat
    integral_time: FiniteFloat | None = Field(default=None, gt=0)
    setpoint: FiniteFloat | None = None
    lower: FiniteFloat | None = None
    upper: FiniteFloat | None = None

    @model_validator(mode="after")
    def _ordered(self) -> "Controller":
        if self.lower is not None and self.upper is not None and self.lower >= self.upper:
            raise ValueError("lower must be below upper")
        return self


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


def dynamics(doc: dict[str, Any], request: dict[str, Any], engine: EngineAdapter) -> dict[str, Any]:
    """Result with `ok`, `columns` (time, output_k, manipulated_k) and `issues`."""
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
        return _run(doc, ask, study, engine)
    except StudyError as exc:
        return failed("dynamics_request", detail=str(exc))


def _run(doc: dict[str, Any], ask: Request, study: Study, engine: EngineAdapter) -> dict[str, Any]:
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
    manipulated = [runner._input(point, c.manipulate)["value"] for c in ask.controllers]
    rest = list(manipulated)
    setpoints = [c.setpoint if c.setpoint is not None else runner._value(start, c.measure) for c in ask.controllers]
    integral = [0.0] * len(ask.controllers)
    waiting = sorted(ask.changes, key=lambda c: c.time)
    times, found, moved = [0.0], [[steady._output(start, v)["value"] for v in ask.outputs]], [list(manipulated)]
    issues: list[Issue] = []
    entering, before = contents, None
    try:
        for k in range(ask.steps):
            jump = False
            while waiting and waiting[0].time <= (k + 1e-9) * dt:
                change = waiting.pop(0)
                runner._input(point, change.variable)["value"] = change.value
                jump = True
            if jump or k == 0:
                entering, before = inflow(solve(point, contents)), None

            def advance(slopes: list[list[float]]) -> list[list[float]]:
                return [_lag(c[:-1], g[:-1], s[:-1], dt / v.residence_time) + [g[-1] + s[-1]]
                        for v, c, g, s in zip(ask.vessels, contents, entering, slopes)]

            if before is None:
                trial = advance([[0.0] * len(g) for g in entering])
                ahead = inflow(solve(point, trial))
                slopes = [[b - a for a, b in zip(g, h)] for g, h in zip(entering, ahead)]
            else:
                slopes = [[a - b for a, b in zip(g, h)] for g, h in zip(entering, before)]
            contents = advance(slopes)
            result = solve(point, contents)
            before, entering = entering, inflow(result)
            times.append((k + 1) * dt)
            found.append([q["value"] for q in read(result)])
            for n, c in enumerate(ask.controllers):
                error = setpoints[n] - runner._value(result, after(c.measure))
                total = integral[n] + (error * dt / c.integral_time if c.integral_time else 0.0)
                raw = rest[n] + c.gain * (error + total)
                value = min(max(raw, c.lower if c.lower is not None else -math.inf), c.upper if c.upper is not None else math.inf)
                if value == raw or (raw - value) * c.gain * error < 0:
                    integral[n] = total
                manipulated[n] = value
                runner._input(point, c.manipulate)["value"] = value
            moved.append(list(manipulated))
    except StudyError as exc:
        if len(times) < 2:
            raise
        issues.append(Issue(Severity.WARNING, "dynamics_stopped", "issues.dynamics_stopped", params={"time": times[-1], "detail": str(exc)}))
    del found[len(times):], moved[len(times):]
    if min(v.residence_time for v in ask.vessels) < 2 * dt:
        issues.append(Issue(Severity.WARNING, "dynamics_coarse", "issues.dynamics_coarse"))
    return {"ok": True, "issues": issues, "setpoints": setpoints, "columns": {
        "time": {"unit": "s", "values": times},
        **{f"output_{n}": {"unit": u, "values": list(c)} for n, (u, c) in enumerate(zip(units, zip(*found)))},
        **{f"manipulated_{n}": {"unit": runner._input(point, c.manipulate)["unit"], "values": [m[n] for m in moved]}
           for n, c in enumerate(ask.controllers)}}}


def _check(ask: Request, steady: StudyRunner, start: Any) -> None:
    streams = [s["id"] for s in steady.base["streams"]]
    chosen = [v.stream for v in ask.vessels]
    if len(set(chosen)) != len(chosen) or not set(chosen) <= set(streams):
        raise StudyError("every vessel needs a stream of its own")
    written = {d.key() for d, _, _ in steady.sets}
    handled = [c.manipulate.key() for c in ask.controllers]
    if len(set(handled)) != len(handled) or written & set(handled):
        raise StudyError("a controlled input can have no other writer")
    for change in ask.changes:
        if change.variable.key() in written | set(handled):
            raise StudyError("a changed input can have no other writer")
        if change.time >= ask.duration:
            raise StudyError("a change comes after the end")
        steady._input(steady.base, change.variable)
    for c in ask.controllers:
        steady._input(steady.base, c.manipulate)
        steady._output(start, c.measure)
    for v in ask.outputs:
        steady._output(start, v)
