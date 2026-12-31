"""Replay D980 on one feed and write resumable, unvalidated CSV results."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engine"), str(ROOT / "engine" / "tests")]
FIELDS = (
    "feed", "mode", "budget_s", "tree", "structure", "validation", "screening",
    "status", "attempts", "seconds", "column_solves", "deadline_reached",
    "reboiler_duty_W", "condenser_duty_W", "stages", "products", "reasons",
)


def screened(feed):
    from opd_engine.synthesis.screening import screen
    from opd_engine.synthesis.sequences import generate
    from test_screening import CAS, comparison
    from test_sequences import case

    if feed == "hydrocarbons":
        return screen(generate(*case(5)))
    with patch.dict(CAS, {"pentanol": "71-41-0"}):
        return screen(comparison("UNIFAC_DORTMUND", 101325, "methanol", "ethanol",
                                 "propanol", "butanol", "pentanol"))


def solve(comparison, seconds):
    from opd_engine.adapters import reference
    from opd_engine.synthesis import evaluate

    calculate = reference.solve_column
    calls = 0

    def counted(*args, **kwargs):
        nonlocal calls
        calls += 1
        return calculate(*args, **kwargs)

    with patch.object(reference, "solve_column", counted), patch.object(evaluate, "FOUR_SECONDS", seconds):
        answer = evaluate.evaluate(comparison)
    rates, purity = evaluate._plan(comparison.problem)
    feed = comparison.problem.feed
    rows = []
    for candidate in answer.candidates:
        result = candidate.rigorous
        figures = {}
        for f in result.figures:
            figures.setdefault(f.quantity, []).append(f.value)
        row = {
            "tree": candidate.id, "structure": candidate.structure, "validation": candidate.validation,
            "screening": candidate.screening.status, "status": result.status,
            "attempts": figures["attempts"][0], "seconds": round(figures["elapsed_time"][0], 3),
            "deadline_reached": int("deadline_reached" in figures),
            "stages": json.dumps(figures["number_of_stages"]) if "number_of_stages" in figures else None,
            "reasons": json.dumps([r.model_dump() for r in result.reasons]),
        }
        if result.products:
            row["products"] = json.dumps([
                {"component": p.component, "purity": p.purity.value, "planned_purity": purity[p.component],
                 "recovery": p.recovery.value, "recovery_minus_plan": p.recovery.value -
                 purity[p.component] * rates[p.component] / (feed.molar_flow.value * feed.mole_fractions[p.component])}
                for p in result.products
            ])
        for duty in ("reboiler_duty", "condenser_duty"):
            if duty in figures:
                row[duty + "_W"] = sum(figures[duty])
        rows.append(row)
    return rows, calls


def read_rows(path, metadata):
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError(f"{path}: unexpected CSV fields")
        rows = {}
        for row in reader:
            if any(row[key] != str(value) for key, value in metadata.items()) or row["tree"] in rows:
                raise ValueError(f"{path}: run settings differ or the tree is duplicated")
            rows[row["tree"]] = row
        return rows


def save_rows(path, rows, metadata):
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows({**row, **metadata} for row in rows.values())
    temporary.replace(path)


def compare_saved(rows, saved):
    """Compare full replay values while ignoring timing and work counters."""
    fields = ("structure", "validation", "screening", "status", "attempts")
    numeric = ("reboiler_duty_W", "condenser_duty_W")
    structured = ("stages", "products", "reasons")

    def comparable(row):
        return ([row.get(key) for key in fields],
                [float(row[key]) if row.get(key) else None for key in numeric],
                [json.loads(row[key]) if row.get(key) else None for key in structured])

    missing = rows.keys() ^ saved.keys()
    changed = [tree for tree in rows.keys() & saved.keys()
               if comparable(rows[tree]) != comparable(saved[tree])]
    if missing or changed:
        raise SystemExit(f"Saved replay differs: missing or extra {sorted(missing)}, changed {sorted(changed)}")


def coverage(rows, bounded):
    from opd_engine.synthesis.report import difference_uncertainty

    duties = {tree: float(row["reboiler_duty_W"]) for tree, row in rows.items() if row["status"] == "solved"}
    if len(duties) != 14:
        return {"coverage": "inconclusive", "full_run_qualified": len(duties)}
    best = min(duties, key=duties.get)
    group = [tree for tree, duty in duties.items()
             if duty - duties[best] <= difference_uncertainty(0.30 * duty, 0.30 * duties[best])]
    qualified = [tree for tree in group if tree in bounded and bounded[tree]["status"] == "solved"]
    return {"coverage": "pass" if qualified else "fail", "raw_minimum": best, "group_size": len(group),
            "within_band": group, "qualified_in_budget": qualified,
            "missed_group_members": [tree for tree in group if tree not in qualified]}


def run(args):
    mode = "bounded" if args.bounded else "full"
    seconds = 55 if args.bounded else args.seconds
    metadata = {"feed": args.feed, "mode": mode, "budget_s": seconds}
    rows = read_rows(args.output, metadata) if args.output.exists() else {}
    bounded = (read_rows(args.bounded_csv, {"feed": args.feed, "mode": "bounded", "budget_s": 55})
               if args.bounded_csv else None)
    started = monotonic()
    if args.bounded and not rows:
        answers, calls = solve(screened(args.feed), seconds)
        rows = {row["tree"]: row for row in answers}
        save_rows(args.output, rows, metadata)
        print(f"{calls} column solves in the bounded run")
    elif not args.bounded and (len(rows) != 14 or any(row["status"] == "worker_error" for row in rows.values())):
        comparison = screened(args.feed)
        env = {**os.environ, "PYTHONUTF8": "1", "OMP_NUM_THREADS": "1",
               "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}

        def work(candidate):
            one = comparison.model_copy(update={"candidates": [candidate]})
            command = [sys.executable, str(Path(__file__).resolve()), "--worker", str(seconds)]
            try:
                done = subprocess.run(command, env=env, input=one.model_dump_json(), capture_output=True,
                                      text=True, timeout=2 * seconds, check=True)
                return json.loads(done.stdout.splitlines()[-1])
            except (subprocess.SubprocessError, ValueError, IndexError) as exc:
                # Only the last line on screen: the text holds local paths and does not belong in the CSV.
                error = (getattr(exc, "stderr", None) or str(exc)).strip().splitlines()[-1]
                print(candidate.id, error[-300:], file=sys.stderr)
                return {"tree": candidate.id, "structure": candidate.structure, "validation": "not_validated",
                        "screening": candidate.screening.status, "status": "worker_error",
                        "reasons": json.dumps([{"code": type(exc).__name__}])}

        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            pending = [pool.submit(work, candidate) for candidate in comparison.candidates
                       if rows.get(candidate.id, {}).get("status") in (None, "worker_error")]
            for future in as_completed(pending):
                row = future.result()
                rows[row["tree"]] = row
                save_rows(args.output, rows, metadata)
                print(row["tree"], row["status"], flush=True)
    print(f"{len(rows)} rows in {args.output}, {monotonic() - started:.1f} s this invocation")
    recoveries = {}
    for row in rows.values():
        for product in json.loads(row.get("products") or "[]"):
            recoveries.setdefault(product["component"], []).append(product["recovery"])
    if recoveries:
        print(json.dumps({"recovery_across_measured_rows": {
            component: {"rows": len(values), "min": min(values), "max": max(values),
                        "spread": max(values) - min(values) if len(values) > 1 else None}
            for component, values in recoveries.items()
        }}, indent=2))
    if bounded is not None:
        print(json.dumps(coverage(rows, bounded), indent=2))
    if args.reference_csv is not None:
        compare_saved(read_rows(args.output, metadata), read_rows(args.reference_csv, metadata))
        print("Full replay matches saved duties, products, qualification and reasons")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        from opd_engine.synthesis.contract import Comparison

        rows, calls = solve(Comparison.model_validate_json(sys.stdin.read()), int(sys.argv[2]))
        print(json.dumps({**rows[0], "column_solves": calls}))
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("feed", choices=["alcohols", "hydrocarbons"])
        parser.add_argument("output", type=Path)
        parser.add_argument("--jobs", type=int, choices=range(1, 7), default=6)
        parser.add_argument("--seconds", type=int, default=240, help="full-run allowance per tree")
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument("--bounded", action="store_true")
        mode.add_argument("--bounded-csv", type=Path, help="compare a saved bounded run to the full run")
        parser.add_argument("--reference-csv", type=Path, help="require exact agreement with a saved full run")
        args = parser.parse_args()
        if args.seconds <= 0:
            parser.error("--seconds must be positive")
        if args.bounded and args.reference_csv:
            parser.error("--reference-csv requires a full run")
        run(args)
