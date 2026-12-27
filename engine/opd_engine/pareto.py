"""Approximate a flowsheet Pareto front using the existing Study optimiser (T294).

`optimize_pareto(document, request)` takes the Study `variables` and optional
`constraints`, plus two or three `objectives` of the form
`{"objective": <StudyVariable>, "goal": "minimize" | "maximize"}`.
`divisions` (default 4) sets the resolution of the simplex of weights.
`max_solutions` (default 500) limits adapter calls, including failed calls and
Adjust iterations. Identical adapter inputs share a cached solve.

Optimise each objective separately for normalisation, then minimise the
augmented weighted Tchebycheff objective on the simplex (Steuer and Choo,
Mathematical Programming 26, 1983, 326-352). Report the non-dominated feasible
trials from all runs. The front is sampled using the local Study optimiser.
Ideal and nadir are the coordinate-wise best and worst points of this set, in
the original units and objective directions. The knee is the point nearest
the ideal in Euclidean distance after scaling by the front's ideal-to-nadir
ranges. Constant objectives add zero distance.
"""

from __future__ import annotations

import json
import math
from typing import Literal

from pydantic import Field, ValidationError

from .adapter import Issue, Severity
from .adapters.formula import compile_formula
from .adapters.study import StudyError, StudyRunner
from .models import BoundedVariable, ConstraintSpec, FormulaSpec, OptimizeSpec, Study, StudyVariable, _Strict
from .runtime import _issue_dict, _load_engine


class _Objective(_Strict):
    objective: StudyVariable
    goal: Literal["minimize", "maximize"] = "minimize"


class _Request(_Strict):
    variables: list[BoundedVariable] = Field(min_length=1, max_length=5)
    constraints: list[ConstraintSpec] = Field(default_factory=list, max_length=10)
    objectives: list[_Objective] = Field(min_length=2, max_length=3)
    divisions: int = Field(default=4, ge=2, le=12)
    max_solutions: int = Field(default=500, ge=1, le=5000)
    engine: str = "reference"


class _BudgetReached(Exception):
    pass


class _ParetoRunner(StudyRunner):
    def __init__(self, document, study, ask):
        super().__init__(document, study)
        self.ask = ask
        self.points = {}
        self.failed = {}
        for objective in ask.objectives:
            self._check_observer(objective.objective)

    def _solve(self, base, simulate):
        variables = [dict(self._input(base, v.variable)) for v in self.ask.variables]
        key = tuple(q["value"] for q in variables)
        try:
            result = super()._solve(base, simulate)
            if not result.converged:
                detail = ", ".join(dict.fromkeys(issue.code for issue in result.issues))
                raise StudyError(detail or "the flowsheet did not converge")
            values = [self._output(result, obj.objective) for obj in self.ask.objectives]
            constraints = [(self._output(result, c.observe)["value"], c) for c in self.ask.constraints]
            if not all(math.isfinite(q["value"]) for q in values) or not all(math.isfinite(v) for v, _ in constraints):
                raise StudyError("a study result is not finite")
        except (ValueError, ArithmeticError, TypeError, KeyError) as exc:
            self.failed.setdefault(key, {"variables": variables, "reason": str(exc)})
            raise StudyError(str(exc)) from exc
        for value, constraint in constraints:
            tolerance = 1e-6 * (max(abs(constraint.lower or 0), abs(constraint.upper or 0)) or 1)
            if ((constraint.lower is not None and value < constraint.lower - tolerance)
                    or (constraint.upper is not None and value > constraint.upper + tolerance)):
                return result
        self.points.setdefault(key, {"variables": variables, "objectives": [dict(q) for q in values]})
        return result


