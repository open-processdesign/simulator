"""Enthalpy, entropy and heat capacity of the liquid of the activity-coefficient packages (T1260, D660).

With an ideal gas above the liquid, the Gibbs–Helmholtz equation gives the enthalpy of a pure liquid as
h_ig − R T² d ln Psat/dT. The latent heat in it is that of a vapour without a departure from the ideal gas, which grows
too large with temperature, so its slope, the heat capacity of the liquid, is too small: 12 % for water at 370 K and
14 % for benzene. Here the heat capacity comes from measured data instead (the correlation of `props.HeatCapacityLiquids`):

    h(T) = h_ig(Ta) − Δh(Ta) + ∫ cp dT          s(T) = s_ig(Ta, Psat(Ta)) − Δh(Ta)/Ta + ∫ cp/T dT       from Ta to T

- Ta is the normal boiling point, so boiling at 1 atm takes the measured heat of vaporization.
- Δh(Ta) is that heat of vaporization. Where it differs by more than 10 % from the Clausius–Clapeyron equation, the
  vapour is not an ideal gas even at 1 atm (acids that form pairs, hydrogen fluoride) or one of the two correlations is
  wrong. The vapour of these packages is the single molecule, so Δh = R Ta² d ln Psat/dT stays, as before.
- Above 0.9 Tc (or where the correlation ends) no liquid of the pure component is near, and its heat capacity goes
  to infinity at Tc. From there on h and h_ig keep their distance: a dissolved gas takes the heat capacity of the ideal gas.
- Solutes of Henry's law keep h_ig − R T² d ln H/dT, their heat of solution.
- A component without a usable correlation for the liquid keeps the equation of the first sentence.

Excess enthalpy, entropy and heat capacity of the activity model are added as before. Which phase is stable is still
decided by the fugacities (`G`). Fugacities and enthalpies then come from different data and no longer satisfy the
Gibbs–Helmholtz equation exactly; Δh − R T² d ln Psat/dT is what the ideal gas leaves out, 0.2 % for water at 25 °C, 4 % at
420 K.

The correlation is read once at equal steps of temperature and interpolated by a cubic spline, so that h, s and cp are
exact integrals and derivatives of each other and smooth, as the flash algorithms and the dynamic solver need them.
"""

from __future__ import annotations

import math
from typing import Any

from thermo import GibbsExcessLiquid

from .quick_phases import QuickActivity

R = 8.31446261815324
P_REF = 101325.0
_STEPS = 80  # from 0.25 Tc to 0.9 Tc
_LOW, _HIGH, _ANCHOR = 0.25, 0.9, 0.85  # of Tc
_AGREEMENT = 0.10  # between the heat of vaporization and the Clausius–Clapeyron equation


