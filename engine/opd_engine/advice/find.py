"""Candidates for the rules in a solved flowsheet, and the rules that speak (T1423).

A finder reads the document and its results and gives, for every place where its rule could apply, the values that the condition of the
rule names, the change that is proposed and what it could save. It does not decide: `advise` holds the values against the register.
`estimate` is a rough number from the present solution, before anything is solved again; it is never shown as a result.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from typing import Any

from .rules import RULES, VERSION

Candidate = dict[str, Any]
Finder = Callable[["Plant", Mapping[str, float]], Iterable[Candidate]]
FINDERS: dict[str, Finder] = {}


class Plant:
    """A solved document with quick access to numbers in SI."""

    def __init__(self, doc: Mapping[str, Any]) -> None:
        self.doc = doc
        self.units = {u["id"]: u for u in doc.get("units", [])}

    def result(self, unit: str, name: str) -> float | None:
        return (self.doc["results"]["units"].get(unit, {}).get(name) or {}).get("value")

    def stream(self, stream: str, name: str) -> float | None:
        return (self.doc["results"]["streams"].get(stream, {}).get(name) or {}).get("value")

    def of_type(self, *types: str) -> list[dict[str, Any]]:
        return [u for u in self.doc.get("units", []) if u["type"] in types]


def finder(rule: str) -> Callable[[Finder], Finder]:
    def keep(function: Finder) -> Finder:
        FINDERS[rule] = function
        return function
    return keep


def spec(unit: str, name: str, value: float, unit_of_value: str = "1") -> dict[str, Any]:
    """The change of one input."""
    return {"op": "spec", "unit": unit, "name": name, "value": {"value": value, "unit": unit_of_value}}


@finder("reflux_high")
def _reflux_high(plant: Plant, limits: Mapping[str, float]) -> Iterable[Candidate]:
    for u in plant.of_type("shortcut_column"):
        lowest, reflux, duty = (plant.result(u["id"], n) for n in ("minimum_reflux_ratio", "reflux_ratio", "reboiler_duty"))
        if not lowest or reflux is None or duty is None:
            continue
        proposed = limits["proposed_factor"]
        # The vapour in the column is (R + 1) times the distillate, and the duty follows the vapour.
        saved = duty * (reflux - proposed * lowest) / (reflux + 1)
        yield {"units": [u["id"]], "values": {"reflux_factor": (reflux / lowest, "1"), "reflux_ratio": (reflux, "1"), "minimum_reflux_ratio": (lowest, "1")},
               "change": [spec(u["id"], "reflux_ratio_factor", proposed)], "estimate": {"heating": (-saved, "W"), "cooling": (-saved, "W")}}


def speaks(rule: Mapping[str, Any], values: Mapping[str, tuple[float, str]]) -> bool:
    for name, side, limit in rule["when"]:
        difference = values[name][0] - rule["limits"][limit][0]
        if not (difference > 0 if side == "above" else difference < 0):
            return False
    return True


def advise(doc: Mapping[str, Any]) -> dict[str, Any]:
    """Every rule that speaks, in the order of the register and of the flowsheet; the same document gives the same answer."""
    plant, advice = Plant(doc), []
    for rule in RULES:
        limits = {name: value for name, (value, _) in rule["limits"].items()}
        for found in FINDERS[rule["id"]](plant, limits):
            if not speaks(rule, found["values"]):
                continue
            quantities = {key: {name: {"value": v, "unit": unit} for name, (v, unit) in found[key].items()} for key in ("values", "estimate")}
            about = found.get("about")
            advice.append({"id": "/".join([rule["id"], *found["units"], *([about] if about else [])]), "rule": rule["id"], "units": found["units"], "about": about,
                           "check": rule["check"], "change": found["change"], **quantities})
    return {"version": VERSION, "advice": advice}


def register() -> dict[str, Any]:
    """The rules as the screen shows them."""
    return {"version": VERSION, "rules": [{**rule, "limits": {k: {"value": v, "unit": unit} for k, (v, unit) in rule["limits"].items()},
                                           "when": [list(c) for c in rule["when"]], "sources": [{"text": text, "url": url} for text, url in rule["sources"]]} for rule in RULES]}
