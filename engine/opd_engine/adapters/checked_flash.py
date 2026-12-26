"""Vapour–liquid flash of the activity models that checks its answers (T515, T516).

`thermo` finds almost every state of a mixture with an activity model, but within some hundredths of a
kelvin of a boiling range that is that narrow, as at an azeotrope, it can call a boiling mixture a liquid or
a vapour, its P–VF answer can be some hundredths of a kelvin off, and it has no P–S flash for two phases.
The energy balance of a unit then has a step, and a recycle through it never settles. `CheckedFlash` keeps
the answer of `thermo` where it holds and repairs it where it does not:

- **P–T.** Two phases are iterated to the end, so that differences between states are smooth. Of one phase, a liquid z is stable against vapour if Σ z_i K_i(z) ≤ 1. A vapour z is stable
  against liquid if Σ z_i / K_i(x) ≤ 1 at the x that solves x_i ∝ z_i / K_i(x) (Michelsen, *Fluid Phase
  Equilibria* 9 (1982) 1). If not, the two phases follow from successive substitution with the
  Rachford–Rice equation, accelerated with the dominant eigenvalue (Michelsen, *ibid.*, 21).
- **P–VF.** The answer is the start of the same iteration with the temperature as the unknown.
- **P–H and P–S.** A single phase is tested as above. Between the bubble and the dew point the vapour
  fraction is the unknown: H and S rise steadily with it even where the temperature hardly moves.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

from thermo import EquilibriumState

from .quick_phases import QuickFlash

_TINY = 1e-12  # relative; of ln K in the iterations
_MARGIN = 1e-10  # a phase is unstable if its sum exceeds 1 by more than this
_PASSES = 400


class _NotFound(ValueError):
    pass


def _root(f: Callable[[float], float], low: float, high: float) -> float:
    from scipy.optimize import brentq

    return float(brentq(f, low, high, xtol=1e-15 * max(1.0, abs(high)), rtol=1e-14, maxiter=200))


def _share(zs: list[float], ks: list[float]) -> float:
    """Vapour fraction of the Rachford–Rice equation; outside 0…1 while the phases are not settled."""
    present = [k for z, k in zip(zs, ks) if z > 0]
    low, high = min(present), max(present)
    if not low < 1.0 < high:
        raise _NotFound("no split")
    a, b = 1.0 / (1.0 - high), 1.0 / (1.0 - low)
    width = 1e-13 * (b - a)
    return _root(lambda v: sum(z * (k - 1.0) / (1.0 + v * (k - 1.0)) for z, k in zip(zs, ks)), a + width, b - width)


def _phases(zs: list[float], ks: list[float], v: float) -> tuple[list[float], list[float]]:
    xs = [z / (1.0 + v * (k - 1.0)) for z, k in zip(zs, ks)]
    ys = [x * k for x, k in zip(xs, ks)]
    sx, sy = sum(xs), sum(ys)
    return [x / sx for x in xs], [y / sy for y in ys]


class CheckedFlash(QuickFlash):
    def flash(self, zs: Any = None, **spec: Any) -> Any:
        given = {k: float(v) for k, v in spec.items() if v is not None}
        names = set(given)
        if zs is None or names not in ({"T", "P"}, {"P", "VF"}, {"P", "H"}, {"P", "S"}):
            return super().flash(zs=zs, **spec)
        P = given["P"]
        if names == {"T", "P"}:
            return self._checked_TP(zs, given["T"], P)
        if names == {"P", "VF"}:
            v = given["VF"]
            try:
                found = super().flash(zs=zs, **spec)
            except Exception:
                return self._at_fraction(zs, P, v, self._bubble(zs, P), list(zs))
            if v in (0.0, 1.0):
                return found
            try:
                return self._at_fraction(zs, P, v, found.T, list(found.liquid0.zs))
            except (ValueError, ArithmeticError):
                return found
        name = "H" if "H" in names else "S"
        value = given[name]
        try:
            found = super().flash(zs=zs, **spec)
            if abs(getattr(found, name)() - value) <= 1e-6 * max(1.0, abs(value)) and (
                    found.phase_count != 1 or self._unstable(zs, found.T, P, found.gas is not None) is None):
                return found
        except Exception:
            pass
        return self._energy(zs, P, name, value)

    # ---- pieces

    def _ln_k(self, T: float, P: float, xs: list[float], ys: list[float]) -> list[float]:
        liquid = self.liquid.to(T=T, P=P, zs=xs).lnphis()
        gas = self.gas.to(T=T, P=P, zs=ys).lnphis()
        return [float(a - b) for a, b in zip(liquid, gas)]

    def _state(self, zs: list[float], T: float, P: float, v: float, xs: list[float], ys: list[float], passes: int) -> Any:
        return EquilibriumState(
            T, P, zs, gas=self.gas.to(T=T, P=P, zs=ys), liquids=[self.liquid.to(T=T, P=P, zs=xs)], solids=[], betas=[v, 1.0 - v],
            flash_specs={"T": T, "P": P, "zs": zs}, flash_convergence={"iterations": passes, "err": 0.0},
            constants=self.constants, correlations=self.correlations, settings=self.settings, flasher=self)

    def _settle(self, step: Callable[[list[float]], list[float]], ln_k: list[float], zs: list[float]) -> tuple[list[float], int]:
        """Fixed point of ln K ← step(ln K)."""
        before = None
        for count in range(1, _PASSES):
            new = step(ln_k)
            change = [b - a if z > 0 else 0.0 for a, b, z in zip(ln_k, new, zs)]
            size = math.sqrt(math.fsum(c * c for c in change))
            if size < _TINY:
                return new, count
            if before and count % 5 == 0 and size < before:
                ratio = size / before
                new = [k + c * ratio / (1.0 - ratio) if ratio < 0.98 else k for k, c in zip(new, change)]
            before, ln_k = size, new
        raise _NotFound("the phases do not settle")

    # ---- P–T

    def _checked_TP(self, zs: list[float], T: float, P: float) -> Any:
        found = super().flash(zs=zs, T=T, P=P)
        try:
            if found.phase_count != 1:  # settled to 1e-7 or so: enough for a result, too noisy for differences
                return self._split(zs, T, P, self._ln_k(T, P, list(found.liquid0.zs), list(found.gas.zs)))
            ln_k = self._unstable(zs, T, P, found.gas is not None)
            return found if ln_k is None else self._split(zs, T, P, ln_k)
        except (ValueError, ArithmeticError):
            return found

    def _unstable(self, zs: list[float], T: float, P: float, vapour: bool) -> list[float] | None:
        """ln K of the phase that would form, or None if the single phase is stable."""
        ln_k = self._ln_k(T, P, zs, zs)
        if not vapour:
            return ln_k if math.fsum(z * math.exp(k) for z, k in zip(zs, ln_k) if z > 0) > 1.0 + _MARGIN else None
        total = 0.0
        for count in range(_PASSES):
            parts = [z * math.exp(-k) if z > 0 else 0.0 for z, k in zip(zs, ln_k)]
            last, total = total, math.fsum(parts)
            if total < 0.5 and count > 1:  # far above the dew point
                return None
            if abs(total - last) < 1e-13:
                break
            ln_k = self._ln_k(T, P, [x / total for x in parts], zs)
        return ln_k if total > 1.0 + _MARGIN else None

    def _split(self, zs: list[float], T: float, P: float, ln_k: list[float]) -> Any:
        def step(now: list[float]) -> list[float]:
            ks = [math.exp(k) for k in now]
            return self._ln_k(T, P, *_phases(zs, ks, _share(zs, ks)))

        ln_k, passes = self._settle(step, ln_k, zs)
        ks = [math.exp(k) for k in ln_k]
        v = _share(zs, ks)
        if not 0.0 < v < 1.0:
            raise _NotFound("no split")
        return self._state(zs, T, P, v, *_phases(zs, ks, v), passes)

    # ---- P–VF

    def _bubble(self, zs: list[float], P: float) -> float:
        def rest(T: float) -> float:
            return math.log(math.fsum(z * math.exp(k) for z, k in zip(zs, self._ln_k(T, P, zs, zs)) if z > 0))

        low = high = 350.0
        while rest(low) > 0:
            low /= 1.1
            if low < 50.0:
                raise _NotFound("no bubble point")
        while rest(high) < 0:
            high *= 1.1
            if high > 2000.0:
                raise _NotFound("no bubble point")
        return _root(rest, low, high) if low < high else low

    def _at_fraction(self, zs: list[float], P: float, v: float, T: float, xs: list[float]) -> Any:
        ln_k = self._ln_k(T, P, xs, zs)
        slopes = [(b - a) / 0.01 for a, b in zip(ln_k, self._ln_k(T + 0.01, P, xs, zs))]
        point = [T]

        def temperature(now: list[float]) -> tuple[float, list[float]]:
            """The T at which K, moved along its slope, gives the vapour fraction v."""
            shift = 0.0
            for _ in range(50):
                ks = [math.exp(k + s * shift) for k, s in zip(now, slopes)]
                terms = [(z, k, 1.0 + v * (k - 1.0), s) for z, k, s in zip(zs, ks, slopes)]
                f = math.fsum(z * (k - 1.0) / d for z, k, d, _ in terms)
                move = f / math.fsum(z * k * s / (d * d) for z, k, d, s in terms)
                shift -= max(-5.0, min(5.0, move))
                if abs(move) < 1e-13 * T:
                    break
            return shift, [math.exp(k + s * shift) for k, s in zip(now, slopes)]

        # The unknowns are ln K at the fixed temperature T0 = T; what moves with the temperature is taken off again.
        def step(now: list[float]) -> list[float]:
            shift, ks = temperature(now)
            point[0] = T + shift
            return [k - s * shift for k, s in zip(self._ln_k(T + shift, P, *_phases(zs, ks, v)), slopes)]

        ln_k, passes = self._settle(step, ln_k, zs)
        shift, ks = temperature(ln_k)
        return self._state(zs, T + shift, P, v, *_phases(zs, ks, v), passes)

    # ---- P–H and P–S

    def _energy(self, zs: list[float], P: float, name: str, value: float) -> Any:
        bubble, dew = (self.flash(zs=zs, P=P, VF=v) for v in (0.0, 1.0))
        liquid = float(getattr(bubble.liquid0, name)())
        vapour = float(getattr(dew.gas, name)())
        if liquid < value < vapour:
            best = [bubble.T, list(bubble.liquid0.zs)]

            def rest(v: float) -> float:
                state = self._at_fraction(zs, P, v, best[0], best[1])
                best[:] = [state.T, list(state.liquid0.zs)]
                return float(getattr(state, name)()) - value

            v = _bracketed(rest, liquid - value, vapour - value)
            return self._at_fraction(zs, P, v, best[0], best[1])
        phase, T = (self.liquid, bubble.T) if value <= liquid else (self.gas, dew.T)

        def single(t: float) -> float:
            return float(getattr(phase.to(T=t, P=P, zs=zs), name)()) - value

        if abs(single(T)) > 1e-10 * max(1.0, abs(value)):
            factor = 0.98 if value <= liquid else 1.02
            near, far = T, T * factor
            while single(far) * single(near) > 0:
                near, far = far, far * factor
                if not 30.0 < far < 5000.0:
                    raise _NotFound(f"P–{name} flash: no temperature found")
            T = _root(single, *sorted((near, far)))
        fluid = phase.to(T=T, P=P, zs=zs)
        gas = phase is self.gas
        return EquilibriumState(
            T, P, zs, gas=fluid if gas else None, liquids=[] if gas else [fluid], solids=[], betas=[1.0], flash_specs={"P": P, name: value, "zs": zs},
            flash_convergence={"iterations": 0, "err": 0.0}, constants=self.constants, correlations=self.correlations, settings=self.settings, flasher=self)


def _bracketed(f: Callable[[float], float], at_zero: float, at_one: float) -> float:
    """Root of f in 0…1, whose values at both ends are known (and cannot be calculated there)."""
    from scipy.optimize import brentq

    return float(brentq(lambda v: at_zero if v <= 0.0 else at_one if v >= 1.0 else f(v), 0.0, 1.0, xtol=1e-13, rtol=1e-13))


__all__ = ["CheckedFlash"]
