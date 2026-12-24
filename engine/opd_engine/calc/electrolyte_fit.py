"""Parameters of salts and amines from measurements, with their uncertainty (T349). SI units; molality in mol/kg of water.

`electrolyte_fit`, `kind`:

- "nrtl": the two energies τ(water, salt) and τ(salt, water) of the electrolyte NRTL model (Chen and Evans 1986, `electrolyte_nrtl.py`, α = 0.2) for one
  salt, from measured osmotic and mean activity coefficients.
- "pitzer": β⁰, β¹ and C^φ of Pitzer's equations (K. S. Pitzer and G. Mayorga, J. Phys. Chem. 77 (1973) 2300; b = 1.2, α = 2) for a salt with at least one
  univalent ion. The equations are linear in the parameters.
- "amine": the constant ln K = A + B/T of a protonated amine in Kent and Eisenberg's model (`acid_gas.py`), from measured pressures of CO2; each point gives
  one ln K and the line follows by linear regression. Without a carbamate, as for tertiary amines, or with the carbamate of MEA or DEA.

Least squares; the uncertainties are 95 % intervals from the scatter of the residuals and Student's t. They say how well the points fix the parameters, not
how good the model is.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from ..adapters.pitzer import charge, debye_huckel_slope
from ..electrolyte_nrtl import electrolyte_nrtl
from ..electrolytes import _HIGH, _LOW, SUBSTANCES
from .core import Problem, answer, choice, known, note, number, q, warning

NAMES = {"nrtl": ("tau_water_salt", "tau_salt_water"), "pitzer": ("beta0", "beta1", "c_phi"), "amine": ("constant_a", "constant_b")}


def nrtl(formula: str, T: float, m: float, tau: tuple[float, float]) -> tuple[float, float]:
    """Osmotic coefficient and ln of the mean activity coefficient."""
    a = electrolyte_nrtl({"substances": [{"formula": formula, "molality": m}], "temperature": T, "tau": {formula: list(tau)}})
    if not a["ok"]:
        raise Problem("electrolyte_fit_failed")
    return a["osmotic_coefficient"], math.log(a["mean_activity_coefficients"][formula]["molality"])


def pitzer_terms(formula: str, T: float, m: float) -> tuple[list[float], list[float]]:
    """φ and ln γ as [part without parameters, factor of β⁰, of β¹, of C^φ]."""
    ions = SUBSTANCES[formula]
    (zc, nc), (za, na) = ((charge(i), n) for i, n in sorted(ions.items(), key=lambda kv: -charge(kv[0])))
    nu, product = nc + na, abs(zc * za)
    strength = 0.5 * m * (nc * zc * zc + na * za * za)
    root = math.sqrt(strength)
    A = debye_huckel_slope(T)
    second, third = 2 * nc * na / nu, 2 * (nc * na) ** 1.5 / nu
    decay = math.exp(-2 * root)
    phi = [1 - product * A * root / (1 + 1.2 * root), m * second, m * second * decay, m * m * third]
    g = 2 * (1 - (1 + 2 * root) * decay) / (4 * strength)
    ln_gamma = [-product * A * (root / (1 + 1.2 * root) + 2 / 1.2 * math.log1p(1.2 * root)), m * second * 2, m * second * (g + decay), m * m * third * 1.5]
    return phi, ln_gamma


def _statistics(jacobian: np.ndarray, residuals: np.ndarray, names: tuple[str, ...]) -> tuple[list[float], np.ndarray]:
    """Half widths of the 95 % intervals and correlations."""
    from scipy.stats import t

    free = len(residuals) - jacobian.shape[1]
    scale = np.linalg.norm(jacobian, axis=0)
    if free < 1 or not np.all(scale > 0) or np.linalg.cond(jacobian / scale) > 1e7:
        raise Problem("electrolyte_fit_points", count=jacobian.shape[1] + 1)
    covariance = np.linalg.inv(jacobian.T @ jacobian) * float(residuals @ residuals) / free
    sigma = np.sqrt(np.diag(covariance))
    correlation = covariance / np.outer(sigma, sigma) if np.all(sigma > 0) else np.eye(len(names))
    return [float(s * t.ppf(0.975, free)) for s in sigma], correlation


def _salt(request: dict[str, Any], kind: str) -> dict[str, Any]:
    from scipy.optimize import least_squares

    formula = str(request.get("formula") or "")
    ions = SUBSTANCES.get(formula)
    if ions is None or len(ions) != 2:
        raise Problem("unknown_substance", formula=formula)
    if {"CO3-2", "HCO3-", "HSO4-"} & set(ions) or formula == "H2SO4":
        raise Problem("electrolyte_fit_weak")
    if kind == "pitzer" and min(abs(charge(i)) for i in ions) > 1:
        raise Problem("electrolyte_fit_valence")
    T = number(request, "temperature", 298.15, low=_LOW, high=_HIGH, closed=True)
    points: list[tuple[float, int, float]] = []  # molality, 0 for φ and 1 for ln γ, value
    rows = request.get("measurements")
    if not isinstance(rows, list) or not rows:
        raise Problem("missing_spec", spec="measurements")
    for row in rows:
        m = number(row, "molality", high=40.0)
        for k, name in enumerate(("osmotic_coefficient", "activity_coefficient")):
            if row.get(name) is not None:
                v = number(row, name, high=1000.0)
                points.append((m, k, math.log(v) if k else v))
    count = len(NAMES[kind])
    if len(points) <= count or len({m for m, *_ in points}) < 2:
        raise Problem("electrolyte_fit_points", count=count + 1)
    measured = np.array([v for *_, v in points])
    if kind == "pitzer":
        terms = [pitzer_terms(formula, T, m)[k] for m, k, _ in points]
        jacobian = np.array([t[1:] for t in terms])
        found, *_ = np.linalg.lstsq(jacobian, measured - np.array([t[0] for t in terms]), rcond=None)
        residuals = np.array([t[0] for t in terms]) + jacobian @ found - measured

        def model(m: float) -> tuple[float, float]:
            return tuple(t[0] + sum(a * b for a, b in zip(t[1:], found)) for t in pitzer_terms(formula, T, m))
    else:
        def misses(tau: np.ndarray) -> np.ndarray:
            at = {m: nrtl(formula, T, m, tuple(tau)) for m in {m for m, *_ in points}}
            return np.array([at[m][k] for m, k, _ in points]) - measured

        fits = [least_squares(misses, start, xtol=1e-12, ftol=1e-12, gtol=1e-12) for start in ((8.0, -4.0), (10.0, -5.0))]
        best = min(fits, key=lambda f: f.cost)
        found, residuals, jacobian = best.x, best.fun, best.jac
        if not (found[0] > 0 > found[1]):
            raise Problem("electrolyte_fit_failed")

        def model(m: float) -> tuple[float, float]:
            return nrtl(formula, T, m, tuple(found))
    half, correlation = _statistics(jacobian, residuals, NAMES[kind])
    largest = max(m for m, *_ in points)
    curve = [largest * ((i + 1) / 40) ** 2 for i in range(40)]
    line = [model(m) for m in curve]
    phis, gammas = ([float(r) for (_, k, _), r in zip(points, residuals) if k == which] for which in (0, 1))
    values = {"points": q(len(points), "1"), "largest_molality": q(largest, "mol/kg")}
    if phis:
        values["error_osmotic"] = q(math.sqrt(sum(r * r for r in phis) / len(phis)), "1")
    if gammas:
        values["error_activity"] = q(math.sqrt(sum(r * r for r in gammas) / len(gammas)), "1")
    table = [[m, "osmotic" if k == 0 else "activity", math.exp(v) if k else v, math.exp(v + r) if k else v + r, math.expm1(r) if k else r / v] for (m, k, v), r in zip(points, residuals)]
    return {"found": found, "half": half, "correlation": correlation, "values": values, "issues": [note("electrolyte_fit_range", value=round(largest, 2))],
            "columns": {"molality": {"unit": "mol/kg", "values": curve}, "osmotic_line": {"unit": "1", "values": [a for a, _ in line]}, "activity_line": {"unit": "1", "values": [math.exp(b) for _, b in line]}},
            "residuals": {"columns": [{"key": "molality", "unit": "free"}, {"key": "quantity", "unit": "option"}, {"key": "measured", "unit": "free"}, {"key": "fitted", "unit": "free"}, {"key": "relative_error", "unit": "free"}], "rows": table}}


def _amine(request: dict[str, Any]) -> dict[str, Any]:
    from scipy.optimize import brentq

    from .acid_gas import AMINE_T, AMINES, amine_constants, dissolve

    like = choice(request, "carbamate_like", ("none", "mea", "dea"), "none")
    rows = request.get("pressures")
    if not isinstance(rows, list) or not rows:
        raise Problem("missing_spec", spec="pressures")
    points = []
    for row in rows:
        T = number(row, "temperature", low=AMINE_T[0], high=AMINE_T[1], closed=True)
        strength, loading, p = number(row, "strength", high=2e4) / 1000, number(row, "loading", high=2.0), number(row, "co2_pressure", high=1e8)
        k, over, _ = amine_constants("mdea" if like == "none" else like, T)

        def miss(ln_k: float) -> float:
            k.base = math.exp(ln_k)
            return math.log(dissolve(k, strength, loading * strength, 0.0).co2 * over / p)

        if miss(-40.0) > 0 or miss(-5.0) < 0:
            raise Problem("electrolyte_fit_pressure", value=round(T - 273.15, 1))
        points.append((T, float(brentq(miss, -40.0, -5.0, xtol=1e-11)), p, strength, loading))
    if len(points) < 3 or len({T for T, *_ in points}) < 2:
        raise Problem("electrolyte_fit_points", count=3)
    jacobian = np.array([[1.0, 1 / T] for T, *_ in points])
    measured = np.array([v for _, v, *_ in points])
    found, *_ = np.linalg.lstsq(jacobian, measured, rcond=None)
    residuals = jacobian @ found - measured
    half, correlation = _statistics(jacobian, residuals, NAMES["amine"])
    table = []
    for T, _, p, strength, loading in points:
        k, over, _ = amine_constants("mdea" if like == "none" else like, T)
        k.base = math.exp(found[0] + found[1] / T)
        calculated = dissolve(k, strength, loading * strength, 0.0).co2 * over
        table.append([T, loading, p, calculated, calculated / p - 1])
    low, high = min(T for T, *_ in points), max(T for T, *_ in points)
    grid = [low + (high - low) * i / 30 for i in range(31)]
    return {"found": found, "half": half, "correlation": correlation, "issues": [note("electrolyte_fit_temperature", low=round(low - 273.15), high=round(high - 273.15))],
            "values": {"points": q(len(points), "1"), "error_ln_k": q(math.sqrt(float(residuals @ residuals) / len(points)), "1"), "pka_25": q(-(found[0] + found[1] / 298.15) / math.log(10), "1")},
            "columns": {"temperature": {"unit": "K", "values": grid}, "pka_line": {"unit": "1", "values": [-(found[0] + found[1] / T) / math.log(10) for T in grid]}},
            "residuals": {"columns": [{"key": "temperature", "unit": "K"}, {"key": "loading", "unit": "free"}, {"key": "measured_pressure", "unit": "Pa"}, {"key": "fitted_pressure", "unit": "Pa"}, {"key": "relative_error", "unit": "free"}], "rows": table}}


def electrolyte_fit(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    known(request, ("kind", "formula", "temperature", "measurements", "pressures", "carbamate_like"))
    kind = choice(request, "kind", NAMES, "nrtl")
    r = _amine(request) if kind == "amine" else _salt(request, kind)
    names = NAMES[kind]
    parameters = [[name, float(v), float(h), float(v - h), float(v + h)] for name, v, h in zip(names, r["found"], r["half"])]
    issues = r["issues"]
    if any(abs(v) < h for _, v, h, *_ in parameters):
        issues.append(warning("electrolyte_fit_loose"))
    pairs = [[names[i], names[j], float(r["correlation"][i, j])] for i in range(len(names)) for j in range(i + 1, len(names))]
    if any(abs(c) > 0.99 for *_, c in pairs):
        issues.append(note("electrolyte_fit_correlated"))
    return answer(r["values"], issues, columns=r["columns"], tables={
        "parameters": {"columns": [{"key": "parameter", "unit": "option"}, {"key": "best", "unit": "free"}, {"key": "half_width", "unit": "free"}, {"key": "lower", "unit": "free"}, {"key": "upper", "unit": "free"}], "rows": parameters},
        "correlations": {"columns": [{"key": "parameter", "unit": "option"}, {"key": "with", "unit": "option"}, {"key": "correlation", "unit": "1"}], "rows": pairs}, "residuals": r["residuals"]})
