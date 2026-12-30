"""Calculation steps of the iterative solvers: recycle loops, columns and the optimiser (T1408, D917).

A solver notes its starting values and its residuals while it runs; the builders here only put the notes into the format of
`adapters/trace.py`. A run that fails has the same steps up to the point where it stopped, with the reason. Nothing is calculated
again. The equations of the methods are in `adapters/recycle.py`, `adapters/column.py`, `stage_column.py` and `adapters/study.py`.
"""

from __future__ import annotations

import math
from typing import Any, Callable

from .adapters.trace import q, step, table, trace

#: Methods of a recycle, with their sources in `trace.refs` of the app.
_RECYCLE_REFERENCES = {"wegstein": ["wegstein"], "broyden": ["broyden"], "newton": ["process_flowsheeting"], "direct": ["process_flowsheeting"]}


class LoopLog:
    """Notes of one recycle loop. `rows` holds, for each pass, the largest relative change and the largest change of a flow."""

    def __init__(self, tears: list[str], method: str, tolerance: float, limit: int) -> None:
        self.tears, self.method, self.tolerance, self.limit = tears, method, tolerance, limit
        self.start: list[tuple[float, float, float]] = []
        self.rows: list[tuple[float, ...]] = []
        self.row_passes: list[int] = []
        self.refused = 0  # passes from an accelerated start that a unit could not calculate
        self.handed_over = False
        self.passes = 0
        self.reason = "unit_failed"

    def build(self) -> dict[str, Any]:
        rows = [(str(k), list(values)) for k, values in enumerate(self.rows, 1)]
        method = "wegstein_broyden" if self.handed_over else self.method
        last = {"recycle_change": q(self.rows[-1][0], "1")} if self.rows else {}
        return trace([
            step("recycle.start", {"tear_streams": q(len(self.tears), "1")}, table(
                [("start_temperature", "K"), ("start_pressure", "Pa"), ("start_flow", "mol/s")],
                [(sid, list(values)) for sid, values in zip(self.tears, self.start)])),
            step(f"recycle.{method}", {"passes": q(self.passes, "1"), "refused_passes": q(self.refused, "1")},
                 table([("recycle_change", "1"), ("flow_change", "mol/s")], rows)),
            step(f"recycle.stop_{self.reason}", {
                **last, "tolerance": q(self.tolerance, "1"), "iterations": q(len(self.rows), "1"), "iteration_limit": q(self.limit, "1")}),
        ], _RECYCLE_REFERENCES[self.method] + (["broyden"] if self.handed_over else []))


# ------------------------------------------------------------------ columns

def bubble_point(log: dict[str, Any], converged: bool) -> list[dict[str, Any]]:
    """Steps of the bubble-point method; `log` is that of `solve_column`."""
    rows = log["rows"]
    last = {"temperature_change": q(rows[-1][0], "K"), "relative_flow_change": q(rows[-1][1], "1")} if rows else {}
    reason = "converged" if converged else log.get("reason", "stopped")
    return [
        step("column.bubble_point_start", {
            "start_top_temperature": q(log["start"][0], "K"), "start_bottom_temperature": q(log["start"][1], "K"),
            "start_vapor_flow": q(log["start"][2], "mol/s")}),
        step("column.bubble_point_iterations", {}, table(
            [("temperature_change", "K"), ("relative_flow_change", "1")], [(str(k), list(values)) for k, values in enumerate(rows, 1)])),
        step(f"column.stop_{reason}", {
            **last, "temperature_tolerance": q(log["tolerance"][0], "K"), "flow_tolerance": q(log["tolerance"][1], "1"),
            "iterations": q(log["iterations"], "1"), "iteration_limit": q(log["limit"], "1")}),
    ]


def target_search(trials: list[tuple[float, float]], target: float, unit: str) -> dict[str, Any]:
    """The search for the reflux ratio or the distillate rate that meets a purity or a recovery."""
    return step("column.target_search", {"target_fraction": q(target, "1"), "searched_value": q(trials[-1][0], unit), "achieved_fraction": q(trials[-1][1], "1")},
                table([("searched_value", unit), ("achieved_fraction", "1")], [(str(k), list(values)) for k, values in enumerate(trials, 1)]))


def newton_runs(runs: list[dict[str, Any]], tolerance: float, converged: bool) -> list[dict[str, Any]]:
    """Steps of the simultaneous correction. A run is one call of Newton's method: from another start, or for a neighbouring problem."""
    runs = [run for run in runs if run["errors"]]
    if not runs:
        return []
    last = runs[-1]
    return [
        step("column.newton_runs", {"runs": q(len(runs), "1")}, table(
            [("start_top_temperature", "K"), ("start_bottom_temperature", "K"), ("iterations", "1"), ("scaled_residual", "1")],
            [(str(k), [*run["start"], len(run["errors"]), run["errors"][-1]]) for k, run in enumerate(runs, 1)])),
        step("column.newton_iterations", {}, table([("scaled_residual", "1")], [(str(k), [e]) for k, e in enumerate(last["errors"], 1)])),
        step("column.stop_newton" if converged else "column.stop_no_start", {
            "scaled_residual": q(last["errors"][-1], "1"), "tolerance": q(tolerance, "1"),
            "iterations": q(sum(len(run["errors"]) for run in runs), "1")}),
    ]


