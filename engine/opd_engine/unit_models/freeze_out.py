"""Drum in which components freeze out, with an outlet for the solid (T1301).

Gas, up to two liquids and pure solids are in equilibrium at the temperature of the drum (`calc/solid_flash.py`: dry ice from the
sublimation pressure of Span and Wagner, other solids from melting point and heat of fusion). Gas and liquid leave as in a flash
drum; all solids leave together through `frozen`, without liquid or gas between the crystals.

The outlet `frozen` is a stream with the molar flows and the enthalpy of the solid, so material and energy close over the unit and
over a heater that melts or sublimes it. A stream of this kind has no gas or liquid to calculate with; the solid can go to a
product or a heater only (`adapters/freezing.py`).
"""

from __future__ import annotations

from typing import Any

from ..calc.core import Problem, note, q, warning
from ..calc.solid_flash import CO2, Fluid, Result, coldest, flash, freezing_point, frozen_components, heated

def freeze_out_drum(u, v, inlets, outs, th, fs):
    from ..adapters.reference import _State, _empty, _outlet_pressure, _require_positive_pressure

    feed = inlets["in"]
    P = _outlet_pressure(u, feed.P)
    _require_positive_pressure(u, P)
    if feed.F <= 1e-12:
        T = v["temperature"] or feed.T
        return {port: _empty(T, P) for port in outs}, {"duty": q(0.0, "W")}
    fluid = Fluid(th, {"components": [{"id": c.id, "name": c.name} for c in fs.components]})
    n = [feed.F * z for z in feed.zs]
    solids = frozen_components(fluid, n, v["solids"])
    least = coldest(fluid, solids)
    if v["temperature"] is not None:
        if v["temperature"] < least:
            raise Problem("solid_too_cold", low=round(least, 1))
        found = flash(fluid, n, solids, v["temperature"], P)
    else:
        found = heated(fluid, n, solids, feed.F * feed.H + v["duty"], P, least, max(feed.T, 300.0))
    outlets = {port: state or _empty(found.T, P) for port, state in _states(fluid, found, _State).items()}
    for port, state in outlets.items():
        if port not in outs and state.F > 1e-12 * feed.F:
            raise Problem("unconnected_port", port=port)
    amount = sum(found.solids.values())
    results = {"duty": q(found.enthalpy - feed.F * feed.H, "W"), "temperature": q(found.T, "K"), "pressure": q(P, "Pa"), "frozen_flow": q(amount, "mol/s"),
               "frozen_mass_flow": q(sum(s * th.constants.MWs[i] / 1000 for i, s in found.solids.items()), "kg/s"), "frozen_share": q(amount / feed.F, "1")}
    if not th.in_loop:
        starts = [t for i in solids if (t := freezing_point(fluid, n, i, P, least, 1e-4)) is not None]
        if starts:
            results["freezing_point"] = q(max(starts), "K")
    issues = []
    if amount <= 0:
        issues.append(warning("frozen_nothing", u.id))
    elif not found.fluids:
        issues.append(warning("frozen_all", u.id))
    if len(found.liquids) > 1:
        issues.append(warning("flash_two_liquids", u.id))
    if any(th.cas[i] != CO2 for i in found.solids):
        issues.append(note("solid_fusion_data", u.id))
    return {port: state for port, state in outlets.items() if port in outs}, {**results, "__warnings__": issues}


def _states(fluid: Fluid, found: Result, state: Any) -> dict[str, Any]:
    def joined(parts: list[Any], vapor: float) -> Any:
        flow = sum(p.amount for p in parts)
        if flow <= 0:
            return None
        zs = [sum(p.amount * p.xs[i] for p in parts) / flow for i in range(len(fluid.th.ids))]
        return state(found.T, found.P, flow, zs, sum(p.amount * float(p.phase.H()) for p in parts) / flow, vapor)

    flow = sum(found.solids.values())
    solid = None
    if flow > 0:
        zs = [found.solids.get(i, 0.0) / flow for i in range(len(fluid.th.ids))]
        solid = state(found.T, found.P, flow, zs, sum(s * fluid.solid(i, found.T, found.P)[1] for i, s in found.solids.items()) / flow, 0.0)
    return {"vapor": joined([found.gas] if found.gas else [], 1.0), "liquid": joined(found.liquids, 0.0), "frozen": solid}
