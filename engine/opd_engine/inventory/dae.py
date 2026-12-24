"""Stiff solver for differential-algebraic systems M y' = f(t, y) of index 1, with a diagonal M of ones and zeros (T488).

Method: collocation at the three Radau points (Radau IIA, order 5 for the states), as described by E. Hairer and G. Wanner, *Solving Ordinary
Differential Equations II*, section IV.8. The coefficients are not typed in: they follow from the collocation conditions

    a_ij = ∫_0^{c_i} l_j(s) ds,  c = roots of d²/dx² [x² (x - 1)³]

and the embedded formula of the error estimate from its three order conditions. A zero on the diagonal of M makes the row an equation 0 = f_i.
SciPy's own Radau has no M, which is why this one exists; without algebraic rows both give the same steps up to the step control.

Error control: every step keeps the scaled error below 1, the algebraic unknowns included. Where a function `g(t, y)` of `events` changes sign,
the step is cut at the root of the collocation polynomial.
"""

from __future__ import annotations

import math
import warnings
from typing import Any, Callable, Sequence

import numpy as np


def _coefficients() -> tuple[np.ndarray, ...]:
    c = np.array([(4 - math.sqrt(6)) / 10, (4 + math.sqrt(6)) / 10, 1.0])
    powers = np.vander(c, 3, increasing=True)
    A = (c[:, None] ** np.arange(1, 4) / np.arange(1, 4)) @ np.linalg.inv(powers)
    values, vectors = np.linalg.eig(np.linalg.inv(A))
    real = int(np.argmin(abs(values.imag)))
    pair = int(np.argmax(values.imag))
    first = vectors[:, real].real
    T = np.column_stack([first / first[2], vectors[:, pair] / vectors[2, pair], (vectors[:, pair] / vectors[2, pair]).conj()])
    share = 1 / values[real].real  # weight of f(t, y) in the embedded formula
    weights = -share * np.linalg.inv(powers).T @ np.array([1.0, 0, 0])  # difference of the weights at the three points
    # y(t + s h) = y + sum_j Z_j p_j(s) with p_j(0) = 0 and p_j(c_i) = delta_ij, as powers s, s², s³
    dense = np.linalg.inv(np.column_stack([c, c**2, c**3]))
    return c, np.linalg.inv(A), values[real].real, values[pair], T, np.linalg.inv(T), weights @ np.linalg.inv(A) / share, dense


def integral(share: float) -> np.ndarray:
    """Weights of the values at the three points for the integral over the first `share` of a step."""
    return np.array([share, share**2 / 2, share**3 / 3]) @ np.linalg.inv(np.vander(C, 3, increasing=True))


C, A_INV, REAL, COMPLEX, T_, T_INV, ERROR, DENSE = _coefficients()
NEWTON = 7


class DAEError(Exception):
    """The integration could not go on; `time` is how far it got."""

    def __init__(self, reason: str, time: float) -> None:
        super().__init__(f"{reason} at t = {time:g}")
        self.reason, self.time = reason, time


def groups(pattern: np.ndarray) -> list[np.ndarray]:
    """Columns that touch no common row of `pattern` (true where a derivative can differ from 0), so that one evaluation serves them all."""
    left, out = list(np.argsort(-pattern.sum(axis=0), kind="stable")), []
    while left:
        rows, chosen, rest = np.zeros(len(pattern), dtype=bool), [], []
        for j in left:
            if np.any(rows & pattern[:, j]):
                rest.append(j)
            else:
                chosen.append(j)
                rows |= pattern[:, j]
        out.append(np.array(chosen))
        left = rest
    return out


def jacobian(f: Callable[[float, np.ndarray], np.ndarray], t: float, y: np.ndarray, base: np.ndarray, scale: np.ndarray, pattern: np.ndarray | None = None,
             together: list[np.ndarray] | None = None) -> np.ndarray:
    out = np.zeros((len(base), len(y)))
    root = math.sqrt(np.finfo(float).eps)
    if pattern is not None and together is not None:
        for columns in together:
            moved = y.copy()
            moved[columns] += root * np.maximum(abs(y[columns]), scale[columns])
            change = f(t, moved) - base
            for j in columns:
                out[:, j] = np.where(pattern[:, j], change / (moved[j] - y[j]), 0.0)
        return out
    for j in range(len(y)):
        moved = y.copy()
        moved[j] += root * max(abs(y[j]), scale[j])
        out[:, j] = (f(t, moved) - base) / (moved[j] - y[j])
    return out


