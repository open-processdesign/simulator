"""Flowsheet-level design specifications over the converged sequential solver.

Order of one evaluation: Set and input formulas write inputs, Adjust solves its targets around the
flowsheet, result formulas follow, and the optimiser or the sensitivity table goes around all of it.
"""

from __future__ import annotations

import copy
import math
from itertools import product
from random import Random

from ..adapter import OPDDocument, SimulationResult
from ..models import Study, StudyVariable
from .formula import FormulaError, compile_formula


class StudyError(ValueError):
    def __init__(self, message, *, reason="invalid_study", conflicts=None):
        super().__init__(message)
        self.reason = reason
        self.conflicts = conflicts or []


#: Totals that a study can observe: module -> its results.
_PLANT = {"utilities": ("annual_cost", "annual_co2", "power"),
          "footprint": ("product_mass",),
          "equipment": ("purchase_cost", "bare_module_cost", "total_module_cost", "grassroots_cost"),
          "economics": ("annualised_cost", "npv")}


class StudyRunner:
    def __init__(self, document: OPDDocument, study: Study, *, starts=1, seed=0):
        if type(starts) is not int or not 1 <= starts <= 32 or type(seed) is not int:
            raise StudyError("Expected 1 to 32 starts and an integer seed")
        self.starts = starts
        self.seed = seed
        self.study = study
        self.base = {key: value for key, value in document.items() if key not in {"study", "results"}}
        self.formulas = {}
        for spec in study.formulas:
            if spec.id in self.formulas:
                raise StudyError(f"formula id {spec.id} is used twice")
            try:
                evaluate, names = compile_formula(spec.expression)
            except FormulaError as exc:
                raise StudyError(str(exc)) from exc
            if names != set(spec.variables):
                unknown = sorted(names ^ set(spec.variables))
                raise StudyError(f"formula {spec.id}: names and variables do not match ({', '.join(unknown)})")
            self.formulas[spec.id] = (spec, evaluate)
        self.sets = self._order_sets()
        self._check_formulas()
        adjusted = [spec.variable.key() for spec in study.adjust]
        destinations = {destination.key() for destination, _, _ in self.sets}
        if len(adjusted) != len(set(adjusted)) or destinations.intersection(adjusted):
            raise StudyError("each input can have only one Set or Adjust writer")
        for destination, sources, _ in self.sets:
            for variable in (destination, *sources):
                self._input(self.base, variable)
        for spec in study.sets:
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
        if study.optimize is not None:
            keys = [entry.variable.key() for entry in study.optimize.variables]
            if len(keys) != len(set(keys)) or destinations.union(adjusted).intersection(keys):
                raise StudyError("an optimised input can have no other writer")
            for entry in study.optimize.variables:
                self._input(self.base, entry.variable)
            for variable in (study.optimize.objective, *(c.observe for c in study.optimize.constraints)):
                self._check_observer(variable)

    def _order_sets(self):
        """Writers of inputs, each after the inputs it reads: (destination, sources, function)."""
        writers = [(spec.destination, [spec.source], lambda v, s=spec: v[0] * s.factor + s.offset) for spec in self.study.sets]
        for spec, evaluate in self.formulas.values():
            if spec.destination is not None:
                names = list(spec.variables)
                writers.append((spec.destination, list(spec.variables.values()),
                                lambda v, n=names, f=evaluate: f(dict(zip(n, v)))))
        pending = {writer[0].key(): writer for writer in writers}
        if len(pending) != len(writers):
            raise StudyError("Set destinations must be unique")
        ordered = []
        while pending:
            ready = [w for w in pending.values() if not any(s.key() in pending for s in w[1])]
            if not ready:
                raise StudyError("Set specifications contain a cycle")
            for writer in ready:
                ordered.append(pending.pop(writer[0].key()))
        return ordered

    def _check_formulas(self) -> None:
        """Result formulas may use other formulas, without a cycle."""
        waiting = {}
        for spec, _ in self.formulas.values():
            if spec.destination is not None:
                continue
            for variable in spec.variables.values():
                self._check_observer(variable)
            waiting[spec.id] = {v.id for v in spec.variables.values() if v.kind == "formula"}
        while waiting:
            ready = [name for name, needs in waiting.items() if not needs & waiting.keys()]
            if not ready:
                raise StudyError("formulas contain a cycle")
            for name in ready:
                del waiting[name]

    def _check_observer(self, variable: StudyVariable) -> None:
        if variable.kind == "formula":
            known = variable.id in self.formulas and self.formulas[variable.id][0].destination is None
            if not known or variable.field != "value":
                raise StudyError(f"unknown formula {variable.id}.{variable.field}")
            return
        if variable.kind == "plant":
            if variable.field not in _PLANT.get(variable.id, ()):
                raise StudyError(f"unknown plant total {variable.id}.{variable.field}")
            return
        group = "units" if variable.kind == "unit" else "streams"
        if not any(entry["id"] == variable.id for entry in self.base[group]):
            raise StudyError(f"unknown result {variable.id}.{variable.field}")

        if variable.kind == "stream" and variable.field == "waste_mass":
            self._outlet(variable.id)

        if variable.kind == "stream" and variable.field.startswith(("mole_fraction.", "recovery.")):
            component = variable.field.split(".", 1)[1]
            if not any(c["id"] == component for c in self.base["components"]):
                raise StudyError(f"unknown component {component}")

    def _outlet(self, stream_id):
        products = {u["id"] for u in self.base["units"] if u["type"] == "product"}
        for stream in self.base["streams"]:
            if stream["id"] == stream_id and stream["to"]["unit"] in products:
                return stream["to"]["unit"]
        raise StudyError("waste mass requires a product outlet")

    def _component(self, result, variable):
        # Use this trial's solved feeds, including changes made by Adjust or Set.
        streams = result.document["results"]["streams"]
        field, component = variable.field.split(".", 1)

        def amount(stream):
            state = streams[stream]
            return state["molar_flow"]["value"] * state["mole_fractions"].get(component, 0.0)

        try:
            if field == "mole_fraction":
                value = streams[variable.id]["mole_fractions"].get(component, 0.0)
            else:
                feeds = {u["id"] for u in self.base["units"] if u["type"] == "feed"}
                feed = math.fsum(amount(s["id"]) for s in self.base["streams"] if s["from"]["unit"] in feeds)
                if feed <= 0:
                    raise StudyError(f"recovery of {component} requires positive component feed")
                value = amount(variable.id) / feed
        except KeyError as exc:
            raise StudyError(f"result {variable.id}.{variable.field} is unavailable") from exc
        return {"value": value, "unit": "1"}

    @staticmethod
    def _input(doc: OPDDocument, variable: StudyVariable) -> dict:
        if variable.kind not in ("unit", "stream"):
            raise StudyError(f"{variable.id}.{variable.field} is a result, not an input")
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

    def _output(self, result: SimulationResult, variable: StudyVariable) -> dict:
        if variable.kind == "formula":
            spec, evaluate = self.formulas[variable.id]
            try:
                value = evaluate({name: self._value(result, v) for name, v in spec.variables.items()})
            except FormulaError as exc:
                raise StudyError(str(exc)) from exc
            return {"value": value, "unit": spec.unit}
        if variable.kind == "plant":
            return self._plant(result, variable)
        group = "units" if variable.kind == "unit" else "streams"
        if variable.kind == "stream" and variable.field == "waste_mass":
            from ..waste import waste

            uid = self._outlet(variable.id)
            report = waste(result.document, {"outlets": {uid: {"type": "mixed"}}})
            mass = report["outlets"][0]["totals"]["annual_mass"] if report["ok"] and report["outlets"] else None
            if mass is None:
                raise StudyError(f"waste mass unavailable for {uid}")
            return mass
        if variable.kind == "stream" and variable.field.startswith(("mole_fraction.", "recovery.")):
            return self._component(result, variable)
        field = result.document["results"][group].get(variable.id, {}).get(variable.field)
        if not isinstance(field, dict) or not {"value", "unit"} <= field.keys():
            raise StudyError(f"result {variable.id}.{variable.field} is unavailable")
        return field

    def _value(self, result: SimulationResult, variable: StudyVariable) -> float:
        """A result, or the input of that name where the results do not repeat it."""
        try:
            return self._output(result, variable)["value"]
        except StudyError:
            if variable.kind not in ("unit", "stream"):
                raise
            return self._input(result.document, variable)["value"]

    @classmethod
    def _plant(cls, result: SimulationResult, variable: StudyVariable) -> dict:
        from .. import costing, utilities

        if variable.id == "footprint":
            from ..footprint import footprint

            report = footprint(result.document, {})
            # Product mass is independent of missing feed emission factors.
            outlets = {u["id"] for u in result.document["units"] if u["type"] == "product"}
            if not report["ok"] or not outlets or {p["id"] for p in report["products"]} != outlets:
                raise StudyError("annual mass requires all product outlets")
            return report["totals"]["product_mass"]
        if variable.id == "economics":  # yearly utilities and the capital recovered in equal yearly amounts (T509)
            from ..calc.operating_cost import capital_recovery

            given = result.document.get("economics") or {}
            rate, years = given.get("discount_rate"), given.get("operating_years")
            if variable.field == "npv":
                from ..economics import cash_flow

                if given.get("currency") != "USD" or given.get("annual_revenue") is None:
                    raise StudyError("Study NPV requires USD and annual revenue")
                if not years or not float(years).is_integer() or rate is None:
                    raise StudyError("Study NPV requires whole operating years and a discount rate")
                capital = cls._plant(result, StudyVariable(kind="plant", id="equipment", field="total_module_cost"))
                supply = cls._plant(result, StudyVariable(kind="plant", id="utilities", field="annual_cost"))
                report = cash_flow({"currency": "USD", "fixed_capital": capital["value"],
                                    "annual_revenue": given["annual_revenue"], "variable_opex": supply["value"],
                                    "operating_years": int(years), "discount_rate": rate})
                if not report["ok"]:
                    raise StudyError("invalid Study NPV cash flow assumptions")
                return report["npv"]
            if rate is None or not years or not 0 <= rate <= 1 or not 0 < years <= 100:
                raise StudyError("the annualised cost needs the discount rate and the operating years of the economics inputs")
            parts = [cls._plant(result, StudyVariable(kind="plant", id=i, field=f))["value"] for i, f in (("utilities", "annual_cost"), ("equipment", "total_module_cost"))]
            return {"value": parts[0] + parts[1] * capital_recovery(rate, years), "unit": "USD"}
        if variable.id == "utilities":
            totals = utilities.utilities(result.document, {})
        else:
            totals = costing.costing(result.document, {})
        if not totals["ok"] or not totals["complete"]:
            missing = sorted({i.target.id for i in totals["issues"] if i.target is not None and i.target.id})
            raise StudyError(f"the total {variable.id}.{variable.field} is incomplete ({', '.join(missing) or 'no results'})")
        if variable.id == "utilities" and variable.field == "power":
            usage = [item["consumption"] for item in totals["utilities"].values()]
            if any(item["unit"] != "W" for item in usage):
                raise StudyError("utility consumption is not available in watts")
            return {"value": math.fsum(item["value"] for item in usage), "unit": "W"}
        return totals["totals"][variable.field]

    def run(self, simulate):
        optimum = None
        if self.study.optimize is not None:
            optimum = self._optimize(simulate)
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
        if optimum is not None:
            # The final solve above starts from the clean base, outside trial().
            # Retain a result only when the same inputs reproduce the measurements.
            spec = self.study.optimize
            measured = self._output(result, spec.objective)["value"]
            if measured != optimum["objective"]["value"] or not math.isfinite(measured):
                raise StudyError("The cold solve did not reproduce the objective", reason="not_reproduced")
            margins = []
            for c, expected in zip(spec.constraints, self._selected_constraints, strict=True):
                actual = self._output(result, c.observe)
                if actual["value"] != expected or not math.isfinite(expected):
                    raise StudyError("The cold solve did not reproduce a constraint", reason="not_reproduced")
                margins.append({"observe": c.observe.model_dump(), "unit": actual["unit"],
                                "lower": None if c.lower is None else expected - c.lower,
                                "upper": None if c.upper is None else c.upper - expected})
            optimum["margins"] = margins
            optimum["range_check"] = self._ranges(result.document)
            details["optimum"] = optimum
        indicators = [spec for spec, _ in self.formulas.values() if spec.destination is None]
        if indicators:
            details["formulas"] = [{"id": spec.id, "value": self._output(
                result, StudyVariable(kind="formula", id=spec.id, field="value"))} for spec in indicators]
        if self.study.sensitivity is not None:
            details["sensitivity"] = self._sweep(simulate)
        return result, details

    @staticmethod
    def _ranges(document):
        """Apply the existing property range report to the re-solved point."""
        from ..runtime import evidence_origins

        if not document.get("components") or not document.get("results", {}).get("streams"):
            return None
        try:
            report = evidence_origins(document)
            counts = report.get("counts")
            if not counts or not counts["lines"]:
                return None
            return {"unknown": counts["without_range"],
                    "outside": [{key: row[key] for key in ("name", "names", "used", "range")}
                                for row in report["lines"] if row.get("beyond")]}
        except (KeyError, ValueError, TypeError, ArithmeticError, ImportError):
            return None

    def _solve(self, base, simulate):
        from scipy.optimize import brentq, least_squares

        def evaluate(values):
            doc = copy.deepcopy(base)
            for spec, value in zip(self.study.adjust, values):
                self._input(doc, spec.variable)["value"] = float(value)
            for destination, sources, function in self.sets:
                try:
                    val = function([self._input(doc, source)["value"] for source in sources])
                except FormulaError as exc:
                    raise StudyError(str(exc)) from exc
                if not math.isfinite(val):
                    raise StudyError("Set produced a non-finite value")
                self._input(doc, destination)["value"] = val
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

    def _optimize(self, simulate):
        """Best inputs within their bounds; leaves them in `self.base`.

        One input: a coarse scan, then Brent's method around the best point, so that a second
        valley is not missed easily. More inputs: COBYLA (Powell, 1994), which needs no
        derivatives and treats the constraints directly, restarted once from its own result.
        A trial that cannot be solved counts as worse than any other."""
        from scipy.optimize import minimize, minimize_scalar

        spec = self.study.optimize
        assert spec is not None
        sign = 1.0 if spec.goal == "minimize" else -1.0
        low = [v.lower for v in spec.variables]
        span = [v.upper - v.lower for v in spec.variables]
        seen: dict[tuple[float, ...], tuple[float, list[float]] | None] = {}
        failures: list[str] = []

        def canonical(point):
            # Cache each physical integer setting only once, including mixed searches.
            for entry, width, u in zip(spec.variables, span, point):
                u = min(1.0, max(0.0, float(u)))
                yield round(width * u) / width if entry.integer else u

        def place(doc, point):
            for entry, a, width, u in zip(spec.variables, low, span, point):
                value = a + width * u
                self._input(doc, entry.variable)["value"] = round(value) if entry.integer else value

        incumbent = None
        observations = {}

        def trial(point):
            """(objective to minimise, slack of each constraint side: ≥ 0 is allowed) or None."""
            nonlocal incumbent
            key = tuple(canonical(point))
            if key not in seen:
                doc = copy.deepcopy(self.base)
                place(doc, key)
                try:
                    result = self._solve(doc, simulate)
                    if not result.converged:
                        raise StudyError("the flowsheet did not converge")
                    slack = []
                    observations[key] = []
                    for c in spec.constraints:
                        value = self._output(result, c.observe)["value"]
                        observations[key].append(value)
                        size = max(abs(c.lower or 0.0), abs(c.upper or 0.0)) or 1.0
                        slack += [(value - c.lower) / size] if c.lower is not None else []
                        slack += [(c.upper - value) / size] if c.upper is not None else []
                    seen[key] = (sign * self._output(result, spec.objective)["value"], slack)
                    if hasattr(self, "progress") and all(s >= -1e-6 for s in slack):
                        score = seen[key][0]
                        if incumbent is None or score < incumbent:
                            incumbent = score
                            self.progress["best"] = [dict(self._input(doc, v.variable)) for v in spec.variables]
                            self.progress["best"].append(dict(self._output(result, spec.objective)))
                except StudyError as exc:
                    failures.append(str(exc))
                    seen[key] = None
            return seen[key]

        def allowed(point):
            result = trial(point)
            return result is not None and all(s >= -1e-6 for s in result[1])

        n = len(low)
        start = [min(1.0, max(0.0, (self._input(self.base, v.variable)["value"] - a) / width))
                 for v, a, width in zip(spec.variables, low, span)]
        scan = [[k / 10] for k in range(11)] if n == 1 else [
            start, [0.5] * n, *([0.5 + (d if j == i else 0.0) for j in range(n)] for i in range(n) for d in (-0.35, 0.35))]
        # A small discrete domain can be checked completely, even with invalid feed stages.
        exhaustive = all(v.integer for v in spec.variables) and math.prod(w + 1 for w in span) <= 256
        if exhaustive:
            scan = list(product(*([k / w for k in range(int(w) + 1)] for w in span)))
        # The first search remains the normal Study scan. Additional starts
        # share its cache, objective scale and dimensionless constraint slacks.
        rng = Random(self.seed)
        extra = [] if exhaustive else [[rng.random() for _ in low] for _ in range(self.starts - 1)]
        solved = [trial(p) for p in scan if trial(p) is not None]
        if not solved and extra:
            scan.extend(extra)
            solved = [trial(p) for p in extra if trial(p) is not None]
        if not solved:
            raise StudyError(f"no trial of the optimiser could be solved ({failures[0]})", reason="no_solved_trial")
        values = [r[0] for r in solved]
        scale = max(max(values) - min(values), 1e-6 * max(map(abs, values)), 1e-12)
        worst = max(values)

        def merit(point):
            result = trial(point)
            if result is None:
                return worst / scale + 1e3
            return result[0] / scale + 1e3 * sum(max(0.0, -s) for s in result[1])

        best = min(scan, key=merit)
        if not exhaustive and n == 1:
            a, b = max(0.0, best[0] - 0.1), min(1.0, best[0] + 0.1)
            best = min([best, [a], [b], [float(minimize_scalar(lambda u: merit([u]), bounds=(a, b), method="bounded",
                                                               options={"xatol": 1e-6, "maxiter": 60}).x)]], key=merit)
            for point in extra:
                trial(point)
                left, right = max(0.0, point[0] - 0.1), min(1.0, point[0] + 0.1)
                minimize_scalar(lambda u: merit([u]), bounds=(left, right), method="bounded",
                                options={"xatol": 1e-6, "maxiter": 60})
        elif not exhaustive:
            sides = sum((c.lower is not None) + (c.upper is not None) for c in spec.constraints)

            def side(k):
                def slack(point):
                    result = trial(point)
                    return -1.0 if result is None else result[1][k]
                return slack

            limits = [{"type": "ineq", "fun": side(k)} for k in range(sides)]
            limits += [{"type": "ineq", "fun": lambda u, i=i: u[i]} for i in range(n)]
            limits += [{"type": "ineq", "fun": lambda u, i=i: 1 - u[i]} for i in range(n)]

            def objective(point):
                result = trial(point)
                return worst / scale + 1e3 if result is None else result[0] / scale

            before = merit(best)
            for radius in (0.15, 0.03):
                before = merit(best)
                minimize(objective, best, method="COBYLA", constraints=limits, options={"rhobeg": radius, "maxiter": 150, "tol": 1e-6})
                best = min((list(p) for p in seen), key=merit)
            if before - merit(best) > 1e-6:
                # Still on its way, as in a long curved valley: a method that uses slopes goes on from here (T520).
                # The step is wide against the tolerance of a converged flowsheet.
                minimize(objective, best, method="SLSQP", bounds=[(0.0, 1.0)] * n, constraints=limits[:sides],
                         options={"eps": 1e-4, "maxiter": 60, "ftol": 1e-10})
                best = min((list(p) for p in seen), key=merit)
            for point in extra:
                minimize(objective, point, method="COBYLA", constraints=limits,
                         options={"rhobeg": 0.15, "maxiter": 150, "tol": 1e-6})
        feasible = [p for p in seen if allowed(p)]
        if not feasible:
            best = min((p for p in seen if seen[p] is not None), key=merit)
            closest = trial(best)
            missed = "" if closest is None else self._missed(spec.constraints, closest[1])
            message = ("no point within the bounds meets the constraints" if exhaustive and not failures
                       else "among solved trials, no point within the bounds meets the constraints")
            conflicts = []
            for constraint, actual in zip(spec.constraints, observations[best], strict=True):
                scale = max(abs(constraint.lower or 0.0), abs(constraint.upper or 0.0)) or 1.0
                for side, limit, sign in (("lower", constraint.lower, 1), ("upper", constraint.upper, -1)):
                    if limit is not None and sign * (actual - limit) / scale < -1e-6:
                        conflicts.append({"observe": constraint.observe.model_dump(), "side": side,
                                          "limit": limit, "actual": actual})
            raise StudyError(message + missed, reason="infeasible" if exhaustive and not failures else "no_feasible_trial",
                             conflicts=conflicts)
        best = min(feasible, key=lambda p: seen[p][0])
        if getattr(self, "compare_designs", False):
            self.candidates = []
            settings = set()
            for point in sorted(feasible, key=lambda p: seen[p][0]):
                candidate = copy.deepcopy(self.base)
                place(candidate, point)
                key = tuple(self._input(candidate, v.variable)["value"] for v in spec.variables)
                if key in settings:
                    continue
                settings.add(key)
                self.candidates.append((candidate, sign * seen[point][0], observations[point]))
                if len(settings) == 3:
                    break
        self.base = copy.deepcopy(self.base)  # it shares its parts with the caller's document
        self._selected_constraints = observations[best]
        place(self.base, best)
        value, slack = trial(best)
        return {
            "goal": spec.goal, "evaluations": len(seen), "failed": len(failures),
            "variables": [{"input": v.variable.model_dump(), "value": dict(self._input(self.base, v.variable)),
                           "at_bound": "lower" if u < 1e-4 else "upper" if u > 1 - 1e-4 else None}
                          for v, u in zip(spec.variables, best)],
            "objective": {"output": spec.objective.model_dump(), "value": sign * value},
            "active_constraints": sum(s < 1e-4 for s in slack),
        }

    @staticmethod
    def _missed(constraints, slack):
        """Which limits the closest point still breaks, and by how much: where to give way."""
        parts, rest = [], iter(slack)
        for c in constraints:
            size = max(abs(c.lower or 0.0), abs(c.upper or 0.0)) or 1.0
            for limit, word in ((c.lower, "above"), (c.upper, "below")):
                if limit is not None and (short := next(rest)) < -1e-6:
                    name = c.observe.id if c.observe.kind == "formula" else f"{c.observe.id} {c.observe.field}"
                    parts.append(f"{name} must be {word} {limit:g} and misses it by {-short * size:.3g}")
        return "; at the closest point " + ", ".join(parts) if parts else ""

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
