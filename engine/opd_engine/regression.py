"""Fit binary parameters to vapour–liquid equilibrium data (T150).

`regress(doc, request)` reads `components` and `thermo` of the document. Request (SI units):

    {"i", "j", "data": [{"temperature", "pressure", "x", "y"?}, …], "alpha"?: number}

`x` and `y` are liquid and vapour mole fractions of `i`; `y` may be left out (P–x or T–x data).
For every point the bubble pressure and vapour composition at the measured T and x are compared
with the data, and the sum of squares of

    (P_calc/P_exp − 1) / 0.01     and     (y_calc − y_exp) / 0.01

is minimised (Barker, Aust. J. Chem. 6 (1953) 207, with y added where it was measured). T–x data
enter the same way, through the total pressure, so no iteration on temperature is needed.

Fitted: NRTL b_ij, b_ji (α fixed); WILSON and UNIQUAC b_ij, b_ji; Margules and van Laar A_ij, A_ji; PR and SRK k_ij. The answer
holds the parameters as document entries with source "regression", their standard errors and the
deviations per point. The document is not changed.

Measured y also allow the direct test of thermodynamic consistency (Van Ness, Pure Appl. Chem. 67
(1995) 859, with the index of its Table 1). See `_consistency`.
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Severity
from .adapters.reference import EOS_PACKAGES, _Thermo, binary_parameter_table
from .diagrams import DiagramError, _issue, _subset
from .models import BinaryParameter, Flowsheet, load

_SCALE = 0.01  # expected relative error in P and absolute error in y
_FITTED = {"NRTL": "nrtl_b", "WILSON": "wilson_b", "UNIQUAC": "uniquac_b", "PR": "kij", "PRSV": "kij", "SRK": "kij", "PCSAFT": "kij", "CPA": "kij",
           "TCPR": "kij", "BWRS": "kij", "LKP": "kij",
           "MARGULES": "margules_a", "VANLAAR": "vanlaar_a"}
# Several starts, because activity models have more than one local minimum (K).
_STARTS = {
    "nrtl_b": [(0.0, 0.0), (300.0, 300.0), (600.0, -100.0), (-100.0, 600.0), (-200.0, 100.0)],
    "wilson_b": [(0.0, 0.0), (-300.0, -300.0), (-600.0, 100.0), (100.0, -600.0), (150.0, 50.0)],
    "uniquac_b": [(0.0, 0.0), (-150.0, -150.0), (-400.0, 150.0), (150.0, -400.0), (100.0, 0.0)],
    "kij": [(0.0,)],
    "margules_a": [(0.0, 0.0)],
    "vanlaar_a": [(0.5, 0.5), (2.0, 1.0), (1.0, 2.0), (-0.5, -0.5)],
}
_LIMITS = {"kij": 0.9, "margules_a": 10.0, "vanlaar_a": 10.0}
_SCALES = {"kij": 0.05, "margules_a": 0.5, "vanlaar_a": 0.5}  # K for the others
_TEST_POINTS = 6  # fewer points with y do not support a consistency test
_POOR_INDEX = 6  # rms above 0.125


def _points(data: Any) -> list[tuple[float, float, float, float | None]]:
    if not isinstance(data, list):
        raise DiagramError("regression_data", row=1)
    points = []
    for row, item in enumerate(data, start=1):
        values = [item.get(k) if isinstance(item, dict) else None for k in ("temperature", "pressure", "x", "y")]
        T, P, x, y = values
        numeric = [v for v in values if v is not None]
        if (any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in numeric)
                or T is None or P is None or x is None or T <= 0 or P <= 0 or not 0 <= x <= 1
                or (y is not None and not 0 <= y <= 1)):
            raise DiagramError("regression_data", row=row)
        points.append((float(T), float(P), float(x), None if y is None else float(y)))
    return points


def _with_parameters(fs: Flowsheet, name: str, values: tuple[float, ...], fixed: list[BinaryParameter]) -> _Thermo:
    ids = [c.id for c in fs.components]
    pairs = [(ids[0], ids[1]), (ids[1], ids[0])][:len(values)]
    fitted = [BinaryParameter(i=i, j=j, name=name, value=float(v), source="regression") for (i, j), v in zip(pairs, values)]
    return _Thermo(fs.model_copy(update={"thermo": fs.thermo.model_copy(update={"binary_parameters": fixed + fitted})})).one_liquid()


def _bubble(th: _Thermo, T: float, x: float) -> tuple[float, float]:
    """Bubble pressure and vapour fraction of i."""
    if th.package in EOS_PACKAGES:
        result = th.flash_raw([x, 1 - x], T=T, VF=0.0)
        return float(result.P), float(result.gas.zs[0])
    # Modified Raoult: no iteration. A trace keeps UNIQUAC away from a division by zero.
    z = min(max(x, 1e-12), 1 - 1e-12)
    liquid = th.flasher.liquid.to(T=T, P=1e5, zs=[z, 1 - z])
    partial = [zi * g * p for zi, g, p in zip((z, 1 - z), liquid.gammas(), liquid.Psats())]
    return sum(partial), partial[0] / sum(partial)


def _consistency(pair: Flowsheet, points: list[tuple[float, float, float, float | None]]) -> dict[str, float] | None:
    """Direct test: root mean square of δln(γ1/γ2) and its index from 1 (best) to 10 (worst).

    The activity coefficients follow from the data through modified Raoult's law. A polynomial fitted
    to their excess Gibbs energy alone gives ln(γ1/γ2) by the Gibbs–Duhem equation; the measured ratio
    must scatter about it. No activity model takes part. The heat of mixing is neglected for data at
    constant pressure. Pure points of the data correct the vapour pressures.
    """
    import numpy as np

    usable = [p for p in points if p[3] is not None and 0 < p[2] < 1 and 0 < p[3] < 1]
    if len(usable) < _TEST_POINTS:
        return None
    ideal = _Thermo(pair.model_copy(update={"thermo": pair.thermo.model_copy(
        update={"package": "IDEAL", "binary_parameters": []})}))

    def saturation(T: float) -> Any:
        return np.array(ideal.flasher.liquid.to(T=T, P=1e5, zs=[0.5, 0.5]).Psats())

    correction = np.ones(2)
    for k, pure in enumerate((1.0, 0.0)):
        ratios = [P / saturation(T)[k] for T, P, x, _ in points if x == pure]
        if ratios:
            correction[k] = np.mean(ratios)
    x = np.array([p[2] for p in usable])
    logs = np.array([np.log([y * P / (x1 * Ps[0]), (1 - y) * P / ((1 - x1) * Ps[1])])
                     for T, P, x1, y in usable for Ps in [saturation(T) * correction]])
    if not np.all(np.isfinite(logs)):
        return None
    excess = x * logs[:, 0] + (1 - x) * logs[:, 1]
    # Redlich–Kister: G/RT = x1 x2 Σ a_k (x1 − x2)^k
    basis = np.polynomial.Polynomial([0, 1, -1])
    terms = [basis * np.polynomial.Polynomial([-1, 2]) ** k for k in range(min(4, len(usable) // 3))]
    # Divided by x1 x2 the fit would follow the noise at the ends, so the energy itself is fitted.
    coefficients = np.linalg.lstsq(np.column_stack([t(x) for t in terms]), excess, rcond=None)[0]
    ratio = sum(a * t.deriv()(x) for a, t in zip(coefficients, terms))
    rms = float(np.sqrt(np.mean((logs[:, 0] - logs[:, 1] - ratio) ** 2)))
    return {"rms": rms, "index": min(10, max(1, math.ceil(rms / 0.025)))}


def _fit(fs: Flowsheet, request: dict[str, Any]) -> dict[str, Any]:
    import numpy as np
    from scipy.optimize import least_squares

    package = fs.thermo.package
    if package not in _FITTED:
        raise DiagramError("regression_package", package=package)
    name = _FITTED[package]
    pair = _subset(fs, [request.get("i"), request.get("j")])
    if pair.thermo.henry_components:
        raise DiagramError("regression_package", package=f"{package} + Henry")
    points = _points(request.get("data"))
    # A pure component says nothing about the pair.
    used = [p for p in points if 0 < p[2] < 1]
    n_parameters = len(_STARTS[name][0])
    n_residuals = len(used) + sum(p[3] is not None for p in used)
    if len(used) < n_parameters or n_residuals <= n_parameters:
        raise DiagramError("regression_too_few", needed=max(3, n_parameters + 1))

    fixed: list[BinaryParameter] = []
    i, j = (c.id for c in pair.components)
    if name == "nrtl_b":
        alpha = request.get("alpha", next(r["value"] for r in binary_parameter_table(pair) if r["name"] == "nrtl_alpha"))
        if isinstance(alpha, bool) or not isinstance(alpha, (int, float)) or not 0 < alpha <= 1:
            raise DiagramError("out_of_range", target="alpha", spec="alpha", min=0, max=1)
        fixed.append(BinaryParameter(i=i, j=j, name="nrtl_alpha", value=float(alpha), source="regression"))
    elif name == "wilson_b":
        # a_ij belongs to b_ij: keep the values now in use and save them with the fit.
        fixed += [BinaryParameter(i=r["i"], j=r["j"], name="wilson_a", value=r["value"], source="regression")
                  for r in binary_parameter_table(pair) if r["name"] == "wilson_a"]

    def residuals(values: Any) -> Any:
        try:
            th = _with_parameters(pair, name, tuple(values), fixed)
            out = []
            for T, P, x, y in used:
                P_calc, y_calc = _bubble(th, T, x)
                out.append((P_calc / P - 1) / _SCALE)
                if y is not None:
                    out.append((y_calc - y) / _SCALE)
            result = np.array(out, dtype=float)
        except (ValueError, ArithmeticError, AttributeError):
            result = np.full(n_residuals, 1e4)
        return np.where(np.isfinite(result), np.clip(result, -1e4, 1e4), 1e4)

    limit = _LIMITS.get(name, 5000.0)
    best = None
    for start in _STARTS[name]:
        found = least_squares(residuals, start, bounds=(-limit, limit), x_scale=_SCALES.get(name, 200.0),
                              diff_step=1e-4 if name in _SCALES else 1e-5)
        best = found if best is None or found.cost < best.cost else best
        if best.cost < 1e-12:  # the data are met exactly; another start cannot do better
            break
    # Data of an ideal liquid fix only a combination of the parameters. The search then walks along a line of equally good
    # answers until it runs out of steps, which is no failure if the data are met (cost 1e-6: within 0.002 %).
    if not (best.success or best.cost < 1e-6) or float(np.max(np.abs(best.fun))) >= 1e4:
        raise DiagramError("regression_failed")

    issues = []
    if float(np.max(np.abs(best.x))) > 0.99 * limit:
        issues.append(_issue(Severity.WARNING, "regression_limit"))
    normal = best.jac.T @ best.jac
    variance = 2 * best.cost / (n_residuals - n_parameters)
    errors: list[float | None]
    if np.linalg.cond(normal) < 1e12:
        errors = [float(math.sqrt(v)) for v in np.diag(np.linalg.inv(normal)) * variance]
    else:
        errors = [None] * n_parameters
        issues.append(_issue(Severity.WARNING, "regression_undetermined"))

    th = _with_parameters(pair, name, tuple(best.x), fixed)
    calculated = [_bubble(th, T, x) for T, _, x, _ in points]
    P_dev = [abs(c[0] / p[1] - 1) for c, p in zip(calculated, points)]
    y_dev = [abs(c[1] - p[3]) for c, p in zip(calculated, points) if p[3] is not None]
    if sum(P_dev) / len(P_dev) > 0.05:
        issues.append(_issue(Severity.WARNING, "regression_poor_fit", percent=round(100 * sum(P_dev) / len(P_dev), 1)))
    consistency = _consistency(pair, points)
    if consistency and consistency["index"] >= _POOR_INDEX:
        issues.append(_issue(Severity.WARNING, "regression_inconsistent", index=consistency["index"]))
    pairs = [(i, j), (j, i)][:n_parameters]
    return {
        "parameters": [p.model_dump(exclude_none=True) for p in fixed]
        + [{"i": a, "j": b, "name": name, "value": float(v), "source": "regression"} for (a, b), v in zip(pairs, best.x)],
        "standard_errors": [{"i": a, "j": b, "name": name, "value": e} for (a, b), e in zip(pairs, errors)],
        "pressure_deviation": sum(P_dev) / len(P_dev),
        "vapor_deviation": sum(y_dev) / len(y_dev) if y_dev else None,
        "consistency": consistency,
        "columns": {
            "temperature": {"unit": "K", "values": [p[0] for p in points]},
            "x": {"unit": "1", "values": [p[2] for p in points]},
            "pressure": {"unit": "Pa", "values": [p[1] for p in points]},
            "pressure_calculated": {"unit": "Pa", "values": [c[0] for c in calculated]},
            "y": {"unit": "1", "values": [p[3] for p in points]},
            "y_calculated": {"unit": "1", "values": [c[1] for c in calculated]},
        },
        "issues": issues,
    }


def regress(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Result with `ok`, `parameters`, `columns` and `issues`; never raises for bad input."""
    draft = {"format": "opd-flowsheet", "version": "0.1", "name": doc.get("name") or "draft",
             "components": doc.get("components", []), "thermo": doc.get("thermo", {"package": "NRTL"}),
             "units": [], "streams": []}
    try:
        return {"ok": True, **_fit(load(draft), request)}
    except DiagramError as exc:
        issue = _issue(Severity.ERROR, exc.code, **exc.params)
    except ValueError as exc:
        issue = _issue(Severity.ERROR, "unknown_component_data", detail=str(exc))
    return {"ok": False, "parameters": [], "columns": {}, "issues": [issue]}