class LiquidCurve:
    """Pure liquid: `h`, `s` (without pressure, J/mol and J/(mol K) from the zero of the ideal gas at 25 °C) and `cp`."""

    def __init__(self, Ta: float, dh: float, ln_psat: float, T0: float, step: float, cps: list[float], gas: Any) -> None:
        from scipy.interpolate import CubicSpline

        self.T0, self.step, self.cp0, self.gas = T0, step, cps[0], gas
        self.top = T0 + step * (len(cps) - 1)
        self.parts: list[tuple[float, ...]] = []  # cp = a + b T + c T² + d T³ between two knots
        for k, (d, c, b, a) in enumerate(CubicSpline([T0 + step * k for k in range(len(cps))], cps).c.T.tolist()):
            t = T0 + step * k
            self.parts.append((a - t * (b - t * (c - t * d)), b - t * (2 * c - 3 * t * d), c - 3 * t * d, d))
        self.hs, self.ss = [0.0], [0.0]
        for k, part in enumerate(self.parts):
            h, s = self._rise(part, T0 + step * k, T0 + step * (k + 1))
            self.hs.append(self.hs[-1] + h)
            self.ss.append(self.ss[-1] + s)
        self.dh = self.ds = 0.0
        h, s, _ = self.at(Ta)
        h_ig, s_ig = _ideal(gas, Ta)
        self.dh = h_ig - dh - h
        self.ds = s_ig - R * (ln_psat - math.log(P_REF)) - dh / Ta - s
        self.gap = tuple(a - b for a, b in zip(_ideal(gas, self.top), (self.hs[-1] + self.dh, self.ss[-1] + self.ds)))

    @staticmethod
    def _rise(part: tuple[float, ...], T1: float, T2: float) -> tuple[float, float]:
        """∫ cp dT and ∫ cp/T dT from T1 to T2."""
        a, b, c, d = part
        u, v, w = T2 - T1, T2 * T2 - T1 * T1, T2**3 - T1**3
        return a * u + b * v / 2 + c * w / 3 + d * (T2**4 - T1**4) / 4, a * math.log(T2 / T1) + b * u + c * v / 2 + d * w / 3

    def at(self, T: float) -> tuple[float, float, float]:
        if T >= self.top:
            h, s = _ideal(self.gas, T)
            return h - self.gap[0], s - self.gap[1], self.gas.T_dependent_property(T)
        if T <= self.T0:  # colder than any liquid of interest: constant heat capacity
            return self.cp0 * (T - self.T0) + self.dh, self.cp0 * math.log(T / self.T0) + self.ds, self.cp0
        k = min(int((T - self.T0) / self.step), len(self.parts) - 1)
        a, b, c, d = part = self.parts[k]
        h, s = self._rise(part, self.T0 + k * self.step, T)
        return self.hs[k] + h + self.dh, self.ss[k] + s + self.ds, a + T * (b + T * (c + T * d))


def _ideal(gas: Any, T: float) -> tuple[float, float]:
    return (float(gas.T_dependent_property_integral(298.15, T)), float(gas.T_dependent_property_integral_over_T(298.15, T)))


def _clapeyron(vapor: Any, T: float) -> float:
    """R T² d ln Psat/dT."""
    d = 1e-3 * T
    return R * T * T * math.log(vapor.T_dependent_property(T + d) / vapor.T_dependent_property(T - d)) / (2 * d)


def curve(Tb: float | None, Tc: float | None, vapor: Any, heat: Any, gas: Any, liquid: Any) -> LiquidCurve | None:
    """The curve of one component from its correlations, or None if they do not allow one."""
    if not Tc:
        return None
    try:
        Ta = Tb if Tb and Tb < _ANCHOR * Tc else 0.7 * Tc
        T0, step = _LOW * Tc, (_HIGH - _LOW) * Tc / _STEPS
        cps = [liquid.T_dependent_property(T0 + step * k) for k in range(_STEPS + 1)]
        # Extrapolation far below the data can bend anywhere: from the first value that is not that of a liquid
        # downwards, the heat capacity stays constant. At the upper end the curve stops before such a value.
        first = int((0.45 * Tc - T0) / step)
        last = first
        while last <= _STEPS and _sound(cps[last], gas, T0 + step * last):
            last += 1
        cps = cps[:last]
        if T0 + step * (last - 1) < Ta + step:
            return None
        for k in range(first - 1, -1, -1):
            if not _sound(cps[k], gas, T0 + step * k):
                cps[k] = cps[k + 1]
        psat = vapor.T_dependent_property(Ta)
        ideal = _clapeyron(vapor, Ta)
        measured = heat.T_dependent_property(Ta)
        if not (psat and psat > 0 and ideal > 0):
            return None
        dh = measured if measured and abs(measured / ideal - 1) <= _AGREEMENT else ideal
        found = LiquidCurve(Ta, float(dh), math.log(psat), T0, step, [float(v) for v in cps], gas)
        return found if all(math.isfinite(v) for v in found.at(Ta)) else None
    except (ArithmeticError, TypeError, ValueError):
        return None


def _sound(cp: Any, gas: Any, T: float) -> bool:
    """A liquid takes more heat than its ideal gas, and no liquid takes more than a few times as much."""
    if not isinstance(cp, (int, float)) or not math.isfinite(cp) or cp <= 0:
        return False
    ideal = gas.T_dependent_property(T)
    return bool(ideal) and 0.95 * ideal < cp < 8 * ideal + 60


