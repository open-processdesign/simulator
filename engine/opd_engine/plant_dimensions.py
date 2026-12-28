"""Outer dimensions of the equipment for the concept drawing in three dimensions (T1541, D945).

`plant_dimensions(doc, request)` collects what is known about the size of every unit. It calculates no new design: diameters, areas and
volumes come from the results of the unit, from its inputs and from the size column of the cost estimate (`costing.py`). What a drawing
needs beyond that is filled in and marked, so that nobody takes it for a result.

Each dimension is {"value", "unit", "source", "basis"} in SI units:

- `source`: `calculated` (a result, or follows from known dimensions alone), `entered` (an input of the user) or `schematic` (an
  assumption for the drawing). One schematic dimension makes everything that is derived from it schematic.
- `basis`: how it was obtained, a key for the text on the screen:
    `result`, `input`           the unit itself
    `cost_estimate`             the size of the cost estimate, with its utility and its heat transfer coefficient
    `geometry`                  from the other dimensions of the same item
    `stages`                    known stages, and a height of 0.6 m for each
    `ends`                      height of the internals, and 4 m for both ends as in the cost estimate
    `proportion`                from a known volume or area and assumed proportions
    `typical`                   nothing is known; one fixed size for this shape, whatever the flow

Assumed proportions: a vessel of known volume is three diameters high, as in the cost estimate. A tube bundle of known area has tubes of
19.05 mm on a triangular pitch of 25.4 mm and a shell five diameters long; 85 % of the cross-section holds tubes. These serve the drawing.

A unit is one main item with `parts` beside it, such as the condenser of a column. `count` is the number of equal items.
Not a layout and not for construction.
"""

from __future__ import annotations

import math
from typing import Any

from .diagrams import DiagramError, _issue
from .adapter import Severity

STAGE_HEIGHT, END_HEIGHT = 0.6, 4.0
#: Pipe of a stream whose diameter nobody has given.
LINE = 0.15
TUBE, PITCH, FILLED, SLENDER = 0.01905, 0.0254, 0.85, 5.0
_RANK = ("calculated", "entered", "schematic")

