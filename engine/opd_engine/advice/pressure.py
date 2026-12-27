"""Finders for pressure (T1427): what a machine makes and a valve takes away, hot compressors, and valves that could drive a machine."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from typing import Any

from .find import Candidate, Plant, finder, spec

_R = 8.314462618
_MACHINES = ("pump", "compressor", "polytropic_compressor", "multistage_compressor")
_THROUGH = {"heater": "out", "heat_exchanger": None, "pipe": "out", "air_cooler": "out", "fired_heater": "out"}  # what a stream may pass between machine and valve


def _next(plant: Plant, unit: str, port: str) -> dict[str, Any] | None:
    return next((s for s in plant.doc["streams"] if s["from"] == {"unit": unit, "port": port}), None)


def _valve_behind(plant: Plant, machine: Mapping[str, Any]) -> tuple[str, float] | None:
    """The valve that the stream of a machine reaches without being divided, mixed or held at a given pressure on the way."""
    stream = _next(plant, machine["id"], "out")
    for _ in plant.units:
        if stream is None:
            return None
        unit = plant.units[stream["to"]["unit"]]
        if unit["type"] == "valve":
            drop = (plant.stream(stream["id"], "pressure") or 0.0) - (plant.stream((_next(plant, unit["id"], "out") or {}).get("id", ""), "pressure") or math.inf)
            return unit["id"], drop
        if unit["type"] not in _THROUGH or "pressure" in unit.get("specs", {}):
            return None
        stream = _next(plant, unit["id"], _THROUGH[unit["type"]] or stream["to"]["port"].replace("_in", "_out"))
    return None


@finder("throttled_pressure")
def _throttled(plant: Plant, limits: Mapping[str, float]) -> Iterable[Candidate]:
    for u in plant.of_type(*_MACHINES):
        behind, made = _valve_behind(plant, u), plant.result(u["id"], "pressure_increase")
        inlet = next((plant.stream(s["id"], "pressure") for s in plant.doc["streams"] if s["to"]["unit"] == u["id"]), None)
        power = plant.result(u["id"], "power") or 0.0
        if behind is None or inlet is None:
            continue
        made = made if made is not None else (plant.stream((_next(plant, u["id"], "out") or {}).get("id", ""), "pressure") or inlet) - inlet
        if made <= 0 or power <= 0:
            continue
        valve, drop = behind
        spare = max(0.0, min(drop - limits["kept_drop"], made))
        specs = u["specs"]
        lower = spec(u["id"], "pressure", inlet + made - spare, "Pa") if "pressure" in specs else spec(u["id"], "pressure_increase", made - spare, "Pa")
        # The drop of the valve is given as its outlet pressure or as a drop; in both cases its outlet stays where it was.
        after = [] if "pressure" in plant.units[valve]["specs"] else [spec(valve, "pressure_drop", drop - spare, "Pa")]
        yield {"units": [u["id"], valve], "values": {"wasted_share": (spare / made, "1"), "valve_drop": (drop, "Pa"), "pressure_increase": (made, "Pa"), "power": (power, "W")},
               "change": [lower, *after], "estimate": {"power": (-power * spare / made if u["type"] == "pump" else -power * (1 - math.log((inlet + made - spare) / inlet) / math.log((inlet + made) / inlet)), "W")}}


@finder("hot_compressor")
def _hot_compressor(plant: Plant, limits: Mapping[str, float]) -> Iterable[Candidate]:
    for u in plant.of_type("compressor"):
        ends = [next((s["id"] for s in plant.doc["streams"] if s[side]["unit"] == u["id"]), "") for side in ("to", "from")]
        (T1, P1), (T2, P2) = ((plant.stream(s, "temperature"), plant.stream(s, "pressure")) for s in ends)
        power = plant.result(u["id"], "power")
        if None in (T1, P1, T2, P2, power) or not (P2 > P1 and T2 > T1):  # type: ignore[operator]
            continue
        ratio, cooled = P2 / P1, limits["intercooling"]  # type: ignore[operator]
        # T2/T1 = 1 + (r^k - 1)/efficiency; k follows from the solved compressor and holds for each stage.
        efficiency = (u["specs"].get("efficiency") or {"value": 0.75})["value"]
        exponent = math.log(1 + efficiency * (T2 / T1 - 1)) / math.log(ratio)  # type: ignore[operator]

        def step(n: int) -> float:
            return (ratio ** (exponent / n) - 1) / efficiency  # type: ignore[no-any-return]

        stages = next((n for n in range(2, 9) if max(T1, cooled) * (1 + step(n)) <= limits["hottest"]), 8)  # type: ignore[type-var]
        rise = step(stages)
        ideal = power / (T2 - T1) * rise * (T1 + (stages - 1) * min(cooled, T1 * (1 + rise)))  # type: ignore[operator, type-var]
        kept = {k: v for k, v in u["specs"].items() if k in ("pressure", "pressure_increase", "efficiency", "shaft_design_factor", "driver_efficiency")}
        yield {"units": [u["id"]], "values": {"outlet_temperature": (T2, "K"), "pressure_ratio": (ratio, "1"), "stages": (stages, "1"), "power": (power, "W")},
               "change": [{"op": "type", "unit": u["id"], "type": "multistage_compressor",
                           "specs": {**kept, "number_of_stages": {"value": stages, "unit": "1"}, "intercool_temperature": {"value": cooled, "unit": "K"}}}],
               "estimate": {"power": (ideal - power, "W")}}  # type: ignore[operator]


@finder("valve_with_power")
def _valve_with_power(plant: Plant, limits: Mapping[str, float]) -> Iterable[Candidate]:
    for u in plant.of_type("valve"):
        ends = [next((s["id"] for s in plant.doc["streams"] if s[side]["unit"] == u["id"]), "") for side in ("to", "from")]
        T, P1, flow, gas, cp = (plant.stream(ends[0], k) for k in ("temperature", "pressure", "molar_flow", "vapor_fraction", "molar_heat_capacity"))
        P2 = plant.stream(ends[1], "pressure")
        if None in (T, P1, flow, gas, cp, P2) or gas < 1 or P1 <= P2:  # type: ignore[operator]
            continue
        power = limits["efficiency"] * flow * cp * T * (1 - (P2 / P1) ** (_R / cp))  # type: ignore[operator]
        yield {"units": [u["id"]], "values": {"power": (power, "W"), "pressure_ratio": (P1 / P2, "1")},  # type: ignore[operator]
               "change": [{"op": "type", "unit": u["id"], "type": "expander", "specs": {**u["specs"], "efficiency": {"value": limits["efficiency"], "unit": "1"}}}],
               "estimate": {"power": (-power, "W")}}
