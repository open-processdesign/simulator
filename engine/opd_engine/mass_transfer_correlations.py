"""Single-film Sherwood correlations for dilute, forced convection at uniform surface concentration.

Re = density * velocity * length / viscosity, Sc = viscosity / (density * diffusivity),
and Sh = k * length / diffusivity. Use continuous-fluid properties in SI: kg/m³, Pa s,
m²/s, m/s and m. The characteristic length and velocity depend on the catalogue entry.
These are concentration-based film coefficients in m/s. They do not include interfacial
area, Stefan flow, buoyancy or the Onda packing model.

Sources: Energies 15 (2022) 7642, equations 4–5 and the original experimental ranges
summarized there (doi:10.3390/en15207642); Wakao and Funazkri, Chem. Eng. Sci. 33
(1978) 1375–1384 (doi:10.1016/0009-2509(78)85120-3), as summarized by Seader et al.,
Separation Process Principles, 3rd ed., eq. 15-63; Çengel, Heat Transfer: A Practical
Approach, 2nd ed., table 14-13, for plates and tubes. Plates use length averages.
Tube entries assume fully developed flow and concentration profiles. A null range
endpoint means no bound is stated. Zero Re for a sphere recovers pure diffusion.

Requests use length and diffusivity with either Re and Sc or density, viscosity and
velocity. Evaluate also takes correlation (and optionally geometry); compare requires
geometry. Choosing a geometry affirms its listed surface and flow conditions.
"""

from __future__ import annotations

from copy import deepcopy
from math import isfinite
from typing import Any

_SPHERE = "https://doi.org/10.3390/en15207642"
_BED = "https://doi.org/10.1016/0009-2509(78)85120-3"
_CENGEL = "Çengel, Heat Transfer: A Practical Approach, 2nd ed., table 14-13"


def _range(minimum, maximum, min_inclusive=True, max_inclusive=True):
    return {"min": minimum, "max": maximum, "min_inclusive": min_inclusive, "max_inclusive": max_inclusive}


def _entry(geometry, conditions, characteristic_length, velocity, source, equation, re, sc, **limits):
    return {"geometry": geometry, "conditions": conditions, "length": characteristic_length, "velocity": velocity,
            "citation": source, "equation": equation, "ranges": {"Re": re, "Sc": sc, **limits}}


_CATALOGUE = {
    "frossling": _entry(
        "sphere", "Isolated spherical surface in a uniform external stream.",
        "Sphere diameter", "Far-field fluid speed relative to the sphere", _SPHERE,
        "2 + 0.552 Re^0.5 Sc^(1/3)", _range(2, 800), _range(0.6, 2.56)),
    "ranz_marshall": _entry(
        "sphere", "Isolated spherical surface, based on evaporation of droplets in air.",
        "Sphere diameter", "Far-field fluid speed relative to the sphere", _SPHERE,
        "2 + 0.6 Re^0.5 Sc^(1/3)", _range(0, 200, max_inclusive=False), _range(0.6, 2.2)),
    "wakao_funazkri": _entry(
        "packed_bed", "External film around particles in a fixed bed.",
        "Particle diameter", "Superficial fluid speed based on empty bed cross section", _BED,
        "2 + 1.1 Re^0.6 Sc^(1/3)", _range(3, 10000), _range(0.6, 70600),
        length=_range(0.0006, 0.0171)),
    "flat_plate_laminar": _entry(
        "flat_plate", "Smooth flat plate parallel to the stream, laminar over the whole plate.",
        "Plate length in the flow direction", "Free-stream speed", _CENGEL,
        "0.664 Re^0.5 Sc^(1/3)", _range(0, 500000, False, False), _range(0.5, None, False)),
    "flat_plate_turbulent": _entry(
        "tripped_flat_plate", "Smooth flat plate parallel to the stream, turbulent from the leading edge.",
        "Plate length in the flow direction", "Free-stream speed", _CENGEL,
        "0.037 Re^0.8 Sc^(1/3)", _range(500000, 10000000, False, False), _range(0.5, None, False)),
    "tube_laminar": _entry(
        "smooth_circular_tube", "Fully developed flow and mass transfer at constant wall concentration.",
        "Inside diameter", "Bulk mean axial speed", _CENGEL,
        "3.66", _range(0, 2300, False, False), _range(None, None)),
    "tube_turbulent": _entry(
        "smooth_circular_tube", "Fully developed flow and mass transfer at constant wall concentration.",
        "Inside diameter", "Bulk mean axial speed", _CENGEL,
        "0.023 Re^0.8 Sc^0.4", _range(10000, None, False), _range(0.7, 160, False, False)),
}

