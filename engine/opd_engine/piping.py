"""Pipe lines: sizes, roughness, fittings and pressure drop (T302, T303, T204, T206).

Data (all through `fluids`, MIT, which cites the originals):

- **Pipe sizes** (T302): nominal size, inside and outside diameter and wall of steel pipe by
  schedule, ASME B36.10M-2004 (welded and seamless wrought steel) and B36.19M-2004 (stainless,
  schedules with S).
- **Roughness** (T302): absolute roughness of 117 surfaces in 22 groups from Idel'chik,
  *Handbook of Hydraulic Resistance*, 4th ed., Begell House, 2007, as tabulated in `fluids`
  (lowest, highest and mean value where the handbook gives them).
- **Fittings** (T303, T206): the 2-K method of Hooper (Chem. Eng. 88(17):96–100, 1981),
  K = K₁/Re + K∞(1 + 1/D[in]), and the 3-K method of Darby (Silverberg and Darby, Chem. Eng.
  106(7):101, 1999; Darby, Chem. Eng. 108(4):127, 2001), K = K₁/Re + Kᵢ(1 + K_d/D[in]^0.3).
  Pipe entrance: sharp-edged 0.57 (Rennels and Hudson, *Pipe Flow*, Wiley, 2012); exit 1.0.

Pressure drop of a line (T204): the line is cut into segments. In each segment the phases follow
from an isenthalpic flash at the segment inlet pressure (kinetic and potential energy are left out
of the energy balance, which is the usual assumption for process lines).

- One phase: Darcy–Weisbach with the Clamond solution of Colebrook's equation, plus ρ g Δz.
  Each segment uses the properties at its middle (midpoint rule), so a gas line converges with
  the square of the segment length.
- Two phases: the correlation chosen, Beggs and Brill (J. Pet. Technol. 25(5):607–617, 1973) by
  default, which includes the inclination and the hydrostatic term. For the other correlations
  the hydrostatic term uses the homogeneous density. Flow regime by Taitel and Dukler (AIChE J.
  22(1):47–55, 1976), meant for horizontal and slightly inclined lines.
- Fittings and the entrance and exit add K ρ v²/2 with the inlet density and velocity (homogeneous
  in two-phase flow, an approximation).
- Erosional velocity of API RP 14E, v_e = C/√ρ_m with C = 100 in field units (1.22 C/√ρ in SI).
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Issue, Severity, Target
from .diagrams import DiagramError, _number

_G = 9.80665
_INCH = 0.0254
STEEL_SCHEDULES = ("5S", "10S", "40S", "80S", "5", "10", "20", "30", "40", "60", "80", "100",
                   "120", "140", "160", "STD", "XS", "XXS")
TWO_PHASE_METHODS = ("Beggs-Brill", "Lockhart_Martinelli", "Friedel", "Muller_Steinhagen_Heck", "Chisholm")
ENTRANCE_SHARP = 0.57
EXIT = 1.0
_MAX_SEGMENTS = 200


def _issue(severity: Severity, code: str, **params: Any) -> Issue:
    return Issue(severity, code, f"issues.{code}", Target("stream", params.get("stream")), params)


# ---------------------------------------------------------------------- data (T302, T303)

def pipe_sizes(schedule: str) -> list[dict[str, float]]:
    """Nominal size [in] and inside, outside diameter and wall [m] of one steel schedule."""
    from fluids.piping import schedule_lookup

    if schedule not in STEEL_SCHEDULES:
        raise DiagramError("invalid_option", target="piping", option="schedule")
    nps, inner, outer, wall = schedule_lookup[schedule]  # diameters and wall in mm
    return [{"nps": float(n), "inner": float(i) / 1000, "outer": float(o) / 1000, "wall": float(w) / 1000}
            for n, i, o, w in zip(nps, inner, outer, wall)]


def pipe_size(nps: float, schedule: str) -> dict[str, float]:
    found = [row for row in pipe_sizes(schedule) if abs(row["nps"] - nps) < 1e-9]
    if not found:
        raise DiagramError("pipe_size_unknown", nps=nps, schedule=schedule)
    return found[0]


def roughness_table() -> list[dict[str, Any]]:
    """Surfaces of Idel'chik's handbook with lowest, highest and mean roughness [m] (None if not given)."""
    from fluids.friction import HHR_roughness_categories

    rows = []
    for group, entries in HHR_roughness_categories.items():
        for name, (low, high, mean) in entries.items():
            rows.append({"group": group, "surface": name, "low": low, "high": high, "mean": mean})
    return rows


def surface_roughness(group: str, surface: str) -> float:
    """Mean roughness of a surface, else the middle of its range."""
    for row in roughness_table():
        if row["group"] == group and row["surface"] == surface:
            if row["mean"] is not None:
                return row["mean"]
            values = [v for v in (row["low"], row["high"]) if v is not None]
            return sum(values) / len(values)
    raise DiagramError("invalid_option", target="piping", option="surface")


def fittings_table() -> list[dict[str, Any]]:
    """Fittings of the 2-K (Hooper) and 3-K (Darby) methods with their constants."""
    from fluids.fittings import Darby, Hooper

    rows = [{"method": "2K", "name": name, "K1": k1, "Kinf": kinf} for name, (k1, kinf) in Hooper.items()]
    rows += [{"method": "3K", "name": name, "K1": k1, "Ki": ki, "Kd": kd} for name, (k1, ki, kd) in Darby.items()]
    return rows


def fitting_k(method: str, name: str, reynolds: float, diameter: float) -> float:
    """Loss coefficient of one fitting at a Reynolds number and inside diameter [m]."""
    from fluids.fittings import Darby, Hooper

    re = max(reynolds, 1.0)
    inches = diameter / _INCH
    if method == "2K" and name in Hooper:
        k1, kinf = Hooper[name]
        return k1 / re + kinf * (1 + 1 / inches)
    if method == "3K" and name in Darby:
        k1, ki, kd = Darby[name]
        return k1 / re + ki * (1 + kd / inches**0.3)
    raise DiagramError("pipe_fitting_unknown", name=name, method=method)


# ---------------------------------------------------------------------- one segment

def _phases(th: Any, zs: list[float], T: float | None, P: float, H: float | None) -> dict[str, Any]:
    """Mass quality and the properties of each phase at a state (SI)."""
    try:
        res = th.flash_raw(zs, T=T, P=P) if H is None else th.flash_raw(zs, P=P, H=H)  # type: ignore[arg-type]
    except Exception as exc:  # noqa: BLE001 — no equilibrium at this state
        raise DiagramError("diagram_no_equilibrium") from exc
    masses = th.constants.MWs
    gas = getattr(res, "gas", None)
    if hasattr(res, "liquids"):
        liquids = list(res.liquids or [])
    else:  # the states of IAPWS-IF97 have one liquid
        liquids = [res.liquid0] if res.liquid0 is not None else []
    VF = float(res.VF) if res.VF is not None else (1.0 if gas is not None and not liquids else 0.0)
    out: dict[str, Any] = {"T": float(res.T), "P": P, "VF": VF, "H": float(res.H())}

    def props(phase: Any, kind: str) -> tuple[float, float, float]:
        mw = sum(z * m for z, m in zip(phase.zs, masses))
        ws = [z * m / mw for z, m in zip(phase.zs, masses)]
        rho = float(phase.rho_mass())
        if kind == "gas":
            mu = th.props.ViscosityGasMixture.mixture_property(out["T"], P, phase.zs, ws)
        else:
            mu = th.props.ViscosityLiquidMixture.mixture_property(out["T"], P, phase.zs, ws)
        if not (mu and math.isfinite(mu) and mu > 0 and math.isfinite(rho) and rho > 0):
            raise DiagramError("pipe_missing_properties")
        return rho, float(mu), mw

    flow_gas = flow_liq = 0.0
    if gas is not None and VF > 1e-9:
        out["rho_g"], out["mu_g"], mw_g = props(gas, "gas")
        flow_gas = VF * mw_g
    if liquids and VF < 1 - 1e-9:
        liquid = liquids[0] if len(liquids) == 1 else res.liquid_bulk
        out["rho_l"], out["mu_l"], mw_l = props(liquid, "liquid")
        flow_liq = (1 - VF) * mw_l
        mw = sum(z * m for z, m in zip(liquid.zs, masses))
        ws = [z * m / mw for z, m in zip(liquid.zs, masses)]
        sigma = th.props.SurfaceTensionMixture.mixture_property(out["T"], P, liquid.zs, ws)
        out["sigma"] = float(sigma) if sigma and math.isfinite(sigma) and sigma > 0 else None
    out["x"] = flow_gas / (flow_gas + flow_liq)  # mass quality
    if out["x"] < 1e-9:
        out["x"] = 0.0
    elif out["x"] > 1 - 1e-9:
        out["x"] = 1.0
    return out


def _mixture_density(st: dict[str, Any]) -> float:
    x = st["x"]
    if x == 0.0:
        return st["rho_l"]
    if x == 1.0:
        return st["rho_g"]
    return 1 / (x / st["rho_g"] + (1 - x) / st["rho_l"])


def _single_phase(st: dict[str, Any], mass_flow: float, diameter: float, roughness: float,
                  length: float, rise: float) -> dict[str, float]:
    from fluids.friction import friction_factor

    gas = st["x"] == 1.0
    rho, mu = (st["rho_g"], st["mu_g"]) if gas else (st["rho_l"], st["mu_l"])
    area = math.pi * diameter**2 / 4
    velocity = mass_flow / (rho * area)
    reynolds = rho * velocity * diameter / mu
    factor = friction_factor(Re=reynolds, eD=roughness / diameter)
    return {"friction": factor * length / diameter * rho * velocity**2 / 2, "elevation": rho * _G * rise,
            "velocity": velocity, "reynolds": reynolds, "darcy_factor": factor, "density": rho}


def _two_phase(st: dict[str, Any], mass_flow: float, diameter: float, roughness: float,
               length: float, rise: float, method: str) -> dict[str, float]:
    from fluids.two_phase import two_phase_dP

    if st.get("sigma") is None:
        raise DiagramError("pipe_missing_properties")
    angle = math.degrees(math.atan2(rise, math.sqrt(max(length**2 - rise**2, 0.0)))) if length > 0 else 0.0
    rho_m = _mixture_density(st)
    common = dict(m=mass_flow, x=st["x"], rhol=st["rho_l"], D=diameter, L=length, rhog=st["rho_g"],
                  mul=st["mu_l"], mug=st["mu_g"], sigma=st["sigma"], P=st["P"], roughness=roughness)
    if method == "Beggs-Brill":
        total = float(two_phase_dP(angle=angle, Method="Beggs-Brill", **common))
        level = float(two_phase_dP(angle=0.0, Method="Beggs-Brill", **common))
        friction, elevation = level, total - level
    else:
        friction = float(two_phase_dP(Method=method, **common))
        elevation = rho_m * _G * rise
    velocity = mass_flow / (rho_m * math.pi * diameter**2 / 4)
    return {"friction": friction, "elevation": elevation, "velocity": velocity, "reynolds": None,
            "darcy_factor": None, "density": rho_m}


def _regime(st: dict[str, Any], mass_flow: float, diameter: float, roughness: float, angle: float) -> str | None:
    from fluids.two_phase import Taitel_Dukler_regime

    if not 0.0 < st["x"] < 1.0:
        return None
    try:
        regime = Taitel_Dukler_regime(m=mass_flow, x=st["x"], rhol=st["rho_l"], rhog=st["rho_g"],
                                      mul=st["mu_l"], mug=st["mu_g"], D=diameter, angle=angle,
                                      roughness=roughness)[0]
    except Exception:  # noqa: BLE001 — outside the map
        return None
    return str(regime)


# ---------------------------------------------------------------------- whole line

def line_drop(th: Any, zs: list[float], T: float, P: float, mass_flow: float, *, length: float,
              diameter: float, roughness: float = 0.0, rise: float = 0.0, fittings_k: float = 0.0,
              segments: int | None = None, method: str = "Beggs-Brill",
              fittings: list[tuple[str, str, int]] | None = None, H: float | None = None,
              VF: float | None = None) -> dict[str, Any]:
    """Pressure drop along a line. `fittings` (method, name, count) are evaluated at the inlet
    Reynolds number and added to `fittings_k`. `H` [J/mol] or `VF`, if given, fixes the inlet state
    with P (a two-phase stream is not fixed by T and P). Returns totals, outlet state and a profile."""
    if not (length > 0 and diameter > 0 and 0 <= roughness < diameter and abs(rise) <= length):
        raise DiagramError("pipe_geometry")
    if method not in TWO_PHASE_METHODS:
        raise DiagramError("invalid_option", target="piping", option="method")
    if VF is not None and H is None:
        try:
            H = float(th.flash_raw(zs, P=P, VF=VF).H())
        except Exception as exc:  # noqa: BLE001
            raise DiagramError("diagram_no_equilibrium") from exc
    inlet = _phases(th, zs, None if H is not None else T, P, H)
    area = math.pi * diameter**2 / 4
    rho_in = _mixture_density(inlet)
    v_in = mass_flow / (rho_in * area)
    angle = math.degrees(math.asin(rise / length))
    first = (_single_phase(inlet, mass_flow, diameter, roughness, length, rise) if inlet["x"] in (0.0, 1.0)
             else _two_phase(inlet, mass_flow, diameter, roughness, length, rise, method))
    re_in = first["reynolds"]
    if re_in is None:  # two-phase: Reynolds number of the whole flow as liquid
        re_in = mass_flow * diameter / (area * inlet["mu_l"])
    k_rows: list[dict[str, Any]] = []
    for kind, name, count in fittings or []:
        k = fitting_k(kind, name, re_in, diameter)
        # Equivalent length of straight pipe, L = K D / f (single-phase flow only).
        equivalent = k * diameter / first["darcy_factor"] if first["darcy_factor"] else None
        k_rows.append({"method": kind, "name": name, "count": count, "K": k, "equivalent_length": equivalent})
        fittings_k += k * count
    fittings_drop = fittings_k * rho_in * v_in**2 / 2

    def march(n: int) -> tuple[list[dict[str, Any]], dict[str, Any], float, float]:
        st, friction, elevation = inlet, 0.0, 0.0
        seg_length, seg_rise = length / n, rise / n
        rows = [{"position": 0.0, "P": st["P"], "T": st["T"], "VF": st["VF"], "x": st["x"], "velocity": v_in}]
        def segment(state: dict[str, Any]) -> dict[str, float]:
            return (_single_phase(state, mass_flow, diameter, roughness, seg_length, seg_rise) if state["x"] in (0.0, 1.0)
                    else _two_phase(state, mass_flow, diameter, roughness, seg_length, seg_rise, method))

        for k in range(n):
            part = segment(st)
            if n > 1:  # midpoint rule: properties where half of the segment's drop is spent
                mid = st["P"] - (part["friction"] + part["elevation"] + fittings_drop / n) / 2
                if mid > 0:
                    part = segment(_phases(th, zs, None, mid, inlet["H"]))
            friction += part["friction"]
            elevation += part["elevation"]
            P_next = st["P"] - part["friction"] - part["elevation"] - fittings_drop / n
            if P_next <= 0:
                raise DiagramError("pipe_pressure", position=round((k + 1) * seg_length, 3))
            st = _phases(th, zs, None, P_next, inlet["H"])
            rows.append({"position": (k + 1) * seg_length, "P": P_next, "T": st["T"], "VF": st["VF"], "x": st["x"],
                         "velocity": mass_flow / (_mixture_density(st) * area)})
        return rows, st, friction, elevation

    if segments:
        n = max(1, min(int(segments), _MAX_SEGMENTS))
        rows, st, friction, elevation = march(n)
    else:
        # A liquid that stays liquid needs one segment; anything that is or becomes gas needs more.
        n = 1 if inlet["x"] == 0.0 else 20
        rows, st, friction, elevation = march(n)
        if n == 1 and st["x"] > 0.0:
            n = 20
            rows, st, friction, elevation = march(n)
    erosional = 1.22 * 100 / math.sqrt(min(_mixture_density(inlet), _mixture_density(st)))
    v_max = max(r["velocity"] for r in rows)
    total = inlet["P"] - rows[-1]["P"]
    return {
        "pressure_drop": total, "friction": friction, "fittings": fittings_drop, "elevation": elevation,
        "fittings_k": fittings_k, "fittings_rows": k_rows, "inlet": inlet, "outlet": st, "profile": rows,
        "velocity_in": v_in, "velocity_max": v_max, "reynolds": first["reynolds"],
        "darcy_factor": first["darcy_factor"], "erosional_velocity": erosional,
        "regime": _regime(inlet, mass_flow, diameter, roughness, angle), "segments": n,
    }


# ---------------------------------------------------------------------- analysis tool

def _q(value: float | None, unit: str) -> dict[str, Any] | None:
    return None if value is None else {"value": value, "unit": unit}


def _line_request(th: Any, zs: list[float], stream: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    length = _number(request, "length")
    if request.get("nps") is not None:
        schedule = str(request.get("schedule", "40"))
        size = pipe_size(_number(request, "nps"), schedule)
        diameter = size["inner"]
    else:
        diameter, size = _number(request, "diameter"), None
    surface = request.get("surface")
    if request.get("roughness") is not None:
        smooth = request["roughness"] == 0 and not isinstance(request["roughness"], bool)
        roughness = 0.0 if smooth else _number(request, "roughness", 0.0)
    elif isinstance(surface, dict):
        roughness = surface_roughness(str(surface.get("group")), str(surface.get("surface")))
    else:
        roughness = 4.6e-5  # commercial steel (Moody 1944)
    rise = float(request.get("rise") or 0.0)
    if not math.isfinite(rise):
        raise DiagramError("out_of_range", target="rise", spec="rise", min=-length, max=length)
    fittings = []
    for row in request.get("fittings") or []:
        count = row.get("count", 1)
        if isinstance(count, bool) or not isinstance(count, int) or not 0 <= count <= 1000:
            raise DiagramError("out_of_range", target="fittings", spec="count", min=0, max=1000)
        if count:
            fittings.append((str(row.get("method", "2K")), str(row.get("name")), count))
    extra_k = (ENTRANCE_SHARP if request.get("entrance") else 0.0) + (EXIT if request.get("exit") else 0.0)
    segments = request.get("segments")
    if segments is not None and (isinstance(segments, bool) or not isinstance(segments, int) or not 1 <= segments <= _MAX_SEGMENTS):
        raise DiagramError("out_of_range", target="segments", spec="segments", min=1, max=_MAX_SEGMENTS)
    method = str(request.get("method", "Beggs-Brill"))
    T, P = stream["temperature"]["value"], stream["pressure"]["value"]
    mass_flow = stream["mass_flow"]["value"]
    if not mass_flow > 0:
        raise DiagramError("safety_need_results", stream=request.get("stream"))
    # A saturated or two-phase stream is fixed by P and H, not by T and P.
    VF = (stream.get("vapor_fraction") or {}).get("value", 0.0)
    r = line_drop(th, zs, T, P, mass_flow, length=length, diameter=diameter, roughness=roughness, rise=rise,
                  fittings_k=extra_k, fittings=fittings, segments=segments, method=method,
                  VF=VF if 0.0 < VF < 1.0 else None)
    issues = list(th.issues)
    if r["velocity_max"] > r["erosional_velocity"]:
        issues.append(_issue(Severity.WARNING, "pipe_erosional", stream=request.get("stream")))
    out, inlet = r["outlet"], r["inlet"]
    rows = r["profile"]
    columns = {
        "position": {"unit": "m", "values": [p["position"] for p in rows]},
        "pressure": {"unit": "Pa", "values": [p["P"] for p in rows]},
        "temperature": {"unit": "K", "values": [p["T"] for p in rows]},
        "vapor_fraction": {"unit": "1", "values": [p["VF"] for p in rows]},
        "velocity": {"unit": "m/s", "values": [p["velocity"] for p in rows]},
    }
    values = {k: v for k, v in {
        "pressure_drop": _q(r["pressure_drop"], "Pa"), "friction": _q(r["friction"], "Pa"),
        "fittings": _q(r["fittings"], "Pa"), "elevation": _q(r["elevation"], "Pa"),
        "outlet_pressure": _q(rows[-1]["P"], "Pa"), "outlet_temperature": _q(out["T"], "K"),
        "inlet_vapor_fraction": _q(inlet["VF"], "1"), "outlet_vapor_fraction": _q(out["VF"], "1"),
        "velocity_in": _q(r["velocity_in"], "m/s"), "velocity_max": _q(r["velocity_max"], "m/s"),
        "erosional_velocity": _q(r["erosional_velocity"], "m/s"), "reynolds": _q(r["reynolds"], "1"),
        "darcy_factor": _q(r["darcy_factor"], "1"), "fittings_k": _q(r["fittings_k"], "1"),
        "diameter": _q(diameter, "m"), "roughness": _q(roughness, "m"),
    }.items() if v is not None}
    return {"ok": True, "issues": issues, "values": values, "columns": columns, "regime": r["regime"],
            "size": size, "fitting_losses": r["fittings_rows"], "segments": r["segments"]}


def piping(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Pipe data tables (`type: "tables"`) or the pressure drop of a line for a solved stream
    (`type: "line"`). Never raises for bad input."""
    from .adapters.reference import _Thermo
    from .models import load

    kind = request.get("type", "line")
    failed = {"ok": False, "type": kind, "values": {}}
    try:
        if kind == "tables":
            return {"ok": True, "issues": [], "type": kind, "schedules": list(STEEL_SCHEDULES),
                    "sizes": pipe_sizes(str(request.get("schedule", "40"))), "surfaces": roughness_table(),
                    "fittings": fittings_table(), "methods": list(TWO_PHASE_METHODS)}
        if kind != "line":
            raise DiagramError("invalid_option", target="piping", option="type")
        name = request.get("stream")
        results = doc.get("results") or {}
        stream = (results.get("streams") or {}).get(name)
        if not results.get("converged") or not stream or not stream.get("mole_fractions") or "mass_flow" not in stream:
            raise DiagramError("safety_need_results", stream=name)
        fs = load({"format": "opd-flowsheet", "version": "0.1", "name": doc.get("name") or "draft",
                   "components": doc.get("components", []), "thermo": doc.get("thermo", {"package": "PR"}),
                   "units": [], "streams": []})
        if fs.thermo.package == "IAPWS97":
            raise DiagramError("unsupported_thermo", package="IAPWS97", engine="reference")
        th = _Thermo(fs)
        zs = [max(stream["mole_fractions"].get(cid, 0.0), 0.0) for cid in th.ids]
        zs = [z / sum(zs) for z in zs]
        return {"type": kind, **_line_request(th, zs, stream, request)}
    except DiagramError as exc:
        return {**failed, "issues": [_issue(Severity.ERROR, exc.code, **exc.params)]}
    except ValueError as exc:
        return {**failed, "issues": [_issue(Severity.ERROR, "unknown_component_data", detail=str(exc))]}
