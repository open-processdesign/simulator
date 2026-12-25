"""Streams from which a component would freeze (T1280).

The flowsheet calculates gas and liquid. After it has converged, every stream is asked whether one of its components has a higher fugacity than its
own pure solid (`calc/solid_flash.py`: dry ice from the equation of Span and Wagner, other solids from melting point and heat of fusion). Such a stream
is not at equilibrium: exchangers, valves and vessels plug. The warning names the stream, the solid and the unit it leaves; the amount of the solid
is given by *Freezing* on the Analysis page.
"""

from __future__ import annotations

from typing import Any, Callable

from ..adapter import Issue, Severity, Target
from ..models import Flowsheet

#: Without fugacities of their own, or with dissolved salts that have a balance of their own.
_LEFT_OUT = frozenset({"KVALUE", "GRAYSON", "IAPWS97", "PITZER"})
_TRACE = 1e-6  # mole fraction
_MARGIN = 0.02  # ln of the fugacity ratio: closer than the data of the solid are known


def frozen(th: Any, zs: list[float], T: float, P: float) -> list[int]:
    """Components whose solid would form in the stream, the most supersaturated one first."""
    from ..calc.core import Problem
    from ..calc.solid_flash import Fluid, _excess

    fluid, found = Fluid(th), []
    for i, z in enumerate(zs):
        if z <= _TRACE:
            continue
        try:
            if T < fluid.melts_at(i) and (excess := _excess(fluid, zs, i, T, P)) > _MARGIN:
                found.append((excess, i))
        except (Problem, ArithmeticError, ValueError, TypeError, AttributeError):  # no data for this solid, or no such phase in the method
            continue
    return [i for _, i in sorted(found, reverse=True)]


def issues(fs: Flowsheet, states: dict[str, Any], solids: dict[str, Any], method: Callable[[str], Any]) -> list[Issue]:
    """One warning per solid, with the streams in which it forms."""
    places: dict[str, list[str]] = {}
    for sid, st in states.items():
        if sid in solids or not st.zs or st.F <= 1e-12:
            continue
        th = method(sid)
        if th.package in _LEFT_OUT:
            continue
        for i in frozen(th, st.zs, st.T, st.P):
            places.setdefault(th.ids[i], []).append(sid)
    names = {c.id: c.name for c in fs.components}
    return [Issue(Severity.WARNING, "stream_freezes", "issues.stream_freezes", Target("stream", found[0]),
                  {"target": found[0], "component": names[cid], "streams": ", ".join(found[:5]) + (", …" if len(found) > 5 else "")})
            for cid, found in places.items()]
