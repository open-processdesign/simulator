"""Equilibrium-stage column by simultaneous correction (T382, T383, T386, T388, T394).

One set of equations covers absorbers, strippers, reboiled absorbers, refluxed strippers, distillation and reactive
distillation. Unknowns on every stage j (1 = top): component flows v_ij and l_ij and the temperature T_j. After Naphtali and
Sandholm (AIChE J. 17 (1971) 148), as in Seader, Henley and Roper, *Separation Process Principles*, 3rd ed., Wiley
(2011), §10.4:

    component balance   l_ij + v_ij − l_i,j−1 − v_i,j+1 − f_ij − ε_j Σ_r ν_ir r_r(T_j, x_j) = 0
    equilibrium         y_ij = η K_ij x_ij + (1 − η) y_i,in        (Murphree vapour efficiency η)
    energy balance      Σ h_L + Σ h_V − … − Q_j = 0

- K = φ_L/φ_V and the enthalpies come from the property package at the stage's own pressure. Derivatives of the properties
  are finite differences, everything else is exact.
- η compares the vapour that leaves with the vapour that enters the stage (from below and with the feed); the sum over the
  components makes the liquid boil on every stage. Condenser and reboiler are equilibrium stages.
- A total condenser gives its liquid at the bubble point, split into reflux and distillate.
- `two_liquids` lets the liquid of a stage split (T395). l_ij stays the sum of both liquids, which flow down together; the one
  composition x with the effective ln φ_i = ln(x'_i φ'_i/x_i) has the K-values of the three phases, so the equations stay the same.
- Reactions run in the liquid holdup ε_j (m³ per stage) with the rate laws of the reactors. Enthalpies then include the
  enthalpies of formation, which is the heat of reaction. A large holdup with a reversible rate approaches equilibrium.

The start is a profile at constant molar flows. The step is halved until the residuals fall; a flow that would turn negative
is reduced by a factor instead. `StageError` if no start converges: the last iterate is never returned.
With `states` the solution is only the first one: `column_states.py` looks for others with the same specifications (T1230).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np

from .two_liquids import split
from .solve_monitor import checkpoint

_H = 3e4  # J/mol, scale of the energy balances
_TOLERANCE = 1e-9  # of the scaled residuals


class StageError(Exception):
    def __init__(self, code: str, **params: Any) -> None:
        super().__init__(code)
        self.code, self.params = code, params
        self.trace: Any = None  # what the solver did, for the calculation steps (T1408)


@dataclass
class StageFeed:
    stage: int  # 1-based from the top
    flow: float  # mol/s
    z: list[float]
    H: float  # J/mol
    vapor: list[float]  # its vapour at the pressure of the stage, mol/s of every component
    T: float
    HV: float = 0.0  # J/mol of the vapour part


@dataclass
class Specs:
    """`given`: as many of reflux_ratio, reflux_mass_rate (kg/s), top_rate, bottom_rate, boilup_ratio (V_N/B) and reboiler_duty as there are exchangers."""

    stages: int
    condenser: str = "none"  # none, partial, total
    reboiler: bool = False
    given: dict[str, float] = field(default_factory=dict)
    efficiency: float = 1.0
    heat: float = 0.0  # W, given to the stages without condenser and reboiler in equal parts
    temperatures: list[float] | None = None  # K of every stage, instead of the energy balances
    two_liquids: bool = False  # the liquid of a stage may split
    # Every run of Newton's method: temperatures of the first and last stage at its start and the residual at each iteration (T1408).
    log: list[dict[str, Any]] = field(default_factory=list, repr=False, compare=False)


@dataclass
class Profile:
    T: Any
    P: Any
    l: Any  # noqa: E741 - component flows of the liquid leaving the stage, mol/s, distillate of a total condenser excluded
    v: Any
    HL: Any  # J/mol
    HV: Any
    distillate: Any  # liquid distillate of a total condenser, else zeros
    extents: Any  # mol/s, stages × reactions
    iterations: int
    TV: Any = None  # K, of the vapour where it differs from the liquid (rate-based stages)
    TI: Any = None  # K, of the interface
    second: Any = None  # share of the smaller of two liquids, mol/mol
    states: list[tuple[float, float]] = field(default_factory=list)  # K at the top and the bottom of every steady state, if they were sought


class _Stages:
    def __init__(self, th: Any, feeds: list[StageFeed], P: Any, specs: Specs, react: Callable[[int, float, Any], Any] | None, nu: Any) -> None:
        self.th, self.specs, self.P, self.N, self.c = th, specs, np.asarray(P, float), specs.stages, len(th.ids)
        self.F = sum(f.flow for f in feeds)
        # unknowns of one stage, and where T of the vapour, the liquid flows and T of the liquid begin
        self.width, self.tv, self.l0, self.tl = 2 * self.c + 1, self.c, self.c + 1, self.c
        shape = (self.N, self.c)
        self.f, self.fv, self.feeds = np.zeros(shape), np.zeros(shape), feeds
        self.hf_real, self.hf_simple = np.zeros(self.N), np.zeros(self.N)
        self.react, self.nu = react, np.zeros((0, self.c)) if nu is None else np.asarray(nu, float)
        self.formation = np.array([h or 0.0 for h in th.constants.Hfgs]) if react else np.zeros(self.c)
        for feed in feeds:
            j, z = feed.stage - 1, np.asarray(feed.z)
            self.f[j] += feed.flow * z / self.F
            self.fv[j] += np.asarray(feed.vapor) / self.F
            self.hf_real[j] += feed.flow * (feed.H + self.formation @ z) / self.F / _H
            self.hf_simple[j] += feed.flow * self.simple(feed.T, sum(feed.vapor) / feed.flow) / self.F / _H
        self.mass = np.array(th.constants.MWs, float) / 1000 if "reflux_mass_rate" in specs.given else None  # kg/mol
        self.near: list[Any] = [None] * self.N  # the last two liquids of every stage
        self.stable: list[Any] = [None] * self.N  # composition and temperature at which the stage was last found to have one
        self.blend(1.0)
        self.total = specs.condenser == "total"
        self.first, self.last = int(specs.condenser != "none"), self.N - int(specs.reboiler)  # stages with an energy balance
        self.q = np.zeros(self.N)
        self.q[self.first:self.last] = specs.heat / max(self.last - self.first, 1) / self.F / _H
        self.eta = np.full(self.N, specs.efficiency)
        self.eta[:self.first] = self.eta[self.last:] = 1.0
        # A tray that no vapour reaches has nothing to compare with.
        if not self.fv[-1].sum() > 1e-9:
            self.eta[-1] = 1.0

    # ---- properties

    def one(self, liquid: bool, j: int, T: float, flows: Any) -> tuple[Any, float]:
        """ln φ and the enthalpy flow (W per mol/s of feed) of one phase from the property package."""
        total = float(flows.sum())
        model = self.th.flasher.liquid if liquid else self.th.flasher.gas
        phase = model.to(T=T, P=float(self.P[j]), zs=[float(v) for v in flows / total])
        return np.array(phase.lnphis()), total * phase.H() + self.formation @ flows

    def two(self, j: int, T: float, flows: Any) -> Any:
        """The flows of two liquids, or None if the liquid of the stage stays one."""
        if not self.specs.two_liquids:
            return None
        x, P = flows / flows.sum(), float(self.P[j])
        if self.near[j] is None and self.stable[j] is not None and np.abs(x - self.stable[j][0]).max() < 0.01 and abs(T - self.stable[j][1]) < 1:
            return None  # close to a stable liquid; `newton` tests again before it ends
        found = split(lambda z: np.array(self.th.flasher.liquid.to(T=T, P=P, zs=[float(a) for a in z]).lnphis()), x, self.near[j])
        self.near[j] = found and found[1:]
        self.stable[j] = None if found else (x, T)
        return found and (flows.sum() * (1 - found[0]) * found[1], flows.sum() * found[0] * found[2])

    def phase(self, liquid: bool, j: int, T: float, flows: Any) -> tuple[Any, float]:
        """ln φ and the enthalpy flow (scaled) of a phase given by its component flows; a liquid may be two."""
        total = float(flows.sum())
        ln, h = np.log(self.wilson(T, self.P[j])) if liquid else np.zeros(self.c), total * self.simple(T, 0.0 if liquid else 1.0)
        if self.real:
            pair = self.two(j, T, flows) if liquid else None
            if pair is None:
                real, H = self.one(liquid, j, T, flows)
            else:
                (real, H), (_, more) = self.one(True, j, T, pair[0]), self.one(True, j, T, pair[1])
                real, H = real + np.log(pair[0] / pair[0].sum()) - np.log(flows / total), H + more
            ln = (1 - self.real) * ln + self.real * real
            h = (1 - self.real) * h + self.real * H
        return ln, h / _H

    @staticmethod
    def simple(T: float, vapor: float) -> float:
        """Enthalpy of the simple mixture, J/mol: one heat capacity, one heat of evaporation."""
        return 100.0 * (T - 298.15) + 2.5e4 * vapor

    def blend(self, real: float) -> None:
        """Share of the property package in K-values and enthalpies; the rest is Wilson's K and constant heats."""
        self.real = real
        self.hf = real * self.hf_real + (1 - real) * self.hf_simple

    def slopes(self, f: Callable[[float, Any], tuple[Any, float]], T: float, flows: Any) -> tuple[Any, float, Any, Any]:
        """Two values of `f` with their derivatives by T and by every flow (last axis: T, flows)."""
        base, h = f(T, flows)
        d_ln, d_h = np.empty((self.c, self.c + 1)), np.empty(self.c + 1)
        up, h_up = f(T + 0.01, flows)
        d_ln[:, 0], d_h[0] = (up - base) / 0.01, (h_up - h) / 0.01
        step = 1e-5 * float(flows.sum())
        for k in range(self.c):
            moved = flows.copy()
            moved[k] += step
            up, h_up = f(T, moved)
            d_ln[:, k + 1], d_h[k + 1] = (up - base) / step, (h_up - h) / step
        return base, h, d_ln, d_h

    def derived(self, liquid: bool, j: int, T: float, flows: Any) -> tuple[Any, float, Any, Any]:
        """`phase` with its derivatives."""
        pair = self.two(j, T, flows) if liquid and self.real else None
        if pair is None:
            wilson = np.log(self.wilson(T, self.P[j])) if liquid else np.zeros(self.c), np.log(self.wilson(T + 0.01, self.P[j])) if liquid else np.zeros(self.c)

            def value(t: float, n: Any) -> tuple[Any, float]:
                ln, h = wilson[int(t != T)], n.sum() * self.simple(t, 0.0 if liquid else 1.0)
                if self.real:
                    real, H = self.one(liquid, j, t, n)
                    ln, h = (1 - self.real) * ln + self.real * real, (1 - self.real) * h + self.real * H
                return ln, h / _H

            return self.slopes(value, T, flows)
        # Two liquids stay in equilibrium when the stage changes: ln(x φ) is equal in both and their flows add up.
        (ln, h, A, a), (_, h2, B, b) = (self.slopes(lambda t, n: self.one(True, j, t, n), T, n) for n in pair)
        A[:, 1:] += np.diag(1 / pair[0]) - 1 / pair[0].sum()
        B[:, 1:] += np.diag(1 / pair[1]) - 1 / pair[1].sum()
        first = np.linalg.solve(A[:, 1:] + B[:, 1:], np.column_stack([B[:, 0] - A[:, 0], B[:, 1:]]))  # of the flows of the first liquid
        second = np.column_stack([np.zeros(self.c), np.eye(self.c)]) - first
        total, r = flows.sum(), self.real
        d_ln = A[:, 1:] @ first
        d_ln[:, 0] += A[:, 0]
        d_ln[:, 1:] -= np.diag(1 / flows) - 1 / total
        d_h = a[1:] @ first + b[1:] @ second
        d_h[0] += a[0] + b[0]
        ln = ln + np.log(pair[0] / pair[0].sum()) - np.log(flows / total)
        if r < 1:
            low = np.log(self.wilson(T, self.P[j]))
            ln, d_ln = (1 - r) * low + r * ln, r * d_ln
            d_ln[:, 0] += (1 - r) * (np.log(self.wilson(T + 0.01, self.P[j])) - low) / 0.01
            d_h = r * d_h + (1 - r) * np.concatenate([[100.0 * total], np.full(self.c, self.simple(T, 0.0))])
        return ln, (r * (h + h2) + (1 - r) * total * self.simple(T, 0.0)) / _H, d_ln, d_h / _H

    def extents(self, j: int, T: float, l: Any) -> Any:  # noqa: E741
        return np.asarray(self.react(j, T, l / l.sum())) / self.F if self.react else np.zeros(0)

    # ---- equations

    def equations(self, X: Any, jacobian: bool) -> tuple[Any, Any, Any]:
        """Residuals, their scale and the Jacobian. X: v, T, l of every stage, then distillate/reflux of a total condenser."""
        N, c, m = self.N, self.c, 2 * self.c + 1
        size = N * m + int(self.total)
        rows = X[:N * m].reshape(N, m)
        v, T, l = rows[:, :c], rows[:, c], rows[:, c + 1:]  # noqa: E741
        ratio = X[-1] if self.total else 0.0
        r, scale = np.zeros(size), np.ones(size)
        J = np.zeros((size, size)) if jacobian else None
        eye = np.eye(c)
        hl, hv = np.zeros(N), np.zeros(N)
        dhl, dhv = np.zeros((N, c + 1)), np.zeros((N, c + 1))
        for j in range(N):
            o = j * m
            V, L = v[j].sum(), l[j].sum()
            if jacobian:
                lnl, hl[j], dl, dhl[j] = self.derived(True, j, T[j], l[j])
                lnv, hv[j], dv, dhv[j] = self.derived(False, j, T[j], v[j])
            else:
                (lnl, hl[j]), (lnv, hv[j]) = self.phase(True, j, T[j], l[j]), self.phase(False, j, T[j], v[j])
            # component balances; the vapour of a total condenser is only the first bubble of its liquid
            leaves = not (self.total and j == 0)
            split = 1 + (ratio if j == 0 else 0.0)
            xi = self.extents(j, T[j], l[j])
            r[o:o + c] = split * l[j] + (v[j] if leaves else 0.0) - self.f[j] - xi @ self.nu
            if j:
                r[o:o + c] -= l[j - 1]
            if j + 1 < N:
                r[o:o + c] -= v[j + 1]
            # equilibrium
            K = np.exp(np.clip(lnl - lnv, -100, 100))
            if self.real and np.abs(lnl - lnv).max() < 1e-3:  # liquid and vapour are the same phase
                raise ArithmeticError("one phase")
            x, eta = l[j] / L, self.eta[j]
            below = self.fv[j] + (v[j + 1] if j + 1 < N else 0.0)
            enters = below / below.sum() if eta < 1 else np.zeros(c)
            star = eta * K * x + (1 - eta) * enters
            e = o + c + 1
            r[e:e + c], scale[e:e + c] = v[j] - V * star, 1 + K
            if not jacobian:
                continue
            for part, col in ((split * eye, o + c + 1), (eye if leaves else 0 * eye, o)):
                J[o:o + c, col:col + c] += part
            if j:
                J[o:o + c, o - c:o] -= eye
            if j + 1 < N:
                J[o:o + c, o + m:o + m + c] -= eye
            if self.total and j == 0:
                J[:c, -1] = l[0]
            if len(xi):
                step = 1e-6 * L
                J[o:o + c, o + c] -= (self.extents(j, T[j] + 0.01, l[j]) - xi) @ self.nu / 0.01
                for k in range(c):
                    moved = l[j].copy()
                    moved[k] += step
                    J[o:o + c, o + c + 1 + k] -= (self.extents(j, T[j], moved) - xi) @ self.nu / step
            kx = (V * eta * K * x)[:, None]
            J[e:e + c, o:o + c] = eye - star[:, None] + kx * dv[:, 1:]
            J[e:e + c, o + c] = -(kx * (dl[:, :1] - dv[:, :1]))[:, 0]
            J[e:e + c, o + c + 1:o + m] = -V * eta * (np.diag(K) - (K * x)[:, None]) / L - kx * dl[:, 1:]
            if eta < 1 and j + 1 < N:
                J[e:e + c, o + m:o + m + c] = -V * (1 - eta) * (eye - enters[:, None]) / below.sum()

        h = hl, hv, dhl, dhv
        for j in range(self.first, self.last):
            row = j * m + c
            if self.specs.temperatures is not None:
                r[row] = (T[j] - self.specs.temperatures[j]) / 100
                if jacobian:
                    J[row, row] = 0.01
            else:
                self.energy(r, J, j, self.q[j], row, h)
        self.specify(r, J, v, l, ratio, h)
        return r, scale, J

    def energy(self, r: Any, J: Any, j: int, duty: float, row: int, h: tuple[Any, ...]) -> None:
        """Balance of both phases of stage j in `row`; h: enthalpy flows of liquid and vapour and their derivatives."""
        hl, hv, dhl, dhv = h
        o, m, c = j * self.width, self.width, self.c
        r[row] = hl[j] + hv[j] - self.hf[j] - duty - (hl[j - 1] if j else 0.0) - (hv[j + 1] if j + 1 < self.N else 0.0)
        if J is None:
            return
        parts = [(o, dhv[j], self.tv, 0, 1.0), (o, dhl[j], self.tl, self.l0, 1.0)]
        if j:
            parts.append((o - m, dhl[j - 1], self.tl, self.l0, -1.0))
        if j + 1 < self.N:
            parts.append((o + m, dhv[j + 1], self.tv, 0, -1.0))
        for at, d, T, flows, sign in parts:
            J[row, at + T] += sign * d[0]
            J[row, at + flows:at + flows + c] += sign * d[1:]

    def specify(self, r: Any, J: Any, v: Any, l: Any, ratio: float, h: tuple[Any, ...]) -> None:  # noqa: E741
        """The specifications, in the rows of the energy balances of condenser and reboiler."""
        N, c, m = self.N, self.c, self.width
        free = [j * m + c for j in range(N) if not self.first <= j < self.last]
        if self.total:
            free[0] = N * m
        if self.total:
            r[c] = v[0].sum() - 1
            if J is not None:
                J[c, :c] = 1
        end = (N - 1) * m
        V1, L1, LN, VN = slice(0, c), slice(self.l0, self.l0 + c), slice(end + self.l0, end + self.l0 + c), slice(end, end + c)
        for row, (name, value) in zip(free, self.specs.given.items()):
            if name == "reboiler_duty":
                self.energy(r, J, N - 1, value / self.F / _H, row, h)
                continue
            if name == "boilup_ratio":
                parts, r[row] = ((VN, 1.0), (LN, -value)), v[-1].sum() - value * l[-1].sum()
            elif name == "reflux_mass_rate":
                parts, r[row] = ((L1, self.mass / self.mass.mean()),), (l[0] @ self.mass - value / self.F) / self.mass.mean()
            elif name == "bottom_rate":
                parts, r[row] = ((LN, 1.0),), l[-1].sum() - value / self.F
            elif name == "top_rate":
                parts = ((L1, ratio),) if self.total else ((V1, 1.0),)
                r[row] = (ratio * l[0].sum() if self.total else v[0].sum()) - value / self.F
            elif self.total:
                parts, r[row] = (), ratio - 1 / value
            else:
                parts, r[row] = ((L1, 1.0), (V1, -value)), l[0].sum() - value * v[0].sum()
            if J is not None:
                for where, factor in parts:
                    J[row, where] += factor
                if self.total and name in ("top_rate", "reflux_ratio"):
                    J[row, -1] = l[0].sum() if name == "top_rate" else 1.0

    def values(self, X: Any, names: list[str]) -> dict[str, float]:
        """What the specifications are at X."""
        N, c, m = self.N, self.c, self.width
        rows = X[:N * m].reshape(N, m)
        v, l, T = rows[:, :c], rows[:, self.l0:self.l0 + c], rows[:, self.tl]  # noqa: E741
        top = float(X[-1] * l[0].sum() if self.total else v[0].sum())
        found = {"top_rate": top * self.F, "bottom_rate": float(l[-1].sum()) * self.F, "reflux_ratio": float(l[0].sum()) / top, "boilup_ratio": float(v[-1].sum() / l[-1].sum())}
        if "reflux_mass_rate" in names:
            found["reflux_mass_rate"] = float(l[0] @ self.mass) * self.F
        if "reboiler_duty" in names:
            heat = [self.phase(liquid, j, T[j], f[j])[1] for liquid, j, f in ((True, N - 1, l), (False, N - 1, v), (True, N - 2, l))]
            found["reboiler_duty"] = float(heat[0] + heat[1] - heat[2] - self.hf[-1]) * self.F * _H
        return {n: found[n] for n in names}

    # ---- start and iteration

    def flows(self) -> tuple[Any, Any, float]:
        """Constant molar flows (feed = 1) from the specifications, and distillate over reflux."""
        g, N = {k: v / self.F if k in ("top_rate", "bottom_rate") else v for k, v in self.specs.given.items()}, self.N
        vapor = self.fv.sum(axis=1)
        liquid = self.f.sum(axis=1) - vapor
        R, s = g.get("reflux_ratio"), g.get("boilup_ratio")
        if "reboiler_duty" in g:
            boil = g["reboiler_duty"] / self.F / _H
        else:
            boil = None
        D = g["top_rate"] if "top_rate" in g else 1 - g["bottom_rate"] if "bottom_rate" in g else None
        if D is None:
            top = (R or 0.0) + 1
            if s is not None:
                D = (s + vapor.sum()) / (top + s)
            else:
                D = ((boil or 0.0) + vapor.sum()) / top
        if "reflux_mass_rate" in g:  # as moles of the feed's mean composition
            back = g["reflux_mass_rate"] / self.F / float(self.mass @ self.f.sum(axis=0))
            if "top_rate" not in g and "bottom_rate" not in g:
                D = ((s + vapor.sum() - back) / (1 + s)) if s is not None else (boil or 0.0) + vapor.sum() - back
            R = back / min(max(D, 0.02), 0.98)
        D = min(max(D, 0.02), 0.98)
        if self.first:
            if R is None:  # reflux from the vapour that the reboiler makes
                rises = (s * (1 - D) if s is not None else boil if boil is not None else D) + vapor.sum()
                R = max(rises / D - 1, 0.1)
            L = R * D + np.cumsum(liquid)
            V = np.maximum((R + 1) * D - np.concatenate([[0], np.cumsum(vapor)[:-1]]), 0.05)
            V[0] = D
        else:
            V = np.maximum(D - np.concatenate([[0], np.cumsum(vapor)[:-1]]), 0.05)
            L = np.maximum(np.cumsum(liquid) + V[np.minimum(np.arange(N) + 1, N - 1)] - D + np.cumsum(vapor), 0.05)
        L[-1] = max(1 - D, 0.02)
        return L, V, 1 / R if self.total and R else 0.0

    def wilson(self, T: float, P: float) -> Any:
        """First K-values (Wilson, 1968): the same phase twice would be a solution of the equations, so no start may be near it."""
        k = self.th.constants
        return np.array([pc / P * np.exp(np.clip(5.373 * (1 + w) * (1 - tc / T), -40, 40)) for tc, pc, w in zip(k.Tcs, k.Pcs, k.omegas)])

    def start(self, passes: int) -> Any:
        """Profiles at constant molar flows; `passes` corrections of the temperatures to the bubble points."""
        from .adapters.column import _thomas

        N, c = self.N, self.c
        L, V, ratio = self.flows()
        given = self.specs.temperatures
        boiling = bool(self.first or self.specs.reboiler)
        z = self.f.sum(axis=0)
        if given is not None:
            T = np.array(given, float)
        elif boiling:
            try:
                ends = [self.th.flash_raw([float(v) for v in z], P=float(self.P.mean()), VF=q).T for q in (0.0, 1.0)]
            except Exception:  # noqa: BLE001 - a feed with gases may have no bubble point: start from the feeds
                ends = [min(f.T for f in self.feeds), max(f.T for f in self.feeds)]
            T = np.linspace(ends[0], ends[1], N) if ends[1] > ends[0] else np.full(N, ends[0])
        else:
            order = sorted(self.feeds, key=lambda f: f.stage)
            T = np.interp(np.arange(1, N + 1), [f.stage for f in order], [f.T for f in order]) + 1e-3
        x = y = np.empty((0, 0))
        for turn in range(passes + 1):
            K = np.empty((N, c))
            for j in range(N):
                if not turn and self.real:
                    K[j] = self.wilson(T[j], self.P[j])
                    continue
                if not turn:
                    x, y = np.full((N, c), 1 / c), np.full((N, c), 1 / c)
                lnl, lnv = self.phase(True, j, T[j], x[j])[0], self.phase(False, j, T[j], y[j])[0]
                K[j] = np.exp(np.clip(lnl - lnv, -40, 40))
                if turn and boiling and given is None:  # one step towards Σ K x = 1
                    s = x[j] / x[j].sum()
                    up = self.phase(True, j, T[j] + 0.1, x[j])[0] - self.phase(False, j, T[j] + 0.1, y[j])[0]
                    total, more = K[j] @ s, np.exp(np.clip(up, -40, 40)) @ s
                    if more > total:
                        dT = float(np.clip(-np.log(total) / (np.log(more / total) / 0.1), -15, 15))
                        T[j] += dT
                        K[j] *= np.exp(np.clip(up - lnl + lnv, -5, 5) * dT / 0.1)
            l = np.empty((N, c))  # noqa: E741
            for i in range(c):
                S = K[:, i] * V / L  # v = S l
                a = np.concatenate([[0], np.ones(N - 1)])
                b = -(1 + S)
                if self.total:
                    b[0] = -(1 + ratio)
                l[:, i] = _thomas(a.tolist(), b.tolist(), np.concatenate([S[1:], [0]]).tolist(), (-self.f[:, i]).tolist())
            l = np.maximum(l, 1e-12)  # noqa: E741
            v = l * K * (V / L)[:, None]
            x, y = l, np.maximum(v, 1e-12)
            if not boiling:  # sum rates: the flows follow the components
                L, V = 0.5 * (L + l.sum(axis=1)), 0.5 * (V + v.sum(axis=1))
        l = x * (L / x.sum(axis=1))[:, None] if boiling else x  # noqa: E741
        v = y * (V / y.sum(axis=1))[:, None] if boiling else y
        if self.total:
            v[0] /= v[0].sum()
        X = np.concatenate([np.concatenate([v, T[:, None], l], axis=1).ravel(), [ratio] if self.total else []])
        return X

    def kinds(self, size: int) -> tuple[Any, Any]:
        """Which unknowns are temperatures, and which may take any sign."""
        is_T = np.zeros(size, bool)
        is_T[:self.N * self.width] = np.tile(np.isin(np.arange(self.width), (self.tv, self.tl)), self.N)
        return is_T, is_T

    @staticmethod
    def solve(J: Any, r: Any) -> Any:
        return np.linalg.solve(J, r)

    def newton(self, X: Any, limit: int = 60) -> tuple[Any, int]:
        is_T, signed = self.kinds(len(X))
        r, scale, J = self.equations(X, True)
        stuck, fresh = 0, not self.specs.two_liquids
        run = {"start": (float(X[self.c]), float(X[(self.N - 1) * self.width + self.c])), "errors": []}
        self.specs.log.append(run)
        for iteration in range(1, limit + 1):
            checkpoint()
            error = float(np.abs(r / scale).max())
            run["errors"].append(error)
            if error < _TOLERANCE and fresh:
                return X, iteration
            if error < _TOLERANCE:  # the test for a second liquid was skipped where the liquid had changed little
                self.stable, fresh = [None] * self.N, True
                r, scale, J = self.equations(X, True)
                if float(np.abs(r / scale).max()) < _TOLERANCE:
                    return X, iteration
            size = 1 / np.maximum(np.abs(J).max(axis=1), 1e-300)
            step = self.solve(J * size[:, None], -r * size)
            if not np.all(np.isfinite(step)):
                raise ArithmeticError("singular")
            norm = float(np.linalg.norm(r / scale))
            t = min(1.0, 30.0 / max(float(np.abs(step[is_T]).max()), 1e-9))
            for _ in range(6):
                new = X + t * step
                low = ~signed & (new < 0.05 * X)
                new[low] = X[low] * np.exp(np.maximum(t * step[low] / np.maximum(X[low], 1e-300), -5.0))
                new[~signed] = np.maximum(new[~signed], 1e-60)
                try:
                    trial = self.equations(new, False)
                    good = float(np.linalg.norm(trial[0] / scale))
                except Exception:  # noqa: BLE001 - properties fail far from the solution
                    good = np.inf
                if good < norm * (1 - 0.1 * t) or good < _TOLERANCE:
                    break
                t /= 2
            stuck = stuck + 1 if good >= norm else 0  # six halvings and no progress
            if not np.isfinite(good) or stuck == 4:
                raise ArithmeticError("properties")
            X = new
            r, scale, J = self.equations(X, True)
        raise ArithmeticError("limit")


