#!/usr/bin/env python3
"""Push flowsheets away from their design point and check what must always hold. See SKILL.md.

    python .claude/skills/stress-flowsheet/stress.py examples/hda-recycle-loop.opd.json [more files]
        [--runs 10] [--spread 0.1] [--seed 0] [--jobs 4] [--save folder]

Needs the engine installed (`pip install -e "engine[reference]"`). No reference values are used: each
check compares the engine with itself or with a balance, so it finds defects, not inaccuracy.
Exit codes: 0 every check held, 1 something broke, 2 the file itself does not solve.
"""

from __future__ import annotations

import argparse
import copy
import json
import math
import os
import random
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # before numpy: the processes of --jobs share the cores (D492)

# Specs in these units grow with the size of the plant. All others are intensive.
EXTENSIVE = {"W", "W/K", "mol/s", "kg/s", "m3/s", "m2", "m3"}
# Options with dimensions: twice the feed through the same tubes is a different problem.
SIZED = {"geometry", "fittings", "column_internals"}
SAME = 1e-4  # relative; the recycle tolerance is 1e-8, single flashes are about as tight
KELVIN = 0.01
FLOOR = 1e-6  # flows below this share of the largest one are compared with the share, not with themselves


def value(quantity: Any) -> float | None:
    return quantity.get("value") if isinstance(quantity, dict) else quantity