def curves(constants: Any, props: Any) -> list[LiquidCurve | None]:
    return [curve(*row) for row in zip(constants.Tbs, constants.Tcs, props.VaporPressures, props.EnthalpyVaporizations,
                                       props.HeatCapacityGases, props.HeatCapacityLiquids)]


class ActivityLiquid(QuickActivity, GibbsExcessLiquid):
    """`GibbsExcessLiquid` with the enthalpy, entropy and heat capacity of this module. Set `curves` after creating it."""

    curves: list[LiquidCurve | None] = []

    def transfer_data(self, new: Any, zs: list[float], T: float, T_equal: bool) -> None:
        super().transfer_data(new, zs, T, T_equal)
        new.curves = self.curves
        if T_equal and hasattr(self, "_pure"):
            new._pure = self._pure

    def _pures(self) -> list[tuple[float, float, float]]:
        """h, s and cp of each component as a pure liquid; s without the pressure of the ideal gas."""
        try:
            return self._pure
        except AttributeError:
            pass
        T, out = self.T, []
        plain = None
        for i, found in enumerate(self.curves):
            if found is not None and not (self.has_henry_components and self.henry_components[i]):
                out.append(found.at(T))
                continue
            if plain is None:
                plain = (self.Cpig_integrals_pure(), self.Cpig_integrals_over_T_pure(), self.Cpigs_pure(), self.lnPsats(),
                         self.dPsats_dT_over_Psats(), self.d2Psats_dT2_over_Psats())
            h, s, cp, ln_p, d1, d2 = (v[i] for v in plain)
            out.append((h - R * T * T * d1, s - R * (ln_p - math.log(P_REF) + T * d1), cp - R * T * (2 * d1 + T * (d2 - d1 * d1))))
        if not self.has_henry_components:  # a Henry constant depends on the composition of the solvent
            self._pure = out
        return out

    def _mix(self, k: int) -> float:
        return sum(z * v[k] for z, v in zip(self.zs, self._pures()))

    def H(self) -> float:
        if not hasattr(self, "_H"):
            self._H = self._mix(0) + (0.0 if self.composition_independent else self.GibbsExcessModel.HE())
        return self._H

    def S(self) -> float:
        if not hasattr(self, "_S"):
            mixing = -R * sum(z * math.log(z) for z in self.zs if z > 0)
            self._S = self._mix(1) + mixing + (0.0 if self.composition_independent else self.GibbsExcessModel.SE())
        return self._S

    def Cp(self) -> float:
        if not hasattr(self, "_Cp"):
            self._Cp = self._mix(2) + (0.0 if self.composition_independent else self.GibbsExcessModel.CpE())
        return self._Cp

    dH_dT = Cp

    def dS_dT(self) -> float:
        return self.Cp() / self.T

    def G(self) -> float:
        """Decides which of two phases is stable, so it belongs to the fugacities."""
        if not hasattr(self, "_G"):
            T, P = self.T, self.P
            h, s = self.Cpig_integrals_pure(), self.Cpig_integrals_over_T_pure()
            logs = self.lnphis()
            self._G = sum(z * (h[i] - T * s[i] + R * T * (logs[i] + math.log(z * P / P_REF)))
                          for i, z in enumerate(self.zs) if z > 0)
        return self._G

    G_min = G

    def G_dep(self) -> float:
        return R * self.T * sum(z * v for z, v in zip(self.zs, self.lnphis()))


def activity_liquid(constants: Any, props: Any, **options: Any) -> ActivityLiquid:
    """The liquid of a package whose fugacities are γ x Psat (or a Henry constant)."""
    liquid = ActivityLiquid(VaporPressures=props.VaporPressures, HeatCapacityGases=props.HeatCapacityGases,
                            VolumeLiquids=props.VolumeLiquids, equilibrium_basis="Psat", **options)
    liquid.curves = curves(constants, props)
    return liquid