_EQUATIONS = {
    "frossling": lambda re, sc: 2 + 0.552 * re**0.5 * sc**(1 / 3),
    "ranz_marshall": lambda re, sc: 2 + 0.6 * re**0.5 * sc**(1 / 3),
    "wakao_funazkri": lambda re, sc: 2 + 1.1 * re**0.6 * sc**(1 / 3),
    "flat_plate_laminar": lambda re, sc: 0.664 * re**0.5 * sc**(1 / 3),
    "flat_plate_turbulent": lambda re, sc: 0.037 * re**0.8 * sc**(1 / 3),
    "tube_laminar": lambda re, sc: 3.66,
    "tube_turbulent": lambda re, sc: 0.023 * re**0.8 * sc**0.4,
}


def _issue(severity, code, target, **params):
    return {"severity": severity, "code": code, "message_key": f"issues.{code}", "target": None,
            "params": {"target": target, **params}}


def _number(request, field, allow_zero=False):
    value = request.get(field)
    if type(value) not in (int, float) or not isfinite(value) or value < 0 or (not allow_zero and value == 0):
        raise ValueError(field)
    return float(value)


def _inputs(request):
    length = _number(request, "length")
    diffusion = _number(request, "diffusivity")
    if "Re" in request or "Sc" in request:
        if any(field in request for field in ("density", "viscosity", "velocity")):
            raise ValueError("Re/Sc")
        return {"length": length, "diffusivity": diffusion, "Re": _number(request, "Re", True),
                "Sc": _number(request, "Sc")}
    nu = _number(request, "viscosity") / _number(request, "density")
    re = _number(request, "velocity", True) * length / nu
    sc = nu / diffusion
    if not isfinite(re) or not isfinite(sc) or sc <= 0:
        raise ValueError("Re/Sc")
    return {"length": length, "diffusivity": diffusion, "Re": re, "Sc": sc}


def _warnings(name, inputs):
    issues = []
    for field, limits in _CATALOGUE[name]["ranges"].items():
        value = inputs[field]
        low, high = limits["min"], limits["max"]
        below = low is not None and (value < low or (value == low and not limits["min_inclusive"]))
        above = high is not None and (value > high or (value == high and not limits["max_inclusive"]))
        if below or above:
            issues.append(_issue("warning", "out_of_range", name, spec=field, min=low, max=high))
    return issues


def _result(name, inputs, issues):
    re, sc = inputs["Re"], inputs["Sc"]
    sh = _EQUATIONS[name](re, sc)
    k = sh * inputs["diffusivity"] / inputs["length"]
    if not isfinite(sh) or not isfinite(k):
        raise ValueError("Sh/k")
    return {"ok": True, "correlation": name, "valid": not issues,
            "Re": re, "Sc": sc, "Sh": sh, "k": k, "issues": issues}


def catalogue(request: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return independent copies of the equations and their applicability metadata."""
    if request is not None and (not isinstance(request, dict) or request):
        return {"ok": False, "issues": [_issue("error", "invalid_option", "mass_transfer", option="request")]}
    return {"ok": True, "correlations": deepcopy(_CATALOGUE), "issues": []}


def evaluate(request: dict[str, Any]) -> dict[str, Any]:
    """Evaluate one equation and warn about extrapolation. k is in m/s."""
    try:
        if not isinstance(request, dict):
            raise ValueError("request")
        name = request.get("correlation")
        if not isinstance(name, str) or name not in _CATALOGUE:
            raise ValueError("correlation")
        if request.get("geometry", _CATALOGUE[name]["geometry"]) != _CATALOGUE[name]["geometry"]:
            raise ValueError("geometry")
        inputs = _inputs(request)
        return _result(name, inputs, _warnings(name, inputs))
    except (ArithmeticError, ValueError) as exc:
        field = str(exc) if isinstance(exc, ValueError) else "Re/Sc"
        return {"ok": False, "issues": [_issue("error", "invalid_option", "mass_transfer", option=field)]}


def compare(request: dict[str, Any]) -> dict[str, Any]:
    """Return only in-range results for the supplied geometry and case."""
    try:
        if not isinstance(request, dict):
            raise ValueError("request")
        names = [name for name, entry in _CATALOGUE.items() if entry["geometry"] == request.get("geometry")]
        if not names:
            raise ValueError("geometry")
        inputs = _inputs(request)
        results, issues = [], []
        for name in names:
            warnings = _warnings(name, inputs)
            if warnings:
                issues.extend(warnings)
            else:
                results.append(_result(name, inputs, []))
        return {"ok": True, "results": results, "issues": issues}
    except (ArithmeticError, ValueError) as exc:
        field = str(exc) if isinstance(exc, ValueError) else "Re/Sc"
        return {"ok": False, "issues": [_issue("error", "invalid_option", "mass_transfer", option=field)]}
