"""Errors of the published cases from release to release (T1406; D906).

`snapshot` keeps what a run of the cases gave, one line per case, quantity and method, as in `errors.py`:

    {"label": "0.1.3", "date", "commit", "cases": {id: {"title", "group", "evidence", "reference": fingerprint of the published values,
     "lines": [{"quantity", "method", "scale", "points", "mean_absolute", "bias", "largest", "without_value"}]}}}

The files are in `validation/releases/`. `changes` holds two of them against each other. Only the same published values are compared: when
a case was corrected or extended, the line says so instead of showing a change of the engine.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from typing import Any

from .errors import statistics

# Below this a difference is the last digit of an iteration and not a change of the engine: K, and share or fraction.
NOISE = {"K": 1e-3, "1": 1e-5, "relative": 1e-5}
_KEEP = ("quantity", "method", "scale", "points", "mean_absolute", "bias", "without_value")


def _fingerprint(rows: Iterable[Mapping[str, Any]]) -> str:
    values = [[r["label"]["en"], r["model"], r["quantity"], r["reference"], r["unit"]] for r in rows]
    return hashlib.sha256(json.dumps(values).encode()).hexdigest()[:12]


def _digits(value: float | None) -> float | None:
    return None if value is None else float(f"{value:.4g}")


def snapshot(results: Iterable[Mapping[str, Any]], label: str, date: str, commit: str = "") -> dict[str, Any]:
    """`results` as for `statistics`. A case without an answer stays out: an engine that cannot solve it has no error."""
    cases = {}
    for result in results:
        case, rows = result["case"], result["answer"]["rows"]
        if not any(r["value"] is not None for r in rows):
            continue
        lines = [{**{k: _digits(s[k]) if isinstance(s[k], float) else s[k] for k in _KEEP}, "largest": _digits(s["largest"] and s["largest"]["error"])}
                 for s in statistics([result])]
        cases[case["id"]] = {"title": case["title"], "group": case["group"], "evidence": case["source"]["kind"], "reference": _fingerprint(rows), "lines": lines}
    return {"label": label, "date": date, "commit": commit, "cases": dict(sorted(cases.items()))}


def _differs(a: Mapping[str, Any], b: Mapping[str, Any]) -> bool:
    if (a["points"], a["without_value"]) != (b["points"], b["without_value"]) or a["scale"] != b["scale"]:
        return True
    room = NOISE.get(a["scale"], 0.0)
    return any(abs((a[k] or 0.0) - (b[k] or 0.0)) > max(room, 1e-3 * abs(a[k] or 0.0)) for k in ("mean_absolute", "bias", "largest"))


def changes(older: Mapping[str, Any], newer: Mapping[str, Any]) -> dict[str, Any]:
    """{"counts": {"smaller", "larger", "other", "same", "new", "lost", "reference"}, "lines": the lines that are not "same", with both sides}.

    "smaller" and "larger" speak of the mean absolute error; "other" when only the bias, the largest error or the points changed; "new" and
    "lost" when one side has no answer; "reference" when the published values of the case are not the same on both sides."""
    counts = dict.fromkeys(("smaller", "larger", "other", "same", "new", "lost", "reference"), 0)
    lines = []
    for name in sorted({*older["cases"], *newer["cases"]}):
        a, b = older["cases"].get(name), newer["cases"].get(name)
        sides = [{(x["quantity"], x["method"]): x for x in side["lines"]} if side else {} for side in (a, b)]
        changed_case = bool(a and b and a["reference"] != b["reference"])
        for key in sorted({*sides[0], *sides[1]}):
            before, after = sides[0].get(key), sides[1].get(key)
            if not before or not before["points"]:
                kind = "new" if after and after["points"] else "same"
            elif not after or not after["points"]:
                kind = "lost"
            elif changed_case:
                kind = "reference"
            elif not _differs(before, after):
                kind = "same"
            else:
                shift, room = after["mean_absolute"] - before["mean_absolute"], NOISE.get(after["scale"], 0.0)
                kind = "other" if abs(shift) <= max(room, 1e-3 * before["mean_absolute"]) else "larger" if shift > 0 else "smaller"
            counts[kind] += 1
            if kind != "same":
                case = b or a
                lines.append({"case": name, "title": case["title"], "group": case["group"], "evidence": case["evidence"], "quantity": key[0], "method": key[1], "change": kind,
                              "before": before if before and before["points"] else None, "after": after if after and after["points"] else None})
    return {"counts": counts, "lines": lines}
