"""Replay rigorous-column fixtures and compare complete results under D1077."""

import argparse
from contextlib import nullcontext
import cProfile
import json
from pathlib import Path
import sys
from time import perf_counter
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
CASES = {
    "cubic": "benzene-toluene-rigorous-column.opd.json",
    "extractive": "ethanol-extractive-distillation.opd.json",
    "recycle": "butanol-water-decanter.opd.json",
}


def document(case):
    if case == "nrtl":
        sys.path.insert(0, str(ROOT / "engine" / "tests"))
        from test_distillation_column import nrtl_column_doc

        return nrtl_column_doc()
    return json.loads((ROOT / "examples" / CASES[case]).read_text(encoding="utf-8"))


def replay(case):
    from opd_engine.runtime import simulate

    doc = document(case)
    started = perf_counter()
    result = simulate(doc)
    elapsed = perf_counter() - started
    assert result["converged"], result["issues"]
    result["document"]["results"].pop("timestamp", None)
    return {"seconds": elapsed, "result": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=[*CASES, "nrtl"])
    parser.add_argument("output", type=Path)
    parser.add_argument("--against", type=Path)
    parser.add_argument("--profile", type=Path)
    parser.add_argument("--cold", action="store_true", help="use the full flash in every stage iteration")
    parser.add_argument("--warm", action="store_true", help="run the same case once before timing")
    args = parser.parse_args()
    full_flashes = (patch("opd_engine.adapters.reference._Thermo.column_bubble_candidate", return_value=None)
                    if args.cold else nullcontext())
    with full_flashes:
        if args.warm:
            replay(args.case)
        if args.profile:
            profiler = cProfile.Profile()
            answer = profiler.runcall(replay, args.case)
            profiler.dump_stats(args.profile)
        else:
            answer = replay(args.case)
    args.output.write_text(json.dumps(answer), encoding="utf-8")
    print(f"{args.case}: {answer['seconds']:.3f} s")
    if args.against:
        baseline = json.loads(args.against.read_text(encoding="utf-8"))
        if answer["result"] != baseline["result"]:
            raise SystemExit("Results differ from saved baseline")


if __name__ == "__main__":
    main()
