"""Dust removal from a gas with the particle sizes of the stream (T439, T442, T443).

gas_cyclone
    Lapple's standard proportions, cut size and pressure drop of eight inlet velocity heads, with the grade efficiency
    1/(1 + (d50/d)²), as in `solids.py` (T159B), applied to each size class and solid by its own density. The size follows from
    the inlet velocity, or the inlet velocity from the size.
bag_filter
    Drop over the bags ΔP = (S_e + K₂ C V θ) V with the drag S_e of the cleaned fabric, the resistance K₂ of the dust cake,
    the dust load C, the gas-to-cloth velocity V and the time θ between cleanings: EPA Air Pollution Control Cost Manual,
    6th ed., section 6, chapter 1. S_e is given, or for pulse-jet bags from the manual's (PE)_w = 6.08 V P_j^-0.65 (inches of water,
    ft/min, psig). The bags catch a given share of every size; no size-dependent model with open data was found.
electrostatic_precipitator
    Deutsch's equation: the share of a class that leaves is exp(−w A/Q), with one effective migration velocity w or a table of
    w by particle size, from the same manual, chapter 3. The area follows from a wanted efficiency or the efficiency from
    the area. A share of the gas that goes round the plates and dust knocked loose lower the efficiency; w has to include them.
"""

from __future__ import annotations

import math
from typing import Any

from ..calc.core import Problem, q, warning
from . import SOLIDS, WARNINGS, carrier, particles

_WATER_INCH, _FT_MIN, _PSI = 249.08891, 0.00508, 6894.757293


def _leave(th: Any, feed: Any, caught: dict, passed: dict, drop: float, results: dict, issues: list) -> tuple[dict, dict]:
    both = _joined(caught, passed)
    gas, dust = carrier.separated(th, feed, both, (1.0, 0.0), feed.P - drop)
    if caught:
        results |= {"caught_flow": q(particles.mass(caught), "kg/s")}
    total = particles.mass(both)
    results |= {"collection_efficiency": q(particles.mass(caught) / total, "1"), "pressure_drop": q(drop, "Pa")}
    return {"gas": gas, "dust": dust}, {**results, SOLIDS: {"gas": passed, "dust": caught}, WARNINGS: issues}


def _joined(*parts: dict) -> dict:
    from ..flowsheet_solids import _mix

    return _mix([p for p in parts if p]) if any(parts) else {}


# ---------------------------------------------------------------------- cyclone (T439)

def gas_cyclone(u, v, inlets, outs, th, fs, solids):
    feed, part = inlets["in"], solids.get("in", {})
    carrier.need_solids(part)
    gas = carrier.fluid(th, feed, "gas")
    carrier.densest(part, gas["density"])
    flow = gas["volumetric_flow"] / v["count"]
    if v["cyclone_diameter"] is None:
        velocity = v["inlet_velocity"]
        diameter = math.sqrt(flow / velocity / 0.125)
    else:
        diameter = v["cyclone_diameter"]
        velocity = flow / (0.125 * diameter**2)

    def cut(density: float) -> float:
        return math.sqrt(9 * gas["viscosity"] * 0.25 * diameter / (2 * math.pi * v["turns"] * velocity * (density - gas["density"])))

    caught, passed = particles.split(part, lambda d, s: 1 / (1 + (cut(s["density"]) / d) ** 2))
    main = max(part.values(), key=lambda s: s["mass_flow"])
    issues = [] if 10 <= velocity <= 30 else [warning("cyclone_velocity", u.id, velocity=round(velocity, 1))]
    drop = 4 * gas["density"] * velocity**2
    return _leave(th, feed, caught, passed, drop, {"equipment_diameter": q(diameter, "m"), "cyclone_inlet_velocity": q(velocity, "m/s"), "cut_size": q(cut(main["density"]), "m")}, issues)


# ---------------------------------------------------------------------- bag filter (T442)

def pulse_jet_drop(velocity: float, pressure: float) -> float:
    """Drop over cleaned pulse-jet bags with the dust left on them [Pa]; pulse pressure as gauge [Pa]."""
    return 6.08 * (velocity / _FT_MIN) * (pressure / _PSI) ** -0.65 * _WATER_INCH


def bag_filter(u, v, inlets, outs, th, fs, solids):
    feed, part = inlets["in"], solids.get("in", {})
    carrier.need_solids(part)
    gas = carrier.fluid(th, feed, "gas")
    if v["cloth_area"] is None:
        velocity = v["cloth_velocity"]
        area = gas["volumetric_flow"] / velocity
    else:
        area = v["cloth_area"]
        velocity = gas["volumetric_flow"] / area
    if v["fabric_drag"] is not None:
        clean = v["fabric_drag"] * velocity
    else:
        clean = pulse_jet_drop(velocity, v["pulse_pressure"])
    load = particles.mass(part) / gas["volumetric_flow"]
    cake = v["dust_cake_resistance"] * load * velocity**2 * v["cleaning_interval"]
    caught, passed = particles.split(part, lambda d, s: v["dust_efficiency"], need_sizes=False)
    drop = clean + cake + v["housing_drop"]
    return _leave(th, feed, caught, passed, drop, {
        "filter_area": q(area, "m2"), "face_velocity": q(velocity, "m/s"), "fabric_drop": q(clean + cake, "Pa"), "dust_load": q(load, "kg/m3"),
        "dust_per_area": q(load * velocity * v["cleaning_interval"], "kg/m2")}, [])


# ---------------------------------------------------------------------- electrostatic precipitator (T443)

def electrostatic_precipitator(u, v, inlets, outs, th, fs, solids):
    from scipy.optimize import brentq

    feed, part = inlets["in"], solids.get("in", {})
    carrier.need_solids(part)
    gas = carrier.fluid(th, feed, "gas")
    rows = particles.table(v["migration"], ("size", "velocity"), "precipitator_table") if v["migration"] else None
    if rows is None and v["migration_velocity"] is None:
        raise Problem("precipitator_velocity")
    speed = (lambda d: particles.between(rows, d, "size", "velocity")) if rows else (lambda d: v["migration_velocity"])
    flow = gas["volumetric_flow"]

    def parts(area: float) -> tuple[dict, dict]:
        return particles.split(part, lambda d, s: -math.expm1(-speed(d) * area / flow), need_sizes=rows is not None)

    total = particles.mass(part)
    area = v["collecting_area"]
    if area is None:
        wanted = v["dust_efficiency"]
        slowest = min(r["velocity"] for r in rows) if rows else v["migration_velocity"]
        area = -math.log1p(-wanted) * flow / slowest
        if rows:
            area = float(brentq(lambda a: particles.mass(parts(a)[0]) / total - wanted, 0.0, area * (1 + 1e-9), xtol=1e-9 * area, rtol=1e-12))
    caught, passed = parts(area)
    return _leave(th, feed, caught, passed, v["pressure_drop"] or 0.0, {"plate_area": q(area, "m2"), "specific_collecting_area": q(area / flow, "s/m")}, [])
