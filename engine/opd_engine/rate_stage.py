"""Rate-based column: trays or packing with heat and mass transfer between vapour and liquid (T379, T380, T381, T384, T385, T387).

The nonequilibrium stage of Krishnamurthy and Taylor (AIChE J. 31 (1985) 449), as in Taylor and Krishna, *Multicomponent Mass
Transfer*, Wiley (1993), ch. 14. A stage is one tray or one slice of packing. Vapour and liquid have their own balances and
temperatures and meet only at the interface, which is in equilibrium:

    vapour     v_ij − v_i,j+1 − f^V_ij + N_ij = 0          H_V − … + E_j = 0
    liquid     l_ij − l_i,j−1 − f^L_ij − N_ij = 0          H_L − … − E_j − Q_j = 0
    interface  y^I_i = K_i(T^I, x^I, y^I) x^I_i
    vapour film (Maxwell–Stefan)   y_i − y^I_i = Σ_k (w_k N_i − w_i N_k) / g^V_ik
    liquid film (Maxwell–Stefan)   x^I_i − x_i + w_i (Δ ln γ_i − Σ_k w_k Δ ln γ_k) = Σ_k (w_k N_i − w_i N_k) / g^L_ik
    heat       E = h^V (T^V − T^I) + Σ N_i H^V_i = h^L (T^I − T^L) + Σ N_i H^L_i

- N counts from the vapour to the liquid; g = c k_ik a (mol/s) of every pair of components; w is the mean composition of the film.
- The driving force of the liquid includes the nonideality (thermodynamic factor), as the difference of ln γ over the film.
- `plug`: the phases flow through a slice of packing without mixing, and are mixed on a tray. The bulk composition and temperature
  of a slice are the means of both ends, so the error falls with the square of the slice. A component that a phase loses on its way
  counts with the logarithmic mean instead: its profile is exponential, and a straight line through a slice with more than two transfer
  units would end below zero, which left high slices and very pure products without a solution. On a tray the bulk is the leaving stream.
- Condenser and reboiler are equilibrium stages.

Coefficients, partial enthalpies and w are fixed while Newton's method solves the equations, then found again until nothing
changes. The balances hold exactly in every pass. The start is the column of equilibrium stages; if that is too far,
the resistances grow from nothing in steps.

Simplifications: no correction of the coefficients for high fluxes, no entrainment, no reactions in the films.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import numpy as np

from .stage_column import _H, Profile, Specs, StageError, StageFeed, _Stages, solve_stages


@dataclass
class Transfer:
    """Conductances of one stage: mol/s for every pair of components, W/K for heat."""

    gas: Any
    liquid: Any
    heat_gas: float
    heat_liquid: float


class _Rates(_Stages):
    def __init__(self, th: Any, feeds: list[StageFeed], P: Any, specs: Specs, plug: bool) -> None:
        super().__init__(th, feeds, P, specs, None, None)
        c = self.c
        self.width, self.tv, self.l0, self.tl = 4 * c + 3, c, c + 1, 2 * c + 1
        self.n0, self.ti, self.x0 = 2 * c + 2, 3 * c + 2, 3 * c + 3
        self.mean, self.share = float(plug), 1.0  # share of the mean of both ends in the bulk, and of the resistances
        self.hfv = np.zeros(self.N)
        self.fT = np.zeros((self.N, 2))  # flow times temperature of the vapour and the liquid of the feeds
        for f in feeds:
            vapor = sum(f.vapor)
            self.hfv[f.stage - 1] += vapor * f.HV / self.F / _H
            self.fT[f.stage - 1] += np.array([vapor, f.flow - vapor]) * f.T / self.F
        n = self.N
        self.R_gas, self.R_liquid = np.zeros((n, c, c)), np.zeros((n, c, c))  # Σ_k (w_k N_i − w_i N_k)/g_ik = R N
        self.w = np.zeros((n, c))
        self.heat = np.zeros((n, 2))
        self.partial = np.zeros((n, 2, c))
        self.mix = np.zeros((n, 2, 3))  # shares of the own, the neighbour's and the feed's temperature in the bulk

    def split(self, X: Any) -> tuple[Any, ...]:
        c = self.c
        rows = X[:self.N * self.width].reshape(self.N, self.width)
        return (rows[:, :c], rows[:, c], rows[:, self.l0:self.tl], rows[:, self.tl], rows[:, self.n0:self.ti], rows[:, self.ti], rows[:, self.x0:])

    def kinds(self, size: int) -> tuple[Any, Any]:
        k = np.arange(self.width)
        temperature = np.isin(k, (self.tv, self.tl, self.ti))
        out = []
        for one in (temperature, temperature | (k >= self.n0) & (k < self.ti)):
            row = np.zeros(size, bool)
            row[:self.N * self.width] = np.tile(one, self.N)
            out.append(row)
        return out[0], out[1]

    @staticmethod
    def solve(J: Any, r: Any) -> Any:
        from scipy.sparse import csc_matrix
        from scipy.sparse.linalg import splu

        return splu(csc_matrix(J)).solve(r)

    def bulk(self, j: int, flows: Any, liquid: bool) -> tuple[Any, Any, Any, float, float]:
        """Composition between both ends of stage j, its derivatives by the own and the neighbour's flows, and the flows of the ends."""
        near = j - 1 if liquid else j + 1
        feed = self.f[j] - self.fv[j] if liquid else self.fv[j]
        enters = feed + (flows[near] if 0 <= near < self.N else 0.0)
        own, total = flows[j].sum(), float(enters.sum())
        z, eye = flows[j] / own, np.eye(self.c)
        if total <= 1e-9 or not self.mean:
            return z, (eye - z[:, None]) / own, 0 * eye, own, own
        a = enters / total
        middle, by_own, by_near = _middle(z, a)
        whole = middle.sum()
        middle = middle / whole
        scaled = (eye - middle[:, None]) / whole
        return ((1 - self.mean) * z + self.mean * middle, (1 - self.mean) * (eye - z[:, None]) / own + self.mean * (scaled * by_own) @ (eye - z[:, None]) / own,
                self.mean * (scaled * by_near) @ (eye - a[:, None]) / total, own, total)

    def refresh(self, X: Any, transfer: Callable[..., Transfer]) -> None:
        """Conductances, film compositions and partial enthalpies at the profile X."""
        v, Tv, l, Tl, _, _, xI = self.split(X)  # noqa: E741
        for j in range(self.first, self.last):
            (y, _, _, Vo, Vi), (x, _, _, Lo, Li) = self.bulk(j, v, False), self.bulk(j, l, True)
            for k, (own, total, near, T) in enumerate(((Vo, Vi, j + 1, Tv), (Lo, Li, j - 1, Tl))):
                neighbour = float((v if k == 0 else l)[near].sum()) if 0 <= near < self.N else 0.0
                fed = self.fT[j, k]
                enters = total if self.mean and total != own else 0.0
                p = 0.5 * self.mean if enters else 0.0
                self.mix[j, k] = 1 - p, p * neighbour / total if enters else 0.0, p * fed / total if enters else 0.0
            T_gas, T_liquid = self.temperatures(j, Tv, Tl)
            g = transfer(j, T_gas, T_liquid, x, y, 0.5 * (Lo + Li) * self.F, 0.5 * (Vo + Vi) * self.F)
            films = 0.5 * (y + self.interface(j, v, X)), 0.5 * (x + xI[j])
            for R, w, pairs in ((self.R_gas, films[0], g.gas), (self.R_liquid, films[1], g.liquid)):
                w = np.maximum(w, 0) / np.maximum(w, 0).sum()
                resist = self.F / pairs
                np.fill_diagonal(resist, 0.0)
                R[j] = np.diag(resist @ w) - w[:, None] * resist
            self.w[j] = np.maximum(films[1], 0) / np.maximum(films[1], 0).sum()
            self.heat[j] = g.heat_gas / self.F / _H, g.heat_liquid / self.F / _H
            self.partial[j] = self.derived(False, j, Tv[j], v[j])[3][1:], self.derived(True, j, Tl[j], l[j])[3][1:]

    def temperatures(self, j: int, Tv: Any, Tl: Any) -> tuple[float, float]:
        out = []
        for k, (T, near) in enumerate(((Tv, j + 1), (Tl, j - 1))):
            a, b, c = self.mix[j, k]
            out.append(float(a * T[j] + (b * T[near] if b else 0.0) + c))
        return out[0], out[1]

    def interface(self, j: int, v: Any, X: Any) -> Any:
        """Vapour composition at the interface, from the vapour film."""
        N = X[j * self.width + self.n0:j * self.width + self.ti]
        return np.maximum(self.bulk(j, v, False)[0] - self.share * self.R_gas[j] @ N, 1e-30)

    def equations(self, X: Any, jacobian: bool) -> tuple[Any, Any, Any]:
        N, c, m = self.N, self.c, self.width
        size = N * m + int(self.total)
        v, Tv, l, Tl, flux, Ti, xI = self.split(X)  # noqa: E741
        ratio = X[-1] if self.total else 0.0
        r, scale = np.zeros(size), np.ones(size)
        J = np.zeros((size, size)) if jacobian else None
        eye = np.eye(c)
        hl, hv = np.zeros(N), np.zeros(N)
        dhl, dhv = np.zeros((N, c + 1)), np.zeros((N, c + 1))
        rate = [self.first <= j < self.last for j in range(N)]
        for j in range(N):
            if jacobian:
                _, hl[j], _, dhl[j] = self.derived(True, j, Tl[j], l[j])
                _, hv[j], _, dhv[j] = self.derived(False, j, Tv[j], v[j])
            else:
                hl[j], hv[j] = self.phase(True, j, Tl[j], l[j])[1], self.phase(False, j, Tv[j], v[j])[1]
        h = hl, hv, dhl, dhv
        for j in range(N):
            o = j * m
            vapor, liquid = slice(o, o + c), slice(o + self.l0, o + self.tl)
            moved, inter = slice(o + self.n0, o + self.ti), slice(o + self.x0, o + m)
            leaves = not (self.total and j == 0)
            split = 1 + (ratio if j == 0 else 0.0)
            # balances
            a, b = slice(o, o + c), slice(o + c + 1, o + 2 * c + 1)
            r[a] = (v[j] if leaves else 0.0) + flux[j] - self.fv[j] - (v[j + 1] if j + 1 < N else 0.0)
            r[b] = split * l[j] - flux[j] - (self.f[j] - self.fv[j]) - (l[j - 1] if j else 0.0)
            if jacobian:
                J[a, vapor] += eye if leaves else 0 * eye
                J[a, moved] += eye
                J[b, liquid] += split * eye
                J[b, moved] -= eye
                if j + 1 < N:
                    J[a, o + m:o + m + c] -= eye
                if j:
                    J[b, o - m + self.l0:o - m + self.tl] -= eye
                if self.total and j == 0:
                    J[b, -1] = l[0]
            film, heat, last = slice(o + self.x0, o + m), o + self.ti, slice(o + self.n0, o + self.ti)
            if not rate[j]:  # equilibrium: the interface is the bulk of both phases
                r[film], r[heat], r[o + 2 * c + 1] = xI[j] - l[j] / l[j].sum(), (Ti[j] - Tl[j]) / 100, (Tv[j] - Tl[j]) / 100
                y, dy = v[j] / v[j].sum(), (eye - (v[j] / v[j].sum())[:, None]) / v[j].sum()
                resist = 0 * eye
                if jacobian:
                    J[film, inter] += eye
                    J[film, liquid] -= (eye - (l[j] / l[j].sum())[:, None]) / l[j].sum()
                    J[heat, heat], J[heat, o + self.tl], J[o + 2 * c + 1, o + self.tv], J[o + 2 * c + 1, o + self.tl] = 0.01, -0.01, 0.01, -0.01
                near = None
            else:
                y, dy, near, _, _ = self.bulk(j, v, False)
                resist = self.share * self.R_gas[j]
            # equilibrium at the interface
            yI = y - resist @ flux[j]
            safe = np.maximum(yI, 1e-30)
            if jacobian:
                li, _, dli, _ = self.derived(True, j, Ti[j], xI[j])
                vi, _, dvi, _ = self.derived(False, j, Ti[j], safe)
            else:
                li, vi = self.phase(True, j, Ti[j], xI[j])[0], self.phase(False, j, Ti[j], safe)[0]
            K = np.exp(np.clip(li - vi, -100, 100))
            if np.abs(li - vi).max() < 1e-3:
                raise ArithmeticError("one phase")
            kx = (K * xI[j])[:, None]
            r[last], scale[last] = yI - K * xI[j], 1 + K
            if jacobian:
                D = eye + kx * dvi[:, 1:]  # by the vapour at the interface
                J[last, vapor] += D @ dy
                J[last, moved] -= D @ resist
                if near is not None and j + 1 < N:
                    J[last, o + m:o + m + c] += D @ near
                J[last, inter] -= np.diag(K) + kx * dli[:, 1:]
                J[last, o + self.ti] -= (kx * (dli[:, :1] - dvi[:, :1]))[:, 0]
            if not rate[j]:
                continue
            # liquid film
            x, dx, before, _, _ = self.bulk(j, l, True)
            resist = self.share * self.R_liquid[j]
            w = self.w[j]
            project = np.diag(w) - np.outer(w, w)
            if jacobian:
                lb, _, dlb, _ = self.derived(True, j, Ti[j], x)
            else:
                lb = self.phase(True, j, Ti[j], x)[0]
            r[film] = xI[j] - x + self.share * project @ (li - lb) - resist @ flux[j]
            if jacobian:
                J[film, inter] += eye + self.share * project @ dli[:, 1:]
                J[film, o + self.ti] += self.share * project @ (dli[:, 0] - dlb[:, 0])
                through = eye + self.share * project @ dlb[:, 1:]
                J[film, liquid] -= through @ dx
                J[film, moved] -= resist
                if j:
                    J[film, o - m + self.l0:o - m + self.tl] -= through @ before
            # heat
            T_gas, T_liquid = self.temperatures(j, Tv, Tl)
            hg, hq = self.heat[j]
            Hg, Hq = self.partial[j]
            E, inward = hg * (T_gas - Ti[j]) + self.share * flux[j] @ Hg, hq * (Ti[j] - T_liquid) + self.share * flux[j] @ Hq
            size_h = max(hg, hq, 1e-12)
            r[heat] = (E - inward) / size_h / 100
            row = o + 2 * c + 1
            # `share` multiplies the resistances: E = (h ΔT + share Σ N H)/share
            r[row] = hv[j] - (hv[j + 1] if j + 1 < N else 0.0) - self.hfv[j] + E / self.share
            if jacobian:
                g_own, g_near, _ = self.mix[j, 0]
                l_own, l_near, _ = self.mix[j, 1]
                for at, factor in ((row, 1 / self.share), (heat, 0.01 / size_h)):
                    J[at, o + self.tv] += factor * hg * g_own
                    J[at, o + self.ti] -= factor * hg
                    J[at, moved] += factor * self.share * Hg
                    if j + 1 < N:
                        J[at, o + m + self.tv] += factor * hg * g_near
                f = 0.01 / size_h
                J[heat, o + self.ti] -= f * hq
                J[heat, o + self.tl] += f * hq * l_own
                J[heat, moved] -= f * self.share * Hq
                if j:
                    J[heat, o - m + self.tl] += f * hq * l_near
                J[row, o + self.tv] += dhv[j, 0]
                J[row, vapor] += dhv[j, 1:]
                if j + 1 < N:
                    J[row, o + m + self.tv] -= dhv[j + 1, 0]
                    J[row, o + m:o + m + c] -= dhv[j + 1, 1:]
        for j in range(self.first, self.last):  # both phases together, in the row of a stage's energy balance
            row = j * m + c
            if self.specs.temperatures is None:
                self.energy(r, J, j, self.q[j], row, h)
            else:
                r[row] = (Tl[j] - self.specs.temperatures[j]) / 100
                if jacobian:
                    J[row, j * m + self.tl] = 0.01
        self.specify(r, J, v, l, ratio, h)
        return r, scale, J


