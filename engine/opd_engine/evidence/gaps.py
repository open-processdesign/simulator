"""What the examples calculate and no published case covers (T1406).

`collect` takes the answer of `match` for every solved example and joins equal items: the same type of unit, or the same phases and method,
with the same components. `markdown` writes `docs/EVIDENCE_GAPS.md`; `engine/scripts/evidence_history.py gaps` makes the file.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any


def collect(matches: Mapping[str, Iterable[Mapping[str, Any]]]) -> list[dict[str, Any]]:
    """`matches`: {title of the example: rows of `match`}. Gives the items without a case, those in most examples first."""
    found: dict[tuple[Any, ...], dict[str, Any]] = {}
    for title, rows in matches.items():
        for r in rows:
            if r["verdict"] != "none":
                continue
            equilibrium = r["subject"] == "equilibrium"
            what = "+".join(r["phases"]) if equilibrium else r["type"]
            method = r["method"] if equilibrium else ""  # a unit is compared whatever its method is
            gap = found.setdefault((r["subject"], what, method, tuple(sorted(r["components"]))), {
                "subject": r["subject"], "what": what, "method": method, "components": sorted(r["components"].values()), "examples": [],
                "without_case": r["without_case"], "other_methods": r["other_methods"], "pairs": [p["names"] for p in r["pairs"] if not p["cases"]] if equilibrium else []})
            if title not in gap["examples"]:
                gap["examples"].append(title)
    return sorted(found.values(), key=lambda g: (g["subject"] != "equilibrium", -len(g["examples"]), g["what"], g["method"], g["components"]))


def _why(gap: Mapping[str, Any]) -> str:
    if gap["without_case"]:
        return "no case contains " + ", ".join(gap["without_case"])
    if gap["other_methods"]:
        return "cases exist only for " + ", ".join(gap["other_methods"])
    if gap["subject"] == "unit":
        return "no case compares this unit with these components"
    pairs = ", ".join("–".join(p) for p in gap["pairs"])
    return "no case of this mixture" + (f"; pairs without a case for this method: {pairs}" if pairs else "")


def markdown(gaps: list[dict[str, Any]], counts: Mapping[str, Mapping[str, int]]) -> str:
    """`counts`: {"unit" | "equilibrium": {verdict: number}} over all examples."""
    total = {s: sum(counts[s].values()) for s in counts}
    lines = ["# What no published case covers", "",
             "Written by `engine/scripts/evidence_history.py gaps`; do not edit. Every example is solved and each unit and phase equilibrium is held against the cases in "
             "`validation/` (rule: D901). Listed here is what has no case at all. A case is added only where an open source prints its inputs; until then the gap stays on this list.", "",
             f"- Phase equilibria: {counts['equilibrium']['none']} of {total['equilibrium']} without a case, {counts['equilibrium']['partly']} partly covered.",
             f"- Units: {counts['unit']['none']} of {total['unit']} without a case, {counts['unit']['partly']} partly covered.", ""]
    for subject, title, first in (("equilibrium", "Phase equilibria", "Phases and method"), ("unit", "Units", "Unit")):
        lines += [f"## {title}", "", f"| {first} | Components | Why | Examples |", "|---|---|---|---|"]
        lines += [f"| {' '.join(x for x in (g['what'].replace('_', ' '), g['method']) if x)} | {', '.join(g['components'])} | {_why(g)} | {'; '.join(g['examples'])} |"
                  for g in gaps if g["subject"] == subject]
        lines.append("")
    return "\n".join(lines)
