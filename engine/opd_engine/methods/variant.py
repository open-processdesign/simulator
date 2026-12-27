"""The flowsheet as another property method sees it, and the conditions at which it separates its mixtures (T1413 to T1415).

- `with_method`: another method and no results. A k_ij that the user entered belongs to the equation that it was fitted with, so it
  goes along only between Peng–Robinson, PRSV and tc-PR, which share their k_ij in the tables too (D933).
- `candidate`: the same, and a gas (a light gas of `methods.json`, or above its critical temperature) follows Henry's law where the method offers it (NRTL, Wilson), the user has
  not chosen the gases himself, and a constant is known for every solvent. That is what the suggestion (T101) does for water.
- `variants`: the property method and parameters with which the site solves its copies of a flowsheet (T1418). The method of the
  flowsheet itself stays exactly as the user has it.
- `conditions`: the pressures (lowest and highest) and liquid temperatures of the streams that leave the separators of a solved
  flowsheet; without results, the pressures that the user entered; else 1 atm.
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Any

from ..adapter import Issue
from ..adapters.henry import henry
from ..adapters.reference import _EQUILIBRIUM_UNITS, _HENRY_PACKAGES
from . import catalogue

ATM = 101325.0
AMBIENT = 298.15
_SAME = 1.02  # pressures closer than this are one
_SHARED_KIJ = frozenset({"PR", "PRSV", "TCPR"})


def _values(streams: list[dict[str, Any]], name: str) -> list[float]:
    values = ((s.get(name) or {}).get("value") for s in streams)
    return [float(v) for v in values if isinstance(v, (int, float)) and math.isfinite(v) and v > 0]


def _ends(values: list[float]) -> list[float]:
    low, high = min(values), max(values)
    return [low] if high <= _SAME * low else [low, high]


def conditions(doc: dict[str, Any]) -> dict[str, Any]:
    """Pressures and liquid temperatures at which the flowsheet separates its mixtures, and where they come from."""
    separators = {u.get("id") for u in doc.get("units") or [] if u.get("type") in _EQUILIBRIUM_UNITS}
    solved = ((doc.get("results") or {}).get("streams") or {})
    products = [solved[s["id"]] for s in doc.get("streams") or [] if (s.get("from") or {}).get("unit") in separators and s.get("id") in solved]
    pressures = _values(products, "pressure")
    if pressures:
        liquid = [s for s in products if ((s.get("vapor_fraction") or {}).get("value") or 0) < 1]
        found = _values(liquid, "temperature")
        return {"pressures": _ends(pressures), "temperatures": [min(found), max(found)] if found else [], "from": "results"}
    entered = _values([s.get("state") or {} for s in doc.get("streams") or []] + [u.get("specs") or {} for u in doc.get("units") or []], "pressure")
    return {"pressures": _ends(entered) if entered else [ATM], "temperatures": [], "from": "inputs" if entered else "default"}


def with_method(doc: dict[str, Any], method: str) -> dict[str, Any]:
    """The same flowsheet with another property method and without results. Methods of single units stay."""
    thermo = doc.get("thermo") or {}
    own = thermo.get("package")
    if own == method:
        return {**doc, "results": None}
    changed = {k: v for k, v in thermo.items() if k != "enthalpy"}  # chosen for the other method
    if not {own, method} <= _SHARED_KIJ:
        changed["binary_parameters"] = [p for p in thermo.get("binary_parameters") or [] if str(p.get("name", "")).lower() != "kij"]
    return {**doc, "results": None, "thermo": {**changed, "package": method}}


def draft(doc: dict[str, Any]) -> dict[str, Any]:
    """Components and method only, so that an unfinished flowsheet can be read."""
    return {"format": "opd-flowsheet", "version": "0.1", "name": doc.get("name") or "draft", "components": doc.get("components", []),
            "thermo": doc.get("thermo") or {"package": "PR"}, "units": [], "streams": []}


@lru_cache(maxsize=4096)
def _critical(cas: str | None) -> float | None:
    from chemicals import Tc

    return Tc(cas) if cas else None


def gases(doc: dict[str, Any], at: dict[str, Any]) -> list[str]:
    """Components above their critical temperature wherever the flowsheet has a liquid; without results, at 25 °C."""
    T = min(at["temperatures"], default=AMBIENT)
    return [c["id"] for c in doc.get("components") or [] if (Tc := _critical(c.get("cas"))) is not None and Tc < T]


@lru_cache(maxsize=4096)
def is_light_gas(formula: str) -> bool:
    """One of the gases of `methods.json`, whatever the order of the elements in the formula."""
    from chemicals import simple_formula_parser

    try:
        return simple_formula_parser(formula) in [simple_formula_parser(gas) for gas in catalogue()["families"]["light_gas"]]
    except ValueError:
        return False


@lru_cache(maxsize=4096)
def _formula(cas: str | None) -> str:
    from chemicals import search_chemical

    try:
        return search_chemical(cas).formula if cas else ""
    except ValueError:
        return ""


def candidate(doc: dict[str, Any], method: str, at: dict[str, Any]) -> dict[str, Any]:
    changed = with_method(doc, method)
    if method not in _HENRY_PACKAGES or (doc.get("thermo") or {}).get("henry_components"):
        return changed
    dissolved = {*gases(doc, at), *(c["id"] for c in doc["components"] if is_light_gas(c.get("formula") or _formula(c.get("cas"))))}
    solvents = [c for c in doc["components"] if c["id"] not in dissolved]
    known = [c["id"] for c in doc["components"] if c["id"] in dissolved and solvents and all(henry(c["cas"], s.get("cas")) for s in solvents)]
    return {**changed, "thermo": {**changed["thermo"], "henry_components": known}} if known else changed


def variants(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """variants(doc, {"methods"?: [ids]}) -> {"ok", "issues", "methods": [{"method", "thermo"}]}; nothing is solved."""
    from .parameters import requested

    wanted = requested(request)
    if isinstance(wanted, Issue):
        return {"ok": False, "issues": [wanted], "methods": []}
    at, own = conditions(doc), doc.get("thermo") or {}
    return {"ok": True, "issues": [], "methods": [
        {"method": m, "thermo": own if own.get("package") == m else candidate(doc, m, at)["thermo"]} for m in wanted]}
