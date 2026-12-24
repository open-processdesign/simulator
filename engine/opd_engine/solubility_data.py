"""USGS solid solubility measurements and ideal fusion comparison (T311).

Potter and Clynne (1978), Table 1. Mass percent of anhydrous salt in solution
is converted to formula-unit mole fraction using PubChem computed molar masses.
Use CAS numbers in 'solute' and 'solvent', optional 'solid_phase' and a
'temperature' in K. Interpolation is linear in ln(x) versus 1/T between adjacent
points of the same phase. Equal-temperature replicates use mean measured x.
The optional fusion comparison from solid_liquid.py treats the salt as an
undissociated ideal solute. It is a reference calculation for these electrolytes.
"""

import math
from dataclasses import asdict
from statistics import mean

from .adapter import Severity
from .data.solid_solubility import SOLUTES, SOLVENT, SOURCE
from .diagrams import _issue
from .solid_liquid import solid_liquid

_TARGET = "solubility_data"


def _comparison(temperature: float, measured: float, solute: dict, phase: str) -> dict:
    if "·" in phase:
        return {"status": "missing", "reason": "hydrate fusion model unavailable"}
    doc = {"components": [{"id": role, "name": component["name"], "cas": component["cas"]}
                          for role, component in (("solute", solute), ("solvent", SOLVENT))]}
    result = solid_liquid(doc, {"type": "solubility", "activity": "ideal",
                               "components": ["solute", "solvent"], "points": 2,
                               "t_min": math.nextafter(temperature, 0), "t_max": temperature})
    if not result["ok"]:
        return {"status": "missing", "issues": result["issues"]}
    calculated = result["columns"]["x"]["values"][-1]
    return {"status": "calculated", "model": "ideal formula-unit solute", "mole_fraction": calculated,
            "relative_deviation": calculated / measured - 1, "fusion": result["fusion"]}


def solubility_data(request: dict) -> dict:
    """Return measurements, optional interpolation, and ideal fusion comparisons."""
    filters = request if isinstance(request, dict) else {}
    selection = filters.get("solute")
    rows = SOLUTES[selection][1] if isinstance(selection, str) and selection in SOLUTES else ()
    choices = {"solute": list(SOLUTES), "solvent": [SOLVENT["cas"]],
               "solid_phase": sorted({row[2] for row in rows})}
    for field, options in choices.items():
        if field == "solid_phase" and field not in filters:
            continue
        if filters.get(field) not in options:
            issue = _issue(Severity.ERROR, "invalid_option", target=_TARGET, option=field)
            return {"ok": False, "available": choices, "issues": [asdict(issue)]}

    temperature = filters.get("temperature")
    if "temperature" in filters and (type(temperature) not in (int, float) or not 0 < temperature < math.inf):
        issue = _issue(Severity.ERROR, "out_of_range", target=_TARGET, spec="temperature", min=0, max=None)
        return {"ok": False, "issues": [asdict(issue)]}

    solute, _ = SOLUTES[selection]
    records, points = [], {}
    for celsius, percent, phase in rows:
        t = round(celsius + 273.15, 2)
        salt = percent / solute["molar_mass_kg_mol"]
        water = (100 - percent) / SOLVENT["molar_mass_kg_mol"]
        x = salt / (salt + water)
        points.setdefault(t, {}).setdefault(phase, []).append(x)
        if filters.get("solid_phase", phase) == phase:
            records.append({"solute": dict(solute), "solvent": dict(SOLVENT), "solid_phase": phase,
                            "temperature": t, "mole_fraction": x, "source": dict(SOURCE),
                            "published": {"temperature": celsius, "temperature_unit": "degC",
                                          "value": percent, "basis": "mass percent anhydrous salt in solution"},
                            "comparison": _comparison(t, x, solute, phase)})

    low = min(row["temperature"] for row in records)
    high = max(row["temperature"] for row in records)
    estimate, issues = None, []
    if temperature is not None:
        if temperature in points:
            phases = points[temperature]
            phase = filters.get("solid_phase", next(iter(phases)) if len(phases) == 1 else None)
            if phase in phases:
                estimate = {"mole_fraction": mean(phases[phase]), "method": "measured", "solid_phase": phase}
        else:
            temperatures = sorted(points)
            for t1, t2 in zip(temperatures, temperatures[1:]):
                if t1 < temperature < t2 and points[t1].keys() == points[t2].keys() and len(points[t1]) == 1:
                    phase = next(iter(points[t1]))
                    if filters.get("solid_phase", phase) == phase:
                        weight = (1 / temperature - 1 / t1) / (1 / t2 - 1 / t1)
                        log1, log2 = (math.log(mean(points[t][phase])) for t in (t1, t2))
                        estimate = {"mole_fraction": math.exp(log1 + weight * (log2 - log1)),
                                    "method": "interpolated", "solid_phase": phase}
                    break
        if estimate is None:
            issue = _issue(Severity.WARNING, "out_of_range", target=_TARGET,
                           spec="temperature", min=low, max=high)
            issues.append(asdict(issue))
        else:
            estimate["temperature"] = temperature
            estimate["comparison"] = _comparison(
                temperature, estimate["mole_fraction"], solute, estimate["solid_phase"])
    return {"ok": True, "records": records, "estimate": estimate, "issues": issues,
            "validity": {"temperature": [low, high]}, "source": dict(SOURCE)}
