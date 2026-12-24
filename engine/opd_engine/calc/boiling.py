"""Boiling liquids at one pressure, for the many evaluations of batch and dynamic columns.

`Boiling(th, P, active)` gives for liquid compositions (one row per stage) the bubble temperature, the vapour in equilibrium, the molar
enthalpies of both phases, and the derivative of the saturated-liquid enthalpy with composition. K = φ_L/φ_V of the property package.

Two components: cubic splines through 161 rigorous bubble points, closer together at both ends; ln K is interpolated, so that Henry's law holds towards
infinite dilution.

More components: ln K_i = f_i(T) + r_i(x) and enthalpies Σ x_i h_i(T) + r(x), with splines f and h in T and polynomials r on the composition triangle fitted to
rigorous bubble points (r is zero for an ideal mixture). The degree rises until K and T of points that were not fitted agree within 0.3 % and 0.05 K; the
largest differences are in `error`. If no degree reaches that, every point is solved rigorously (Newton on ln Σ K x), which is slow.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from .core import Problem

_TRACE = 1e-7


class Boiling:
    def __init__(self, th: Any, P: float, active: list[int]) -> None:
        self.liquid, self.gas = th.flasher.liquid, th.flasher.gas
        self.P, self.active, self.size = P, active, len(th.ids)
        n = len(active)
        try:
            start = th.flash_raw(self._full(np.full(n, 1 / n)), P=P, VF=0.0)
            self._T = float(start.T)
        except Exception as exc:
            raise Problem("diagram_no_equilibrium") from exc
        self.table = self.fit = None
        self.error = (0.0, 0.0)  # largest relative difference of K and difference of T (K) of the fit
        if n > 2:
            self._fit(n)
        if n == 2:
            from scipy.interpolate import CubicSpline

            grid = 0.5 - 0.5 * np.cos(np.linspace(0, math.pi, 161))
            rows = [self.point(np.array([v, 1 - v])) for v in grid]
            for a, b in zip(rows, rows[1:]):
                if abs(b[0] - a[0]) > 0.35 * abs(max(r[0] for r in rows) - min(r[0] for r in rows)) + 5:
                    raise Problem("diagram_no_equilibrium")
            self.table = CubicSpline(grid, np.array([[r[0], *r[1], r[2], r[3]] for r in rows]))
            self.slope = self.table.derivative()

    def _full(self, x: np.ndarray) -> list[float]:
        zs = [0.0] * self.size
        for i, v in zip(self.active, x):
            zs[i] = float(v)
        return zs

    def point(self, x: np.ndarray, guess: float | None = None) -> tuple[float, np.ndarray, float, float]:
        """(T, ln K, h, H) of one liquid at its bubble point."""
        raised = np.maximum(x, _TRACE)
        raised = raised / raised.sum()
        zs = self._full(raised)
        T, y = guess or self._T, raised.copy()
        old: tuple[float, float] | None = None
        for _ in range(80):
            try:
                a = np.array(self.liquid.to(T=T, P=self.P, zs=zs).lnphis())[self.active]
                b = np.array(self.gas.to(T=T, P=self.P, zs=self._full(y)).lnphis())[self.active]
            except Exception as exc:
                raise Problem("diagram_no_equilibrium") from exc
            logs = a - b
            parts = raised * np.exp(logs)
            total = float(parts.sum())
            error = math.log(total)
            y = parts / total
            if abs(error) < 1e-11 and old is not None:
                break
            if old is None or old[0] == T:
                step = -error * T / 12  # Clausius-Clapeyron with Trouton's rule, about 10.6 near the boiling point
            else:
                slope = (error - old[1]) / (T - old[0])
                step = -error / slope if slope > 1e-6 else -error * T / 12
            old = (T, error)
            T += max(-20.0, min(20.0, step))
            if not 20.0 < T < 2500.0:
                raise Problem("diagram_no_equilibrium")
        else:
            raise Problem("diagram_no_equilibrium")
        self._T = T
        return T, logs, float(self.liquid.to(T=T, P=self.P, zs=zs).H()), float(self.gas.to(T=T, P=self.P, zs=self._full(y)).H())

    # ---- three and more components
    def _fit(self, n: int) -> None:
        from scipy.interpolate import CubicSpline

        rng = np.random.default_rng(1)
        sizes = {d: math.comb(n - 1 + d, d) for d in range(1, 10)}
        degrees = [d for d in (2, 4, 6, 8) if sizes[d] <= 220] if n < 7 else [2]
        count = int(2.5 * sizes[degrees[-1]]) + 60
        # corners, edges and the inside: Dirichlet samples with a small exponent crowd towards the edges
        spots = np.vstack([np.eye(n), rng.dirichlet(np.full(n, 0.4), count // 2), rng.dirichlet(np.ones(n), count - count // 2)])
        points = [self.point(z) for z in spots]
        T = np.array([p[0] for p in points])
        grid = np.linspace(T.min() - 15, T.max() + 15, 60)
        middle = self._full(np.full(n, 1 / n))
        try:
            logs = [(np.array(self.liquid.to(T=float(t), P=self.P, zs=middle).lnphis()) - np.array(self.gas.to(T=float(t), P=self.P, zs=middle).lnphis()))[self.active] for t in grid]
            heats = [[float(phase.to(T=float(t), P=self.P, zs=self._full(unit)).H()) for phase in (self.liquid, self.gas) for unit in np.eye(n)] for t in grid]
        except Exception as exc:
            raise Problem("diagram_no_equilibrium") from exc
        self.base = CubicSpline(grid, np.hstack([np.array(logs), np.array(heats)]))
        self.base_slope = self.base.derivative()
        self.range = (float(grid[0]), float(grid[-1]))
        x = np.maximum(spots, _TRACE)
        x /= x.sum(axis=1, keepdims=True)
        K = np.array([p[1] for p in points])
        y = x * np.exp(K)
        y /= y.sum(axis=1, keepdims=True)
        base = self.base(T)
        rest = np.column_stack([K - base[:, :n], [p[2] for p in points] - (x * base[:, n:2 * n]).sum(axis=1), [p[3] for p in points] - (y * base[:, 2 * n:]).sum(axis=1)])
        test = np.arange(len(x)) % 5 == 4
        test[:n] = False
        for d in degrees:
            self.powers = np.array([p for p in np.ndindex(*(d + 1,) * (n - 1)) if sum(p) <= d])
            basis = self._basis(x)
            self.fit = np.linalg.lstsq(basis[~test], rest[~test], rcond=None)[0]
            t, found, _, _ = self._saturated(x[test])
            self.error = (float(np.abs(np.expm1(found - K[test])).max()), float(np.abs(t - T[test]).max()))
            if self.error[0] < 3e-3 and self.error[1] < 0.05:
                self.fit = np.linalg.lstsq(basis, rest, rcond=None)[0]
                return
        self.fit = None

    def _basis(self, x: np.ndarray) -> np.ndarray:
        powers = [np.ones_like(x[:, :-1])]
        for _ in range(int(self.powers.max())):
            powers.append(powers[-1] * x[:, :-1])
        stacked = np.array(powers)  # power, row, component
        out = np.ones((len(x), len(self.powers)))
        for i in range(x.shape[1] - 1):
            out *= stacked[self.powers[:, i], :, i].T
        return out

    def _saturated(self, x: np.ndarray, guesses: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """(T, ln K, h, H) of the fit for rows of compositions."""
        n = x.shape[1]
        rest = self._basis(x) @ self.fit
        T = np.full(len(x), sum(self.range) / 2) if guesses is None else guesses
        for _ in range(60):
            logs = self.base(T)[:, :n] + rest[:, :n]
            y = x * np.exp(logs)
            total = y.sum(axis=1)
            step = -np.log(total) * total / (y * self.base_slope(T)[:, :n]).sum(axis=1)
            T = np.clip(T + np.clip(step, -40, 40), *self.range)
            if np.abs(step).max() < 1e-9:
                break
        base = self.base(T)
        logs = base[:, :n] + rest[:, :n]
        y = x * np.exp(logs)
        y /= y.sum(axis=1, keepdims=True)
        return T, logs, (x * base[:, n:2 * n]).sum(axis=1) + rest[:, n], (y * base[:, 2 * n:]).sum(axis=1) + rest[:, n + 1]

    def __call__(self, x: np.ndarray, guesses: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """(T, y, h, H, dh/dx) for rows of compositions; dh/dx has one column per component and is used with changes that add up to zero."""
        if self.table is not None:
            v = np.clip(x[:, 0], 0.0, 1.0)
            t, d = self.table(v), self.slope(v)
            y = x * np.exp(t[:, 1:3])
            gradient = np.zeros_like(x)
            gradient[:, 0] = d[:, 3]
            return t[:, 0], y / y.sum(axis=1, keepdims=True), t[:, 3], t[:, 4], gradient
        n, count = x.shape[1], len(x)
        if self.fit is not None:
            move = 1e-5
            moved = np.vstack([x, *(x + move * (np.eye(n)[i] - np.eye(n)[-1]) for i in range(n - 1))])
            T, logs, h, H = self._saturated(moved, None if guesses is None else np.tile(guesses, n))
            y = x * np.exp(logs[:count])
            gradient = np.zeros_like(x)
            for i in range(n - 1):
                gradient[:, i] = (h[count * (i + 1):count * (i + 2)] - h[:count]) / move
            return T[:count], y / y.sum(axis=1, keepdims=True), h[:count], H[:count], gradient
        T, h, H, y, gradient = np.empty(count), np.empty(count), np.empty(count), np.empty_like(x), np.zeros_like(x)
        for k, row in enumerate(x):
            T[k], logs, h[k], H[k] = self.point(row, None if guesses is None else guesses[k])
            y[k] = row * np.exp(logs)
            y[k] /= y[k].sum()
            for i in range(n - 1):  # against the last component
                move = 1e-4 if row[-1] > 1e-4 else -1e-4
                other = row.copy()
                other[i] += move
                other[-1] -= move
                gradient[k, i] = (self.point(np.maximum(other, 0.0), T[k])[2] - h[k]) / move
        return T, y, h, H, gradient
