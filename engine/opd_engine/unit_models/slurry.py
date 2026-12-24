"""Solids and liquids: hydrocyclone, centrifuge, thickener and washing train (T440, T441, T447, T448).

hydrocyclone
    Plitt's equations for cut size, pressure drop, flow split and sharpness (as published in the SysCAD documentation),
    in cm, L/min and t/m³ with the solids' volume per cent C_v of the feed. The reduced efficiency is 1 − exp(−0.693 (d/d50)^m); the
    underflow's water takes the same share R_f of every size with it, E = R_f + (1 − R_f) E_c, and R_f follows from the volume balance.
    Each solid has the cut size of its own density. The equations are for water-like liquids and have no viscosity.
sedimenting_centrifuge
    Stokes settling in a rotating bowl. Tubular bowl with plug flow of the layer between radii r1 and r2 for the time t: the
    share (1 − exp(−2 k t))/(1 − (r1/r2)²) of a size is caught, with k = ω² Δρ d²/(18 µ). Disc stack: (d/d_c)², with d_c from the sigma factor
    2π n ω² (r2³ − r1³)/(3 g tan θ). No hindered settling, no breakage. Power is the angular momentum of the streams at
    their discharge radii, r1 for the liquid and r2 for the cake; windage and bearings come on top.
thickener
    Coe and Clevenger: the area is the largest A = Q C (1/C_i − 1/C_u)/u_i over the batch settling velocities u_i at the
    concentrations C_i between feed and underflow. The overflow is clear.
washing_thickeners
    Countercurrent decantation in N mixed stages: the solids carry a given mass of liquid with them from stage to
    stage, all components of the liquid move with it, nothing is adsorbed.
"""

from __future__ import annotations

import math
from typing import Any

from ..calc.core import Problem, q, warning
from . import SOLIDS, WARNINGS, carrier, particles

G = 9.80665


def _slurry(th: Any, feed: Any, part: dict) -> tuple[dict[str, float], float]:
    carrier.need_solids(part)
    liquid = carrier.fluid(th, feed, "liquid")
    return liquid, particles.volume(part)


# ---------------------------------------------------------------------- hydrocyclone (T440)

def plitt(flow: float, percent: float, Dc: float, Di: float, Do: float, Du: float, h: float, slurry_density: float) -> dict[str, Any]:
    """One hydrocyclone in SI units; `cut` takes the density difference of solid and liquid."""
    Q, dc, di, do, du, hv = flow * 60000, *(100 * x for x in (Dc, Di, Do, Du, h))
    square = du**2 + do**2
    drop = 1.88 * Q**1.78 * math.exp(0.0055 * percent) / (dc**0.37 * di**0.94 * hv**0.28 * square**0.87) * 1000
    head = drop / (slurry_density * G)
    S = 1.9 * (du / do) ** 3.31 * hv**0.54 * square**0.36 * math.exp(0.0054 * percent) / (head**0.24 * dc**1.11)
    share = S / (1 + S)
    sharpness = 1.94 * math.exp(-1.58 * share) * (dc**2 * hv / Q) ** 0.15
    base = 50.5 * dc**0.46 * di**0.6 * do**1.21 * math.exp(0.063 * percent) / (du**0.71 * hv**0.38 * Q**0.45)
    return {"drop": drop, "underflow_share": share, "sharpness": sharpness, "cut": lambda difference: base / math.sqrt(difference / 1000) * 1e-6}


def hydrocyclone(u, v, inlets, outs, th, fs, solids):
    feed, part = inlets["in"], solids.get("in", {})
    liquid, volume = _slurry(th, feed, part)
    carrier.densest(part, liquid["density"])
    total = liquid["volumetric_flow"] + volume
    phi = volume / total
    density = (liquid["mass_flow"] + particles.mass(part)) / total
    one = plitt(total / v["count"], 100 * phi, *(v[k] for k in ("cyclone_diameter", "feed_opening", "overflow_opening", "underflow_opening", "vortex_height")), density)
    cut = lambda s: v["cut_factor"] * one["cut"](s["density"] - liquid["density"])  # noqa: E731
    corrected = lambda d, s: -math.expm1(-particles.LN2 * (d / cut(s)) ** one["sharpness"])  # noqa: E731
    caught = particles.volume(particles.split(part, corrected)[0]) / volume
    water = (one["underflow_share"] - phi * caught) / (1 - phi * caught)
    if water < 0:
        raise Problem("hydrocyclone_overloaded")
    under, over = particles.split(part, lambda d, s: water + (1 - water) * corrected(d, s))
    P = feed.P - one["drop"]
    if P <= 0:
        raise Problem("solids_pressure", needed=round(one["drop"] / 1e5, 2))
    low, high = carrier.separated(th, feed, part, (water, 1 - water), P)
    main = max(part.values(), key=lambda s: s["mass_flow"])
    return {"underflow": low, "overflow": high}, {
        "cut_size": q(cut(main), "m"), "pressure_drop": q(one["drop"], "Pa"), "sharpness": q(one["sharpness"], "1"), "liquid_to_underflow": q(water, "1"),
        "collection_efficiency": q(particles.mass(under) / particles.mass(part), "1"), "solids_volume_fraction": q(phi, "1"),
        SOLIDS: {"underflow": under, "overflow": over}}


