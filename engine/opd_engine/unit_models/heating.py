"""Units of the heat group: the fired heater (T431)."""

from __future__ import annotations

from typing import Any

from ..calc.core import Problem
from ..diagrams import DiagramError
from . import WARNINGS


def fired_heater(u, v: dict[str, Any], inlets, outs, th, fs):
    """The heater's balance on the process side; fuel, air and flue gas from `heat_equipment` (complete combustion,
    stack loss and casing loss). The duty is the heat the process takes; fuel and flue gas are not flowsheet streams."""
    from ..adapters.reference import _solve_heater, _ZERO_FLOW
    from ..heat_equipment import _fired_heater

    feed = inlets["in"]
    if feed.F <= _ZERO_FLOW:
        raise Problem("fired_heater_duty")
    outlets, results = _solve_heater(u, inlets, outs, th, fs)
    request = {name: v[name] for name in ("fuel", "excess_air", "stack_temperature", "heat_loss")}
    try:
        fire = _fired_heater(u.id, results["duty"]["value"], {"temperature": {"value": feed.T}}, {**request, "air_temperature": v["combustion_air_temperature"]})
    except DiagramError as exc:
        raise Problem(exc.code, **exc.params) from exc
    values = {k: q for k, q in fire["values"].items() if k != "air_flow"}
    values["combustion_air_flow"] = fire["values"]["air_flow"]
    return outlets, {**values, **results, WARNINGS: fire["issues"]}