def consistent(f: Callable[[float, np.ndarray], np.ndarray], t: float, y: np.ndarray, mass: np.ndarray, scale: np.ndarray, tol: float = 1e-10) -> np.ndarray:
    """`y` with the algebraic unknowns solved for the given states (Newton with step halving); DAEError if that fails."""
    free = np.flatnonzero(mass == 0)
    if not len(free):
        return y
    y = y.copy()

    def rest(part: np.ndarray, at: float = t) -> np.ndarray:
        full = y.copy()
        full[free] = part
        return f(at, full)[free]

    x, value = y[free].copy(), None
    for _ in range(50):
        value = rest(x) if value is None else value
        J = jacobian(lambda _, v: rest(v), t, x, value, scale[free])
        try:
            step = np.linalg.solve(J, -value)
        except np.linalg.LinAlgError as exc:
            raise DAEError("singular", t) from exc
        if not np.all(np.isfinite(step)):
            raise DAEError("start", t)
        share, size = 1.0, np.linalg.norm(value)
        while True:
            trial = rest(x + share * step)
            if np.all(np.isfinite(trial)) and (np.linalg.norm(trial) <= (1 - 1e-4 * share) * size or np.max(abs(step) / np.maximum(abs(x), scale[free])) < 1e-9):
                break
            share /= 2
            if share < 1e-6:
                raise DAEError("start", t)
        x, value = x + share * step, trial
        if share == 1.0 and np.max(abs(step) / np.maximum(abs(x), scale[free])) < tol:
            y[free] = x
            return y
    raise DAEError("start", t)


class Solution:
    def __init__(self) -> None:
        self.t: list[float] = []
        self.y: list[np.ndarray] = []
        self.pieces: list[tuple[float, float, np.ndarray, np.ndarray]] = []  # start, step, y, coefficients of s, s², s³
        self.event: int | None = None  # the event that ended the run
        self.evaluations = self.jacobians = self.steps = self.rejected = 0

    def __call__(self, t: float) -> np.ndarray:
        import bisect

        k = min(max(bisect.bisect_left(self.t, t) - 1, 0), len(self.pieces) - 1)
        start, h, y, q = self.pieces[k]
        s = (t - start) / h
        return y + s * (q[0] + s * (q[1] + s * q[2]))


