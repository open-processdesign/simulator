"""What each published case of `validation/` covers, read from the case files (T1400).

`index` turns the cases into entries, one for each thing that a case compares:

    {"case", "title", "group", "evidence": "experiment" | "textbook" | "standard" | "simulator", "source",
     "subject": "equilibrium" | "unit" | "stream" | "calculation", "unit": id or None, "type": unit type or None,
     "calculation": name or None, "phases": ["vapour-liquid", "liquid-liquid"], "components": {key: name} or None,
     "labels": names without a registry number, "methods": [...] or None, "enthalpy": method or None, "parameters": [...],
     "temperature": [low, high] in K or None, "pressure": [low, high] in Pa or None,
     "composition": {key: [low, high]} or None, "compared": [paths], "points": number of compared values,
     "flowsheet": fingerprint of the flowsheet that the case solves, or None}

Only what a file states goes in: feeds, specifications, conditions of a calculation, and the reference values. Nothing is solved,
and `None` means that the case does not say it. The phase equilibrium of a drum is at the conditions of the drum and its outlets;
the state of its feed is a condition of the unit only. A calculation that is asked for a temperature has the printed one as its
condition, not the starting value in the request. The components of a unit are those that can reach it from the feeds and the
reactions before it. A component is known by its CAS number, or by its properties if it has none (`component_key`).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from typing import Any

from ..benchmark import _UNITS

# Specifications that are a condition of the fluid itself; the temperature of a coolant or of the air is not.
_TEMPERATURES = {"temperature", "hot_outlet_temperature", "cold_outlet_temperature", "condenser_temperature"}
_PRESSURES = {"pressure", "permeate_pressure"}
_DEGREES, _FORCES = {"K", "degC", "degF"}, {"Pa", "kPa", "bar", "atm", "psia"}
PHASES = {"flash": ["vapour-liquid"], "three_phase_flash": ["vapour-liquid", "liquid-liquid"], "decanter": ["liquid-liquid"]}
_BOUNDARY = {"feed", "product"}


def component_key(component: Mapping[str, Any]) -> str:
    """The CAS number; for a component without one everything that defines it, so that only the same substance has the same key."""
    if component.get("cas"):
        return str(component["cas"])
    return "own:" + json.dumps({k: component.get(k) for k in ("petroleum", "user")}, sort_keys=True)


def _ordered(name: str, i: str, j: str) -> tuple[str, str]:
    """A k_ij belongs to the pair; the parameters of activity models have a direction."""
    return (min(i, j), max(i, j)) if name == "kij" else (i, j)


def parameters(thermo: Mapping[str, Any], keys: Mapping[str, str], present: Iterable[str]) -> list[list[Any]]:
    """Parameters that the document itself brings, for the components that are present: pairs, K-values and Henry's law."""
    present = set(present)
    out: list[list[Any]] = [
        ["pair", *_ordered(p["name"], keys[p["i"]], keys[p["j"]]), p["name"], float(p["value"])]
        for p in thermo.get("binary_parameters") or []
        if {keys.get(p["i"]), keys.get(p["j"])} <= present and p.get("source") not in ("database", "default")]
    out += [["k", keys[k["component"]], json.dumps({a: b for a, b in k.items() if a not in ("component", "reference")}, sort_keys=True)]
            for k in thermo.get("k_values") or [] if keys.get(k["component"]) in present]
    out += [["henry", keys[c]] for c in thermo.get("henry_components") or [] if keys.get(c) in present]
    return sorted(out, key=json.dumps)


def _plain(value: Any) -> Any:
    """The same numbers written alike, without what is empty."""
    if isinstance(value, Mapping):
        return {k: _plain(v) for k, v in value.items() if v not in (None, {}, [])}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    return float(value) if isinstance(value, int) and not isinstance(value, bool) else value