def _move(column: _Stages, change: Callable[[float], None], X: Any, step: float) -> tuple[Any, int]:
    """From the problem `change(0)`, solved by X, to `change(1)` in steps; a step that fails is halved."""
    done, used = 0.0, 0
    while done < 1:
        share = min(done + step, 1.0)
        change(share)
        try:
            X, more = column.newton(np.maximum(X, 1e-12), 20)
            used, done, step = used + more, share, 1.5 * step
        except Exception:  # noqa: BLE001
            step /= 2
            if step < 0.02:
                raise
    return X, used


def _by_curve(column: _Stages) -> tuple[Any, int]:
    """The last start. Heat says little about the flows of the first profile, and the rates of the products move sharp fronts up and down the column.
    So the column is solved for half of the feed as distillate, for a reflux ratio of 3 if the rate of a product is given, or with a
    reboiler alone for a boil-up ratio of 3, and then follows
    the curve of the wanted specification, through turning points if there are any (`column_states.py`)."""
    from .column_states import follow

    target = dict(column.specs.given)
    alone = not column.first and column.specs.reboiler
    wanted = next((n for n in ("reboiler_duty", "boilup_ratio", "bottom_rate", "top_rate") if n in target), None)
    if wanted is None or len(target) != 1 + (not alone) or not (alone or column.first and column.specs.reboiler):
        raise ArithmeticError("no other start")
    kept = {n: v for n, v in target.items() if n != wanted}
    try:
        rate = {"top_rate", "bottom_rate"} & set(kept)
        column.specs.given = {**kept, **({"boilup_ratio": 3.0} if alone else {"reflux_ratio": 3.0} if rate else {"top_rate": 0.5 * column.F})}
        try:
            X, used = column.newton(column.start(3), 25)
        except Exception:  # noqa: BLE001
            X, used = _approach(column)
        begin = column.values(X, [wanted])[wanted] / target[wanted]
        column.specs.given = target
        found, points = follow(column, X, (0.02, 50.0), name=wanted, at=begin)
        if not found:
            raise ArithmeticError("no such column")
        X, more = column.newton(np.maximum(found[0], 1e-60), 30)
        return X, used + more + len(points)
    finally:
        column.specs.given = target


