"""Print unvalidated D979 engineering results for one feed.

Each tree runs in its own process with the D977 rounds and D979 acceptance limits.
Only the 55 s interactive budget is replaced, by --seconds per tree (D977, offline runs).
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engine"), str(ROOT / "engine" / "tests")]
TREES = 5


def rank(duties):
    """D978: reboiler totals of qualifying rows, with the D770 band of 30% per total."""
    from opd_engine.synthesis.report import difference_uncertainty

    if len(duties) < 2:
        return {}
    best = min(duties, key=duties.get)
    ranking = {best: "reference"}
    for tree, duty in duties.items():
        if tree != best:
            band = difference_uncertainty(0.30 * duty, 0.30 * duties[best])
            ranking[tree] = "cannot_be_distinguished" if duty - duties[best] <= band else "higher_duty"
    return ranking


def tree(feed, index, seconds):
    from opd_engine.adapters import reference
    from opd_engine.synthesis import evaluate
    from opd_engine.synthesis.screening import screen
    from opd_engine.synthesis.sequences import generate
    from test_screening import comparison
    from test_sequences import case

    generated = (comparison("NRTL", 101325, "methanol", "ethanol", "propanol", "butanol", share=0.95)
                 if feed == "alcohols" else generate(*case(4)))
    screened = screen(generated)
    calculate, calls, started = reference.solve_column, [], monotonic()

    def counted(*args, **kwargs):
        calls.append(monotonic() - started)
        return calculate(*args, **kwargs)

    one = screened.model_copy(update={"candidates": [screened.candidates[index]]})
    with patch.object(reference, "solve_column", counted), patch.object(evaluate, "FOUR_SECONDS", seconds):
        answer = evaluate.evaluate(one)
    c = answer.candidates[0]
    figures = {}
    for f in c.rigorous.figures:
        figures.setdefault(f.quantity, []).append(f.value)
    problem = screened.problem
    rates, purity = evaluate._plan(problem)
    planned_recovery = {
        component: purity[component] * rates[component] /
        (problem.feed.molar_flow.value * problem.feed.mole_fractions[component])
        for component in problem.components
    }
    print(json.dumps({
        "tree": c.id, "structure": c.structure, "validation": c.validation, "status": c.rigorous.status,
        "column_solves": len(calls), "seconds": round(monotonic() - started, 1),
        "attempts": figures["attempts"][0],
        "stages": figures.get("number_of_stages") or [
            u["specs"]["number_of_stages"]["value"] for u in (c.rigorous.document or {}).get("units", [])
            if u["type"] == "distillation_column"],
        "reboiler_duty_W": sum(figures["reboiler_duty"]) if "reboiler_duty" in figures else None,
        "condenser_duty_W": sum(figures["condenser_duty"]) if "condenser_duty" in figures else None,
        "products": [{"component": p.component, "purity": p.purity.value, "recovery": p.recovery.value,
                      "planned_purity": purity[p.component],
                      "recovery_minus_plan": p.recovery.value - planned_recovery[p.component]}
                     for p in c.rigorous.products],
        "reasons": [{"code": r.code, "params": r.params} for r in c.rigorous.reasons],
    }, default=str))


def run(feed, seconds):
    env = {**os.environ, "OMP_NUM_THREADS": "1", "PYTHONUTF8": "1"}

    def work(index):
        command = [sys.executable, __file__, feed, "--tree", str(index), "--seconds", str(seconds)]
        try:
            done = subprocess.run(command, env=env, capture_output=True, text=True, timeout=2 * seconds, check=True)
        except subprocess.TimeoutExpired:
            return {"tree": index, "status": "stopped", "reasons": [{"code": "external_timeout"}]}
        return json.loads(done.stdout.splitlines()[-1])

    with ThreadPoolExecutor(TREES) as pool:
        rows = list(pool.map(work, range(TREES)))
    duties = {r["tree"]: r["reboiler_duty_W"] for r in rows if r["status"] == "solved"}
    recoveries = {}
    for row in rows:
        for product in row.get("products", []):
            recoveries.setdefault(product["component"], []).append(product["recovery"])
    spread = {component: {"rows": len(values), "min": min(values), "max": max(values),
                          "spread": max(values) - min(values) if len(values) > 1 else None}
              for component, values in recoveries.items()}
    print(json.dumps({"validation": "not_validated", "feed": feed, "seconds_per_tree": seconds,
                      "ranking": rank(duties), "recovery_across_measured_rows": spread, "rows": rows}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("feed", choices=["alcohols", "hydrocarbons"])
    parser.add_argument("--seconds", type=int, default=240)
    parser.add_argument("--tree", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.tree is None:
        run(args.feed, args.seconds)
    else:
        tree(args.feed, args.tree, args.seconds)