#: Shape of every kind of unit, and the fixed size (m) that is drawn while nothing is known.
SHAPES: dict[str, tuple[str, dict[str, float]]] = {
    **dict.fromkeys(("feed", "product"), ("terminal", {"diameter": 0.3, "height": 1.2})),
    **dict.fromkeys(("mixer", "splitter", "line_manifold"), ("tee", {"diameter": 0.3, "length": 0.9})),
    **dict.fromkeys(("valve", "rated_valve"), ("valve", {"diameter": 0.2, "length": 0.6})),
    "pipe": ("pipe", {"diameter": 0.2, "length": 3.0}),
    **dict.fromkeys(("flash", "component_splitter", "freeze_out_drum"), ("vertical_vessel", {"diameter": 1.2, "height": 3.6})),
    **dict.fromkeys(("decanter", "three_phase_flash"), ("horizontal_vessel", {"diameter": 1.2, "length": 3.6})),
    **dict.fromkeys(("shortcut_column", "distillation_column", "absorber", "stripper", "liquid_liquid_extractor", "stage_column",
                     "rate_based_column", "reactive_column"), ("column", {"diameter": 1.2})),
    **dict.fromkeys(("heater", "heat_exchanger"), ("exchanger", {"diameter": 0.6, "length": 3.0})),
    "multistream_exchanger": ("box", {"width": 1.2, "length": 3.0, "height": 1.2}),
    "air_cooler": ("air_cooler", {"width": 3.0, "length": 6.0, "height": 3.5}),
    "fired_heater": ("fired_heater", {"width": 3.0, "length": 5.0, "height": 6.0}),
    **dict.fromkeys(("pump", "rated_pump"), ("pump", {"width": 0.5, "length": 1.4, "height": 0.7})),
    **dict.fromkeys(("compressor", "polytropic_compressor", "multistage_compressor", "rated_compressor"),
                    ("compressor", {"width": 1.4, "length": 3.6, "height": 1.6})),
    "expander": ("turbine", {"width": 1.4, "length": 3.6, "height": 1.6}),
    **dict.fromkeys(("conversion_reactor", "equilibrium_reactor", "gibbs_reactor", "yield_reactor"), ("reactor", {"diameter": 1.5, "height": 4.5})),
    **dict.fromkeys(("cstr", "gas_liquid_reactor"), ("stirred_tank", {"diameter": 1.5, "height": 4.5})),
    "pfr": ("tubular_reactor", {"diameter": 1.5, "height": 4.5}),
    **dict.fromkeys(("packed_bed_reactor", "trickle_bed_reactor", "fluidised_bed_reactor"), ("bed", {"diameter": 1.5, "height": 4.5})),
    "adsorption_beds": ("bed", {"diameter": 1.5, "height": 4.5}),
    **dict.fromkeys(("evaporator", "multi_effect_evaporator"), ("evaporator", {"diameter": 1.5, "height": 4.5})),
    **dict.fromkeys(("crystallizer", "solution_crystallizer"), ("crystallizer", {"diameter": 1.5, "height": 4.5})),
    "filter": ("filter", {"diameter": 1.5, "length": 2.5}),
    **dict.fromkeys(("gas_cyclone", "hydrocyclone"), ("cyclone", {"diameter": 0.8})),
    **dict.fromkeys(("bag_filter", "electrostatic_precipitator"), ("dust_filter", {"width": 2.5, "length": 3.5, "height": 5.0})),
    "sedimenting_centrifuge": ("centrifuge", {"diameter": 0.8, "length": 2.0}),
    **dict.fromkeys(("thickener", "washing_thickeners"), ("thickener", {"diameter": 6.0, "height": 2.5})),
    **dict.fromkeys(("gas_membrane", "reverse_osmosis"), ("membrane", {"width": 1.2, "length": 3.5, "height": 2.0})),
    "crusher": ("crusher", {"width": 1.8, "length": 2.2, "height": 2.4}),
    "ball_mill": ("drum", {"diameter": 1.8, "length": 3.5}),
    "rotary_dryer": ("drum", {"diameter": 1.5, "length": 9.0}),
    "screen": ("screen", {"width": 1.5, "length": 3.0, "height": 1.8}),
    "tunnel_dryer": ("tunnel", {"width": 2.0, "length": 9.0, "height": 2.4}),
    "batch_dryer": ("tunnel", {"width": 2.0, "length": 2.5, "height": 2.4}),
}
NEUTRAL = ("box", {"width": 1.5, "length": 1.5, "height": 1.5})
_KETTLE = {"diameter": 0.8, "length": 3.0}

Dim = dict[str, Any]


def _dim(value: float, unit: str, source: str, basis: str) -> Dim:
    return {"value": value, "unit": unit, "source": source, "basis": basis}


def _derived(value: float, unit: str, *parents: Dim) -> Dim:
    """Schematic as soon as one of its parents is; else calculated, also from inputs alone."""
    return _dim(value, unit, "schematic" if any(p["source"] == "schematic" for p in parents) else "calculated", "geometry")


def _cylinder(dims: dict[str, Dim]) -> dict[str, Dim]:
    """Adds the volume of a cylinder where it is missing."""
    D, L = dims.get("diameter"), dims.get("height") or dims.get("length")
    if D and L and "volume" not in dims:
        dims["volume"] = _derived(math.pi / 4 * D["value"] ** 2 * L["value"], "m3", D, L)
    return dims


def vessel_of(volume: Dim) -> dict[str, Dim]:
    """Diameter and height of an upright vessel three diameters high."""
    diameter = (4 * volume["value"] / (3 * math.pi)) ** (1 / 3)
    return {"diameter": _dim(diameter, "m", "schematic", "proportion"), "height": _dim(3 * diameter, "m", "schematic", "proportion"), "volume": volume}


def bundle_of(area: Dim) -> dict[str, Dim]:
    """Shell and tubes that offer the area, with the assumed proportions of the module text."""
    per_section = FILLED * math.pi / 4 / (math.sqrt(3) / 2 * PITCH**2)  # tubes in a shell of 1 m
    diameter = (area["value"] / (per_section * math.pi * TUBE * SLENDER)) ** (1 / 3)
    guess = lambda value, unit="m": _dim(value, unit, "schematic", "proportion")
    return {"diameter": guess(diameter), "length": guess(SLENDER * diameter), "area": area, "tubes": guess(max(1, round(per_section * diameter**2)), "1")}


