"""Azeotropes and second liquids that each property method gives for the components of a flowsheet (T1414).

    behaviour(doc, {"methods"?: [ids], "pressures"?: [Pa], "temperatures"?: [K], "budget"?: seconds per method}) ->
        {"ok", "issues", "conditions": {"pressures", "temperatures", "from"}, "methods": [...], "disagreements": [...]}

Per method `pairs` holds every pair at every pressure:

    {"i", "j", "pressure", "status", "azeotropes": [{"kind", "x", "temperature"}], "liquids": [{"temperature", "x": [x', x''], "boiling"}]}

with x the mole fraction of i. `status` is
- `searched`: both questions are answered for the pair;
- `gas`: one component is above its critical point where the other boils, or follows Henry's law, so the liquid does not reach
  over all compositions. An azeotrope in a part of the range is not looked for;
- `failed`: the method gives no boiling point somewhere;
- `unfinished`: the time was over before the pair was done. The budget is looked at between the searches, so one of them can go beyond it.

The searches are those the engine has: the flash with two liquids (`adapters/phase_split.py`) at the boiling point and at the
temperatures of the flowsheet, and the azeotropes of `synthesis/screening.py`; three components with `ternary.py`, for activity
methods and where no pair splits. The equations of state are asked for two liquids first, because on the boiling line of a liquid
that would split they have azeotropes without meaning. A pair that splits when it boils gets its heterogeneous azeotrope only.
Not looked for: azeotropes of four and more components, and of three with an equation of state (`triples` says so).

The conditions are the pressures (lowest and highest) and liquid temperatures of the streams that leave the separators of a solved
flowsheet; without results, the pressures that the user entered; else 1 atm. 25 °C is always added for the second liquid.
"""

from __future__ import annotations

import itertools
import math
import time
from typing import Any

from ..adapter import Issue, Severity
from ..adapters.reference import _EQUILIBRIUM_UNITS, _Thermo
from ..diagrams import DiagramError, _issue, _subset
from ..models import Flowsheet, load
from ..synthesis.screening import _TERNARY_AZEOTROPES, obstacles
from . import catalogue
from .parameters import _Data, _needs, draft, requested, with_method

ATM = 101325.0
AMBIENT = 298.15
BUDGET = 60.0  # s per method
_MIXTURES = (.5, .2, .8, .05, .95)  # compositions tried for a second liquid
_SAME = 1.02  # pressures closer than this are one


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


def _liquids(th: _Thermo, z: float, **spec: float) -> tuple[Any, list[float]] | None:
    """State and the fractions of i in its two liquids, or None for one liquid."""
    try:
        state = th.flash_raw([z, 1 - z], **spec)
    except Exception:  # noqa: BLE001 — no such state for this method: nothing is known, and the azeotrope search will say so
        return None
    found = list(getattr(state, "liquids", None) or [])
    return (state, sorted(float(phase.zs[0]) for phase in found)) if len(found) == 2 else None


