"""Flowsheet of units with inventories: streams between them, valves, controllers, delays and a schedule (T471, T484-T490).

One system 0 = f(t, y, y') is integrated for the whole flowsheet by `dae.solve`. Units without an inventory (mixer, splitter, heater, pump) act at once
and only pass material and enthalpy on, so every recycle must hold a unit with an inventory. Flows are set where fluid leaves an inventory: by a
valve between two pressures, by a given flow, or by the unit itself (`own_flows`).

Quantities are named by keys: "unit:ID:level", "stream:ID:flow", "stream:ID:x:COMPONENT" can be measured; "feed:ID:flow", "feed:ID:temperature",
"feed:ID:x:COMPONENT", "unit:ID:duty", "outlet:ID:PORT" (valve opening or flow), "setpoint:K", "signal:NAME" can be set.
"""

from __future__ import annotations

import bisect
import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from . import dae
from .fluid import Fluid, opening_share, running, valve_flow
from .units import Flow, R, Unit, View


@dataclass
class Outlet:
    """How the flow at an outlet is set. `kind`: "flow" (mol/s), "valve", or "hold": the steady flow times
    1 + `hold` (q/q0 - 1), with q the level of a liquid or the pressure of a vapour. The pressure behind is `P_down` or that of the unit `to`,
    plus `lost` (Pa) in the units on the way. `rate` is the flow, or the flow coefficient (m²) of the open valve."""

    kind: str
    rate: float
    opening: float = 1.0
    P_down: float = 101325.0
    to: str | None = None
    lost: float = 0.0
    characteristic: str = "linear"
    limit: float = 0.7
    hold: float = 0.0
    reference: float = 1.0
    quantity: str = "level"


@dataclass
class Feed:
    F: float
    T: float
    P: float
    z: np.ndarray
    h: float  # J/mol with formation


@dataclass
class PID:
    """u = bias + K [(b r - y) - (b r0 - y0)] + I + D with the derivative of the measurement through a filter T_d/N, output limits, and back-calculation:
    dI/dt = K e/T_i + (u_out - u)/T_t, which stops the integral from winding up (K. J. Åström, T. Hägglund, *Advanced PID Control*, ch. 3)."""

    measure: str
    output: str
    gain: float  # output per unit of measurement; positive raises the output when the measurement is low
    integral_time: float = math.inf
    derivative_time: float = 0.0
    setpoint: float | None = None  # None: the starting value
    lower: float = -math.inf
    upper: float = math.inf
    filter: float = 10.0  # N
    weight: float = 1.0  # b
    tracking_time: float | None = None  # T_t; None: sqrt(T_i T_d), or T_i without derivative action
    sensor_time: float = 0.0
    dead_time: float = 0.0
    actuator_time: float = 0.0
    start_output: float = 0.0
    start_value: float = 0.0


@dataclass
class Step:
    """A change at a time or when `measure` goes above or below `value`. `target` None ends the run."""

    target: str | None
    to: float = 0.0
    ramp: float = 0.0
    at: float | None = None
    measure: str | None = None
    above: bool = True
    value: float = 0.0
    name: str = ""


class History:
    """Past values for dead times; linear between the steps, the first value before the start."""

    def __init__(self) -> None:
        self.t: list[float] = []
        self.v: list[Any] = []

    def add(self, t: float, v: Any) -> None:
        if self.t and t <= self.t[-1]:
            self.v[-1] = v
            return
        self.t.append(t)
        self.v.append(v)

    def __call__(self, t: float) -> Any:
        if not self.t:
            raise ValueError("history")
        if t <= self.t[0]:
            return self.v[0]
        k = bisect.bisect_left(self.t, t)
        if k >= len(self.t):
            return self.v[-1]
        a, b = self.t[k - 1], self.t[k]
        s = (t - a) / (b - a)
        return self.v[k - 1] + s * (self.v[k] - self.v[k - 1])


