"""Properties of one phase, vessel shapes and flow through openings for the dynamic units (T472-T485). SI units."""

from __future__ import annotations

import math
from typing import Any, NamedTuple

import numpy as np

G = 9.80665
NOTHING = np.zeros(0)


class Phase(NamedTuple):
    """`h` holds the enthalpies of formation where the property data has them, so a reaction needs no heat of its own."""

    lnphi: np.ndarray
    h: float
    v: float


class Fluid:
    def __init__(self, th: Any) -> None:
        self.th, self.ids, self.nc = th, th.ids, len(th.ids)
        flasher = th.flasher
        if not hasattr(flasher, "gas"):
            raise ValueError("method")
        self.gas = flasher.gas
        self._liquid = flasher.liquids[0] if self.nc == 1 else flasher.liquid
        self.MW = np.array(th.constants.MWs) * 1e-3
        self.formed = all(v is not None for v in th.constants.Hfgs)
        self.Hf = np.array([v or 0.0 for v in th.constants.Hfgs])
        self._Tc = np.array(th.constants.Tcs)

    def liquid(self, T: float, P: float, x: np.ndarray, equilibrium: bool = True) -> Phase:
        """Without `equilibrium` the fugacity coefficients are left out."""
        zs = x.tolist()
        phase = self._liquid.to(T=T, P=P, zs=zs)
        volume = 0.0
        if np.all((x <= 1e-9) | (T < self._Tc)):  # the rule of the stream table
            volume = float(self.th.liquid_volume(zs, T, P))
        if not (math.isfinite(volume) and volume > 0):
            volume = float(phase.V())
        return Phase(np.array(phase.lnphis()) if equilibrium else NOTHING, float(phase.H()) + float(self.Hf @ x), volume)

    def vapour(self, T: float, P: float, y: np.ndarray, equilibrium: bool = True) -> Phase:
        phase = self.gas.to(T=T, P=P, zs=y.tolist())
        return Phase(np.array(phase.lnphis()) if equilibrium else NOTHING, float(phase.H()) + float(self.Hf @ y), float(phase.V()))

    def phase(self, kind: str, T: float, P: float, z: np.ndarray) -> Phase:
        """Enthalpy and volume of a single phase."""
        return self.liquid(T, P, z, False) if kind == "liquid" else self.vapour(T, P, z, False)

    def split(self, T: float, P: float, z: np.ndarray) -> tuple[float, np.ndarray, np.ndarray]:
        """(vapour fraction, x, y) of the equilibrium at T and P."""
        res = self.th.flash_raw(z.tolist(), T=T, P=P)
        beta = 0.0 if res.VF is None else float(res.VF)
        if res.gas is None or not 0 < beta < 1:
            return (1.0 if res.gas is not None and beta > 0.5 else 0.0), z, z
        return beta, np.array(res.liquid0.zs), np.array(res.gas.zs)

    def bubble_sum(self, T: float, P: float, x: np.ndarray) -> float:
        """Σ x_i K_i: above 1 the liquid boils."""
        a, y = self.liquid(T, P, x).lnphi, x
        total = 1.0
        for _ in range(8):
            parts = x * np.exp(a - self.vapour(T, P, y).lnphi)
            before, total = total, float(parts.sum())
            y = parts / total
            if abs(total - before) < 1e-6:
                break
        return total

    def dew_sum(self, T: float, P: float, y: np.ndarray) -> float:
        """Σ y_i / K_i: above 1 the vapour condenses. The liquid starts from Raoult's law."""
        g = self.vapour(T, P, y).lnphi
        sat = np.array([float(p(T) or math.inf) if T < Tc else math.inf for p, Tc in zip(self.th.props.VaporPressures, self._Tc)])
        x = y / sat
        if not x.sum() > 0:
            return 0.0
        x, total = x / x.sum(), 0.0
        for _ in range(12):
            parts = y * np.exp(g - self.liquid(T, P, x).lnphi)
            before, total = total, float(parts.sum())
            x = parts / total
            if abs(total - before) < 1e-9:
                break
        return total

    def molar_mass(self, z: np.ndarray) -> float:
        return float(self.MW @ z)


class Shape:
    """Level of a vessel from the volume it holds. Heads and lying cylinders come from `fluids.TANK`."""

    def __init__(self, diameter: float, length: float, horizontal: bool = False, heads: str = "flat") -> None:
        if min(diameter, length) <= 0:
            raise ValueError("shape")
        self.area = math.pi / 4 * diameter**2
        self.table = None
        if not horizontal and heads == "flat":
            self.volume, self.height = self.area * length, length
            return
        from fluids import TANK
        from scipy.interpolate import PchipInterpolator

        side = None if heads == "flat" else heads
        tank = TANK(D=diameter, L=length, horizontal=horizontal, sideA=side, sideB=side)
        self.volume, self.height = float(tank.V_total), float(tank.h_max)
        h = 0.5 * self.height * (1 - np.cos(np.linspace(0, math.pi, 81)))
        V = np.array([0.0, *(tank.V_from_h(float(v), "full") for v in h[1:-1]), self.volume])
        self.table = PchipInterpolator(V, h)

    def level(self, volume: float) -> float:
        if self.table is None:
            return max(volume, 0.0) / self.area
        return float(self.table(min(max(volume, 0.0), self.volume)))


def drive(difference: float) -> float:
    """Square root of a pressure difference, straight below 1 Pa; nothing flows back."""
    return difference / math.sqrt(math.hypot(difference, 1.0)) if difference > 0 else 0.0


def running(held: float, last: float) -> float:
    """1, falling to 0 over the `last` moles with a level tangent at both ends, so that a flow ends when nothing is left."""
    s = min(max(held / last, 0.0), 1.0)
    return s * s * (3 - 2 * s)


def opening_share(opening: float, kind: str = "linear", rangeability: float = 50.0) -> float:
    """Inherent characteristic of a control valve: share of the full flow coefficient."""
    s = min(max(opening, 0.0), 1.0)
    return s if kind == "linear" else rangeability ** (s - 1) - (1 - s) / rangeability


def valve_flow(coefficient: float, P1: float, P2: float, v: float, MW: float, gas: bool, limit: float = 0.7) -> float:
    """Molar flow (mol/s) through a valve with the flow coefficient in m² (w = C √(ρ ΔP)); a gas follows IEC 60534-2-1 with the expansion factor
    Y = 1 - x/(3 x_T) and chokes at x = ΔP/P1 = x_T (`limit`, F_γ x_T of the valve)."""
    if P1 <= P2:
        return 0.0
    if not gas:
        return coefficient * drive(P1 - P2) / math.sqrt(v * MW)
    x = min(1 - P2 / P1, limit)
    return coefficient * (1 - x / (3 * limit)) * drive(x * P1) / math.sqrt(v * MW)


def solve_temperature(fluid: Fluid, kind: str, P: float, z: np.ndarray, h: float, guess: float) -> float:
    """T of a single phase from its molar enthalpy."""
    T = guess
    for _ in range(60):
        a = fluid.phase(kind, T, P, z).h - h
        slope = (fluid.phase(kind, T + 0.01, P, z).h - h - a) / 0.01
        step = max(-50.0, min(50.0, -a / slope))
        T += step
        if abs(step) < 1e-8:
            return T
    raise ValueError("temperature")