# ---------------------------------------------------------------------- centrifuge (T441)

def sedimenting_centrifuge(u, v, inlets, outs, th, fs, solids):
    feed, part = inlets["in"], solids.get("in", {})
    liquid, volume = _slurry(th, feed, part)
    carrier.densest(part, liquid["density"])
    inner, outer, omega = v["inner_radius"], v["outer_radius"], 2 * math.pi * v["rotation_speed"]
    if inner >= outer:
        raise Problem("centrifuge_radii")
    flow = (liquid["volumetric_flow"] + volume) / v["count"]
    rate = lambda s: omega**2 * (s["density"] - liquid["density"]) / (18 * liquid["viscosity"])  # noqa: E731 — k = rate d²
    results = {}
    if v["bowl"] == "tubular":
        if v["bowl_length"] is None:
            raise Problem("missing_spec", spec="bowl_length")
        held = math.pi * (outer**2 - inner**2) * v["bowl_length"]
        sigma = omega**2 * held / (G * math.log(outer / inner))
        grade = lambda d, s: -math.expm1(-2 * rate(s) * d * d * held / flow) / (1 - (inner / outer) ** 2)  # noqa: E731
        results["residence_time"] = q(held / flow, "s")
    else:
        for name in ("discs", "disc_angle"):
            if v[name] is None:
                raise Problem("missing_spec", spec=name)
        sigma = 2 * math.pi * v["discs"] * omega**2 * (outer**3 - inner**3) / (3 * G * math.tan(v["disc_angle"]))
        grade = lambda d, s: (d / smallest(s)) ** 2  # noqa: E731

    def smallest(s: dict) -> float:
        """Smallest size that is caught whole: its settling velocity in gravity is Q/Σ."""
        return math.sqrt(flow / sigma * 18 * liquid["viscosity"] / (G * (s["density"] - liquid["density"])))

    cake, passed = particles.split(part, grade)
    dry = particles.mass(cake)
    share = v["cake_liquid_ratio"] * dry / liquid["mass_flow"]
    if share > 1:
        raise Problem("solids_liquid_short")
    leaving = liquid["mass_flow"] * (1 - share) + particles.mass(passed)
    power = omega**2 * (leaving * inner**2 + (liquid["mass_flow"] * share + dry) * outer**2)
    wet, clear = carrier.separated(th, feed, part, (share, 1 - share), feed.P, power)
    main = max(part.values(), key=lambda s: s["mass_flow"])
    return {"cake": wet, "centrate": clear}, {
        "power": q(power, "W"), "sigma_area": q(sigma * v["count"], "m2"), "critical_size": q(smallest(main), "m"), "acceleration_ratio": q(omega**2 * outer / G, "1"),
        "collection_efficiency": q(dry / particles.mass(part), "1"), **results, SOLIDS: {"cake": cake, "centrate": passed}}


# ---------------------------------------------------------------------- thickener (T447)

def thickener_area(solids: float, rows: list[dict[str, float]], feed: float, underflow: float) -> tuple[float, float]:
    """(area, concentration that sets it) for a solids flow [kg/s] and settling velocities by concentration [kg/m³]."""
    found = [(solids * (1 / r["concentration"] - 1 / underflow) / r["velocity"], r["concentration"])
             for r in rows if feed * (1 - 1e-9) <= r["concentration"] < underflow and r["velocity"] > 0]
    if not found:
        raise Problem("thickener_table_range", low=round(feed, 1), high=round(underflow, 1))
    return max(found)


