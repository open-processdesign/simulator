"""Freeze the selected settings, preserving Set, Adjust and formula definitions."""

import math

from .study import StudyError


def verified_designs(runner, first, simulate):
    spec = runner.study.optimize
    keep = runner.study.model_dump(exclude={"optimize", "sensitivity"}, exclude_none=True, exclude_defaults=True)
    designs = []
    for rank, (document, score, observations) in enumerate(runner.candidates, 1):
        try:
            # Study.run has already done a fresh solve of the best setting.
            solved = first if rank == 1 else runner._solve(document, simulate)
            if not solved.converged:
                continue
            objective = runner._output(solved, spec.objective)
            if not math.isfinite(score) or objective["value"] != score:
                continue
            limits = []
            for constraint, expected in zip(spec.constraints, observations, strict=True):
                actual = runner._output(solved, constraint.observe)
                if actual["value"] != expected or not math.isfinite(expected):
                    raise StudyError("constraint not reproduced")
                limits.append({**constraint.model_dump(), "actual": actual})
            values = [{"input": v.variable.model_dump(), "value": runner._input(document, v.variable)}
                      for v in spec.variables]
            project = {**document, "name": f"{document['name']} · {rank}"}
            if keep:
                project["study"] = keep
            designs.append({"document": project, "objective": objective, "output": spec.objective.model_dump(),
                            "settings": values, "constraints": limits})
        except StudyError:
            continue
    return designs