def _middle(leaves: Any, enters: Any) -> tuple[Any, Any, Any]:
    """Mean composition of a phase in plug flow, and its derivatives by both ends: arithmetic for a component that it takes up,
    logarithmic for one that it loses. Both have the same value and slope where the ends are equal."""
    a, b = np.maximum(leaves, 1e-30), np.maximum(enters, 1e-30)
    u = np.minimum(np.log(a / b), 0.0)
    small = u > -1e-2
    w = np.where(small, -1.0, u)
    value = np.where(small, 0.5 * (a + b) * (1 - u * u / 12), b * np.expm1(w) / w)
    by_leaving = np.where(small, 0.5 - u / 6 + u * u / 24, (w + np.expm1(-w)) / w**2)
    by_entering = np.where(small, 0.5 + u / 6 + u * u / 24, (np.expm1(w) - w) / w**2)
    return value, by_leaving, by_entering


def solve_rates(th: Any, feeds: list[StageFeed], P: list[float], specs: Specs, transfer: Callable[..., Transfer], *, plug: bool = False,
                start: Any = None) -> tuple[Profile, Any]:
    """The converged profile and its unknowns, which `start` takes for a neighbouring problem.

    `transfer(j, T_gas, T_liquid, x, y, L, V)` gives the conductances of stage j (0-based) at its mean state, flows in mol/s."""
    column = _Rates(th, feeds, P, specs, plug)
    c, N = column.c, column.N
    used = 0
    if start is None:
        ideal, X0 = solve_stages(th, feeds, P, specs)
        rows = X0[:N * (2 * c + 1)].reshape(N, -1)
        v, T, l = rows[:, :c], rows[:, c:c + 1], rows[:, c + 1:]  # noqa: E741
        real = v.copy()
        if column.total:
            real[0] = 0.0
        flux = np.vstack([real[1:], np.zeros(c)]) + column.fv - real
        start = np.concatenate([np.hstack([v, T, l, T, flux, T, l / l.sum(axis=1, keepdims=True)]).ravel(), X0[N * (2 * c + 1):]])
        used = ideal.iterations

    def settle(X: Any, passes: int, tolerance: float) -> tuple[Any, int]:
        spent = 0
        for _ in range(passes):
            column.refresh(X, transfer)
            before = X
            X, more = column.newton(np.where(column.kinds(len(X))[1], X, np.maximum(X, 1e-14)), 30)
            spent += more
            change = np.abs(X - before)
            change[column.kinds(len(X))[0]] /= 100
            if change.max() < tolerance:
                return X, spent
        raise ArithmeticError("passes")

    found = failure = None
    for shares in ((1.0,), (0.02, 0.1, 0.3, 1.0), (0.003, 0.01, 0.02, 0.05, 0.1, 0.18, 0.3, 0.45, 0.65, 0.85, 1.0)):
        X = start
        try:
            ahead, reached = list(shares), 0.0
            while ahead:
                column.share, column.mean = ahead[0], ahead[0] if plug else 0.0
                try:
                    X, more = settle(X, 40, 1e-7 if ahead[0] == 1.0 else 1e-2)
                except (ArithmeticError, ValueError, RuntimeError, np.linalg.LinAlgError):
                    if len(shares) < 11 or ahead[0] - reached < 0.01:
                        raise
                    ahead.insert(0, 0.5 * (reached + ahead[0]))  # the last way halves a step that is too long
                    continue
                reached = ahead.pop(0)
                used += more
            found = X
            break
        except (ArithmeticError, ValueError, RuntimeError, np.linalg.LinAlgError) as exc:
            failure = exc
    if found is None:
        raise StageError("column_not_converged", iterations=used, reason=str(failure) or "no start converged")
    v, Tv, l, Tl, _, Ti, _ = (a.copy() for a in column.split(found))  # noqa: E741
    for flows in (l, v[1:] if column.total else v):
        if flows.sum(axis=1).min() < 1e-7:
            raise StageError("stage_column_dry", stage=int(flows.sum(axis=1).argmin()) + 1 + (flows is not l and column.total))
    HL, HV = (np.array([column.phase(liquid, j, T[j], f[j])[1] * _H / f[j].sum() for j in range(N)]) for liquid, f, T in ((True, l, Tl), (False, v, Tv)))
    distillate = np.zeros(c)
    if column.total:
        distillate = found[-1] * l[0] * column.F
        v[0] = 0.0
    return Profile(Tl, np.asarray(P, float), l * column.F, v * column.F, HL, HV, distillate, np.zeros((N, 0)), used, Tv, Ti), found