def thickener(u, v, inlets, outs, th, fs, solids):
    feed, part = inlets["in"], solids.get("in", {})
    liquid, volume = _slurry(th, feed, part)
    rows = particles.table(v["settling"], ("concentration", "velocity"), "thickener_table")
    dry = particles.mass(part)
    entering, leaving = dry / (liquid["volumetric_flow"] + volume), v["underflow_concentration"]
    if leaving <= entering:
        raise Problem("thickener_underflow", feed=round(entering, 1))
    held = dry / leaving - volume  # volume of liquid that goes with the solids
    if held <= 0:
        raise Problem("thickener_too_thick", high=round(dry / volume))
    if rows[0]["concentration"] < entering < rows[-1]["concentration"]:  # the feed itself is one of the layers
        rows = sorted([*rows, {"concentration": entering, "velocity": _velocity(rows, entering)}], key=lambda r: r["concentration"])
    area, limiting = thickener_area(dry, rows, entering, leaving)
    issues = [] if rows[0]["concentration"] <= entering * 1.001 and rows[-1]["concentration"] >= 0.8 * leaving else [warning("thickener_table_gap", u.id)]
    needed = area * v["area_factor"]
    share = held / liquid["volumetric_flow"]
    results = {"thickener_area": q(needed, "m2"), "equipment_diameter": q(math.sqrt(4 * needed / math.pi), "m"), "limiting_concentration": q(limiting, "kg/m3"), "liquid_to_underflow": q(share, "1"),
               "solids_flux": q(dry / needed, "kg/m2/s")}
    if v["thickener_diameter"] is not None:
        load = needed / (math.pi / 4 * v["thickener_diameter"] ** 2)
        results |= {"equipment_diameter": q(v["thickener_diameter"], "m"), "area_used": q(load, "1")}
        if load > 1:
            issues.append(warning("thickener_overloaded", u.id, percent=round(100 * load)))
    low, high = carrier.separated(th, feed, part, (share, 1 - share), feed.P)
    return {"underflow": low, "overflow": high}, {**results, SOLIDS: {"underflow": part}, WARNINGS: issues}


def _velocity(rows: list[dict[str, float]], c: float) -> float:
    for a, b in zip(rows, rows[1:]):
        if c <= b["concentration"]:
            return a["velocity"] + (b["velocity"] - a["velocity"]) * (c - a["concentration"]) / (b["concentration"] - a["concentration"])
    return rows[-1]["velocity"]


# ---------------------------------------------------------------------- washing (T448)

def washing_thickeners(u, v, inlets, outs, th, fs, solids):
    import numpy as np

    feed, wash = inlets["in"], inlets["wash_in"]
    part, extra = solids.get("in", {}), solids.get("wash_in", {})
    if extra:
        raise Problem("washing_clear_liquid")
    carrier.need_solids(part)
    liquid, water = carrier.fluid(th, feed, "liquid"), carrier.fluid(th, wash, "liquid")
    dry, n = particles.mass(part), int(v["wash_stages"])
    held = v["underflow_liquid_ratio"] * dry
    over = liquid["mass_flow"] + water["mass_flow"] - held  # overflow of the first stage
    if over <= 0 or (n > 1 and water["mass_flow"] <= 0):
        raise Problem("solids_liquid_short")
    # stage k mixes the underflow of k − 1 with the overflow of k + 1; every overflow but the first has the flow of the wash liquid
    A, b_feed, b_wash = np.zeros((n, n)), np.zeros(n), np.zeros(n)
    for k in range(n):
        A[k, k] = held + (over if k == 0 else water["mass_flow"])
        if k:
            A[k, k - 1] = -held
        if k < n - 1:
            A[k, k + 1] = -water["mass_flow"]
    b_feed[0], b_wash[-1] = 1.0, 1.0
    from_feed, from_wash = np.linalg.solve(A, b_feed), np.linalg.solve(A, b_wash)  # share of each inlet per kg of liquid in the stage
    entering = [feed.F * z for z in feed.zs]
    washing = [wash.F * z for z in wash.zs]
    under = [held * (float(from_feed[-1]) * a + float(from_wash[-1]) * b) for a, b in zip(entering, washing)]
    above = [max(a + b - c, 0.0) for a, b, c in zip(entering, washing, under)]
    C = carrier.capacity(part) or 0.0
    energy = carrier.heat(feed, wash) + C * (feed.T - carrier.T0)
    split = [([x / sum(flows) for x in flows], sum(flows)) if sum(flows) > 0 else (None, 0.0) for flows in (under, above)]
    low, high = carrier.balanced(th, split, min(feed.P, wash.P), energy, C, feed.T)
    left = held * float(from_feed[-1])
    return {"underflow": low, "overflow": high}, {
        "washed_out": q(1 - left, "1"), "wash_ratio": q(water["mass_flow"] / held, "1"), "liquid_to_underflow": q(held / (liquid["mass_flow"] + water["mass_flow"]), "1"),
        SOLIDS: {"underflow": part}}