class Plant:
    def __init__(self, fluid: Fluid) -> None:
        self.f = fluid
        self.units: dict[str, Unit] = {}
        self.starts: dict[str, np.ndarray] = {}
        self.feeds: dict[str, Feed] = {}  # by stream
        self.outlets: dict[tuple[str, str], Outlet] = {}
        self.links: list[tuple[Any, ...]] = []  # in the order of evaluation, see `flows`
        self.enter: dict[tuple[str, str], str] = {}  # (unit, inlet port) -> stream
        self.products: list[str] = []  # streams that leave the plant
        self.loops: list[PID] = []
        self.steps: list[Step] = []
        self.inputs: dict[str, float] = {}
        self.issues: list[tuple[str, dict[str, Any]]] = []

    # ---- building
    def add(self, uid: str, unit: Unit, start: np.ndarray, inlets: dict[str, str] | None = None) -> None:
        self.units[uid], self.starts[uid] = unit, start
        self.inputs |= {f"unit:{uid}:{name}": value for name, value in unit.inputs().items()}
        for port, stream in (inlets or {}).items():
            self.enter[uid, port] = stream

    def feed(self, stream: str, flow: float, T: float, P: float, z: np.ndarray, h: float | None = None) -> Flow:
        z = np.asarray(z, dtype=float) / float(np.sum(z))
        self.feeds[stream] = Feed(flow, T, P, z, self.enthalpy(T, P, z) if h is None else h)
        self.links.append(("feed", stream))
        self.inputs |= {f"feed:{stream}:flow": flow, f"feed:{stream}:temperature": T}
        return Flow(flow * z, flow * self.feeds[stream].h)

    def outlet(self, stream: str, uid: str, port: str, rule: Outlet | None = None) -> None:
        """`stream` leaves `port` of `uid`; without a rule the unit sets its flow."""
        self.links.append(("outlet", stream, uid, port))
        if rule:
            self.outlets[uid, port] = rule
            self.inputs[f"outlet:{uid}:{port}"] = rule.opening if rule.kind == "valve" else rule.rate

    def mix(self, stream: str, sources: list[str]) -> None:
        self.links.append(("mix", stream, sources))

    def divide(self, source: str, shares: dict[str, float], uid: str = "") -> None:
        self.links.append(("divide", source, shares, uid))

    def change(self, stream: str, source: str, uid: str = "", duty: float = 0.0, work: float = 0.0) -> None:
        """A unit that adds `duty` (W) and `work` (J/mol)."""
        self.links.append(("change", stream, source, uid, work))
        self.inputs[f"unit:{uid}:duty"] = duty

    def delay(self, stream: str, source: str, moles: float) -> None:
        """Plug flow without mixing through a line that holds `moles` (T486): a front leaves when that much has passed."""
        self.links.append(("delay", stream, source, moles))

    def enthalpy(self, T: float, P: float, z: np.ndarray) -> float:
        beta, x, y = self.f.split(T, P, z)
        return (1 - beta) * (self.f.liquid(T, P, x).h if beta < 1 else 0.0) + beta * (self.f.vapour(T, P, y).h if beta > 0 else 0.0)

    # ---- the system
    def _layout(self) -> None:
        self.slices, k = {}, 0
        for uid, unit in self.units.items():
            self.slices[uid] = slice(k, k + unit.size)
            k += unit.size
        self.lines = [link for link in self.links if link[0] == "delay"]
        self.passed_at = k  # moles passed through every delay
        k += len(self.lines)
        self.loop_at = k  # per loop: integral, derivative filter, sensor, actuator
        k += 4 * len(self.loops)
        self.size = k
        ones = np.ones(k)
        for uid, unit in self.units.items():
            ones[self.slices[uid]] = unit.mass
        self.mass = ones
        self._views: dict[str, tuple[bytes, View]] = {}

    def views(self, y: np.ndarray) -> dict[str, View]:
        out = {}
        for uid, unit in self.units.items():
            part = y[self.slices[uid]]
            key = part.tobytes() + bytes([getattr(unit, "two", False)])
            known = self._views.get(uid)
            if known is None or known[0] != key:
                known = (key, unit.view(part))
                self._views[uid] = known
            out[uid] = known[1]
        return out

    def _input(self, t: float) -> dict[str, float]:
        if not self.ramps:
            return self.inputs
        out = dict(self.inputs)
        for key, low, high, a, b in self.ramps:
            out[key] = low + (high - low) * min(max((t - a) / (b - a), 0.0), 1.0)
        return out

    def _fresh(self, key: str) -> bool:
        """A measurement of a unit follows from its state alone; one of a stream needs the flows of this moment."""
        return key.startswith("unit:")

    def measured(self, key: str, views: dict[str, View], flows: dict[str, Flow] | None, given: dict[str, float] | None = None) -> float:
        kind, name, *rest = key.split(":")
        if kind == "unit":
            values = views[name].values
            if rest[0] in values:
                return values[rest[0]]
            port, what, comp = rest
            return float(views[name].out[port].z[self.f.ids.index(comp)])
        assert flows is not None
        n = flows[name].n
        F = float(n.sum())
        if rest[0] == "flow":
            return F
        if rest[0] == "mass_flow":
            return float(self.f.MW @ n)
        return float(n[self.f.ids.index(rest[1])]) / F if F > 0 else 0.0

    def _control(self, t: float, y: np.ndarray, views: dict[str, View], given: dict[str, float]) -> tuple[dict[str, float], list[tuple[float, ...]]]:
        """Inputs with the outputs of the controllers in place; a cascade's master comes before its slave in `loops`."""
        if not self.loops:
            return given, []
        given, rows = dict(given), []
        for k, c in enumerate(self.loops):
            integral, slow, seen, valve = y[self.loop_at + 4 * k:self.loop_at + 4 * k + 4]
            if c.dead_time and not c.sensor_time:
                pv = float(self.signals[k](t - c.dead_time)) if self.signals[k].t else c.start_value
            else:
                pv = float(seen) if c.sensor_time or not self._fresh(c.measure) else self.measured(c.measure, views, None)
            sp = given.get(f"setpoint:{k}", c.setpoint)
            wish = c.start_output + c.gain * ((c.weight * sp - pv) - (c.weight * c.setpoint - c.start_value)) + integral
            if c.derivative_time:
                wish -= c.gain * c.filter * (pv - slow)
            u = min(max(wish, c.lower), c.upper)
            out = float(valve) if c.actuator_time else u
            given[c.output] = out
            rows.append((pv, sp, wish, u, out))
        return given, rows

    def flows(self, t: float, y: np.ndarray, views: dict[str, View], given: dict[str, float]) -> tuple[dict[str, Flow], dict[str, dict[str, float]]]:
        streams: dict[str, Flow] = {}
        left: dict[str, dict[str, float]] = {uid: {} for uid in self.units}
        own: dict[str, dict[str, float]] = {}
        k = 0
        for link in self.links:
            kind = link[0]
            if kind == "feed":
                feed = self.feeds[link[1]]
                F, T = given[f"feed:{link[1]}:flow"], given[f"feed:{link[1]}:temperature"]
                z, h = self._feed_state(link[1], feed, T, given)
                streams[link[1]] = Flow(F * z, F * h)
            elif kind == "outlet":
                _, stream, uid, port = link
                source = views[uid].out[port]
                rule = self.outlets.get((uid, port))
                if rule is None:
                    if uid not in own:
                        own[uid] = self.units[uid].own_flows(views[uid])
                    F = own[uid][port]
                else:
                    value = given[f"outlet:{uid}:{port}"]
                    if rule.kind == "flow":
                        F = max(value, 0.0)
                    elif rule.kind == "hold":
                        F = max(value * (1 + rule.hold * (views[uid].values[rule.quantity] / rule.reference - 1)), 0.0)
                    else:
                        behind = (views[rule.to].values["pressure"] if rule.to else given.get(f"product:{stream}:pressure", rule.P_down)) + rule.lost
                        F = valve_flow(rule.rate * opening_share(value, rule.characteristic), source.P, behind, source.v, self.f.molar_mass(source.z), source.gas, rule.limit)
                    F *= running(source.held, 1e-5 * self.scale)
                    left[uid][port] = left[uid].get(port, 0.0) + F
                streams[stream] = Flow(F * source.z, F * source.h)
            elif kind == "mix":
                streams[link[1]] = Flow(sum(streams[s].n for s in link[2]), sum(streams[s].H for s in link[2]))
            elif kind == "divide":
                a = streams[link[1]]
                for stream, share in link[2].items():
                    share = given.get(f"unit:{link[3]}:{stream}", share)
                    streams[stream] = Flow(share * a.n, share * a.H)
            elif kind == "change":
                a = streams[link[2]]
                streams[link[1]] = Flow(a.n, a.H + given[f"unit:{link[3]}:duty"] + link[4] * float(a.n.sum()))
            else:  # delay
                a = streams[link[2]]
                F = float(a.n.sum())
                row = self.past[k](float(y[self.passed_at + k]) - link[3]) if self.past else np.append(a.n, a.H) / F
                streams[link[1]] = Flow(F * row[:-1], F * float(row[-1]))
                k += 1
        return streams, left

    def _feed_state(self, stream: str, feed: Feed, T: float, given: dict[str, float]) -> tuple[np.ndarray, float]:
        parts = {i: given[key] for i, cid in enumerate(self.f.ids) if (key := f"feed:{stream}:x:{cid}") in given}
        if not parts and T == feed.T:
            return feed.z, feed.h
        key = (T, tuple(parts.items()))
        known = self._feed_cache.get(stream)
        if known and known[0] == key:
            return known[1]
        z = feed.z.copy()
        if parts:  # the other components share the rest in their old proportions
            others = [i for i in range(self.f.nc) if i not in parts]
            rest = 1 - sum(parts.values())
            for i, v in parts.items():
                z[i] = v
            if others:
                old = feed.z[others].sum()
                z[others] = max(rest, 0.0) * (feed.z[others] / old if old > 0 else 1 / len(others))
            z = z / z.sum()
        found = z, self.enthalpy(T, feed.P, z)
        self._feed_cache[stream] = (key, found)
        return found

    def f_(self, t: float, y: np.ndarray) -> np.ndarray:
        views = self.views(y)
        given, rows = self._control(t, y, views, self._input(t))
        streams, left = self.flows(t, y, views, given)
        d = np.empty(self.size)
        for uid, unit in self.units.items():
            came = {port: streams[self.enter[uid, port]] for port in unit.inlets if (uid, port) in self.enter}
            prefix = f"unit:{uid}:"
            mine = {key[len(prefix):]: v for key, v in given.items() if key.startswith(prefix)}
            d[self.slices[uid]] = unit.rest(y[self.slices[uid]], views[uid], came, left[uid], mine)
        for k, link in enumerate(self.lines):
            d[self.passed_at + k] = streams[link[2]].n.sum()
        for k, (c, (pv, sp, wish, u, out)) in enumerate(zip(self.loops, rows)):
            base = self.loop_at + 4 * k
            Ti, Td = c.integral_time, c.derivative_time
            Tt = c.tracking_time or (math.sqrt(Ti * Td) if Td and math.isfinite(Ti) else Ti if math.isfinite(Ti) else 1.0)
            d[base] = (c.gain * (sp - pv) / Ti if math.isfinite(Ti) else 0.0) + ((u - wish) / Tt if math.isfinite(Ti) else 0.0)
            d[base + 1] = (pv - y[base + 1]) * c.filter / Td if Td else 0.0
            if c.dead_time:
                now = self.signals[k](t - c.dead_time)
            else:
                now = self.measured(c.measure, views, streams)
            d[base + 2] = (now - y[base + 2]) / max(c.sensor_time, self.quick) if c.sensor_time or c.dead_time or not self._fresh(c.measure) else 0.0
            d[base + 3] = (u - y[base + 3]) / c.actuator_time if c.actuator_time else 0.0
        return d

    def crossing(self, t: float, y: np.ndarray) -> np.ndarray:
        """Rates of the books (T471): moles of each component and J that cross the boundary of the plant, and moles made. They do not enter the
        system; `run` integrates them with the weights of the method, so that a unit that loses material shows up."""
        views = self.views(y)
        given = self._control(t, y, views, self._input(t))[0]
        streams, left = self.flows(t, y, views, given)
        self.f_(t, y)  # sets heat_in
        nc = self.f.nc
        crossed, H, made = np.zeros(nc), sum(unit.heat_in for unit in self.units.values()), np.zeros(nc)
        for uid, unit in self.units.items():
            made += unit.made(views[uid])
        for link in self.links:
            if link[0] == "feed":
                crossed, H = crossed + streams[link[1]].n, H + streams[link[1]].H
            elif link[0] == "change":
                H += streams[link[1]].H - streams[link[2]].H
        for s in self.products:
            crossed, H = crossed - streams[s].n, H - streams[s].H
        for link in self.lines:  # what a line holds is not an inventory of a unit
            crossed, H = crossed + streams[link[1]].n - streams[link[2]].n, H + streams[link[1]].H - streams[link[2]].H
        return np.concatenate([crossed, [H], made])

    def _pattern(self) -> np.ndarray:
        """Where the derivatives of the system can differ from 0."""
        out = np.zeros((self.size, self.size), dtype=bool)
        measured = {c.measure.split(":")[1] for c in self.loops if c.measure.startswith("unit:")}
        for uid, unit in self.units.items():
            part = self.slices[uid]
            own, seen = unit.pattern()
            if uid in measured:
                seen = np.ones(unit.size, dtype=bool)
            out[part, part] = own
            columns = np.arange(part.start, part.stop)[seen]
            out[:, columns] = True
        out[:, self.passed_at:] = True
        return out

    # ---- running
    def held(self, y: np.ndarray) -> tuple[np.ndarray, float]:
        n, E = np.zeros(self.f.nc), 0.0
        for uid, unit in self.units.items():
            a, b = unit.content(y[self.slices[uid]])
            n, E = n + a, E + b
        return n, E

    def begin(self) -> np.ndarray:
        self._layout()
        self.ramps: list[tuple[str, float, float, float, float]] = []
        self.past: list[History] = []
        self.signals = [History() for _ in self.loops]
        self._feed_cache: dict[str, Any] = {}
        y = np.zeros(self.size)
        self.scale = 1.0
        for uid in self.units:
            y[self.slices[uid]] = self.starts[uid]
        self.scale = float(self.held(y)[0].sum()) / max(len(self.units), 1)
        views = self.views(y)
        streams, _ = self.flows(0.0, y, views, self.inputs)
        for k, link in enumerate(self.lines):
            a = streams[link[2]]
            history = History()
            history.add(0.0, np.append(a.n, a.H) / float(a.n.sum()))
            self.past.append(history)
        for k, c in enumerate(self.loops):
            pv = self.measured(c.measure, views, streams)
            c.start_value = pv
            if c.setpoint is None:
                c.setpoint = pv
        for k, c in enumerate(self.loops):
            pv = c.start_value
            c.start_output = self.inputs[c.output] if c.output in self.inputs else self._now(c.output)
            self.signals[k].add(0.0, pv)
            y[self.loop_at + 4 * k:self.loop_at + 4 * k + 4] = 0.0, pv, pv, c.start_output
        return y

    def run(self, end: float, rtol: float = 1e-6, points: int = 200, progress: Any = None, max_step: float = math.inf) -> "Run":
        y = self.begin()
        self.quick = 1e-3 * end
        typical = np.ones(self.size)
        for uid, unit in self.units.items():
            typical[self.slices[uid]] = unit.typical
        for k, c in enumerate(self.loops):
            pv = abs(c.setpoint or 0.0) + abs(c.start_value) + 1e-6
            typical[self.loop_at + 4 * k:self.loop_at + 4 * k + 4] = abs(c.gain) * pv + 1e-6, pv, pv, abs(c.start_output) + 1e-3
        moles = float(sum(unit.typical[0] for unit in self.units.values())) or 1.0
        typical[self.passed_at:self.loop_at] = moles
        atol = rtol * 1e-2 * typical
        pattern = self._pattern()
        book = np.zeros(2 * self.f.nc + 1)
        quickest = min([c.dead_time for c in self.loops if c.dead_time] + [math.inf])
        t, out = 0.0, Run(self)
        y = dae.consistent(self.f_, t, y, self.mass, typical)
        out.start(y)
        waiting = sorted((s for s in self.steps if s.at is not None), key=lambda s: s.at)
        watching = [s for s in self.steps if s.at is None]
        stop = None

        def probe(at: float, v: np.ndarray) -> tuple[np.ndarray, list[np.ndarray], list[float]]:
            views = self.views(v)
            streams, _ = self.flows(at, v, views, self._control(at, v, views, self._input(at))[0])
            sources = [streams[link[2]] for link in self.lines]
            return v, [np.append(a.n, a.H) / max(float(a.n.sum()), 1e-300) for a in sources], [self.measured(c.measure, views, streams) if c.dead_time else 0.0 for c in self.loops]

        def jumps(a: list[np.ndarray], b: list[np.ndarray]) -> bool:
            size = np.append(np.ones(self.f.nc), 30 * R * 300)
            return any(np.max(abs(x - y) / size) > 0.01 for x, y in zip(a, b))

        def accepted(at: float, v: np.ndarray, piece: tuple[Any, ...]) -> bool | str:
            start, h, y0, q = piece
            book[:] += h * dae.integral((at - start) / h) @ np.array([self.crossing(start + c * h, y0 + c * (q[0] + c * (q[1] + c * q[2]))) for c in dae.C])
            if self.lines or any(c.dead_time for c in self.loops):
                seen = {share: probe(start + share * (at - start), y0 + (c := share * (at - start) / h) * (q[0] + c * (q[1] + c * q[2]))) for share in (0.25, 0.5, 0.75)}
                seen[1.0] = probe(at, v)
                if len(self.lines) > 1:  # a front that comes out of one line and enters the next is no step of the solver: find where it is
                    low = 0.0
                    for high in list(seen):
                        a, b = low, high
                        for _ in range(10):
                            before = seen[a][1] if a else [h_.v[-1] for h_ in self.past]
                            if not jumps(before, seen[b][1]):
                                break
                            m = 0.5 * (a + b)
                            c = m * (at - start) / h
                            seen[m] = probe(start + m * (at - start), y0 + c * (q[0] + c * (q[1] + c * q[2])))
                            a, b = (a, m) if jumps(before, seen[m][1]) else (m, b)
                        low = high
                for share in sorted(seen):  # read with the old history, then store
                    w, flows, signals = seen[share]
                    for k in range(len(self.lines)):
                        self.past[k].add(float(w[self.passed_at + k]), flows[k])
                    for k, loop in enumerate(self.loops):
                        if loop.dead_time:
                            self.signals[k].add(start + share * (at - start), signals[k])
            if progress:
                progress(at)
            return self._look(at, v)

        def leave(step: Step) -> bool:
            """Carry out a step of the schedule; true if it ends the run."""
            out.log.append((t, step))
            if step.target is None:
                return True
            now = self._input(t)[step.target] if step.target in self.inputs else self._now(step.target)
            self.ramps = [r for r in self.ramps if r[0] != step.target]
            if step.ramp > 0:
                self.ramps.append((step.target, now, step.to, t, t + step.ramp))
                self.inputs[step.target] = step.to
            else:
                self.inputs[step.target] = step.to
            return False

        while t < end and stop is None:
            while waiting and waiting[0].at <= t + 1e-12 * end:
                if leave(waiting.pop(0)):
                    stop = "schedule"
            if stop:
                break
            y = dae.consistent(self.f_, t, y, self.mass, typical)
            until = min([end] + [s.at for s in waiting[:1]] + [r[4] for r in self.ramps if r[4] > t + 1e-12 * end])
            self.found = None
            events = [self._watch(s) for s in watching]
            kept = [uid for uid, unit in self.units.items() if unit.margins(y[self.slices[uid]], self.views(y)[uid])]
            events += [lambda at, v, uid=uid: self.units[uid].margins(v[self.slices[uid]], self.views(v)[uid])[0] for uid in kept]
            events.append(self._fullest)
            line = min([link[3] / max(self._through(t, y, link), 1e-300) for link in self.lines] + [math.inf]) * 0.95
            piece = dae.solve(self.f_, (t, until), y, self.mass, rtol, atol, events, max_step=min(quickest, line, max_step), accepted=accepted, typical=typical, pattern=pattern)
            out.add(piece, dict(self.inputs), list(self.ramps), {uid: getattr(unit, "two", None) for uid, unit in self.units.items()})
            t, y = piece.t[-1], piece.y[-1].copy()
            self.ramps = [r for r in self.ramps if r[4] > t + 1e-12 * end]
            if piece.event is not None and 0 <= piece.event < len(watching):
                if leave(watching.pop(piece.event)):
                    stop = "schedule"
            elif piece.event is not None:
                views = self.views(y)
                for uid, unit in self.units.items():
                    told = unit.check(y[self.slices[uid]], views[uid])
                    if told and told[0] == "switch":
                        y[self.slices[uid]] = told[1]
                    elif told and told[0] == "stop":
                        stop = told[1]
                        self.issues.append((told[1], {"target": uid, "time": round(t, 3)}))
        out.finish(t, y, stop, book)
        return out

    def _now(self, key: str) -> float:
        """Present value of an input that nobody has set yet."""
        kind, name, *rest = key.split(":")
        if kind == "setpoint":
            return float(self.loops[int(name)].setpoint or 0.0)
        if kind == "feed" and rest[0] == "x":
            return float(self.feeds[name].z[self.f.ids.index(rest[1])])
        if kind == "product":
            return next(rule.P_down for link in self.links if link[0] == "outlet" and link[1] == name for rule in [self.outlets[link[2], link[3]]])
        raise KeyError(key)

    def _through(self, t: float, y: np.ndarray, link: tuple[Any, ...]) -> float:
        views = self.views(y)
        streams, _ = self.flows(t, y, views, self._control(t, y, views, self._input(t))[0])
        return float(streams[link[2]].n.sum())

    def _watch(self, s: Step) -> Any:
        def g(t: float, y: np.ndarray) -> float:
            views = self.views(y)
            streams = None
            if not self._fresh(s.measure):
                streams, _ = self.flows(t, y, views, self._control(t, y, views, self._input(t))[0])
            return self.measured(s.measure, views, streams) - s.value

        g.direction = 1 if s.above else -1  # type: ignore[attr-defined]
        return g

    def _fullest(self, t: float, y: np.ndarray) -> float:
        views = self.views(y)
        return max(unit.fullness(views[uid]) for uid, unit in self.units.items())

    def _look(self, t: float, y: np.ndarray) -> bool | str:
        """Checks of the units after a step; true if the integration has to stop here, "again" if a unit has changed its equations."""
        views, halt = self.views(y), False
        again = False
        for uid, unit in self.units.items():
            told = unit.check(y[self.slices[uid]], views[uid])
            if told is None:
                continue
            if told[0] == "again":
                again = True
            elif told[0] == "warn":
                self.issues.append((told[1], {"target": uid, "time": round(t, 3)}))
            else:
                if told[0] == "switch":  # done by the caller, who asks again
                    unit.two = not unit.two
                halt = True
        return halt or ("again" if again else False)


