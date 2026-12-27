"""Input checks and the answer shape of the calculators in this package."""

from __future__ import annotations

import math
from typing import Any, Iterable

from ..adapter import Issue, Severity, Target


class Problem(ValueError):
    """Input a calculator cannot use; `code` is an issue code of the app."""

    def __init__(self, code: str, **params: Any) -> None:
        super().__init__(code)
        self.code, self.params = code, params
        self.trace: Any = None  # calculation steps up to the failure, as in `results.traces` (T1408)


def issue(severity: Severity, code: str, unit: str | None = None, **params: Any) -> Issue:
    return Issue(severity, code, f"issues.{code}", Target("unit", unit) if unit else None, params)


def warning(code: str, unit: str | None = None, **params: Any) -> Issue:
    return issue(Severity.WARNING, code, unit, **{"target": unit or "", **params})


def note(code: str, unit: str | None = None, **params: Any) -> Issue:
    return issue(Severity.INFO, code, unit, **{"target": unit or "", **params})


def q(value: float, unit: str) -> dict[str, Any]:
    return {"value": float(value), "unit": unit}


def number(request: dict[str, Any], name: str, default: float | None = None, low: float = 0.0, high: float = math.inf,
           closed: bool = False, whole: bool = False) -> float:
    """A finite number in (low, high], or in [low, high] with `closed`; required without a default."""
    value = request.get(name)
    if value is None:
        if default is None:
            raise Problem("missing_spec", spec=name)
        return default
    if (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value > high
            or value < low or (value == low and not closed) or (whole and value != int(value))):
        raise Problem("out_of_range", spec=name, min=low if math.isfinite(low) else None, max=high if math.isfinite(high) else None)
    return int(value) if whole else float(value)


def optional(request: dict[str, Any], name: str, **limits: Any) -> float | None:
    return None if request.get(name) is None else number(request, name, **limits)


def choice(request: dict[str, Any], name: str, options: Iterable[str], default: str | None = None) -> str:
    value = request.get(name, default)
    if value is None:
        raise Problem("missing_spec", spec=name)
    if value not in tuple(options):
        raise Problem("invalid_option", option=name)
    return value


def known(request: dict[str, Any], names: Iterable[str]) -> None:
    extra = sorted(map(str, set(request) - set(names)))
    if extra:
        raise Problem("invalid_option", option=extra[0])


def answer(values: dict[str, dict[str, Any]], issues: Iterable[Issue] = (), columns: dict[str, dict[str, Any]] | None = None,
           tables: dict[str, dict[str, Any]] | None = None, **more: Any) -> dict[str, Any]:
    """`columns`: {name: {"unit", "values"}} of equal length; `tables`: {name: {"columns": [{"key", "unit"}], "rows"}}."""
    return {"ok": True, "values": values, "issues": list(issues), **({"columns": columns} if columns else {}),
            **({"tables": tables} if tables else {}), **more}
