"""Flowsheet units described as data (D502).

`MODELS` names each unit type with its ports, specifications and options. The reference adapter checks the
unit from this description and calls its solver, so a new unit needs a module here, one line in
`UnitType` and the schema, and its description in `web/src/flowsheet/models`.

A solver is `solve(u, v, inlets, outs, th, fs) -> (outlets, results)` with `v` the specifications and
options of the unit (SI numbers, defaults filled in, None where an optional one is missing). It raises
`calc.core.Problem` for input it cannot use; `results[WARNINGS]` can hold a list of issues.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from importlib import import_module
from typing import Any

from ..calc.core import Problem

WARNINGS = "__warnings__"  # the key of the reference adapter


@dataclass(frozen=True)
class Spec:
    unit: str
    default: float | None = None
    low: float = -math.inf
    high: float = math.inf
    above: bool = False  # `low` itself is not allowed
    whole: bool = False
    required: bool = False

    def allows(self, value: float) -> bool:
        return (math.isfinite(value) and self.low <= value <= self.high and not (self.above and value == self.low)
                and not (self.whole and value != int(value)))


def positive(unit: str, default: float | None = None, high: float = math.inf, required: bool = False, whole: bool = False) -> Spec:
    return Spec(unit, default, 0.0, high, above=True, required=required, whole=whole)


def share(default: float | None = None, required: bool = False, low: float = 0.0, high: float = 1.0) -> Spec:
    return Spec("1", default, low, high, required=required)


@dataclass(frozen=True)
class UnitModel:
    inlets: tuple[str, ...]
    outlets: tuple[str, ...]
    solve: str  # "module:function" in this package
    specs: dict[str, Spec]
    one_of: tuple[tuple[tuple[str, ...], bool], ...] = ()  # (names, required): at most one of them, or exactly one
    options: dict[str, tuple[str, ...]] = field(default_factory=dict)  # the first one is the default
    components: tuple[str, ...] = ()  # options that name one component of the flowsheet; required
    other_options: tuple[str, ...] = ()  # checked by the solver
    tables: tuple[str, ...] = ()  # options that hold rows of numbers ([{column: value}]); checked by the solver
    optional_ports: tuple[str, ...] = ()
    verify: str = ""  # "module:function" of (u, ins, outs) that returns further [(code, params)]
    reaction: bool = False  # components are made and consumed
    steam: bool = False  # works with IAPWS-IF97, which has only water


PRESSURE = {"pressure": positive("Pa"), "pressure_drop": Spec("Pa", low=0.0)}
THERMAL = {"temperature": positive("K"), "duty": Spec("W")}
ONE_PRESSURE = (("pressure", "pressure_drop"), False)
ONE_THERMAL = (("temperature", "duty"), True)

_DECAY = {"time_on_stream": Spec("s", low=0.0), "decay_rate": Spec("1/s", low=0.0), "decay_order": Spec("1", 1.0, 0.0, 5.0)}
_KINETICS = {"other_options": ("reactions", "phase"), "verify": "beds:verify", "reaction": True}
_GAS_LIQUID = (("gas_in", "liquid_in"), ("vapor", "liquid"))
_LINES = tuple(f"out{k}" for k in range(1, 4))
_SIDES = ("hot_1", "hot_2", "hot_3", "cold_1", "cold_2", "cold_3")
_COLUMN_SPECS = {
    "number_of_stages": positive("1", high=200, required=True, whole=True), **{name: positive("1", high=200, whole=True) for name in ("feed_stage", "feed_stage_in2", "feed_stage_in3")},
    "reflux_ratio": positive("1"), "boilup_ratio": positive("1"), "top_rate": positive("mol/s"), "bottom_rate": positive("mol/s"), "reboiler_duty": positive("W"),
    "murphree_efficiency": Spec("1", 1.0, 0.05, 1.0), "stage_heat_loss": Spec("W"), "temperature": positive("K"), "bottom_temperature": positive("K"),
    "pressure": positive("Pa"), "stage_pressure_drop": Spec("Pa", 0.0, 0.0), "column_diameter": positive("m"),
    "tray_spacing": Spec("m", 0.6, 0.15, 1.5), "weir_height": Spec("m", 0.05, 0.0, 0.15), "tray_hole_diameter": positive("m", 0.005, 0.0254),
    "hole_area_fraction": positive("1", 0.10, 0.2), "downcomer_area_fraction": positive("1", 0.12, 0.3),
    "stage_packing_height": positive("m", 0.5, 5.0), "packing_area": positive("1/m", high=2000.0), "voidage": positive("1", high=0.999),
    **{f"packing_c{k}": Spec("1", low=0.0, high=1000.0) for k in (1, 2, 3)}}
_COLUMN = {"options": {"condenser": ("none", "partial", "total"), "reboiler": ("none", "kettle"), "pressure_profile": ("given", "trays", "packing")},
           "optional_ports": ("in2", "in3"), "verify": "stage_columns:verify"}

MODELS: dict[str, UnitModel] = {
    "fired_heater": UnitModel(
        ("in",), ("out",), "heating:fired_heater",
        {**THERMAL, **PRESSURE, "excess_air": Spec("1", 0.15, 0.0, 5.0), "stack_temperature": Spec("K", 473.15, 298.15, 1500.0),
         "combustion_air_temperature": Spec("K", 298.15, 223.15, 900.0), "heat_loss": Spec("1", 0.02, 0.0, 0.5)},
        (ONE_THERMAL, ONE_PRESSURE), {"fuel": ("methane", "ethane", "propane", "hydrogen")}, steam=True),
    "multistream_exchanger": UnitModel(
        _SIDES, tuple(f"{side}_out" for side in _SIDES), "multistream:multistream_exchanger",
        {**{f"outlet_temperature_{side}": positive("K") for side in _SIDES}, **{f"pressure_drop_{side}": Spec("Pa", low=0.0) for side in _SIDES},
         "target_ua": positive("W/K"), "target_approach": positive("K")},
        ((("target_ua", "target_approach"), False),),
        optional_ports=(*_SIDES, *(f"{side}_out" for side in _SIDES)), verify="multistream:verify", steam=True),
    "multi_effect_evaporator": UnitModel(
        ("in",), ("concentrate", "condensate", "vapor"), "evaporation:multi_effect_evaporator",
        {"product_fraction": share(high=0.999), "effect_area": positive("m2"), "effects": positive("1", 3, 10, whole=True), "steam_pressure": positive("Pa", 2e5, 1e7),
         "last_pressure": positive("Pa", 2e4, 1e7), "first_coefficient": positive("W/m2/K", 2500.0), "last_coefficient": positive("W/m2/K", 1200.0),
         "boiling_point_rise": Spec("K", low=0.0, high=100.0)},
        ((("product_fraction", "effect_area"), True),), {"arrangement": ("forward", "backward")}, ("solvent",), optional_ports=("condensate",)),
    "packed_bed_reactor": UnitModel(
        ("in",), ("out",), "beds:packed_bed_reactor",
        {"temperature": positive("K"), "coolant_temperature": positive("K"), "bed_length": positive("m", required=True), "bed_diameter": positive("m", required=True),
         "tubes": positive("1", 1, 1e5, whole=True), "particle_diameter": positive("m", required=True), "voidage": Spec("1", 0.4, 0.2, 0.95), "catalyst_density": positive("kg/m3"),
         "wall_coefficient": Spec("W/m2/K", 50.0, 0.0), "gas_diffusivity": positive("m2/s"), "effective_diffusivity": positive("m2/s"), **_DECAY},
        ((("temperature", "coolant_temperature"), False),), {"transfer": ("none", "film_and_pores")}, **_KINETICS),
    "fluidised_bed_reactor": UnitModel(
        ("in",), ("out",), "beds:fluidised_bed_reactor",
        {"temperature": positive("K", required=True), "bed_height": positive("m", required=True), "bed_diameter": positive("m", required=True), "particle_diameter": positive("m", required=True),
         "particle_density": positive("kg/m3", required=True), "bubble_diameter": positive("m", required=True), "minimum_voidage": Spec("1", 0.45, 0.2, 0.95),
         "gas_diffusivity": positive("m2/s", required=True), **_DECAY}, **_KINETICS),
    "trickle_bed_reactor": UnitModel(
        *_GAS_LIQUID, "beds:trickle_bed_reactor",
        {"temperature": positive("K", required=True), "pressure_drop": Spec("Pa", low=0.0), "bed_length": positive("m", required=True), "bed_diameter": positive("m", required=True),
         "catalyst_density": positive("kg/m3", required=True), "gas_liquid_transfer": positive("1/s", required=True), "liquid_solid_transfer": positive("1/s", required=True),
         "effectiveness": positive("1", 1.0, 1.0), "wetting": positive("1", 1.0, 1.0), **_DECAY}, **_KINETICS),
    "gas_liquid_reactor": UnitModel(
        *_GAS_LIQUID, "beds:gas_liquid_reactor",
        {"temperature": positive("K", required=True), "pressure_drop": Spec("Pa", low=0.0), "liquid_volume": positive("m3", required=True), "gas_liquid_transfer": positive("1/s", required=True),
         "interfacial_area": positive("1/m", required=True), "gas_reactant_diffusivity": positive("m2/s", required=True), "liquid_reactant_diffusivity": positive("m2/s", required=True)},
        components=("gas_reactant", "liquid_reactant"), **_KINETICS),
    "rated_pump": UnitModel(
        ("in",), ("out",), "pressure:rated_pump",
        {"pressure": positive("Pa"), "speed_ratio": Spec("1", 1.0, 0.2, 2.0), "efficiency": positive("1", high=1.0), "pumps_parallel": positive("1", 1, 100, whole=True), "pumps_series": positive("1", 1, 100, whole=True)},
        ((("speed_ratio", "pressure"), False),), tables=("curve",)),
    "rated_compressor": UnitModel(
        ("in",), ("out",), "pressure:rated_compressor",
        {"speed": positive("1"), "pressure": positive("Pa"), "map_temperature": positive("K"), "map_molar_mass": positive("kg/mol"), "map_compressibility": positive("1", 1.0, 3.0)},
        ((("speed", "pressure"), True),), tables=("map",)),
    "rated_valve": UnitModel(
        ("in",), ("out",), "pressure:rated_valve",
        {**PRESSURE, "opening": Spec("1", low=0.0, high=1.0), "valve_kv_full": positive("m3/s", required=True), "valve_size": positive("m", required=True), "valve_diameter": positive("m"), "rangeability": Spec("1", 50.0, 1.0, 1000.0, above=True),
         "valve_fl": positive("1", 0.9, 1.0), "valve_fd": positive("1", 0.46, 1.0), "valve_xt": positive("1", 0.7, 1.0), "cavitation_limit": Spec("1", low=1.0)},
        ((("opening", "pressure", "pressure_drop"), True),), {"characteristic": ("equal_percentage", "linear")}),
    "line_manifold": UnitModel(
        ("in1", "in2", "in3"), _LINES, "pressure:line_manifold",
        {**{f"end_pressure_{p}": positive("Pa") for p in _LINES}, **{f"line_length_{p}": positive("m") for p in _LINES}, **{f"line_diameter_{p}": positive("m") for p in _LINES},
         **{f"line_loss_{p}": Spec("1", 0.0, 0.0) for p in _LINES}, **{f"line_rise_{p}": Spec("m", 0.0) for p in _LINES}, "line_roughness": Spec("m", 4.6e-5, 0.0)},
        optional_ports=("in2", "in3", "out2", "out3")),
    "stage_column": UnitModel(("in", "in2", "in3"), ("top", "bottom"), "stage_columns:stage_column", _COLUMN_SPECS, **_COLUMN),
    "reactive_column": UnitModel(
        ("in", "in2", "in3"), ("top", "bottom"), "stage_columns:reactive_column",
        {**_COLUMN_SPECS, **{name: positive("1", high=200, required=True, whole=True) for name in ("first_reactive_stage", "last_reactive_stage")},
         "stage_holdup": positive("m3", required=True), "catalyst_density": positive("kg/m3")}, other_options=("reactions", "phase"), reaction=True, **_COLUMN),
}


def spec_units(kind: str) -> dict[str, set[str]]:
    return {name: {"1", "-", ""} if s.unit == "1" else {s.unit} for name, s in MODELS[kind].specs.items()}


def settings(u: Any) -> dict[str, Any]:
    model = MODELS[u.type]
    values: dict[str, Any] = {name: float(u.specs[name].value) if name in u.specs else s.default for name, s in model.specs.items()}
    values.update({name: u.options.get(name, allowed[0]) for name, allowed in model.options.items()})
    values.update({name: u.options.get(name) for name in (*model.components, *model.other_options, *model.tables)})
    return values


def check(u: Any, ins: dict[str, str], outs: dict[str, str], component_ids: list[str]) -> list[Any]:
    from ..adapters.reference import _error, _missing

    model = MODELS[u.type]
    issues = []

    def error(code: str, **params: Any) -> None:
        issues.append(_error(code, "unit", u.id, target=u.id, **params))

    for expected, given in ((model.inlets, ins), (model.outlets, outs)):
        for port in expected:
            if port not in given and port not in model.optional_ports:
                error("unconnected_port", port=port)
        for port in sorted(set(given) - set(expected)):
            error("unknown_port", port=port, type=u.type)
    for names, required in model.one_of:
        given = [n for n in names if n in u.specs]
        if len(given) > 1:
            error("conflicting_specs", specs=given)
        elif required and not given:
            issues.append(_missing("unit", u.id, " / ".join(names)))
    for name, spec in model.specs.items():
        if name not in u.specs:
            if spec.required:
                issues.append(_missing("unit", u.id, name))
        elif not spec.allows(u.specs[name].value):
            error("out_of_range", spec=name, min=spec.low if math.isfinite(spec.low) else None, max=spec.high if math.isfinite(spec.high) else None)
    for name in sorted(set(u.specs) - set(model.specs)):
        error("unknown_spec", spec=name)
    for name, allowed in model.options.items():
        if u.options.get(name, allowed[0]) not in allowed:
            error("invalid_option", option=name)
    for name in model.components:
        if u.options.get(name) not in component_ids:
            error("choose_component", option=name)
    if model.verify and not issues:
        module, function = model.verify.split(":")
        for code, params in getattr(import_module(f".{module}", __package__), function)(u, ins, outs):
            error(code, **params)
    return issues


def solve(u: Any, inlets: dict[str, Any], outs: dict[str, str], th: Any, fs: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    from ..adapters.reference import _error, _InputError

    module, function = MODELS[u.type].solve.split(":")
    try:
        return getattr(import_module(f".{module}", __package__), function)(u, settings(u), inlets, outs, th, fs)
    except Problem as exc:
        raise _InputError(_error(exc.code, "unit", u.id, **{"target": u.id, **exc.params})) from exc
