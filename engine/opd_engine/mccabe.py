"""McCabe–Thiele construction for a solved binary column (T144).

McCabe & Thiele, Ind. Eng. Chem. 17 (1925) 605; Seader, Henley & Roper, *Separation Process
Principles*, 3rd ed., ch. 7. x and y are mole fractions of the light component. The operating
lines are straight (constant molar overflow), so the stage count differs a little from the
rigorous column, whose own stages are returned next to the construction for comparison:

    rectifying:  y = R/(R+1) x + x_D/(R+1)
    q-line:      y = q/(q−1) x − z_F/(q−1),   q = (H_dew − H_F) / (H_dew − H_bubble)
    stripping:   the line through (x_B, x_B) and the crossing of the other two
"""

from __future__ import annotations

import math
from typing import Any, Callable

from .diagrams import DiagramError, _column, _issue, _subset
from .adapter import Severity
from .adapters.reference import _Thermo
from .models import Flowsheet

_EDGE = 1e-4  # composition range in which the equilibrium is calculated; α is constant outside
_MAX_STAGES = 300

Curve = Callable[[float], float]


def equilibrium_curve(th: Any, P: float, points: int = 61) -> Curve:
    """y(x) of the first component at P, interpolated through ln α, which varies smoothly."""
    from scipy.interpolate import PchipInterpolator

    xs, ln_alpha = [], []
    for k in range(points):
        x = _EDGE + (1 - 2 * _EDGE) * k / (points - 1)
        try:
            y = float(th.flash_raw([x, 1 - x], P=P, VF=0.0).gas.zs[0])
        except Exception as exc:
            raise DiagramError("diagram_no_equilibrium") from exc
        xs.append(x)
        ln_alpha.append(math.log(y * (1 - x) / (x * (1 - y))))
    fit = PchipInterpolator(xs, ln_alpha)

    def curve(x: float) -> float:
        if x <= 0 or x >= 1:
            return min(max(x, 0.0), 1.0)
        a = math.exp(float(fit(min(max(x, _EDGE), 1 - _EDGE))))
        return a * x / (1 + (a - 1) * x)

    return curve


def _crossing(xD: float, zF: float, q: float, R: float) -> tuple[float, float]:
    """Intersection of the rectifying line and the q-line."""
    x = (zF * (R + 1) + xD * (q - 1)) / (R + q)
    return x, (R * x + xD) / (R + 1)


def _feasible(curve: Curve, xD: float, zF: float, q: float, R: float) -> bool:
    """The rectifying line stays below the equilibrium curve down to the q-line."""
    x0, _ = _crossing(xD, zF, q, R)
    return 0 < x0 < xD and all(curve(x) > (R * x + xD) / (R + 1) for x in (x0 + (xD - x0) * k / 200 for k in range(200)))


def minimum_reflux(curve: Curve, xD: float, zF: float, q: float) -> float | None:
    """Smallest feasible R, for a pinch at the feed or a tangent pinch; None if there is none."""
    low, high = max(0.0, -q) + 1e-9, 1.0
    while not _feasible(curve, xD, zF, q, high):
        high *= 2
        if high > 1e4:
            return None
    if _feasible(curve, xD, zF, q, low):
        return low if low > 1e-6 else 0.0
    for _ in range(60):
        mid = 0.5 * (low + high)
        low, high = (low, mid) if _feasible(curve, xD, zF, q, mid) else (mid, high)
    return high


def step_stages(curve: Curve, line: Curve, xD: float, xB: float) -> tuple[list[tuple[float, float]], float] | None:
    """Staircase vertices from (x_D, x_D) to x_B and the stage count with its last fraction;
    None if the steps get stuck at a pinch."""
    from scipy.optimize import brentq

    x, y = xD, xD
    vertices = [(x, y)]
    for stage in range(1, _MAX_STAGES + 1):
        new = float(brentq(lambda v: curve(v) - y, 0.0, 1.0, xtol=1e-14))
        if new >= x - 1e-9:
            return None
        vertices.append((new, y))
        if new <= xB:
            return vertices, stage - 1 + (x - xB) / (x - new)
        x, y = new, line(new)
        vertices.append((x, y))
    return None


