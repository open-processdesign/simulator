"""Distillation column over time: liquid holdup and an energy balance on every stage (T477), reboiler (T479), condenser and pressure (T480).

Rows from the top: reflux drum, stages 1..N, sump with reboiler. Every stage is at its bubble point, so with the liquid enthalpy h(x, P)

    dn_j/dt = Σ in - Σ out,      Σ_in F_k [h_k - h_j - ∇h_j·(z_k - x_j)] - V_j [H_j - h_j - ∇h_j·(y_j - x_j)] + Q_j = M_j (∂h_j/∂P) dP/dt

which is linear in the vapour flows. The liquid leaves a stage over a weir (Francis: q = 1.84 L_w h^1.5) or with a hydraulic time constant,
L = L0 + (M - M0)/τ. The vapour holdup is one volume at the top; with `condenser_UA` the condenser takes UA (T_drum - T_coolant) and the pressure
follows from (V_vap/RT) dP/dt = V_1 - condensed, otherwise the pressure is fixed. The condenser is total. The pressure profile keeps its steps.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from .fluid import G, Fluid, Shape, running
from .units import R, Flow, Source, Unit, View


class Saturation:
    """T, y, h, H and ∇h of a boiling liquid; three pressures with a parabola in ln P between them, or one."""

    def __init__(self, th: Any, P: float, spread: float) -> None:
        from ..calc.boiling import Boiling

        active = list(range(len(th.ids)))
        self.Ps = [P * (1 - spread), P, P * (1 + spread)] if spread else [P]
        self.tables = [Boiling(th, p, active) for p in self.Ps]
        self.error = (max(b.error[0] for b in self.tables), max(b.error[1] for b in self.tables))

    def __call__(self, x: np.ndarray, P: np.ndarray, guesses: list[Any]) -> tuple[np.ndarray, ...]:
        """(T, y, h, H, ∇h, ∂h/∂P) for the rows of x."""
        found = [b(x, g) for b, g in zip(self.tables, guesses)]
        for k, r in enumerate(found):
            guesses[k] = r[0]
        if len(found) == 1:
            return (*found[0], np.zeros(len(x)))
        s = np.log(P)
        a, b, c = np.log(self.Ps)
        w = np.array([(s - b) * (s - c) / ((a - b) * (a - c)), (s - a) * (s - c) / ((b - a) * (b - c)), (s - a) * (s - b) / ((c - a) * (c - b))])
        slope = np.array([(2 * s - b - c) / ((a - b) * (a - c)), (2 * s - a - c) / ((b - a) * (b - c)), (2 * s - a - b) / ((c - a) * (c - b))]) / P

        def mix(k: int, weights: np.ndarray = w) -> np.ndarray:
            parts = [r[k] for r in found]
            return sum(q[:, None] * p if p.ndim == 2 else q * p for q, p in zip(weights, parts))

        y = np.exp(sum(q[:, None] * np.log(np.maximum(r[1], 1e-300)) for q, r in zip(w, found)))
        return mix(0), y / y.sum(axis=1, keepdims=True), mix(2), mix(3), mix(4), mix(2, slope)


class ColumnUnit(Unit):
    """`stages` between drum and sump. `feeds` maps an inlet to its stage (1 = top stage). `hydraulics`: {"tau", "holdup"} (s, mol) or
    {"area", "weir_length", "weir_height"} (m², m, m). Unknowns: n of every row | P, moles and enthalpy of the vapour space if the pressure moves |
    wall of the reboiler."""

    def __init__(self, fluid: Fluid, stages: int, P: float, feeds: dict[str, int], duty: float, reflux: float, hydraulics: dict[str, float], drum: Shape, sump: Shape, step: float = 0.0,
                 condenser_UA: float = 0.0, coolant: float = 298.15, vapour_volume: float = 0.0, reboiler_UA: float = 0.0, wall: float = 0.0, saturation: Any = None) -> None:
        self.f, self.N, self.P0, self.feeds, self.duty, self.reflux, self.u, self.drum, self.sump, self.step = fluid, stages, P, feeds, duty, reflux, hydraulics, drum, sump, step
        self.inlets = tuple(feeds)
        self.UA, self.coolant, self.space, self.heater, self.wall = condenser_UA, coolant, vapour_volume, reboiler_UA, wall
        self.moving = condenser_UA > 0
        if self.moving and vapour_volume <= 0:
            raise ValueError("vapour_volume")
        self.sat = saturation or Saturation(fluid.th, P + 0.5 * step * stages, 0.25 if self.moving else 0.0 if not step else min(max(0.6 * step * stages / P, 0.02), 0.5))
        self.guesses: list[Any] = [None] * 3
        nc = fluid.nc
        self.rows = stages + 2
        self.size = self.rows * nc + (2 + nc) * self.moving + int(wall > 0)
        self.mass = np.ones(self.size)
        self.volumes = np.array([fluid.liquid(self._T0(), P, np.eye(nc)[i]).v for i in range(nc)])  # ideal mixing of volumes for levels and weirs

    def _T0(self) -> float:
        x = np.full((1, self.f.nc), 1 / self.f.nc)
        return float(self.sat(x, np.array([self.P0]), [None] * 3)[0][0])

    def inputs(self) -> dict[str, float]:
        return {"duty": self.duty, "reflux": self.reflux} | ({"coolant_temperature": self.coolant} if self.moving else {})

    # ---- hydraulics
    def liquid(self, M: np.ndarray, v: np.ndarray) -> np.ndarray:
        u = self.u
        if "tau" in u:
            return np.maximum(self.L0 + (M - u["holdup"]) / u["tau"], 0.0)
        return 1.84 * u["weir_length"] * np.maximum(M * v / u["area"] - u["weir_height"], 0.0) ** 1.5 / v

    def held(self, L: np.ndarray, v: np.ndarray) -> np.ndarray:
        """Moles on a stage that passes L."""
        u = self.u
        if "tau" in u:
            return np.full(len(L), u["holdup"])
        return u["area"] / v * (u["weir_height"] + (np.maximum(L, 0) * v / (1.84 * u["weir_length"])) ** (2 / 3))

    def start(self, x: np.ndarray, L: np.ndarray, drum_level: float = 0.5, sump_level: float = 0.5, wall: float | None = None) -> np.ndarray:
        """From liquid profiles (rows drum..sump) and the liquid leaving stages 1..N."""
        x = np.asarray(x, dtype=float)
        x = np.maximum(x, 0.0) / np.maximum(x, 0.0).sum(axis=1, keepdims=True)
        self.L0 = np.asarray(L, dtype=float)
        v = x @ self.volumes
        M = np.empty(self.rows)
        M[0], M[-1] = drum_level * self.drum.volume / v[0], sump_level * self.sump.volume / v[-1]
        M[1:-1] = self.held(self.L0, v[1:-1])
        self.M0 = M.copy()
        self.E = float(M.sum()) * R * 400
        nc = self.f.nc
        inside = self.P0 * self.space / (R * 400.0)
        tail = ([self.P0, *(inside * x[0]), 0.0] if self.moving else []) + ([wall if wall is not None else 400.0] if self.wall else [])
        y = np.concatenate([(M[:, None] * x).ravel(), tail])
        self.typical = np.concatenate([np.repeat(M, nc), [self.P0, *[inside] * nc, 1e6 * inside] if self.moving else [], [300.0] * int(self.wall > 0)])
        if self.wall and wall is None:
            y[-1] = self.view(y).values["bottom_temperature"] + self.duty / self.heater
        return y

    def view(self, y: np.ndarray) -> View:
        nc, N = self.f.nc, self.N
        n = np.maximum(y[:self.rows * nc].reshape(self.rows, nc), 0.0)
        M = n.sum(axis=1)
        if not np.all(M > 0):
            raise ValueError("state")
        x = n / M[:, None]
        P = float(y[self.rows * nc]) if self.moving else self.P0
        if not self.sat.Ps[0] * 0.8 < P < self.sat.Ps[-1] * 1.25 and self.moving:
            raise ValueError("pressure")
        Ps = P + self.step * np.concatenate([[0.0], np.arange(N), [float(N)]])
        T, w, h, H, g, hP = self.sat(x, Ps, self.guesses)
        Hf = self.f.Hf
        h, H, g = h + x @ Hf, H + w @ Hf, g + Hf
        v = x @ self.volumes
        L = np.concatenate([[0.0], self.liquid(M[1:-1], v[1:-1])])
        levels = self.drum.level(M[0] * v[0]), self.sump.level(M[-1] * v[-1])
        values = {"temperature": float(T[1]), "pressure": P, "top_temperature": float(T[1]), "bottom_temperature": float(T[-1]), "level": levels[1], "drum_level": levels[0],
                  "filled": M[-1] * v[-1] / self.sump.volume, "drum_filled": M[0] * v[0] / self.drum.volume}
        values |= {f"stage_{j}": float(T[j]) for j in range(1, N + 1)}
        out = {}
        for port, j, level in (("distillate", 0, levels[0]), ("bottoms", N + 1, levels[1])):
            out[port] = Source(x[j], float(h[j]), float(v[j]), float(T[j]), float(Ps[j]) + G * self.f.molar_mass(x[j]) / float(v[j]) * level, False, float(M[j]))
        return View(values, out, (M, x, T, w, h, H, g, hP, L, Ps))

    def vapour(self, view: View, came: dict[str, Flow], reflux: float, duty: float, coolant: float) -> tuple[np.ndarray, float, float]:
        """(vapour leaving stages 1..N and the sump, dP/dt, heat taken by the condenser)."""
        M, x, T, w, h, H, g, hP, L, Ps = view.parts
        N = self.N
        L = L.copy()
        L[0] = reflux
        size = N + 1 + int(self.moving)
        A, b = np.zeros((size, size)), np.zeros(size)
        for j in range(1, N + 2):
            row = j - 1
            b[row] = -L[j - 1] * (h[j - 1] - h[j] - g[j] @ (x[j - 1] - x[j]))
            A[row, row] = -(H[j] - h[j] - g[j] @ (w[j] - x[j]))
            if j <= N:
                A[row, row + 1] = H[j + 1] - h[j] - g[j] @ (w[j + 1] - x[j])
            else:
                b[row] -= duty
            if self.moving:
                A[row, -1] = -M[j] * hP[j]
        for port, j in self.feeds.items():
            F = came[port]
            b[j - 1] -= F.H - F.n.sum() * h[j] - g[j] @ (F.n - F.n.sum() * x[j])
        cooled = 0.0
        latent = H[1] - h[0] - g[0] @ (w[1] - x[0])  # taken from a mole of overhead vapour that joins the drum
        if self.moving:
            cooled = self.UA * (float(T[0]) - coolant)
            # drum: V_1c latent - Q = M_0 h_P Ṗ;  vapour space: (V/RT) Ṗ = V_1 - V_1c
            k = self.space / (R * float(T[1]))
            A[-1, 0], A[-1, -1], b[-1] = 1.0, -(k + M[0] * hP[0] / latent), cooled / latent
        flow = np.linalg.solve(A, b)
        V, slope = flow[:N + 1], float(flow[-1]) if self.moving else 0.0
        return V, slope, cooled if self.moving else float(V[0] * latent)

    def boilup(self, y: np.ndarray, view: View, given: dict[str, float]) -> tuple[float, float]:
        """(heat to the sump, heat from the utility)."""
        duty = given.get("duty", self.duty)
        if not self.wall:
            return duty, duty
        return self.heater * (float(y[-1]) - float(view.parts[2][-1])), duty

    def rest(self, y: np.ndarray, view: View, came: dict[str, Flow], left: dict[str, float], given: dict[str, float]) -> np.ndarray:
        nc, N = self.f.nc, self.N
        M, x, T, w, h, H, g, hP, L, Ps = view.parts
        reflux = given.get("reflux", self.reflux)
        reflux *= running(float(M[0]), 1e-3 * self.M0[0])
        heat, utility = self.boilup(y, view, given)
        V, slope, cooled = self.vapour(view, came, reflux, heat, given.get("coolant_temperature", self.coolant))
        condensed = V[0] - (self.space / (R * float(T[1])) * slope if self.moving else 0.0)
        flows = np.concatenate([[reflux], L[1:]])
        d = np.zeros((self.rows, nc))
        d[0] = condensed * w[1] - reflux * x[0]
        d[1:N + 1] = flows[:N, None] * x[:N] + V[1:, None] * w[2:N + 2] - flows[1:, None] * x[1:N + 1] - V[:N, None] * w[1:N + 1]
        d[N + 1] = flows[N] * x[N] - V[N] * w[N + 1]
        for port, j in self.feeds.items():
            d[j] += came[port].n
        d[0] -= left.get("distillate", 0.0) * x[0]
        d[-1] -= left.get("bottoms", 0.0) * x[-1]
        self.last = {"vapour": V, "condenser_duty": cooled, "reflux": reflux, "liquid": flows[1:]}
        self.heat_in = utility - cooled
        tail = ([slope, *((V[0] - condensed) * w[1]), (V[0] - condensed) * H[1]] if self.moving else []) + ([(utility - heat) / self.wall] if self.wall else [])
        return np.concatenate([d.ravel(), tail])

    def fullness(self, view: View) -> float:
        return max(view.values["filled"], view.values["drum_filled"]) - 1

    def check(self, y: np.ndarray, view: View) -> tuple[str, Any] | None:
        if self.fullness(view) > -1e-6:
            return "stop", "inventory_full"
        return None

    def content(self, y: np.ndarray) -> tuple[np.ndarray, float]:
        """The enthalpy of the vapour space counts from its start."""
        view = self.view(y)
        M, x, T, w, h, H, *_ = view.parts
        nc = self.f.nc
        n = y[:self.rows * nc].reshape(self.rows, nc).sum(axis=0)
        E = float(M @ h)
        if self.moving:
            E += float(y[self.rows * nc + 1 + nc])
            n = n + y[self.rows * nc + 1:self.rows * nc + 1 + nc]
        return n, E + (self.wall * float(y[-1]) if self.wall else 0.0)
