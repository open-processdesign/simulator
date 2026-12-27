#!/usr/bin/env python3
"""Rigorous duties and costs of every sequence on many feeds, to judge the screening of T1372 against.

    python engine/scripts/build_screening_feeds.py [-j 4]      writes engine/tests/data/screening_feeds.json

Each column of a generated candidate is solved stage by stage (stage_column.py) with the feed, the distillate rate and
the distillate fraction of the light key that the shortcut solution gives, so every sequence makes the same products. The
stages are those of the shortcut method, rounded up, with a condenser; the reflux is what the fraction needs; the
feed stage is the one with the lowest duty, within a twentieth of the stages. This is a reference for tests, not the solution at equal purity of T1373.
A column that does not solve is recorded with the reason and its sequence has no duty.

For ternary mixtures the annual cost is that of the solutions at equal purity (synthesis/evaluate.py; T1373, T1374),
8000 h/year and a capital charge of 0.2, without the search. The sequences that the screening leaves out are priced too.
"""

from __future__ import annotations

import argparse
import json
import math
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

os.environ.setdefault("OMP_NUM_THREADS", "1")  # one process per core already

from opd_engine import runtime
from opd_engine.adapters.reference import _Thermo
from opd_engine.models import load
from opd_engine.stage_column import Specs, StageError, StageFeed, solve_stages
from opd_engine.synthesis.contract import RIGOROUS_COMPONENTS, Reason, Screening
from opd_engine.synthesis.evaluate import cost_and_search, evaluate
from opd_engine.synthesis.screening import screen
from opd_engine.synthesis.sequences import generate

OUT = Path(__file__).resolve().parents[1] / "tests" / "data" / "screening_feeds.json"
CAS = {"benzene": "71-43-2", "toluene": "108-88-3", "p-xylene": "106-42-3", "cumene": "98-82-8",
       "propane": "74-98-6", "butane": "106-97-8", "isopentane": "78-78-4", "pentane": "109-66-0", "hexane": "110-54-3",
       "heptane": "142-82-5", "octane": "111-65-9", "ethanol": "64-17-5", "propanol": "71-23-8", "butanol": "71-36-3"}
MIXTURES = [  # method, pressure in Pa, components from light to heavy
    ("IDEAL", 101325.0, ("benzene", "toluene", "p-xylene")),
    ("PR", 900000.0, ("propane", "butane", "pentane")),
    ("IDEAL", 300000.0, ("butane", "isopentane", "pentane")),  # a difficult split
    ("PR", 200000.0, ("pentane", "hexane", "heptane")),
    ("IDEAL", 101325.0, ("ethanol", "propanol", "butanol")),
]
COMPOSITIONS = [(1 / 3, 1 / 3, 1 / 3), (0.8, 0.1, 0.1), (0.1, 0.8, 0.1), (0.1, 0.1, 0.8), (0.45, 0.1, 0.45)]
FOUR = [("IDEAL", 200000.0, ("pentane", "hexane", "heptane", "octane")), ("IDEAL", 101325.0, ("benzene", "toluene", "p-xylene", "cumene"))]
FOUR_COMPOSITIONS = [(0.25, 0.25, 0.25, 0.25), (0.7, 0.1, 0.1, 0.1), (0.1, 0.1, 0.1, 0.7)]


def q(value: float, unit: str) -> dict[str, Any]:
    return {"value": value, "unit": unit}


def cases() -> list[tuple[dict[str, Any], dict[str, Any]]]:
    found = []
    for mixtures, compositions in ((MIXTURES, COMPOSITIONS), (FOUR, FOUR_COMPOSITIONS)):
        for package, pressure, ids in mixtures:
            for k, z in enumerate(compositions):
                share = (0.98, 0.95, 0.99)[k % 3]
                found.append((
                    {"name": "/".join(ids), "thermo": {"package": package}, "components": [{"id": c, "name": c, "cas": CAS[c]} for c in ids]},
                    {"feed": {"vapor_fraction": q(0, "1"), "pressure": q(pressure, "Pa"), "molar_flow": q(100, "mol/s"),
                              "mole_fractions": dict(zip(ids, z))},
                     "targets": [{"component": c, "purity": share, "recovery": share} for c in ids]}))
    return found


