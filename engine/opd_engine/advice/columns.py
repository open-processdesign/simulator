"""Finders for distillation columns (T1426, D910)."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from typing import Any

from .find import Candidate, Plant, finder, spec

_R = 8.314462618
_NAMED = ("purity", "recovery")


def option(unit: str, name: str, value: str) -> dict[str, Any]:
    return {"op": "option", "unit": unit, "name": name, "value": value}


def gilliland(x: float) -> float:
    """(N − Nmin)/(N + 1) from (R − Rmin)/(R + 1), in the form of Molokanov that the shortcut column uses."""
    return 1 - math.exp((1 + 54.4 * x) / (11 + 117.2 * x) * (x - 1) / math.sqrt(x))


def _inverse(y: float) -> float:
    low, high = 1e-9, 1.0
    for _ in range(60):
        middle = (low + high) / 2
        low, high = (middle, high) if gilliland(middle) > y else (low, middle)
    return (low + high) / 2


class _Column:
    """A solved column with one feed, no side draws and a condenser."""

    def __init__(self, plant: Plant, unit: Mapping[str, Any]) -> None:
        self.unit, self.id = unit, unit["id"]
        streams = plant.doc["streams"]
        inlets = [s["id"] for s in streams if s["to"]["unit"] == self.id]
        outlets = {s["from"]["port"]: s["id"] for s in streams if s["from"]["unit"] == self.id}
        self.usable = len(inlets) == 1 and set(outlets) == {"distillate", "bottoms"} and (plant.result(self.id, "condenser_duty") or 0.0) < 0
        if not self.usable:
            return
        states, self.distillate = plant.doc["results"]["streams"], outlets["distillate"]
        self.feed, self.top, self.bottom = (states[i]["mole_fractions"] for i in (inlets[0], outlets["distillate"], outlets["bottoms"]))
        self.D, self.B = (plant.stream(outlets[p], "molar_flow") or 0.0 for p in ("distillate", "bottoms"))
        self.top_T = plant.stream(outlets["distillate"], "temperature") or 0.0
        self.pressure = plant.result(self.id, "pressure") or 0.0
        self.condenser, self.reboiler = -(plant.result(self.id, "condenser_duty") or 0.0), plant.result(self.id, "reboiler_duty") or 0.0
        reflux = plant.result(self.id, "reflux_ratio")
        if reflux is None and self.D > 0:
            reflux = (plant.result(self.id, "reflux_rate") or 0.0) / self.D
        self.R = reflux or 0.0
        self.usable = min(self.D, self.B, self.top_T, self.pressure, self.reboiler, self.R) > 0

    def keys(self, profile: Mapping[str, Any]) -> tuple[str, str, float, float] | None:
        """Light and heavy key and their relative volatility at the top and at the bottom; None where the column is not a plain one.

        The keys are the neighbours in volatility that the column separates best."""
        series = profile["series"]
        ids = [c for c in self.feed if self.feed[c] > 1e-4 and self.top[c] > 0 and self.bottom[c] > 0]

        def volatility(c: str, stage: int) -> float:
            x, y = series[f"x_{c}"]["values"][stage], series[f"y_{c}"]["values"][stage]
            return y / x if x > 0 else 0.0

        last = len(series["temperature"]["values"]) - 1
        middle = last // 2
        order = sorted(ids, key=lambda c: -volatility(c, middle))
        pairs = list(zip(order, order[1:]))
        if not pairs:
            return None
        light, heavy = max(pairs, key=lambda p: math.log(self.top[p[0]] / self.bottom[p[0]] * self.bottom[p[1]] / self.top[p[1]]))
        at = [volatility(light, k) / volatility(heavy, k) if volatility(heavy, k) else 0.0 for k in (1, last - 1)]
        return light, heavy, at[0], at[1]


def _rigorous(plant: Plant) -> Iterable[tuple[_Column, dict[str, float]]]:
    """Rigorous columns with what Fenske and Gilliland make of their solution: the minimum stages and the minimum reflux."""
    for u in plant.of_type("distillation_column"):
        column, profile = _Column(plant, u), (plant.doc["results"].get("profiles") or {}).get(u["id"])
        found = column.keys(profile) if column.usable and profile else None
        if not found:
            continue
        light, heavy, top, bottom = found
        if min(top, bottom) <= 1.0:  # an azeotrope between the keys; the two equations say nothing there
            continue
        stages = u["specs"]["number_of_stages"]["value"] - 1  # the total condenser is no equilibrium stage
        minimum = math.log(column.top[light] / column.top[heavy] * column.bottom[heavy] / column.bottom[light]) / math.log(math.sqrt(top * bottom))
        y = (stages - minimum) / (stages + 1)
        if not 0 < y < gilliland(1e-6):
            continue
        x = _inverse(y)
        lowest = column.R - x * (column.R + 1)
        if lowest <= 0:
            continue
        # Kirkbride: the stages above the feed over those below it.
        above = (column.feed[heavy] / column.feed[light] * (column.bottom[light] / column.top[heavy]) ** 2 * column.B / column.D) ** 0.206
        yield column, {"stages": stages, "minimum_stages": minimum, "minimum_reflux_ratio": lowest, "above": above / (1 + above), "volatility_range": max(top, bottom) / min(top, bottom)}


def _hold(column: _Column, lowest: float, most: float = 1.5) -> list[dict[str, Any]]:
    """Let the column find the reflux that keeps its distillate; with the same distillate rate the bottom keeps too."""
    if column.unit.get("options", {}).get("column_target_metric") in _NAMED:
        return []  # it holds a target already
    main = max(column.top, key=lambda c: column.top[c])
    return [option(column.id, "column_target_metric", "purity"), option(column.id, "column_target_product", "distillate"), option(column.id, "column_target_component", main),
            spec(column.id, "column_target_fraction", column.top[main]), spec(column.id, "target_reflux_min", 0.8 * lowest if lowest and 0.8 * lowest < 0.3 * column.R else 0.3 * column.R), spec(column.id, "target_reflux_max", most * column.R)]


def _saving(column: _Column, reflux: float) -> dict[str, tuple[float, str]]:
    share = (reflux - column.R) / (column.R + 1)  # the vapour is (R + 1) times the distillate, and both duties follow it
    return {"heating": (column.reboiler * share, "W"), "cooling": (column.condenser * share, "W")}


@finder("few_stages")
def _few_stages(plant: Plant, limits: Mapping[str, float]) -> Iterable[Candidate]:
    for column, f in _rigorous(plant):
        reflux = limits["proposed_factor"] * f["minimum_reflux_ratio"]
        y = gilliland((reflux - f["minimum_reflux_ratio"]) / (reflux + 1))
        stages = math.ceil((f["minimum_stages"] + y) / (1 - y)) + 1
        now = column.unit["specs"]
        feed = round(now["feed_stage"]["value"] * stages / now["number_of_stages"]["value"])
        yield {"units": [column.id],
               "values": {"reflux_factor": (column.R / f["minimum_reflux_ratio"], "1"), "volatility_range": (f["volatility_range"], "1"), "reflux_ratio": (column.R, "1"),
                          "minimum_reflux_ratio": (f["minimum_reflux_ratio"], "1"), "number_of_stages": (now["number_of_stages"]["value"], "1"), "proposed_stages": (stages, "1")},
               "change": [spec(column.id, "number_of_stages", stages), spec(column.id, "feed_stage", feed), *_hold(column, f["minimum_reflux_ratio"])],
               "estimate": _saving(column, reflux)}


@finder("feed_stage")
def _feed_stage(plant: Plant, limits: Mapping[str, float]) -> Iterable[Candidate]:
    for column, f in _rigorous(plant):
        now, total = column.unit["specs"]["feed_stage"]["value"], column.unit["specs"]["number_of_stages"]["value"]
        proposed = min(max(round(1 + f["above"] * f["stages"]), 2), total - 1)
        yield {"units": [column.id],
               "values": {"distance": (abs(proposed - now) / total, "1"), "volatility_range": (f["volatility_range"], "1"), "feed_stage": (now, "1"), "proposed_stage": (proposed, "1"), "number_of_stages": (total, "1")},
               "change": [spec(column.id, "feed_stage", proposed), *_hold(column, f["minimum_reflux_ratio"])], "estimate": {}}


def _pressures(plant: Plant, limits: Mapping[str, float], floor: float) -> Iterable[tuple[_Column, float]]:
    """Every column with the pressure at which its top would reach the proposed temperature, from its own heat of condensation."""
    for u in plant.of_type("shortcut_column", "distillation_column"):
        column = _Column(plant, u)
        if column.usable:
            heat = column.condenser / (column.D * (column.R + 1))
            pressure = column.pressure * math.exp(heat / _R * (1 / column.top_T - 1 / limits["proposed_top"]))
            yield column, max(pressure, floor)


def _pressure_change(column: _Column, pressure: float, limits: Mapping[str, float], floor: float) -> list[dict[str, Any]]:
    held = [] if column.unit["type"] == "shortcut_column" else _hold(column, 0.0, 4.0)  # a harder separation can need much more reflux
    return [{"op": "top", "unit": column.id, "stream": column.distillate, "temperature": {"value": limits["proposed_top"], "unit": "K"}, "start": {"value": pressure, "unit": "Pa"},
             "floor": {"value": floor, "unit": "Pa"}}, *held]


@finder("cold_condenser")
def _cold_condenser(plant: Plant, limits: Mapping[str, float]) -> Iterable[Candidate]:
    for column, pressure in _pressures(plant, limits, 0.0):
        yield {"units": [column.id], "values": {"top_temperature": (column.top_T, "K"), "proposed_pressure": (pressure, "Pa"), "pressure": (column.pressure, "Pa"), "condenser_duty": (column.condenser, "W")},
               "change": _pressure_change(column, pressure, limits, 0.0), "estimate": {}}


@finder("high_pressure")
def _high_pressure(plant: Plant, limits: Mapping[str, float]) -> Iterable[Candidate]:
    for column, pressure in _pressures(plant, limits, limits["atmosphere"]):
        yield {"units": [column.id], "values": {"top_temperature": (column.top_T, "K"), "pressure_ratio": (column.pressure / pressure, "1"), "pressure": (column.pressure, "Pa"), "proposed_pressure": (pressure, "Pa")},
               "change": _pressure_change(column, pressure, limits, limits["atmosphere"]), "estimate": {}}
