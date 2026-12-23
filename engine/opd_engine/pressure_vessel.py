"""Preliminary mechanical sizing of a cylindrical pressure vessel under internal pressure (T218).

`pressure_vessel(request)` takes, in SI units (pressure is gauge):

    {"diameter" (inside), "length" (tangent to tangent), "design_pressure", "allowable_stress",
     "joint_efficiency"? (1.0), "corrosion_allowance"? (0.003), "head"? ("ellipsoidal" | "hemispherical" |
     "torispherical"), "density"? (7850 kg/m³), "plate_step"? (0.001 m), "design_temperature"?}

Thickness formulas of ASME Boiler and Pressure Vessel Code, Section VIII, Division 1:

- shell, UG-27(c): circumferential stress t = P R / (S E − 0.6 P), longitudinal t = P R / (2 S E + 0.4 P),
  valid for P ≤ 0.385 S E;
- 2:1 ellipsoidal head, UG-32(d): t = P D / (2 S E − 0.2 P);
- hemispherical head, UG-32(f): t = P L / (2 S E − 0.2 P) with L the inside radius, valid for P ≤ 0.665 S E;
- torispherical head with crown radius L = D and knuckle radius 0.06 D, UG-32(e): t = 0.885 P L / (S E − 0.1 P).

R and D are inside dimensions in the corroded state, so the corrosion allowance is added to the radius before
the formula and then to the thickness. The nominal thickness is rounded up to the next plate step and is never
below 1.5 mm plus corrosion (UG-16(b)). The maximum allowable working pressure follows from the nominal
thickness less corrosion by inverting the same formulas; the hydrostatic test pressure is 1.3 times it
(UG-99(b), with equal allowable stresses at test and design temperature).

Masses use the mean diameter and exact head surfaces (half an oblate spheroid; a hemisphere; a spherical crown
and a toroidal knuckle). Nozzles, supports, wind, earthquake, external pressure and fatigue are not included:
the result is a preliminary size that a qualified engineer must review against the code edition in force.
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Issue, Severity, Target
from .diagrams import DiagramError

HEADS = ("ellipsoidal", "hemispherical", "torispherical")
_KNUCKLE = 0.06  # knuckle radius of an ASME flanged and dished head, as a share of the crown radius
_MINIMUM = 0.0015  # UG-16(b), without corrosion allowance


def _q(value: float, unit: str) -> dict[str, Any]:
    return {"value": float(value), "unit": unit}


def shell_thickness(P: float, R: float, S: float, E: float) -> tuple[float, float]:
    """Circumferential and longitudinal stress thickness of a cylinder, UG-27(c)(1) and (2)."""
    return P * R / (S * E - 0.6 * P), P * R / (2 * S * E + 0.4 * P)


def head_thickness(kind: str, P: float, D: float, S: float, E: float) -> float:
    if kind == "ellipsoidal":
        return P * D / (2 * S * E - 0.2 * P)
    if kind == "hemispherical":
        return P * (D / 2) / (2 * S * E - 0.2 * P)
    return 0.885 * P * D / (S * E - 0.1 * P)


def shell_pressure(t: float, R: float, S: float, E: float) -> float:
    """Allowed pressure of a cylinder for a thickness t (smaller of the two stresses)."""
    return min(S * E * t / (R + 0.6 * t), 2 * S * E * t / (R - 0.4 * t))


def head_pressure(kind: str, t: float, D: float, S: float, E: float) -> float:
    if kind == "ellipsoidal":
        return 2 * S * E * t / (D + 0.2 * t)
    if kind == "hemispherical":
        return 2 * S * E * t / (D / 2 + 0.2 * t)
    return S * E * t / (0.885 * D + 0.1 * t)


def head_area(kind: str, D: float) -> float:
    """Surface of one head of diameter D (m²)."""
    a = D / 2
    if kind == "hemispherical":
        return 2 * math.pi * a ** 2
    if kind == "ellipsoidal":
        e = math.sqrt(1 - 0.25)  # c = a/2
        return math.pi * a ** 2 * (1 + (1 - e ** 2) / e * math.atanh(e))
    L, r = D, _KNUCKLE * D
    alpha = math.asin((a - r) / (L - r))  # angle at which knuckle and crown meet
    knuckle = 2 * math.pi * r * ((a - r) * (math.pi / 2 - alpha) + r * math.cos(alpha))
    crown = 2 * math.pi * L ** 2 * (1 - math.cos(alpha))
    return knuckle + crown


def head_volume(kind: str, D: float) -> float:
    """Inside volume of one head (m³); the torispherical one by Simpson's rule on its profile."""
    a = D / 2
    if kind == "hemispherical":
        return 2 / 3 * math.pi * a ** 3
    if kind == "ellipsoidal":
        return 2 / 3 * math.pi * a ** 2 * (a / 2)
    L, r = D, _KNUCKLE * D
    alpha = math.asin((a - r) / (L - r))
    depth = L - (L - r) * math.cos(alpha)  # tangent line to the apex

    def radius(z: float) -> float:  # z from the tangent line towards the apex
        if z <= r * math.cos(alpha):
            return (a - r) + math.sqrt(max(r ** 2 - z ** 2, 0.0))
        zc = depth - L  # crown centre below the apex by L
        return math.sqrt(max(L ** 2 - (z - zc) ** 2, 0.0))

    n = 2000
    h = depth / n
    total = sum((1 if k in (0, n) else 4 if k % 2 else 2) * radius(k * h) ** 2 for k in range(n + 1))
    return math.pi * total * h / 3