def fingerprint(doc: Mapping[str, Any], package: str | None = None) -> str:
    """What decides the solution of a flowsheet: components, method, units, specifications and feeds; not names, places or results."""
    thermo = {**doc["thermo"], "package": package or doc["thermo"]["package"]}
    thermo["binary_parameters"] = [{k: p[k] for k in ("i", "j", "name", "value")} for p in thermo.get("binary_parameters") or []]
    said = {"components": [[c["id"], component_key(c), c.get("correlations")] for c in doc["components"]], "thermo": thermo,
            "units": sorted(([u.get(k) for k in ("id", "type", "specs", "options", "thermo")] for u in doc["units"]), key=lambda u: u[0]),
            "streams": sorted(([s.get(k) for k in ("id", "from", "to", "state")] for s in doc["streams"]), key=lambda s: s[0]),
            "study": {k: v for k, v in (doc.get("study") or {}).items() if k in ("sets", "adjust")}}
    return hashlib.sha256(json.dumps(_plain(said), sort_keys=True).encode()).hexdigest()


def reaching(doc: Mapping[str, Any], keys: Mapping[str, str]) -> dict[str, set[str]]:
    """Components that can be in each unit: from the feeds and the reactions before it, recycles included."""
    found: dict[str, set[str]] = {u["id"]: set() for u in doc["units"]}
    for u in doc["units"]:
        for reaction in (u.get("options") or {}).get("reactions") or []:
            found[u["id"]] |= {keys[c] for c in reaction.get("stoichiometry", {}) if c in keys}
    feeds = {u["id"] for u in doc["units"] if u["type"] == "feed"}
    for s in doc["streams"]:
        if s["from"]["unit"] in feeds:
            fractions = (s.get("state") or {}).get("mole_fractions")
            # A feed without a composition can bring anything.
            found[s["from"]["unit"]] |= set(keys.values()) if fractions is None else {keys[c] for c, x in fractions.items() if x > 0}
    while True:
        before = sum(map(len, found.values()))
        for s in doc["streams"]:
            found[s["to"]["unit"]] |= found[s["from"]["unit"]]
        if sum(map(len, found.values())) == before:
            return found


class _Range:
    """Lowest and highest of the stated values."""

    def __init__(self) -> None:
        self.values: list[float] = []

    def add(self, value: float | None) -> None:
        if value is not None:
            self.values.append(float(value))

    def result(self) -> list[float] | None:
        return [min(self.values), max(self.values)] if self.values else None


class _Conditions:
    def __init__(self) -> None:
        self.T, self.P, self.x = _Range(), _Range(), {}

    def fractions(self, fractions: Mapping[str, float] | None, keys: Mapping[str, str]) -> None:
        """A complete composition: a component that is not named is absent."""
        if fractions is not None:
            for c, key in keys.items():
                self.fraction(key, fractions.get(c, 0.0))

    def fraction(self, key: str, value: float) -> None:
        self.x.setdefault(key, _Range()).add(value)

    def state(self, state: Mapping[str, Any] | None, keys: Mapping[str, str]) -> None:
        state = state or {}
        self.T.add((state.get("temperature") or {}).get("value"))
        self.P.add((state.get("pressure") or {}).get("value"))
        self.fractions(state.get("mole_fractions"), keys)

    def result(self, present: Iterable[str]) -> dict[str, Any]:
        present = set(present)
        composition = {k: r.result() for k, r in sorted(self.x.items()) if k in present}
        return {"temperature": self.T.result(), "pressure": self.P.result(), "composition": composition or None}


def _si(value: float, unit: str) -> float:
    factor, offset = _UNITS[unit]
    return value * factor + offset


def _entry(case: Mapping[str, Any], subject: str, **values: Any) -> dict[str, Any]:
    return {"case": case["id"], "title": case["title"], "group": case["group"], "evidence": case["source"]["kind"],
            "source": {k: case["source"][k] for k in ("text", "url", "data") if k in case["source"]}, "subject": subject,
            "unit": None, "type": None, "calculation": None, "phases": [], "components": None, "labels": [], "methods": None,
            "enthalpy": None, "parameters": [], "temperature": None, "pressure": None, "composition": None, "compared": [],
            "points": 0, "flowsheet": None, **values}