def _approach(column: _Stages) -> tuple[Any, int]:
    """From the simple mixture to the property package in steps; a step that fails is halved."""
    column.blend(0.0)
    target = column.specs.given
    rate = next((n for n in ("top_rate", "bottom_rate") if n in target), None) if not column.first and column.specs.reboiler else None
    if rate:  # a reboiler alone: the products follow from its duty, and not every rate can be reached
        column.specs.given = {"boilup_ratio": 0.4}
    try:
        for passes in (60, 0):
            try:
                X, used = column.newton(column.start(passes), 100)
                break
            except Exception:  # noqa: BLE001
                if not passes:
                    raise

        X, more = _move(column, column.blend, X, 0.5)
        used += more
        if rate:
            c = column.c
            begin = column.F * float(X[:c].sum() if rate == "top_rate" else X[-c:].sum())

            def move(share: float) -> None:
                column.specs.given = {rate: begin + share * (target[rate] - begin)}

            X, more = _move(column, move, X, 1.0)
            used += more
        return X, used
    finally:
        column.specs.given = target


def _between(a: list[StageFeed], b: list[StageFeed], share: float) -> list[StageFeed]:
    """Feeds that are the share of the way from a to b, stage by stage."""
    out = []
    for old, new in zip(a, b):
        parts = (1 - share) * old.flow, share * new.flow
        flow = sum(parts)
        mean = lambda p, q: (parts[0] * p + parts[1] * q) / flow if flow else q  # noqa: B023, E731
        out.append(StageFeed(new.stage, flow, [mean(p, q) for p, q in zip(old.z, new.z)], mean(old.H, new.H),
                             [(1 - share) * p + share * q for p, q in zip(old.vapor, new.vapor)], mean(old.T, new.T), mean(old.HV, new.HV)))
    return out