def _number(request: dict[str, Any], name: str, default: float | None = None, low: float = 0.0,
            high: float = math.inf, zero: bool = False) -> float:
    value = request.get(name, default)
    if value is None:
        raise DiagramError("missing_spec", target="pressure_vessel", spec=name)
    if (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
            or not (low <= value if zero else low < value) or value > high):
        raise DiagramError("out_of_range", target=name, spec=name, min=low, max=None if math.isinf(high) else high)
    return float(value)


def pressure_vessel(request: dict[str, Any]) -> dict[str, Any]:
    """Result with `ok`, `values` and `issues`; never raises for bad input."""
    try:
        if not isinstance(request, dict):
            raise DiagramError("invalid_option", target="pressure_vessel", option="request")
        allowed = {"diameter", "length", "design_pressure", "allowable_stress", "joint_efficiency",
                   "corrosion_allowance", "head", "density", "plate_step", "design_temperature"}
        unknown = sorted(map(str, set(request) - allowed))
        if unknown:
            raise DiagramError("invalid_option", target="pressure_vessel", option=unknown[0])
        D = _number(request, "diameter", high=20.0)
        length = _number(request, "length", high=200.0, zero=True)
        if request.get("design_pressure") is not None and isinstance(request["design_pressure"], (int, float)) \
                and not isinstance(request["design_pressure"], bool) and request["design_pressure"] <= 0:
            raise DiagramError("pressure_vessel_external")
        P = _number(request, "design_pressure", high=1e9)
        S = _number(request, "allowable_stress", high=1e9)
        E = _number(request, "joint_efficiency", 1.0, high=1.0)
        c = _number(request, "corrosion_allowance", 0.003, high=0.05, zero=True)
        rho = _number(request, "density", 7850.0, high=25000.0)
        step = _number(request, "plate_step", 0.001, high=0.05)
        head = request.get("head", "ellipsoidal")
        if head not in HEADS:
            raise DiagramError("invalid_option", target="pressure_vessel", option="head")
        if P > 0.385 * S * E:
            raise DiagramError("pressure_vessel_thick", limit=round(0.385 * S * E))
        if head == "hemispherical" and P > 0.665 * S * E:
            raise DiagramError("pressure_vessel_thick", limit=round(0.665 * S * E))

        R_corroded, D_corroded = D / 2 + c, D + 2 * c
        t_circ, t_long = shell_thickness(P, R_corroded, S, E)
        t_head = head_thickness(head, P, D_corroded, S, E)

        def nominal(t: float) -> float:
            needed = max(t, _MINIMUM) + c
            return math.ceil(needed / step - 1e-9) * step

        shell_nominal, head_nominal = nominal(max(t_circ, t_long)), nominal(t_head)
        mawp = min(shell_pressure(shell_nominal - c, R_corroded, S, E),
                   head_pressure(head, head_nominal - c, D_corroded, S, E))
        shell_mass = rho * math.pi * (D + shell_nominal) * shell_nominal * length
        head_mass = rho * head_area(head, D + head_nominal) * head_nominal
        volume = math.pi * D ** 2 / 4 * length + 2 * head_volume(head, D)
        issues = []
        if max(shell_nominal, head_nominal) > 0.038:  # UW-11(a)(5): butt welds above 1.5 in need full radiography
            issues.append(Issue(Severity.WARNING, "pressure_vessel_radiography", "issues.pressure_vessel_radiography",
                                Target("unit", None), {}))
        return {"ok": True, "issues": issues, "values": {
            "shell_circumferential": _q(t_circ, "m"), "shell_longitudinal": _q(t_long, "m"),
            "shell_required": _q(max(t_circ, t_long) + c, "m"), "shell_nominal": _q(shell_nominal, "m"),
            "head_required": _q(t_head + c, "m"), "head_nominal": _q(head_nominal, "m"),
            "mawp": _q(mawp, "Pa"), "hydrotest_pressure": _q(1.3 * mawp, "Pa"),
            "shell_mass": _q(shell_mass, "kg"), "head_mass": _q(head_mass, "kg"),
            "empty_mass": _q(shell_mass + 2 * head_mass, "kg"), "volume": _q(volume, "m3"),
            "water_mass": _q(1000 * volume, "kg"),
        }}
    except DiagramError as exc:
        return {"ok": False, "values": {}, "issues": [
            Issue(Severity.ERROR, exc.code, f"issues.{exc.code}", Target("unit", None), dict(exc.params))]}
