"""Recycles and design targets of a flowsheet solved together (T286A, T289).

The sequential solver converges each recycle loop and nests the design targets (Adjust of the study)
around the whole flowsheet: every trial value of an adjusted input costs a converged flowsheet. Here
all tear streams and all adjusted inputs are the unknowns of one system, solved by Newton's method:

    x_t − g_t(x, p) = 0           for every tear stream t: what goes into the loop comes back
    y_k(x, p) − target_k = 0      for every design target k, with the adjusted input p_k unknown

x_t holds the component flows, the enthalpy flow and the pressure. g is one pass through the units
with the unit models of the sequential solver, so both solve the same equations. This is the
simultaneous modular method (Chen and Stadtherr, AIChE J. 31 (1985) 1843; Biegler, Grossmann and
Westerberg, *Systematic Methods of Chemical Process Design*, Prentice Hall, 1997, ch. 8). A fully
equation-oriented flowsheet has every stream as an unknown; `unit_equations.py` does that, on request.

The Jacobian comes from forward differences. A change is followed only through the units it reaches,
and only as far as an equation depends on them. The Jacobian is kept while the residual falls
tenfold per step. Steps are halved until the residual falls; flows stay non-negative and adjusted
inputs within their bounds. Linear systems go to `linear_systems.py`, which names an input that no
target reacts to.

Homotopy (T289). When Newton's method fails from the start values, the fixed-residual (Newton)
homotopy r(x) = (1 − λ) r(x₀) is followed from λ = 0, where the start values solve it, to λ = 1
(Allgower and Georg, *Introduction to Numerical Continuation Methods*, SIAM, 2003, ch. 1). A step
in λ that fails is halved, one that converges easily is doubled.

Several steady states (T517). A loop that carries heat back to a reaction can burn or stay cold with the same
inputs. `search` starts Newton's method again with the tear streams at other temperatures and lists every
different solution, also those that a pass-by-pass iteration runs away from. It is a search, not a proof:
a state that no start leads to stays unknown.

The answer is handed to the sequential solver as start values. It must confirm it, and writes the
results, so the document looks the same whichever way it was solved.
"""

from __future__ import annotations

import copy
import math
from typing import Any

from .adapter import Issue, Severity, Target
from . import flowsheet_solids as slurry, unit_models
from .adapters.recycle import Edge, solve_plan, with_start
from .adapters.reference import (
    ReferenceAdapter,
    _connections,
    _from_vector,
    _initial_guess,
    _own_method,
    _InputError,
    _scaled,
    _state_out,
    _Thermo,
    _to_vector,
    calculate_unit,
    stream_properties,
)
from .adapters.study import StudyError, StudyRunner
from .linear_systems import SingularSystem, solve
from .models import load
from .unit_models.particles import finer, with_classes

METHODS = ("auto", "newton", "homotopy")
UNKNOWNS = ("tears", "streams")
_STEP = 1e-5  # relative perturbation of the differences
_HALVINGS = 8
_REGRIDS = 4


def _issue(severity: Severity, code: str, where: Target | None = None, /, **params: Any) -> Issue:
    return Issue(severity, code, f"issues.{code}", where, params)


class _Failed(Exception):
    def __init__(self, issue: Issue) -> None:
        super().__init__(issue.code)
        self.issue = issue


def _laden(state: Any, solids: Any) -> Any:
    """The state with the solids that it carries."""
    state = copy.copy(state)
    state.solids = solids or {}
    return state


