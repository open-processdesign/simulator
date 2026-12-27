"""Tray and packing hydraulics of a solved rigorous column (T156).

`hydraulics(doc, request)` reads the stage profile in the results and calculates densities,
surface tension and viscosity with the document's property method. Requests (SI, defaults shown):

    {"unit", "internals": "trays", "diameter"?, "tray_spacing": 0.6, "weir_height": 0.05,
     "hole_diameter": 0.005, "hole_area_fraction": 0.10, "downcomer_area_fraction": 0.12,
     "tray_efficiency": 0.7, "foaming_factor": 1.0, "flooding_target": 0.8}
    {"unit", "internals": "packing", "diameter"?, "hetp": 0.5, "specific_area", "voidage",
     "c1", "c2", "c3", "flooding_target": 0.7,
     "height_from": "hetp" | "rates"; with rates "packing_size", "critical_tension", "light"?, "heavy"?}

With `height_from` = "rates" the height of every ideal stage comes from mass transfer between a light
and a heavy component (mass_transfer.py) instead of `hetp`. Without names they are the main component
of the vapour at the top and of the liquid at the bottom.

Without a diameter, the smallest one that keeps every stage at the flooding target is used.

Sieve trays with one pass:
- entrainment flooding: Fair's chart in the form of Lygeros and Magoulas (Hydrocarbon Process.
  65(12) (1986) 43): C = 0.0105 + 8.127e-4 S^0.755 exp(−1.463 F_LV^0.842), m/s with S in mm,
  times (σ/20 mN/m)^0.2, on the net area (section less one downcomer). Below 10 % holes the
  coefficient falls by 5 φ + 0.5 (Perry). Same numbers in BioSTEAM, `column_design.py`, after Perry;
- weeping, pressure drop and downcomer backup: Sinnott, *Chemical Engineering Design*, ch. 11,
  compared with NPTEL course 103103027, module 7 (eqs. 7.3–7.12) and Souza et al., "Globally
  optimal distillation tray design" (2022), eqs. 66–72;
- weep constant: K2 = 23.48 + 1.66 ln(depth in mm), the fit of Ogboja and Kuye (1990) in Souza et
  al.; it gives the K2 that NPTEL reads from the chart;
- orifice coefficient for a plate as thick as the holes are wide: 0.88 at 15 % holes (NPTEL),
  changing by 0.777 per unit of hole share (Ogboja and Kuye).

Tray layout (T211), Sinnott ch. 11: segmental downcomers of the chosen share of the section; weir
length and downcomer width from the chord; a calming zone of `calming_zone` (50 mm) along each
weir is not perforated; holes on a triangular pitch, A_h/A_p = 0.907 (d_h/l_p)², which should lie
between 2.5 and 5 hole diameters; downcomer residence time A_d h_bc ρ_L / L_w of at least 3 s.

Packing: Stichlmair, Bravo and Fair (Gas Sep. Purif. 3 (1989) 19) as implemented in `fluids`.
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Issue, Severity, Target
from .diagrams import DiagramError, _column, _issue, _number
from .models import Flowsheet, load

_G = 9.80665
# Share of supercritical components, mol/mol, that the surface tension of a liquid leaves out (D771).
_DISSOLVED = 0.10
_TRAYS = {"tray_spacing": (0.6, 0.15, 1.5), "weir_height": (0.05, 0.0, 0.15), "hole_diameter": (0.005, 0.0, 0.0254),
          "hole_area_fraction": (0.10, 0.0, 0.2), "downcomer_area_fraction": (0.12, 0.0, 0.3), "tray_efficiency": (0.7, 0.0, 1.0),
          "foaming_factor": (1.0, 0.0, 1.0), "flooding_target": (0.8, 0.0, 1.0), "calming_zone": (0.05, 0.0, 0.2)}
_PACKING = {"hetp": (0.5, 0.0, 5.0), "specific_area": (None, 0.0, 2000.0), "voidage": (None, 0.0, 0.999),
            "c1": (None, 0.0, 1000.0), "c2": (None, 0.0, 1000.0), "c3": (None, 0.0, 1000.0), "flooding_target": (0.7, 0.0, 1.0)}


def flooding_coefficient(spacing: float, flow_parameter: float, tension: float) -> float:
    """Souders–Brown coefficient at entrainment flooding, m/s; spacing in m, surface tension in N/m."""
    chart = 0.0105 + 8.127e-4 * (1000 * spacing) ** 0.755 * math.exp(-1.463 * flow_parameter ** 0.842)
    return chart * (1000 * tension / 20) ** 0.2


def weep_constant(depth: float) -> float:
    """K2 of the weep-point equation for a depth of clear liquid (weir height plus crest) in m."""
    return 23.48 + 1.66 * math.log(1000 * depth)


def orifice_coefficient(hole_share: float) -> float:
    """Of the dry tray, for a hole area as a share of the active area."""
    return 0.88 + 0.777 * (hole_share - 0.15)


def weir_length(downcomer: float) -> float:
    """Weir length over column diameter for a segmental downcomer of this share of the section."""
    from scipy.optimize import brentq

    angle = brentq(lambda a: (a - math.sin(a)) / (2 * math.pi) - downcomer, 1e-6, math.pi)
    return math.sin(angle / 2)


def _settings(request: dict[str, Any], table: dict[str, tuple[float | None, float, float]]) -> dict[str, float]:
    out = {}
    for name, (default, low, high) in table.items():
        given = request.get(name)
        if given is None and default is not None:
            out[name] = default
            continue
        value = _number(request, name)
        if not low <= value <= high:
            raise DiagramError("out_of_range", target=name, spec=name, min=low, max=high)
        out[name] = value
    return out


def surface_tension(th: Any, T: float, P: float, x: list[float]) -> float | None:
    """Surface tension of a liquid, N/m, leaving out up to _DISSOLVED of near- and supercritical components.

    Surface tension vanishes at the critical temperature and its data end just below, so the mixing
    rule gives no number even for a millionth of such a component, like propane in a hot pentane bottom.
    A component that lacks data farther below its critical temperature is never left out.
    """
    mixture = th.props.SurfaceTensionMixture
    kept = [i for i, (pure, Tc) in enumerate(zip(mixture.SurfaceTensions, th.constants.Tcs))
            if T < 0.95 * Tc or T < Tc and pure(T) is not None]
    left = sum(x[i] for i in kept)
    if len(kept) < len(x) and 1 - left <= _DISSOLVED:
        from thermo.interface import SurfaceTensionMixture

        x = [x[i] / left for i in kept]
        method = mixture.method
        mixture = SurfaceTensionMixture(
            load_data=False, **{name: [getattr(mixture, name)[i] for i in kept]
                                for name in ("MWs", "Tbs", "Tcs", "CASs", "SurfaceTensions", "VolumeLiquids")})
        mixture.method = method
    masses = [z * m for z, m in zip(x, mixture.MWs)]
    return mixture.mixture_property(T, P, x, [m / sum(masses) for m in masses])


def phase_row(fs: Flowsheet, th: Any, T: float, P: float, x: list[float], y: list[float], liquid: float, vapor: float) -> dict[str, Any]:
    """Mass flows and properties of a liquid and a vapour that pass each other; flows in mol/s."""
    masses = [m / 1000 for m in th.constants.MWs]
    mx, my = (sum(z * m for z, m in zip(zs, masses)) for zs in (x, y))
    density = mx / th.liquid_molar_volume(x, T, P)
    wx, wy = ([z * m / total for z, m in zip(zs, masses)] for zs, total in ((x, mx), (y, my)))
    row = {"liquid": liquid * mx, "vapor": vapor * my,
           "rho_l": density, "rho_v": my / th.flasher.gas.to(T=T, P=P, zs=y).V(),
           "sigma": surface_tension(th, T, P, x),
           "mu_v": th.props.ViscosityGasMixture.mixture_property(T, P, y, wy)}
    mu_l = th.props.ViscosityLiquidMixture.mixture_property(T, P, x, wx)
    if not all(math.isfinite(v) and v >= 0 for v in row.values()) or row["rho_l"] <= row["rho_v"] or not row["sigma"]:
        raise ValueError("invalid property")
    return {**row, "T": T, "P": P, "x": x, "y": y, "mass_l": mx, "mass_v": my, "mu_l": mu_l}


def _stages(fs: Flowsheet, results: dict[str, Any], unit: str) -> list[dict[str, Any]]:
    """Mass flows and properties on each stage between condenser and reboiler."""
    from .adapters.reference import _Thermo

    profile = (results.get("profiles") or {}).get(unit)
    P = ((results.get("units") or {}).get(unit) or {}).get("pressure", {}).get("value")
    if not results.get("converged") or profile is None or P is None or "liquid_flow" not in profile["series"]:
        raise DiagramError("hydraulics_need_results", unit=unit)
    series = {k: v["values"] for k, v in profile["series"].items()}
    th = _Thermo(fs)
    out = []
    for j in range(1, len(series["temperature"]) - 1):
        x, y = ([max(series[f"{p}_{cid}"][j], 0.0) for cid in th.ids] for p in "xy")
        x, y = [v / sum(x) for v in x], [v / sum(y) for v in y]
        try:
            row = phase_row(fs, th, series["temperature"][j], P, x, y, series["liquid_flow"][j], series["vapor_flow"][j])
        except Exception as exc:  # noqa: BLE001 — any missing property stops the calculation
            raise DiagramError("hydraulics_properties", stage=j + 1) from exc
        out.append({"stage": j + 1.0, **row})
    if not out:
        raise DiagramError("hydraulics_need_results", unit=unit)
    return out


def _trays(stages: list[dict[str, float]], s: dict[str, float], diameter: float | None) -> tuple[float, dict[str, Any], dict[str, Any], set[str]]:
    net, active = 1 - s["downcomer_area_fraction"], 1 - 2 * s["downcomer_area_fraction"]
    if active <= 0:
        raise DiagramError("out_of_range", target="downcomer_area_fraction", spec="downcomer_area_fraction", min=0, max=0.5)
    # Vapour velocity at flooding on the net area; its share gives the diameter directly.
    parameter = [r["liquid"] / r["vapor"] * math.sqrt(r["rho_v"] / r["rho_l"]) for r in stages]
    holes = min(1.0, 5 * s["hole_area_fraction"] + 0.5)
    limit = [s["foaming_factor"] * holes * flooding_coefficient(s["tray_spacing"], f, r["sigma"])
             * math.sqrt((r["rho_l"] - r["rho_v"]) / r["rho_v"]) for f, r in zip(parameter, stages)]
    area_at_flood = [r["vapor"] / r["rho_v"] / u / net for r, u in zip(stages, limit)]
    if diameter is None:
        diameter = math.sqrt(4 * max(area_at_flood) / s["flooding_target"] / math.pi)
    area = math.pi / 4 * diameter ** 2
    weir = weir_length(s["downcomer_area_fraction"]) * diameter
    hole_area = s["hole_area_fraction"] * active * area
    columns: dict[str, list[float]] = {k: [] for k in ("flooding", "weeping", "pressure_drop", "downcomer_backup")}
    for r, need in zip(stages, area_at_flood):
        hole_velocity = r["vapor"] / r["rho_v"] / hole_area
        crest = 0.750 * (r["liquid"] / (r["rho_l"] * weir)) ** (2 / 3)  # Francis weir, m of liquid
        clear = s["weir_height"] + crest
        weep = (weep_constant(clear) - 0.90 * (25.4 - 1000 * s["hole_diameter"])) / math.sqrt(r["rho_v"])
        dry = 0.051 * (hole_velocity / orifice_coefficient(s["hole_area_fraction"])) ** 2 * r["rho_v"] / r["rho_l"]
        total = dry + clear + 12.5 / r["rho_l"]
        # Clearance under the apron 10 mm below the weir's top edge.
        apron = max(s["weir_height"] - 0.010, 0.010) * weir
        exit_loss = 0.166 * (r["liquid"] / (r["rho_l"] * min(apron, s["downcomer_area_fraction"] * area))) ** 2
        columns["flooding"].append(need / area)
        columns["weeping"].append(weep / hole_velocity)
        columns["pressure_drop"].append(total * r["rho_l"] * _G)
        columns["downcomer_backup"].append((clear + total + exit_loss) / (0.5 * (s["tray_spacing"] + s["weir_height"])))
    warnings = {code for code, bad in (("tray_flooding", max(columns["flooding"]) > 1), ("tray_weeping", max(columns["weeping"]) > 1),
                                       ("downcomer_backup", max(columns["downcomer_backup"]) > 1),
                                       ("tray_flow_parameter", not 0.01 <= min(parameter) <= max(parameter) <= 1)) if bad}
    trays = math.ceil(len(stages) / s["tray_efficiency"] - 1e-9)
    units = {"pressure_drop": "Pa"}
    drop = sum(columns["pressure_drop"]) / len(stages) * trays
    layout, layout_warnings = tray_layout(diameter, s, [r["liquid"] / r["rho_l"] for r in stages],
                                          [b * 0.5 * (s["tray_spacing"] + s["weir_height"]) for b in columns["downcomer_backup"]])
    warnings |= layout_warnings
    return diameter, {"flow_parameter": _column("1", parameter), **{k: _column(units.get(k, "1"), v) for k, v in columns.items()}}, {
        "actual_trays": (float(trays), "1"), "weir_length": (weir, "m"), "pressure_drop": (drop, "Pa"),
        "height": (trays * s["tray_spacing"], "m"), **layout}, warnings


def tray_layout(diameter: float, s: dict[str, float], liquid_volume_flows: list[float],
                backups: list[float]) -> tuple[dict[str, tuple[float, str]], set[str]]:
    """Areas, chord widths, holes and downcomer residence of a one-pass sieve tray (Sinnott ch. 11).

    `backups` are the heights of clear liquid in the downcomer on each stage, m."""
    area = math.pi / 4 * diameter ** 2
    downcomer = s["downcomer_area_fraction"] * area
    active = area - 2 * downcomer
    ratio = weir_length(s["downcomer_area_fraction"])
    weir = ratio * diameter
    # Chord height of the segment: (D/2)(1 − cos(θ/2)), with sin(θ/2) = weir / D.
    width = diameter / 2 * (1 - math.sqrt(1 - ratio ** 2))
    perforated = active - 2 * s["calming_zone"] * weir
    holes = s["hole_area_fraction"] * active
    issues = set()
    if perforated <= holes:
        raise DiagramError("out_of_range", target="calming_zone", spec="calming_zone", min=0, max=None)
    pitch = s["hole_diameter"] * math.sqrt(0.907 * perforated / holes) if s["hole_diameter"] > 0 else 0.0
    if s["hole_diameter"] > 0 and not 2.5 <= pitch / s["hole_diameter"] <= 5.0:
        issues.add("tray_hole_pitch")
    count = holes / (math.pi / 4 * s["hole_diameter"] ** 2) if s["hole_diameter"] > 0 else 0.0
    # Residence time in the downcomer: A_d h_bc / (volume flow of liquid).
    residence = min(downcomer * h / q for h, q in zip(backups, liquid_volume_flows))
    if residence < 3.0:
        issues.add("downcomer_residence")
    return {
        "column_area": (area, "m2"), "active_area": (active, "m2"), "downcomer_area": (downcomer, "m2"),
        "downcomer_width": (width, "m"), "flow_path_length": (diameter - 2 * width, "m"), "weir_ratio": (ratio, "1"),
        "perforated_area": (perforated, "m2"), "hole_area": (holes, "m2"), "hole_count": (math.floor(count), "1"),
        "hole_pitch": (pitch, "m"), "liquid_load": (max(liquid_volume_flows) / weir, "m2/s"),
        "downcomer_residence": (residence, "s"),
    }, issues


def _rate_heights(fs: Flowsheet, stages: list[dict[str, Any]], request: dict[str, Any], diameter: float,
                  specific_area: float) -> tuple[dict[str, list[float]], tuple[str, str]]:
    """Transfer unit heights and HETP of every stage."""
    from .adapters.reference import _Thermo
    from .mass_transfer import _ASSOCIATION, diffusion_volume, stage_height

    size, critical = _number(request, "packing_size"), _number(request, "critical_tension")
    th = _Thermo(fs)
    light = request.get("light") or th.ids[max(range(len(th.ids)), key=lambda i: stages[0]["y"][i])]
    heavy = request.get("heavy") or th.ids[max(range(len(th.ids)), key=lambda i: stages[-1]["x"][i])]
    if light not in th.ids or heavy not in th.ids or light == heavy:
        raise DiagramError("rate_pair")
    pair = []
    for cid in (light, heavy):
        i = th.ids.index(cid)
        volume = diffusion_volume(str(th.cas[i]), th.constants.atomss[i], th.constants.smiless[i])
        if volume is None or not th.constants.Vcs[i]:
            raise DiagramError("rate_diffusion", component=fs.components[i].name)
        pair.append((i, {"mass": th.constants.MWs[i] / 1000, "volume": volume, "critical_volume": th.constants.Vcs[i],
                         "association": _ASSOCIATION.get(str(th.cas[i]), 1.0)}))
    out: dict[str, list[float]] = {}
    for r in stages:
        a, b = ({**data, "x": r["x"][i], "y": r["y"][i]} for i, data in pair)
        if min(a["x"], a["y"], b["x"], b["y"]) <= 0 or not r["mu_l"]:
            raise DiagramError("hydraulics_properties", stage=int(r["stage"]))
        if a["y"] * b["x"] <= b["y"] * a["x"]:
            raise DiagramError("rate_pair")
        for key, value in stage_height(r, (a, b), math.pi / 4 * diameter**2, specific_area, size, critical).items():
            out.setdefault(key, []).append(value)
    return out, (light, heavy)


def _packing(stages: list[dict[str, float]], s: dict[str, float], diameter: float | None) -> tuple[float, dict[str, Any], dict[str, Any], set[str]]:
    from fluids.numerics import UnconvergedError
    from fluids.packed_tower import Stichlmair_flood, Stichlmair_wet
    from scipy.optimize import brentq

    packing = {"voidage": s["voidage"], "specific_area": s["specific_area"], "C1": s["c1"], "C2": s["c2"], "C3": s["c3"]}

    def share(r: dict[str, float], area: float) -> float:
        """Vapour velocity over the flooding velocity at the same liquid load."""
        liquid = r["liquid"] / r["rho_l"] / area
        return r["vapor"] / r["rho_v"] / area / float(Stichlmair_flood(
            Vl=liquid, rhog=r["rho_v"], rhol=r["rho_l"], mug=r["mu_v"], **packing))

    try:
        if diameter is None:
            guess = max(r["vapor"] / r["rho_v"] for r in stages)  # area for 1 m/s
            goal = s["flooding_target"]
            areas = []
            for r in stages:
                low, high = guess, guess
                while share(r, low) < goal:
                    low /= 1.5
                while share(r, high) > goal:
                    high *= 1.5
                areas.append(low if low == high else float(brentq(lambda a, r=r: share(r, a) - goal, low, high, rtol=1e-10)))
            diameter = math.sqrt(4 * max(areas) / math.pi)
        area = math.pi / 4 * diameter ** 2
        flooding = [share(r, area) for r in stages]
        drops: list[float | None] = [float(Stichlmair_wet(
            Vg=r["vapor"] / r["rho_v"] / area, Vl=r["liquid"] / r["rho_l"] / area, rhog=r["rho_v"], rhol=r["rho_l"],
            mug=r["mu_v"], **packing)) if f < 1 else None for r, f in zip(stages, flooding)]
        if not all(math.isfinite(v) and v > 0 for v in flooding + [d for d in drops if d is not None]):
            raise ValueError("no solution")
    except (ArithmeticError, ValueError, RuntimeError, UnconvergedError) as exc:
        raise DiagramError("packing_hydraulics") from exc
    known = [d for d in drops if d is not None]
    totals = {"height": (len(stages) * s["hetp"], "m")}
    if len(known) == len(stages):
        totals["pressure_drop"] = (sum(known) * s["hetp"], "Pa")
    return diameter, {"flooding": _column("1", list(flooding)), "pressure_gradient": _column("Pa/m", drops)}, totals, (
        {"packing_flooding"} if max(flooding) > 1 else set())


def _calculate(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    fs = load({k: v for k, v in doc.items() if k != "results"})
    unit = request.get("unit")
    if not any(u.id == unit and u.type == "distillation_column" for u in fs.units):
        raise DiagramError("hydraulics_column")
    internals = request.get("internals", "trays")
    if internals not in ("trays", "packing"):
        raise DiagramError("invalid_option", target=unit, option="internals")
    source = request.get("height_from", "hetp")
    if source not in ("hetp", "rates"):
        raise DiagramError("invalid_option", target=unit, option="height_from")
    diameter = _number(request, "diameter") if request.get("diameter") is not None else None
    settings = _settings(request, _TRAYS if internals == "trays" else _PACKING)
    stages = _stages(fs, doc.get("results") or {}, str(unit))
    if min(r["vapor"] for r in stages) <= 0:
        raise DiagramError("hydraulics_need_results", unit=unit)
    size, columns, totals, warnings = (_trays if internals == "trays" else _packing)(stages, settings, diameter)
    keys = {}
    if internals == "packing" and source == "rates":
        heights, pair = _rate_heights(fs, stages, request, size, settings["specific_area"])
        columns.update({k: _column("m" if k.endswith("height") or k == "hetp" else "1", list(v)) for k, v in heights.items()})
        height = sum(heights["hetp"])
        totals["height"] = (height, "m")
        totals["mean_hetp"] = (height / len(stages), "m")
        if "pressure_drop" in totals:
            totals["pressure_drop"] = (sum(g * h for g, h in zip(columns["pressure_gradient"]["values"], heights["hetp"])), "Pa")
        keys = {"keys": list(pair)}
    return {
        "ok": True, "unit": unit, "internals": internals, **keys, "sized": diameter is None,
        "columns": {"stage": _column("1", [r["stage"] for r in stages]), **columns,
                    "liquid_density": _column("kg/m3", [r["rho_l"] for r in stages]),
                    "vapor_density": _column("kg/m3", [r["rho_v"] for r in stages]),
                    "surface_tension": _column("N/m", [r["sigma"] for r in stages])},
        "values": {"diameter": {"value": size, "unit": "m"}, **{k: {"value": v, "unit": u} for k, (v, u) in totals.items()}},
        "settings": settings,
        "issues": [Issue(Severity.WARNING, code, f"issues.{code}", Target("unit", str(unit)), {"target": unit}) for code in sorted(warnings)]}


def hydraulics(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Flooding, weeping, pressure drop per stage; never raises for bad input."""
    try:
        return _calculate(doc, request)
    except DiagramError as exc:
        code, params = exc.code, exc.params
    except ValueError as exc:
        code, params = "unknown_component_data", {"detail": str(exc)}
    return {"ok": False, "columns": {}, "values": {}, "issues": [_issue(Severity.ERROR, code, **params)]}
