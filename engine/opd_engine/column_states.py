"""All steady states of a stage column that hang together on one curve (T1230).

A column with fixed specifications can have several steady states. Known cases are azeotropic mixtures at a given reflux and
distillate (Bekiaris et al., Ind. Eng. Chem. Res. 32 (1993) 2023), given heat instead of product rates (Jacobsen and Skogestad,
AIChE J. 37 (1991) 499) and reactive columns. If one specification is changed step by step, the profile runs
along a curve that turns back where two states meet. The curve is followed through these turns by pseudo-arclength continuation
(Keller, 1977): the specification becomes an unknown and the length of the step is given instead. Every
time the curve passes the wanted value there is a steady state. States on a curve of their own, which this one
does not touch, are not found.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .stage_column import _H, _Stages

PARAMETERS = ("top_rate", "bottom_rate", "reboiler_duty", "boilup_ratio", "reflux_mass_rate", "reflux_ratio")  # which specification moves, the first one given


class _Curve:
    def __init__(self, column: _Stages, name: str, X: Any) -> None:
        self.column, self.name, self.target = column, name, column.specs.given[name]
        self.free = [j * column.width + column.c for j in range(column.N) if not column.first <= j < column.last]
        if column.total:
            self.free[0] = column.N * column.width
        self.row = self.free[list(column.specs.given).index(name)]
        # Length of the curve: composition of every phase, its temperature (30 K count as much as a pure component), and the specification.
        N, m, c = column.N, column.width, column.c
        rows, weight = X[:N * m].reshape(N, m), np.full((N, m), 1 / 30.0)
        weight[:, :c] = 1 / rows[:, :c].sum(axis=1, keepdims=True)
        weight[:, column.l0:column.l0 + c] = 1 / rows[:, column.l0:column.l0 + c].sum(axis=1, keepdims=True)
        self.weight = np.concatenate([weight.ravel(), np.ones(len(X) - N * m + 1)])

    def equations(self, Y: Any, jacobian: bool = True) -> tuple[Any, Any, Any]:
        """Residuals of the column at the specification Y[-1] (as a share of the wanted one), and the derivatives by all unknowns."""
        column, share = self.column, Y[-1]
        column.specs.given = {**column.specs.given, self.name: share * self.target}
        r, scale, J = column.equations(Y[:-1], jacobian)
        if J is None:
            return r, scale, None
        value, m, c = share * self.target, column.width, column.c
        rows = Y[:column.N * m].reshape(column.N, m)
        slope = {"reboiler_duty": -1 / (column.F * _H), "bottom_rate": -1 / column.F, "top_rate": -1 / column.F,
                 "reflux_mass_rate": -1 / column.F / (column.mass.mean() if column.mass is not None else 1.0), "boilup_ratio": -rows[-1, column.l0:column.l0 + c].sum(),
                 "reflux_ratio": 1 / value**2 if column.total else -rows[0, :c].sum()}[self.name]
        border = np.zeros((len(r), 1))
        border[self.row] = slope * self.target
        return r, scale, np.hstack([J, border])

    def solve(self, J: Any, last: Any, right: Any) -> Any:
        A = np.vstack([J, last])
        size = 1 / np.maximum(np.abs(A).max(axis=1), 1e-300)
        return np.linalg.solve(A * size[:, None], right * size)

    def tangent(self, J: Any, before: Any) -> Any:
        right = np.zeros(len(before))
        right[-1] = 1.0
        t = self.solve(J, before * self.weight**2, right)
        return t / np.linalg.norm(t * self.weight)

    def correct(self, start: Any, row: Any, limit: int = 8, tolerance: float = 1e-7) -> tuple[Any, int, Any]:
        """Newton's method in the plane through `start` across `row`: the point, the steps it took and the derivatives there."""
        Y, before = start.copy(), np.inf
        cold = self.column.kinds(len(Y) - 1)[1]
        for turn in range(limit):
            r, scale, J = self.equations(Y)
            error = float(np.abs(r / scale).max())
            if error < tolerance:
                return Y, turn, J
            if turn > 2 and error > 0.5 * before:
                break
            before = error
            step = self.solve(J, row, np.append(-r, -row @ (Y - start)))
            new = Y + step
            low = np.append(~cold, True) & (new < 0.05 * Y)
            new[low] = Y[low] * np.exp(np.maximum(step[low] / np.maximum(Y[low], 1e-300), -5.0))
            Y = new
        raise ArithmeticError("no point on the curve")


def follow(column: _Stages, X: Any, reach: tuple[float, float] = (0.5, 1.5), limit: int = 400, name: str = "", at: float = 1.0) -> tuple[list[Any], list[Any]]:
    """Steady states on the curve through X at the wanted specification, and the points of the curve (share of the specification, X).

    `reach`: the shares of the wanted value between which the curve is followed, in both directions from X. If X belongs to another
    share `at` of the specification `name`, the curve is followed only until it comes to the wanted value for the first time."""
    given = dict(column.specs.given)
    name = name or next(n for n in PARAMETERS if n in given)
    curve = _Curve(column, name, X)
    arriving = at != 1.0
    found, points = [] if arriving else [X], [(at, X)]
    begin = np.append(X, at)
    signless = np.append(~column.kinds(len(X))[1], True)
    unit = np.zeros(len(begin))
    unit[-1] = 1.0
    try:
        for way in (1.0, -1.0) if at <= 1 else (-1.0, 1.0):
            Y, t, h, path = begin, curve.tangent(curve.equations(begin)[2], way * unit), 0.05, []
            for _ in range(limit):
                try:
                    ahead = Y + h * t
                    ahead[signless] = np.maximum(ahead[signless], 0.05 * Y[signless])
                    new, turns, J = curve.correct(ahead, t * curve.weight**2)
                    after = curve.tangent(J, t)
                    if (after * t) @ curve.weight**2 < 0.8:  # too sharp a bend: another branch may be near
                        raise ArithmeticError("bend")
                    if Y[-1] != 1 and (Y[-1] - 1) * (new[-1] - 1) <= 0:
                        middle = Y + (1 - Y[-1]) / (new[-1] - Y[-1]) * (new - Y)
                        middle[-1] = 1.0
                        found.append(curve.correct(middle, unit, 30, 1e-9)[0][:-1])
                except Exception:  # noqa: BLE001 - the property package fails outside its range; a crossing is met more closely with shorter steps
                    h /= 2
                    if h < 1e-6:
                        break
                    continue
                if arriving and found:
                    return found, points
                Y, t = new, after
                path.append((float(Y[-1]), Y[:-1]))
                h = min(h * (1.6 if turns <= 3 else 1.0 if turns <= 5 else 0.6), 3.0)
                if not reach[0] < Y[-1] < reach[1]:
                    break
            points = points + path if way > 0 else path[::-1] + points
    finally:
        column.specs.given = given
    return found, points


def steady_states(column: _Stages, X: Any) -> list[Any]:
    """Every steady state that `follow` finds from X, solved to the end, from the lowest mean temperature of the stages to the highest."""
    is_T = column.kinds(len(X))[0]
    states = [X]
    for candidate in follow(column, X)[0][1:]:
        try:
            Z = column.newton(np.maximum(candidate, 1e-60))[0]
        except Exception:  # noqa: BLE001 - not a solution after all
            continue
        if all(np.abs(Z - other)[is_T].max() > 1e-3 or np.abs(Z - other)[~is_T].max() > 1e-5 * max(1.0, float(other[~is_T].max())) for other in states):
            states.append(Z)
    return sorted(states, key=lambda Z: float(Z[is_T].mean()))
