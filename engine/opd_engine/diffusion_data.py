"""Binary diffusion measurements and correlation errors (T309, T377).

Two sources: tracers in helium of NBS, and points of the NIST ThermoML archive for gases and liquids
(`data/diffusion_archive.py`, from `engine/scripts/build_diffusion.py`).

Wasik and McCulloh (NBS, 1969), Table 1, corrected to standard atmospheric
pressure by the authors. The pulse is a tracer with unspecified mole fraction.
Use 'a' and 'b' as CAS numbers in either order, with optional 'phase', 'solvent'
(carrier CAS of the tracers), 'temperature' (K) and 'pressure' (Pa). State filters select
measured points. There is no interpolation. Fuller and Chapman-Enskog from
diffusion.py are compared at each reported state of a gas, Wilke and Chang's equation with Vignes' mean
at each state of a liquid. Deviations are signed
(predicted/measured - 1), averaged separately by method without weights.
"""

import math
from dataclasses import asdict
from functools import lru_cache
from statistics import mean

from .adapter import Severity
from .data import diffusion_archive as archive
from .data.diffusion_measurements import HELIUM_TRACERS, SOURCE
from .diagrams import _issue
from .diffusion import diffusion

_PRESSURE = 101325
_SOLVENT = "7440-59-7"
_TARGET = "diffusion_data"


_GAS_METHODS = ("gas_fuller", "gas_chapman_enskog")


@lru_cache(maxsize=1)
def _archive() -> dict[tuple[str, str], list[tuple[str, str, tuple[float, ...]]]]:
    """Pair → (phase, article, (T, P in Pa, mole fraction of the first, D)); the pair in alphabetical order."""
    dois = archive.ARTICLES.splitlines()
    out: dict[tuple[str, str], list[tuple[str, str, tuple[float, ...]]]] = {}
    for line in archive.ROWS.splitlines():
        head, _, points = line.partition("|")
        phase, a, b, article = head.split()
        for point in points.split(";"):
            T, P, x, D = map(float, point.split())
            out.setdefault((a, b), []).append((phase, dois[int(article)], (T, 1000 * P, x, D)))
    return out


def pairs() -> list[dict]:
    """What there is: CAS numbers, names and phases."""
    found: dict[tuple[str, str], set[str]] = {pair: {phase for phase, _, _ in rows} for pair, rows in _archive().items()}
    names = {**archive.NAMES, _SOLVENT: "helium", **{cas: name for cas, (name, _) in HELIUM_TRACERS.items()}}
    for cas in HELIUM_TRACERS:
        found.setdefault((min(cas, _SOLVENT), max(cas, _SOLVENT)), set()).add("gas")
    rows = [{"a": a, "b": b, "name": f"{names[a]} – {names[b]}", "phases": sorted(phases)} for (a, b), phases in found.items()]
    return sorted(rows, key=lambda r: r["name"].lower())


def _refused(option: str | None = None, **params) -> dict:
    issue = _issue(Severity.ERROR, "invalid_option" if option else "out_of_range", target=_TARGET, **({"option": option} if option else params))
    return {"ok": False, "issues": [asdict(issue)]}


