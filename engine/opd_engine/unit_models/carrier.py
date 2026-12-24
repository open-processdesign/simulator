"""Energy and properties of a fluid that carries solids, for the units of T433 to T448."""

from __future__ import annotations

import math
from typing import Any, Sequence

from ..calc.core import Problem
from . import particles

T0 = 298.15  # the solids' enthalpy is zero here, as in `adapters/balance.py`


def flowing(state: Any) -> bool:
    from ..adapters.reference import _ZERO_FLOW

    return state.F > _ZERO_FLOW and state.zs is not None


def capacity(*parts: dict[str, Any]) -> float | None:
    """Heat-capacity flow [W/K]; None when a solid has no specific heat, which also leaves the balance unchecked."""
    if any(not s.get("specific_heat") for part in parts for s in part.values()):
        return None
    return math.fsum(particles.heat_capacity_flow(part) for part in parts)


def state_at(th: Any, zs: list[float] | None, F: float, T: float, P: float) -> Any:
    from ..adapters.reference import _empty, _scaled, _ZERO_FLOW

    return _empty(T, P) if zs is None or F <= _ZERO_FLOW else _scaled(th.flash(zs, T=T, P=P), F)


def heat(*states: Any) -> float:
    return math.fsum(s.F * s.H for s in states if flowing(s))


def balanced(th: Any, outs: Sequence[tuple[list[float] | None, float]], P: float, energy: float, solids: float, guess: float) -> list[Any]:
    """Outlets that share one temperature: Σ F H(T, P) + C (T − T0) = energy, with C of the solids [W/K]."""
    from scipy.optimize import brentq

    if P <= 0:
        raise Problem("out_of_range", spec="pressure_drop", min=0, max=None)

    def at(T: float) -> list[Any]:
        return [state_at(th, zs, F, T, P) for zs, F in outs]

    if not any(F > 1e-12 and zs is not None for zs, F in outs):
        return at(T0 + energy / solids if solids > 0 else guess)

    def gap(T: float) -> float:
        return heat(*at(T)) + solids * (T - T0) - energy

    start = gap(guess)
    if start == 0:
        return at(guess)
    step, a, fa = (-1.0 if start > 0 else 1.0), guess, start
    for _ in range(60):
        b = a + step
        if not 50 < b < 5000:
            break
        fb = gap(b)
        if fa * fb <= 0:
            root = float(brentq(gap, *sorted((a, b)), xtol=1e-12, rtol=1e-14))
            scale = max(abs(energy), abs(heat(*at(root))), 1.0)
            if abs(gap(root)) > 1e-6 * scale:  # a pure fluid boils at one temperature
                raise Problem("solids_carrier_boils")
            return at(root)
        a, fa, step = b, fb, step * 1.6
    raise Problem("solids_no_temperature")


def separated(th: Any, feed: Any, part: dict[str, Any], shares: Sequence[float], P: float, work: float = 0.0) -> list[Any]:
    """The carrier split into `shares` at one temperature after a pressure change and with work done on it."""
    C = capacity(part)
    if feed.P == P and not work:
        return [_part(feed, x) for x in shares]
    C = C or 0.0
    energy = heat(feed) + C * (feed.T - T0) + work
    return balanced(th, [(feed.zs, feed.F * x) for x in shares], P, energy, C, feed.T)


def _part(feed: Any, share: float) -> Any:
    from ..adapters.reference import _empty, _scaled, _ZERO_FLOW

    return _scaled(feed, feed.F * share) if feed.F * share > _ZERO_FLOW and feed.zs is not None else _empty(feed.T, feed.P)


def fluid(th: Any, state: Any, phase: str) -> dict[str, float]:
    """density, viscosity, volumetric_flow and mass_flow of a stream that is all `phase` ("gas" or "liquid")."""
    from ..adapters.reference import stream_properties

    if not flowing(state):
        raise Problem("solids_no_carrier")
    found = stream_properties(th, state)
    vapor = state.VF if state.VF is not None else 0.0
    if (phase == "gas" and vapor < 1 - 1e-6) or (phase == "liquid" and vapor > 1e-6):
        raise Problem("solids_gas_needed" if phase == "gas" else "solids_liquid_needed")
    names = ("density", "viscosity", "volumetric_flow", "mass_flow")
    for name in names:
        if name not in found:
            raise Problem("solids_carrier_property", property=name)
    return {name: found[name]["value"] for name in names}


def need_solids(part: dict[str, Any]) -> None:
    if not part or particles.mass(part) <= 0:
        raise Problem("solids_missing")


def densest(part: dict[str, Any], fluid_density: float) -> None:
    for name, s in part.items():
        if not s.get("density"):
            raise Problem("solids_density", solid=name)
        if s["density"] <= fluid_density:
            raise Problem("solids_too_light", solid=name)
