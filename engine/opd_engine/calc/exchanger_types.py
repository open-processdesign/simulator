"""Geometry types of the flowsheet's heat exchanger beside the shell-and-tube bundle (T418).

`options.geometry` without a `type`, or with "shell_tube", is the bundle of `adapters/hx_geometry.py`.
Every other type is a class with

- `area`: the area U refers to, m²; `tube_passes`: 1 for a type that runs counter- or co-current;
- `rate(hot, cold)`: {"u", "hot", "cold", "issues"}, where a side has h, velocity, reynolds and
  pressure_drop. The fluids are at the mean temperature and pressure of their side.

`check` returns the names of bad fields for the input check, `parse` the object.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from ..adapters.hx_geometry import Fluid, Geometry, overall_u, tube_side
from .core import Problem, known, number, warning
from .double_pipe import FIELDS as DOUBLE_PIPE, geometry as double_pipe


@dataclass
class PlatePack:
    """Gasketed chevron plates in one pass (T422); the equations are those of `plate_exchanger.py` (T209)."""

    settings: dict[str, float]
    plates: int

    type = "plate"
    tube_passes = 1

    @property
    def area(self) -> float:
        s = self.settings
        return (self.plates - 2) * s["plate_width"] * s["plate_length"] * s["enlargement"]

    def rate(self, hot: Fluid, cold: Fluid) -> dict[str, Any]:
        from ..plate_exchanger import channels, side

        s = self.settings
        sides = dict(zip(("hot", "cold"), (side(f, n, s) for f, n in zip((hot, cold), channels(self.plates)))))
        for r in sides.values():
            r["reynolds"] = r["re"]
        u = 1 / (1 / sides["hot"]["h"] + s["fouling_hot"] + s["plate_thickness"] / s["wall_conductivity"] + s["fouling_cold"]
                 + 1 / sides["cold"]["h"])
        issues = [warning(f"plate_exchanger_reynolds_{name}", value=round(r["re"])) for name, r in sides.items() if not 200 <= r["re"] <= 10000]
        return {"u": u, **sides, "issues": issues}


PLATE = ("plate_width", "plate_length", "chevron_angle", "corrugation_depth", "corrugation_pitch", "plate_thickness",
         "wall_conductivity", "port_diameter", "fouling_hot", "fouling_cold")


def plate(request: dict[str, Any]) -> PlatePack:
    from ..diagrams import DiagramError
    from ..plate_exchanger import _MAX_PLATES, _settings

    plates = int(number(request, "plates", low=3, high=_MAX_PLATES, closed=True, whole=True))
    try:
        return PlatePack(_settings({k: v for k, v in request.items() if k != "plates"}), plates)
    except DiagramError as exc:
        raise Problem(exc.code, **exc.params) from exc


@dataclass
class BellDelaware:
    """Shell and tubes with the leakage and bypass streams of `shell_tube.py` (T208, T423).

    The areas follow from the baffle cut and the clearances, and both the film coefficient and the pressure
    drop of the shell have Bell's corrections. In the tubes: `hx_geometry.tube_side`."""

    geometry: dict[str, Any]
    tubes: Geometry

    type = "bell_delaware"

    @property
    def area(self) -> float:
        return self.tubes.area

    @property
    def tube_passes(self) -> int:
        return self.tubes.tube_passes

    def rate(self, hot: Fluid, cold: Fluid) -> dict[str, Any]:
        from ..diagrams import DiagramError
        from ..shell_tube import _calculate

        inner, outer = (hot, cold) if self.tubes.tube_side == "hot" else (cold, hot)
        tube = tube_side(inner, self.tubes, heating=self.tubes.tube_side == "cold")
        fluid = {"mass_flow": outer.m, "density": outer.rho, "viscosity": outer.mu, "heat_capacity": outer.cp, "conductivity": outer.k}
        try:
            found = _calculate({"geometry": self.geometry, "shell_fluid": fluid, "tube_fluid_density": inner.rho})
        except DiagramError as exc:
            raise Problem(exc.code, **exc.params) from exc
        shell = {name: found["values"][name]["value"] for name in ("h", "velocity", "reynolds", "pressure_drop")}
        hot_side, cold_side = (tube, shell) if self.tubes.tube_side == "hot" else (shell, tube)
        return {"u": overall_u(self.tubes, tube["h"], shell["h"]), "hot": hot_side, "cold": cold_side,
                "issues": [warning(i.code, **{k: v for k, v in i.params.items() if k != "target"}) for i in found["issues"]]}


_BUNDLE = ("shell_inner_diameter", "tube_outer_diameter", "tube_inner_diameter", "tube_count", "tube_length", "pitch", "baffle_spacing", "layout",
           "baffle_cut", "bundle_clearance", "shell_baffle_clearance", "tube_baffle_clearance", "seal_strips")
_TUBES = ("tube_passes", "tube_side", "wall_conductivity", "fouling_tube", "fouling_shell")


def bell_delaware(request: dict[str, Any]) -> BellDelaware:
    from ..adapters import hx_geometry
    from ..diagrams import DiagramError
    from ..shell_tube import _calculate

    tubes = {k: request[k] for k in (*hx_geometry.FIELDS, *hx_geometry.OPTIONAL) if k != "bell" and request.get(k) is not None}
    bad = hx_geometry.check({"tube_passes": 1, **tubes})
    if bad:
        raise Problem("invalid_option", option=bad[0])
    bundle = {k: request[k] for k in _BUNDLE if request.get(k) is not None}
    # The clearances and the baffle cut are checked with any fluid, so that a bad one is named before the run.
    trial = {"mass_flow": 1.0, "density": 1000.0, "viscosity": 1e-3, "heat_capacity": 4000.0, "conductivity": 0.6}
    try:
        _calculate({"geometry": bundle, "shell_fluid": trial})
    except (DiagramError, TypeError) as exc:
        raise Problem("invalid_option", option=getattr(exc, "params", {}).get("spec", "geometry")) from exc
    return BellDelaware(bundle, hx_geometry.parse({"tube_passes": 1, **tubes}))

TYPES: dict[str, tuple[Callable[[dict[str, Any]], Any], tuple[str, ...]]] = {
    "double_pipe": (double_pipe, (*DOUBLE_PIPE, "tube_side", "hairpins", "branches")),
    "plate": (plate, (*PLATE, "plates")),
    "bell_delaware": (bell_delaware, (*_BUNDLE, *_TUBES)),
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


def results(rated: dict[str, Any], area: float, ua: float, f: float = 1.0) -> dict[str, dict[str, Any]]:
    """Unit results of a typed geometry; `ua` is what the heat curves need."""
    units = {"h": "W/m2/K", "velocity": "m/s", "reynolds": "1", "pressure_drop": "Pa"}
    return {
        "area": {"value": area, "unit": "m2"}, "u_overall": {"value": rated["u"], "unit": "W/m2/K"},
        "overdesign": {"value": rated["u"] * area * f / ua - 1, "unit": "1"},
        "f_correction": {"value": f, "unit": "1"},
        **{f"{name}_{side}": {"value": rated[side][name], "unit": unit} for name, unit in units.items() for side in ("hot", "cold")},
    }
