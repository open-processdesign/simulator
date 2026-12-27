"""Small exhaustive Study grids with common Latin hypercube draws (T1506)."""

import math
from copy import deepcopy
from statistics import fmean

from ..models import Study
from ..uncertainty import Request, latin_hypercube
from .study import StudyError, StudyRunner


class SampleGrid:
    """One fresh simulation per step. Keep observations, never cached flowsheets."""

    def __init__(self, document, request):
        study = Study.model_validate({**(document.get("study") or {}), "optimize": request["optimize"],
                                     "sensitivity": None})
        self.runner = StudyRunner(document, study)
        self.spec = study.optimize
        if study.adjust or len(self.spec.variables) != 1:
            raise StudyError("A sampled grid requires one design input and no Adjust")
        design = self.spec.variables[0]
        self.variable = design.variable
        ask = Request(inputs=request["inputs"], outputs=[self.spec.objective],
                      samples=request["samples"], seed=request["seed"])
        self.inputs = ask.inputs
        used = {destination.key() for destination, _, _ in self.runner.sets} | {self.variable.key()}
        for entry in self.inputs:
            self.runner._input(self.runner.base, entry.variable)
            if entry.variable.key() in used:
                raise StudyError("Sampled inputs must be independent")
            used.add(entry.variable.key())
        self.width = ask.samples + 1
        size = request["points"]
        if type(size) is not int or size < 2 or size * self.width > 256:
            raise StudyError("Select at least two points and at most 256 total simulations")
        self.grid = [design.lower + (design.upper - design.lower) * i / (size - 1) for i in range(size)]
        self.grid[-1] = design.upper
        if design.integer:
            self.grid = [round(x) for x in self.grid]
        if len(set(self.grid)) != size:
            raise StudyError("Grid contains duplicate settings")
        self.draws = [[entry.quantile(u) for entry, u in zip(self.inputs, row)]
                      for row in latin_hypercube(ask.samples, len(self.inputs), ask.seed)]
        self.count = 0
        self.rows = []
        self.values = []
        self.output_unit = None

    def advance(self, simulate):
        i, j = divmod(self.count, self.width)
        doc = deepcopy(self.runner.base)
        setting = self.runner._input(doc, self.variable)
        setting["value"] = self.grid[i]
        if j:
            for entry, value in zip(self.inputs, self.draws[j - 1]):
                self.runner._input(doc, entry.variable)["value"] = value
        solved = self.runner._solve(doc, simulate)
        self.count += 1
        if not solved.converged:
            raise StudyError("Unsolved sample", reason="no_solved_trial")
        output = self.runner._output(solved, self.spec.objective)
        if not math.isfinite(output["value"]) or self.output_unit not in (None, output["unit"]):
            raise StudyError("Inconsistent objective")
        self.output_unit = output["unit"]
        feasible = True
        for c in self.spec.constraints:
            observed = self.runner._output(solved, c.observe)["value"]
            if not math.isfinite(observed):
                raise StudyError("Invalid constraint result")
            feasible &= ((c.lower is None or observed >= c.lower) and (c.upper is None or observed <= c.upper))
        self.values.append(output["value"] if feasible else None)
        if len(self.values) == self.width:
            nominal, *samples = self.values
            self.rows.append({"setting": dict(setting), "nominal": nominal,
                              "mean": None if None in samples else fmean(samples)})
            self.values = []

        def best(field):
            eligible = [r for r in self.rows if r[field] is not None]
            if not eligible:
                return None
            choose = min if self.spec.goal == "minimize" else max
            return choose(eligible, key=lambda r: r[field])

        return {"ok": True, "issues": [], "paused": self.count < len(self.grid) * self.width,
                "solves": self.count, "sample_grid": {"unit": self.output_unit, "rows": self.rows.copy(),
                                                      "nominal": best("nominal"), "robust": best("mean")}}
