"""Every stream of a flowsheet as an unknown, every unit as a block of equations (T286, T511, T512).

`simultaneous.py` cuts the loops at the tear streams and differentiates whole passes. Here nothing is cut. A
stream s has the unknowns x_s = (component flows, enthalpy flow, pressure, temperature, vapour fraction), and a unit
with the inlets x_in and the free inputs p contributes, for each outlet,

    x_out − G_unit(x_in, p) = 0

Design targets are further equations with an adjusted input each. All of it is one sparse Newton system, so couplings
between units (loops in loops, a target in one unit that an input of another must meet) need no order of solution.

G is the unit model of the sequential solver, so both solve the same equations. What changes is the Jacobian: a change
does not run through the plant, each unit answers for itself. Units that mix, split, heat, throttle or flash have exact
derivatives, through the implicit function theorem at their flash (`flash_derivatives.py`). The others, columns and
reactors above all, are differentiated by moving one inlet value at a time.

Temperature and vapour fraction follow from flows, enthalpy and pressure. They are unknowns so that a unit receives the
state that the unit before it calculated. Flashing it again could turn a saturated vapour into a slightly wet one, which
a compressor rightly refuses.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .adapter import Severity, Target
from .adapters.reference import (
    _HEATER_OFFSETS, _ZERO_FLOW, _empty, _InputError, _outlet_pressure, _splitter_basis,
    _State, _supercritical, _thermal_spec,
)
from .flash_derivatives import flash_derivatives
from .simultaneous import _STEP, _Failed, _issue, _System

_ONE_PHASE = 1e-12
EXACT = frozenset({"mixer", "splitter", "component_splitter", "heater", "valve", "flash"})


class Equations(_System):
    """The system that `simultaneous._Solver` solves, with all streams in place of the tears."""

    def __init__(self, doc: dict[str, Any]) -> None:
        super().__init__(doc)
        self.exact = self.differenced = 0
        self.tears = [s.id for s in self.fs.streams]
        self.width = self.n + 4
        self.place = {sid: k * self.width for k, sid in enumerate(self.tears)}

    # ---- unknowns

    def _row(self, sid: str, st: _State, like: _State | None = None) -> list[float]:
        if st.F <= _ZERO_FLOW or st.zs is None:
            own = [0.0] * (self.n + 1) + [st.P, st.T, (like.VF if like and like.VF is not None else 0.0)]
        else:
            own = [st.F * z for z in st.zs] + [st.F * float(st.H or 0.0), st.P, st.T, float(st.VF or 0.0)]
        return [*own, *self.solid_flows(sid, st)]

    def vector(self, tears: dict[str, Any], values: list[float]) -> list[float]:
        return [v for sid in self.tears for v in self._row(sid, tears[sid])] + list(values)

    def _state(self, sid: str, row: Any) -> _State:
        return self.with_solids(sid, self._fluid(row), row[self.n + 4:])

    def _fluid(self, row: Any) -> _State:
        flows = [max(float(v), 0.0) for v in row[: self.n]]
        F = sum(flows)
        H, P, T, share = (float(v) for v in row[self.n:self.n + 4])
        if not (T > 0 and P > 0):
            raise _Failed(_failure("T or P"))
        if F <= _ZERO_FLOW:
            return _empty(T, P)
        share = 0.0 if share < _ONE_PHASE else 1.0 if share > 1.0 - _ONE_PHASE else share  # a step leaves round-off behind
        state = _State(T, P, F, [f / F for f in flows], H / F, share)
        state.unsettled = True  # type: ignore[attr-defined]  # H and T agree only at the solution
        return state

    def start(self, passes: int) -> dict[str, Any]:
        self.tears, self.width = self.loops, self.n + 2
        super().start(passes)
        self.tears, self.width = list(self.place), self.n + 4 + self.solid_width
        self.place = {sid: k * self.width for k, sid in enumerate(self.tears)}
        states = self.first
        largest = max(st.F for st in states.values())
        self.scale = []
        for sid in self.tears:
            st = states[sid]
            flow = max(st.F, 1e-3 * largest)
            self.scale += [flow] * self.n + [max(abs(st.F * (st.H or 0.0)), 1e4 * flow), max(st.P, 1.0), 300.0, 1.0, *[self.solid_scale] * self.solid_width]
        self.scale += [a.upper - a.lower for a in self.adjust]
        return states

    # ---- equations

    def evaluate(self, x: list[float], like: dict[str, Any], base: dict[str, Any] | None = None, column: int | None = None) -> dict[str, Any]:
        first = len(self.tears) * self.width
        values = [float(v) for v in x[first:]]
        given = {sid: self._state(sid, x[k:k + self.width]) for sid, k in self.place.items()}
        fs, returned, results = self.flowsheet(values), {}, {}
        for uid in self.order:
            outlets, results[uid] = self.unit(uid, given, fs)
            returned.update(outlets)
        g = [v for sid in self.tears for v in self._row(sid, returned[sid], given[sid])]
        r = [(a - b) / c for a, b, c in zip(x, g, self.scale)]
        # A target at a stream looks at the unknowns, so its derivatives need no unit.
        observed = [self.observe(k, given, results) for k in range(len(self.adjust))]
        r += [(y - a.target.value) / max(1.0, abs(a.target.value)) for y, a in zip(observed, self.adjust)]
        return {"r": r, "tears": given, "states": {}, "returned": returned, "fs": fs, "results": results, "observed": observed, "values": values}

    def jacobian(self, x: list[float], point: dict[str, Any]) -> Any:
        """d r / d (x / scale), unit by unit."""
        from scipy.sparse import csc_matrix, identity

        size, first = len(self.scale), len(self.tears) * self.width
        scale = np.array(self.scale)
        entries: list[tuple[int, int, float]] = []

        def block(row: int, column: int, values: Any) -> None:
            for i, j in zip(*np.nonzero(values)):
                entries.append((row + int(i), column + int(j), -float(values[i, j])))

        seen: dict[str, list[int]] = {}  # targets that look at a result of the unit
        for k, a in enumerate(self.adjust):
            if a.observe.kind == "unit":
                seen.setdefault(a.observe.id, []).append(k)
        for uid in self.order:
            blocks = None if uid in seen else self._exact(uid, point)
            if blocks is None:
                blocks = self._moved(uid, x, point, seen.get(uid, []), entries)
                self.differenced += 1
            else:
                self.exact += 1
            for (out, into), values in blocks.items():
                block(self.place[out], self.place[into], values)
        for k, a in enumerate(self.adjust):
            uid = self.owner[k]
            size_k = _STEP * self.scale[first + k]
            step = -size_k if x[first + k] + size_k > a.upper else size_k
            moved = list(point["values"])
            moved[k] += step
            outlets, results = self.unit(uid, point["tears"], self.flowsheet(moved))
            for sid, st in outlets.items():
                change = (np.array(self._row(sid, st)) - np.array(self._row(sid, point["returned"][sid]))) / step
                block(self.place[sid], first + k, change[:, None])
            for other in seen.get(uid, []):
                entries.append((first + other, first + k, self._target(other, point["tears"], {uid: results}, point) / step))
            if a.observe.kind == "stream":
                self._stream_target(k, point, entries)
        rows, cols, data = zip(*entries) if entries else ((), (), ())
        # In the units of the document so far; the residuals of the streams are divided by their scale, the targets already are.
        left = np.concatenate([1.0 / scale[:first], np.ones(size - first)])
        J = csc_matrix((np.array(data) * left[list(rows)] * scale[list(cols)], (rows, cols)), shape=(size, size)) if entries else csc_matrix((size, size))
        ones = identity(size, format="lil")
        for k in range(first, size):
            ones[k, k] = 0.0
        return csc_matrix(J + ones)

    def _target(self, k: int, states: dict[str, Any], results: dict[str, Any], point: dict[str, Any]) -> float:
        goal = max(1.0, abs(self.adjust[k].target.value))
        return (self.observe(k, states, results) - point["observed"][k]) / goal

    def _stream_target(self, k: int, point: dict[str, Any], entries: list[tuple[int, int, float]]) -> None:
        sid = self.adjust[k].observe.id
        row = np.array(self._row(sid, point["tears"][sid]))
        first = len(self.tears) * self.width
        for j in range(self.width):
            step = 1e-6 * self.scale[self.place[sid] + j]
            if j == self.n + 3 and row[j] + step > 1.0:
                step = -step
            for _ in range(12):  # a pH can jump over a millionth of a flow: then a smaller step
                moved = row.copy()
                moved[j] += step
                change = self._target(k, {sid: self._state(sid, moved)}, {}, point)
                if abs(change) < 1e-4:
                    break
                step *= 0.1 if abs(change) < 1e-2 else 0.01
            value = change / step
            if value:
                entries.append((first + k, self.place[sid] + j, value))

    def _moved(self, uid: str, x: list[float], point: dict[str, Any], seen: list[int], entries: list[tuple[int, int, float]]) -> dict[tuple[str, str], Any]:
        """The Jacobian of a unit by moving its inlets, one value at a time."""
        first = len(self.tears) * self.width
        found: dict[tuple[str, str], Any] = {}
        positive = self.positive()
        here = {sid: np.array(self._row(sid, point["returned"][sid], point["tears"][sid])) for sid in self.outs.get(uid, {}).values()}
        for into in self.ins.get(uid, {}).values():
            k = self.place[into]
            row = np.array(x[k:k + self.width])
            for out in here:
                found[out, into] = np.zeros((self.width, self.width))
            for j in range(self.width):
                step = _STEP * self.scale[k + j]
                if j in positive:
                    step = min(step, max(1e-2 * row[j], 1e-3 * step))
                elif j == self.n + 3:
                    if row[j] in (0.0, 1.0):  # a saturated or single phase stays one
                        continue
                    step = min(step, 0.5 * row[j], 0.5 * (1.0 - row[j]))
                for signed in (step, -step):
                    moved = row.copy()
                    moved[j] += signed
                    try:
                        outlets, results = self.unit(uid, {**point["tears"], into: self._state(into, moved)}, point["fs"])
                        break
                    except _Failed:
                        if signed < 0:
                            raise
                for out, st in outlets.items():
                    found[out, into][:, j] = (np.array(self._row(out, st, point["tears"][out])) - here[out]) / signed
                for target in seen:
                    value = self._target(target, point["tears"], {uid: results}, point) / signed
                    if value:
                        entries.append((first + target, k + j, value))
        return found

    # ---- exact derivatives

    def _exact(self, uid: str, point: dict[str, Any]) -> dict[tuple[str, str], Any] | None:
        """The Jacobian of a unit of `EXACT`, or None if this one needs differences."""
        u = point["fs"].unit(uid)
        if u.type not in EXACT or u.thermo is not None:
            return None
        if ((u.type == "splitter" and _splitter_basis(u) != "split_")
                or (u.type == "heater" and any(name in u.specs for name in _HEATER_OFFSETS))):
            return None  # use finite differences of the same unit calculation
        inlets = {port: point["tears"][sid] for port, sid in self.ins.get(uid, {}).items()}
        if any(st.F <= _ZERO_FLOW or self.parts(self.ins[uid][port], st, point["fs"]) for port, st in inlets.items()):
            return None
        try:
            return getattr(self, f"_{'heater' if u.type in ('valve', 'flash') else u.type}")(u, inlets, self.ins[uid], self.outs[uid], point)
        except (_InputError, ValueError, ArithmeticError, np.linalg.LinAlgError, AttributeError):
            return None

    def _flash(self, flows: Any, P: float, spec: str, value: float) -> tuple[Any, list[Any], Any]:
        """Solved flash, its phases (vapour first) and their derivatives to the feed flows, P and the value."""
        F = float(flows.sum())
        res = self.th.flash_raw([float(f) for f in flows / F], **{"P": P, spec: value / F if spec == "H" else value})
        gas = getattr(res, "gas", None)
        phases = ([gas] if gas is not None else []) + list(res.liquids)
        betas = [1.0] if len(phases) == 1 else list(res.betas)
        if len(betas) != len(phases) or (spec == "VF" and (gas is None or len(phases) == 1)):
            raise ValueError("no derivatives for these phases")
        return res, phases, flash_derivatives(phases, betas, flows, spec)

    def _whole(self, flows: Any, P: float, spec: str, value: float) -> Any:
        """Rows of an outlet that takes the whole flash; columns: feed flows, P, value."""
        n = self.n
        res, phases, moved = self._flash(flows, P, spec, value)
        rows = np.zeros((self.width, n + 2))
        rows[:n, :n] = np.eye(n)
        rows[n] = moved.enthalpy.sum(axis=0)
        rows[n + 1, n] = 1.0
        rows[n + 2] = moved.T
        if len(phases) > 1 and res.gas is not None:
            F, V = float(flows.sum()), float(res.betas[0])
            rows[n + 3] = (moved.amounts[0].sum(axis=0) - V * np.concatenate([np.ones(n), [0.0, 0.0]])) / F
        return rows

    def _mixer(self, u: Any, inlets: dict[str, Any], ins: dict[str, str], outs: dict[str, str], point: dict[str, Any]) -> dict[tuple[str, str], Any]:
        n = self.n
        rows = np.array([self._row("", st) for st in inlets.values()])
        lowest = min(inlets, key=lambda port: inlets[port].P)
        P = u.specs["pressure"].value if "pressure" in u.specs else inlets[lowest].P
        whole = self._whole(rows[:, :n].sum(axis=0), P, "H", float(rows[:, n].sum()))
        found = {}
        for port, sid in ins.items():
            to = np.zeros((n + 2, self.width))
            to[:n, :n] = np.eye(n)
            to[n + 1, n] = 1.0
            if port == lowest and "pressure" not in u.specs:
                to[n, n + 1] = 1.0
            found[outs["out"], sid] = whole @ to
        return found

    def _splitter(self, u: Any, inlets: dict[str, Any], ins: dict[str, str], outs: dict[str, str], point: dict[str, Any]) -> dict[tuple[str, str], Any]:
        given = {p: u.specs[f"split_{p}"].value for p in outs if f"split_{p}" in u.specs}
        found = {}
        for port, sid in outs.items():
            share = given.get(port, max(0.0, 1.0 - sum(given.values())))
            found[sid, ins["in"]] = np.diag([share] * (self.n + 1) + [1.0] * 3 + [share] * self.solid_width)
        return found

    def _component_splitter(self, u: Any, inlets: dict[str, Any], ins: dict[str, str], outs: dict[str, str], point: dict[str, Any]) -> dict[tuple[str, str], Any]:
        n = self.n
        feed = inlets["in"]
        P = _outlet_pressure(u, feed.P)
        T = u.specs["temperature"].value if "temperature" in u.specs else feed.T
        top = np.array([float(u.options["recoveries"].get(c, 0.0)) for c in self.th.ids])
        found = {}
        for port, shares in (("top", top), ("bottom", 1.0 - top)):
            to = np.zeros((n + 2, self.width))
            to[:n, :n] = np.diag(shares)
            to[n, n + 1] = 0.0 if "pressure" in u.specs else 1.0
            to[n + 1, n + 2] = 0.0 if "temperature" in u.specs else 1.0
            flows = shares * np.array(self._row("", feed)[:n])
            if flows.sum() <= _ZERO_FLOW:
                raise ValueError("an outlet without flow")
            found[outs[port], ins["in"]] = self._whole(flows, P, "T", T) @ to
        return found

    def _heater(self, u: Any, inlets: dict[str, Any], ins: dict[str, str], outs: dict[str, str], point: dict[str, Any]) -> dict[tuple[str, str], Any]:
        """Heater, cooler, valve and flash drum: a flash at the outlet pressure with T, a heat duty or a vapour fraction."""
        n = self.n
        feed = inlets["in"]
        P = _outlet_pressure(u, feed.P)
        spec = {"P": P, "H": feed.H} if u.type == "valve" else _thermal_spec(u, feed, P)
        name = next(k for k in ("T", "VF", "H") if k in spec)
        value = spec[name] * feed.F if name == "H" else spec[name]
        to = np.zeros((n + 2, self.width))  # feed flows, P and value to the unknowns of the inlet
        to[:n, :n] = np.eye(n)
        to[n, n + 1] = 0.0 if "pressure" in u.specs else 1.0
        to[n + 1, n] = 1.0 if name == "H" else 0.0
        flows = np.array(self._row("", feed)[:n])
        if u.type != "flash":
            return {(outs["out"], ins["in"]): self._whole(flows, P, name, value) @ to}
        res, phases, moved = self._flash(flows, P, name, value)
        first_gas = res.gas is not None or _supercritical(res)
        found = {}
        for port in ("vapor", "liquid"):
            mine = [k for k in range(len(phases)) if (k == 0 and first_gas) == (port == "vapor")]
            rows = np.zeros((self.width, n + 2))
            for k in mine:
                rows[:n] += moved.amounts[k]
                rows[n] += moved.enthalpy[k]
            rows[n + 1, n], rows[n + 2] = 1.0, moved.T
            found[outs[port], ins["in"]] = rows @ to
        return found


def _failure(what: str) -> Any:
    return _issue(Severity.ERROR, "calculation_failed", Target("thermo"), target="simultaneous", detail=f"{what} is not positive")


__all__ = ["EXACT", "Equations"]
