"""Which published cases say something about a solved flowsheet (T1401; the rule is D901).

Every unit, and every phase equilibrium, is held against the entries of the index (`ranges.py`). A case is named only if

- it compares the same thing: a unit of the same type, or an equilibrium of the same phases,
- it contains every component that is present, and
- for an equilibrium: it was calculated with the same method. (For a unit another method is a difference.)

What is left is a list of facts, not a judgement: `differences` (method, parameters, temperature, pressure, composition; with both
sides) and `unknown`, the conditions that the case does not state. The verdict of an item is

    "covered"   a case without a difference and without an unknown condition, or the flowsheet is the one that the case solves
    "partly"    a case that differs, or does not say everything
    "none"      no case

There is no score. Several units of one case with the same components, method and parameters are taken together: their conditions are
points of one series, as those of a measured mixture.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from .ranges import PHASES, component_key, fingerprint, parameters

PRESENT = 1e-6  # mole fraction from which a component counts, as in Data quality
# Room for rounded values in the sources and for the last digits of a solution. Not a judgement of what is near enough.
ROOM_T, ROOM_P, ROOM_X = 0.5, 0.01, 0.005  # K, relative, mole fraction
COLUMNS = {"shortcut_column", "distillation_column", "absorber", "stripper", "stage_column", "rate_based_column", "reactive_column"}
_BOUNDARY = {"feed", "product"}
VERDICTS = ("covered", "partly", "none")


def _join(a: list[float] | None, b: list[float] | None) -> list[float] | None:
    return [min(a[0], b[0]), max(a[1], b[1])] if a and b else a or b


def series(entries: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Entries of one case that differ only in their conditions, as one entry with a list of units."""
    groups: dict[str, dict[str, Any]] = {}
    for e in entries:
        same = repr([e[k] for k in ("case", "subject", "type", "calculation", "phases", "methods", "enthalpy", "parameters")]) + repr(
            sorted(e["components"] or {}))
        known = groups.get(same)
        if known is None:
            groups[same] = {**e, "units": [e["unit"]] if e["unit"] else []}
            continue
        for field in ("temperature", "pressure"):
            known[field] = _join(known[field], e[field])
        a, b = known["composition"] or {}, e["composition"] or {}
        known["composition"] = {k: _join(a.get(k), b.get(k)) for k in {**a, **b}} or None
        known["units"] = [*known["units"], e["unit"]]
        known["points"] += e["points"]
        known["compared"] = list(dict.fromkeys(known["compared"] + e["compared"]))
    return list(groups.values())


def _value(state: Mapping[str, Any], field: str) -> float | None:
    return (state.get(field) or {}).get("value")


def _conditions(states: list[Mapping[str, Any]], around: list[Mapping[str, Any]], keys: Mapping[str, str],
                profile: Mapping[str, Any] | None) -> dict[str, Any]:
    inside = {name: s["values"] for name, s in ((profile or {}).get("series") or {}).items() if s.get("values")}
    temperatures = [T for s in states if (T := _value(s, "temperature")) is not None] + inside.get("temperature", [])
    pressures = [P for s in states if (P := _value(s, "pressure")) is not None]
    composition = {}
    for c, key in keys.items():
        values = [s["mole_fractions"].get(c, 0.0) for s in around if s.get("mole_fractions")] + inside.get(f"x_{c}", []) + inside.get(f"y_{c}", [])
        if values and max(values) > PRESENT:
            composition[key] = [min(values), max(values)]
    return {"temperature": [min(temperatures), max(temperatures)] if temperatures else None,
            "pressure": [min(pressures), max(pressures)] if pressures else None, "composition": composition}


def _phases(unit: Mapping[str, Any], outlets: list[Mapping[str, Any]]) -> list[str]:
    """Phases that are in equilibrium in the unit or in one of its outlets."""
    if unit["type"] in PHASES:
        return PHASES[unit["type"]]
    if unit["type"] == "liquid_liquid_extractor":
        return ["liquid-liquid"]
    if unit["type"] in COLUMNS or any(1e-9 < (_value(s, "vapor_fraction") or 0) < 1 - 1e-9 for s in outlets):
        return ["vapour-liquid"]
    return []