@dataclass
class Run:
    plant: Plant
    pieces: list[Any] = field(default_factory=list)
    log: list[tuple[float, Step]] = field(default_factory=list)

    def start(self, y: np.ndarray) -> None:
        self.first = y.copy()
        self.n0, self.E0 = self.plant.held(y)

    def add(self, piece: Any, inputs: dict[str, float], ramps: list[Any], phases: dict[str, Any]) -> None:
        self.pieces.append((piece, inputs, ramps, phases))

    def finish(self, t: float, y: np.ndarray, stop: str | None, book: np.ndarray) -> None:
        self.end, self.last, self.stop = t, y, stop
        p = self.plant
        n, E = p.held(y)
        nc = p.f.nc
        self.moved = book
        moved = float(abs(p.f.MW) @ (self.n0 + abs(book[:nc]))) or 1.0
        self.material_error = float(p.f.MW @ (n - self.n0 - book[:nc] - book[nc + 1:])) / moved
        self.component_errors = (n - self.n0 - book[:nc] - book[nc + 1:]) / (np.sum(self.n0) + np.sum(abs(book[:nc])))
        self.energy_gap = E - self.E0 - float(book[nc])
        self.evaluations = sum(q[0].evaluations for q in self.pieces)
        self.steps = sum(q[0].steps for q in self.pieces)

    def rows(self, times: list[float]) -> list[tuple[float, dict[str, View], dict[str, Flow], dict[str, float], list[tuple[float, ...]]]]:
        """Views, streams, inputs and controllers at the wanted times."""
        p, out = self.plant, []
        for t in times:
            piece, inputs, ramps, phases = next((q for q in self.pieces if t <= q[0].t[-1]), self.pieces[-1])
            y = piece.y[0] if t <= piece.t[0] else piece(t)
            p.inputs, p.ramps = inputs, ramps
            for uid, two in phases.items():
                if two is not None:
                    p.units[uid].two = two  # type: ignore[attr-defined]
            views = p.views(y)
            given, loops = p._control(t, y, views, p._input(t))
            out.append((t, views, p.flows(t, y, views, given)[0], given, loops))
        return out
