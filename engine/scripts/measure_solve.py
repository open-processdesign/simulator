"""How long flowsheets take to solve, and whether a change to the engine changed an answer (T1312).

    python engine/scripts/measure_solve.py                                  # every example, median of 3 runs
    python engine/scripts/measure_solve.py --save before.json hda dme       # names that contain these words
    python engine/scripts/measure_solve.py --compare before.json            # times side by side; exit 1 if an answer moved
    python engine/scripts/measure_solve.py --profile 15 cumene              # where the time goes

`web/scripts/measure-solve.mjs` runs the same function in Pyodide, the Python of the browser.

Every run is a call of `runtime.simulate`, as the app makes it. `flash-drum` is solved once before the first
measurement, because the app does so while it starts. The first run of a flowsheet is reported on its own: it
includes what the engine reads or fits once per session and is what a user waits for after pressing Run.
"""

from __future__ import annotations

import argparse
import json
import math
import platform
import statistics
import sys
import time
from pathlib import Path
from typing import Any

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
WARMUP = "flash-drum"


def load_examples(names: list[str]) -> dict[str, dict[str, Any]]:
    """The documents of `examples/`, and two rows of loops as larger flowsheets."""
    from large_flowsheets import loops, plant

    documents = {p.name.removesuffix(".opd.json"): json.loads(p.read_text(encoding="utf-8")) for p in sorted(EXAMPLES.glob("*.opd.json"))}
    documents["large-5-loops-with-flashes"] = loops(5)
    documents["large-20-sections-one-loop"] = plant(20, package="PR")
    return {k: v for k, v in documents.items() if not names or any(n in k for n in names)}


def answer(result: dict[str, Any]) -> dict[str, Any]:
    """What must stay the same: the results of the document and the messages."""
    results = {k: v for k, v in (result["document"].get("results") or {}).items() if k != "timestamp"}
    return {"converged": result["converged"], "results": results, "issues": result["issues"]}


def measure(documents: dict[str, dict[str, Any]], warmup: dict[str, Any], runs: int = 3) -> dict[str, Any]:
    from opd_engine.runtime import simulate

    simulate(json.loads(json.dumps(warmup)))
    out: dict[str, Any] = {}
    for name, doc in documents.items():
        seconds = []
        for _ in range(runs):
            fresh = json.loads(json.dumps(doc))
            start = time.perf_counter()
            result = simulate(fresh)
            seconds.append(time.perf_counter() - start)
        out[name] = {"units": len(doc["units"]), "components": len(doc["components"]), "package": doc["thermo"]["package"],
                     "seconds": seconds, "median": statistics.median(seconds), "answer": json.loads(json.dumps(answer(result)))}
        print(f"{name}: {', '.join(f'{s:.2f}' for s in seconds)} s", file=sys.stderr, flush=True)
    return out


def differences(old: Any, new: Any, path: str = "") -> list[tuple[float, str]]:
    """(relative difference, place) of every number that moved, infinity for anything else that differs."""
    if isinstance(old, dict) and isinstance(new, dict):
        out = [(math.inf, f"{path}/{k}") for k in old.keys() ^ new.keys()]
        for k in old.keys() & new.keys():
            out += differences(old[k], new[k], f"{path}/{k}")
        return out
    if isinstance(old, list) and isinstance(new, list):
        if len(old) != len(new):
            return [(math.inf, path)]
        return [d for i, (a, b) in enumerate(zip(old, new)) for d in differences(a, b, f"{path}/{i}")]
    number = (int, float)
    if isinstance(old, number) and isinstance(new, number) and not isinstance(old, bool) and not isinstance(new, bool):
        if old == new:
            return []
        return [(abs(new - old) / max(abs(old), abs(new)), f"{path}: {old!r} -> {new!r}")]
    return [] if old == new else [(math.inf, f"{path}: {old!r} -> {new!r}")]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="*", help="only flowsheets whose name contains one of these")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--save", type=Path, help="write times and answers")
    parser.add_argument("--compare", type=Path, help="a file written with --save, here or in Pyodide")
    parser.add_argument("--tolerance", type=float, default=0.0, help="largest relative difference that is not reported (default: none)")
    parser.add_argument("--profile", type=int, metavar="N", help="show the N functions that take the most time")
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).parent))
    documents = load_examples(args.names)
    warmup = json.loads((EXAMPLES / f"{WARMUP}.opd.json").read_text(encoding="utf-8"))
    if args.profile:
        import cProfile
        import pstats

        from opd_engine.runtime import simulate

        simulate(warmup)
        for name, doc in documents.items():
            print(f"\n## {name}")
            profile = cProfile.Profile()
            profile.runcall(simulate, doc)
            pstats.Stats(profile).sort_stats("tottime").print_stats(args.profile)
        return 0
    data = {"machine": f"{platform.machine()} {platform.system()}, Python {platform.python_version()}", "flowsheets": measure(documents, warmup, args.runs)}
    if args.save:
        args.save.write_text(json.dumps(data, indent=1), encoding="utf-8")
    before = json.loads(args.compare.read_text(encoding="utf-8")) if args.compare else None
    return report(data, before, args.tolerance)


def report(data: dict[str, Any], before: dict[str, Any] | None = None, tolerance: float = 0.0) -> int:
    print(f"{data['machine']}\n")
    print("| Flowsheet | Units | Components | Method | First run (s) | Median (s) |" + (" Before: first | Before: median | Largest difference |" if before else ""))
    print("|---|---|---|---|---|---|" + ("---|---|---|" if before else ""))
    moved = 0
    for name, row in sorted(data["flowsheets"].items(), key=lambda kv: -kv[1]["median"]):
        line = f"| {name} | {row['units']} | {row['components']} | {row['package']} | {row['seconds'][0]:.3f} | {row['median']:.3f} |"
        old = before and before["flowsheets"].get(name)
        if old:
            found = sorted(differences(old["answer"], row["answer"]), reverse=True)
            worst = found[0][0] if found else 0.0
            line += f" {old['seconds'][0]:.3f} | {old['median']:.3f} | {worst:.1e} |"
            if worst > tolerance:
                moved += 1
                line += "\n" + "\n".join(f"    {d:.1e} {place}" for d, place in found[:5])
        print(line)
    if before:
        print(f"\n{moved} flowsheets with another answer")
    return 1 if moved else 0


if __name__ == "__main__":
    raise SystemExit(main())