def _split(th: _Thermo, P: float, temperatures: list[float], over: Any) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Second liquids of a pair at its boiling point and at the temperatures, and its heterogeneous azeotrope."""
    if not getattr(th.flasher, "pairs", None):
        return [], []
    liquids, azeotropes = [], []
    boiling = math.inf
    for z in _MIXTURES:
        if over():
            break
        found = _liquids(th, z, P=P, VF=0.0)
        if found:
            state, x = found
            boiling = float(state.T)
            liquids.append({"temperature": boiling, "x": x, "boiling": True})
            y = float(state.gas.zs[0])
            if x[0] < y < x[1]:
                azeotropes.append({"kind": "heterogeneous", "x": y, "temperature": boiling})
            break
    for T in temperatures:
        found = next(filter(None, (_liquids(th, z, T=T, P=P) for z in _MIXTURES)), None) if T < boiling - .01 and not over() else None
        if found:
            liquids.append({"temperature": T, "x": found[1], "boiling": False})
    return liquids, azeotropes


def _pair(fs: Flowsheet, i: str, j: str, P: float, temperatures: list[float], split: bool, over: Any) -> dict[str, Any]:
    row: dict[str, Any] = {"i": i, "j": j, "pressure": P, "status": "searched", "azeotropes": [], "liquids": []}
    pair = _subset(fs, [i, j])
    if pair.thermo.henry_components and fs.thermo.package in ("NRTL", "WILSON"):
        return {**row, "status": "gas"}
    th = _Thermo(pair)
    critical = list(zip(th.constants.Tcs, th.constants.Pcs, th.props.VaporPressures))
    if any(P >= Pc for _, Pc, _ in critical) or min(Tc for Tc, _, _ in critical) <= max(float(vapor.solve_property(P) or 0) for *_, vapor in critical):
        return {**row, "status": "gas"}
    if split:
        row["liquids"], row["azeotropes"] = _split(th, P, temperatures, over)
        if any(liquid["boiling"] for liquid in row["liquids"]):
            return row
        if over():
            return {**row, "status": "unfinished"}
    try:
        found, failed = obstacles(pair, [i, j], P)
    except DiagramError:  # j is the more volatile one over the whole range
        found, failed = [], []
    for reason in found:
        number = {figure.quantity: figure.value for figure in reason.figures}
        if reason.code == "azeotrope":
            row["azeotropes"].append({"kind": "homogeneous", "x": number[f"x_{i}"], "temperature": number["temperature"]})
        elif split:  # a gap too narrow for the compositions above; its two ends are not known
            row["liquids"].append({"temperature": number["temperature"], "x": None, "boiling": True})
    return {**row, "status": "failed"} if failed or (found and not row["azeotropes"] and not row["liquids"]) else row


def _triples(fs: Flowsheet, rows: list[dict[str, Any]], pressures: list[float], over: Any) -> dict[str, Any]:
    """Azeotropes of three components, where every pair was searched and boils with one liquid."""
    from .. import ternary

    ids = [c.id for c in fs.components]
    whole = {(frozenset((r["i"], r["j"])), r["pressure"]) for r in rows
             if r["status"] == "searched" and not any(liquid["boiling"] for liquid in r["liquids"])}
    out: dict[str, Any] = {"searched": 0, "left_out": 0, "unfinished": 0, "azeotropes": []}
    if fs.thermo.package not in _TERNARY_AZEOTROPES:
        return {**out, "left_out": math.comb(len(ids), 3) * len(pressures)}
    for P in pressures:
        for three in itertools.combinations(ids, 3):
            if any((frozenset(two), P) not in whole for two in itertools.combinations(three, 2)):
                out["left_out"] += 1
            elif over():
                out["unfinished"] += 1
            else:
                try:
                    mix = ternary._Mixture(fs, {"components": list(three)}, _TERNARY_AZEOTROPES)
                    middle = sum(float(p.solve_property(P)) for p in mix.vapor_pressures) / 3
                    for x in ternary._ternary_azeotropes(lambda x: mix.boil(x, P, middle)):
                        out["azeotropes"].append({"components": list(three), "x": [float(v) for v in x], "pressure": P, "temperature": float(mix.boil(x, P, middle)[0])})
                    out["searched"] += 1
                except Exception:  # noqa: BLE001 — no boiling point somewhere: not known
                    out["left_out"] += 1
    return out


def _method(doc: dict[str, Any], data: _Data, method: str, at: dict[str, Any], budget: float) -> dict[str, Any]:
    needs = _needs(data, method)
    limits = {limit["code"] for limit in catalogue()["methods"][method]["limits"]}
    ids = [c.id for c in data.fs.components]
    bonded = {cas for limit in catalogue()["methods"][method]["limits"] for cas in limit.get("components", ()) if limit["effect"] == "cannot"}
    if needs or method in ("PITZER", "IAPWS97") or ("two_components" in limits and len(ids) != 2) or bonded & {c.cas for c in data.fs.components}:
        return {"method": method, "status": "not_usable", "pairs": [], "triples": None}
    pairs = [(i, j, P) for P in at["pressures"] for i, j in itertools.combinations(ids, 2)]
    if "no_azeotrope" in limits:  # Raoult's law: one liquid, and K_i/K_j does not depend on the composition
        return {"method": method, "status": "by_definition", "pairs": [], "triples": None}
    fs = load(draft(with_method(doc, method)))
    end = time.perf_counter() + budget

    def over() -> bool:
        return time.perf_counter() > end

    temperatures = sorted({AMBIENT, *at["temperatures"]})
    rows = []
    for i, j, P in pairs:
        if over():
            rows.append({"i": i, "j": j, "pressure": P, "status": "unfinished", "azeotropes": [], "liquids": []})
            continue
        try:
            rows.append(_pair(fs, i, j, P, temperatures, "one_liquid" not in limits, over))
        except Exception:  # noqa: BLE001 — the method cannot be set up for this pair or stops: not known
            rows.append({"i": i, "j": j, "pressure": P, "status": "failed", "azeotropes": [], "liquids": []})
    triples = _triples(fs, rows, at["pressures"], over) if len(ids) > 2 else None
    unfinished = any(r["status"] == "unfinished" for r in rows) or bool(triples and triples["unfinished"])
    return {"method": method, "status": "unfinished" if unfinished else "finished", "pairs": rows, "triples": triples}


def kind(row: dict[str, Any]) -> str | None:
    """What a method says about a pair in one word, or None where it says nothing."""
    if row["liquids"]:
        return "two_liquids"
    return ("azeotrope" if row["azeotropes"] else "none") if row["status"] == "searched" else None


def disagreements(methods: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Pairs for which the methods do not say the same: {"i", "j", "pressure", "answers": {word: [methods]}}.
    Two azeotropes count as the same word, whatever their composition; `spread` is the largest distance between them."""
    seen: dict[tuple[str, str, float], dict[str, Any]] = {}
    ideal = [m["method"] for m in methods if m["status"] == "by_definition"]
    for m in methods:
        for row in m["pairs"]:
            word = kind(row)
            if word is None:
                continue
            entry = seen.setdefault((row["i"], row["j"], row["pressure"]), {"answers": {}, "x": []})
            entry["answers"].setdefault(word, []).append(m["method"])
            entry["x"] += [a["x"] for a in row["azeotropes"]]
    out = []
    for (i, j, P), entry in seen.items():
        if ideal:
            entry["answers"].setdefault("none", []).extend(ideal)
        if len(entry["answers"]) > 1:
            x = entry["x"]
            out.append({"i": i, "j": j, "pressure": P, "answers": entry["answers"], "spread": max(x) - min(x) if x else None})
    return out


