"""The calculations that decide about an advice (T1423)."""

from __future__ import annotations

import copy
from collections.abc import Callable, Iterable, Mapping
from typing import Any


class ChangeError(ValueError):
    """The change does not fit the flowsheet, for instance because it was edited since."""


def changed(doc: Mapping[str, Any], change: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """A copy with the change and without results; the original is not touched."""
    new = copy.deepcopy({k: v for k, v in doc.items() if k != "results"})
    units = {u["id"]: u for u in new["units"]}
    for step in change:
        if step["op"] != "spec":
            raise ChangeError(f"unknown change {step['op']}")
        if step["unit"] not in units:
            raise ChangeError(f"no unit {step['unit']}")
        units[step["unit"]].setdefault("specs", {})[step["name"]] = dict(step["value"])
    return new


def solve_copy(doc: Mapping[str, Any], change: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Change a copy and solve it: the answer of `runtime.simulate`."""
    from ..runtime import simulate

    return simulate(changed(doc, change))


CHECKS: dict[str, Callable[[Mapping[str, Any], Iterable[Mapping[str, Any]]], dict[str, Any]]] = {"solve_copy": solve_copy}