def construct(curve: Curve, xD: float, xB: float, zF: float, q: float, R: float) -> dict[str, Any]:
    """Operating lines, minimum reflux and stages, minimum stages and the feed stage."""
    x_feed, y_feed = _crossing(xD, zF, q, R)
    slope = (y_feed - xB) / (x_feed - xB) if x_feed != xB else math.inf

    def line(x: float) -> float:
        return (R * x + xD) / (R + 1) if x >= x_feed else xB + slope * (x - xB)

    total = step_stages(curve, lambda x: x, xD, xB)
    r_min = minimum_reflux(curve, xD, zF, q)
    steps = step_stages(curve, line, xD, xB) if r_min is not None and R > r_min and x_feed > xB else None
    feed_stage = None
    if steps is not None:
        # The first stage whose liquid is leaner than the crossing steps off the stripping line.
        feed_stage = next((k for k, (x, _) in enumerate(steps[0][1::2], start=1) if x < x_feed), None)
    return {"crossing": (x_feed, y_feed), "steps": steps, "minimum_reflux": r_min,
            "minimum_stages": total[1] if total else None, "feed_stage": feed_stage}


def _value(results: dict[str, Any], stream: str, name: str) -> float:
    entry = (results["streams"].get(stream) or {}).get(name)
    if entry is None:
        raise DiagramError("mccabe_not_solved")
    return float(entry["value"])


def mccabe_thiele(fs: Flowsheet, results: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    unit = next((u for u in fs.units if u.id == request.get("unit")), None)
    if unit is None or unit.type not in ("distillation_column", "shortcut_column"):
        raise DiagramError("mccabe_needs_column")
    ports_in = {s.to.port: s.id for s in fs.streams if s.to.unit == unit.id}
    ports_out = {s.from_.port: s.id for s in fs.streams if s.from_.unit == unit.id}
    if len(ports_in) != 1 or set(ports_out) != {"distillate", "bottoms"}:
        raise DiagramError("mccabe_simple_column")
    streams = (results or {}).get("streams") or {}
    solved = ((results or {}).get("units") or {}).get(unit.id)
    names = [next(iter(ports_in.values())), ports_out["distillate"], ports_out["bottoms"]]
    if not solved or any(not (streams.get(s) or {}).get("mole_fractions") for s in names):
        raise DiagramError("mccabe_not_solved")
    fractions = [streams[s]["mole_fractions"] for s in names]
    present = [c.id for c in fs.components if fractions[0].get(c.id, 0) > 1e-9]
    if len(present) != 2:
        raise DiagramError("mccabe_binary_only")
    light, heavy = sorted(present, key=lambda c: fractions[2].get(c, 0) - fractions[1].get(c, 0))
    zF, xD, xB = (f[light] / (f[light] + f[heavy]) for f in fractions)
    reflux = solved.get("reflux_ratio") or (unit.specs["reflux_ratio"].model_dump() if "reflux_ratio" in unit.specs else None)
    if reflux is None:
        raise DiagramError("mccabe_not_solved")
    R, P = float(reflux["value"]), float(solved["pressure"]["value"])

    th = _Thermo(_subset(fs, [light, heavy])).one_liquid()
    curve = equilibrium_curve(th, P)
    dew, bubble = (th.flash_raw([zF, 1 - zF], P=P, VF=v).H() for v in (1.0, 0.0))
    q = (dew - _value(results, names[0], "molar_enthalpy")) / (dew - bubble)
    c = construct(curve, xD, xB, zF, q, R)

    issues = list(th.issues)
    if c["steps"] is None:
        issues.append(_issue(Severity.WARNING, "mccabe_pinch"))
    grid = [k / 100 for k in range(101)]
    vertices, stages = c["steps"] or ([], None)
    columns = {"x": _column("1", grid), "y": _column("1", [curve(x) for x in grid]),
               "step_x": _column("1", [v[0] for v in vertices]), "step_y": _column("1", [v[1] for v in vertices])}
    profile = ((results.get("profiles") or {}).get(unit.id) or {}).get("series") or {}
    if f"x_{light}" in profile and f"y_{light}" in profile:
        columns["column_x"], columns["column_y"] = profile[f"x_{light}"], profile[f"y_{light}"]
    quantities = {"feed_fraction": zF, "distillate_fraction": xD, "bottoms_fraction": xB, "feed_quality": q,
                  "reflux_ratio": R, "minimum_reflux_ratio": c["minimum_reflux"],
                  "crossing_x": c["crossing"][0], "crossing_y": c["crossing"][1],
                  "stages": stages, "minimum_stages": c["minimum_stages"], "feed_stage": c["feed_stage"]}
    return {"light": light, "heavy": heavy, "columns": columns, "issues": issues,
            "values": {k: None if v is None else {"value": float(v), "unit": "1"} for k, v in quantities.items()}}