class _Unit:
    def __init__(self, unit: dict[str, Any], results: dict[str, Any], rows: list[dict[str, Any]]) -> None:
        self.unit, self.results, self.rows = unit, results, rows
        self.options = unit.get("options") or {}

    def spec(self, name: str) -> Dim | None:
        found = (self.unit.get("specs") or {}).get(name) or {}
        return self.known(found, "entered", "input")

    def result(self, name: str) -> Dim | None:
        return self.known(self.results.get(name) or {}, "calculated", "result")

    @staticmethod
    def known(found: dict[str, Any], source: str, basis: str) -> Dim | None:
        value = found.get("value")
        if not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
            return None
        return _dim(float(value), found.get("unit") or "1", source, basis)

    def either(self, result: str | None, spec: str | None = None) -> Dim | None:
        """An input that the results repeat stays an input."""
        return (self.spec(spec) if spec else None) or (self.result(result) if result else None)

    def priced(self, kind: str) -> tuple[Dim, int] | None:
        row = next((r for r in self.rows if r["equipment"] == kind), None)
        return (_dim(row["size"]["value"], row["size"]["unit"], "calculated", "cost_estimate"), row["items"]) if row else None

    # ------------------------------------------------------------------ kinds

    def column(self) -> dict[str, Any]:
        kind = self.unit["type"]
        dims: dict[str, Dim] = {}
        D = self.either("column_diameter", "column_diameter")
        dims["diameter"] = D or _dim(SHAPES[kind][1]["diameter"], "m", "schematic", "typical")
        trays, active = self.result("column_actual_trays"), self.result("column_active_height")
        stages = self.either("stages", "number_of_stages")
        if trays:
            dims["trays"] = trays
        if not active and stages:
            count = stages["value"]
            outside = 0  # stages of the condenser and the reboiler are not in the shell
            if kind in ("distillation_column", "shortcut_column"):
                outside = 2 if kind == "distillation_column" else 1
            elif kind in ("stage_column", "reactive_column", "rate_based_column"):
                outside = (self.options.get("condenser", "none") != "none") + (self.options.get("reboiler", "none") != "none")
            count = max(1, math.ceil(count - outside - 1e-9))
            each = self.spec("stage_packing_height" if self.packed() else "tray_spacing")
            if not trays:  # theoretical stages, so no tray count of a design
                dims["stages"] = {**stages, "value": count, **({"source": "calculated", "basis": "geometry"} if outside else {})}
            active = _derived(count * each["value"], "m", each) if each else _dim(count * STAGE_HEIGHT, "m", "schematic", "stages")
        dims["active_height"] = active or _dim(10 * STAGE_HEIGHT, "m", "schematic", "typical")
        dims["height"] = _dim(dims["active_height"]["value"] + END_HEIGHT, "m", "schematic", "ends")
        out: dict[str, Any] = {"dimensions": _cylinder(dims), "packed": self.packed(), "parts": []}
        condenser, reboiler = self.priced("fixed_tube_sheet"), self.priced("kettle_reboiler")
        for role, found, shape, plain in (("condenser", condenser, "exchanger", SHAPES["heat_exchanger"][1]), ("reboiler", reboiler, "kettle", _KETTLE)):
            heater = self.priced("fired_heater") if role == "reboiler" else None
            if found:
                area, count = found
                out["parts"].append({"role": role, "shape": shape, "count": count, "dimensions": bundle_of(area)})
            elif heater:
                out["parts"].append({"role": role, "shape": "fired_heater", "count": heater[1], "dimensions": self.typical(SHAPES["fired_heater"][1])})
            elif self.has(role):
                out["parts"].append({"role": role, "shape": shape, "count": 1, "dimensions": self.typical(plain)})
        return out

    def packed(self) -> bool:
        given = (self.options.get("column_internals"), self.options.get("pressure_profile"))
        return "packing" in given or self.options.get("internals") in ("random", "structured")

    def has(self, role: str) -> bool:
        if self.unit["type"] in ("distillation_column", "shortcut_column"):
            return True
        return self.unit["type"] in ("stage_column", "reactive_column", "rate_based_column") and self.options.get(role, "none") != "none"

    def exchanger(self) -> dict[str, Any]:
        geometry = self.options.get("geometry")
        entered = lambda name, unit="m": self.known({"value": (geometry or {}).get(name), "unit": unit}, "entered", "input")
        area = self.result("area")
        if isinstance(geometry, dict) and geometry.get("type") in ("plate", "double_pipe"):
            typical = {"width": 0.6, "length": 1.2, "height": 1.6} if geometry["type"] == "plate" else {"diameter": 0.3, "length": 4.0}
            return {"shape": "plate" if geometry["type"] == "plate" else "exchanger", "dimensions": {**self.typical(typical), **({"area": area} if area else {})}}
        shell, tube = entered("shell_inner_diameter"), entered("tube_length")
        if shell and tube:
            tubes, outer = entered("tube_count", "1"), entered("tube_outer_diameter")
            dims = {"diameter": shell, "length": tube}
            if tubes:
                dims["tubes"] = tubes
            if area or (tubes and outer):
                dims["area"] = area or _derived(math.pi * outer["value"] * tube["value"] * tubes["value"], "m2", outer, tube, tubes)
            return {"dimensions": _cylinder(dims)}
        found = self.priced("fixed_tube_sheet")
        if found:
            size, count = found
            return {"dimensions": _cylinder(bundle_of({**size, "basis": "result"} if area and count == 1 else size)), "count": count}
        fired = self.priced("fired_heater")
        if fired:
            return {"shape": "fired_heater", "dimensions": self.typical(SHAPES["fired_heater"][1]), "count": fired[1]}
        return {"dimensions": _cylinder({**bundle_of(area)} if area else self.typical(SHAPES["heat_exchanger"][1]))}

    def machine(self) -> dict[str, Any]:
        out: dict[str, Any] = {"dimensions": self.typical(SHAPES[self.unit["type"]][1])}
        rows = [r for r in self.rows if r["equipment"] in ("centrifugal_pump", "centrifugal_compressor", "axial_gas_turbine")]
        if rows:
            out["count"] = rows[0]["items"]
        cooler = self.priced("fixed_tube_sheet")
        if cooler:
            out["parts"] = [{"role": "intercooler", "shape": "exchanger", "count": cooler[1], "dimensions": bundle_of(cooler[0])}]
        return out

    def typical(self, sizes: dict[str, float]) -> dict[str, Dim]:
        return _cylinder({name: _dim(value, "m", "schematic", "typical") for name, value in sizes.items()})

    def other(self) -> dict[str, Any]:
        """Units whose dimensions are read one by one; whatever is missing is filled with the fixed size."""
        kind, found = self.unit["type"], {}
        plain = SHAPES.get(kind, NEUTRAL)[1]
        long = "height" if "height" in plain else "length"
        count = self.spec("count") or self.spec("beds")
        volume = self.either("volume", "volume") or self.spec("liquid_volume") or self.result("crystallizer_volume")
        pairs: dict[str, Dim | None] = {
            "diameter": self.either("vessel_diameter") or self.either("equipment_diameter", "bed_diameter") or self.spec("cyclone_diameter")
            or self.spec("thickener_diameter") or self.spec("dryer_diameter") or self.spec("pipe_diameter") or self.spec("valve_diameter")
            or self.spec("valve_size"),
            long: self.either("vessel_height") or self.spec("bed_length") or self.spec("bed_height") or self.either("equipment_length", "dryer_length")
            or self.result("bed_length") or self.spec("bowl_length") or self.spec("pipe_length"),
            "area": self.either("membrane_area", "membrane_area") or self.result("filter_area") or self.spec("collecting_area")
            or self.result("collecting_area") or self.result("effect_area") or self.result("drying_surface") or self.result("thickener_area"),
        }
        if kind == "sedimenting_centrifuge" and (radius := self.spec("outer_radius")):
            pairs["diameter"] = _derived(2 * radius["value"], "m", radius)
        if kind == "air_cooler":
            pairs = {"width": self.either("width", "bundle_width"), "area": self.result("area"), "tubes": self.result("tubes")}
        if kind == "packed_bed_reactor" and (tubes := self.spec("tubes")) and tubes["value"] > 1:
            # Diameter and length belong to one tube of many.
            tube, length = pairs["diameter"], pairs[long]
            if tube and length:
                shell = math.sqrt(tubes["value"] * math.sqrt(3) / 2 * (1.25 * tube["value"]) ** 2 / (FILLED * math.pi / 4))
                return {"dimensions": {"diameter": _dim(shell, "m", "schematic", "proportion"), "height": length, "tubes": tubes, "tube_diameter": tube,
                                       "volume": _derived(math.pi / 4 * tube["value"] ** 2 * length["value"] * tubes["value"], "m3", tube, length, tubes)}}
        found = {name: dim for name, dim in pairs.items() if dim}
        if volume and "diameter" in plain and "diameter" not in found and long not in found:
            shape = vessel_of(volume)
            found |= {"diameter": shape["diameter"], long: shape["height"], "volume": volume}
        elif volume:
            found["volume"] = volume
        if kind in ("gas_cyclone", "hydrocyclone") and long not in found:
            D = found.get("diameter") or _dim(plain["diameter"], "m", "schematic", "typical")
            found["height"] = _dim(4 * D["value"], "m", "schematic", "proportion")  # body and cone of the common high-efficiency forms
        dims = {**self.typical(plain), **found}
        if "volume" not in found:
            dims.pop("volume", None)
        out: dict[str, Any] = {"dimensions": _cylinder(dims) if kind not in ("valve", "rated_valve", "feed", "product", "mixer", "splitter", "line_manifold") else dims}
        if count:
            out["count"] = round(count["value"])
        if kind == "adsorption_beds":
            out["count"] = round((self.spec("beds") or {"value": 1})["value"] + (self.spec("regenerating_beds") or {"value": 1})["value"])
        if kind == "multi_effect_evaporator":
            out["count"] = round((self.spec("effects") or {"value": 3})["value"])
        if kind == "washing_thickeners":
            out["count"] = round((self.spec("wash_stages") or {"value": 3})["value"])
        return out

    def run(self) -> dict[str, Any]:
        kind = self.unit["type"]
        shape = SHAPES.get(kind, NEUTRAL)[0]
        answer = (self.column if shape == "column" else self.exchanger if kind in ("heater", "heat_exchanger")
                  else self.machine if shape in ("pump", "compressor", "turbine") else self.other)()
        return {"unit": self.unit["id"], "type": kind, "shape": shape, "count": 1, "parts": [], **answer}


