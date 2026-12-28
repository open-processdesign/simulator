"""One new simulation per worker call. Replay deterministic control flow only."""

import json

from ..models import Study
from .study import StudyError, StudyRunner


class Pause(BaseException):
    """Cross trial failure handlers without converting a pause into a failed trial."""


class Steps:
    def __init__(self, engine):
        self.engine = engine
        self.validate = engine.validate
        self.history = []
        self.preview = {}
        self.sample_grid = None

    @property
    def count(self):
        return self.sample_grid.count if self.sample_grid is not None else len(self.history)

    def simulate(self, doc):
        key = json.dumps(doc, sort_keys=True, allow_nan=False)
        index = self.cursor
        if index == len(self.history):
            if index >= self.limit:
                raise Pause
            try:
                result = self.engine.simulate(doc)
            except Exception as error:
                result = error
            self.history.append((key, result))
        original, result = self.history[index]
        if key != original:
            raise ValueError("Study replay diverged")
        self.cursor += 1
        if isinstance(result, Exception):
            raise result
        return result

    def advance(self, doc, mode, request):
        from .. import pareto, uncertainty
        from ..runtime import _issue_dict

        self.cursor = 0
        self.limit = len(self.history) + 1
        try:
            if mode == "sample_grid":
                from .study_samples import SampleGrid

                if self.sample_grid is None:
                    self.sample_grid = SampleGrid(doc, request)
                return self.sample_grid.advance(self.engine.simulate)
            if mode == "pareto":
                result = pareto._optimise(doc, pareto._Request.model_validate(request), self.simulate, self.preview)
            elif mode == "uncertainty":
                result = uncertainty.uncertainty(doc, request, self)
                result["issues"] = [_issue_dict(i) for i in result["issues"]]
            elif mode == "optimize":
                request = dict(request)
                starts = request.pop("starts", 1)
                seed = request.pop("seed", 0)
                compare = request.pop("compare_designs", False)
                study = Study.model_validate({**(doc.get("study") or {}), "optimize": request, "sensitivity": None})
                runner = StudyRunner(doc, study, starts=starts, seed=seed)
                runner.progress = self.preview
                runner.compare_designs = compare is True and not doc.get("assignment")
                solved, details = runner.run(self.simulate)
                result = {"ok": solved.converged, "issues": [_issue_dict(i) for i in solved.issues], **details}
                if solved.converged:
                    result.update(self.preview)
                    if runner.compare_designs:
                        from .study_designs import verified_designs
                        result["designs"] = verified_designs(runner, solved, self.simulate)
                else:
                    result["reason"] = "no_solved_trial"
            else:
                raise ValueError("Unknown study")
        except StudyError as error:
            if mode == "sample_grid":
                self.cursor = self.count
            result = {"ok": False, "issues": [], "reason": error.reason, "detail": str(error), "conflicts": error.conflicts}
        except Pause:
            return {"ok": True, "issues": [], "paused": True, "solves": self.cursor, **self.preview}
        return {**result, "paused": False, "solves": self.cursor}
