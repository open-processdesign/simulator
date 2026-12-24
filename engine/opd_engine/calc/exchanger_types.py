"""Geometry types of the flowsheet's heat exchanger beside the shell-and-tube bundle (T418).

`options.geometry` without a `type`, or with "shell_tube", is the bundle of `adapters/hx_geometry.py`.
Every other type is a class with

- `area`: the area U refers to, m²; `tube_passes`: 1, because these types run counter- or co-current;
- `rate(hot, cold)`: {"u", "hot", "cold", "issues"}, where a side has h, velocity, reynolds and
  pressure_drop. The fluids are at the mean temperature and pressure of their side.

`check` returns the names of bad fields for the input check, `parse` the object.
"""

from __future__ import annotations

from typing import Any, Callable

from .core import Problem, known
from .double_pipe import FIELDS as DOUBLE_PIPE, geometry as double_pipe

TYPES: dict[str, tuple[Callable[[dict[str, Any]], Any], tuple[str, ...]]] = {
    "double_pipe": (double_pipe, (*DOUBLE_PIPE, "tube_side", "hairpins", "branches")),
}


def is_typed(geometry: Any) -> bool:
    return isinstance(geometry, dict) and geometry.get("type", "shell_tube") != "shell_tube"


def parse(geometry: dict[str, Any]) -> Any:
    kind = geometry["type"]
    if kind not in TYPES:
        raise Problem("invalid_option", option="type")
    build, names = TYPES[kind]
    given = {k: v for k, v in geometry.items() if k != "type"}
    known(given, names)
    return build(given)


def check(geometry: dict[str, Any]) -> list[str]:
    try:
        parse(geometry)
    except Problem as exc:
        return [str(exc.params.get("spec") or exc.params.get("option") or exc.code)]
    return []


def results(rated: dict[str, Any], area: float, ua: float) -> dict[str, dict[str, Any]]:
    """Unit results of a typed geometry; `ua` is what the heat curves need."""
    units = {"h": "W/m2/K", "velocity": "m/s", "reynolds": "1", "pressure_drop": "Pa"}
    return {
        "area": {"value": area, "unit": "m2"}, "u_overall": {"value": rated["u"], "unit": "W/m2/K"},
        "overdesign": {"value": rated["u"] * area / ua - 1, "unit": "1"},
        **{f"{name}_{side}": {"value": rated[side][name], "unit": unit} for name, unit in units.items() for side in ("hot", "cold")},
    }
