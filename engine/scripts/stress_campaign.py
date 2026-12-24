"""Stress, repeatability, refinement and budgets of the engine (T545, D493).

    python scripts/stress_campaign.py [--runs 5] [--seed 0] [--shard 1/4] [--jobs 4] [--json stress.json]

- **Flowsheets**: every example through `.claude/skills/stress-flowsheet/stress.py` (order of the lists, twice the size, every recycle
  method, disturbed feeds). The problems solved are counted by their content, so the same problem never counts twice.
- **Calculators**: every request of `tests/data/tool_requests.json` three times, the third time in a new process and in the opposite
  order. The answers must be equal to the last digit: no hidden state, no unseeded random numbers.
- **Refinement**: the error of a method with a grid must fall with its order when the grid is refined.
- **Budgets**: time and memory of each flowsheet at its design point, and of plants of 50 to 200 units with an exact answer, against
  `validation/stress-budgets.json`.

Nothing here is compared with a published value; that is the work of the Validation Center. The browser has its own budgets and
its own comparison with Python in `web/e2e/large.spec.ts` and `web/e2e/native.spec.ts`. Exit code 1: something broke or went over a budget.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import multiprocessing
import os
import platform
import resource
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engine" / "scripts"), str(ROOT / ".claude" / "skills" / "stress-flowsheet")]

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # before numpy: the jobs share the cores (D492)
import stress as flowsheet_stress  # noqa: E402

BUDGETS = ROOT / "validation" / "stress-budgets.json"
REQUESTS = ROOT / "engine" / "tests" / "data" / "tool_requests.json"


def problem(doc: dict[str, Any], method: str | None = None) -> str:
    """Content of a flowsheet without names and drawing; the order of its lists does not make another problem."""
    def part(key: str) -> list[str]:
        return sorted(json.dumps(item, sort_keys=True) for item in doc[key])

    content = [part("components"), json.dumps(doc["thermo"], sort_keys=True), part("units"), part("streams"), method]
    return hashlib.sha256(json.dumps(content).encode()).hexdigest()[:16]


def _measured(function: Any, *arguments: Any) -> tuple[Any, float, float]:
    """Answer, seconds and peak memory in MB of this process."""
    start = time.perf_counter()
    answer = function(*arguments)
    seconds = time.perf_counter() - start
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return answer, seconds, peak / (1024**2 if platform.system() == "Darwin" else 1024)


# --- Flowsheets -----------------------------------------------------------------------------------


def flowsheet(path: str, runs: int, spread: float, seed: int) -> dict[str, Any]:
    from opd_engine import runtime

    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    runtime.simulate(doc)  # imports and tables are loaded once per session and are not the flowsheet's time
    answer, seconds, memory = _measured(runtime.simulate, doc)
    solved: set[str] = set()
    original = flowsheet_stress.solve

    def counted(new: dict[str, Any], method: str | None = None) -> dict[str, Any]:
        solved.add(problem(new))
        return original(new, method)

    flowsheet_stress.solve = counted
    try:
        found = flowsheet_stress.stress(doc, runs, spread, seed)
    finally:
        flowsheet_stress.solve = original
    # A run that stopped must say why and where; "no reason given" helps nobody.
    silent = [name for name, why, _ in found["stopped"] if "no reason" in why]
    again = runtime.simulate(doc)
    for one in (answer, again):
        one["document"]["results"].pop("timestamp", None)
    broken = [f"{run}: {what}" for run, what, _ in found["broken"]] + [f"{name}: stopped without a reason" for name in silent]
    if not found["solved"]:
        broken.append(f"does not solve: {found['why']}")
    if json.dumps(again["document"], sort_keys=True) != json.dumps(answer["document"], sort_keys=True):
        broken.append("the second solution differs from the first")
    return {"name": Path(path).name.removesuffix(".opd.json"), "units": len(doc["units"]), "runs": found.get("runs", 0), "problems": sorted(solved),
            "stopped": [f"{name}: {why}" for name, why, _ in found["stopped"]], "broken": broken, "seconds": seconds, "memory": memory}


def large(sections: int) -> dict[str, Any]:
    from large_flowsheets import error, exact, plant
    from opd_engine import runtime

    doc = plant(sections)
    answer, seconds, memory = _measured(runtime.simulate, doc)
    off = error(answer["document"], exact(sections)) if answer["converged"] else None
    broken = [] if off is not None and off < 1e-6 else ["does not solve" if off is None else f"{off:.1e} away from the exact balances"]
    return {"name": f"plant of {len(doc['units'])} units", "units": len(doc["units"]), "runs": 1, "problems": [problem(doc)], "stopped": [],
            "broken": broken, "seconds": seconds, "memory": memory}


# --- Calculators ------------------------------------------------------------------------------------


def _requests() -> list[tuple[str, dict[str, Any]]]:
    return [(entry["tool"], request) for entry in json.loads(REQUESTS.read_text(encoding="utf-8")) for request in entry["requests"]]


def _answers(backwards: bool, part: tuple[int, int]) -> dict[int, str]:
    from opd_engine import runtime

    doc = json.dumps(_column())
    order = [(k, *r) for k, r in enumerate(_requests()) if k % part[1] == part[0]]
    return {k: runtime.tool_json(tool, doc, json.dumps(request)) for k, tool, request in (reversed(order) if backwards else order)}


def _column() -> dict[str, Any]:
    from opd_engine import runtime

    path = ROOT / "examples" / "benzene-toluene-rigorous-column.opd.json"
    return runtime.simulate(json.loads(path.read_text(encoding="utf-8")))["document"]


def _twice(part: tuple[int, int]) -> tuple[dict[int, str], dict[int, str]]:
    return _answers(False, part), _answers(False, part)


def compare_answers(names: list[str], first: dict[int, str], *others: dict[int, str]) -> list[str]:
    return [f"{names[k]}, request {k}: the answers of equal requests differ" for k in first if any(o[k] != first[k] for o in others)]


# --- Refinement -------------------------------------------------------------------------------------


def observed_order(values: list[float]) -> float:
    """Order of a method from three answers, each on a grid twice as fine as the one before."""
    import math

    return math.log2(abs((values[0] - values[1]) / (values[1] - values[2])))


def refinement() -> list[dict[str, Any]]:
    """Grids that a request can set. Both methods are of second order."""
    from opd_engine.adapters.reference import _Thermo
    from opd_engine.models import load
    from opd_engine.piping import line_drop
    from opd_engine.rate_column import rate_column

    gas = _Thermo(load({"format": "opd-flowsheet", "version": "0.1", "name": "gas", "units": [], "streams": [], "thermo": {"package": "PR"},
                        "components": [{"id": "methane", "name": "Methane", "cas": "74-82-8"}]}))
    line = [line_drop(gas, [1.0], 300.0, 2e6, 3.0, length=5000, diameter=0.154, roughness=4.6e-5, rise=0.0, segments=n)["pressure_drop"] for n in (10, 20, 40)]
    column = _column()
    unit = next(u["id"] for u in column["units"] if u["type"] == "distillation_column")
    packing = {"unit": unit, "specific_area": 250.0, "voidage": 0.95, "c1": 5.0, "c2": 3.0, "c3": 0.45, "packing_size": 0.025, "critical_tension": 0.075}
    tops = []
    for n in (10, 20, 40):
        answer = rate_column(column, {**packing, "segments": n})
        if not answer["ok"]:
            return [{"name": "rate-based column", "values": [], "order": None, "expected": 2.0, "broken": [str(answer["issues"])]}]
        tops.append(answer["compositions"]["distillate"]["rate_based"][0])
    rows = []
    for name, values in (("gas line, pressure drop", line), ("rate-based column, top composition", tops)):
        order = observed_order(values)
        rows.append({"name": name, "values": values, "order": order, "expected": 2.0,
                     "broken": [] if abs(order - 2.0) < 0.35 else [f"order {order:.2f} instead of 2"]})
    return rows


# --- All of it ----------------------------------------------------------------------------------------


def over_budget(row: dict[str, Any], budgets: dict[str, Any]) -> list[str]:
    limit = next(b for b in budgets["native"] if row["units"] <= b["units"])
    return [f"{row[key]:.3g} {unit}, budget {limit[key]} {unit}" for key, unit in (("seconds", "s"), ("memory", "MB")) if row[key] > limit[key]]


def campaign(runs: int, spread: float, seed: int, jobs: int, shard: tuple[int, int], budgets: dict[str, Any]) -> dict[str, Any]:
    k, n = shard
    # A new process per job, so that the peak memory belongs to it.
    with ProcessPoolExecutor(jobs, mp_context=multiprocessing.get_context("spawn"), max_tasks_per_child=1) as pool:
        sheets = [pool.submit(flowsheet, str(p), runs, spread, seed) for p in sorted((ROOT / "examples").glob("*.opd.json"))[k - 1 :: n]]
        plants = [pool.submit(large, s) for s in (5, 10, 20)[k - 1 :: n]]
        same, turned = pool.submit(_twice, (k - 1, n)), pool.submit(_answers, True, (k - 1, n))
        grids = pool.submit(refinement) if k == 1 else None
        rows = [f.result() for f in sheets + plants]
        first, second = same.result()
        names = [tool for tool, _ in _requests()]
        tools = {"requests": len(first), "refused": [names[i] for i, a in first.items() if not json.loads(a)["ok"]],
                 "broken": compare_answers(names, first, second, turned.result())}
        refined = grids.result() if grids else []
    for row in rows:
        row["broken"] += [f"over the budget: {text}" for text in over_budget(row, budgets)]
    problems = {p for row in rows for p in row["problems"]}
    broken = [f"{r['name']}: {b}" for r in [*rows, *refined] for b in r["broken"]] + tools["broken"]
    return {"seed": seed, "spread": spread, "python": platform.python_version(), "machine": platform.machine(), "flowsheets": rows, "tools": tools,
            "refinement": refined, "runs": sum(r["runs"] for r in rows), "problems": len(problems), "broken": broken}


def markdown(found: dict[str, Any]) -> str:
    lines = [f"{found['runs']} runs of {found['problems']} distinct flowsheet problems, seed {found['seed']}, feeds changed by up to {100 * found['spread']:.0f} %. "
             f"{found['tools']['requests']} calculator requests repeated.", "",
             "| Flowsheet | Units | Runs | Distinct problems | Stopped with a reason | Broken | Time, s | Peak memory, MB |", "|---|---|---|---|---|---|---|---|"]
    lines += [f"| {r['name']} | {r['units']} | {r['runs']} | {len(r['problems'])} | {len(r['stopped'])} | {len(r['broken'])} | {r['seconds']:.2f} | {r['memory']:.0f} |"
              for r in found["flowsheets"]]
    if found["refinement"]:
        lines += ["", "| Refined grid | Observed order | Order of the method |", "|---|---|---|",
                  *(f"| {r['name']} | {'–' if r['order'] is None else format(r['order'], '.2f')} | {r['expected']:.0f} |" for r in found["refinement"])]
    for title, items in (("Broken", found["broken"]), ("Stopped with a reason", [f"{r['name']}, {s}" for r in found["flowsheets"] for s in r["stopped"]])):
        if items:
            lines += ["", f"{title}:", "", *(f"- {text}" for text in items)]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--runs", type=int, default=5, help="disturbed runs of every flowsheet")
    parser.add_argument("--spread", type=float, default=0.1)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--shard", default="1/1", help="k/n: part k of n")
    parser.add_argument("--json", type=Path, metavar="FILE")
    args = parser.parse_args(argv)
    k, n = map(int, args.shard.split("/"))
    found = campaign(args.runs, args.spread, args.seed, args.jobs, (k, n), json.loads(BUDGETS.read_text(encoding="utf-8")))
    print(markdown(found))
    if args.json:
        args.json.write_text(json.dumps(found, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return int(bool(found["broken"]))


if __name__ == "__main__":
    sys.exit(main())
