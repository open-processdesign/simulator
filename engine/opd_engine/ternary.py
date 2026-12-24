"""Ternary diagrams (T152), request types of `diagrams.diagram`:

    {"type": "ternary_lle", "components": [three ids], "temperature", "pressure"?,
     "extraction"?: {"solute", "feed": {id: fraction}, "solvent": {id: fraction},
                     "solvent_ratio": mol solvent / mol feed, "raffinate_fraction": of the solute}}
    {"type": "residue_curves", "components": [three ids], "pressure", "starts"?: [[x, x, x], ...]}

Liquid–liquid: every tie line solves x'γ' = x''γ''. The curve starts at the split of a binary pair
and is followed by pseudo-arclength continuation to the plait point or to another binary edge.
A region that touches no edge (an island) is not found. Extraction stages follow Hunter and Nash
(countercurrent, equilibrium stages): balances with the constant net flow, tie lines for equilibrium.

Residue curves (Doherty and Perkins, Chem. Eng. Sci. 33 (1978) 281): dx/dξ = x − y at the boiling
point with an ideal vapour. Where the liquid splits, x is the overall liquid and y the vapour in
equilibrium with both phases. At fixed pressure these boiling tie lines form one family, followed
like the liquid–liquid ones with the temperature as a further unknown. Azeotropes and pure components are classified from the
eigenvalues there; the count is checked with the topological relation 2N₃ − 2S₃ + N₂ − S₂ + N₁ = 2.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from .adapter import Severity
from .adapters.reference import _Thermo
from .diagrams import DiagramError, _column, _issue, _number, _subset
from .models import Flowsheet

_T_SCALE = 100.0  # K; makes a temperature step comparable with a composition step
_SPLITTING = ("NRTL", "UNIQUAC", "UNIFAC", "UNIFAC_DORTMUND")
_TRACE = 1e-12
_STEP, _MIN_STEP, _NEAR_PLAIT = 0.02, 1e-6, 0.02


class _Mixture:
    """Activity coefficients and boiling points of three components."""

    def __init__(self, fs: Flowsheet, request: dict[str, Any], packages: tuple[str, ...]) -> None:
        ids = request.get("components")
        if not isinstance(ids, list) or len(ids) != 3 or not all(isinstance(c, str) for c in ids):
            raise DiagramError("ternary_components")
        if fs.thermo.package not in packages:
            raise DiagramError("ternary_method", package=fs.thermo.package)
        solutes = sorted(set(fs.thermo.henry_components) & set(ids))
        if solutes:
            raise DiagramError("ternary_henry", components=solutes)
        self.ids = ids
        self.th = _Thermo(_subset(fs, ids))
        self.model = None if fs.thermo.package == "IDEAL" else self.th.flasher.liquid.GibbsExcessModel
        self.vapor_pressures = self.th.props.VaporPressures

    def gammas(self, T: float, x: Any) -> np.ndarray:
        if self.model is None:
            return np.ones(3)
        z = np.maximum(np.asarray(x, dtype=float), _TRACE)
        return np.array(self.model.to_T_xs(T, [float(v) for v in z / z.sum()]).gammas())

    def saturation(self, T: float) -> np.ndarray:
        return np.array([vp.T_dependent_property(T) for vp in self.vapor_pressures])

    def boil(self, x: Any, P: float, guess: float) -> tuple[float, np.ndarray]:
        """Bubble temperature and K values, K_i = γ_i Psat_i / P; Newton on ln ΣKx."""
        x = np.maximum(np.asarray(x, dtype=float), 0.0)
        x = x / x.sum()

        def K(T: float) -> np.ndarray:
            return self.gammas(T, x) * self.saturation(T) / P

        T = guess
        for _ in range(50):
            f = math.log(float(K(T) @ x))
            slope = (math.log(float(K(T + 0.01) @ x)) - f) / 0.01
            step = max(-20.0, min(20.0, -f / slope))
            T += step
            if abs(step) < 1e-9 * T:
                return T, K(T)
        raise DiagramError("diagram_no_equilibrium")


# --------------------------------------------------------------------- liquid–liquid


def _binary_split(mix: _Mixture, T: float, i: int, j: int) -> tuple[float, float] | None:
    """Fractions of i in the two liquids of the pair i–j, or None."""
    from scipy.optimize import fsolve

    s = np.linspace(-16.0, 16.0, 641)  # x = 1/(1+e^-s) resolves very dilute phases

    def activities(value: float) -> np.ndarray:
        x = np.zeros(3)
        x[i], x[j] = 1 / (1 + math.exp(-value)), 1 / (1 + math.exp(value))
        return np.log(np.array([x[i], x[j]])) + np.log(mix.gammas(T, x)[[i, j]])

    x = 1 / (1 + np.exp(-s))
    g = np.array([a[0] * xi + a[1] * (1 - xi) for a, xi in ((activities(v), w) for v, w in zip(s, x))])
    hull: list[int] = []  # lower convex hull: a gap wider than one interval is a common tangent
    for k in range(len(s)):
        while len(hull) >= 2:
            a, b = hull[-2], hull[-1]
            if (g[b] - g[a]) * (x[k] - x[a]) >= (g[k] - g[a]) * (x[b] - x[a]):
                hull.pop()
            else:
                break
        hull.append(k)
    a, b = max(zip(hull, hull[1:]), key=lambda pair: x[pair[1]] - x[pair[0]])
    if b - a <= 2:
        return None
    root, _, status, _ = fsolve(lambda v: activities(v[0]) - activities(v[1]), [s[a], s[b]], full_output=True, xtol=1e-12)
    low, high = (1 / (1 + math.exp(-v)) for v in root)
    return (low, high) if status == 1 and high - low > 1e-3 else None


def _trace(mix: _Mixture, T: float, i: int, j: int, split: tuple[float, float],
           P: float | None = None) -> tuple[list[np.ndarray], list[float] | None, int | None]:
    """Tie lines [x', x''] from the edge i–j, the plait point, and the component absent at the far edge.

    At a given P the lines are those of the boiling liquid: `T` is then only the temperature of the
    first line, and each line ends with its own T / _T_SCALE.
    """
    third, size = 3 - i - j, 6 if P is None else 7

    def residual(v: np.ndarray) -> np.ndarray:
        a, b, t = v[:3], v[3:6], T if P is None else v[6] * _T_SCALE
        activity = a * mix.gammas(t, a)
        equal = [activity - b * mix.gammas(t, b), [a.sum() - 1, b.sum() - 1]]
        return np.concatenate(equal if P is None else [*equal, [activity @ mix.saturation(t) / P - 1]])

    def jacobian(v: np.ndarray) -> np.ndarray:
        columns = []
        for k in range(size):
            h = 1e-7 * max(1e-2, abs(v[k]))
            up, down = v.copy(), v.copy()
            up[k] += h
            if v[k] > h:
                down[k] -= h
            columns.append((residual(up) - residual(down)) / (up[k] - down[k]))
        return np.array(columns).T

    def tangent(v: np.ndarray, previous: np.ndarray) -> np.ndarray:
        t = np.linalg.svd(jacobian(v))[2][-1]
        return t if t @ previous > 0 else -t

    def correct(v: np.ndarray, row: np.ndarray, target: float) -> np.ndarray | None:
        """Solve the tie-line equations with row·v = target."""
        for _ in range(12):
            f = np.append(residual(v), row @ v - target)
            try:
                step = np.linalg.solve(np.vstack([jacobian(v), row]), -f)
            except np.linalg.LinAlgError:
                return None
            v = v + step
            if not np.all(np.isfinite(v)) or np.abs(step).max() > 0.5:
                return None
            if np.abs(step).max() < 1e-11:
                return v
        return None

    def gap(v: np.ndarray) -> float:
        return float(np.linalg.norm(v[:3] - v[3:6]))

    v = np.zeros(size)
    v[[i, 3 + i]], v[[j, 3 + j]] = split, (1 - split[0], 1 - split[1])
    v[6:] = T / _T_SCALE
    direction = np.zeros(size)
    direction[[third, 3 + third]] = 1.0
    points, step = [v], _STEP
    direction = tangent(v, direction)
    while len(points) < 2000:
        new = correct(v + step * direction, direction, float(direction @ v) + step)
        if new is not None:
            low = [k for k in range(3) if min(new[k], new[3 + k]) < 0]
            if low:  # crossed another edge: finish on it
                k = min(low, key=lambda c: min(new[c], new[3 + c]))
                row = np.zeros(size)
                row[k] = 1.0
                share = v[k] / (v[k] - new[k]) if v[k] != new[k] else 0.0
                last = correct(v + share * (new - v), row, 0.0)
                if last is not None and min(last) > -1e-9:
                    return points + [np.maximum(last, 0.0)], None, k
                new = None
        # Close to the plait point Newton can fall on the trivial solution x' = x''.
        if new is None or gap(new) < 0.5 * gap(v) or (new[:3] - new[3:6]) @ (v[:3] - v[3:6]) <= 0:
            step /= 2
            if step < _MIN_STEP:
                break
            continue
        direction = tangent(new, direction)
        v = new
        points.append(v)
        if gap(v) < _NEAR_PLAIT:
            break
        step = min(_STEP, 1.5 * step, 0.4 * gap(v))
    if len(points) < 3 or gap(v) > 2 * _NEAR_PLAIT:
        return points, None, None
    # The midpoint is linear in the squared tie-line length near a critical point.
    a, b = points[-2], points[-1]
    da, db = gap(a) ** 2, gap(b) ** 2
    ma, mb = (a[:3] + a[3:6]) / 2, (b[:3] + b[3:6]) / 2
    return points, [float(c) for c in mb - (ma - mb) * db / (da - db)], None


def lle(fs: Flowsheet, request: dict[str, Any]) -> dict[str, Any]:
    mix = _Mixture(fs, request, _SPLITTING)
    T = _number(request, "temperature")
    pairs = {(i, j): _binary_split(mix, T, i, j) for i, j in ((0, 1), (0, 2), (1, 2))}
    if not any(pairs.values()):
        raise DiagramError("ternary_no_split")
    issues = list(mix.th.issues)
    regions, plaits, done = [], [], set()
    for (i, j), split in pairs.items():
        if split is None or (i, j) in done:
            continue
        points, plait, absent = _trace(mix, T, i, j, split)
        if absent is not None:
            done.add(tuple(k for k in range(3) if k != absent))
        elif plait is None:
            issues.append(_issue(Severity.WARNING, "ternary_incomplete"))
        regions.append((3 - i - j, points))
        plaits.append(None if plait is None else {cid: {"value": x, "unit": "1"} for cid, x in zip(mix.ids, plait)})
    if request.get("pressure") is not None:
        P = _number(request, "pressure")
        sat = mix.saturation(T)
        if any(float(v[:3] * mix.gammas(T, v[:3]) @ sat) > P for _, points in regions for v in points):
            issues.append(_issue(Severity.WARNING, "ternary_boiling"))
    rows = [(k, v) for k, (_, points) in enumerate(regions) for v in points]
    result = {"columns": {
        "region": _column("1", [float(k + 1) for k, _ in rows]),
        **{f"x{phase + 1}_{cid}": _column("1", [float(v[3 * phase + c]) for _, v in rows])
           for phase in (0, 1) for c, cid in enumerate(mix.ids)},
    }, "plait_points": plaits, "issues": issues}
    if request.get("extraction") is not None:
        result["extraction"] = _extraction(mix.ids, regions, request["extraction"])
    return result


# ------------------------------------------------------------------ extraction stages


def _composition(ids: list[str], data: Any) -> np.ndarray:
    if not isinstance(data, dict) or set(data) - set(ids) or any(
            isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 1 for v in data.values()):
        raise DiagramError("extraction_input")
    x = np.array([float(data.get(c, 0.0)) for c in ids])
    if abs(x.sum() - 1) > 1e-6:
        raise DiagramError("extraction_input")
    return x


def _extraction(ids: list[str], regions: list[tuple[int, list[np.ndarray]]], data: Any) -> dict[str, Any]:
    from scipy.interpolate import PchipInterpolator
    from scipy.optimize import brentq

    if not isinstance(data, dict) or data.get("solute") not in ids:
        raise DiagramError("extraction_input")
    c = ids.index(data["solute"])
    feed, solvent = (_composition(ids, data.get(k)) for k in ("feed", "solvent"))
    ratio, goal = _number(data, "solvent_ratio"), _number(data, "raffinate_fraction")
    points = next((p for third, p in regions if third == c), None)
    if points is None or len(points) < 4:
        raise DiagramError("extraction_region")
    carrier = max((k for k in range(3) if k != c), key=lambda k: feed[k])
    curve = np.array(points)
    if curve[0, carrier] < curve[0, 3 + carrier]:
        curve = np.hstack([curve[:, 3:], curve[:, :3]])
    spline, end = PchipInterpolator(np.arange(len(curve)), curve), len(curve) - 1.0
    raffinate, extract = (lambda t: spline(t)[:3]), (lambda t: spline(t)[3:])
    grid = np.linspace(0, end, 4 * len(curve))

    def roots(f: Any, top: float = end) -> list[float]:
        ts = [t for t in grid if t < top] + [top]
        fs_ = [f(t) for t in ts]
        return [float(brentq(f, a, b, xtol=1e-13)) for a, b, fa, fb in zip(ts, ts[1:], fs_, fs_[1:]) if fa * fb <= 0 and fa != fb]

    if feed[c] <= goal:
        raise DiagramError("extraction_input")
    if solvent[c] >= goal and solvent[c] > 0 and roots(lambda t: raffinate(t)[c] - goal) and \
            extract(roots(lambda t: raffinate(t)[c] - goal)[0])[c] <= solvent[c]:
        raise DiagramError("extraction_pinch")
    mixture = feed + ratio * solvent

    def inside(t: float) -> bool:
        amounts = np.linalg.lstsq(np.column_stack([raffinate(t), extract(t)]), mixture, rcond=None)[0]
        return bool(min(amounts) > 0)

    if not any(inside(t) for t in roots(lambda t: np.linalg.det([raffinate(t), extract(t), mixture]))):
        raise DiagramError("extraction_one_phase")
    last = roots(lambda t: raffinate(t)[c] - goal)
    if not last:
        raise DiagramError("extraction_pinch")
    x_last = raffinate(last[0])

    def balance(t: float, known: np.ndarray, total: np.ndarray, sign: float) -> tuple[float, float] | None:
        """Amounts with a·extract(t) + sign·b·known = total, if both are positive."""
        a, b = np.linalg.lstsq(np.column_stack([extract(t), sign * known]), total, rcond=None)[0]
        return (float(a), float(b)) if a > 0 and b > 0 else None

    # Overall balance: feed + solvent = extract 1 + final raffinate.
    first = [(t, balance(t, x_last, mixture, 1.0)) for t in roots(lambda t: np.linalg.det([extract(t), x_last, mixture]))]
    first = [(t, amounts) for t, amounts in first if amounts]
    if not first:
        raise DiagramError("extraction_pinch")
    t, (E1, final) = first[0]
    net = E1 * extract(t) - feed  # extract minus raffinate between any two stages
    rows, previous, amount = [], float(feed[c]), E1
    while True:
        x = raffinate(t)
        # Raffinate n and extract n+1 differ by the constant net flow.
        passing = [(s, balance(s, x, net, -1.0)) for s in roots(lambda s: np.linalg.det([extract(s), x, net]), t)]
        passing = [(s, amounts) for s, amounts in passing if amounts]
        done = float(x[c]) <= goal * (1 + 1e-9)
        rows.append((x, extract(t), None if not passing else passing[-1][1][1], amount))
        if done:
            break
        if not passing or passing[-1][0] > t - 1e-7 or len(rows) >= 100:
            raise DiagramError("extraction_pinch")
        previous = float(x[c])
        t, amount = passing[-1][0], passing[-1][1][0]
    n = len(rows)
    fraction = min(1.0, (previous - goal) / (previous - float(rows[-1][0][c])))
    return {
        "stages": {"value": n - 1 + fraction, "unit": "1"}, "whole_stages": n,
        "raffinate": {"value": final, "unit": "mol/mol feed"}, "extract": {"value": E1, "unit": "mol/mol feed"},
        "recovery": {"value": 1 - final * goal / float(feed[c]), "unit": "1"},
        "columns": {
            "stage": _column("1", [float(k + 1) for k in range(n)]),
            **{f"raffinate_{cid}": _column("1", [float(r[0][k]) for r in rows]) for k, cid in enumerate(ids)},
            **{f"extract_{cid}": _column("1", [float(r[1][k]) for r in rows]) for k, cid in enumerate(ids)},
        },
    }


# --------------------------------------------------------------------- residue curves


class _BoilingRegion:
    """The overall compositions that boil as two liquids, as a smooth family of tie lines."""

    def __init__(self, mix: _Mixture, P: float, i: int, j: int, middle: float) -> None:
        from scipy.interpolate import CubicSpline

        self.points: list[np.ndarray] = []
        self.complete, self.absent = True, None
        T = middle
        for _ in range(50):
            split = _binary_split(mix, T, i, j)
            if split is None:
                return
            x = np.zeros(3)
            x[i], x[j] = split[0], 1 - split[0]
            new, _ = mix.boil(x, P, T)
            if abs(new - T) < 1e-9 * T:
                break
            T = new
        self.points, plait, self.absent = _trace(mix, new, i, j, split, P)
        self.complete = (plait is not None or self.absent is not None) and len(self.points) > 3
        v = np.array(self.points)
        if len(v) < 4:
            self.points = []
            return
        vapor = np.array([p[:3] * mix.gammas(p[6] * _T_SCALE, p[:3]) * mix.saturation(p[6] * _T_SCALE) / P for p in v])
        self.length = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(v, axis=0), axis=1))])
        self.knots = v
        self.edges = [(3 - i - j, 0.0)] + ([(self.absent, self.length[-1])] if self.absent is not None else [])
        self.line = CubicSpline(self.length, np.hstack([v, vapor]))  # x', x'', T, y

    def _offset(self, x: np.ndarray, v: np.ndarray) -> np.ndarray:
        """Signed distance measure of x from the tie line(s) v; zero on the line."""
        a, d = v[..., :2], v[..., 3:5] - v[..., :2]
        return d[..., 0] * (x[..., 1] - a[..., 1]) - d[..., 1] * (x[..., 0] - a[..., 0])

    def boil(self, x: np.ndarray) -> tuple[float, np.ndarray] | None:
        """Temperature and vapour if x lies on one of the tie lines."""
        from scipy.optimize import brentq

        if not self.points:
            return None
        side = self._offset(x, self.knots)
        # A binary mixture lies on the line along its edge, whatever the rounding errors say.
        candidates = [s for absent, s in self.edges if x[absent] < 1e-12]
        for k in np.nonzero(side[:-1] * side[1:] <= 0)[0]:
            f = lambda s: float(self._offset(x, self.line(s)))
            low, high = self.length[k], self.length[k + 1]
            candidates.append(brentq(f, low, high, xtol=1e-12) if f(low) * f(high) < 0 else low if abs(side[k]) < abs(side[k + 1]) else high)
        for s in candidates:
            v = self.line(s)
            d = v[3:6] - v[:3]
            if 0 <= (x - v[:3]) @ d / (d @ d) <= 1:
                return float(v[6] * _T_SCALE), v[7:]
        return None

    def azeotropes(self) -> list[np.ndarray]:
        """Vapour compositions that lie on their own tie line, strictly between the two liquids."""
        def between(s: float) -> np.ndarray | None:
            v = self.line(s)
            d = v[3:6] - v[:3]
            return v[7:] / v[7:].sum() if 0 < (v[7:] - v[:3]) @ d / (d @ d) < 1 else None

        def offset(s: float) -> float:
            v = self.line(s)
            return float(self._offset(v[7:], v))

        # On an edge of the triangle every composition is in line; inside, look for a change of side.
        inside = _sign_changes(offset, np.linspace(self.length[1] * 1e-3, self.length[-1] * (1 - 1e-6), 200))
        return [np.where(y > 1e-9, y, 0.0) for y in map(between, [*(s for _, s in self.edges), *inside]) if y is not None]


def residue_curves(fs: Flowsheet, request: dict[str, Any]) -> dict[str, Any]:
    from scipy.integrate import solve_ivp

    mix = _Mixture(fs, request, ("IDEAL", "WILSON", "REGULAR", "FLORY", *_SPLITTING))
    P = _number(request, "pressure")
    ids = mix.ids
    starts = request.get("starts")
    if starts is None:
        starts = [[i / 6, j / 6, (6 - i - j) / 6] for i in range(1, 5) for j in range(1, 6 - i)]
    if not isinstance(starts, list) or len(starts) > 50 or not all(
            isinstance(s, list) and len(s) == 3 and all(isinstance(v, (int, float)) and not isinstance(v, bool)
                                                        and 0 <= v <= 1 for v in s)
            and abs(sum(s) - 1) < 1e-6 for s in starts):
        raise DiagramError("ternary_starts")
    pure = []
    for k, vp in enumerate(mix.vapor_pressures):
        T = vp.solve_property(P)
        if T is None or T >= mix.th.constants.Tcs[k]:
            raise DiagramError("diagram_no_equilibrium")
        pure.append(float(T))
    middle = sum(pure) / 3
    issues = list(mix.th.issues)

    def boil(x: Any) -> tuple[float, np.ndarray]:
        return mix.boil(x, P, middle)

    regions: list[_BoilingRegion] = []
    for i, j in ((0, 1), (0, 2), (1, 2)) if fs.thermo.package in _SPLITTING else ():
        if any(region.absent == 3 - i - j for region in regions):
            continue  # already reached from another edge
        region = _BoilingRegion(mix, P, i, j, middle)
        if region.points:
            regions.append(region)
        if not region.complete:
            issues.append(_issue(Severity.WARNING, "ternary_incomplete"))

    def equilibrium(x: np.ndarray) -> tuple[float, np.ndarray]:
        """Boiling point and vapour of the overall liquid x, with one or two liquid phases."""
        for region in regions:
            found = region.boil(x)
            if found is not None:
                return found
        T, K = boil(x)
        return T, K * x

    def drift(x: np.ndarray) -> np.ndarray:
        x = np.maximum(x, 0.0)
        total = x.sum()  # kept constant by this form, so that rounding errors do not grow
        return x - total * equilibrium(x / total)[1]

    def stable(x: np.ndarray) -> bool:
        return all(region.boil(x) is None for region in regions)

    # Singular points: pure components, binary azeotropes, ternary azeotropes.
    points: list[dict[str, Any]] = []

    def add(x: np.ndarray, T: float, eigenvalues: list[float], liquids: int = 1) -> None:
        present = [k for k in range(3) if x[k] > 0]
        kind = ("stable_node" if max(eigenvalues) < 0 else "unstable_node" if min(eigenvalues) > 0 else "saddle")
        points.append({"x": x, "T": T, "size": len(present), "kind": kind, "eigenvalues": eigenvalues, "liquids": liquids})

    for k in range(3):
        x = np.eye(3)[k]
        K = boil(x)[1]
        add(x, pure[k], [float(1 - K[o]) for o in range(3) if o != k])
    for i, j in ((0, 1), (0, 2), (1, 2)):
        def edge(w: float) -> np.ndarray:
            x = np.zeros(3)
            x[i], x[j] = w, 1 - w
            return x

        def difference(w: float) -> float:
            K = boil(edge(w))[1]
            return math.log(K[i] / K[j])

        for w in _sign_changes(difference, np.linspace(1e-6, 1 - 1e-6, 101)):
            if not stable(edge(w)):
                continue  # one liquid of this composition is not stable
            x, h = edge(w), 1e-5
            T, K = boil(x)
            along = (drift(edge(w + h))[i] - drift(edge(w - h))[i]) / (2 * h)
            add(x, T, [float(along), float(1 - K[3 - i - j])])

    basis = np.array([[1.0, 0.0, -1.0], [0.0, 1.0, -1.0]])

    def jacobian(x: np.ndarray, h: float = 1e-5) -> np.ndarray:
        return np.array([(drift(x + h * b) - drift(x - h * b))[:2] / (2 * h) for b in basis]).T

    for x in filter(stable, _ternary_azeotropes(boil)):
        add(x, boil(x)[0], sorted(float(v.real) for v in np.linalg.eigvals(jacobian(x))))
    for region in regions:
        for x in region.azeotropes():
            T = equilibrium(x)[0]
            if x.min() > 0:
                add(x, T, sorted(float(v.real) for v in np.linalg.eigvals(jacobian(x))), 2)
            else:  # the vapour does not change along the edge, so that eigenvalue is 1
                h, third = 1e-5, np.eye(3)[int(np.argmin(x))]
                add(x, T, [1.0, float(drift(x * (1 - h) + h * third) @ third) / h], 2)
    count = lambda size, kinds: sum(p["size"] == size and (p["kind"] != "saddle") == (kinds == "node") for p in points)
    consistent = 2 * (count(3, "node") - count(3, "saddle")) + count(2, "node") - count(2, "saddle") + count(1, "node") == 2
    if not consistent:
        issues.append(_issue(Severity.WARNING, "ternary_topology"))

    def follow(x0: np.ndarray, sign: float) -> list[np.ndarray]:
        def arrived(_: float, x: np.ndarray) -> float:
            return float(np.abs(drift(x)).max()) - 1e-4

        arrived.terminal = True  # type: ignore[attr-defined]
        arrived.direction = -1  # type: ignore[attr-defined]
        sol = solve_ivp(lambda _, x: sign * drift(x), (0.0, 60.0), x0, method="RK45", rtol=1e-6, atol=1e-8,
                        max_step=0.5, events=arrived)
        if not sol.success:
            raise DiagramError("diagram_no_equilibrium")
        return [np.maximum(x, 0.0) / np.maximum(x, 0.0).sum() for x in sol.y.T]

    curves = []

    def emit(kind: str, path: list[np.ndarray]) -> None:
        curves.append({"kind": kind, "columns": {
            **{f"x_{cid}": _column("1", [float(x[k]) for x in path]) for k, cid in enumerate(ids)},
            "temperature": _column("K", [equilibrium(x)[0] for x in path])}})

    for start in starts:
        x0 = np.array(start, dtype=float)
        emit("curve", follow(x0, -1.0)[::-1] + follow(x0, 1.0)[1:])
    # Boundaries between distillation regions are the curves that enter or leave a saddle azeotrope.
    for p in points:
        if p["kind"] != "saddle" or p["size"] == 1:
            continue
        if p["size"] == 2:
            absent = int(np.argmin(p["x"]))
            x0 = p["x"] * (1 - 1e-3) + 1e-3 * np.eye(3)[absent]
            directions = [(x0, 1.0 if p["eigenvalues"][1] > 0 else -1.0)]
        else:
            values, vectors = np.linalg.eig(jacobian(p["x"]))
            directions = [(p["x"] + s * 1e-3 * (vectors[:, k].real @ basis), 1.0 if values[k].real > 0 else -1.0)
                          for k in range(2) for s in (1, -1)]
        for x0, sign in directions:
            path = [p["x"], *follow(x0, sign)]
            emit("boundary", path if sign > 0 else path[::-1])
    return {"columns": {}, "curves": curves, "singular_points": [
        {"composition": {cid: {"value": float(v), "unit": "1"} for cid, v in zip(ids, p["x"])},
         "temperature": {"value": p["T"], "unit": "K"}, "type": p["kind"], "azeotrope": p["size"] > 1,
         "liquid_phases": p["liquids"]} for p in points],
        "boiling_tie_lines": [{
            **{f"x{phase + 1}_{cid}": _column("1", [float(v[3 * phase + c]) for v in region.points]) for phase in (0, 1) for c, cid in enumerate(ids)},
            "temperature": _column("K", [float(v[6] * _T_SCALE) for v in region.points])} for region in regions],
        "consistent": consistent, "issues": issues}


def _sign_changes(f: Any, grid: Any) -> list[float]:
    from scipy.optimize import brentq

    values = [f(float(w)) for w in grid]
    return [float(brentq(f, float(a), float(b), xtol=1e-12))
            for a, b, fa, fb in zip(grid, grid[1:], values, values[1:]) if fa * fb < 0]


def _ternary_azeotropes(boil: Any) -> list[np.ndarray]:
    """Interior compositions with K₁ = K₂ = K₃, from Newton starts across the triangle."""
    from scipy.optimize import fsolve

    def composition(u: Any) -> np.ndarray:
        e = np.exp(np.clip([u[0], u[1], 0.0], -30, 30))
        return e / e.sum()

    def equations(u: Any) -> list[float]:
        K = np.log(boil(composition(u))[1])
        return [float(K[0] - K[2]), float(K[1] - K[2])]

    found: list[np.ndarray] = []
    for i in range(1, 6):
        for j in range(1, 7 - i):
            x = np.array([i, j, 7 - i - j]) / 7
            u, _, status, _ = fsolve(equations, [math.log(x[0] / x[2]), math.log(x[1] / x[2])], full_output=True, xtol=1e-11)
            x = composition(u)
            if status == 1 and x.min() > 1e-5 and max(map(abs, equations(u))) < 1e-8 and not any(
                    np.abs(x - y).max() < 1e-5 for y in found):
                found.append(x)
    return found
