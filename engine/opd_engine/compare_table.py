"""Compare a solved flowsheet with the stream table of another program (T542).

The table is a CSV file that a person with a licence exports or types; nothing is read from the other program itself:

    # program: CHEMCAD 8.1.0
    # method: SRK
    stream,unit,1,2,3
    here,,S1,S2,S3                      names of the same streams in the flowsheet; without this row the names are equal
    temperature,degC,25,654,25
    pressure,bar,1.013,32,1.013
    molar_flow,kmol/h,58.455,58.455,29.7
    mass_flow.toluene,kg/h,0,0,2736.6   also molar_flow.ID, mole_fractions.ID and mass_fractions.ID
    enthalpy_flow,MMBtu/h,-0.2075,0.8603,0.3386
    enthalpy_from,,,1,                  see below

An empty cell is not compared. A comparison says something only if both programs solved the same problem. So the feeds
are checked first, and the property method if the table names it.

Enthalpies have another zero in every program. `enthalpy_from` names, for a stream, an earlier stream with the same
content; the change between the two is compared. Rows of `enthalpy_flow` without it are left out and reported.
"""

from __future__ import annotations

import csv
import io
import math
from typing import Any

from .benchmark import _UNITS

LIMITS = {"temperature": 1.0, "fraction": 0.01, "relative": 0.02}  # K, difference of fractions, share of the value
SAME_FEED = {"temperature": 0.1, "fraction": 1e-3, "relative": 2e-3}  # the digits that a table prints
_FRACTIONS = ("vapor_fraction", "mole_fractions", "mass_fractions")
_TRACE = 1e-3  # a component flow below this share of the stream is compared with the share, not with itself


class TableError(ValueError):
    """The table cannot be read; the text says where."""


def read_table(text: str) -> dict[str, Any]:
    """Values in SI: {"about": {...}, "streams": {name here: {quantity: value}}, "from": {stream: stream}, "names": {name here: name there}}."""
    about: dict[str, str] = {}
    rows: list[list[str]] = []
    for line in text.lstrip("\ufeff").splitlines():
        if line.startswith("#"):
            key, _, value = line[1:].partition(":")
            about[key.strip().lower()] = value.strip().rstrip(",").strip()
        elif line.strip(" ,;\t"):
            rows.append([cell.strip() for cell in next(csv.reader(io.StringIO(line)))])
    if not rows or rows[0][:2] != ["stream", "unit"] or len(rows[0]) < 3:
        raise TableError("the first row must be: stream,unit,<name of a stream>,...")
    theirs = [name for name in rows[0][2:] if name]
    names = dict(zip(theirs, theirs))
    streams: dict[str, dict[str, float]] = {}
    body = rows[1:]
    if body and body[0][0] == "here":
        names |= {there: here for there, here in zip(theirs, body[0][2:]) if here}
        body = body[1:]
    if len(set(theirs)) < len(theirs) or len(set(names.values())) < len(theirs):
        raise TableError("two columns have the same stream")
    streams = {names[there]: {} for there in theirs}
    earlier: dict[str, str] = {}
    for row in body:
        quantity, unit = row[0], (row[1:2] or [""])[0]
        if any(row[2 + len(theirs):]):
            raise TableError(f"{quantity}: more values than streams")
        for there, cell in zip(theirs, row[2:]):
            if not cell:
                continue
            if quantity == "enthalpy_from":
                if cell not in names:
                    raise TableError(f"enthalpy_from: no stream {cell!r} in the table")
                earlier[names[there]] = names[cell]
                continue
            if unit not in _UNITS:
                raise TableError(f"{quantity}: unknown unit {unit!r}; known: {', '.join(sorted(_UNITS))}")
            try:
                number = float(cell)
            except ValueError:
                number = math.nan
            if not math.isfinite(number):
                raise TableError(f"{quantity}, stream {there}: {cell!r} is not a number (use a point for decimals)")
            if quantity in streams[names[there]]:
                raise TableError(f"{quantity} has two rows")
            factor, offset = _UNITS[unit]
            streams[names[there]][quantity] = number * factor + offset
    return {"about": about, "streams": streams, "from": earlier, "names": {here: there for there, here in names.items()}}


def _ours(stream: dict[str, Any], quantity: str) -> float | None:
    """The engine's value of a row of the table."""
    name, _, component = quantity.partition(".")
    if component and name in ("molar_flow", "mass_flow"):
        share = (stream.get("mole_fractions" if name == "molar_flow" else "mass_fractions") or {}).get(component)
        total = (stream.get(name) or {}).get("value")
        return None if share is None or total is None else share * total
    found = (stream.get(name) or {}).get(component if component else "value")
    return found if isinstance(found, (int, float)) else None


def _deviation(quantity: str, value: float, reference: float, total: float | None, limits: dict[str, float]) -> tuple[float, float, bool]:
    """Difference, its limit, and whether both are differences in the unit of the quantity (else shares)."""
    name, _, component = quantity.partition(".")
    if name == "temperature":
        return value - reference, limits["temperature"], True
    if name in _FRACTIONS:
        return value - reference, limits["fraction"], True
    size = max(abs(reference), _TRACE * (total or 0.0) if component else 0.0)
    if size == 0:
        return (0.0 if value == 0 else math.inf), limits["relative"], False
    return (value - reference) / size, limits["relative"], False


