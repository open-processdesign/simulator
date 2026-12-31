"""Validation Center: solve a benchmark case and compare it with its published values (T315).

A case is a data file in `validation/` (the format is described in `validation/README.md`). Its
reference values are written as printed in the source, in the source's units; the engine's
answer is converted to them, so that a row can be checked against the publication directly.

    {"kind": "bubble", "components": [...], "models": ["PR", ...], "fixed": {"temperature" | "pressure": quantity},
     "points": [{"x": {id: fraction}, "temperature" | "pressure": number, "y": {id: fraction}}],
     "units": {"temperature" | "pressure": unit}, "tolerances": {"temperature" | "pressure": number, "y": number}}
        A point with "liquids": 2 is a mixture of two liquids that boil together, at a given pressure.
    {"kind": "flowsheet", "example": file name | "document": {...}, "package": optional, "checks": [...]}
    {"kind": "calculation", "calculation": name in runtime, "document": optional, "request": {...}, "checks": [...]}
     `calculation` can also be a calculator of `opd_engine.calc`,
     or, for the same calculation at several conditions, "runs": [{"request", "checks", "document": optional}] in place of both

A check is {"label": {"en", "tr"}, "path": "streams.S9.molar_flow", "times" and "per": optional paths of
a factor and a divisor, "reference", "unit", "tolerance", "relative": optional, "gap": optional {"en", "tr"}}.
A tolerance is a difference in the unit of the reference for temperatures, a difference for fractions (unit "1") unless
`relative` is set, and relative for everything else.

A `gap` explains a deviation that is known and larger than the tolerance. It is reported, never
hidden; when the engine gets better and the row passes, the status says so and the note must go.
"""

from __future__ import annotations

import json
import math
from typing import Any

# Factor and offset to SI. Relative and absolute comparison do not need more than this.
_UNITS: dict[str, tuple[float, float]] = {
    "1": (1.0, 0.0), "K": (1.0, 0.0), "degC": (1.0, 273.15), "Pa": (1.0, 0.0), "kPa": (1e3, 0.0), "bar": (1e5, 0.0),
    "degF": (1 / 1.8, 459.67 / 1.8), "lbmol/h": (453.59237 / 3600, 0.0), "mol/s": (1.0, 0.0), "kmol/h": (1 / 3.6, 0.0), "kg/s": (1.0, 0.0), "kg/h": (1 / 3600, 0.0), "kg": (1.0, 0.0),
    "W": (1.0, 0.0), "kW": (1e3, 0.0), "MJ/h": (1e6 / 3600, 0.0), "hp": (745.69987, 0.0), "m": (1.0, 0.0),
    "MMBtu/h": (1055.05585262e6 / 3600, 0.0), "m2": (1.0, 0.0), "s": (1.0, 0.0),
    "kg/(m2*h)": (1 / 3600, 0.0), "m3/kg": (1.0, 0.0), "kg/m3": (1.0, 0.0), "m/s": (1.0, 0.0),
    "cm2/s": (1e-4, 0.0), "mm": (1e-3, 0.0), "t/h": (1 / 3.6, 0.0), "ppm": (1e-6, 0.0), "USD": (1.0, 0.0),
    "kJ/kmol": (1.0, 0.0),
    "kJ/kg": (1e3, 0.0), "kJ/(kg*K)": (1e3, 0.0), "cm2": (1e-4, 0.0), "mol/kg": (1.0, 0.0), "m3/h": (1 / 3600, 0.0), "atm": (101325.0, 0.0), "%": (0.01, 0.0),
    "psia": (6894.757293168, 0.0), "lb/h": (0.45359237 / 3600, 0.0), "kJ/h": (1e3 / 3600, 0.0),
}
_ABSOLUTE = {"1", "K", "degC", "degF"}
_CALCULATIONS = {  # does it take a document?
    "evaporator": False, "separation": True, "solids": True, "electrolytes": False, "gerg2008": False, "piping": True,
    "diffusion": True, "solid_liquid": True, "cooling_tower": False, "water_targets": False, "pressure_vessel": False,
    "costing": True, "packed_bed": False, "fluidised_bed": False,
}


class CaseError(ValueError):
    """The case cannot be solved or is not written correctly."""


