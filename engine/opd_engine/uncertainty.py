"""Monte Carlo uncertainty of a flowsheet (T159I).

    {"inputs": [{"variable": {"kind", "id", "field"}, "distribution": "uniform" | "normal", "lower", "upper"}],
     "outputs": [{"kind", "id", "field"}], "samples"?: 100, "seed"?: 1}

Values are in SI units. A uniform input lies between its limits; for a normal one the limits hold
95 % of the values. The inputs are independent and drawn by Latin hypercube sampling (McKay,
Beckman and Conover, Technometrics 21 (1979) 239), which covers each range evenly with few
samples. Every sample is one solution of the flowsheet with its Set, Adjust and formulas. The rank
correlation (Spearman) shows which input an output follows.
"""

from __future__ import annotations

import copy
import math
import random
from statistics import NormalDist
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, ValidationError, model_validator

from .adapter import EngineAdapter, Issue, Severity
from .adapters.study import StudyError, StudyRunner
from .models import Study, StudyVariable

_Z95 = NormalDist().inv_cdf(0.975)


class UncertainInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    variable: StudyVariable
    distribution: str = Field(pattern="^(uniform|normal)$")
    lower: FiniteFloat
    upper: FiniteFloat

    @model_validator(mode="after")
    def _ordered(self) -> "UncertainInput":
        if self.lower >= self.upper:
            raise ValueError("lower must be below upper")
        return self

    def quantile(self, p: float) -> float:
        if self.distribution == "uniform":
            return self.lower + p * (self.upper - self.lower)
        return NormalDist((self.lower + self.upper) / 2, (self.upper - self.lower) / (2 * _Z95)).inv_cdf(p)


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")

    inputs: list[UncertainInput] = Field(min_length=1, max_length=8)
    outputs: list[StudyVariable] = Field(min_length=1, max_length=6)
    samples: int = Field(default=100, ge=10, le=1000)
    seed: int = 1


def latin_hypercube(samples: int, inputs: int, seed: int) -> list[list[float]]:
    """Probabilities in (0, 1): each column has exactly one value in each of `samples` equal strata."""
    generator = random.Random(seed)
    columns = []
    for _ in range(inputs):
        strata = list(range(samples))
        generator.shuffle(strata)
        columns.append([min(max((k + generator.random()) / samples, 1e-9), 1 - 1e-9) for k in strata])
    return [list(row) for row in zip(*columns)]


def _quantile(ordered: list[float], p: float) -> float:
    at = p * (len(ordered) - 1)
    k = min(int(at), len(ordered) - 2)
    return ordered[k] + (at - k) * (ordered[k + 1] - ordered[k])


def _ranks(values: list[float]) -> list[float]:
    """Ranks, with the mean rank for equal values."""
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    start = 0
    while start < len(order):
        end = start
        while end + 1 < len(order) and values[order[end + 1]] == values[order[start]]:
            end += 1
        for k in order[start:end + 1]:
            ranks[k] = (start + end) / 2
        start = end + 1
    return ranks


def rank_correlation(a: list[float], b: list[float]) -> float | None:
    """Spearman's coefficient; None when one of them does not vary."""
    x, y = _ranks(a), _ranks(b)
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sx, sy = (math.sqrt(sum((v - m) ** 2 for v in c)) for c, m in ((x, mx), (y, my)))
    if sx == 0 or sy == 0:
        return None
    return sum((u - mx) * (v - my) for u, v in zip(x, y)) / (sx * sy)


def _varies(values: list[float]) -> bool:
    """False when the spread is only the solver's rounding."""
    return max(values) - min(values) > 1e-9 * max(map(abs, values))


def uncertainty(doc: dict[str, Any], request: dict[str, Any], engine: EngineAdapter) -> dict[str, Any]:
    """Result with `ok`, `columns` (one row per solved sample), `statistics` and `issues`."""
    def failed(code: str, **params: Any) -> dict[str, Any]:
        return {"ok": False, "columns": {}, "statistics": [], "issues": [Issue(Severity.ERROR, code, f"issues.{code}", params=params)]}

    try:
        ask = Request.model_validate(request)
        study = Study.model_validate({k: v for k, v in (doc.get("study") or {}).items() if k in ("sets", "adjust", "formulas")})
    except ValidationError as exc:
        return failed("uncertainty_request", detail=exc.errors()[0]["msg"])
    errors = [i for i in engine.validate({k: v for k, v in doc.items() if k != "study"}) if i.severity is Severity.ERROR]
    if errors:
        return {**failed("uncertainty_request"), "issues": errors}
    try:
        runner = StudyRunner(doc, study)
        keys = [entry.variable.key() for entry in ask.inputs]
        written = {d.key() for d, _, _ in runner.sets} | {a.variable.key() for a in study.adjust}
        if len(set(keys)) != len(keys) or written & set(keys):
            raise StudyError("an uncertain input can be named once and can have no other writer")
        units = [runner._input(runner.base, entry.variable)["unit"] for entry in ask.inputs]
        for variable in ask.outputs:
            runner._check_observer(variable)
    except StudyError as exc:
        return failed("uncertainty_request", detail=str(exc))

    drawn: list[list[float]] = []
    found: list[list[dict[str, Any]]] = []
    problems: list[str] = []
    for row in latin_hypercube(ask.samples, len(ask.inputs), ask.seed):
        values = [entry.quantile(p) for entry, p in zip(ask.inputs, row)]
        point = copy.deepcopy(runner.base)
        for entry, value in zip(ask.inputs, values):
            runner._input(point, entry.variable)["value"] = value
        try:
            result = runner._solve(point, engine.simulate)
            if not result.converged:
                raise StudyError("the flowsheet did not converge")
            outputs = [runner._output(result, v) for v in ask.outputs]
        except StudyError as exc:
            problems.append(str(exc))
            continue
        drawn.append(values)
        found.append(outputs)
        if hasattr(engine, "preview"):
            engine.preview["accepted"] = len(found)
            engine.preview["last"] = outputs
    if len(found) < max(5, ask.samples // 2):
        return failed("uncertainty_failed", failed=len(problems), samples=ask.samples, detail=problems[0])

    inputs = [list(c) for c in zip(*drawn)]
    outputs = [[q["value"] for q in c] for c in zip(*found)]
    statistics = []
    for variable, values, first in zip(ask.outputs, outputs, found[0]):
        ordered = sorted(values)
        mean = math.fsum(values) / len(values)
        statistics.append({
            "output": variable.model_dump(), "unit": first["unit"], "mean": mean,
            "deviation": math.sqrt(math.fsum((v - mean) ** 2 for v in values) / (len(values) - 1)),
            "low": _quantile(ordered, 0.05), "median": _quantile(ordered, 0.5), "high": _quantile(ordered, 0.95),
            "correlation": [rank_correlation(x, values) if _varies(values) else None for x in inputs]})
    issues = [] if not problems else [Issue(Severity.WARNING, "uncertainty_some_failed", "issues.uncertainty_some_failed",
                                            params={"failed": len(problems), "samples": ask.samples, "detail": problems[0]})]
    return {"ok": True, "issues": issues, "statistics": statistics, "columns": {
        **{f"input_{k}": {"unit": u, "values": c} for k, (u, c) in enumerate(zip(units, inputs))},
        **{f"output_{k}": {"unit": s["unit"], "values": c} for k, (s, c) in enumerate(zip(statistics, outputs))}}}
