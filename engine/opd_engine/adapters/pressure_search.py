"""Pressure at a given temperature and vapour fraction where `thermo` finds none (T1293).

`thermo` 0.6.1 fails for some mixtures of PSRK at given T and vapour fraction, while the same state at given P is found. The temperature at
a constant vapour fraction rises with the pressure (away from the retrograde region), so ln P is searched between two pressures around it.
"""

from __future__ import annotations

import math
from typing import Any, Callable

_STEP = math.log(3.0)


def at_temperature(flash: Callable[..., Any], zs: list[float], T: float, VF: float) -> Any:
    """`flash(zs, P=…, VF=…)` whose temperature is T; ValueError if no pressure up to 50 MPa gives it."""
    from scipy.optimize import brentq

    low, high = math.log(1.0), math.log(50e6)

    def error(p: float) -> float:
        try:
            return float(flash(zs, P=math.exp(p), VF=VF).T) - T
        except ValueError:
            raise
        except Exception as exc:  # `thermo` has its own errors; which one comes can depend on the last digits of the processor
            raise ValueError(f"no state at {math.exp(p):.0f} Pa and a vapour fraction of {VF}") from exc

    a = b = math.log(101325.0)
    first = error(a)
    while error(b) * first > 0:
        a, b = b, b + (_STEP if first < 0 else -_STEP)
        if not low < b < high:
            raise ValueError(f"no pressure for T = {T} K and a vapour fraction of {VF}")
    if a == b:
        return flash(zs, P=math.exp(a), VF=VF)
    state = flash(zs, P=math.exp(brentq(error, a, b, xtol=1e-9)), VF=VF)
    if abs(float(state.T) - T) > 1e-3 or not in_equilibrium(state, zs, VF):
        raise ValueError("the search did not close")
    return state


def in_equilibrium(state: Any, zs: list[float], VF: float) -> bool:
    """Σ K x = 1 at a bubble point and Σ y / K = 1 at a dew point; above the critical point `thermo` can return a state without this."""
    if VF not in (0.0, 1.0):
        return True
    if state.gas is None or not state.liquids:
        return False
    liquid = state.liquids[0]
    if VF == 0 and len(state.liquids) > 1:  # each of two liquids is at its own bubble point
        zs = liquid.zs
    ln_k = [a - b for a, b in zip(liquid.lnphis(), state.gas.lnphis())]
    return abs(sum(z * math.exp(k if VF == 0 else -k) for z, k in zip(zs, ln_k)) - 1) < 1e-3


def saturation(flasher: Any, zs: list[float], T: float, VF: float) -> Any:
    """Bubble (VF = 0) or dew point (VF = 1) at T for the equations of state that `thermo` does not know (T1295).

    At each pressure the composition of the second phase follows by successive substitution, y_i ∝ x_i φ_i^L/φ_i^V. Its sum before
    normalising, S, is 1 at the saturation pressure: Σ K x falls and Σ y/K rises with P. From low pressure upwards the first crossing is taken.
    Where both phases become the same before that, the mixture is above its critical point: ValueError."""
    from scipy.optimize import brentq
    from thermo import EquilibriumState

    given, other = (flasher.liquid, flasher.gas) if VF == 0 else (flasher.gas, flasher.liquid)
    sign = 1 if VF == 0 else -1
    c = flasher.constants
    wilson = [math.log(Pc) + 5.373 * (1 + w) * (1 - Tc / T) for Tc, Pc, w in zip(c.Tcs, c.Pcs, c.omegas)]  # ln K P
    guess = [z * math.exp(max(-200.0, min(200.0, sign * k))) for z, k in zip(zs, wilson)]
    guess = [g / sum(guess) for g in guess]
    second: Any = None

    def log_sum(p: float) -> float | None:
        """ln S, or None where the second phase becomes the first one."""
        nonlocal guess, second
        P, zs2, before = math.exp(p), guess, math.inf
        first = given.to_TP_zs(T, P, zs).lnphis()
        for _ in range(400):
            second = other.to_TP_zs(T, P, zs2)
            ln_k = [sign * (a - b) for a, b in zip(first, second.lnphis())]
            if max(abs(k) for k, z in zip(ln_k, zs) if z > 0) < 1e-4:
                return None
            amounts = [z * math.exp(sign * k) for z, k in zip(zs, ln_k)]
            total = sum(amounts)
            zs2 = [a / total for a in amounts]
            if abs(math.log(total) - before) < 1e-12:
                break
            before = math.log(total)
        guess = zs2
        return before

    p, step, begun = 0.0, 0.7, False
    while True:
        value = log_sum(p + step)
        if value is not None and value * sign > 0:
            p, begun = p + step, True
        elif value is None and not begun:  # no liquid of this composition at so low a pressure
            p += step
        elif value is not None and begun:
            break
        elif step > 0.01:
            step /= 2
        else:
            raise ValueError(f"no {'bubble' if VF == 0 else 'dew'} point at {T} K: the mixture is above its critical point")
        if p > math.log(100e6):
            raise ValueError("no saturation pressure up to 100 MPa")
    p = brentq(lambda v: log_sum(v) or 0.0, p, p + step, xtol=1e-12)
    log_sum(p)
    first = given.to_TP_zs(T, math.exp(p), zs)
    gas, liquid = (second, first) if VF == 0 else (first, second)
    if abs(gas.V() / liquid.V() - 1) < 1e-3:
        raise ValueError("no saturation point: both phases are the same")
    return EquilibriumState(T, math.exp(p), zs, gas=gas, liquids=[liquid], solids=[], betas=[VF, 1.0 - VF], flash_specs={"T": T, "VF": VF, "zs": zs},
                            flash_convergence={}, constants=flasher.constants, correlations=flasher.correlations, flasher=flasher)
