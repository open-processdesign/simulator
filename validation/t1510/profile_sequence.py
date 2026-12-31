"""Sample sequence timings and compare exact results against a saved D1074 run."""

import argparse
from collections import Counter
from contextlib import nullcontext
import importlib.util
import json
from pathlib import Path
import sys
from threading import Event, Thread, get_ident
from time import perf_counter
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine" / "tests"))


def sample(owner, finished, totals, leaves):
    while not finished.wait(0.02):
        frame = sys._current_frames().get(owner)
        stack = []
        while frame:
            code = frame.f_code
            stack.append(f"{Path(code.co_filename).name}:{code.co_name}")
            frame = frame.f_back
        if stack:
            totals.update(set(stack))
            leaves[stack[0]] += 1


def fixture(case, feed):
    from opd_engine.synthesis.screening import screen
    from opd_engine.synthesis.sequences import generate
    from test_screening import comparison
    from test_sequences import case as alkane_case

    if case.startswith("four"):
        return screen(comparison("NRTL", 101325, "methanol", "ethanol", "propanol",
                                 "butanol", share=0.95) if feed == "alcohols"
                      else generate(*alkane_case(4)))
    path = ROOT / "validation" / "t1512" / "replay.py"
    spec = importlib.util.spec_from_file_location("five_replay", path)
    replay = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(replay)
    return replay.screened(feed)


def comparable(answer):
    for candidate in answer["candidates"]:
        rigorous = candidate["rigorous"]
        rigorous["figures"] = [f for f in rigorous["figures"] if f["quantity"] != "elapsed_time"]
        document = rigorous.get("document") or {}
        (document.get("results") or {}).pop("timestamp", None)
    return answer


def run(args):
    from opd_engine.adapters import reference
    from opd_engine.synthesis import evaluate
    from test_sequence_cost import SETTINGS
    from test_sequence_evaluate import case as ternary

    # Load the optimizer before starting the timer, including for the first ranking.
    importlib.import_module("scipy.optimize")

    baseline = json.loads(args.against.read_text(encoding="utf-8")) if args.against else None
    comparison = None
    if args.case != "ranking":
        comparison = fixture(args.case, args.feed)
        if not args.case.endswith("bounded"):
            default = "SEQ-6" if args.feed == "alcohols" else "SEQ-8"
            tree = args.tree or (comparison.candidates[0].id if args.case == "four" else default)
            comparison = comparison.model_copy(
                update={"candidates": [next(c for c in comparison.candidates if c.id == tree)]})
    calculate, solve = reference.solve_column, evaluate._solve
    flash_raw = reference._Thermo.flash_raw
    flash_keys = set()
    flash_calls = 0
    calls, attempts = 0, []

    def counted(*args, **kwargs):
        nonlocal calls
        calls += 1
        return calculate(*args, **kwargs)

    def timed(candidate, *args):
        before = calls
        result = solve(candidate, *args)
        attempts.append({"tree": candidate.id, "returned_s": perf_counter() - started,
                         "solves": calls - before, "status": result.status})
        return result

    def count_flashes(thermo, composition, **spec):
        nonlocal flash_calls
        if spec.keys() == {"P", "VF"} and spec["VF"] in (0.0, 1.0):
            flash_calls += 1
            flash_keys.add((thermo, tuple(composition), spec["P"], spec["VF"]))
        return flash_raw(thermo, composition, **spec)

    finished = Event()
    totals, leaves = Counter(), Counter()
    profiler = Thread(target=sample, args=(get_ident(), finished, totals, leaves))
    deadline = (patch.object(evaluate, "FOUR_SECONDS", 240)
                if args.case in ("four", "five") else nullcontext())
    cache = (patch.object(reference, "reuse_column_targets", nullcontext)
             if args.cold_targets else nullcontext())
    flash_probe = (patch.object(reference._Thermo, "flash_raw", count_flashes)
                   if args.count_flashes else nullcontext())
    with (deadline, cache, flash_probe, patch.object(reference, "solve_column", counted),
          patch.object(evaluate, "_solve", timed)):
        if args.sample:
            profiler.start()
        started = perf_counter()
        try:
            answer = (evaluate.evaluate(comparison) if comparison is not None else
                      evaluate.cost_and_search(evaluate.evaluate(ternary()), **SETTINGS))
            wall = perf_counter() - started
        finally:
            finished.set()
            if args.sample:
                profiler.join()
    completed = [attempt for attempt in attempts if attempt["returned_s"] <= 55]
    summary = {"seconds": wall, "column_solves": calls, "attempts": attempts,
               "qualified": [c.id for c in answer.candidates if c.rigorous.status == "solved"],
               "returned_by_55_s": sorted({attempt["tree"] for attempt in completed}),
               "qualified_by_55_s": sorted({attempt["tree"] for attempt in completed
                                            if attempt["status"] == "solved"})}
    if args.sample:
        summary.update(samples=sum(leaves.values()), inclusive=totals.most_common(45),
                       leaves=leaves.most_common(20))
    if args.count_flashes:
        summary.update(edge_flashes=flash_calls, distinct_edge_flashes=len(flash_keys))
    result = comparable(answer.model_dump(mode="json"))
    args.output.write_text(json.dumps({"summary": summary, "result": result}), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    if baseline is not None:
        if result != baseline["result"]:
            raise SystemExit("Results differ from saved baseline")
        print("Identical to saved baseline")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=("ranking", "four", "five", "four-bounded", "five-bounded"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--feed", choices=("alcohols", "hydrocarbons"), default="alcohols")
    parser.add_argument("--tree")
    parser.add_argument("--sample", action="store_true")
    parser.add_argument("--count-flashes", action="store_true",
                        help="count exact bubble/dew flash inputs on each thermo instance")
    parser.add_argument("--cold-targets", action="store_true",
                        help="disable exact target reuse to reproduce the pre-D1074 ranking or four-component path")
    parser.add_argument("--against", type=Path)
    options = parser.parse_args()
    if options.cold_targets and options.case.startswith("five"):
        parser.error("D981 already uses exact target reuse for five components")
    run(options)