def _to_unit(si: float, unit: str) -> float:
    factor, offset = _UNITS[unit]
    return (si - offset) / factor


def _row(label: dict[str, str], model: str | None, reference: float, si: float | None, unit: str, tolerance: float,
         gap: dict[str, str] | None = None, quantity: str | None = None, relative: bool = False) -> dict[str, Any]:
    absolute = unit in _ABSOLUTE and not relative
    value = None if si is None or not math.isfinite(si) else _to_unit(si, unit)
    deviation = None if value is None else value - reference if absolute else (value - reference) / abs(reference)
    # The last digits of a difference are rounding; they must not decide.
    inside = deviation is not None and abs(deviation) <= tolerance * (1 + 1e-9)
    status = ("closed" if gap else "pass") if inside else "gap" if gap and value is not None else "fail"
    return {"label": label, "model": model, "quantity": quantity, "reference": reference, "value": value, "unit": unit,
            "deviation": deviation, "absolute": absolute, "tolerance": tolerance, "status": status, "gap": gap}


def _look_up(tree: Any, path: str) -> float:
    for part in path.split("."):
        try:
            tree = tree[int(part)] if isinstance(tree, list) else tree[part]
        except (KeyError, IndexError, TypeError, ValueError):
            raise CaseError(f"no result {path!r}") from None
    value = tree.get("value") if isinstance(tree, dict) else tree
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CaseError(f"{path!r} is not a number")
    return float(value)


def _check_rows(case: dict[str, Any], results: Any, model: str | None) -> list[dict[str, Any]]:
    rows = []
    for c in case["checks"]:
        si = _look_up(results, c["path"]) * (_look_up(results, c["times"]) if "times" in c else 1.0)
        si /= _look_up(results, c["per"]) if "per" in c else 1.0
        rows.append(_row(c["label"], model, c["reference"], si, c["unit"], c["tolerance"], c.get("gap"),
                         relative=c.get("relative", False)) | {"path": c["path"]})
    return rows


def _errors(issues: list[dict[str, Any]]) -> str:
    return "; ".join(f"{i['code']} {i['params']}" for i in issues if i["severity"] == "error") or "no result"


def _flowsheet(case: dict[str, Any], doc: dict[str, Any]) -> list[dict[str, Any]]:
    from .runtime import simulate

    doc = {**doc, "thermo": {**doc["thermo"], "package": case.get("package", doc["thermo"]["package"])}}
    answer = simulate(doc)
    if not answer["converged"]:
        raise CaseError(_errors(answer["issues"]))
    return _check_rows(case, answer["document"]["results"], doc["thermo"]["package"])


def _calculation(case: dict[str, Any], doc: dict[str, Any]) -> list[dict[str, Any]]:
    from . import runtime
    from .calc import TOOLS

    name = case["calculation"]
    if name not in _CALCULATIONS and name not in TOOLS:
        raise CaseError(f"unknown calculation {name!r}")
    rows = []
    for run in case.get("runs") or [case]:
        if name in TOOLS:
            answer = json.loads(runtime.tool_json(name, json.dumps(run.get("document") or doc or None), json.dumps(run["request"])))
            if not answer["ok"]:
                raise CaseError(_errors(answer["issues"]))
            rows += _check_rows(run, answer, None)
            continue
        arguments = (run.get("document") or doc, run["request"]) if _CALCULATIONS[name] else (run["request"],)
        answer = json.loads(getattr(runtime, f"{name}_json")(*map(json.dumps, arguments)))  # as the app calls it
        if not answer["ok"]:
            raise CaseError(_errors(answer["issues"]))
        rows += _check_rows(run, answer, None)
    return rows


def _boil_two_liquids(thermo: Any, z: list[float], P: float) -> Any:
    """Bubble point of a liquid that is split in two. Both liquids boil at the same temperature and give the same vapour, so the one
    with the lower density is not needed: split, boil the other alone, and split again at that temperature. Activity models give the
    same split at every pressure, so it is made at 10 P, where nothing boils."""
    state, T = None, thermo.flash_raw(z, P=P, VF=0.0).T
    for _ in range(20):
        liquids = thermo.multiphase_flash(z, T, 10 * P).liquids
        if len(liquids) != 2:
            raise CaseError("one liquid")
        state = thermo.flash_raw(list(max(liquids, key=lambda phase: phase.rho_mass()).zs), P=P, VF=0.0)
        if abs(state.T - T) < 1e-4:
            break
        T = state.T
    return state


