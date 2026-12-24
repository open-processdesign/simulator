"""Pressure at a given temperature and vapour fraction where `thermo` finds none (T1293).

`thermo` 0.6.1 fails for some mixtures of PSRK at given T and vapour fraction, while the same state at given P is found. The temperature at
a constant vapour fraction rises with the pressure (away from the retrograde region), so ln P is searched between two pressures around it.
"""

from __future__ import annotations

import math
from typing import Any, Callable

from scipy.optimize import brentq

_STEP = math.log(3.0)


def at_temperature(flash: Callable[..., Any], zs: list[float], T: float, VF: float) -> Any:
    """`flash(zs, P=…, VF=…)` whose temperature is T; ValueError if no pressure up to 50 MPa gives it."""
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
    if abs(float(state.T) - T) > 1e-3 or not _in_equilibrium(state, zs, VF):
        raise ValueError("the search did not close")
    return state


def _in_equilibrium(state: Any, zs: list[float], VF: float) -> bool:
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