def failed_bubble_point(log: dict[str, Any], trials: list[tuple[float, float]], target: float | None, unit: str) -> dict[str, Any]:
    search = [target_search(trials, target, unit)] if trials and target is not None else []
    return trace(bubble_point(log, False) + search, ["wang_henke"])


def stage_column(runs: list[dict[str, Any]], tolerance: float, converged: bool, references: list[str]) -> dict[str, Any]:
    return trace(newton_runs(runs, tolerance, converged), references)


# ------------------------------------------------------------------ optimiser

class StudyRecorder:
    """Watches the solves of the optimiser: calls `simulate` and notes the inputs that vary, the objective and the constraints.

    A trial is one setting of the inputs; adjustments can solve the flowsheet several times for it, and the last solve counts.
    The search itself is not touched, so why SciPy ended it is not known here; the steps say what can be seen from the trials."""

    def __init__(self, runner: Any, simulate: Callable[[dict[str, Any]], Any]) -> None:
        self.runner, self._simulate, self.spec = runner, simulate, runner.study.optimize
        self.start = self._point(runner.base)
        self.unit = "1"
        self.trials: list[tuple[tuple[float, ...], tuple[float, bool] | None]] = []

    def _point(self, doc: dict[str, Any]) -> tuple[float, ...]:
        return tuple(float(self.runner._input(doc, v.variable)["value"]) for v in self.spec.variables)

    def __call__(self, doc: dict[str, Any]) -> Any:
        result = self._simulate(doc)
        found = None
        if result.converged:
            try:
                objective = self.runner._output(result, self.spec.objective)
                self.unit = objective["unit"]
                found = float(objective["value"]), all(self._met(c, self.runner._output(result, c.observe)["value"]) for c in self.spec.constraints)
            except Exception:  # noqa: BLE001 - the optimiser counts this trial as failed as well
                found = None
        point = self._point(doc)
        if self.trials and self.trials[-1][0] == point:
            self.trials.pop()
        self.trials.append((point, found))
        return result

    @staticmethod
    def _met(limit: Any, value: float) -> bool:
        margin = 1e-6 * (max(abs(limit.lower or 0.0), abs(limit.upper or 0.0)) or 1.0)
        return (limit.lower is None or value >= limit.lower - margin) and (limit.upper is None or value <= limit.upper + margin)

    def build(self, optimum: dict[str, Any] | None) -> dict[str, Any] | None:
        """`optimum` is the answer of the search, None if it has none."""
        variables = self.spec.variables
        # What comes after the search (the last solve, a sensitivity table) is no trial of it.
        trials = self.trials[:optimum["evaluations"] if optimum else None]
        if not trials:
            return None
        sign = 1 if self.spec.goal == "minimize" else -1
        rows: list[tuple[str, list[float]]] = []
        for k, (_, found) in enumerate(trials, 1):
            if found and found[1] and (not rows or sign * found[0] < sign * rows[-1][1][0]):
                rows.append((str(k), [found[0]]))
        spans = [v.upper - v.lower for v in variables]
        # The last trials can be a check of the limits, so the smallest move says whether the search closed in on a point.
        moved = min((max(abs(a - b) / s for a, b, s in zip(new, old, spans)) for (old, _), (new, _) in zip(trials, trials[1:])), default=math.nan)
        steps = []
        for k, v in enumerate(variables):
            quantity = self.runner._input(self.runner.base, v.variable)
            columns, values = ["lower_bound", "upper_bound", "start_value"], [v.lower, v.upper, self.start[k]]
            if optimum:
                columns, values = [*columns, "found_value"], [*values, optimum["variables"][k]["value"]["value"]]
            steps.append(step("optimiser.input", {}, table([(name, quantity["unit"]) for name in columns], [(f"{v.variable.id}/{v.variable.field}", values)])))
        steps.append(step("optimiser.trials", {
            "trials": q(len(trials), "1"), "failed_trials": q(sum(found is None for _, found in trials), "1")},
            table([("objective", self.unit)], rows) if rows else None))
        settings = math.prod(round(s) + 1 for s in spans) if all(v.integer for v in variables) else None
        reason = ("no_result" if optimum is None else "every_combination" if settings == len(trials)
                  else "settled" if moved <= 1e-5 else "ended")
        steps.append(step(f"optimiser.stop_{reason}", {
            "trials": q(len(trials), "1"), **({"smallest_move": q(moved, "1")} if math.isfinite(moved) else {})}))
        return trace(steps, ["scipy_optimize"])
