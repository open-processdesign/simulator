"""Finders for utilities and unnecessary steps (T1428, D911)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from .find import Candidate, Plant, finder, spec

_THERMAL = ("temperature", "vapor_fraction")


def _ends(plant: Plant, unit: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    streams = plant.doc["streams"]
    return [s for s in streams if s["to"]["unit"] == unit], [s for s in streams if s["from"]["unit"] == unit]


@finder("one_utility_level")
def _one_utility_level(plant: Plant, limits: Mapping[str, float]) -> Iterable[Candidate]:
    """A heater or cooler whose utility is chosen for its last few degrees, while a cheaper one could do the first part."""
    from ..utilities import _catalogue, utilities

    catalogue, plan = _catalogue({}), utilities(plant.doc, {})
    approach, time = plan["settings"]["approach"]["value"], plan["settings"]["operating_time"]["value"]
    for row in plan["loads"]:
        unit = plant.units[row["unit"]]
        if unit["type"] != "heater" or not row["utility"] or not set(unit["specs"]) & set(_THERMAL) or "low_temperature" not in row:
            continue
        low, high, duty, heating = row["low_temperature"]["value"], row["high_temperature"]["value"], row["duty"]["value"], row["kind"] == "heating"
        now, best = catalogue[row["utility"]], None
        for name, other in catalogue.items():
            if other["kind"] != row["kind"] or other["price"] >= now["price"] or high - low < 1.0:
                continue
            # As far as this utility reaches at both ends of a countercurrent exchanger.
            supply, back = other["supply_temperature"], other["return_temperature"]
            if heating:
                reach, open_ = supply - approach, back >= low + approach
            else:
                reach, open_ = supply + approach, back <= high - approach
            share = (reach - low) / (high - low) if heating else (high - reach) / (high - low)
            if open_ and 0 < share < 1:
                saved = share * duty * time * (now["price"] - other["price"])
                if best is None or saved > best[0]:
                    best = saved, name, reach, share
        if best is None:
            continue
        saved, _, reach, share = best
        inlet = _ends(plant, unit["id"])[0][0]["id"]
        yield {"units": [unit["id"]], "values": {"cheaper_share": (share, "1"), "split_temperature": (reach, "K"), "inlet_temperature": (low if heating else high, "K"),
                                                 "outlet_temperature": (high if heating else low, "K"), "duty": (duty, "W")},
               "change": [{"op": "insert", "stream": inlet, "type": "heater", "specs": {"temperature": {"value": reach, "unit": "K"}}}], "estimate": {"running_cost": (-saved, "USD")}}


@finder("heated_then_cooled")
def _heated_then_cooled(plant: Plant, limits: Mapping[str, float]) -> Iterable[Candidate]:
    """Two heaters one after the other that work against each other."""
    for u in plant.of_type("heater"):
        out = _ends(plant, u["id"])[1]
        after = plant.units[out[0]["to"]["unit"]] if out else None
        first = plant.result(u["id"], "duty") or 0.0
        second = plant.result(after["id"], "duty") or 0.0 if after and after["type"] == "heater" else 0.0
        if first * second >= 0 or not set(after["specs"]) & set(_THERMAL):  # type: ignore[index]
            continue
        wasted, larger = min(abs(first), abs(second)), max(abs(first), abs(second))
        behind = plant.stream(_ends(plant, after["id"])[1][0]["id"], "pressure")  # type: ignore[index]
        keep = [] if "pressure" in after["specs"] else [{"op": "unset", "unit": after["id"], "name": "pressure_drop"}, spec(after["id"], "pressure", behind or 0.0, "Pa")]  # type: ignore[index]
        yield {"units": [u["id"], after["id"]], "values": {"wasted_share": (wasted / larger, "1"), "first_duty": (first, "W"), "second_duty": (second, "W")},  # type: ignore[index]
               "change": [*keep, {"op": "remove", "unit": u["id"]}], "estimate": {"heating": (-wasted, "W"), "cooling": (-wasted, "W")}}


@finder("no_effect")
def _no_effect(plant: Plant, limits: Mapping[str, float]) -> Iterable[Candidate]:
    """One stream in and one out in the same state."""
    for u in plant.doc["units"]:
        into, out = _ends(plant, u["id"])
        if len(into) != 1 or len(out) != 1 or u["type"] in ("feed", "product"):
            continue
        a, b = ([plant.stream(s["id"], k) for k in ("temperature", "pressure", "molar_flow", "vapor_fraction")] for s in (into[0], out[0]))
        x, y = (plant.doc["results"]["streams"][s["id"]]["mole_fractions"] for s in (into[0], out[0]))
        if None in a or None in b or not a[2]:
            continue
        yield {"units": [u["id"]],
               "values": {"temperature_change": (abs(b[0] - a[0]), "K"), "pressure_change": (abs(b[1] - a[1]) / a[1], "1"),  # type: ignore[operator]
                          "content_change": (max(abs(b[2] - a[2]) / a[2], abs(b[3] - a[3]), *(abs(y.get(c, 0.0) - x.get(c, 0.0)) for c in {*x, *y})), "1")},  # type: ignore[operator]
               "change": [{"op": "remove", "unit": u["id"]}], "estimate": {}}
