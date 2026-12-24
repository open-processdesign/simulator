"""Phase diagrams and pure-component property curves (T143).

`diagram(doc, request)` reads only `components` and `thermo` of a flowsheet document and uses
the same property methods and binary parameters as the solver. Requests (SI units):

    {"type": "txy", "i", "j", "pressure"}        bubble and dew temperatures of a pair
    {"type": "pxy", "i", "j", "temperature"}     bubble and dew pressures of a pair
    {"type": "envelope", "mole_fractions"}       P–T envelope of a mixture (PR, SRK)
    {"type": "pure", "component", "t_min", "t_max"}   properties of one component against T

    {"type": "ternary_lle"} and {"type": "residue_curves"}   for three components (see ternary.py)
    {"type": "mccabe_thiele", "unit"}            construction for a solved column (see mccabe.py)

The last one also reads the units, streams and results of the document.
`i` is the component on the composition axis. An optional `points` sets the resolution. Every
answer has `columns` ({name: {"unit", "values"}}, a missing value is null) and `issues`.

The envelope is traced by Newton's method with a specified variable that changes along the
curve, which passes the critical point (Michelsen, Fluid Phase Equilib. 4 (1980) 1).
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Issue, Severity, Target
from .adapters.reference import EOS_PACKAGES, _Thermo
from .models import Flowsheet, load

_MAX_POINTS = 201


class DiagramError(Exception):
    def __init__(self, code: str, **params: Any) -> None:
        super().__init__(code)
        self.code = code
        self.params = params


def _column(unit: str, values: list[float | None]) -> dict[str, Any]:
    return {"unit": unit, "values": values}


def _number(request: dict[str, Any], name: str, low: float = 0.0) -> float:
    value = request.get(name)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= low:
        raise DiagramError("out_of_range", target=name, spec=name, min=low, max=None)
    return float(value)


def _subset(fs: Flowsheet, ids: list[str]) -> Flowsheet:
    """The same thermo setup for some of the components, in the given order."""
    by_id = {c.id: c for c in fs.components}
    unknown = [c for c in ids if c not in by_id]
    if unknown or len(set(ids)) != len(ids):
        raise DiagramError("unknown_component", components=unknown or ids)
    keep = set(ids)
    return fs.model_copy(update={"components": [by_id[c] for c in ids], "thermo": fs.thermo.model_copy(update={
        "binary_parameters": [p for p in fs.thermo.binary_parameters if p.i in keep and p.j in keep],
        "henry_components": [c for c in fs.thermo.henry_components if c in keep]})})


def _binary(fs: Flowsheet, request: dict[str, Any], kind: str) -> dict[str, Any]:
    """T-x-y at fixed pressure or P-x-y at fixed temperature for a pair."""
    ids = [request.get("i"), request.get("j")]
    th = _Thermo(_subset(fs, ids)).one_liquid()
    points = min(max(int(request.get("points", 41)), 3), _MAX_POINTS)
    fixed, solved, unit = ("P", "T", "K") if kind == "txy" else ("T", "P", "Pa")
    given = _number(request, "pressure" if kind == "txy" else "temperature")
    grid = [k / (points - 1) for k in range(points)]
    # Raoult-type methods only extrapolate the vapour pressure above a component's critical point.
    solutes = set(th._fs.thermo.henry_components)
    limits = [math.inf if fs.thermo.package in EOS_PACKAGES else Tc for Tc in th.constants.Tcs]

    def saturation(z: float, VF: float) -> tuple[float | None, float | None]:
        """(T or P, mole fraction of i in the other phase) at the bubble or dew point."""
        try:
            res = th.flash_raw([z, 1 - z], **{fixed: given, "VF": VF})
            other = res.gas if VF == 0 else res.liquid0
            value = float(getattr(res, solved))
            if any(res.T > Tc for zi, Tc, cid in zip((z, 1 - z), limits, ids)
                   if zi > 0 and (cid not in solutes or zi == 1)):
                return None, None
            return value, (z if z in (0.0, 1.0) or other is None else float(other.zs[0]))
        except Exception:  # above a critical point, or no convergence: a gap in the curve
            return None, None

    bubble = [saturation(x, 0.0) for x in grid]
    dew = [saturation(y, 1.0) for y in grid]
    if all(v is None for v, _ in bubble):
        raise DiagramError("diagram_no_equilibrium")
    issues = list(th.issues)
    if any(v is None for v, _ in bubble + dew):
        issues.append(_issue(Severity.WARNING, "diagram_gaps"))
    y = [y for _, y in bubble]
    known = [v for v in y if v is not None]
    # A liquid whose equilibrium vapour gets leaner in i as x_i rises is unstable: it splits. The
    # curves assume one liquid, so an azeotrope found on them would not be a real one.
    splits = any(b < a - 1e-9 for a, b in zip(known, known[1:]))
    if splits:
        issues.append(_issue(Severity.WARNING, "diagram_two_liquids"))
    return {
        "columns": {
            "x": _column("1", grid),
            "bubble": _column(unit, [v for v, _ in bubble]),
            "y": _column("1", y),
            "dew": _column(unit, [v for v, _ in dew]),
        },
        "azeotropes": [] if splits else _azeotropes(grid, y, saturation, solved, unit),
        "issues": issues,
    }


def _azeotropes(grid: list[float], y: list[float | None], saturation: Any, solved: str, unit: str) -> list[dict[str, Any]]:
    """Compositions with y = x, refined by bisection on y − x between grid points."""
    found = []
    inner = [(x, v - x) for x, v in zip(grid, y) if v is not None and 0 < x < 1]
    for (a, fa), (b, fb) in zip(inner, inner[1:]):
        if fa * fb > 0 or fa == fb:
            continue
        for _ in range(40):
            mid = 0.5 * (a + b)
            other = saturation(mid, 0.0)[1]
            if other is None:
                break
            if (other - mid) * fa > 0:
                a = mid
            else:
                b = mid
        x = 0.5 * (a + b)
        value = saturation(x, 0.0)[0]
        if value is not None:
            found.append({"x": {"value": x, "unit": "1"},
                          "temperature" if solved == "T" else "pressure": {"value": value, "unit": unit}})
    return found


# ---------------------------------------------------------------------- P–T envelope


def _envelope(fs: Flowsheet, request: dict[str, Any]) -> dict[str, Any]:
    if fs.thermo.package not in EOS_PACKAGES:
        raise DiagramError("envelope_needs_eos")
    fractions = request.get("mole_fractions") or {}
    ids = [c.id for c in fs.components if fractions.get(c.id, 0) > 0]
    unknown = [c for c in fractions if c not in {k.id for k in fs.components}]
    if unknown:
        raise DiagramError("unknown_component", components=unknown)
    if len(ids) < 2:
        raise DiagramError("envelope_needs_mixture")
    th = _Thermo(_subset(fs, ids)).one_liquid()
    total = math.fsum(fractions[c] for c in ids)
    curve, critical = _trace_envelope(th, [fractions[c] / total for c in ids])
    split = next((k for k, p in enumerate(curve) if p[2] == "bubble"), len(curve))
    issues = list(th.issues)
    if critical is None or curve[-1][1] > 1.5 * curve[0][1]:  # not traced back to low pressure
        issues.append(_issue(Severity.WARNING, "envelope_incomplete"))
    return {
        "columns": {
            "temperature": _column("K", [p[0] for p in curve]),
            "pressure": _column("Pa", [p[1] for p in curve]),
        },
        # Rows before this index are dew points, the others bubble points.
        "bubble_from": split,
        "critical": _state_point(critical),
        "cricondentherm": _state_point(_extreme(curve, 0) if critical else None),
        "cricondenbar": _state_point(_extreme(curve, 1) if critical else None),
        "issues": issues,
    }


def _state_point(point: tuple[float, float] | None) -> dict[str, Any] | None:
    if point is None:
        return None
    return {"temperature": {"value": point[0], "unit": "K"}, "pressure": {"value": point[1], "unit": "Pa"}}


def _extreme(curve: list[tuple[float, float, str]], axis: int) -> tuple[float, float]:
    """The point of highest T (axis 0) or P (axis 1), refined by a parabola through 3 points."""
    k = max(range(len(curve)), key=lambda n: curve[n][axis])
    if not 0 < k < len(curve) - 1:
        return curve[k][0], curve[k][1]
    a, b, c = (curve[k + d] for d in (-1, 0, 1))
    other = 1 - axis
    s0, s2 = a[other] - b[other], c[other] - b[other]
    f0, f2 = a[axis] - b[axis], c[axis] - b[axis]
    curvature = (f0 / s0 - f2 / s2) / (s0 - s2) if s0 * s2 < 0 else 0.0
    if curvature >= 0:
        return b[0], b[1]
    slope = f0 / s0 - curvature * s0
    s = -slope / (2 * curvature)
    point = [0.0, 0.0]
    point[axis], point[other] = b[axis] + slope * s + curvature * s * s, b[other] + s
    return point[0], point[1]


def _hermite(s: float, a: float, b: float, slope_a: float, slope_b: float) -> float:
    """Value at s in 0…1 of the cubic through a and b with these slopes in s."""
    r = 1 - s
    return float(a * (1 + 2 * s) * r * r + b * s * s * (3 - 2 * s) + slope_a * s * r * r - slope_b * s * s * r)


def _trace_envelope(th: _Thermo, z: list[float], start_pressure: float = 1e5,
                    max_points: int = 400) -> tuple[list[tuple[float, float, str]], tuple[float, float] | None]:
    """Dew curve from `start_pressure` to the critical point, then the bubble curve back down.

    Unknowns: ln K_i (incipient phase w_i = K_i z_i), ln T and ln P. Equations:
    ln K_i + ln φ_i(w) − ln φ_i(z) = 0, Σ z_i (K_i − 1) = 0 and one specified variable."""
    import numpy as np

    n = len(z)
    gas, liquid = th.flasher.gas, th.flasher.liquid

    def ln_phi(x: list[float], T: float, P: float) -> Any:
        """Fugacity coefficients of the root with the lower Gibbs energy."""
        options = [np.array(phase.to(T=T, P=P, zs=x).lnphis()) for phase in (gas, liquid)]
        return min(options, key=lambda phi: float(np.dot(x, phi)))

    def equations(X: Any) -> Any:
        K, T, P = np.exp(X[:n]), math.exp(X[n]), math.exp(X[n + 1])
        w = np.array(z) * K
        x = [float(v) for v in w / w.sum()]
        return np.append(X[:n] + ln_phi(x, T, P) - ln_phi(z, T, P), w.sum() - 1.0)

    def jacobian(X: Any, spec: int) -> Any:
        J = np.zeros((n + 2, n + 2))
        for k in range(n + 2):
            h = 1e-6
            up, down = X.copy(), X.copy()
            up[k] += h
            down[k] -= h
            J[:-1, k] = (equations(up) - equations(down)) / (2 * h)
        J[-1, spec] = 1.0
        return J

    def newton(X: Any, spec: int, value: float) -> tuple[Any, Any, int] | None:
        X = X.copy()
        for iteration in range(1, 16):
            residual = np.append(equations(X), X[spec] - value)
            J = jacobian(X, spec)
            step = np.linalg.solve(J, -residual)
            if not np.all(np.isfinite(step)):
                return None
            step *= min(1.0, 0.5 / max(float(np.max(np.abs(step))), 1e-300))
            X = X + step
            if float(np.max(np.abs(step))) < 1e-8:
                return X, J, iteration
        return None

    first = th.flash_raw(z, P=start_pressure, VF=1.0)
    X = np.array([math.log(max(float(x), 1e-300) / zi) for x, zi in zip(first.liquid0.zs, z)]
                 + [math.log(first.T), math.log(start_pressure)])
    spec, size = n + 1, 0.15
    solved = newton(X, spec, float(X[spec]))
    if solved is None:
        raise DiagramError("diagram_no_equilibrium")
    X, J, _ = solved
    curve = [(math.exp(X[n]), math.exp(X[n + 1]), "dew")]
    critical = None
    direction = np.zeros(n + 2)
    direction[spec] = 1.0
    unit = np.zeros(n + 2)
    unit[-1] = 1.0
    while len(curve) < max_points:
        tangent = np.linalg.solve(J, unit)  # dX/dX_spec
        if float(np.dot(tangent, direction)) < 0:
            tangent = -tangent
        new_spec = int(np.argmax(np.abs(tangent)))
        tangent = tangent / abs(tangent[new_spec])
        K_now, K_rate = X[:n], tangent[:n]
        k = int(np.argmax(np.abs(K_now)))
        step = size
        # ln K = 0 for every component at the critical point, where the trivial solution also
        # sits: step over it instead of landing on it.
        if critical is None and K_now[k] * K_rate[k] < 0:
            distance = abs(K_now[k] / K_rate[k])
            if distance < 2 * step:
                step = max(2 * distance, 0.02) if distance < 0.1 else 0.5 * distance
        result = None
        while step > 1e-4:
            guess = X + step * tangent
            try:
                result = newton(guess, new_spec, float(guess[new_spec]))
            except (ValueError, ArithmeticError, np.linalg.LinAlgError):
                result = None
            trivial = result is not None and float(np.max(np.abs(result[0][:n]))) < 1e-5
            jumped = result is not None and float(np.max(np.abs(result[0][n:] - X[n:]))) > 0.3
            if result is not None and not trivial and not jumped:
                break
            result = None
            step *= 0.5
        if result is None:
            break
        new, J, iterations = result
        direction = tangent
        if critical is None and new[k] * X[k] < 0:
            # Cubic in ln K_k with the slopes at both ends; a straight line was up to 0.9 K and 1.2 % off (T1322).
            s, width = float(X[k] / (X[k] - new[k])), float(new[k] - X[k])
            ahead = np.linalg.solve(J, unit)
            critical = tuple(math.exp(_hermite(s, X[m], new[m], width * tangent[m] / tangent[k], width * ahead[m] / ahead[k])) for m in (n, n + 1))
            curve.append((*critical, "dew"))
        X = new
        T, P = math.exp(X[n]), math.exp(X[n + 1])
        if critical is not None and P < start_pressure:
            break
        curve.append((T, P, "dew" if critical is None else "bubble"))
        if P > 2e8 or T < 0.3 * min(th.constants.Tcs):
            break
        size = min(size * (1.4 if iterations <= 4 else 1.0 if iterations <= 6 else 0.6), 0.25)
    return curve, critical


# ------------------------------------------------------------------ pure components


def _pure(fs: Flowsheet, request: dict[str, Any]) -> dict[str, Any]:
    """Correlated properties of one component; null outside a correlation's valid range."""
    cid = request.get("component")
    th = _Thermo(_subset(fs, [cid]).model_copy(update={"thermo": fs.thermo.model_copy(
        update={"package": "PR" if fs.thermo.package in EOS_PACKAGES else "IDEAL",
                "binary_parameters": [], "henry_components": []})}))
    t_min, t_max = _number(request, "t_min"), _number(request, "t_max")
    if t_max <= t_min:
        raise DiagramError("out_of_range", target="t_max", spec="t_max", min=t_min, max=None)
    points = min(max(int(request.get("points", 41)), 2), _MAX_POINTS)
    grid = [t_min + (t_max - t_min) * k / (points - 1) for k in range(points)]
    M, Tc = th.constants.MWs[0] * 1e-3, th.constants.Tcs[0]
    props = th.props

    def values(name: str, convert: Any = float, below_critical: bool = True) -> list[float | None]:
        source = getattr(props, name)[0]
        out: list[float | None] = []
        for T in grid:
            value = None
            if (not below_critical or T < Tc) and _in_range(source, T):
                value = source.T_dependent_property(T)
            out.append(convert(value) if value is not None and math.isfinite(value) else None)
        return out

    return {
        "columns": {
            "temperature": _column("K", grid),
            "vapor_pressure": _column("Pa", values("VaporPressures")),
            "heat_of_vaporization": _column("J/mol", values("EnthalpyVaporizations")),
            "liquid_density": _column("kg/m3", values("VolumeLiquids", lambda V: M / V)),
            "liquid_heat_capacity": _column("J/mol/K", values("HeatCapacityLiquids")),
            "gas_heat_capacity": _column("J/mol/K", values("HeatCapacityGases", below_critical=False)),
            "liquid_viscosity": _column("Pa.s", values("ViscosityLiquids")),
            "gas_viscosity": _column("Pa.s", values("ViscosityGases", below_critical=False)),
        },
        "issues": [],
    }


