"""Binary gas diffusion measurements and correlation errors (T309).

Wasik and McCulloh (NBS, 1969), Table 1, corrected to standard atmospheric
pressure by the authors. The pulse is a tracer with unspecified mole fraction.
Use 'a' and 'b' as CAS numbers in either order, with optional 'phase', 'solvent'
(carrier CAS), 'temperature' (K) and 'pressure' (Pa). State filters select
measured points. There is no interpolation. Fuller and Chapman-Enskog from
diffusion.py are compared at each reported state. Deviations are signed
(predicted/measured - 1), averaged separately by method without weights.
"""

import math
from dataclasses import asdict
from statistics import mean

from .adapter import Severity
from .data.diffusion_measurements import HELIUM_TRACERS, SOURCE
from .diagrams import _issue
from .diffusion import diffusion

_PRESSURE = 101325
_SOLVENT = "7440-59-7"
_TARGET = "diffusion_data"


def diffusion_data(request: dict) -> dict:
    """Return measured coefficients and gas correlation comparisons."""
    filters = request if isinstance(request, dict) else {}
    a, b = filters.get("a"), filters.get("b")
    pairs = [[cas, _SOLVENT] for cas in HELIUM_TRACERS]
    pair = next((p for p in pairs if [a, b] in (p, p[::-1])), None)
    choices = {"pair": pairs, "phase": ["gas"], "solvent": [_SOLVENT]}
    if pair is None:
        option = "pair"
    else:
        option = next((k for k in ("phase", "solvent")
                       if filters.get(k, choices[k][0]) not in choices[k]), None)
    if option:
        issue = _issue(Severity.ERROR, "invalid_option", target=_TARGET, option=option)
        return {"ok": False, "available": choices, "issues": [asdict(issue)]}

    name, measurements = HELIUM_TRACERS[pair[0]]
    components = {pair[0]: name, _SOLVENT: "helium"}
    validity = {"temperature": [measurements[0][0], measurements[-1][0]],
                "pressure": [_PRESSURE, _PRESSURE]}
    rows = list(measurements)
    issues = []
    for field, (low, high) in validity.items():
        if field not in filters:
            continue
        value = filters[field]
        if type(value) not in (int, float) or not 0 < value < math.inf:
            issue = _issue(Severity.ERROR, "out_of_range", target=_TARGET, spec=field, min=0, max=None)
            return {"ok": False, "issues": [asdict(issue)]}
        if not low <= value <= high:
            issues.append(asdict(_issue(Severity.WARNING, "out_of_range", target=_TARGET,
                                        spec=field, min=low, max=high)))
            rows = []
        elif field == "temperature":
            rows = [row for row in rows if math.isclose(row[0], value, rel_tol=0, abs_tol=1e-9)]

    doc = {"format": "opd-flowsheet", "version": "0.1", "name": _TARGET, "units": [], "streams": [],
           "thermo": {"package": "IDEAL"},
           "components": [{"id": name, "name": name, "cas": cas} for cas, name in components.items()]}
    records, deviations = [], {}
    for temperature, published, uncertainty in rows:
        measured = published * 1e-4
        result = diffusion(doc, {"a": components[a], "b": components[b], "temperature": temperature,
                                 "pressure": _PRESSURE})
        comparisons = {}
        for method in ("gas_fuller", "gas_chapman_enskog"):
            predicted = result["values"].get(method, {}).get("value")
            if predicted is not None and math.isfinite(predicted):
                deviation = predicted / measured - 1
                comparisons[method] = {"coefficient_m2_s": predicted, "relative_deviation": deviation}
                deviations.setdefault(method, []).append(deviation)
        issues.extend(asdict(issue) for issue in result["issues"]
                      if issue.severity == Severity.ERROR or issue.code == "diffusion_no_fuller_volume")
        records.append({"pair": [{"cas": cas, "name": name} for cas, name in components.items()],
                        "phase": "gas", "solvent": _SOLVENT,
                        "concentration": {"basis": "tracer", "mole_fraction": None},
                        "temperature": temperature, "pressure": _PRESSURE,
                        "method": "gas chromatography (tracer pulse dispersion)",
                        "published": {"value": published, "unit": "cm2/s"}, "coefficient_m2_s": measured,
                        "uncertainty": {"value": uncertainty, "unit": "cm2/s", "m2_s": uncertainty * 1e-4,
                                        "confidence_level": 0.90},
                        "source": dict(SOURCE), "comparisons": comparisons})
    return {"ok": True, "records": records, "validity": validity, "source": dict(SOURCE), "issues": issues,
            "mean_relative_deviation": {method: mean(values) for method, values in deviations.items()}}