def _optimise(document, ask, simulate, progress=None):
    from .adapters.study_steps import Pause
    study = Study.model_validate(document.get("study") or {})
    spec = OptimizeSpec(variables=ask.variables, constraints=ask.constraints, **ask.objectives[0].model_dump())
    study = study.model_copy(update={"optimize": spec, "sensitivity": None})
    runner = _ParetoRunner(document, study, ask)
    base = runner.base
    cache, failures = {}, []
    signs = [1 if obj.goal == "minimize" else -1 for obj in ask.objectives]

    def solve(doc):
        key = json.dumps(doc, sort_keys=True, allow_nan=False)
        if key not in cache:
            if len(cache) >= ask.max_solutions:
                raise _BudgetReached("flowsheet solution limit reached")
            try:
                cache[key] = simulate(doc)
            except Exception as exc:
                cache[key] = StudyError(f"{type(exc).__name__}: {exc}")
        result = cache[key]
        if isinstance(result, StudyError):
            raise result
        return result

    def run(objective, label):
        runner.base = base
        runner.study.optimize = spec.model_copy(update=objective)
        try:
            runner._optimize(solve)
        except (StudyError, _BudgetReached) as exc:
            failures.append({**label, "reason": str(exc)})
            if isinstance(exc, _BudgetReached):
                raise
            return None
        key = tuple(runner._input(runner.base, entry.variable)["value"] for entry in ask.variables)
        return runner.points[key]

    def scores(point):
        return tuple(sign * q["value"] for sign, q in zip(signs, point["objectives"]))

    limited = False
    try:
        anchors = []
        for i, obj in enumerate(ask.objectives):
            anchor = run({"objective": obj.objective, "goal": obj.goal}, {"objective_index": i})
            if anchor is not None:
                anchors.append(scores(anchor))
        if runner.points:
            payoff = anchors or list(map(scores, runner.points.values()))
            columns = list(zip(*payoff))
            observed_columns = list(zip(*map(scores, runner.points.values())))
            names = [f"v{i}" for i in range(len(signs))]
            variables = {name: obj.objective for name, obj in zip(names, ask.objectives)}
            formula_id = "pareto-merit"
            while formula_id in runner.formulas:
                formula_id += "x"
            objective = StudyVariable(kind="formula", id=formula_id, field="value")
            d = ask.divisions
            grid = [(a, d - a) for a in range(d + 1)] if len(signs) == 2 else [
                (a, b, d - a - b) for a in range(d + 1) for b in range(d - a + 1)]
            # Balanced weights first, then progressively more extreme tradeoffs.
            for weights in sorted(grid, key=lambda w: sum(v * v for v in w)):
                if max(weights) == d:
                    continue
                terms = []
                for name, sign, weight, col, observed in zip(names, signs, weights, columns, observed_columns):
                    low = min(col)
                    width = max(col) - low or max(observed) - min(observed) or max(abs(low), 1.0)
                    terms.append(f"({max(weight / d, 0.001):.12g}*({sign}*{name}-({low:.15g}))/{width:.15g})")
                expression = f"max({','.join(terms)})+0.001*({'+'.join(terms)})"
                formula = FormulaSpec(id=formula_id, expression=expression, variables=variables)
                # This is a result formula with no dependants or input writes.
                runner.formulas[formula_id] = (formula, compile_formula(expression)[0])
                run({"objective": objective, "goal": "minimize"}, {"weights": [w / d for w in weights]})
    except Pause:
        if progress is None:
            raise
        progress["paused"] = True
    except _BudgetReached:
        limited = True

    unique = {}
    for point in runner.points.values():
        unique.setdefault(scores(point), point)
    front = []
    for value in sorted(unique):
        if not any(other != value and all(a <= b for a, b in zip(other, value)) for other in unique):
            front.append(value)
    issues = []
    if limited or not front:
        detail = "flowsheet solution limit reached" if limited else "no feasible flowsheet solution"
        issues.append(_issue_dict(Issue(Severity.WARNING if front else Severity.ERROR, "invalid_study",
                                        "issues.invalid_study", params={"detail": detail})))
    ideal = nadir = knee = None
    points = [unique[value] for value in front]
    if front:
        best = [min(col) for col in zip(*front)]
        worst = [max(col) for col in zip(*front)]
        ideal = [dict(q, value=s * v) for q, s, v in zip(points[0]["objectives"], signs, best)]
        nadir = [dict(q, value=s * v) for q, s, v in zip(points[0]["objectives"], signs, worst)]
        index = min(range(len(front)), key=lambda i: math.hypot(*(
            (v - b) / (w - b) for v, b, w in zip(front[i], best, worst) if w > b)))
        knee = points[index]
    if progress is not None and progress.pop("paused", False):
        progress["points"] = points
        raise Pause
    return {"ok": bool(front), "objectives": [obj.model_dump() for obj in ask.objectives],
            "variables": [entry.variable.model_dump() for entry in ask.variables], "points": points,
            "ideal": ideal, "nadir": nadir, "knee": knee, "failed_points": list(runner.failed.values()),
            "failed_runs": failures, "solutions": len(cache), "limit_reached": limited, "issues": issues}


def optimize_pareto(document: dict, request: dict) -> dict:
    """Solve a multi-objective Study with the selected engine."""
    try:
        ask = _Request.model_validate(request)
        if not isinstance(document, dict):
            raise StudyError("expected a flowsheet document")
        result = _optimise(document, ask, _load_engine(ask.engine).simulate)
        json.dumps(result, allow_nan=False)
        return result
    except ValidationError as exc:
        err = exc.errors()[0]
        detail = f"{'.'.join(map(str, err['loc']))}: {err['msg']}"
    except (ValueError, KeyError, TypeError, ArithmeticError) as exc:
        detail = str(exc)
    issue = Issue(Severity.ERROR, "invalid_study", "issues.invalid_study", params={"detail": detail})
    return {"ok": False, "points": [], "issues": [_issue_dict(issue)]}