def streams(answer: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return answer["document"]["results"]["streams"]


# --- What must hold for one solution ---------------------------------------------------------


def _numbers(tree: Any, path: str = ""):
    if isinstance(tree, dict):
        for key, item in tree.items():
            yield from _numbers(item, f"{path}.{key}" if path else str(key))
    elif isinstance(tree, list):
        for k, item in enumerate(tree):
            yield from _numbers(item, f"{path}.{k}")
    elif isinstance(tree, float):
        yield path, tree


def defects(answer: dict[str, Any]) -> list[str]:
    """Physical and numerical defects of a converged answer."""
    results = answer["document"]["results"]
    found = [f"{path} is {x}" for path, x in _numbers(results) if not math.isfinite(x)]
    for sid, s in results["streams"].items():
        for name in ("temperature", "pressure"):
            if not (value(s[name]) or 0) > 0:
                found.append(f"{sid}: {name} is {value(s[name])}")
        if value(s["molar_flow"]) < 0:
            found.append(f"{sid}: negative flow")
        fractions = s.get("mole_fractions") or {}
        if value(s["molar_flow"]) > 0 and fractions:
            if min(fractions.values()) < -1e-9 or abs(sum(fractions.values()) - 1) > 1e-6:
                found.append(f"{sid}: fractions are negative or do not add up to 1")
        vapour = value(s.get("vapor_fraction"))
        if vapour is not None and not -1e-9 <= vapour <= 1 + 1e-9:
            found.append(f"{sid}: vapour fraction is {vapour}")
    # The engine itself warns about an open balance; here a warning is a failure.
    found += [f"{i['code']} {i['params']}" for i in answer["issues"] if "balance_open" in i["code"]]
    return found


def differences(a: dict[str, Any], b: dict[str, Any], factor: float = 1.0) -> list[str]:
    """Streams of `b` that are not those of `a` with `factor` times the flow."""
    found = []
    one, two = streams(a), streams(b)
    largest = max(value(s["molar_flow"]) for s in one.values())
    for sid, s in one.items():
        t = two[sid]
        dT = abs(value(s["temperature"]) - value(t["temperature"]))
        if dT > KELVIN:
            found.append(f"{sid}: temperature differs by {dT:.3g} K")
        for cid, x in (s.get("mole_fractions") or {}).items():
            flow = x * value(s["molar_flow"])
            other = (t.get("mole_fractions") or {}).get(cid, 0.0) * value(t["molar_flow"]) / factor
            error = abs(flow - other) / max(flow, other, FLOOR * largest)
            if error > SAME:
                found.append(f"{sid}: flow of {cid} differs by {100 * error:.3g} %")
    return found


# --- Changed documents -------------------------------------------------------------------------


def scaled(doc: dict[str, Any], factor: float) -> dict[str, Any] | None:
    """The same plant `factor` times larger, or None if its dimensions are fixed."""
    if any(u["type"] == "pipe" or SIZED & set(u.get("options") or {}) for u in doc["units"]):
        return None
    new = copy.deepcopy(doc)
    for s in new["streams"]:
        for name in ("molar_flow", "mass_flow"):
            if (s.get("state") or {}).get(name):
                s["state"][name]["value"] *= factor
    for u in new["units"]:
        for spec in (u.get("specs") or {}).values():
            if spec["unit"] in EXTENSIVE:
                spec["value"] *= factor
    return new


def reordered(doc: dict[str, Any]) -> dict[str, Any]:
    """Components, units and streams listed backwards: the same problem for a user."""
    return {**copy.deepcopy(doc), **{k: copy.deepcopy(doc[k])[::-1] for k in ("components", "units", "streams")}}


def disturbed(doc: dict[str, Any], rng: random.Random, spread: float) -> dict[str, Any]:
    """Feed flows, pressures and compositions within ± `spread`, temperatures within ± 100 × `spread` K."""
    new = copy.deepcopy(doc)
    feeds = {u["id"] for u in new["units"] if u["type"] == "feed"}

    def shake(x: float) -> float:
        return x * (1 + rng.uniform(-spread, spread))

    for s in new["streams"]:
        state = s.get("state")
        if s["from"]["unit"] not in feeds or not state:
            continue
        for name in ("molar_flow", "mass_flow", "pressure"):
            if state.get(name):
                state[name]["value"] = shake(state[name]["value"])
        if state.get("temperature"):
            state["temperature"]["value"] += rng.uniform(-100, 100) * spread
        for name in ("mole_fractions", "mass_fractions"):
            if state.get(name):
                parts = {cid: shake(x) for cid, x in state[name].items()}
                total = sum(parts.values())
                state[name] = {cid: x / total for cid, x in parts.items()}
    return new


# --- Runs ----------------------------------------------------------------------------------------


def solve(doc: dict[str, Any], method: str | None = None) -> dict[str, Any]:
    from opd_engine import runtime
    from opd_engine.adapters.reference import ReferenceAdapter

    if method is None:
        return runtime.simulate(doc)
    result = ReferenceAdapter(recycle_method=method).simulate(doc)
    return {"converged": result.converged, "document": result.document,
            "issues": [runtime._issue_dict(i) for i in result.issues]}


def _job(task: tuple[str, dict[str, Any], str | None]) -> tuple[str, dict[str, Any], dict[str, Any] | str]:
    name, doc, method = task
    try:
        return name, doc, solve(doc, method)
    except Exception as exc:  # the engine promises an issue, never an exception
        return name, doc, f"{type(exc).__name__}: {exc}"


def reasons(answer: dict[str, Any]) -> str:
    errors = [i for i in answer["issues"] if i["severity"] == "error"]
    return "; ".join(f"{i['code']} at {(i['target'] or {}).get('id')}" for i in errors) or "no reason given"


def stress(doc: dict[str, Any], runs: int, spread: float, seed: int, pool: Any = None) -> dict[str, Any]:
    from opd_engine.adapters.recycle import METHODS

    doc = {k: v for k, v in doc.items() if k not in ("results", "study")}
    _, _, base = _job(("base", doc, None))
    if isinstance(base, str) or not base["converged"]:
        return {"solved": False, "why": base if isinstance(base, str) else reasons(base), "broken": [], "stopped": []}
    broken = [("design point", d, doc) for d in defects(base)]
    tasks = [("reversed lists", reordered(doc), None)]
    larger = scaled(doc, 2.0)
    if larger:
        tasks.append(("twice the size", larger, None))
    if any(i["code"] == "recycle_converged" for i in base["issues"]):
        tasks += [(f"recycle method {m}", doc, m) for m in METHODS]
    exact = len(tasks)
    rng = random.Random(seed)
    tasks += [(f"disturbed {k + 1}", disturbed(doc, rng, spread), None) for k in range(runs)]

    stopped = []
    for k, (name, new, answer) in enumerate((pool.map if pool else map)(_job, tasks)):
        if isinstance(answer, str):
            broken.append((name, f"exception {answer}", new))
        elif not answer["converged"]:
            # The same problem written differently must solve; a disturbed one may be impossible.
            (broken if k < exact else stopped).append((name, reasons(answer), new))
        else:
            found = defects(answer)
            if k < exact:
                found += differences(base, answer, 2.0 if name == "twice the size" else 1.0)
            broken += [(name, d, new) for d in found]
    return {"solved": True, "scaled": larger is not None, "runs": len(tasks) + 1, "disturbed": runs,
            "broken": broken, "stopped": stopped}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--runs", type=int, default=10)
    parser.add_argument("--spread", type=float, default=0.1)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--save", type=Path, help="write the document of every failed run here")
    args = parser.parse_args(argv)
    code = 0
    with ProcessPoolExecutor(args.jobs) as pool:
        for path in args.files:
            r = stress(json.loads(path.read_text(encoding="utf-8")), args.runs, args.spread, args.seed, pool)
            name = path.name.removesuffix(".json").removesuffix(".opd")
            if not r["solved"]:
                print(f"{name}: DOES NOT SOLVE: {r['why']}")
                code = 2
                continue
            solved = r["disturbed"] - len({n for n, _, _ in r["stopped"]})
            print(f"{name}: {'BROKEN' if r['broken'] else 'ok'}, {solved} of {r['disturbed']} disturbed runs solved"
                  + ("" if r["scaled"] else ", size not doubled (fixed dimensions)"))
            for (run, what), _ in Counter((n, w) for n, w, _ in r["broken"]).items():
                print(f"  broken   {run}: {what}")
            for what, count in Counter(w for _, w, _ in r["stopped"]).most_common():
                print(f"  stopped  {count} x {what}")
            if r["broken"]:
                code = code or 1
            if args.save:
                args.save.mkdir(parents=True, exist_ok=True)
                for run, _, new in r["broken"] + r["stopped"]:
                    (args.save / f"{name}-{run.replace(' ', '-')}.opd.json").write_text(json.dumps(new, indent=2), encoding="utf-8")
    return code


if __name__ == "__main__":
    sys.exit(main())
