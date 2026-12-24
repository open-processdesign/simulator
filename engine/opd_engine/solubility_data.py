"""Solubility of solids in liquids (T311, T1032, T378).

Naphthalene in four liquids: IUPAC-NIST Solubility Database, volume 59. Hexane, cyclohexane and benzene: the evaluators' regression ln x = a/T + b, used only between 298 and 313 K,
where all of them rest on several measurements. Ethanol: the measured points of Sunier (1930) up to 320.2 K.

Everything else: ln x = a + b/T + c ln T fitted to measurements of the NIST ThermoML archive
(`engine/scripts/build_solubility.py`), used only between the lowest and highest measured temperature.
No polymorph or pressure correction and no solvent mixtures.
"""

from __future__ import annotations

from functools import lru_cache
from math import exp, isfinite, log
from typing import Any

from .adapter import Severity
from .data import solubility_measurements as archive
from .diagrams import _issue

_NAPHTHALENE = {"cas": "91-20-3", "name": "naphthalene"}
_BASE = "https://srdata.nist.gov/solubility/sol_detail.aspx?sysID=59_"
_FIT_RANGE = (298.0, 313.0)
# Solvent: name, page of the evaluation, a in K, b.
_FITS = {"110-54-3": ("hexane", 92, -3849.6, 10.789), "110-82-7": ("cyclohexane", 104, -3916.1, 11.2291),
         "71-43-2": ("benzene", 119, -2301.9, 6.5066)}
_ETHANOL = ((288.9, .0292), (299., .0422), (308.4, .0595), (316.3, .0829), (320.2, .1))


def _record(cas: str, name: str, page: int, kind: str, limits: tuple[float, float], points: list) -> dict[str, Any]:
    return {
        "solute": _NAPHTHALENE, "solvent": {"cas": cas, "name": name}, "kind": kind, "temperature_range": list(limits),
        "points": [{"temperature": t, "mole_fraction": x} for t, x in points],
        "source": {"publisher": "IUPAC-NIST Solubility Database", "year": 1994 if kind == "regression" else 1930,
                   "url": f"{_BASE}{page}", "location": f"Volume 59, system {page}",
                   "attribution": "W. E. Acree, Jr." if kind == "regression" else "A. A. Sunier, J. Phys. Chem. 34, 2582",
                   "licence": "Numerical facts only; no open licence is stated"},
    }


@lru_cache(maxsize=1)
def _archive() -> dict[str, dict[str, tuple[list[float], list[str]]]]:
    """Solute → solvent → a, b, c, lowest and highest T, points, deviation in %; articles. Pairs of volume 59 are left out."""
    out: dict[str, dict[str, tuple[list[float], list[str]]]] = {_NAPHTHALENE["cas"]: {}}
    dois = archive.ARTICLES.splitlines()
    for line in archive.ROWS.splitlines():
        head, numbers, articles = line.split("|")
        solute, solvent = head.split()
        if solute != _NAPHTHALENE["cas"] or solvent not in (*_FITS, "64-17-5"):
            out.setdefault(solute, {})[solvent] = [float(v) for v in numbers.split()], [dois[int(k)] for k in articles.split()]
    return out


def _fitted(solute: str, solvent: str, t: float | None) -> dict[str, Any] | None:
    (a, b, c, low, high, count, deviation), dois = _archive()[solute][solvent]
    if t is not None and not low <= t <= high:
        return None
    temperatures = [low + (high - low) * k / 3 for k in range(4)] if t is None else [t]
    more = f" and {len(dois) - 1} more" if len(dois) > 1 else ""
    return {
        "solute": {"cas": solute, "name": archive.NAMES[solute]}, "solvent": {"cas": solvent, "name": archive.NAMES[solvent]}, "kind": "fitted",
        "temperature_range": [low, high], "points": [{"temperature": x, "mole_fraction": exp(a + b / x + c * log(x))} for x in temperatures],
        "measurements": int(count), "mean_deviation": deviation / 100,
        "source": {"publisher": "NIST ThermoML", "url": f"https://doi.org/{dois[0]}", "location": f"doi {dois[0]}{more}",
                   "attribution": f"{len(dois)} article{'s' if len(dois) > 1 else ''}", "licence": "NIST open licence, doi 10.18434/mds2-2422"},
    }


def solutes() -> list[dict[str, str]]:
    names = {**archive.NAMES, _NAPHTHALENE["cas"]: _NAPHTHALENE["name"]}
    return sorted(({"cas": cas, "name": names[cas]} for cas in _archive()), key=lambda s: s["name"].lower())


def solubility_data(request: dict[str, Any]) -> dict[str, Any]:
    """Saturated mole fractions of a `solute` (CAS, else naphthalene), by `solvent` (CAS) and `temperature` (K).

    At a temperature an equation gives one value; the measured points of naphthalene in ethanol are not
    interpolated, so ethanol is left out unless it was measured there. Nothing outside the range of the source.
    `solutes` lists what there is.
    """
    def refused(code: str, **params: Any) -> dict[str, Any]:
        return {"ok": False, "records": [], "issues": [_dict(_issue(Severity.ERROR, code, target="solubility_data", **params))]}

    if not isinstance(request, dict) or set(request) - {"solute", "solvent", "temperature"}:
        return refused("invalid_option", option="request")
    t = request.get("temperature")
    if t is not None and (isinstance(t, bool) or not isinstance(t, (int, float)) or not isfinite(t) or t <= 0):
        return refused("out_of_range", spec="temperature", min=0, max=None)
    solute = request.get("solute", _NAPHTHALENE["cas"])
    if not isinstance(solute, str) or solute not in _archive():
        return refused("invalid_option", option="solute")
    evaluated = [*_FITS, "64-17-5"] if solute == _NAPHTHALENE["cas"] else []
    solvents = [*evaluated, *_archive()[solute]]
    if request.get("solvent", solvents[0]) not in solvents:
        return refused("invalid_option", option="solvent")

    records, ranges = [], []
    for cas in [request["solvent"]] if "solvent" in request else solvents:
        if cas not in evaluated:
            ranges.append(_archive()[solute][cas][0][3:5])
            if record := _fitted(solute, cas, t):
                records.append(record)
            continue
        if cas in _FITS:
            name, page, a, b = _FITS[cas]
            low, high = _FIT_RANGE
            temperatures = [low, 303.0, 308.0, high] if t is None else [t] if low <= t <= high else []
            points, kind, limits = [(x, exp(b + a / x)) for x in temperatures], "regression", _FIT_RANGE
        else:
            name, page, kind, limits = "ethanol", 199, "measured", (_ETHANOL[0][0], _ETHANOL[-1][0])
            points = [(x, y) for x, y in _ETHANOL if t is None or x == t]
        ranges.append(limits)
        if points:
            records.append(_record(cas, name, page, kind, limits, points))
    issues = [] if records else [_dict(_issue(Severity.WARNING, "out_of_range", target="solubility_data", spec="temperature (K)",
                                              min=min(low for low, _ in ranges), max=max(high for _, high in ranges)))]
    return {"ok": True, "records": records, "solutes": solutes(), "issues": issues}


def _dict(issue: Any) -> dict[str, Any]:
    from dataclasses import asdict

    return asdict(issue)