def _lines(doc: dict[str, Any], units: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Diameter of the pipe of every stream (T1546): that of the pipe unit or manifold branch at one of its ends, else a fixed size, marked."""
    out = []
    for s in doc.get("streams", []):
        found = None
        for end in ("from", "to"):
            port, unit = s[end].get("port"), units.get(s[end]["unit"]) or {}
            name = "pipe_diameter" if unit.get("type") == "pipe" else f"line_diameter_{port}" if unit.get("type") == "line_manifold" else None
            found = found or (name and _Unit.known((unit.get("specs") or {}).get(name) or {}, "entered", "input"))
        out.append({"stream": s["id"], "diameter": found or _dim(LINE, "m", "schematic", "typical")})
    return out


def plant_dimensions(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Shape and dimensions of every unit; without results only inputs and fixed sizes. Never raises for bad input."""
    from .costing import costing

    units = [u for u in doc.get("units", []) if isinstance(u, dict)]
    results = doc.get("results") or {}
    solved = bool(results.get("converged") and results.get("units"))
    rows: list[dict[str, Any]] = costing(doc, {})["equipment"] if solved else []
    try:
        items = [_Unit(u, (results.get("units") or {}).get(u["id"]) or {} if solved else {}, [r for r in rows if r["unit"] == u["id"]]).run() for u in units]
    except DiagramError as exc:
        return {"ok": False, "solved": solved, "plant_items": [], "issues": [_issue(Severity.ERROR, exc.code, **exc.params)]}
    return {"ok": True, "solved": solved, "plant_items": items, "plant_lines": _lines(doc, {u["id"]: u for u in units}), "issues": []}