def column_duty(th: Any, feed: dict[str, Any], top: dict[str, Any], light: str, stages: float, guess: float, P: float) -> float:
    """Reboiler duty (W) at the feed stage with the lowest duty."""
    from scipy.optimize import brentq

    z = [feed["mole_fractions"][c] for c in th.ids]
    F, D = feed["molar_flow"]["value"], top["molar_flow"]["value"]
    boiling = th.flash(z, P=P, VF=0.0)
    k, target, N = th.ids.index(light), top["mole_fractions"][light], math.ceil(stages) + 1

    near: list[Any] = [None]  # the unknowns of the last solution, where the next one starts
    start = [guess]  # the last reflux that was found: the next feed stage needs nearly the same

    def at(stage: int) -> float:
        solved: dict[float, tuple[float, float]] = {}

        def miss(R: float) -> float:
            if R not in solved:
                feeds = [StageFeed(stage, F, z, boiling.H, [0.0] * len(z), boiling.T)]
                profile, near[0] = solve_stages(th, feeds, [P] * N, Specs(N, "total", True, {"reflux_ratio": R, "top_rate": D}), start=near[0])
                liquid, vapour = profile.l.sum(axis=1), profile.v.sum(axis=1)
                duty = vapour[-1] * profile.HV[-1] + liquid[-1] * profile.HL[-1] - liquid[-2] * profile.HL[-2]
                solved[R] = float(profile.l[0][k] / liquid[0]), float(duty)
            return math.log((1 - target) / (1 - solved[R][0]))

        low = high = start[0]
        while miss(high) < 0:
            low, high = high, 1.06 * high
            if high > 40 * guess:
                raise StageError("column_target_unreachable")
        while miss(low) > 0:
            low, high = low / 1.06, low
        R = brentq(miss, low, high, rtol=1e-3)
        miss(R)
        start[0] = R
        return solved[R][1]

    best: dict[int, float] = {}
    stage = N // 2

    def duty(j: int) -> float:
        if j not in best:
            try:
                best[j] = at(j) if 2 <= j <= N - 1 else math.inf
            except StageError:
                best[j] = math.inf
        return best[j]

    step = max(N // 8, 1)
    while True:  # downhill over the feed stages, with a shrinking step
        better = min((stage, stage - step, stage + step), key=duty)  # stays where all of them fail
        if better == stage:
            if step <= max(N // 20, 1):  # the duty is flat around the best stage
                break
            step //= 2
        stage = better
    if not math.isfinite(best[stage]):
        raise StageError("column_target_unreachable")
    return best[stage]


def costs(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """USD/year of every sequence, also of those that the screening leaves out, or why there is none."""
    comparison = screen(generate(doc, request))
    if len(comparison.problem.components) > RIGOROUS_COMPONENTS:
        return {}
    everything = [c.model_copy(update={"screening": Screening(status="kept", reasons=[
        Reason(code="best_of_screening", figures=c.screening.figures[:1])], figures=c.screening.figures)}) for c in comparison.candidates]
    priced = cost_and_search(evaluate(comparison.model_copy(update={"candidates": everything})),
                             operating_hours=8000, capital_charge=0.2, relative_uncertainty=0.05)
    return {c.structure: round(c.cost.annual_cost.value) * 1.0 if c.cost.annual_cost else (c.cost.reasons or c.rigorous.reasons)[0].code
            for c in priced.candidates}


def solve(case: tuple[dict[str, Any], dict[str, Any]]) -> dict[str, Any]:
    doc, request = case
    comparison = generate(doc, request)
    duties: dict[str, Any] = {}
    for candidate in comparison.candidates:
        result = runtime.simulate(candidate.document)
        try:
            if not result["converged"]:
                raise StageError(result["issues"][0]["code"])
            th = _Thermo(load(candidate.document))
            results, total = result["document"]["results"], 0.0
            for column in candidate.columns:
                own = results["units"][column.unit]
                ends = {(s["to"]["unit"], "in"): s["id"] for s in candidate.document["streams"]} | {
                    (s["from"]["unit"], s["from"]["port"]): s["id"] for s in candidate.document["streams"]}
                feed, top = (results["streams"][ends[column.unit, port]] for port in ("in", "distillate"))
                total += column_duty(th, feed, top, column.keys[0], own["stages"]["value"], own["reflux_ratio"]["value"], comparison.problem.pressure)
            duties[candidate.structure] = round(total, 1)
        except StageError as exc:
            duties[candidate.structure] = exc.code
    return {"document": doc, "request": request, "reboiler_duty": duties, "annual_cost": costs(doc, request)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-j", type=int, default=4, help="feeds at a time")
    parser.add_argument("--all", action="store_true", help="solve again what the file has already")
    args = parser.parse_args()
    known = [] if args.all or not OUT.exists() else json.loads(OUT.read_text(encoding="utf-8"))
    rows = {json.dumps([r["document"], r["request"]]): r for r in known}
    wanted = {json.dumps(case): case for case in cases()}
    with ProcessPoolExecutor(args.j) as pool:
        for row in pool.map(solve, [case for key, case in wanted.items() if key not in rows]):
            rows[json.dumps([row["document"], row["request"]])] = row
            print(row["document"]["name"], list(row["request"]["feed"]["mole_fractions"].values()), row["reboiler_duty"], row["annual_cost"], flush=True)
            OUT.write_text("[\n" + ",\n".join(json.dumps(rows[key]) for key in wanted if key in rows) + "\n]\n", encoding="utf-8")


if __name__ == "__main__":
    main()
