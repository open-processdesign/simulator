"""Particle size distributions of the solids in a stream (T433, D503).

A solid holds `psd`: [{size, passing}], the mass share finer than each size; the last one is 1. Between two sizes lies a class. Classes
are kept through every unit, so the mass of each is conserved. A property that depends on the size is taken at the
geometric mean of the class limits, for the finest class at half its upper limit; a single class has the size itself.
"""

from __future__ import annotations

import math
from typing import Any, Callable, Iterable

from ..calc.core import Problem

LN2 = math.log(2)


def classes(solid: dict[str, Any], name: str = "") -> list[tuple[float, float, float]]:
    """(upper size, representative size, mass fraction) of every class."""
    psd = solid.get("psd")
    if not psd:
        raise Problem("solids_psd", solid=name)
    if len(psd) == 1:
        return [(psd[0]["size"], psd[0]["size"], 1.0)]
    out, low, below = [], None, 0.0
    for p in psd:
        size = p["size"]
        out.append((size, size / 2 if low is None else math.sqrt(low * size), p["passing"] - below))
        low, below = size, p["passing"]
    return out


def with_classes(solid: dict[str, Any], sizes: Iterable[float], masses: Iterable[float]) -> dict[str, Any]:
    """The same solid with these masses [kg/s] in classes that end at `sizes`; classes above the coarsest filled one are dropped."""
    rows = [[s, max(m, 0.0)] for s, m in zip(sizes, masses)]
    total = math.fsum(m for _, m in rows)
    if total <= 0:
        return {}
    while rows[-1][1] == 0:
        rows.pop()
    psd, sum_ = [], 0.0
    for size, m in rows:
        sum_ += m
        psd.append({"size": size, "passing": min(sum_ / total, 1.0)})
    psd[-1]["passing"] = 1.0
    return {**solid, "mass_flow": total, "psd": psd}


def split(part: dict[str, dict[str, Any]], recovery: Callable[[float, dict[str, Any]], float], need_sizes: bool = True) -> tuple[dict, dict]:
    """Two parts: what `recovery(size, solid)` sends to the first and the rest."""
    first, second = {}, {}
    for name, solid in part.items():
        if not solid.get("psd") and not need_sizes:
            share = recovery(math.nan, solid)
            pair = [{**solid, "mass_flow": solid["mass_flow"] * s} for s in (share, 1 - share)]
        else:
            rows = classes(solid, name)
            caught = [solid["mass_flow"] * f * min(max(recovery(d, solid), 0.0), 1.0) if f else 0.0 for _, d, f in rows]
            pair = [with_classes(solid, [s for s, _, _ in rows], masses) for masses in (caught, [solid["mass_flow"] * f - m for (_, _, f), m in zip(rows, caught)])]
        for target, piece in zip((first, second), pair):
            if piece and piece["mass_flow"] > 0:
                target[name] = piece
    return first, second


def passing_size(solid: dict[str, Any], share: float, name: str = "") -> float:
    """Size that `share` of the mass is finer than; linear in the logarithm of the size inside a class."""
    psd = solid.get("psd")
    if not psd:
        raise Problem("solids_psd", solid=name)
    if len(psd) == 1:
        return psd[0]["size"]
    low, below = psd[0]["size"] / 4, 0.0
    for p in psd:
        if p["passing"] >= share:
            step = p["passing"] - below
            return p["size"] if step <= 0 else low * (p["size"] / low) ** ((share - below) / step)
        low, below = p["size"], p["passing"]
    return psd[-1]["size"]


def mass(part: dict[str, dict[str, Any]]) -> float:
    return math.fsum(s["mass_flow"] for s in part.values())


def volume(part: dict[str, dict[str, Any]]) -> float:
    total = 0.0
    for name, s in part.items():
        if not s.get("density"):
            raise Problem("solids_density", solid=name)
        total += s["mass_flow"] / s["density"]
    return total


def heat_capacity_flow(part: dict[str, dict[str, Any]]) -> float:
    total = 0.0
    for name, s in part.items():
        if not s.get("specific_heat"):
            raise Problem("solids_heat", solid=name)
        total += s["mass_flow"] * s["specific_heat"]
    return total


def scaled(part: dict[str, dict[str, Any]], factor: float) -> dict[str, dict[str, Any]]:
    return {n: {**s, "mass_flow": s["mass_flow"] * factor} for n, s in part.items() if s["mass_flow"] * factor > 0}


def grid(top: float, count: int, ratio: float = math.sqrt(2)) -> list[float]:
    """Class limits from fine to coarse, each `ratio` times the one before."""
    return [top / ratio ** (count - 1 - k) for k in range(count)]


def finer(solid: dict[str, Any], size: float, name: str = "") -> float:
    """Mass share finer than any size; linear in the logarithm of the size inside a class, none below a quarter of the finest limit."""
    psd = solid.get("psd")
    if not psd:
        raise Problem("solids_psd", solid=name)
    if len(psd) == 1:
        return 1.0 if size >= psd[0]["size"] else 0.0
    low, below = psd[0]["size"] / 4, 0.0
    if size <= low:
        return 0.0
    for p in psd:
        if size <= p["size"]:
            return below + (p["passing"] - below) * math.log(size / low) / math.log(p["size"] / low)
        low, below = p["size"], p["passing"]
    return 1.0


def table(rows: Any, columns: tuple[str, ...], code: str, least: int = 1) -> list[dict[str, float]]:
    """Rows of positive numbers, in order of a first column without repeats."""
    good = isinstance(rows, list) and len(rows) >= least and all(
        isinstance(r, dict) and all(isinstance(r.get(c), (int, float)) and not isinstance(r[c], bool) and math.isfinite(r[c]) and r[c] >= 0 for c in columns) for r in rows)
    if not good:
        raise Problem(code)
    found = sorted(({c: float(r[c]) for c in columns} for r in rows), key=lambda r: r[columns[0]])
    if any(a[columns[0]] == b[columns[0]] for a, b in zip(found, found[1:])) or found[0][columns[0]] <= 0:
        raise Problem(code)
    return found


def between(rows: list[dict[str, float]], x: float, key: str, value: str) -> float:
    """Linear in the logarithm of `key`; the end values hold outside the table."""
    if x <= rows[0][key]:
        return rows[0][value]
    for a, b in zip(rows, rows[1:]):
        if x <= b[key]:
            w = math.log(x / a[key]) / math.log(b[key] / a[key])
            return a[value] + w * (b[value] - a[value])
    return rows[-1][value]
