"""What the calculators read from a solved document."""

from __future__ import annotations

import math
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

from ..adapters.hx_geometry import Fluid
from ..diagrams import DiagramError
from .core import Problem, known, number

PORTS = ("hot_in", "hot_out", "cold_in", "cold_out")


@dataclass
class SolvedExchanger:
    unit: str | None  # None for typed streams
    duty: float
    ua: float  # zoned, from the solved heat curves
    fluids: tuple[Fluid, Fluid]  # hot, cold at the mean temperature and pressure
    co_current: bool
    states: dict[str, dict[str, Any]]


def thermo_of(doc: dict[str, Any]):
    from ..adapters.reference import _Thermo
    from ..models import load

    return _Thermo(load({"format": "opd-flowsheet", "version": "0.1", "name": "draft", "components": doc.get("components", []),
                         "thermo": doc.get("thermo", {"package": "PR"}), "units": [], "streams": []}))


def mole_fractions(th: Any, state: dict[str, Any]) -> list[float]:
    zs = [max(state["mole_fractions"].get(cid, 0.0), 0.0) for cid in th.ids]
    return [z / sum(zs) for z in zs]


def changes_phase(first: dict[str, Any], last: dict[str, Any]) -> bool:
    a, b = ((s.get("vapor_fraction") or {}).get("value") for s in (first, last))
    if a is None or b is None:
        return False
    return 1e-6 < a < 1 - 1e-6 or 1e-6 < b < 1 - 1e-6 or abs(a - b) > 1e-6


def ends_of(doc: dict[str, Any], name: Any, unit_type: str, ports: tuple[str, ...]) -> tuple[dict[str, Any], dict[str, Any]]:
    """The unit's results and the solved state at each of its ports."""
    results = doc.get("results") or {}
    unit = next((u for u in doc.get("units", []) if u.get("id") == name and u.get("type") == unit_type), None)
    states = results.get("streams") or {}
    ends = {}
    for s in doc.get("streams", []):
        for end in ("to", "from"):
            point = s.get(end) or {}
            if unit and point.get("unit") == name:
                ends[point.get("port")] = states.get(s["id"]) or {}
    if unit is None or not results.get("converged") or not all((ends.get(p) or {}).get("mole_fractions") for p in ports):
        raise Problem("solve_first")
    return {**((results.get("units") or {}).get(name) or {}), "options": unit.get("options") or {}}, ends


def fluid(th: Any, states: list[dict[str, Any]], unit: str) -> Fluid:
    """Mass flow and properties at the mean temperature and pressure of `states`."""
    from ..adapters.reference import _side_fluid

    zs = mole_fractions(th, states[0])
    T, P = (sum(s[k]["value"] for s in states) / len(states) for k in ("temperature", "pressure"))
    try:
        found, _ = _side_fluid(th, SimpleNamespace(zs=zs, F=states[0]["molar_flow"]["value"]), T, P)
    except (ValueError, TypeError) as exc:
        raise Problem("missing_transport_properties", target=unit) from exc
    return found


def exchanger(doc: dict[str, Any], name: Any, single_phase: bool = True) -> SolvedExchanger:
    from ..adapters.reference import _zone_ua
    from ..heat_equipment import _process_curve

    unit, ends = ends_of(doc, name, "heat_exchanger", PORTS)
    if single_phase:
        for side in ("hot", "cold"):
            if changes_phase(ends[f"{side}_in"], ends[f"{side}_out"]):
                raise Problem(f"exchanger_phase_change_{side}")
    try:
        _, qs, t_hot = _process_curve(doc, ends["hot_in"], ends["hot_out"])
        _, _, t_cold = _process_curve(doc, ends["cold_out"], ends["cold_in"])
    except DiagramError as exc:
        raise Problem(exc.code, **exc.params) from exc
    ua, _, _ = _zone_ua(qs, t_hot, t_cold)
    if not math.isfinite(ua):
        raise Problem("exchanger_cross")
    th = thermo_of(doc)
    return SolvedExchanger(str(name), abs(float(unit["duty"]["value"])), ua,
                           (fluid(th, [ends["hot_in"], ends["hot_out"]], str(name)), fluid(th, [ends["cold_in"], ends["cold_out"]], str(name))),
                           unit["options"].get("flow") == "co_current", ends)


STREAM_FIELDS = ("mass_flow", "inlet_temperature", "outlet_temperature", "density", "specific_heat", "viscosity", "conductivity")


def typed_exchanger(request: dict[str, Any]) -> SolvedExchanger:
    """Two single-phase streams given by the user, counter-current. Of the four end temperatures one outlet
    can be left out; the heat balance gives it. If all four are given, the duty is that of the hot stream."""
    from ..adapters.reference import _lmtd

    sides = []
    for name in ("hot", "cold"):
        side = request.get(name)
        if not isinstance(side, dict):
            raise Problem("missing_spec", spec=name)
        known(side, STREAM_FIELDS)
        given = {k: number(side, k) for k in STREAM_FIELDS if k != "outlet_temperature"}
        given["outlet_temperature"] = number(side, "outlet_temperature") if side.get("outlet_temperature") is not None else None
        sides.append(given)
    hot, cold = sides
    c_hot, c_cold = (s["mass_flow"] * s["specific_heat"] for s in sides)
    if hot["outlet_temperature"] is not None:
        duty = c_hot * (hot["inlet_temperature"] - hot["outlet_temperature"])
        if cold["outlet_temperature"] is None:
            cold["outlet_temperature"] = cold["inlet_temperature"] + duty / c_cold
    elif cold["outlet_temperature"] is not None:
        duty = c_cold * (cold["outlet_temperature"] - cold["inlet_temperature"])
        hot["outlet_temperature"] = hot["inlet_temperature"] - duty / c_hot
    else:
        raise Problem("missing_spec", spec="outlet_temperature")
    warm, cool = hot["inlet_temperature"] - cold["outlet_temperature"], hot["outlet_temperature"] - cold["inlet_temperature"]
    if duty <= 0 or min(warm, cool) <= 0:
        raise Problem("exchanger_cross")
    fluids = tuple(Fluid(s["mass_flow"], s["density"], s["specific_heat"], s["viscosity"], s["conductivity"]) for s in sides)
    return SolvedExchanger(None, duty, duty / _lmtd(warm, cool), fluids, False, {})