def solve(f: Callable[[float, np.ndarray], np.ndarray], span: tuple[float, float], y0: np.ndarray, mass: np.ndarray, rtol: float = 1e-6, atol: np.ndarray | float = 1e-9,
          events: Sequence[Callable[[float, np.ndarray], float]] = (), first_step: float | None = None, max_step: float = math.inf,
          accepted: Callable[[float, np.ndarray, tuple[Any, ...]], object] | None = None, typical: np.ndarray | None = None, pattern: np.ndarray | None = None, max_steps: int = 20000) -> Solution:
    """Integrate from span[0] to span[1], or to the first event. `y0` must be consistent (see `consistent`). `f` may raise ArithmeticError or
    ValueError for a state without physical meaning: the step is then made smaller. `accepted(t, y, piece)` is called after every step
    with its polynomial (start, h, y, coefficients) and
    ends the run (event -1) when it returns something true. `typical` is the size
    of the unknowns for the numerical derivatives, `pattern` where these can differ from 0."""
    from scipy.linalg import lu_factor, lu_solve
    from scipy.optimize import brentq

    t, end = span
    y = np.array(y0, dtype=float)
    n, M = len(y), np.asarray(mass, dtype=float)
    atol = np.broadcast_to(np.asarray(atol, dtype=float), (n,))
    rtol = max(rtol, 1e-12)
    newton_tol = max(10 * np.finfo(float).eps / rtol, 0.2 * min(0.03, rtol**0.5))
    out = Solution()
    out.t.append(t)
    out.y.append(y.copy())
    together = groups(pattern) if pattern is not None else None

    def call(at: float, v: np.ndarray) -> np.ndarray | None:
        out.evaluations += 1
        try:
            r = f(at, v)
        except (ArithmeticError, ValueError):
            return None
        return r if np.all(np.isfinite(r)) else None

    def norm(v: np.ndarray, scale: np.ndarray) -> float:
        return float(np.linalg.norm(v / scale) / math.sqrt(n))

    slope = call(t, y)
    if slope is None:
        raise DAEError("start", t)
    scale = atol + rtol * abs(y)
    if first_step is None:
        rate = norm(slope * M, scale)
        first_step = 0.01 * max(norm(y, scale), 1.0) / rate if rate > 0 else 1e-3 * (end - t)
    h = min(first_step, end - t, max_step)
    J = None
    current = False  # J belongs to the present state
    factors: tuple[Any, Any] | None = None
    last_h = last_error = None
    Z = np.zeros((3, n))
    before = [g(t, y) for g in events]
    while t < end:
        if out.steps + out.rejected > max_steps:
            raise DAEError("steps", t)
        if h < 1e-14 * abs(t) or h < 1e-20 * (end - span[0]):
            raise DAEError("step_size", t)
        if t + h >= end - 1e-12 * (end - span[0]):
            h, factors = end - t, None if h != end - t else factors
        if J is None:
            try:
                J = jacobian(f, t, y, slope, np.maximum(atol / rtol, 1e-5 * np.max(abs(y))) if typical is None else typical, pattern, together)
            except (ArithmeticError, ValueError) as exc:
                raise DAEError("jacobian", t) from exc
            out.jacobians += 1
            current, factors = True, None
        if factors is None:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                factors = (lu_factor(np.diag(M * REAL / h) - J), lu_factor(np.diag(M * COMPLEX / h) - J))
        # the last polynomial, continued, starts Newton's method
        if out.pieces and last_h:
            s = 1 + C * h / last_h
            q = out.pieces[-1][3]
            Z = s[:, None] * (q[0] + s[:, None] * (q[1] + s[:, None] * q[2])) - q.sum(axis=0)
        else:
            Z = np.zeros((3, n))
        scale = atol + rtol * abs(y)
        done, old, rate = False, None, None
        for count in range(1, NEWTON + 1):
            F = [call(t + c * h, y + z) for c, z in zip(C, Z)]
            if any(v is None for v in F):
                break
            rest = np.array(F) - (A_INV @ Z) * M / h
            W = T_INV @ rest
            one, two = lu_solve(factors[0], W[0].real), lu_solve(factors[1], W[1])
            step = (T_ @ np.array([one, two, two.conj()])).real
            size = float(np.linalg.norm(step / scale) / math.sqrt(3 * n))
            if not math.isfinite(size):
                break
            if old:
                rate = size / old
                if size > newton_tol and (rate >= 1 or rate ** (NEWTON - count) / (1 - rate) * size > newton_tol):
                    break
            Z = Z + step
            if size == 0 or (rate is not None and (size < newton_tol if rate >= 0.5 else rate / (1 - rate) * size < newton_tol)):  # near round-off the steps stop shrinking
                done = True
                break
            old = size
        if not done:
            if current:
                h, factors = h / 2, None
                out.rejected += 1
            else:
                J = None
            continue
        new = y + Z[2]
        pull = M * (ERROR @ Z) / h
        estimate = lu_solve(factors[0], slope + pull)
        scale = atol + rtol * np.maximum(abs(y), abs(new))
        error = norm(estimate, scale)
        if error >= 1 and (out.rejected or not out.steps):
            again = call(t, y + estimate)
            if again is not None:
                error = norm(lu_solve(factors[0], again + pull), scale)
        safety = 0.9 * (2 * NEWTON + 1) / (2 * NEWTON + count)
        error = max(error, 1e-10)
        change = 1.0 if last_error is None or last_h is None else h / last_h * (last_error / error) ** 0.25
        factor = min(1.0, change) * error**-0.25
        if error > 1:
            h, factors = h * max(0.2, safety * factor), None
            out.rejected += 1
            continue
        fresh = call(t + h, new)
        if fresh is None:
            h, factors = h / 2, None
            out.rejected += 1
            continue
        q = DENSE @ Z
        piece = (t, h, y, q)
        out.steps += 1
        cut, which = None, None
        after = [g(t + h, new) for g in events]
        for k, (a, b) in enumerate(zip(before, after)):
            way = getattr(events[k], "direction", 0)  # 1: only upwards, -1: only downwards
            if (a * b < 0 or (b == 0 and a != 0)) and (way == 0 or way * a < 0):
                def at(s: float, g: Any = events[k]) -> float:
                    return g(t + s * h, y + s * (q[0] + s * (q[1] + s * q[2])))

                s = 1.0 if b == 0 else brentq(at, 0.0, 1.0, xtol=1e-12) if at(0.0) * at(1.0) < 0 else 1.0
                if cut is None or s < cut:
                    cut, which = s, k
        out.pieces.append(piece)
        if cut is not None:
            t = t + cut * h
            y = y + cut * (q[0] + cut * (q[1] + cut * q[2]))
            out.t.append(t)
            out.y.append(y)
            out.event = which
            if accepted:
                accepted(t, y, piece)
            return out
        last_h, last_error, before = h, error, after
        t, y, slope = (end if t + h >= end else t + h), new, fresh
        out.t.append(t)
        out.y.append(y.copy())
        told = accepted(t, y, piece) if accepted else None
        if told == "again":  # the right-hand side has changed with the step
            slope = call(t, y)
            if slope is None:
                raise DAEError("start", t)
        elif told:
            out.event = -1
            return out
        wanted = min(safety * factor, 10.0)
        renew = count > 2 and rate is not None and rate > 1e-3
        if renew:
            J, current = None, False
        else:
            current = False
        if wanted < 1.2 and not renew and h <= end - t:
            wanted = min(wanted, 1.0) if wanted < 1 else 1.0
        following = min(h * wanted, max_step)
        if following != h or renew:
            factors = None
        h = following
        if t < end and t + h > end:
            h, factors = end - t, None
    return out
