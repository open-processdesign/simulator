"""Shell side of a shell-and-tube exchanger by the Bell–Delaware method, with vibration checks (T208).

`shell_tube(request)` works on its own, without a flowsheet (SI):

    {"geometry": {"shell_inner_diameter", "tube_outer_diameter", "tube_inner_diameter", "tube_count",
                  "tube_length", "pitch", "layout": "triangular" | "square", "baffle_spacing",
                  "baffle_cut": 0.25, "bundle_clearance": 0.015, "shell_baffle_clearance"?,
                  "tube_baffle_clearance"?, "seal_strips": 0},
     "shell_fluid": {"mass_flow", "density", "viscosity", "heat_capacity", "conductivity"},
     "tube_fluid_density": 1000,
     "tube_material": {"modulus": 2.0e11, "density": 7850, "kind": "CS" | "aluminium"},
     "damping_ratio": 0.01, "connors_constant": 3.0, "strouhal": 0.2, "instability_margin": 0.5}

Leakage and bypass geometry, after Taborek, Heat Exchanger Design Handbook (1983) §3.3.5, also in
Serth, *Process Heat Transfer* (2007) ch. 6 and Sinnott §12.9.5:
- θ_ds = 2 acos(1 − 2B_c), θ_ctl = 2 acos(D_s(1 − 2B_c)/D_ctl), D_ctl = D_otl − d_o;
  F_w = θ_ctl/2π − sin θ_ctl/2π, F_c = 1 − 2F_w.
- S_m = L_b [(D_s − D_otl) + D_ctl (p − d_o)/p] for 30° and 90° layouts.
- S_tb = π/4 [(d_o + δ_tb)² − d_o²] N_t (1 − F_w); S_sb = π D_s (δ_sb/2)(1 − θ_ds/2π);
  S_b = L_b (D_s − D_otl); F_sbp = S_b/S_m.
- N_tcc = D_s(1 − 2B_c)/p_p and N_tcw = 0.8 (B_c D_s − (D_s − D_ctl)/2)/p_p, with p_p the pitch
  along the flow (p√3/2 triangular, p square).
- Window: S_w = D_s²/8 (θ_ds − sin θ_ds) − N_t F_w π d_o²/4, D_w = 4S_w/(π d_o N_t F_w + D_s θ_ds/2).

Default clearances: shell to baffle from the TEMA table (9th ed., RCB-4.3) as tabulated in `ht`
(`shell_clearance`); tube to baffle hole from TEMA RCB-4.2 (`ht.hx.D_baffle_holes`) for an unsupported
length of two baffle spacings; bundle to shell 15 mm, a fixed tubesheet in Sinnott fig. 12.10.

Heat transfer: Žukauskas ideal bank (`ht`) times J_c J_l J_b J_r (`ht`, Bell's charts); equal baffle
spacing, so J_s = 1. Pressure drop: ideal bank by Žukauskas (`ht.dP_Zukauskas`); Taborek's
R_l = exp(−1.33(1 + r_s) r_lm^p), p = 0.8 − 0.15(1 + r_s), and R_b = exp(−C F_sbp (1 − (2 r_ss)^⅓)),
C = 4.5 below Re 100 and 3.7 above; windows (2 + 0.6 N_tcw) G_w²/2ρ in turbulent flow and
26 μG_w/ρ (N_tcw/(p − d_o) + L_b/D_w²) + G_w²/ρ in laminar flow, G_w = ṁ/√(S_m S_w);
ΔP = (N_b − 1) ΔP_bi R_b R_l + N_b ΔP_w R_l + 2 ΔP_bi (1 + N_tcw/N_tcc) R_b. Nozzles are not included.

Vibration (screening; TEMA section 6 and Pettigrew and Taylor, J. Fluids Struct. 18 (2003) 485):
- Natural frequency of a pinned span, f_n = (π/2L²) √(EI/m); m holds the tube, the tube-side fluid
  and the hydrodynamic mass C_m ρ π d_o²/4, C_m = ((D_e/d)² + 1)/((D_e/d)² − 1) with
  D_e/d = (1 + P/2)P triangular and (1.07 + 0.56 P)P square, P = p/d_o (Blevins, *Flow-Induced
  Vibration*, 2nd ed., 1990). Spans: the baffle spacing for tubes in crossflow, twice
  it for tubes in the windows (supported at every second baffle).
- Fluid-elastic instability (Connors): V_c = K f_n d_o √(2π ζ m / ρ d_o²); a warning when the
  crossflow gap velocity exceeds `instability_margin` × V_c.
- Vortex shedding: f_vs = St V/d_o; a warning when it lies within 20 % of f_n.
- The longest span against TEMA's maximum unsupported length (RCB-4.52, `ht.hx.L_unsupported_max`).
Acoustic resonance of gases is not checked.
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Issue, Severity, Target
from .diagrams import DiagramError, _issue

_G_DEFAULTS = {"layout": "triangular", "baffle_cut": 0.25, "bundle_clearance": 0.015, "seal_strips": 0}
_REQUIRED = ("shell_inner_diameter", "tube_outer_diameter", "tube_inner_diameter", "tube_count", "tube_length", "pitch", "baffle_spacing")
_FLUID = ("mass_flow", "density", "viscosity", "heat_capacity", "conductivity")


def _q(value: float, unit: str) -> dict[str, Any]:
    return {"value": value, "unit": unit}


def _positive(table: dict[str, Any], name: str, where: str) -> float:
    value = table.get(name)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise DiagramError("out_of_range", target=where, spec=name, min=0, max=None)
    return float(value)


def layout(g: dict[str, float]) -> dict[str, float]:
    """Leakage, bypass and window geometry of one baffle compartment (Taborek)."""
    ds, do, pt, lb, bc = g["shell_inner_diameter"], g["tube_outer_diameter"], g["pitch"], g["baffle_spacing"], g["baffle_cut"]
    nt = g["tube_count"]
    otl = ds - g["bundle_clearance"]
    ctl = otl - do
    theta_ds = 2 * math.acos(1 - 2 * bc)
    theta_ctl = 2 * math.acos(min(1.0, ds * (1 - 2 * bc) / ctl))
    fw = theta_ctl / (2 * math.pi) - math.sin(theta_ctl) / (2 * math.pi)
    fc = 1 - 2 * fw
    sm = lb * ((ds - otl) + ctl * (pt - do) / pt)
    stb = math.pi / 4 * ((do + g["tube_baffle_clearance"]) ** 2 - do ** 2) * nt * (1 - fw)
    ssb = math.pi * ds * g["shell_baffle_clearance"] / 2 * (1 - theta_ds / (2 * math.pi))
    sb = lb * (ds - otl)
    pp = pt * math.sqrt(3) / 2 if g["layout"] == "triangular" else pt
    ntcc = ds * (1 - 2 * bc) / pp
    ntcw = 0.8 * (bc * ds - (ds - ctl) / 2) / pp
    sw = ds ** 2 / 8 * (theta_ds - math.sin(theta_ds)) - nt * fw * math.pi * do ** 2 / 4
    dw = 4 * sw / (math.pi * do * nt * fw + ds * theta_ds / 2)
    baffles = max(int(round(g["tube_length"] / lb)) - 1, 1)
    return {"outer_tube_limit": otl, "window_tube_fraction": fw, "crossflow_tube_fraction": fc, "crossflow_area": sm,
            "tube_leakage_area": stb, "shell_leakage_area": ssb, "bypass_area": sb, "bundle_bypass_fraction": sb / sm,
            "crossflow_rows": ntcc, "window_rows": ntcw, "window_area": sw, "window_diameter": dw, "baffles": float(baffles),
            "flow_pitch": pp}


def _shell(g: dict[str, float], f: dict[str, float], geo: dict[str, float]) -> dict[str, float]:
    from ht.conv_tube_bank import (Nu_Zukauskas_Bejan, baffle_correction_Bell, baffle_leakage_Bell, bundle_bypassing_Bell,
                                   dP_Zukauskas, laminar_correction_Bell)

    do, pt = g["tube_outer_diameter"], g["pitch"]
    sm = geo["crossflow_area"]
    velocity = f["mass_flow"] / (f["density"] * sm)
    re = f["density"] * velocity * do / f["viscosity"]
    pr = f["heat_capacity"] * f["viscosity"] / f["conductivity"]
    rows = max(int(round(geo["crossflow_rows"])), 1)
    total_rows = max(int(round((geo["crossflow_rows"] + geo["window_rows"]) * (geo["baffles"] + 1))), rows)
    h_ideal = Nu_Zukauskas_Bejan(re, pr, rows, geo["flow_pitch"], pt) * f["conductivity"] / do
    jc = baffle_correction_Bell(geo["crossflow_tube_fraction"])
    ratio = g["seal_strips"] / geo["crossflow_rows"]
    jb = bundle_bypassing_Bell(geo["bundle_bypass_fraction"], int(g["seal_strips"]), rows, laminar=re < 100) \
        if geo["bundle_bypass_fraction"] > 0 else 1.0
    jr = laminar_correction_Bell(re, total_rows)
    leak = geo["shell_leakage_area"] + geo["tube_leakage_area"]
    jl = baffle_leakage_Bell(geo["shell_leakage_area"], geo["tube_leakage_area"], sm) if leak > 0 else 1.0
    rs = geo["shell_leakage_area"] / leak if leak > 0 else 0.0
    rlm = leak / sm
    rl = math.exp(-1.33 * (1 + rs) * rlm ** (0.8 - 0.15 * (1 + rs))) if rlm > 0 else 1.0
    rb = math.exp(-(4.5 if re < 100 else 3.7) * geo["bundle_bypass_fraction"] * (1 - (2 * ratio) ** (1 / 3))) if ratio < 0.5 else 1.0
    bank = dP_Zukauskas(re, rows, pt, geo["flow_pitch"], do, f["density"], velocity)
    gw = f["mass_flow"] / math.sqrt(sm * geo["window_area"])
    if re >= 100:
        window = (2 + 0.6 * geo["window_rows"]) * gw ** 2 / (2 * f["density"])
    else:
        window = 26 * f["viscosity"] * gw / f["density"] * (geo["window_rows"] / (pt - do) + g["baffle_spacing"] / geo["window_diameter"] ** 2) \
            + gw ** 2 / f["density"]
    nb = geo["baffles"]
    crossflow = (nb - 1) * bank * rb * rl
    windows = nb * window * rl
    ends = 2 * bank * (1 + geo["window_rows"] / geo["crossflow_rows"]) * rb
    return {"velocity": velocity, "reynolds": re, "prandtl": pr, "ideal_h": h_ideal, "jc": jc, "jl": jl, "jb": jb, "jr": jr,
            "h": h_ideal * jc * jl * jb * jr, "rl": rl, "rb": rb, "ideal_bank_drop": bank, "crossflow_drop": crossflow,
            "window_drop": windows, "end_drop": ends, "pressure_drop": crossflow + windows + ends}


def added_mass(pitch_ratio: float, layout_: str) -> float:
    """Hydrodynamic mass coefficient of a tube in a bank (Blevins)."""
    de = (1 + 0.5 * pitch_ratio) * pitch_ratio if layout_ == "triangular" else (1.07 + 0.56 * pitch_ratio) * pitch_ratio
    return (de ** 2 + 1) / (de ** 2 - 1)


def vibration(g: dict[str, float], f: dict[str, float], velocity: float, request: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, float]]:
    from ht.hx import L_unsupported_max

    do, di = g["tube_outer_diameter"], g["tube_inner_diameter"]
    material = request.get("tube_material") or {}
    modulus, rho_t = material.get("modulus", 2.0e11), material.get("density", 7850.0)
    kind = material.get("kind", "CS")
    if kind not in ("CS", "aluminium"):
        raise DiagramError("invalid_option", target="shell_tube", option="tube_material")
    rho_in = request.get("tube_fluid_density", 1000.0)
    zeta, k, st = request.get("damping_ratio", 0.01), request.get("connors_constant", 3.0), request.get("strouhal", 0.2)
    margin = request.get("instability_margin", 0.5)
    for name, value in (("modulus", modulus), ("density", rho_t), ("tube_fluid_density", rho_in), ("damping_ratio", zeta),
                        ("connors_constant", k), ("strouhal", st), ("instability_margin", margin)):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not value > 0:
            raise DiagramError("out_of_range", target="shell_tube", spec=name, min=0, max=None)
    cm = added_mass(g["pitch"] / do, g["layout"])
    mass = rho_t * math.pi / 4 * (do ** 2 - di ** 2) + rho_in * math.pi / 4 * di ** 2 + cm * f["density"] * math.pi / 4 * do ** 2
    inertia = math.pi / 64 * (do ** 4 - di ** 4)
    rows = []
    for name, span in (("crossflow", g["baffle_spacing"]), ("window", 2 * g["baffle_spacing"])):
        fn = math.pi / (2 * span ** 2) * math.sqrt(modulus * inertia / mass)
        critical = k * fn * do * math.sqrt(2 * math.pi * zeta * mass / (f["density"] * do ** 2))
        shedding = st * velocity / do
        rows.append({"span": name, "length": _q(span, "m"), "natural_frequency": _q(fn, "Hz"), "critical_velocity": _q(critical, "m/s"),
                     "velocity_ratio": _q(velocity / critical, "1"), "shedding_frequency": _q(shedding, "Hz"),
                     "frequency_ratio": _q(shedding / fn, "1")})
    return rows, {"added_mass": cm, "mass_per_length": mass, "max_span": L_unsupported_max(do, kind), "margin": margin}


def _calculate(request: dict[str, Any]) -> dict[str, Any]:
    from ht.hx import D_baffle_holes, shell_clearance

    raw = request.get("geometry")
    if not isinstance(raw, dict):
        raise DiagramError("invalid_option", target="shell_tube", option="geometry")
    g: dict[str, Any] = {**_G_DEFAULTS, **raw}
    for name in _REQUIRED:
        g[name] = _positive(g, name, "geometry")
    if g["layout"] not in ("triangular", "square"):
        raise DiagramError("invalid_option", target="shell_tube", option="layout")
    if not 0.1 <= g["baffle_cut"] <= 0.45:
        raise DiagramError("out_of_range", target="geometry", spec="baffle_cut", min=0.1, max=0.45)
    if g["tube_inner_diameter"] >= g["tube_outer_diameter"]:
        raise DiagramError("out_of_range", target="geometry", spec="tube_inner_diameter", min=0, max=g["tube_outer_diameter"])
    if g["pitch"] <= g["tube_outer_diameter"]:
        raise DiagramError("out_of_range", target="geometry", spec="pitch", min=g["tube_outer_diameter"], max=None)
    if not 0 <= g["bundle_clearance"] < 0.5 * g["shell_inner_diameter"]:
        raise DiagramError("out_of_range", target="geometry", spec="bundle_clearance", min=0, max=0.5 * g["shell_inner_diameter"])
    if g["baffle_spacing"] >= g["tube_length"]:
        raise DiagramError("out_of_range", target="geometry", spec="baffle_spacing", min=0, max=g["tube_length"])
    if not isinstance(g["seal_strips"], (int, float)) or g["seal_strips"] < 0 or g["seal_strips"] != int(g["seal_strips"]):
        raise DiagramError("out_of_range", target="geometry", spec="seal_strips", min=0, max=None)
    defaults = []
    if g.get("shell_baffle_clearance") is None:
        g["shell_baffle_clearance"] = shell_clearance(DShell=g["shell_inner_diameter"])
        defaults.append("shell_baffle_clearance")
    if g.get("tube_baffle_clearance") is None:
        g["tube_baffle_clearance"] = D_baffle_holes(g["tube_outer_diameter"], 2 * g["baffle_spacing"]) - g["tube_outer_diameter"]
        defaults.append("tube_baffle_clearance")
    for name in ("shell_baffle_clearance", "tube_baffle_clearance"):
        if isinstance(g[name], bool) or not isinstance(g[name], (int, float)) or g[name] < 0:
            raise DiagramError("out_of_range", target="geometry", spec=name, min=0, max=None)
    fluid = request.get("shell_fluid")
    if not isinstance(fluid, dict):
        raise DiagramError("invalid_option", target="shell_tube", option="shell_fluid")
    f = {name: _positive(fluid, name, "shell_fluid") for name in _FLUID}

    geo = layout(g)
    if geo["crossflow_rows"] <= 0 or geo["window_area"] <= 0 or geo["crossflow_tube_fraction"] <= 0:
        raise DiagramError("out_of_range", target="geometry", spec="baffle_cut", min=0.1, max=0.45)
    shell = _shell(g, f, geo)
    spans, extra = vibration(g, f, shell["velocity"], request)
    issues: list[Issue] = []

    def warn(code: str, **params: Any) -> None:
        issues.append(Issue(Severity.WARNING, code, f"issues.{code}", Target("unit", "shell_tube"), {"target": "shell_tube", **params}))

    if 2 * g["baffle_spacing"] > extra["max_span"]:
        warn("tube_span_too_long", span=f"{2 * g['baffle_spacing']:.3g} m", limit=f"{extra['max_span']:.3g} m")
    if any(r["velocity_ratio"]["value"] > extra["margin"] for r in spans):
        warn("fluidelastic_instability")
    if any(0.8 <= r["frequency_ratio"]["value"] <= 1.2 for r in spans):
        warn("vortex_shedding_resonance")
    if geo["bundle_bypass_fraction"] > 0.1 and g["seal_strips"] == 0:
        warn("bundle_bypass_no_seal_strips")

    bell = {"crossflow_area": geo["crossflow_area"], "crossflow_tube_fraction": geo["crossflow_tube_fraction"],
            "shell_leakage_area": geo["shell_leakage_area"], "tube_leakage_area": geo["tube_leakage_area"],
            "bundle_bypass_fraction": geo["bundle_bypass_fraction"], "seal_strips": int(g["seal_strips"]),
            "crossflow_rows": max(int(round(geo["crossflow_rows"])), 1),
            "total_rows": max(int(round((geo["crossflow_rows"] + geo["window_rows"]) * (geo["baffles"] + 1))), max(int(round(geo["crossflow_rows"])), 1))}
    units = {"outer_tube_limit": "m", "crossflow_area": "m2", "tube_leakage_area": "m2", "shell_leakage_area": "m2", "bypass_area": "m2",
             "window_area": "m2", "window_diameter": "m", "flow_pitch": "m", "velocity": "m/s", "ideal_h": "W/m2/K", "h": "W/m2/K",
             "ideal_bank_drop": "Pa", "crossflow_drop": "Pa", "window_drop": "Pa", "end_drop": "Pa", "pressure_drop": "Pa"}
    values = {k: _q(v, units.get(k, "1")) for k, v in {**geo, **shell}.items()}
    values.update({"shell_baffle_clearance": _q(g["shell_baffle_clearance"], "m"), "tube_baffle_clearance": _q(g["tube_baffle_clearance"], "m"),
                   "added_mass": _q(extra["added_mass"], "1"), "mass_per_length": _q(extra["mass_per_length"], "kg/m"),
                   "max_span": _q(extra["max_span"], "m")})
    return {"ok": True, "values": values, "shell_tube": {"spans": spans, "bell": bell, "defaults": defaults}, "issues": issues}


def shell_tube(request: dict[str, Any]) -> dict[str, Any]:
    """Bell–Delaware shell side and vibration screening; never raises for bad input."""
    try:
        return _calculate(request)
    except DiagramError as exc:
        code, params = exc.code, exc.params
    except ValueError as exc:
        code, params = "unknown_component_data", {"detail": str(exc)}
    return {"ok": False, "values": {}, "shell_tube": {"spans": [], "bell": {}, "defaults": []}, "issues": [_issue(Severity.ERROR, code, **params)]}