def _bubble(case: dict[str, Any], _doc: dict[str, Any]) -> list[dict[str, Any]]:
    """Bubble points of the measured liquids: temperature at given pressure, or the reverse."""
    from .adapters.reference import _Thermo
    from .models import load

    ids = [c["id"] for c in case["components"]]
    names = {c["id"]: c["name"] for c in case["components"]}
    (given, fixed), = case["fixed"].items()
    solved = "pressure" if given == "temperature" else "temperature"
    symbol = {"temperature": "T", "pressure": "P"}
    unit, limits = case["units"][solved], case["tolerances"]
    factor, offset = _UNITS[fixed["unit"]]
    rows = []
    for model in case["models"]:
        gaps = {g["quantity"]: g["note"] for g in case.get("gaps", []) if g["model"] == model}
        thermo = _Thermo(load({"format": "opd-flowsheet", "version": "0.1", "name": case["id"], "components": case["components"],
                               "thermo": {"package": model}, "units": [], "streams": []}))
        for point in case["points"]:
            x = [point["x"][i] for i in ids]
            where = f"x({names[ids[0]]}) = {x[0]:g}"
            try:
                at = fixed["value"] * factor + offset
                state = _boil_two_liquids(thermo, x, at) if point.get("liquids") == 2 else \
                    thermo.flash_raw(x, **{symbol[given]: at, "VF": 0.0})
                answer, vapour = float(getattr(state, symbol[solved])), dict(zip(ids, state.gas.zs))
            except Exception:  # `thermo` raises many types; a point without an answer is a failed row
                answer, vapour = None, {}
            rows.append((solved, _row({"en": where, "tr": where}, model, point[solved], answer, unit, limits[solved],
                                      quantity=solved)))
            for i, reference in point["y"].items():
                rows.append(("y", _row({"en": where, "tr": where}, model, reference, vapour.get(i), "1", limits["y"],
                                       quantity="y")))
        # A gap belongs to a whole series, because its points share the cause.
        for name, note in gaps.items():
            series = [r for q, r in rows if q == name and r["model"] == model]
            outside = [r for r in series if r["status"] == "fail" and r["value"] is not None]
            for r in outside or series:
                r.update(status="gap" if outside else "closed", gap=note)
    return [r for _, r in rows]


def _summary(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Mean and largest deviation of every series of points."""
    series: dict[tuple[Any, Any], list[dict[str, Any]]] = {}
    for r in rows:
        if r["quantity"] and r["deviation"] is not None:
            series.setdefault((r["model"], r["quantity"]), []).append(r)
    return [{"model": model, "quantity": quantity, "unit": rs[0]["unit"], "absolute": rs[0]["absolute"], "points": len(rs),
             "mean": sum(abs(r["deviation"]) for r in rs) / len(rs), "largest": max(abs(r["deviation"]) for r in rs)}
            for (model, quantity), rs in series.items()]


def benchmark(doc: dict[str, Any] | None, case: dict[str, Any]) -> dict[str, Any]:
    """Rows of one case and its status, the worst of its rows: `fail`, `closed` (a known gap that
    is gone), `gap` or `pass`. `doc` is the example that the case names, if it names one."""
    solve = {"bubble": _bubble, "flowsheet": _flowsheet, "calculation": _calculation}
    try:
        if case.get("kind") not in solve:
            raise CaseError(f"unknown kind {case.get('kind')!r}")
        rows = solve[case["kind"]](case, case.get("document") or doc or {})
    except CaseError as exc:
        return {"ok": False, "id": case.get("id"), "status": "fail", "rows": [], "summary": [], "error": str(exc), "issues": []}
    found = {r["status"] for r in rows}
    status = next(s for s in ("fail", "closed", "gap", "pass") if s in found)
    return {"ok": True, "id": case["id"], "status": status, "rows": rows, "summary": _summary(rows), "error": None, "issues": []}