def compare(solved: dict[str, Any], table: dict[str, Any], limits: dict[str, float] | None = None) -> dict[str, Any]:
    """Rows for every value of the table. `same_problem` is False when a feed or the property method differs."""
    limits = {**LIMITS, **(limits or {})}
    results = solved["results"]["streams"]
    feeds = {u["id"] for u in solved["units"] if u["type"] == "feed"}
    fed = {s["id"] for s in solved["streams"] if s["from"]["unit"] in feeds}
    missing = sorted(set(table["streams"]) - set(results))
    if missing:
        raise TableError(f"no such stream in the flowsheet: {', '.join(missing)}; add a row `here` with their names")
    rows: list[dict[str, Any]] = []
    left_out: dict[str, list[str]] = {}  # reason: where

    def add(stream: str, quantity: str, value: float | None, reference: float) -> None:
        if value is None:
            left_out.setdefault("the engine gives no value", []).append(f"{stream} {quantity}")
            return
        name = quantity.partition(".")[0]
        total = table["streams"][stream].get(name) or _ours(results[stream], name)
        feed = stream in fed and name != "enthalpy_flow"
        deviation, limit, absolute = _deviation(quantity, value, reference, total, SAME_FEED if feed else limits)
        inside = abs(deviation) <= limit * (1 + 1e-9)
        rows.append({"stream": stream, "quantity": quantity, "value": value, "reference": reference, "deviation": deviation, "limit": limit,
                     "absolute": absolute, "input": feed, "status": "pass" if inside else "input" if feed else "outside"})

    for stream, values in table["streams"].items():
        for quantity, reference in values.items():
            if quantity != "enthalpy_flow":
                add(stream, quantity, _ours(results[stream], quantity), reference)
                continue
            before = table["from"].get(stream)
            if before is None:
                if stream not in table["from"].values():
                    left_out.setdefault("no `enthalpy_from`, and the zero of enthalpy differs between programs", []).append(f"{stream} enthalpy_flow")
                continue
            parts = [{c: x * results[s]["molar_flow"]["value"] for c, x in results[s]["mole_fractions"].items()} for s in (before, stream)]
            if any(abs(parts[0].get(c, 0.0) - n) > 1e-6 * sum(parts[1].values()) for c, n in parts[1].items()):
                left_out.setdefault("the stream of `enthalpy_from` has another content, so the change depends on the zero of enthalpy", []).append(f"{stream} enthalpy_flow")
                continue
            if "enthalpy_flow" not in table["streams"][before]:
                raise TableError(f"enthalpy_from: stream {before} has no enthalpy_flow")
            now, then = (_ours(results[s], "enthalpy_flow") for s in (stream, before))
            add(stream, "enthalpy_flow", None if now is None or then is None else now - then, reference - table["streams"][before]["enthalpy_flow"])

    method, ours = table["about"].get("method"), solved["thermo"]["package"]
    other = bool(method) and method != ours
    return {"about": table["about"], "rows": rows, "left_out": left_out, "method": {"table": method, "flowsheet": ours},
            "same_problem": not other and not any(r["status"] == "input" for r in rows),
            "outside": sum(r["status"] == "outside" for r in rows)}


def markdown(found: dict[str, Any]) -> str:
    """Summary by quantity, then every value outside its limit."""
    def size(row: dict[str, Any], value: float) -> str:
        return f"{100 * value:.3g} %" if not row["absolute"] else f"{value:.3g}" + (" K" if row["quantity"] == "temperature" else "")

    lines = [f"Compared with {found['about'].get('program', 'another program')}, method {found['method']['table'] or 'not named'}; flowsheet: {found['method']['flowsheet']}.", ""]
    if not found["same_problem"]:
        lines += ["**Not the same problem.** The property method or a feed differs, so the differences below say nothing about the engine.", ""]
    lines += ["| Quantity | Values | Within the limit | Mean difference | Largest difference | Limit |", "|---|---|---|---|---|---|"]
    computed = [r for r in found["rows"] if not r["input"]]
    for name in dict.fromkeys(r["quantity"].partition(".")[0] + (" of components" if "." in r["quantity"] else "") for r in computed):
        part = [r for r in computed if r["quantity"].partition(".")[0] + (" of components" if "." in r["quantity"] else "") == name]
        sizes = [abs(r["deviation"]) for r in part]
        lines.append(f"| {name}{' (change)' if name == 'enthalpy_flow' else ''} | {len(part)} | {sum(r['status'] == 'pass' for r in part)} | "
                     f"{size(part[0], sum(sizes) / len(sizes))} | {size(part[0], max(sizes))} | {size(part[0], part[0]['limit'])} |")
    bad = [r for r in found["rows"] if r["status"] != "pass"]
    if bad:
        lines += ["", *(f"- {r['stream']}, {r['quantity']}: {r['value']:.6g} instead of {r['reference']:.6g} (SI), difference {size(r, r['deviation'])}"
                        f"{', a feed of the flowsheet' if r['input'] else ''}" for r in bad)]
    if found["left_out"]:
        lines += ["", "Not compared:", *(f"- {', '.join(where)}: {why}" for why, where in found["left_out"].items())]
    return "\n".join(lines)
