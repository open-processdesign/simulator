"""Compare exact column target reuse against the default cold path for one D981 tree."""

import argparse
from contextlib import nullcontext
import json
import os
from time import monotonic
from unittest.mock import patch

import replay


TREES = {"hydrocarbons": "SEQ-8", "alcohols": "SEQ-6"}


def measure(comparison, *, reuse):
    from opd_engine.adapters import reference
    from opd_engine.synthesis import evaluate

    calculate = reference.solve_column
    scope = reference.reuse_column_targets if reuse else nullcontext
    solve = evaluate._solve
    calls, attempts = 0, []

    def counted(*args, **kwargs):
        nonlocal calls
        calls += 1
        return calculate(*args, **kwargs)

    def timed(*args):
        started, before = monotonic(), calls
        result = solve(*args)
        attempts.append([monotonic() - started, calls - before])
        return result

    with (patch.object(reference, "reuse_column_targets", scope),
          patch.object(reference, "solve_column", counted),
          patch.object(evaluate, "_solve", timed),
          patch.object(evaluate, "FOUR_SECONDS", 240)):
        started = monotonic()
        result = evaluate.evaluate(comparison).candidates[0].rigorous
        wall = monotonic() - started
    result.figures = [f for f in result.figures if f.quantity != "elapsed_time"]
    return {"wall": wall, "attempts": attempts, "result": result.model_dump(mode="json")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("feed", choices=TREES)
    args = parser.parse_args()
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[name] = "1"
    comparison = replay.screened(args.feed)
    tree = next(c for c in comparison.candidates if c.id == TREES[args.feed])
    comparison = comparison.model_copy(update={"candidates": [tree]})
    before = measure(comparison, reuse=False)
    after = measure(comparison, reuse=True)
    same = before["result"] == after["result"]
    for label, data in (("before", before), ("after", after)):
        print(label, json.dumps({k: value for k, value in data.items() if k != "result"}),
              data["result"]["status"])
    print("Identical results:", same)
    if not same:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
