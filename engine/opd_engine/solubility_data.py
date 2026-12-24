"""Solubility of naphthalene in four liquids: IUPAC-NIST Solubility Database, volume 59 (T311, T1032).

Hexane, cyclohexane and benzene: the evaluators' regression ln x = a/T + b, used only between 298 and 313 K,
where all of them rest on several measurements. Ethanol: the measured points of Sunier (1930) up to 320.2 K.
No polymorph or pressure correction and no solvent mixtures.
"""

from __future__ import annotations

from math import exp, isfinite
from typing import Any

from .adapter import Severity
from .diagrams import _issue

SOLUTE = {"cas": "91-20-3", "name": "naphthalene"}
_BASE = "https://srdata.nist.gov/solubility/sol_detail.aspx?sysID=59_"
_FIT_RANGE = (298.0, 313.0)
# Solvent: name, page of the evaluation, a in K, b.
_FITS = {"110-54-3": ("hexane", 92, -3849.6, 10.789), "110-82-7": ("cyclohexane", 104, -3916.1, 11.2291),
         "71-43-2": ("benzene", 119, -2301.9, 6.5066)}
_ETHANOL = ((288.9, .0292), (299., .0422), (308.4, .0595), (316.3, .0829), (320.2, .1))


def _record(cas: str, name: str, page: int, kind: str, limits: tuple[float, float], points: list) -> dict[str, Any]:
    return {
        "solute": SOLUTE, "solvent": {"cas": cas, "name": name}, "kind": kind, "temperature_range": list(limits),
        "points": [{"temperature": t, "mole_fraction": x} for t, x in points],
        "source": {"publisher": "IUPAC-NIST Solubility Database", "year": 1994 if kind == "regression" else 1930,
                   "url": f"{_BASE}{page}", "location": f"Volume 59, system {page}",
                   "attribution": "W. E. Acree, Jr." if kind == "regression" else "A. A. Sunier, J. Phys. Chem. 34, 2582",
                   "licence": "Numerical facts only; no open licence is stated"},
    }


def solubility_data(request: dict[str, Any]) -> dict[str, Any]:
    """Saturated mole fractions of the solute, by `solvent` (CAS) and `temperature` (K).

    At a temperature a regression gives one value; measured points are not interpolated, so ethanol
    is left out unless it was measured there. Nothing outside the range of the source.
    """
    def refused(code: str, **params: Any) -> dict[str, Any]:
        return {"ok": False, "records": [], "issues": [_dict(_issue(Severity.ERROR, code, target="solubility_data", **params))]}

    if not isinstance(request, dict) or set(request) - {"solute", "solvent", "temperature"}:
        return refused("invalid_option", option="request")
    t = request.get("temperature")
    if t is not None and (isinstance(t, bool) or not isinstance(t, (int, float)) or not isfinite(t) or t <= 0):
        return refused("out_of_range", spec="temperature", min=0, max=None)
    solvents = [*_FITS, "64-17-5"]
    if request.get("solute", SOLUTE["cas"]) != SOLUTE["cas"] or request.get("solvent", solvents[0]) not in solvents:
        return refused("invalid_option", option="solute" if request.get("solute", SOLUTE["cas"]) != SOLUTE["cas"] else "solvent")

    records = []
    for cas in [request["solvent"]] if "solvent" in request else solvents:
        if cas in _FITS:
            name, page, a, b = _FITS[cas]
            low, high = _FIT_RANGE
            temperatures = [low, 303.0, 308.0, high] if t is None else [t] if low <= t <= high else []
            points, kind, limits = [(x, exp(b + a / x)) for x in temperatures], "regression", _FIT_RANGE
        else:
            name, page, kind, limits = "ethanol", 199, "measured", (_ETHANOL[0][0], _ETHANOL[-1][0])
            points = [(x, y) for x, y in _ETHANOL if t is None or x == t]
        if points:
            records.append(_record(cas, name, page, kind, limits, points))
    issues = [] if records else [_dict(_issue(Severity.WARNING, "out_of_range", target="solubility_data",
                                              spec="temperature (K)", min=_FIT_RANGE[0], max=_FIT_RANGE[1]))]
    return {"ok": True, "records": records, "issues": issues}


def _dict(issue: Any) -> dict[str, Any]:
    from dataclasses import asdict

    return asdict(issue)