def _bubble(case: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The measured points, those with one liquid and those with two apart: they do not cover the same."""
    keys = {c["id"]: component_key(c) for c in case["components"]}
    names = {component_key(c): c["name"] for c in case["components"]}
    (given, fixed), = case["fixed"].items()
    solved = "pressure" if given == "temperature" else "temperature"
    out = []
    for liquids, phases in ((1, ["vapour-liquid"]), (2, ["vapour-liquid", "liquid-liquid"])):
        points = [p for p in case["points"] if p.get("liquids", 1) == liquids]
        if not points:
            continue
        seen = _Conditions()
        ranges = {"temperature": seen.T, "pressure": seen.P}
        ranges[given].add(_si(fixed["value"], fixed["unit"]))
        for p in points:
            ranges[solved].add(_si(p[solved], case["units"][solved]))
            seen.fractions(p["x"], keys)
            for c, y in p["y"].items():
                seen.fraction(keys[c], y)
            if len(p["y"]) == len(keys) - 1:  # the last fraction of the vapour follows from the others
                (last,) = set(keys) - set(p["y"])
                seen.fraction(keys[last], 1 - sum(p["y"].values()))
        out.append(_entry(case, "equilibrium", phases=phases, components=names, methods=list(case["models"]), compared=[solved, "y"],
                          points=sum(1 + len(p["y"]) for p in points), **seen.result(names)))
    return out


def _flowsheet(case: Mapping[str, Any], doc: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The units whose own results, or whose outlets, are compared; a compared feed is evidence for the properties of a stream."""
    keys = {c["id"]: component_key(c) for c in doc["components"]}
    names = {component_key(c): c["name"] for c in doc["components"]}
    units, streams = {u["id"]: u for u in doc["units"]}, {s["id"]: s for s in doc["streams"]}
    reach = reaching(doc, keys)
    checks: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for check in case["checks"]:
        where, name, *_ = check["path"].split(".")
        if where == "streams" and units[streams[name]["from"]["unit"]]["type"] == "feed":
            checks.setdefault(("stream", name), []).append(check)
        elif where == "streams":
            checks.setdefault(("unit", streams[name]["from"]["unit"]), []).append(check)
        else:
            checks.setdefault(("unit", name), []).append(check)
    out, mark = [], fingerprint(doc, case.get("package"))
    for (subject, name), rows in checks.items():
        if subject == "stream":
            unit, around, thermo = None, [streams[name]], doc["thermo"]
            present = reach[streams[name]["from"]["unit"]]
        else:
            unit = units[name]
            around, present = [s for s in doc["streams"] if name in (s["from"]["unit"], s["to"]["unit"])], reach[name]
            thermo = unit.get("thermo") or doc["thermo"]
        outlets = [s for s in around if s["from"]["unit"] == name]
        entry = _entry(case, subject, unit=name if unit else None, type=unit["type"] if unit else None,
                       components={k: names[k] for k in sorted(present)},
                       methods=[case.get("package") or thermo["package"]], enthalpy=thermo.get("enthalpy"),
                       parameters=parameters(thermo, keys, present), compared=[c["path"] for c in rows], points=len(rows), flowsheet=mark,
                       **_around(case["checks"], unit, around, around, keys).result(present))
        out.append(entry)
        if unit and unit["type"] in PHASES:
            out.append({**entry, "subject": "equilibrium", "phases": PHASES[unit["type"]],
                        **_around(case["checks"], unit, around, outlets, keys).result(present)})
    return out


def _around(checks: list[dict[str, Any]], unit: Mapping[str, Any] | None, streams: list[dict[str, Any]], states: list[dict[str, Any]],
            keys: Mapping[str, str]) -> _Conditions:
    """Compositions of all `streams` around a unit, temperatures and pressures of `states`, and the specifications of the unit."""
    seen = _Conditions()
    for s in streams:
        state = s.get("state") or {}
        seen.state(state if s in states else {"mole_fractions": state.get("mole_fractions")}, keys)
    for spec, quantity in ((unit or {}).get("specs") or {}).items():
        if spec in _TEMPERATURES:
            seen.T.add(quantity["value"])
        elif spec in _PRESSURES:
            seen.P.add(quantity["value"])
    _references(checks, unit["id"] if unit else "", {s["id"] for s in streams}, {s["id"] for s in states}, seen, keys)
    return seen


def _references(checks: Iterable[Mapping[str, Any]], unit: str, around: set[str], states: set[str], seen: _Conditions,
                keys: Mapping[str, str]) -> None:
    """Conditions of a unit that the source prints as a result: temperatures, pressures and mole fractions."""
    for c in checks:
        where, name, *rest = c["path"].split(".")
        if "times" in c or "per" in c or (name not in around if where == "streams" else name != unit):
            continue
        quantity = rest[1] if where == "profiles" and rest[0] == "series" else rest[0]
        if quantity == "mole_fractions":
            seen.fraction(keys[rest[1]], _si(c["reference"], c["unit"]))
        elif where == "streams" and name not in states:
            continue
        elif quantity == "temperature" or quantity.endswith("_temperature") and where == "units":
            seen.T.add(_si(c["reference"], c["unit"]))
        elif quantity == "pressure":
            seen.P.add(_si(c["reference"], c["unit"]))


def _given(state: Mapping[str, Any], request: Mapping[str, Any], field: str) -> list[float]:
    values = [(state.get(field) or {}).get("value"), request.get(field)]
    return [v for v in values if isinstance(v, (int, float))]


def _calculation(case: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The conditions of all runs. What a request calls by a name only is a label: a name is no registry number."""
    seen, names, labels, methods, count, paths = _Conditions(), {}, set(), set(), 0, []
    partial = False
    for run in case.get("runs") or [case]:
        request, doc = run["request"], run.get("document") or case.get("document") or {}
        keys = {c["id"]: component_key(c) for c in doc.get("components") or []}
        names |= {component_key(c): c["name"] for c in doc.get("components") or []}
        if doc.get("thermo"):
            methods.add(doc["thermo"]["package"])
        state = ((doc.get("results") or {}).get("streams") or {}).get(request.get("stream")) or {}
        fractions = state.get("mole_fractions") or request.get("composition") or {}
        seen.fractions(fractions if fractions and set(fractions) <= set(keys) else None, keys)
        partial |= not keys
        labels |= set(fractions) - set(keys) | set(request.get("inlet_flows") or {})
        labels |= {s["formula"] for s in request.get("substances") or []}
        labels |= {c["name"] for c in request.get("components") or [] if isinstance(c, dict) and "name" in c}
        printed = [(c["path"].split(".")[-1], _si(c["reference"], c["unit"])) for c in run["checks"] if c["unit"] in _DEGREES]
        # "reboiler_temperature" belongs to "reboiler_pressure", if the request has one, and not to the pressure of the whole.
        places = [request[f"{name.removesuffix('_temperature')}_pressure"] for name, _ in printed
                  if name.endswith("_temperature") and f"{name.removesuffix('_temperature')}_pressure" in request]
        for value in [T for _, T in printed] or _given(state, request, "temperature"):
            seen.T.add(value)
        if not any(c["unit"] in _FORCES for c in run["checks"]):  # else a pressure is the answer, and the given one a start
            for value in places or _given(state, request, "pressure"):
                seen.P.add(value)
        count += len(run["checks"])
        paths += [c["path"] for c in run["checks"]]
    return [_entry(case, "calculation", calculation=case["calculation"], components=None if partial else names,
                   labels=sorted(labels), methods=sorted(methods) or None, compared=list(dict.fromkeys(paths)), points=count,
                   **seen.result(names))]


def describe(case: Mapping[str, Any], example: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
    """Entries of one case. `example` is the flowsheet that the case names, if it names one."""
    if case["kind"] == "bubble":
        return _bubble(case)
    if case["kind"] == "calculation":
        return _calculation(case)
    if case["kind"] != "flowsheet":
        raise ValueError(f"{case['id']}: unknown kind {case['kind']!r}")
    doc = case.get("document") or example
    if doc is None:
        raise ValueError(f"{case['id']}: the example {case.get('example')!r} is missing")
    return _flowsheet(case, doc)


def index(cases: Iterable[Mapping[str, Any]], examples: Mapping[str, Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Entries of all cases; `examples` holds the flowsheets by the file name that a case gives."""
    return [entry for case in cases for entry in describe(case, examples.get(case.get("example", "")))]