class _System:
    """Equations and unknowns of one document."""

    def __init__(self, doc: dict[str, Any]) -> None:
        self.adapter = ReferenceAdapter()
        issues = self.adapter.validate(doc)
        errors = [i for i in issues if i.severity is Severity.ERROR]
        if errors:
            raise _Failed(errors[0])
        self.doc = {k: v for k, v in doc.items() if k not in ("study", "results")}
        self.fs = load(self.doc)
        study = load(doc).study if doc.get("study") else None
        if study is not None and (study.sets or study.formulas):
            raise _Failed(_issue(Severity.ERROR, "simultaneous_study"))
        self.adjust = list(study.adjust) if study is not None else []
        if study is not None:
            try:  # the same checks as the sequential solver
                StudyRunner(doc, study)
            except StudyError as exc:
                raise _Failed(_issue(Severity.ERROR, "invalid_study", Target("thermo"), detail=str(exc))) from exc
        for spec in self.adjust:
            if spec.observe.kind not in ("unit", "stream"):
                raise _Failed(_issue(Severity.ERROR, "simultaneous_study"))
        try:
            self._methods()
        except ValueError as exc:
            raise _Failed(_issue(Severity.ERROR, "unknown_component_data", Target("component"), detail=str(exc))) from exc
        self.th.in_loop = True  # flash tolerances of the recycle loops
        self.ins, self.outs = _connections(self.fs)
        self.source = {s.id: s.from_.unit for s in self.fs.streams}
        sink = {s.id: s.to.unit for s in self.fs.streams}
        self.blocks = solve_plan([u.id for u in self.fs.units], [Edge(s, self.source[s], sink[s]) for s in sink], with_start(self.fs.streams))
        self.order = [uid for block in self.blocks for uid in block.units]
        self.tears = self.loops = [sid for block in self.blocks for sid in block.tears]
        self.n = len(self.th.ids)
        # Solids are unknowns, class by class, where a unit sorts, makes or changes particles. Otherwise their flows do not
        # depend on the fluid and are known before (`flowsheet_solids._route`).
        self.live = any(unit_models.handles_solids(u.type) for u in self.fs.units)
        self.feeds = slurry.feeds(self.fs)
        self.slots: dict[str, list[tuple[str, float | None, float | None]]] = {}
        self.templates: dict[str, dict[str, Any]] = {}
        self.solid_width = 0
        self._routed: tuple[Any, dict[str, Any]] | None = None
        self.width = self.n + 2
        self.evaluations = 0
        self.values = [float(StudyRunner._input(self.doc, a.variable)["value"]) for a in self.adjust]
        self.values = [min(max(v, a.lower), a.upper) for v, a in zip(self.values, self.adjust)]
        # The unit whose model an adjusted input enters.
        self.owner = [a.variable.id if a.variable.kind == "unit" else self.source[a.variable.id] for a in self.adjust]

    # ---- models

    def _methods(self) -> None:
        self.th = _Thermo(self.fs)
        self.own = {u.id: (_own_method(self.fs, u), _Thermo(_own_method(self.fs, u))) for u in self.fs.units if u.thermo and u.type not in ("feed", "product")}

    def properties(self, state: Any) -> dict[str, Any]:
        return {**stream_properties(self.th, state), **_state_out(state, self.th.ids)}

    def flowsheet(self, values: list[float]) -> Any:
        if not self.adjust:
            return self.fs
        doc = copy.deepcopy(self.doc)
        for spec, v in zip(self.adjust, values):
            StudyRunner._input(doc, spec.variable)["value"] = float(v)
        return load(doc)

    def parts(self, sid: str, state: Any, fs: Any) -> dict[str, Any]:
        """Solids of a stream."""
        if self.live:
            return getattr(state, "solids", None) or {}
        if self._routed is None or self._routed[0] is not fs:
            self._routed = fs, slurry._route(fs, self.ins, self.outs, frozenset(self.adapter.own_units))
        return self._routed[1].get(sid, {})

    def unit(self, uid: str, states: dict[str, Any], fs: Any) -> tuple[dict[str, Any], dict[str, Any]]:
        """Outlet states by stream id and the results of a unit."""
        self.evaluations += 1
        u = fs.unit(uid)
        inlets = {port: states[sid] for port, sid in self.ins.get(uid, {}).items()}
        try:
            parts = {port: self.parts(sid, states[sid], fs) for port, sid in self.ins.get(uid, {}).items()}
            outlets, results, carried = calculate_unit(u, inlets, self.outs.get(uid, {}), fs, self.th, self.own.get(uid),
                                                       self.adapter.own_units.get(uid), parts, self.live, self.feeds)
        except (_InputError, slurry.SolidsError) as exc:
            raise _Failed(exc.issue) from exc
        except Exception as exc:
            raise _Failed(_issue(Severity.ERROR, "calculation_failed", Target("unit", uid), target=uid, detail=f"{type(exc).__name__}: {exc}")) from exc
        if self.live:
            outlets = {port: _laden(state, carried.get(port)) for port, state in outlets.items()}
        drawn = {self.ins[uid][port]: state for port, state in results.pop(unit_models.INLETS, {}).items()}
        return {**{self.outs[uid][port]: state for port, state in outlets.items()}, **drawn}, results

    def observe(self, k: int, states: dict[str, Any], results: dict[str, dict[str, Any]]) -> float:
        """Value of the result that target k looks at."""
        seen = self.adjust[k].observe
        if seen.kind == "stream":
            found = self.properties(states[seen.id])
        else:
            found = results.get(seen.id, {})
        field = found.get(seen.field)
        if not isinstance(field, dict) or field.get("value") is None:
            raise _Failed(_issue(Severity.ERROR, "invalid_study", Target("thermo"), detail=f"result {seen.id}.{seen.field} is unavailable"))
        if field["unit"] != self.adjust[k].target.unit:
            raise _Failed(_issue(Severity.ERROR, "invalid_study", Target("thermo"), detail="Adjust result and target units must match"))
        return float(field["value"])

    # ---- solids as unknowns

    @staticmethod
    def _slots(solids: dict[str, Any]) -> list[tuple[str, float | None, float | None]]:
        return [slot for cid, s in solids.items() for slot in (
            [(cid, low, p["size"]) for low, p in zip([None, *(p["size"] for p in s["psd"])], s["psd"])] if s.get("psd") else [(cid, None, None)])]

    def on_grid(self, states: dict[str, Any]) -> bool:
        """Whether the streams have the size classes that the unknowns stand for."""
        for sid in self.slots:
            solids = getattr(states.get(sid), "solids", None)
            if solids and self.solid_width:
                found, known = self._slots(solids), self.slots[sid]
                if len(found) > len(known) or any(a[0] != b[0] or abs((a[2] or 0.0) - (b[2] or 0.0)) > 1e-6 * (b[2] or 0.0) for a, b in zip(found, known)):
                    return False
        return True

    def _open_solids(self, states: dict[str, Any]) -> None:
        """One unknown for the mass flow of every size class of a stream. The classes are those that it has after the first passes."""
        for sid, state in states.items():
            solids = getattr(state, "solids", None) or {}
            self.templates[sid] = solids
            self.slots[sid] = self._slots(solids)
        self.solid_width = max(map(len, self.slots.values()), default=0)

    def solid_flows(self, sid: str, state: Any) -> list[float]:
        solids = getattr(state, "solids", None) or {}
        flows = []
        slots = self.slots.get(sid, [])
        for k, (cid, low, high) in enumerate(slots):
            s = solids.get(cid)
            if not s:
                flows.append(0.0)
            elif high is None or not s.get("psd"):
                flows.append(s["mass_flow"] if low is None else 0.0)
            else:
                last = k + 1 == len(slots) or slots[k + 1][0] != cid  # what is coarser than all counts to the coarsest class
                flows.append(s["mass_flow"] * ((1.0 if last else finer(s, high)) - (0.0 if low is None else finer(s, low))))
        return flows + [0.0] * (self.solid_width - len(flows))

    def with_solids(self, sid: str, state: Any, flows: Any) -> Any:
        if not self.solid_width:
            return state
        found: dict[str, Any] = {}
        for cid, solid in self.templates[sid].items():
            mine = [(high, max(float(v), 0.0)) for (c, _, high), v in zip(self.slots[sid], flows) if c == cid]
            total = math.fsum(m for _, m in mine)
            if total > 0:
                found[cid] = with_classes(solid, [s for s, _ in mine], [m for _, m in mine]) if solid.get("psd") else {**solid, "mass_flow": total}
        return _laden(state, found)

    def _solid_scale(self, states: dict[str, Any]) -> list[float]:
        most = max((sum(self.solid_flows(sid, st)) for sid, st in states.items()), default=0.0)
        return [max(most, 1e-12)] * self.solid_width

    def positive(self) -> list[int]:
        """Unknowns of a stream that cannot be negative."""
        return [*range(self.n), *range(self.width - self.solid_width, self.width)]

    def usual(self, x: list[float]) -> list[float]:
        """The same point where a system has several ways to write it."""
        return x

    # ---- start values and scales

    def start(self, passes: int) -> dict[str, Any]:
        """Tear streams after a few plain passes through every loop."""
        fs = self.flowsheet(self.values)
        states: dict[str, Any] = {}
        for block in self.blocks:
            for sid in block.tears:
                states[sid] = _initial_guess(self.fs.stream(sid), self.th)
            for _ in range(passes if block.is_loop else 1):
                for uid in block.units:
                    states.update(self.unit(uid, states, fs)[0])
        self._open_solids(states)
        self.width += self.solid_width
        solid_scale = self._solid_scale(states)
        self.solid_scale = max(solid_scale, default=1.0)
        largest = max(s.F for s in states.values())
        self.scale: list[float] = []
        for sid in self.tears:
            st = states[sid]
            flow = max(st.F, 1e-3 * largest)
            self.scale += [flow] * self.n + [max(abs(st.F * (st.H or 0.0)), 1e4 * flow), max(st.P, 1.0), *solid_scale]
        self.scale += [a.upper - a.lower for a in self.adjust]
        # Units that some equation depends on, for the Jacobian.
        needed = {self.source[sid] for sid in self.tears}
        needed |= {a.observe.id if a.observe.kind == "unit" else self.source[a.observe.id] for a in self.adjust}
        for _ in self.order:
            needed |= {self.source[sid] for uid in list(needed) for sid in self.ins.get(uid, {}).values()}
        self.needed = needed
        self.first = states
        return {sid: states[sid] for sid in self.tears}

    def row(self, sid: str, state: Any) -> list[float]:
        return [*_to_vector(state, self.n), *self.solid_flows(sid, state)]

    def vector(self, tears: dict[str, Any], values: list[float]) -> list[float]:
        return [v for sid in self.tears for v in self.row(sid, tears[sid])] + list(values)

    # ---- equations

    def _tear(self, x: list[float], k: int, like: Any) -> Any:
        sid = self.tears[k]
        try:
            row = x[k * self.width:(k + 1) * self.width]
            return self.with_solids(sid, _from_vector(row, like, self.th), row[self.n + 2:])
        except Exception as exc:
            raise _Failed(_issue(Severity.ERROR, "calculation_failed", Target("stream", sid), target=sid, detail=f"{type(exc).__name__}: {exc}")) from exc

    def evaluate(self, x: list[float], like: dict[str, Any], base: dict[str, Any] | None = None, column: int | None = None) -> dict[str, Any]:
        """One pass at x. With `base` and `column`, only what a change of that unknown reaches."""
        first = len(self.tears) * self.width
        values = [float(v) for v in x[first:]]
        if base is None:
            tears = {sid: self._tear(x, k, like[sid]) for k, sid in enumerate(self.tears)}
            fs, states, returned, results = self.flowsheet(values), {}, {}, {}
            changed: set[str] = set()
        else:
            tears, fs = dict(base["tears"]), base["fs"]
            states, returned, results = dict(base["states"]), dict(base["returned"]), dict(base["results"])
            assert column is not None
            if column < first:
                sid = self.tears[column // self.width]
                tears[sid] = self._tear(x, column // self.width, like[sid])
                changed = {sid}
            else:
                fs, changed = self.flowsheet(values), set()
        owner = self.owner[column - first] if column is not None and column >= first else None
        for uid in self.order:
            inlets = self.ins.get(uid, {}).values()
            if base is not None and (uid not in self.needed or (uid != owner and not changed.intersection(inlets))):
                continue
            seen = {sid: tears[sid] if sid in tears else states[sid] for sid in inlets}
            outlets, results[uid] = self.unit(uid, seen, fs)
            for sid, state in outlets.items():
                if sid in tears:
                    returned[sid] = state  # goes back to the start of the loop, which is cut here
                else:
                    states[sid] = state
                    changed.add(sid)
        g = [v for sid in self.tears for v in self.row(sid, returned[sid])]
        r = [(a - b) / c for a, b, c in zip(x, g, self.scale)]
        everything = {**states, **returned}
        observed = [self.observe(k, everything, results) for k in range(len(self.adjust))]
        r += [(y - a.target.value) / max(1.0, abs(a.target.value)) for y, a in zip(observed, self.adjust)]
        return {"r": r, "tears": tears, "states": states, "returned": returned, "fs": fs, "results": results, "observed": observed, "values": values}

    def jacobian(self, x: list[float], point: dict[str, Any]) -> Any:
        """d r / d (x / scale), one column after the other."""
        from scipy.sparse import csc_matrix

        first = len(self.tears) * self.width
        columns, positive = [], self.positive()
        for column, size in enumerate(self.scale):
            h = _STEP * size
            if column < first and column % self.width in positive:  # a trace component can act strongly: stay within its own size
                h = min(h, max(1e-2 * x[column], 1e-3 * h))
            elif column >= first and x[column] + h > self.adjust[column - first].upper:
                h = -h
            for step in (h, -h):  # the other side if this one cannot be solved
                try:
                    moved = self.evaluate([*x[:column], x[column] + step, *x[column + 1:]], point["tears"], point, column)
                    break
                except _Failed:
                    if step == -h:
                        raise
            columns.append([(a - b) / step * size for a, b in zip(moved["r"], point["r"])])
        n = len(self.scale)
        entries = [(i, j, v) for j, values in enumerate(columns) for i, v in enumerate(values) if v]
        rows, cols, data = zip(*entries) if entries else ((), (), ())
        return csc_matrix((data, (rows, cols)), shape=(n, n))

    def name(self, k: int) -> str:
        """Unknown k in words of the document."""
        first = len(self.tears) * self.width
        if k >= first:
            v = self.adjust[k - first].variable
            return f"{v.id}.{v.field}"
        return self.tears[k // self.width]


def _norm(r: list[float]) -> float:
    return max(map(abs, r), default=0.0)


class _Solver:
    def __init__(self, system: _System, tolerance: float, max_iterations: int) -> None:
        self.system, self.tolerance, self.limit = system, tolerance, max_iterations
        self.iterations = 0
        self.history: list[dict[str, float]] = []
        self.nonzeros = 0

    def newton(self, x: list[float], point: dict[str, Any], shift: list[float], share: float, tolerance: float, limit: int) -> tuple[list[float], dict[str, Any], int]:
        """Solves r(x) = shift; raises _Failed."""
        s = self.system
        base = len(s.tears) * s.width
        goal = lambda p: [a - b for a, b in zip(p["r"], shift)]
        now = goal(point)
        J, fresh = None, False
        for count in range(limit + 1):
            size = _norm(now)
            if not count or self.history[-1]["residual"] != size:
                self.history.append({"iteration": self.iterations, "residual": float(size), "homotopy": share})
            if size <= tolerance:
                return x, point, count
            if count == limit or self.iterations >= self.limit:
                break
            try:
                if J is None:
                    J, fresh = s.jacobian(x, point), True
                    self.nonzeros = max(self.nonzeros, J.nnz)
                step = solve(J, [-v for v in now])
                # An input at its limit that wants to go further waits there, with its target, while the others move on.
                held = [k for k, a in enumerate(s.adjust) if x[base + k] == (a.upper if step[base + k] > 0 else a.lower)]
                if held and fresh:
                    step = solve(self._hold(J, [base + k for k in held]), [0.0 if k - base in held else -v for k, v in enumerate(now)])
            except SingularSystem as exc:
                inputs = [k for k in exc.unknowns if k >= base]
                names = [s.name(k) for k in inputs or exc.unknowns] or [f"{a.variable.id}.{a.variable.field}" for a in s.adjust]
                raise _Failed(_issue(Severity.ERROR, "simultaneous_singular", items=names)) from exc
            self.iterations += 1
            rows = [k for k in range(len(now)) if k - base not in held]
            total = math.fsum(now[k] ** 2 for k in rows)
            if held and total <= (0.1 * tolerance) ** 2:
                break  # all but the targets that cannot be reached
            accepted = False
            # No input moves by more than half of its range at once: from far away the direction is right, the length is not.
            longest = min([1.0, *(0.5 / abs(d) for d in step[base:] if abs(d) > 0.5)])
            for halving in range(_HALVINGS + 1 if fresh else 1):
                factor = longest * 0.5**halving
                trial = s.usual([a + factor * d * c for a, d, c in zip(x, step, s.scale)])
                for k in range(len(s.tears)):
                    for j in s.positive():
                        trial[k * s.width + j] = max(trial[k * s.width + j], 0.0)
                    trial[k * s.width + s.n + 1] = max(trial[k * s.width + s.n + 1], 0.1 * x[k * s.width + s.n + 1])
                for k, a in enumerate(s.adjust):
                    trial[base + k] = min(max(trial[base + k], a.lower), a.upper)
                try:
                    found = s.evaluate(trial, point["tears"])
                except _Failed:
                    continue
                new = goal(found)
                if math.fsum(new[k] ** 2 for k in rows) < (1 - 1e-4 * factor) * total:
                    x, point, now, accepted = trial, found, new, True
                    break
            if not accepted and fresh:
                break
            # The Jacobian serves as long as the residual falls tenfold with each step.
            if not accepted or _norm(now) > 0.1 * size:
                J = None
            fresh = False
        stuck = [k for k, a in enumerate(s.adjust) if x[base + k] in (a.lower, a.upper)]
        if stuck:
            raise _Failed(_issue(Severity.ERROR, "simultaneous_bound", items=[s.name(base + k) for k in stuck]))
        raise _Failed(_issue(Severity.ERROR, "simultaneous_failed", iterations=self.iterations, residual=float(f"{_norm(now):.3g}")))

    @staticmethod
    def _hold(J: Any, unknowns: list[int]) -> Any:
        """The system in which these unknowns stay and their equations are left out."""
        J = J.tolil(copy=True)
        for k in unknowns:
            J[k, :], J[:, k] = 0.0, 0.0
            J[k, k] = 1.0
        return J.tocsc()

    def homotopy(self, x: list[float], point: dict[str, Any]) -> tuple[list[float], dict[str, Any]]:
        r0 = list(point["r"])
        done, step = 0.0, 0.25
        while done < 1.0:
            share = min(1.0, done + step)
            shift = [(1 - share) * v for v in r0]
            tolerance = self.tolerance if share == 1.0 else 1e-4 * max(_norm(r0), self.tolerance)
            try:
                x, point, count = self.newton(x, point, shift, share, tolerance, 8)
            except _Failed as failure:
                step /= 2
                if step < 1e-3 or self.iterations >= self.limit or failure.issue.code == "simultaneous_singular":
                    raise
                continue
            done = share
            if count <= 3:
                step *= 2
        return x, point


_LEVELS = 13  # start temperatures of the search


def _other_states(system: _System, point: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    """Solutions reached from tear streams at other temperatures, the known one first, each found once.

    One pass from each temperature shows whether the tears come back hotter or colder. Between two starts where
    that changes lies a state, so Newton's method starts there, and from both ends."""
    s, th = system, system.th
    base = s.vector(point["returned"], list(point["values"]))
    known = [(base, point)]
    streams = [st for st in {**point["states"], **point["returned"]}.values() if st.F > 0 and st.zs is not None]
    low, high = min(st.T for st in streams), max(st.T for st in streams)
    high = max(high + 200.0, 1.5 * high)  # a state that is cold now may be far below the one that burns

    def start(T: float) -> tuple[list[float], dict[str, Any]]:
        tears = {}
        for sid in s.tears:
            st = point["returned"][sid]
            tears[sid] = _laden(_scaled(th.flash(st.zs, T=T, P=st.P), st.F), getattr(st, "solids", None)) if st.F > 0 and st.zs is not None else st
        x = s.vector(tears, list(point["values"]))
        return x, s.evaluate(x, tears)

    rises: list[tuple[float, list[float]]] = []
    for k in range(_LEVELS):
        T = low + (high - low) * k / (_LEVELS - 1)
        try:
            back = start(T)[1]["returned"]
        except _Failed:
            continue
        rises.append((T, [back[sid].T - T for sid in s.tears]))
    tries = [T for T, _ in rises[:1] + rises[-1:]]
    for (a, before), (b, after) in zip(rises, rises[1:]):
        tries += [a + (b - a) * u / (u - v) for u, v in zip(before, after) if u * v < 0]
    for T in sorted({round(T, 1) for T in tries}):
        if any(all(abs(p["returned"][sid].T - T) < 1.0 for sid in s.tears) for _, p in known):
            continue  # this start is a state that is already known
        try:
            x, found, _ = _Solver(s, 1e-8, limit).newton(*start(T), [0.0] * len(s.scale), 1.0, 1e-8, limit)
        except Exception:  # noqa: BLE001 — this start leads nowhere
            continue
        if all(max(abs(a - b) / c for a, b, c in zip(x, other, s.scale)) > 1e-4 for other, _ in known):
            known.append((x, found))
    return [p for _, p in known]


def _describe(system: _System, point: dict[str, Any]) -> dict[str, Any]:
    q = lambda v, unit: {"value": float(v), "unit": unit}
    every = {**point["states"], **point["returned"]}
    hottest = max((sid for sid in every if every[sid].F > 0), key=lambda sid: every[sid].T)
    return {"hottest": hottest, "temperature": q(every[hottest].T, "K"),
            "streams": {sid: _state_out(point["returned"][sid], system.th.ids) for sid in system.tears},
            "inputs": [float(v) for v in point["values"]]}


def _system(doc: dict[str, Any], unknowns: str) -> _System:
    from .simultaneous_brine import BrineEquations, BrineSystem  # both build on this module
    from .unit_equations import Equations

    brine = isinstance(doc.get("thermo"), dict) and doc["thermo"].get("package") == "PITZER"
    kinds = (BrineSystem, BrineEquations) if brine else (_System, Equations)
    return kinds[UNKNOWNS.index(unknowns)](doc)


def simultaneous(doc: dict[str, Any], request: dict[str, Any] | None = None) -> dict[str, Any]:
    """Solves a document at once. Request, all optional: {"method": "auto" | "newton" | "homotopy",
    "unknowns": "tears" | "streams" (every stream, see `unit_equations.py`), "tolerance": scaled residual, "max_iterations", "passes": plain passes for the start values,
    "search": true to look for other steady states as well}."""
    request = request or {}
    solver = None
    issues: list[Issue] = []
    try:
        method = request.get("method", "auto")
        if method not in METHODS:
            raise _Failed(_issue(Severity.ERROR, "invalid_option", target="simultaneous", option="method"))
        numbers = {}
        for name, default, low, high in (("tolerance", 1e-9, 1e-12, 1e-3), ("max_iterations", 40, 1, 1000), ("passes", 3, 1, 50)):
            value = request.get(name, default)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high or (name != "tolerance" and value != int(value)):
                raise _Failed(_issue(Severity.ERROR, "out_of_range", target="simultaneous", spec=name, min=low, max=high))
            numbers[name] = value
        unknowns = request.get("unknowns", "tears")
        if unknowns not in UNKNOWNS:
            raise _Failed(_issue(Severity.ERROR, "invalid_option", target="simultaneous", option="unknowns"))
        system = _system(doc, unknowns)
        solver = _Solver(system, float(numbers["tolerance"]), int(numbers["max_iterations"]))
        tears = system.start(int(numbers["passes"]))
        x0 = system.vector(tears, system.values)
        first = system.evaluate(x0, tears)
        used = "newton"
        try:
            if method == "homotopy":
                raise _Failed(_issue(Severity.ERROR, "simultaneous_failed", iterations=0, residual=0.0))
            x, point, _ = solver.newton(x0, first, [0.0] * len(first["r"]), 1.0, solver.tolerance, solver.limit if method == "newton" else 25)
        except _Failed as failure:
            if method == "newton" or failure.issue.code == "simultaneous_singular":
                raise
            used = "homotopy"
            try:
                x, point = solver.homotopy(x0, first)
            except _Failed:
                if failure.issue.code == "simultaneous_bound":  # this says more than that the homotopy stopped
                    raise failure from None
                raise
        spent = system.evaluations
        # An adjusted input can move the size classes that a unit makes. Then solve again on the classes of the solution, with the cut loops,
        # where only the classes of the loop streams are held, and last with the unknowns that were asked for.
        fits = lambda: system.on_grid({**point["states"], **point["returned"]})
        if not fits():
            for kind in ["tears"] * _REGRIDS + ["streams"] * (unknowns == "streams"):
                if kind == "tears" and system.tears is system.loops and fits():
                    continue
                before, values = system.values, list(point["values"])
                system = solver.system = _system(doc, kind)
                system.values = values
                tears = system.start(int(numbers["passes"]))
                x0 = system.vector(tears, system.values)
                x, point, _ = solver.newton(x0, system.evaluate(x0, tears), [0.0] * len(x0), 1.0, solver.tolerance, solver.limit)
                system.values = before  # what the document says, for the answer
                spent += system.evaluations

        search = request.get("search", False)
        if not isinstance(search, bool):
            raise _Failed(_issue(Severity.ERROR, "invalid_option", target="simultaneous", option="search"))
        states = []
        if search and system.loops:
            cut, known = system, point
            if unknowns == "streams":  # the search starts from the streams where the loops are cut
                cut = _system(doc, "tears")
                cut.values = list(point["values"])
                cut.start(1)
                tears = {sid: point["returned"][sid] for sid in cut.tears}
                known = cut.evaluate(cut.vector(tears, cut.values), tears)
            states = [_describe(cut, p) for p in _other_states(cut, known, 25)]

        # The sequential solver starts from the solution and must stay there.
        start = copy.deepcopy(system.doc)
        for spec, v in zip(system.adjust, point["values"]):
            StudyRunner._input(start, spec.variable)["value"] = v
        for s in start["streams"]:
            state = point["returned"].get(s["id"])
            if state is not None and state.F > 0 and state.zs is not None and system.fs.unit(system.source[s["id"]]).type != "feed":
                s["state"] = {k: v for k, v in _state_out(state, system.th.ids).items() if k != "vapor_fraction"}
        checker = ReferenceAdapter()
        checker.solid_start = {sid: point["returned"][sid].solids for sid in system.loops if getattr(point["returned"][sid], "solids", None)}
        confirmed = checker.simulate(start)
        issues += [i for i in confirmed.issues if i.code != "recycle_converged"]
        gap = None
        if confirmed.converged:
            fields = confirmed.document["results"]["streams"]
            gap = 0.0
            for sid, state in {**point["states"], **point["returned"]}.items():
                found = fields[sid]
                F = found["molar_flow"]["value"]
                shares = found.get("mole_fractions") or {}
                other = [F * shares.get(c, 0.0) for c in system.th.ids]
                own = _to_vector(state, system.n)[: system.n]
                gap = max(gap, max(abs(a - b) for a, b in zip(own, other)) / max(F, state.F, 1e-12),
                          abs(found["temperature"]["value"] - state.T) / state.T if F > 0 else 0.0)
                if system.solid_width:
                    other = system.solid_flows(sid, _laden(state, found.get("solids")))
                    gap = max(gap, max(abs(a - b) for a, b in zip(system.solid_flows(sid, state), other)) / system.solid_scale)
        if gap is None or gap > 1e-5:
            raise _Failed(_issue(Severity.ERROR, "simultaneous_not_confirmed"))
        out = copy.deepcopy(doc)
        out["results"] = confirmed.document["results"]
        adjusted = [{
            "variable": {"kind": a.variable.kind, "id": a.variable.id, "field": a.variable.field}, "observe": {"kind": a.observe.kind, "id": a.observe.id, "field": a.observe.field},
            "value": {"value": v, "unit": StudyRunner._input(system.doc, a.variable)["unit"]}, "start": v0, "observed": {"value": y, "unit": a.target.unit}, "target": a.target.value,
        } for a, v, v0, y in zip(system.adjust, point["values"], system.values, point["observed"])]
        q = lambda v: {"value": float(v), "unit": "1"}
        return {"ok": True, "issues": issues, "values": {
            "iterations": q(solver.iterations), "unknowns": q(len(x)), "nonzeros": q(solver.nonzeros), "unit_evaluations": q(spent), "residual": q(_norm(point["r"])), "gap": q(gap)},
            "simultaneous": {"method": used, "history": solver.history, "adjusted": adjusted, **({"states": states} if search else {})}, "document": out}
    except _Failed as failure:
        found = {"history": solver.history if solver else [], "method": None, "adjusted": []}
        return {"ok": False, "values": {}, "issues": [*issues, failure.issue], "simultaneous": found}


__all__ = ["METHODS", "simultaneous"]