def _in_range(source: Any, T: float) -> bool:
    limits = getattr(source, "T_limits", {}).get(getattr(source, "method", None))
    return limits is None or limits[0] <= T <= limits[1]


# ---------------------------------------------------------------------------- entry


def _issue(severity: Severity, code: str, **params: Any) -> Issue:
    return Issue(severity, code, f"issues.{code}", Target("thermo", None), params)


def diagram(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Result with `ok`, `type`, `columns` and `issues` (Issue objects); never raises for bad input."""
    kind = request.get("type")
    draft = {"format": "opd-flowsheet", "version": "0.1", "name": doc.get("name") or "draft",
             "components": doc.get("components", []), "thermo": doc.get("thermo", {"package": "PR"}),
             "units": [], "streams": []}
    try:
        fs = load(draft)
        if fs.thermo.package == "IAPWS97" and kind != "pure":
            raise DiagramError("unsupported_thermo", package="IAPWS97", engine="reference")
        if kind in ("txy", "pxy"):
            result = _binary(fs, request, kind)
        elif kind == "envelope":
            result = _envelope(fs, request)
        elif kind == "pure":
            result = _pure(fs, request)
        elif kind == "mccabe_thiele":
            from .mccabe import mccabe_thiele

            result = mccabe_thiele(load(doc), doc.get("results") or {}, request)
        elif kind in ("ternary_lle", "residue_curves"):
            from . import ternary

            result = ternary.lle(fs, request) if kind == "ternary_lle" else ternary.residue_curves(fs, request)
        else:
            raise DiagramError("invalid_option", target="diagram", option="type")
    except DiagramError as exc:
        return {"ok": False, "type": kind, "columns": {}, "issues": [_issue(Severity.ERROR, exc.code, **exc.params)]}
    except ValueError as exc:  # invalid document, or a component without data
        return {"ok": False, "type": kind, "columns": {},
                "issues": [_issue(Severity.ERROR, "unknown_component_data", detail=str(exc))]}
    return {"ok": True, "type": kind, **result}