def items(doc: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The units and phase equilibria of a solved flowsheet with the conditions at which they stand."""
    results = doc["results"]
    keys = {c["id"]: component_key(c) for c in doc["components"]}
    names = {component_key(c): c["name"] for c in doc["components"]}
    out = []
    for unit in doc["units"]:
        if unit["type"] in _BOUNDARY:
            continue
        ends = [(s, results["streams"].get(s["id"])) for s in doc["streams"] if unit["id"] in (s["from"]["unit"], s["to"]["unit"])]
        flowing = [(s, state) for s, state in ends if state and _value(state, "molar_flow")]
        around = [state for _, state in flowing]
        outlets = [state for s, state in flowing if s["from"]["unit"] == unit["id"]]
        if not around:
            continue
        thermo = unit.get("thermo") or doc["thermo"]
        profile = (results.get("profiles") or {}).get(unit["id"])
        phases = _phases(unit, outlets)
        for subject, states in (("unit", around), *([("equilibrium", outlets)] if phases else [])):
            seen = _conditions(states, around, keys, profile)
            present = list(seen["composition"])
            out.append({"subject": subject, "unit": unit["id"], "label": unit.get("label"), "type": unit["type"],
                        "phases": phases if subject == "equilibrium" else [], "method": thermo["package"],
                        "enthalpy": thermo.get("enthalpy"), "parameters": parameters(thermo, keys, present),
                        "components": {k: names[k] for k in present}, **seen})
    return out


def _outside(here: list[float], case: list[float], room: float) -> bool:
    return here[0] < case[0] - room or here[1] > case[1] + room


def compare(item: Mapping[str, Any], entry: Mapping[str, Any]) -> dict[str, Any] | None:
    """Differences between an item of the flowsheet and an entry of the index; None if the entry does not speak about it."""
    if entry["subject"] != item["subject"] or not set(item["components"]) <= set(entry["components"] or {}) or not item["components"]:
        return None
    if item["subject"] == "unit" and entry["type"] != item["type"]:
        return None
    if item["subject"] == "equilibrium" and (item["method"] not in entry["methods"] or not set(item["phases"]) <= set(entry["phases"])):
        return None
    differences: list[dict[str, Any]] = []
    unknown = []
    here, there = (item["method"], item["enthalpy"]), (entry["methods"], entry["enthalpy"])
    if here[0] not in there[0] or (item["subject"] == "unit" and here[1] != there[1]):
        differences.append({"what": "method", "here": [m for m in here if m], "case": [m for m in (*there[0], there[1]) if m]})
    # Parameters of components that are not here do not matter.
    theirs = [p for p in entry["parameters"] if set(p[1:3] if p[0] == "pair" else p[1:2]) <= set(item["components"])]
    if here[0] in there[0] and theirs != item["parameters"]:
        differences.append({"what": "parameters", "here": item["parameters"], "case": theirs})
    for field, room in (("temperature", ROOM_T), ("pressure", None)):
        if entry[field] is None or item[field] is None:
            unknown.append(field)
        elif _outside(item[field], entry[field], ROOM_P * entry[field][1] if room is None else room):
            differences.append({"what": field, "here": item[field], "case": entry[field]})
    stated = entry["composition"] or {}
    if set(entry["components"]) - set(stated):
        unknown.append("composition")
    for key, there_x in stated.items():
        here_x = item["composition"].get(key, [0.0, 0.0])
        if _outside(here_x, there_x, ROOM_X):
            differences.append({"what": "composition", "component": key, "name": entry["components"][key], "here": here_x, "case": there_x})
    return {"differences": differences, "unknown": unknown}


def _pairs(item: Mapping[str, Any], entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """For a mixture of three or more: the cases with the same method that contain a pair of it."""
    keys = sorted(item["components"])
    if item["subject"] != "equilibrium" or len(keys) < 3:
        return []
    usable = [e for e in entries if e["subject"] == "equilibrium" and item["method"] in e["methods"] and set(item["phases"]) <= set(e["phases"])]
    return [{"pair": [a, b], "names": [item["components"][a], item["components"][b]],
             "cases": sorted({e["case"] for e in usable if {a, b} <= set(e["components"])})}
            for n, a in enumerate(keys) for b in keys[n + 1:]]


def match(doc: Mapping[str, Any], index: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Every unit and phase equilibrium of a solved flowsheet with its verdict, its cases and, without a case, the reason."""
    mark = fingerprint(doc)
    known = {key for e in index for key in e["components"] or {}}
    entries = series(index)
    out = []
    for item in items(doc):
        cases: dict[str, dict[str, Any]] = {}
        for e in entries:
            found = compare(item, e)
            own = e["flowsheet"] == mark and item["unit"] in e["units"] and e["subject"] == item["subject"]
            if found is None and not own:
                continue
            found = {"differences": [], "unknown": []} if own or found is None else found
            row = {k: e[k] for k in ("case", "title", "evidence", "source", "units", "methods", "points", "compared")} | found | {"own": own}
            best = cases.get(e["case"])
            if best is None or _order(row) < _order(best):
                cases[e["case"]] = row
        rows = sorted(cases.values(), key=lambda r: (*_order(r), r["case"]))
        verdict = "none" if not rows else "partly" if rows[0]["differences"] or rows[0]["unknown"] else "covered"
        without = [name for key, name in item["components"].items() if key not in known]
        # Cases of the same mixture that were calculated with other methods: a hint, no evidence for the method used here.
        others = sorted({m for e in entries if item["subject"] == e["subject"] == "equilibrium" and set(item["phases"]) <= set(e["phases"])
                         and set(item["components"]) <= set(e["components"]) for m in e["methods"]} - {item["method"]})
        out.append({**item, "verdict": verdict, "cases": rows, "without_case": without, "other_methods": others if verdict == "none" else [],
                    "pairs": _pairs(item, entries)})
    return out


def _order(row: Mapping[str, Any]) -> tuple[Any, ...]:
    """Fewest differences first; only the order of a list, nothing is shown of it."""
    return (not row["own"], len({d["what"] for d in row["differences"]}) + len(row["unknown"]), len(row["differences"]))


def summary(rows: Iterable[Mapping[str, Any]]) -> dict[str, dict[str, int]]:
    """How many units and equilibria have which verdict: counts, never one number for the flowsheet."""
    counts = {subject: dict.fromkeys(VERDICTS, 0) for subject in ("unit", "equilibrium")}
    for r in rows:
        counts[r["subject"]][r["verdict"]] += 1
    return counts
