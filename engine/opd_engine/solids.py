"""Crystalliser, filter, dryer and cyclone (T159B), for a request in SI units:

    {"type": "crystallizer", "feed" (kg/s), "solute_fraction", "solubility" (kg/kg of solvent),
     "evaporated"? (share of the solvent), "hydrate_ratio"? (M hydrate / M anhydrous),
     "growth_rate" (m/s), "residence_time" (s), "crystal_density", "shape_factor"?}

    {"type": "filter", "filtrate_volume", "pressure_drop", "viscosity", "solids_per_filtrate" (kg/m³),
     "cake_resistance" (m/kg), "medium_resistance"? (1/m), "compressibility"?, "solid_density",
     "cake_porosity", exactly one of "area" and "time"}

    {"type": "dryer", "dry_solid" (kg), "area", "air_temperature", "humidity" (kg/kg), "coefficient"
     (W/(m²·K)), "moisture_start", "moisture_end", "moisture_critical", "moisture_equilibrium"}

    {"type": "cyclone", "stream", "particle_density", "median_size", "spread"?, "inlet_velocity"?,
     "count"?, "turns"?}

Crystalliser: solute and solvent balances with saturated mother liquor; crystal size of an MSMPR
crystalliser with size-independent growth (Randolph and Larson). Filter: cake filtration at constant
pressure (Ruth), specific resistance α = α_1 (Δp / 1 bar)^s. Dryer: batch drying from one constant
drying period, with heat only from the air, and a falling rate linear in the free moisture; the
surface is at the wet-bulb temperature (Lewis relation for air and water). Cyclone: Lapple's standard
proportions and cut size, grade efficiency 1/(1 + (d50/d)²) after Theodore and De Paola, a
log-normal feed by mass and 8 inlet velocity heads of pressure drop.
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Issue, Severity, Target
from .diagrams import DiagramError, _number
from .safety import _setting

_ATM = 101325.0
_POINTS = 60


def _q(value: float, unit: str) -> dict[str, Any]:
    return {"value": float(value), "unit": unit}


def _warning(code: str, **params: Any) -> Issue:
    return Issue(Severity.WARNING, code, f"issues.{code}", Target("flowsheet", None), params)


def _optional(request: dict[str, Any], name: str, default: float, high: float) -> float:
    """Like `_setting`, but zero is a value of its own."""
    return 0.0 if request.get(name) == 0 else _setting(request, name, default, high)


# --- Crystalliser ----------------------------------------------------------------------------------

def _crystallizer(request: dict[str, Any]) -> dict[str, Any]:
    feed, fraction = _number(request, "feed"), _number(request, "solute_fraction")
    if fraction >= 1:
        raise DiagramError("out_of_range", target="solute_fraction", spec="solute_fraction", min=0, max=1)
    solubility = _number(request, "solubility")
    evaporated = _optional(request, "evaporated", 0.0, 0.99)
    ratio = _setting(request, "hydrate_ratio", 1.0, 10.0, 1.0) if request.get("hydrate_ratio") != 1 else 1.0
    growth, time = _number(request, "growth_rate"), _number(request, "residence_time")
    density, shape = _number(request, "crystal_density"), _setting(request, "shape_factor", math.pi / 6, 10.0)
    solute, solvent = feed * fraction, feed * (1 - fraction)
    vapor = evaporated * solvent
    # S − C/R = c* (W − E − C (1 − 1/R)), with C the hydrate and R the ratio of molar masses
    slope = 1 / ratio - solubility * (1 - 1 / ratio)
    surplus = solute - solubility * (solvent - vapor)
    if surplus <= 0:
        raise DiagramError("crystallizer_unsaturated")
    crystals = surplus / slope if slope > 0 else math.inf
    if crystals > solute * ratio * (1 + 1e-12) or crystals * (1 - 1 / ratio) >= solvent - vapor:
        raise DiagramError("crystallizer_no_liquor")
    size = growth * time  # characteristic length G τ
    liquor = feed - vapor - crystals
    # Mass of crystals held per kg/s of product: M = C τ = 6 k_v ρ n0 V (G τ)^4 → nuclei per second B0 V = n0 G V.
    nuclei = crystals * time / (6 * shape * density * size**4) * growth
    xs = [12 * k / _POINTS for k in range(_POINTS + 1)]
    return {"columns": {
        "size": {"unit": "m", "values": [x * size for x in xs]},
        "passing": {"unit": "1", "values": [1 - math.exp(-x) * (1 + x + x**2 / 2 + x**3 / 6) for x in xs]}},
        "values": {"crystals": _q(crystals, "kg/s"), "yield": _q(crystals / ratio / solute, "1"),
                   "liquor": _q(liquor, "kg/s"), "evaporated": _q(vapor, "kg/s"),
                   "liquor_fraction": _q((solute - crystals / ratio) / liquor, "1"),
                   "dominant_size": _q(3 * size, "m"), "median_size": _q(3.67206 * size, "m"),
                   "nuclei": _q(nuclei, "1/s")}}


# --- Filter ----------------------------------------------------------------------------------------

def _filter(request: dict[str, Any]) -> dict[str, Any]:
    volume, drop = _number(request, "filtrate_volume"), _number(request, "pressure_drop")
    viscosity, solids = _number(request, "viscosity"), _number(request, "solids_per_filtrate")
    exponent = _optional(request, "compressibility", 0.0, 0.95)
    alpha = _number(request, "cake_resistance") * (drop / 1e5) ** exponent
    medium = _optional(request, "medium_resistance", 1e10, math.inf)
    porosity = _setting(request, "cake_porosity", 0.4, 0.95)
    density = _number(request, "solid_density")
    if (request.get("area") is None) == (request.get("time") is None):
        raise DiagramError("invalid_option", target="filter", option="area / time")
    # t = μ α c / (2 Δp) (V/A)² + μ R_m / Δp (V/A)
    a, b = viscosity * alpha * solids / (2 * drop), viscosity * medium / drop
    if request.get("area") is not None:
        area = _number(request, "area")
        per_area = volume / area
        time = a * per_area**2 + b * per_area
    else:
        time = _number(request, "time")
        per_area = 2 * time / (b + math.sqrt(b * b + 4 * a * time))
        area = volume / per_area
    steps = [time * k / _POINTS for k in range(_POINTS + 1)]
    return {"columns": {
        "time": {"unit": "s", "values": steps},
        "filtrate": {"unit": "m3", "values": [area * 2 * t / (b + math.sqrt(b * b + 4 * a * t)) if t else 0.0 for t in steps]}},
        "values": {"time": _q(time, "s"), "area": _q(area, "m2"), "dry_cake": _q(solids * volume, "kg"),
                   "cake_thickness": _q(solids * per_area / (density * (1 - porosity)), "m"),
                   "cake_resistance": _q(alpha, "m/kg"), "final_flow": _q(area / (2 * a * per_area + b), "m3/s"),
                   "medium_share": _q(b * per_area / time, "1")}}


# --- Dryer -----------------------------------------------------------------------------------------

def _saturation(T: float) -> float:
    """Humidity of saturated air at 1 atm, kg/kg (vapour pressure of Buck, 1981)."""
    c = T - 273.15
    p = 611.21 * math.exp((18.678 - c / 234.5) * c / (257.14 + c))
    return 0.62198 * p / (_ATM - p) if p < _ATM else math.inf


def _latent(T: float) -> float:
    return 2.501e6 - 2361.0 * (T - 273.15)


def wet_bulb(T: float, humidity: float) -> float:
    from scipy.optimize import brentq

    heat = 1005.0 + 1880.0 * humidity
    return float(brentq(lambda t: heat * (T - t) - _latent(t) * (min(_saturation(t), 1e6) - humidity), 243.15, min(T, 373.0)))


def _dryer(request: dict[str, Any]) -> dict[str, Any]:
    solid, area = _number(request, "dry_solid"), _number(request, "area")
    T = _setting(request, "air_temperature", 333.15, 573.15, 273.15)
    humidity = _optional(request, "humidity", 0.01, 1.0)
    h = _number(request, "coefficient")
    start, end = _number(request, "moisture_start"), _number(request, "moisture_end")
    critical, rest = _number(request, "moisture_critical"), _optional(request, "moisture_equilibrium", 0.0, math.inf)
    if not start > end:
        raise DiagramError("dryer_moisture_order")
    if not end > rest:
        raise DiagramError("dryer_equilibrium")
    if critical <= rest:
        raise DiagramError("dryer_critical")
    if humidity >= _saturation(T):
        raise DiagramError("dryer_saturated")
    surface = wet_bulb(T, humidity)
    rate = h * (T - surface) / _latent(surface)  # kg/(m²·s)
    knee = min(max(critical, end), start)
    constant = solid / (area * rate) * (start - knee)
    scale = solid * (critical - rest) / (area * rate)
    falling = scale * math.log((knee - rest) / (end - rest)) if knee > end else 0.0
    total = constant + falling
    times = [total * k / _POINTS for k in range(_POINTS + 1)]

    def moisture(t: float) -> float:
        if t <= constant:
            return start - area * rate / solid * t
        return rest + (knee - rest) * math.exp(-(t - constant) / scale)

    return {"columns": {"time": {"unit": "s", "values": times},
                        "moisture": {"unit": "1", "values": [moisture(t) for t in times]}},
            "values": {"time": _q(total, "s"), "constant_time": _q(constant, "s"), "falling_time": _q(falling, "s"),
                       "rate": _q(rate, "kg/(m2*s)"), "surface_temperature": _q(surface, "K"),
                       "water": _q(solid * (start - end), "kg"),
                       "heat": _q(solid * (start - end) * _latent(surface), "J")}}


# --- Cyclone ---------------------------------------------------------------------------------------

def _cyclone(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    name, results = request.get("stream"), doc.get("results") or {}
    stream = (results.get("streams") or {}).get(name)
    if not results.get("converged") or not stream or not (stream.get("volumetric_flow") or {}).get("value"):
        raise DiagramError("safety_need_results", stream=name)
    if stream["vapor_fraction"]["value"] < 1 - 1e-6:
        raise DiagramError("separation_gas", stream=name)
    if "viscosity" not in stream:
        raise DiagramError("cyclone_viscosity", stream=name)
    flow, rho, mu = (stream[k]["value"] for k in ("volumetric_flow", "density", "viscosity"))
    solid = _number(request, "particle_density")
    if solid <= rho:
        raise DiagramError("out_of_range", target="particle_density", spec="particle_density", min=round(rho, 1), max=None)
    median = _number(request, "median_size")
    spread = _setting(request, "spread", 2.0, 10.0, 1.0)
    velocity = _setting(request, "inlet_velocity", 18.0, 40.0)
    turns = _setting(request, "turns", 6.0, 20.0)
    count = request.get("count", 1)
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= 500:
        raise DiagramError("out_of_range", target="count", spec="count", min=1, max=500)
    diameter = math.sqrt(flow / count / velocity / 0.125)  # inlet D/2 × D/4
    cut = math.sqrt(9 * mu * 0.25 * diameter / (2 * math.pi * turns * velocity * (solid - rho)))

    def grade(d: float) -> float:
        return 1 / (1 + (cut / d) ** 2)

    # Log-normal by mass: mean of the grade efficiency over ±6 standard deviations.
    zs = [-6 + 12 * k / 400 for k in range(401)]
    weights = [math.exp(-z * z / 2) for z in zs]
    total = sum(w * grade(median * spread**z) for z, w in zip(zs, weights)) / sum(weights)
    drop = 8 * 0.5 * rho * velocity**2
    sizes = [cut * 10 ** (-1 + 2.5 * k / _POINTS) for k in range(_POINTS + 1)]
    issues = [_warning("cyclone_velocity", velocity=round(velocity, 1))] if not 10 <= velocity <= 30 else []
    return {"issues": issues, "columns": {
        "size": {"unit": "m", "values": sizes}, "efficiency": {"unit": "1", "values": [grade(d) for d in sizes]}},
        "values": {"diameter": _q(diameter, "m"), "height": _q(4 * diameter, "m"), "cut_size": _q(cut, "m"),
                   "efficiency": _q(total, "1"), "pressure_drop": _q(drop, "Pa"), "power": _q(drop * flow, "W")}}


def solids(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Result with `ok`, `type`, `values`, `columns` and `issues`; never raises for bad input."""
    kind = request.get("type")
    try:
        if kind == "cyclone":
            result = _cyclone(doc, request)
        elif kind in _TOOLS:
            result = _TOOLS[kind](request)
        else:
            raise DiagramError("invalid_option", target="solids", option="type")
        return {"ok": True, "type": kind, "issues": [], **result}
    except DiagramError as exc:
        return {"ok": False, "type": kind, "values": {}, "issues": [
            Issue(Severity.ERROR, exc.code, f"issues.{exc.code}", Target("flowsheet", None), exc.params)]}


_TOOLS = {"crystallizer": _crystallizer, "filter": _filter, "dryer": _dryer}