def _numbers(request: dict[str, Any], name: str) -> list[float] | None:
    values = request.get(name)
    if values is None:
        return None
    if not isinstance(values, list) or not 0 < len(values) <= 4 or any(
            isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0 for v in values):
        raise DiagramError("out_of_range", target=name, spec=name, min=0, max=None)
    return sorted({float(v) for v in values})


def behaviour(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """See the head of this file; never raises for bad input."""
    nothing: dict[str, Any] = {"ok": False, "conditions": None, "methods": [], "disagreements": []}
    wanted = requested(request)
    if isinstance(wanted, Issue):
        return {**nothing, "issues": [wanted]}
    try:
        at = conditions(doc)
        given = {name: values for name in ("pressures", "temperatures") if (values := _numbers(request, name))}
        if given:
            at |= {**given, "from": "request"}
        budget = (_numbers({"budget": [request["budget"]]}, "budget") or [BUDGET])[0] if "budget" in request else BUDGET
        data = _Data(load(draft(doc)))
        rows = [_method(doc, data, method, at, budget) for method in wanted]
    except DiagramError as exc:
        return {**nothing, "issues": [_issue(Severity.ERROR, exc.code, **exc.params)]}
    except (ValueError, TypeError, AttributeError, KeyError) as exc:  # an invalid document, or a component without data
        return {**nothing, "issues": [_issue(Severity.ERROR, "unknown_component_data", detail=str(exc)[:200])]}
    return {"ok": True, "issues": [], "conditions": at, "methods": rows, "disagreements": disagreements(rows)}
