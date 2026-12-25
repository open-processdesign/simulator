"""Calculators and equipment models that share one entry point, one input check and one answer shape.

`run(tool, doc, request)` calls the function that `TOOLS` names. A tool takes the document (or None)
and its request, all in SI, and returns `core.answer(...)`; it raises `core.Problem` for input it
cannot use. New tools need only a line here, not a function in `runtime.py` (D500).
"""

from __future__ import annotations

import math
from importlib import import_module
from typing import Any

from ..adapter import Issue, Severity
from .core import Problem, issue

TOOLS: dict[str, str] = {  # name: "module:function"
    "polymer_solution": "polymer:polymer_solution",
    "double_pipe": "double_pipe:double_pipe",
    "phase_change": "phase_change:phase_change",
    "reboiler": "reboiler:reboiler",
    "polymerization": "polymerization:polymerization",
    "network_fit": "network_fit:network_fit",
    "property_fit": "property_fit:property_fit",
    "pressure_network": "pressure_network:pressure_network",
    "pipe_transient": "pipe_transient:pipe_transient",
    "flow_meter": "flow_meter:flow_meter",
    "steam_ejector": "steam_ejector:steam_ejector",
    "adsorption_mixture": "adsorption:adsorption_mixture",
    "filter_cycle": "filter_cycle:filter_cycle",
    "equipment_price": "equipment_price:equipment_price",
    "operating_cost": "operating_cost:operating_cost",
    "economic_risk": "economic_risk:economic_risk",
    "methane_hydrate": "methane_hydrate:methane_hydrate",
    "gas_hydrate": "gas_hydrate:gas_hydrate",
    "batch_rectifier": "batch_rectifier:batch_rectifier",
    "batch_cycle": "batch_rectifier:batch_cycle",
    "relief_flow": "relief:relief_flow",
    "relief_rating": "relief:relief_rating",
    "rupture_disk": "relief:rupture_disk",
    "flare_header": "relief:flare_header",
    "blowdown": "blowdown:blowdown",
    "amine_sweetening": "acid_gas:amine_sweetening",
    "sour_water": "acid_gas:sour_water",
    "glycol_drying": "glycol:glycol_drying",
    "solid_flash": "solid_flash:solid_flash",
    "electrolyte_fit": "electrolyte_fit:electrolyte_fit",
    "electrolyte_flash": "electrolyte_flash:electrolyte_flash",
}


def _finite(value: Any) -> Any:
    """The same value with None for numbers JSON cannot hold."""
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {k: _finite(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_finite(v) for v in value]
    return value


def run(tool: str, doc: dict[str, Any] | None, request: Any) -> dict[str, Any]:
    """Answer with `ok` and `issues`; never raises for bad input."""
    unit = request.get("unit") if isinstance(request, dict) and isinstance(request.get("unit"), str) else None

    def failed(code: str, **params: Any) -> dict[str, Any]:
        found: Issue = issue(Severity.ERROR, code, unit, **{"target": unit or tool, **params})
        return {"ok": False, "issues": [found], "values": {}}

    if tool not in TOOLS:
        return failed("invalid_option", option=str(tool))
    if not isinstance(request, dict):
        return failed("invalid_option", option="request")
    module, function = TOOLS[tool].split(":")
    try:
        return _finite(getattr(import_module(f".{module}", __package__), function)(doc or {}, request))
    except Problem as exc:
        return failed(exc.code, **exc.params)
    except (ArithmeticError, ValueError, TypeError) as exc:
        return failed("calculation_failed", detail=f"{type(exc).__name__}: {exc}")
