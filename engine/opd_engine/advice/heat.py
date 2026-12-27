"""Finders for heat recovery (T1425, D909): hot streams that could take over a part of a heater's duty."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from typing import Any

from .find import Candidate, Plant, finder

_HEATERS = ("heater", "fired_heater")
_COOLERS = ("heater", "air_cooler")


class _Leg:
    """A stream that is heated or cooled in one unit, with a constant heat capacity flow between inlet and outlet."""

    def __init__(self, plant: Plant, unit: Mapping[str, Any], hot: bool) -> None:
        self.unit, self.hot = unit["id"], hot
        self.stream = next((s for s in plant.doc["streams"] if s["to"]["unit"] == self.unit and s["to"]["port"] == "in"), None)
        out = next((s for s in plant.doc["streams"] if s["from"]["unit"] == self.unit and s["from"]["port"] == "out"), None)
        duty = plant.result(self.unit, "duty") or 0.0
        self.duty = -duty if hot else duty
        ends = [plant.stream(s["id"], "temperature") if s else None for s in (self.stream, out)]
        self.usable = self.duty > 0 and None not in ends
        if self.usable:
            self.supply, self.target = ends  # type: ignore[misc]
            # A change of pressure can turn the temperatures around; then there is no line to work with.
            self.usable = self.supply >= self.target if hot else self.supply <= self.target
            change = abs(self.supply - self.target)
            self.capacity = self.duty / change if change > 1e-6 else math.inf

    def row(self) -> dict[str, Any]:
        """A stream of the pinch analysis (`exchanger_network.py`)."""
        size = {"duty": self.duty} if math.isinf(self.capacity) else {"heat_capacity_flow": self.capacity}
        return {"id": self.unit, "side": "hot" if self.hot else "cold", "supply_temperature": self.supply, "target_temperature": self.target, **size}


def _legs(plant: Plant, types: tuple[str, ...], hot: bool) -> list[_Leg]:
    # A unit with a given duty would only hand the recovered heat on; its outlet temperature is not fixed.
    legs = [_Leg(plant, u, hot) for u in plant.of_type(*types) if "duty" not in u.get("specs", {})]
    return [leg for leg in legs if leg.usable]


def pinch(plant: Plant, hot: list[_Leg], cold: list[_Leg], approach: float) -> dict[str, Any]:
    """Least heating of all heaters, coolers and exchangers together, by the cascade of the network tool."""
    from ..exchanger_network import _cascade, _document_streams, _inputs

    exchangers = {u["id"] for u in plant.of_type("heat_exchanger")}
    rows = [leg.row() for leg in (*hot, *cold)] + [r for r in _document_streams(plant.doc) if r["id"].split("/")[0] in exchangers]
    return _cascade(*_inputs({"approach": approach, "streams": rows}))[1]


def _most(supply: float, capacity: float, cold: _Leg, approach: float) -> float:
    """Largest duty of a countercurrent exchanger at the inlets of both sides with this approach at both ends."""
    room = supply - approach - cold.supply
    return max(0.0, min(cold.duty, *(c * room for c in (capacity, cold.capacity) if not math.isinf(c))))


def exchange(hot: str, cold: str, duty: float, approach: float) -> dict[str, Any]:
    """An exchanger put into two streams, named by their ids; `check.py` lowers the duty until the approach holds inside."""
    return {"op": "exchange", "hot": hot, "cold": cold, "duty": {"value": duty, "unit": "W"}, "approach": {"value": approach, "unit": "K"}}


def _pairs(found: Iterable[tuple[float, _Leg, _Leg]]) -> list[tuple[float, _Leg, _Leg]]:
    """The largest duties first, each unit once, so that two pieces of advice of one rule never use the same heat."""
    used: set[str] = set()
    chosen = []
    for duty, hot, cold in sorted(found, key=lambda p: (-p[0], p[1].unit, p[2].unit)):
        if hot.unit not in used and cold.unit not in used:
            used |= {hot.unit, cold.unit}
            chosen.append((duty, hot, cold))
    return chosen


@finder("cooler_and_heater")
def _cooler_and_heater(plant: Plant, limits: Mapping[str, float]) -> Iterable[Candidate]:
    hot, cold, approach = _legs(plant, _COOLERS, True), _legs(plant, _HEATERS, False), limits["approach"]
    if not hot or not cold:
        return
    targets, heating = pinch(plant, hot, cold, approach), math.fsum(leg.duty for leg in cold)
    for duty, h, c in _pairs((min(h.duty, _most(h.supply, h.capacity, c, approach)), h, c) for h in hot for c in cold if h.stream["from"]["unit"] != c.unit):  # type: ignore[index]
        yield {"units": [h.unit, c.unit],
               "values": {"recoverable_share": (duty / c.duty, "1"), "avoidable_share": (max(0.0, 1 - targets["heating"] / heating), "1"), "recoverable_duty": (duty, "W"),
                          "cooling_duty": (h.duty, "W"), "heating_duty": (c.duty, "W"), "hot_supply": (h.supply, "K"), "cold_supply": (c.supply, "K"),
                          "heating": (heating, "W"), "least_heating": (targets["heating"], "W")},
               "change": [exchange(h.stream["id"], c.stream["id"], duty, approach)], "estimate": {"heating": (-duty, "W"), "cooling": (-duty, "W")}}  # type: ignore[index]


class _Product(_Leg):
    """A stream that leaves the plant hot. Its heat capacity flow is that of its present state."""

    def __init__(self, plant: Plant, stream: Mapping[str, Any]) -> None:
        self.unit, self.stream, self.hot = stream["to"]["unit"], stream, True  # type: ignore[assignment]
        T, flow, cp = (plant.stream(stream["id"], name) for name in ("temperature", "molar_flow", "molar_heat_capacity"))
        self.usable = bool(T and flow and cp)
        self.supply, self.capacity = T or 0.0, (flow or 0.0) * (cp or 0.0)


@finder("hot_product")
def _hot_product(plant: Plant, limits: Mapping[str, float]) -> Iterable[Candidate]:
    products = {u["id"] for u in plant.of_type("product")}
    hot = [p for p in (_Product(plant, s) for s in plant.doc["streams"] if s["to"]["unit"] in products) if p.usable]
    cold, approach = _legs(plant, _HEATERS, False), limits["approach"]
    for duty, h, c in _pairs((_most(h.supply, h.capacity, c, approach), h, c) for h in hot for c in cold):
        yield {"units": [h.unit, c.unit],
               "values": {"recoverable_share": (duty / c.duty, "1"), "excess_temperature": (h.supply - c.supply, "K"), "hot_supply": (h.supply, "K"), "cold_supply": (c.supply, "K"),
                          "heating_duty": (c.duty, "W"), "recoverable_duty": (duty, "W")},
               "change": [exchange(h.stream["id"], c.stream["id"], duty, approach)], "estimate": {"heating": (-duty, "W")}}  # type: ignore[index]