def diffusion_data(request: dict) -> dict:
    """Return measured coefficients and comparisons with the correlations."""
    filters = request if isinstance(request, dict) else {}
    a, b = filters.get("a"), filters.get("b")
    available = pairs()
    known = next((p for p in available if [a, b] in ([p["a"], p["b"]], [p["b"], p["a"]])), None)
    if known is None:
        return {**_refused("pair"), "available": {"pair": [[p["a"], p["b"]] for p in available]}}
    pair = (known["a"], known["b"])
    tracer = next((cas for cas in pair if cas in HELIUM_TRACERS), None) if _SOLVENT in pair else None
    choices = {"phase": known["phases"], "solvent": [_SOLVENT] if tracer else []}
    for option in ("phase", "solvent"):
        if option in filters and filters[option] not in choices[option]:
            return {**_refused(option), "available": {"pair": [list(pair)], **choices}}
    for field in ("temperature", "pressure"):
        if field in filters and (type(filters[field]) not in (int, float) or not 0 < filters[field] < math.inf):
            return _refused(spec=field, min=0, max=None)

    names = {**archive.NAMES, _SOLVENT: "helium", **({tracer: HELIUM_TRACERS[tracer][0]} if tracer else {})}
    components = [{"cas": cas, "name": names[cas]} for cas in pair]
    rows = []  # phase, T, P, fraction of the first, D in m²/s, rest of the record
    for temperature, published, uncertainty in HELIUM_TRACERS[tracer][1] if tracer else ():
        rows.append(("gas", temperature, _PRESSURE, None, published * 1e-4, {
            "solvent": _SOLVENT, "concentration": {"basis": "tracer", "mole_fraction": None},
            "method": "gas chromatography (tracer pulse dispersion)", "published": {"value": published, "unit": "cm2/s"},
            "uncertainty": {"value": uncertainty, "unit": "cm2/s", "m2_s": uncertainty * 1e-4, "confidence_level": 0.90}, "source": dict(SOURCE)}))
    if "solvent" not in filters:
        for phase, doi, (temperature, pressure, x, value) in _archive().get(pair, ()):
            rows.append((phase, temperature, pressure, x, value, {
                "solvent": None, "concentration": {"basis": "mole_fraction", "component": pair[0], "mole_fraction": x},
                "method": None, "published": {"value": value, "unit": "m2/s"}, "uncertainty": None,
                "source": {"publisher": "NIST ThermoML", "url": f"https://doi.org/{doi}", "location": f"doi {doi}",
                           "licence": "NIST open licence, doi 10.18434/mds2-2422"}}))
    rows = sorted((r for r in rows if filters.get("phase", r[0]) == r[0]), key=lambda r: (r[0], r[1], r[2], r[3] or 0))
    validity = {field: [min(r[k] for r in rows), max(r[k] for r in rows)] for k, field in ((1, "temperature"), (2, "pressure"))}
    issues = []
    for k, field in ((1, "temperature"), (2, "pressure")):
        if field not in filters:
            continue
        value, (low, high) = filters[field], validity[field]
        if not low <= value <= high:
            issues.append(asdict(_issue(Severity.WARNING, "out_of_range", target=_TARGET, spec=field, min=low, max=high)))
            rows = []
        else:
            rows = [r for r in rows if math.isclose(r[k], value, rel_tol=1e-9, abs_tol=1e-9)]

    doc = {"format": "opd-flowsheet", "version": "0.1", "name": _TARGET, "units": [], "streams": [],
           "thermo": {"package": "IDEAL"}, "components": [{"id": k, **c} for k, c in zip("ab", components)]}
    records, deviations = [], {}
    for phase, temperature, pressure, x, measured, rest in rows:
        result = diffusion(doc, {"a": "a", "b": "b", "temperature": temperature, "pressure": pressure,
                                 **({} if x is None else {"fraction_a": x})})
        comparisons = {}
        for method in _GAS_METHODS if phase == "gas" else ("liquid_vignes",):
            predicted = result.get("values", {}).get(method, {}).get("value")
            if predicted is not None and math.isfinite(predicted):
                deviation = predicted / measured - 1
                comparisons[method] = {"coefficient_m2_s": predicted, "relative_deviation": deviation}
                deviations.setdefault(method, []).append(deviation)
        for issue in map(asdict, result["issues"]):
            wanted = issue["severity"] == Severity.ERROR or issue["code"] == ("diffusion_no_fuller_volume" if phase == "gas" else "diffusion_no_liquid")
            if wanted and issue not in issues:
                issues.append(issue)
        records.append({"pair": components, "phase": phase, "temperature": temperature, "pressure": pressure,
                        "coefficient_m2_s": measured, **rest, "comparisons": comparisons})
    return {"ok": True, "records": records, "pairs": available, "validity": validity, "source": dict(SOURCE) if tracer else None, "issues": issues,
            "mean_relative_deviation": {method: mean(values) for method, values in deviations.items()}}
