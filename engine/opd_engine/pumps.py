"""Pump curves and the operating point on a system curve (T200, T201).

`pumps(doc, request)` reads a solved liquid stream of the document (density, viscosity and vapour
pressure come from the property method) and a pump curve that the user enters or imports:

    {"type": "operating_point", "stream",
     "curve": [{"flow", "head", "efficiency"?, "npsh"?}, ...],     # m3/s, m, fraction, m
     "speed_ratio"?,                                               # affinity laws, n/n_curve
     "static_head"?,                                               # m, destination above source
     "pressure_rise"?,                                             # Pa, destination minus source vessel
     "line"?: {"length", "diameter", "roughness"?, "fittings"?, "entrance"?, "exit"?},
     "suction"?: {"pressure"?, "height"?, "line"?}}                # Pa (source vessel), m above pump, line as above

Pump curve (T200): head, efficiency and NPSH required are interpolated with monotone cubic
Hermite splines (Fritsch and Carlson, SIAM J. Numer. Anal. 17(2):238–246, 1980), so the curve passes
through every point and keeps its shape between them. No value is extrapolated beyond the points.
Speed: affinity laws Q ∝ n, H ∝ n², NPSHr ∝ n², efficiency unchanged (Karassik et al., *Pump
Handbook*, 4th ed., McGraw-Hill, 2008, ch. 2).

System curve (T201): H_sys(Q) = Δz + ΔP/(ρ g) + h_f(Q), with h_f from the single-phase line of
`piping.py` (Darcy–Weisbach, fittings by the 2-K and 3-K methods) at the stream's properties.
The operating point is where H_pump(Q) = H_sys(Q), found by bracketing over the curve's flow range
and Brent's method; there may be none (the system needs more head than the pump gives) or, for a
curve that rises at low flow, more than one, which is reported.

Shaft power P = ρ g Q H / η. NPSH available = (P_source − P_vap)/(ρ g) + z_suction − h_f,suction/(ρ g).
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Issue, Severity, Target
from .diagrams import DiagramError, _number

_G = 9.80665
_POINTS = 60


def _issue(severity: Severity, code: str, **params: Any) -> Issue:
    return Issue(severity, code, f"issues.{code}", Target("stream", params.get("stream")), params)


# ---------------------------------------------------------------------- curve (T200)

class _Monotone:
    """Monotone cubic Hermite interpolation (Fritsch–Carlson) through (x, y), x increasing."""

    def __init__(self, xs: list[float], ys: list[float]) -> None:
        n = len(xs)
        self.xs, self.ys = xs, ys
        d = [(ys[k + 1] - ys[k]) / (xs[k + 1] - xs[k]) for k in range(n - 1)]
        m = [d[0]] + [0.0 if d[k - 1] * d[k] <= 0 else (d[k - 1] + d[k]) / 2 for k in range(1, n - 1)] + [d[-1]]
        for k in range(n - 1):
            if d[k] == 0:
                m[k] = m[k + 1] = 0.0
                continue
            a, b = m[k] / d[k], m[k + 1] / d[k]
            s = a * a + b * b
            if s > 9:
                t = 3 / math.sqrt(s)
                m[k], m[k + 1] = t * a * d[k], t * b * d[k]
        self.m = m

    def __call__(self, x: float) -> float:
        xs, ys, m = self.xs, self.ys, self.m
        k = max(0, min(len(xs) - 2, next((j for j in range(len(xs) - 1) if x <= xs[j + 1]), len(xs) - 2)))
        h = xs[k + 1] - xs[k]
        t = (x - xs[k]) / h
        h00, h10 = 2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t
        h01, h11 = -2 * t**3 + 3 * t**2, t**3 - t**2
        return h00 * ys[k] + h10 * h * m[k] + h01 * ys[k + 1] + h11 * h * m[k + 1]


class PumpCurve:
    """A pump curve from points, scaled to another speed by the affinity laws."""

    def __init__(self, points: list[dict[str, Any]], speed_ratio: float = 1.0) -> None:
        if not isinstance(points, list) or len(points) < 3:
            raise DiagramError("pump_curve_points")
        rows = []
        for p in points:
            if not isinstance(p, dict):
                raise DiagramError("pump_curve_points")
            flow, head = p.get("flow"), p.get("head")
            if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in (flow, head)) \
                    or flow < 0 or head <= 0:
                raise DiagramError("pump_curve_points")
            rows.append(p)
        rows.sort(key=lambda p: p["flow"])
        if any(b["flow"] <= a["flow"] for a, b in zip(rows, rows[1:])):
            raise DiagramError("pump_curve_points")
        if not 0.2 <= speed_ratio <= 2.0:
            raise DiagramError("out_of_range", target="speed_ratio", spec="speed_ratio", min=0.2, max=2.0)
        r = speed_ratio
        self.flows = [p["flow"] * r for p in rows]
        self.heads = [p["head"] * r * r for p in rows]
        self.head = _Monotone(self.flows, self.heads)
        self.efficiency = self._optional(rows, "efficiency", 1.0, lambda v: 0 < v <= 1)
        self.npsh = self._optional(rows, "npsh", r * r, lambda v: v >= 0)

    def _optional(self, rows, key, scale, valid):
        """Interpolation through the points that give `key`; None outside them."""
        given = [(f, p.get(key)) for f, p in zip(self.flows, rows) if p.get(key) is not None]
        if not given:
            return None
        if len(given) < 2 or not all(isinstance(v, (int, float)) and not isinstance(v, bool) and valid(v) for _, v in given):
            raise DiagramError("pump_curve_points")
        xs, ys = [f for f, _ in given], [v * scale for _, v in given]
        spline = _Monotone(xs, ys)
        return lambda q: spline(q) if xs[0] - 1e-12 <= q <= xs[-1] + 1e-12 else None

    @property
    def range(self) -> tuple[float, float]:
        return self.flows[0], self.flows[-1]


# ---------------------------------------------------------------------- system (T201)

def _roughness(spec: dict[str, Any]) -> float:
    """That of the line, in m; a line without one is smooth."""
    return float(spec.get("roughness") or 0.0)


def _system(request: dict[str, Any], rho: float, mu: float):
    """H_sys(Q) in m of liquid, and the friction head of the suction side."""
    from .piping import ENTRANCE_SHARP, EXIT, fitting_k

    from fluids.friction import friction_factor

    static = float(request.get("static_head") or 0.0)
    rise = float(request.get("pressure_rise") or 0.0)
    if not (math.isfinite(static) and math.isfinite(rise)):
        raise DiagramError("out_of_range", target="static_head", spec="static_head", min=None, max=None)
    line = request.get("line")

    def friction(q: float, spec: dict[str, Any] | None) -> float:
        if not spec or q <= 0:
            return 0.0
        L, D = _number(spec, "length"), _number(spec, "diameter")
        eps = _roughness(spec)
        if not 0 <= eps < D:
            raise DiagramError("pipe_geometry")
        v = q / (math.pi * D * D / 4)
        Re = rho * v * D / mu
        f = friction_factor(Re=Re, eD=eps / D)
        K = (ENTRANCE_SHARP if spec.get("entrance") else 0.0) + (EXIT if spec.get("exit") else 0.0)
        for row in spec.get("fittings") or []:
            K += fitting_k(str(row.get("method", "2K")), str(row.get("name")), Re, D) * int(row.get("count", 1))
        return (f * L / D + K) * v * v / (2 * _G)

    suction = request.get("suction") or {}
    head = lambda q: static + rise / (rho * _G) + friction(q, line)  # noqa: E731
    return head, (lambda q: friction(q, suction.get("line")))


def _brent(f, a: float, b: float) -> float:
    from scipy.optimize import brentq

    return float(brentq(f, a, b, xtol=1e-12, rtol=1e-10))


def operating_point(curve: PumpCurve, system, n: int = 400) -> list[float]:
    """Flows where the pump curve meets the system curve, in increasing order."""
    lo, hi = curve.range
    grid = [lo + (hi - lo) * k / n for k in range(n + 1)]
    gap = [curve.head(q) - system(q) for q in grid]
    found = []
    for k in range(n):
        if gap[k] == 0:
            found.append(grid[k])
        elif gap[k] * gap[k + 1] < 0:
            found.append(_brent(lambda q: curve.head(q) - system(q), grid[k], grid[k + 1]))
    if gap[-1] == 0:
        found.append(grid[-1])
    return found


# ---------------------------------------------------------------------- tool

def _liquid(th: Any, zs: list[float], T: float, P: float) -> tuple[float, float, float]:
    """Density, viscosity and vapour (bubble-point) pressure of the liquid stream."""
    try:
        res = th.flash_raw(zs, T=T, P=P)
        bubble = float(th.flash_raw(zs, T=T, VF=0.0).P)
    except Exception as exc:  # noqa: BLE001
        raise DiagramError("diagram_no_equilibrium") from exc
    if res.VF is not None and float(res.VF) > 1e-6:
        raise DiagramError("pump_liquid_required")
    liquid = res.liquids[0] if getattr(res, "liquids", None) else res.liquid0 or res
    masses = th.constants.MWs
    mw = sum(z * m for z, m in zip(zs, masses))
    mu = th.props.ViscosityLiquidMixture.mixture_property(T, P, zs, [z * m / mw for z, m in zip(zs, masses)])
    rho = mw / 1000 / th.liquid_molar_volume(zs, T, P, liquid)
    if not (mu and math.isfinite(mu) and mu > 0 and rho > 0):
        raise DiagramError("pipe_missing_properties")
    return rho, float(mu), bubble


def pump_catalog():
    """Worked example at 2900 rpm. Omit shutoff, where efficiency is undefined."""
    rows = [(10, 41.5, 30, 1.6), (20, 40.2, 51, 1.8), (30, 38., 64, 2.2),
            (40, 34.8, 68, 2.8), (50, 30.8, 64, 3.5), (60, 25.8, 51, 4.4)]
    return {"water-example-2900": {
        "source": "https://tecniumpumps.com/blog/pump-curve/",
        "licence": "Published numerical facts only. No vendor licence or certification.",
        "kind": "illustrative", "fluid": "water", "speed_rpm": 2900,
        "units": {"flow": "m3/s", "head": "m", "efficiency": "1", "npsh": "m"},
        "flow_range": [10/3600, 60/3600],
        "curve": [{"flow": flow/3600, "head": h, "efficiency": eff/100, "npsh": npsh}
                  for flow, h, eff, npsh in rows]}}


def _operating(th: Any, zs: list[float], stream: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    name = request.get("stream")
    T, P = stream["temperature"]["value"], stream["pressure"]["value"]
    rho, mu, p_vap = _liquid(th, zs, T, P)
    speed = request.get("speed_ratio", 1.0)
    if isinstance(speed, bool) or not isinstance(speed, (int, float)):
        raise DiagramError("out_of_range", target="speed_ratio", spec="speed_ratio", min=0.2, max=2.0)
    rows = request.get("curve")
    if "curve_id" in request:
        record = pump_catalog().get(str(request["curve_id"]))
        if rows is not None or record is None:
            raise DiagramError("invalid_option", target=name, option="curve_id")
        rows = record["curve"]
    curve = PumpCurve(rows, float(speed))
    system, suction_friction = _system(request, rho, mu)
    lo, hi = curve.range
    flows = [lo + (hi - lo) * k / (_POINTS - 1) for k in range(_POINTS)]
    columns = {
        "flow": {"unit": "m3/s", "values": flows},
        "pump_head": {"unit": "m", "values": [curve.head(q) for q in flows]},
        "system_head": {"unit": "m", "values": [system(q) for q in flows]},
    }
    if curve.efficiency is not None:
        columns["efficiency"] = {"unit": "1", "values": [curve.efficiency(q) for q in flows]}
    if curve.npsh is not None:
        columns["npsh_required"] = {"unit": "m", "values": [curve.npsh(q) for q in flows]}

    issues = list(th.issues)
    points = operating_point(curve, system)
    if not points:
        issues.append(_issue(Severity.WARNING, "pump_no_operating_point", stream=name))
        return {"ok": True, "issues": issues, "values": {}, "columns": columns, "operating_points": 0}
    if len(points) > 1:
        issues.append(_issue(Severity.WARNING, "pump_unstable", stream=name, count=len(points)))
    q = points[-1]
    head = curve.head(q)
    values: dict[str, dict[str, Any]] = {
        "flow": {"value": q, "unit": "m3/s"}, "head": {"value": head, "unit": "m"},
        "mass_flow": {"value": q * rho, "unit": "kg/s"},
        "pressure_increase": {"value": rho * _G * head, "unit": "Pa"},
        "hydraulic_power": {"value": rho * _G * q * head, "unit": "W"},
        "density": {"value": rho, "unit": "kg/m3"},
    }
    for key, line in (("roughness", request.get("line")), ("suction_roughness", (request.get("suction") or {}).get("line"))):
        if line:
            values[key] = {"value": _roughness(line), "unit": "m"}
    eta = curve.efficiency(q) if curve.efficiency is not None else None
    if eta is not None:
        values["efficiency"] = {"value": eta, "unit": "1"}
        values["shaft_power"] = {"value": rho * _G * q * head / eta, "unit": "W"}
    suction = request.get("suction") or {}
    source = float(suction.get("pressure") if suction.get("pressure") is not None else P)
    height = float(suction.get("height") or 0.0)
    available = (source - p_vap) / (rho * _G) + height - suction_friction(q)
    values["npsh_available"] = {"value": available, "unit": "m"}
    values["vapor_pressure"] = {"value": p_vap, "unit": "Pa"}
    required = curve.npsh(q) if curve.npsh is not None else None
    if required is not None:
        values["npsh_required"] = {"value": required, "unit": "m"}
        values["npsh_margin"] = {"value": available - required, "unit": "m"}
        if available < required:
            issues.append(_issue(Severity.ERROR, "pump_cavitation", stream=name))
        elif available < 1.1 * required or available - required < 0.6:
            issues.append(_issue(Severity.WARNING, "pump_npsh_margin", stream=name))
    stream_flow = stream["mass_flow"]["value"] / rho
    values["stream_flow"] = {"value": stream_flow, "unit": "m3/s"}
    return {"ok": True, "issues": issues, "values": values, "columns": columns, "operating_points": len(points)}


def pumps(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Operating point of a pump on a system curve for a solved liquid stream. Never raises."""
    from .adapters.reference import _Thermo
    from .models import load

    kind = request.get("type", "operating_point")
    failed = {"ok": False, "type": kind, "values": {}}
    try:
        if kind != "operating_point":
            raise DiagramError("invalid_option", target="pumps", option="type")
        name = request.get("stream")
        results = doc.get("results") or {}
        stream = (results.get("streams") or {}).get(name)
        if not results.get("converged") or not stream or not stream.get("mole_fractions") or "mass_flow" not in stream:
            raise DiagramError("safety_need_results", stream=name)
        fs = load({"format": "opd-flowsheet", "version": "0.1", "name": doc.get("name") or "draft",
                   "components": doc.get("components", []), "thermo": doc.get("thermo", {"package": "PR"}),
                   "units": [], "streams": []})
        th = _Thermo(fs)
        zs = [max(stream["mole_fractions"].get(cid, 0.0), 0.0) for cid in th.ids]
        zs = [z / sum(zs) for z in zs]
        return {"type": kind, **_operating(th, zs, stream, request)}
    except DiagramError as exc:
        return {**failed, "issues": [_issue(Severity.ERROR, exc.code, **exc.params)]}
    except ValueError as exc:
        return {**failed, "issues": [_issue(Severity.ERROR, "unknown_component_data", detail=str(exc))]}
