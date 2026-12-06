"""Flowsheet-level design specifications over the converged sequential solver."""

from __future__ import annotations

import copy
import math

from scipy.optimize import brentq, least_squares

from ..adapter import OPDDocument, SimulationResult
from ..models import Study, StudyVariable


class StudyError(ValueError):
    pass


class StudyRunner:
    def __init__(self, document: OPDDocument, study: Study):
        self.study = study
        self.base = {key: value for key, value in document.items() if key not in {"study", "results"}}
        self.sets = self._order_sets()
        adjusted = [spec.variable.key() for spec in study.adjust]
        destinations = {spec.destination.key() for spec in self.sets}
        if len(adjusted) != len(set(adjusted)) or destinations.intersection(adjusted):
            raise StudyError("each input can have only one Set or Adjust writer")
        for spec in self.sets:
            source = self._input(self.base, spec.source)
            destination = self._input(self.base, spec.destination)
            if source["unit"] != destination["unit"]:
                raise StudyError("Set inputs must use the same units")
        for spec in study.adjust:
            self._input(self.base, spec.variable)
            self._check_observer(spec.observe)
            if not math.isfinite(spec.target.value):
                raise StudyError("Adjust target must be finite")
        if study.sensitivity is not None:
            sweep = study.sensitivity
            self._input(self.base, sweep.variable)
            if sweep.variable.key() in destinations.union(adjusted):
                raise StudyError("the sensitivity input cannot be controlled by Set or Adjust")
            for variable in sweep.observe:
                self._check_observer(variable)

    def _order_sets(self):
        pending = {spec.destination.key(): spec for spec in self.study.sets}
        if len(pending) != len(self.study.sets):
            raise StudyError("Set destinations must be unique")
        ordered = []
        while pending:
            ready = [spec for spec in pending.values() if spec.source.key() not in pending]
            if not ready:
                raise StudyError("Set specifications contain a cycle")
            for spec in ready:
                ordered.append(pending.pop(spec.destination.key()))
        return ordered

    def _check_observer(self, variable: StudyVariable) -> None:
        group = "units" if variable.kind == "unit" else "streams"
        if not any(entry["id"] == variable.id for entry in self.base[group]):
            raise StudyError(f"unknown result {variable.id}.{variable.field}")

    @staticmethod
    def _input(doc: OPDDocument, variable: StudyVariable) -> dict:
        if variable.kind == "unit":
            block = next((part.get("specs", {}) for part in doc["units"] if part["id"] == variable.id), {})
        else:
            feed_ids = {unit["id"] for unit in doc["units"] if unit["type"] == "feed"}
            block = next((part.get("state") or {} for part in doc["streams"]
                          if part["id"] == variable.id and part["from"]["unit"] in feed_ids), {})
        field = block.get(variable.field)
        if not isinstance(field, dict) or not {"value", "unit"} <= field.keys():
            raise StudyError(f"input {variable.id}.{variable.field} must be an existing quantity")
        return field

    @staticmethod
    def _output(result: SimulationResult, variable: StudyVariable) -> dict:
        group = "units" if variable.kind == "unit" else "streams"
        field = result.document["results"][group].get(variable.id, {}).get(variable.field)
        if not isinstance(field, dict) or not {"value", "unit"} <= field.keys():
            raise StudyError(f"result {variable.id}.{variable.field} is unavailable")
        return field

    def run(self, simulate):
        result = self._solve(self.base, simulate)
        if not result.converged:
            return result, {}
        details = {
            "adjustments": [
                {"input": spec.variable.model_dump(), "output": spec.observe.model_dump(),
                 "value": self._input(result.document, spec.variable),
                 "observed": self._output(result, spec.observe)} for spec in self.study.adjust
            ],
        }
        if self.study.sensitivity is not None:
            details["sensitivity"] = self._sweep(simulate)
        return result, details

    def _solve(self, base, simulate):
        def evaluate(values):
            doc = copy.deepcopy(base)
            for spec, value in zip(self.study.adjust, values):
                self._input(doc, spec.variable)["value"] = float(value)
            for spec in self.sets:
                val = self._input(doc, spec.source)["value"] * spec.factor + spec.offset
                if not math.isfinite(val):
                    raise StudyError("Set produced a non-finite value")
                self._input(doc, spec.destination)["value"] = val
            return simulate(doc)

        if not self.study.adjust:
            return evaluate([])
        lower = [spec.lower for spec in self.study.adjust]
        upper = [spec.upper for spec in self.study.adjust]

        def residuals(result):
            if not result.converged:
                raise StudyError("Adjust could not solve the flowsheet at a trial point")
            errors = []
            for spec in self.study.adjust:
                quantity = self._output(result, spec.observe)
                if quantity["unit"] != spec.target.unit:
                    raise StudyError("Adjust result and target units must match")
                errors.append((quantity["value"] - spec.target.value) / max(1.0, abs(spec.target.value)))
            return errors

        if len(lower) == 1:
            def residual(value):
                return residuals(evaluate([value]))[0]

            a, b = residual(lower[0]), residual(upper[0])
            if a * b > 0:
                raise StudyError("Adjust target is not bracketed by the input bounds")
            value = brentq(residual, lower[0], upper[0], xtol=1e-12)
            result = evaluate([value])
        else:
            seed = [min(hi, max(lo, self._input(base, spec.variable)["value"]))
                    for spec, lo, hi in zip(self.study.adjust, lower, upper)]
            solve = least_squares(lambda values: residuals(evaluate(values)), seed,
                                  bounds=(lower, upper), x_scale="jac", max_nfev=100,
                                  ftol=1e-12, xtol=1e-12, gtol=1e-12)
            result = evaluate(solve.x)
        if max(abs(err) for err in residuals(result)) > 1e-7:
            raise StudyError("Adjust could not meet all targets within the bounds")
        return result

    def _sweep(self, simulate):
        sweep = self.study.sensitivity
        assert sweep is not None
        rows = []
        for value in sweep.values:
            point = copy.deepcopy(self.base)
            changed = self._input(point, sweep.variable)
            changed["value"] = value
            try:
                result = self._solve(point, simulate)
                if not result.converged:
                    raise StudyError("flowsheet did not converge")
                rows.append({"input": changed, "outputs": [self._output(result, v) for v in sweep.observe]})
            except StudyError as exc:
                rows.append({"input": changed, "error": str(exc)})
        return {"input": sweep.variable.model_dump(),
                "outputs": [v.model_dump() for v in sweep.observe], "rows": rows}
