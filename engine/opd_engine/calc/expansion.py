"""Isentropic flow through a nozzle and adiabatic flow in a pipe for any fluid of the property method (T491, T493-T498). SI units.

Both use the homogeneous equilibrium model: vapour and liquid move together and stay in equilibrium. Vapour comes from the equation of
state; the volume of the liquid is that of the stream table.

Nozzle: G = max over P of sqrt(2 ∫ v dP) / v along the isentrope from the stagnation point, down to the pressure behind it. This is the direct
integration that API 520 Part 1 allows beside its omega method; for a gas it is the usual critical flow and for a liquid Bernoulli's equation.

Pipe of constant bore (Fanno flow): with the mass flux G, h + G² v²/2 stays constant, and the momentum balance gives

    f L/D + K = 2/G² ∫ dP/v - 2 ln(v2/v1)          (P1 to P2)

whose right-hand side is largest where the flow chokes. J. M. Coulson, J. F. Richardson, *Chemical Engineering*, vol. 1, ch. 4.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np

from .core import Problem


@dataclass
class Point:
    T: float
    P: float
    v: float  # m³/kg
    x: float  # vapour, mole fraction
    h: float  # J/kg
    s: float  # J/(kg K)


class Medium:
    """States of one composition, per kg."""

    def __init__(self, th: Any, zs: list[float]) -> None:
        self.th, self.zs = th, zs
        self.M = sum(z * m for z, m in zip(zs, th.constants.MWs)) / 1000

    def point(self, **spec: float) -> Point:
        given = {k: v * self.M if k in ("H", "S") else v for k, v in spec.items()}
        try:
            res = self.th.flash_raw(self.zs, **given)
        except Exception as exc:  # noqa: BLE001 — the property library raises many kinds
            raise Problem("diagram_no_equilibrium") from exc
        beta = float(res.VF) if res.VF is not None else float(res.phase == "V")
        T, P = float(res.T), float(res.P)
        gas = res.gas
        if gas is None and all(T > Tc for z, Tc in zip(self.zs, self.th.constants.Tcs) if z > 1e-9):
            beta = 1.0  # far above the critical point the name of the phase says nothing
        v = 0.0
        if beta > 0:
            v += beta * float((gas or res).V())
        if beta < 1:
            liquid = res.liquid0
            volume = float("nan")
            if all(T < Tc for z, Tc in zip(liquid.zs, self.th.constants.Tcs) if z > 1e-9):
                volume = float(self.th.liquid_volume(list(liquid.zs), T, P))
            if not (math.isfinite(volume) and volume > 0):
                volume = float(liquid.V())
            v += (1 - beta) * volume
        return Point(T, P, v / self.M, beta, float(res.H()) / self.M, float(res.S()) / self.M)


    def expand(self, start: Point, P: float) -> Point:
        """The state at P with the entropy of `start`. A liquid is followed as a liquid until it boils: a flash at P and S may answer with a gas of a
        few kelvins that has the same entropy."""
        if start.x == 0 and self.th.package != "IAPWS97":  # the steam tables answer at P and S with the liquid by themselves
            try:
                boiling = self.point(P=P, VF=0.0)
            except Problem:
                boiling = None  # above the critical pressure
            if boiling is not None and start.s < boiling.s:
                from scipy.optimize import brentq

                low, high = start.T - 30.0, min(boiling.T - 1e-6, start.T + 1.0)
                try:
                    T = float(brentq(lambda t: self.point(T=t, P=P).s - start.s, low, high, xtol=1e-6))
                except ValueError:
                    T = high
                found = self.point(T=T, P=P)
                found.x = 0.0
                return found
        return self.point(P=P, S=start.s)


_X, _W = np.polynomial.legendre.leggauss(4)


@dataclass
class Throat:
    flux: float  # kg/(m² s)
    point: Point
    choked: bool
    pressures: list[float]
    fluxes: list[float]
    qualities: list[float]


def nozzle(m: Medium, start: Point, behind: float, points: int = 40) -> Throat:
    """Largest mass flux from the stagnation state `start` to the pressure `behind`."""
    if not 0 < behind < start.P:
        raise Problem("relief_back_pressure")
    from scipy.interpolate import PchipInterpolator

    low = max(behind, 0.02 * start.P)
    first = _boiling(m, start, low)
    grid = np.linspace(start.P, low, points)
    if first is not None:  # the volume has a kink where the liquid begins to boil or the vapour to condense
        n = max(4, min(points - 4, int(round(points * (start.P - first) / (start.P - low)))))
        grid = np.concatenate([np.linspace(start.P, first, n)[:-1], np.linspace(first, low, points - n + 1)])
    states = [start] + [m.expand(start, float(P)) for P in grid[1:]]
    # ∫ v dP between the points, with v cubic over ln P on either side of the kink
    cut = int(np.argmin(abs(grid - first))) if first is not None else len(grid) - 1
    v = np.array([s.v for s in states])
    work, curves = np.zeros(len(grid)), []
    for a, b in ((0, cut), (cut, len(grid) - 1)):
        if b <= a:
            continue
        order = slice(a, b + 1)
        curve = PchipInterpolator(-grid[order], v[order])
        curves.append((a, b, curve, curve.antiderivative()))
        work[a + 1:b + 1] = work[a] + curves[-1][3](-grid[a + 1:b + 1]) - curves[-1][3](-grid[a])
    flux = np.sqrt(2 * np.maximum(work, 0.0)) / v
    k = int(np.argmax(flux))
    best_P, best = float(grid[k]), float(flux[k])
    from scipy.optimize import minimize_scalar

    for a, b, curve, area in curves:
        lo, hi = max(a, k - 1), min(b, k + 1)
        if hi <= lo:
            continue
        found = minimize_scalar(lambda p: -math.sqrt(max(2 * (work[a] + area(-p) - area(-grid[a])), 0.0)) / float(curve(-p)),
                                bounds=(float(grid[hi]), float(grid[lo])), method="bounded", options={"xatol": 1e-7 * start.P})
        if -found.fun > best:
            best, best_P = float(-found.fun), float(found.x)
    choked = best_P > low * (1 + 1e-6)
    if low > behind and not choked:
        raise Problem("diagram_no_equilibrium")
    return Throat(best, m.expand(start, best_P), choked, grid.tolist(), flux.tolist(), [s.x for s in states])


def quick_gas(m: Medium, start: Point, behind: float, ratio: float) -> tuple[float, float, float]:
    """(flux, exponent n of P v^n = const down to the throat, throat pressure / P0) of a vapour from three points around the expected `ratio`,
    for calculations that need the flux many times. G = sqrt(2 (h0 - h)) / v, so v is that of the equation of state."""
    def at(r: float) -> tuple[float, float]:
        s = m.expand(start, r * start.P)
        return math.sqrt(max(2 * (start.h - s.h), 0.0)) / s.v, s.v

    lowest = behind / start.P
    ratio, step = max(ratio, lowest), 0.04
    for _ in range(12):
        ratio = min(ratio, 0.95)
        if ratio * (1 - step) <= lowest:  # the throat may be at the pressure behind it
            ratio = max(ratio, lowest / (1 - step)) if ratio > lowest * (1 + step) else ratio
            here, more = at(lowest), at(min(lowest * (1 + step), 0.999))
            if here[0] >= more[0]:
                return here[0], math.log(1 / lowest) / math.log(here[1] / start.v), lowest
            ratio = max(ratio, lowest * (1 + 1.5 * step))
        a, b, c = at(ratio * (1 - step)), at(ratio), at(ratio * (1 + step))
        bend = a[0] - 2 * b[0] + c[0]
        shift = 0.5 * (a[0] - c[0]) / bend if bend < 0 else (2.0 if c[0] > a[0] else -2.0)
        if abs(shift) <= 1.2:
            return b[0] - 0.25 * (a[0] - c[0]) * shift, math.log(1 / ratio) / math.log(b[1] / start.v), ratio * (1 + shift * step)
        ratio *= 1 + max(-3.0, min(3.0, shift)) * step
    found = nozzle(m, start, behind, 24)
    return found.flux, math.log(start.P / found.point.P) / math.log(found.point.v / start.v), found.point.P / start.P


def _boiling(m: Medium, start: Point, low: float) -> float | None:
    """Pressure on the isentrope where a second phase appears, if one does."""
    if 0 < start.x < 1:
        return None
    single = start.x
    if m.expand(start, low).x == single:
        return None
    a, b = start.P, low
    for _ in range(40):
        c = 0.5 * (a + b)
        if m.expand(start, c).x == single:
            a = c
        else:
            b = c
        if a - b < 1e-6 * start.P:
            break
    return a if start.P - a > 1e-3 * start.P else None  # it starts at its boiling or dew point


def omega_flux(P0: float, v0: float, v9: float, behind: float) -> tuple[float, float, float]:
    """(flux, omega, throat pressure) of the omega method for a two-phase or saturated inlet: v/v0 - 1 = ω (P0/P - 1) with ω from the volume
    at 90 % of the pressure (API 520 Part 1, annex C; J. C. Leung, AIChE J. 32 (1986) 1743)."""
    from scipy.optimize import brentq

    omega = 9 * (v9 / v0 - 1)
    if omega <= 0:
        raise Problem("diagram_no_equilibrium")

    def rest(r: float) -> float:
        return r * r + (omega * omega - 2 * omega) * (1 - r) ** 2 + 2 * omega * omega * (math.log(r) + 1 - r)

    critical = float(brentq(rest, 1e-6, 1 - 1e-12)) if rest(1e-6) * rest(1 - 1e-12) < 0 else 1.0
    r = max(critical, behind / P0)
    top = -2 * (omega * math.log(r) + (omega - 1) * (1 - r))
    return math.sqrt(top * P0 / v0) / (omega * (1 / r - 1) + 1), omega, r * P0


class Line:
    """Adiabatic pipe for a medium with the stagnation enthalpy `h0`. The volume v(P, h) is tabulated once over the pressures and over the
    enthalpies that the kinetic energy can take."""

    def __init__(self, m: Medium, h0: float, low: float, high: float, points: int = 28) -> None:
        from scipy.interpolate import RectBivariateSpline

        self.h0, self.low, self.high = h0, low, high
        self.p = np.geomspace(low, high, points)
        # at most sonic: about u² = P v for a gas; twice that is on the safe side
        span = 1.0 * max(m.point(P=float(P), H=h0).P * m.point(P=float(P), H=h0).v for P in (low, high))
        self.h = np.linspace(h0 - span, h0, 5)
        table = np.array([[m.point(P=float(P), H=float(h)).v * P for h in self.h] for P in self.p])
        self.pv = RectBivariateSpline(np.log(self.p), self.h, table, kx=3, ky=2)

    def volume(self, P: float, G: float) -> float:
        """v where h + G² v²/2 = h0."""
        x, v = math.log(P), 0.0
        for _ in range(60):
            new = float(self.pv(x, max(self.h0 - 0.5 * (G * v) ** 2, self.h[0]))[0, 0]) / P
            if abs(new - v) < 1e-10 * new:
                return new
            v = new if v == 0 else 0.5 * (v + new) if abs(new - v) > 0.3 * v else new
        return v

    def resistance(self, P1: float, P2: float, G: float) -> float:
        """f L/D + K that brings the flux G from P1 to P2 (P1 > P2)."""
        n = 3
        edges = np.linspace(math.log(P2), math.log(P1), n + 1)
        area = 0.0
        for a, b in zip(edges[:-1], edges[1:]):
            for x, w in zip(_X, _W):
                P = math.exp(0.5 * (a + b) + 0.5 * (b - a) * x)
                area += 0.5 * (b - a) * w * P / self.volume(P, G)
        return 2 * area / G**2 - 2 * math.log(self.volume(P2, G) / self.volume(P1, G))

    def choke(self, G: float) -> float:
        """Pressure below which the flux G cannot leave the pipe: there the resistance passes its maximum, dP/dv = -G²."""
        from scipy.optimize import brentq

        def rest(x: float) -> float:
            P, e = math.exp(x), 1e-4
            dv = (self.volume(P * (1 + e), G) - self.volume(P * (1 - e), G)) / (2 * e * P)
            return 1 + G * G * dv

        a, b = math.log(self.low) + 2e-4, math.log(self.high) - 2e-4
        if rest(a) >= 0:
            return self.low
        if rest(b) <= 0:
            raise Problem("relief_line_small")
        return math.exp(brentq(rest, a, b, xtol=1e-9))

    def inlet(self, G: float, behind: float, needed: float) -> tuple[float, float, bool]:
        """(pressure at the start, pressure at the end, choked) of a pipe with f L/D + K = `needed`."""
        from scipy.optimize import brentq

        end = self.choke(G)
        choked = end > behind
        end = max(end, behind)
        if needed <= 0:
            return end, end, choked
        if self.resistance(self.high, end, G) < needed:
            raise Problem("relief_line_small")
        return float(brentq(lambda P: self.resistance(P, end, G) - needed, end * (1 + 1e-9), self.high, xtol=1e-7 * end)), end, choked


def friction(G: float, D: float, viscosity: float, roughness: float) -> float:
    """Darcy factor of Colebrook's equation."""
    from fluids.friction import friction_factor

    return float(friction_factor(Re=G * D / viscosity, eD=roughness / D))