def _walk(build: Callable[[list[StageFeed]], _Stages], X: Any, before: list[StageFeed], feeds: list[StageFeed]) -> tuple[Any, int]:
    """From the solution X for the feeds `before` to the one for `feeds`, in steps that the column can follow: it stays in its steady state."""
    if [f.stage for f in before] != [f.stage for f in feeds]:
        raise ArithmeticError("other stages")
    share, step, used = 0.0, 0.5, 0
    while share < 1:
        ahead = min(share + step, 1.0)
        try:
            new, more = build(_between(before, feeds, ahead) if ahead < 1 else feeds).newton(X, 25)
        except Exception:  # noqa: BLE001 - smaller steps
            step /= 2
            if step < 1 / 64:
                raise
            continue
        X, share, used, step = np.maximum(new, 1e-60), ahead, used + more, step * 1.5
    return new, used


def solve_stages(th: Any, feeds: list[StageFeed], P: list[float], specs: Specs, *, react: Any = None, nu: Any = None,
                 start: Any = None, states: str = "", before: list[StageFeed] | None = None) -> tuple[Profile, Any]:
    """The converged profile and its vector of unknowns, which `start` takes for a neighbouring problem.

    `react(j, T, x)` gives the extents (mol/s) of the reactions on stage j (0-based), `nu` their stoichiometric numbers.
    `states`: "cold" or "hot" looks for more steady states and returns the one with the lowest or highest mean
    temperature; from a `start` that leads to a solution it stays there. `before` are the feeds that `start` was solved for:
    if it is too far away, the feeds go from these to the new ones in steps."""
    F = sum(f.flow for f in feeds)
    for name in ("top_rate", "bottom_rate"):
        if name in specs.given and not 0 < specs.given[name] < F and react is None:
            raise StageError("stage_column_rate", spec=name, feed=round(F, 4))
    fed = {f.stage for f in feeds}
    for stage, exchanger in ((1, specs.condenser != "none"), (specs.stages, specs.reboiler)):
        if not exchanger and stage not in fed:  # nothing makes the liquid of the first or the vapour of the last stage
            raise StageError("stage_column_dry", stage=stage)
    share = 1.0
    column = _Stages(th, feeds, P, specs, (lambda j, T, x: share * np.asarray(react(j, T, x))) if react else None, nu)
    X, used, stays = None, 0, False
    starts = [start] if start is not None else []
    for begin in [*starts, 3, None, "curve"]:
        try:
            column.blend(1.0)  # a start that failed may have stopped on the way to the property package
            if begin is None or isinstance(begin, (int, str)):
                if react:  # the column without reaction first, then more and more of it
                    share = 0.0
                X, used = _by_curve(column) if begin == "curve" else _approach(column) if begin is None else column.newton(column.start(begin), 25)
                if react:
                    bare = np.maximum(X, 1e-9)
                    for shares in ((1.0,), (0.01, 0.1, 1.0), (1e-4, 1e-3, 0.01, 0.03, 0.1, 0.3, 1.0)):
                        try:
                            X = bare
                            for share in shares:
                                X, more = column.newton(np.maximum(X, 1e-12), 30)
                                used += more
                            break
                        except Exception:  # noqa: BLE001 - smaller steps
                            if len(shares) == 7:
                                raise
            else:
                share = 1.0
                try:
                    X, used = column.newton(begin)
                except Exception:  # noqa: BLE001
                    if before is None or react:
                        raise
                    X, used = _walk(lambda f: _Stages(th, f, P, specs, None, nu), begin, before, feeds)
                stays = True
            break
        except Exception:  # noqa: BLE001 - the property package may fail at a bad start; try the next one
            X = None
    if X is None:
        raise StageError("column_not_converged", iterations=60, reason="no start converged")
    others = []
    if states and specs.given and not stays:  # a neighbouring problem stays in its state
        from .column_states import steady_states

        solved = len(specs.log)
        others = steady_states(column, X)
        del specs.log[solved:]  # the steps are those of the first steady state
        X = others[-1 if states == "hot" else 0]
    N, c = specs.stages, len(th.ids)
    rows = X[:N * (2 * c + 1)].reshape(N, -1)
    v, T, l = rows[:, :c].copy(), rows[:, c].copy(), rows[:, c + 1:].copy()  # noqa: E741
    for flows in (l, v[1:] if column.total else v):  # a phase that is gone keeps a trace from the start
        if flows.sum(axis=1).min() < 1e-7:
            raise StageError("stage_column_dry", stage=int(flows.sum(axis=1).argmin()) + 1 + (flows is not l and column.total))
    formation = column.formation
    HL, HV = (np.array([column.phase(liquid, j, T[j], f[j])[1] * _H / f[j].sum() - formation @ f[j] / f[j].sum() for j in range(N)])
              for liquid, f in ((True, l), (False, v)))
    distillate = np.zeros(c)
    if column.total:
        distillate = X[-1] * l[0] * column.F
        v[0] = 0.0
    extents = np.array([column.extents(j, T[j], l[j]) for j in range(N)]) * column.F
    second = None
    if specs.two_liquids:
        pairs = [column.two(j, float(T[j]), l[j]) for j in range(N)]
        second = np.array([min(a.sum(), b.sum()) / (a.sum() + b.sum()) if pair else 0.0 for pair in pairs for a, b in [pair or (0, 0)]])
    return Profile(T, np.asarray(P, float), l * column.F, v * column.F, HL, HV, distillate, extents, used, second=second,
                   states=[(float(Z[c]), float(Z[(N - 1) * (2 * c + 1) + c])) for Z in others]), X
