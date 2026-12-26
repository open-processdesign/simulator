"""Molecular solid-liquid equilibrium (T194), using SI units.

Equality of chemical potentials gives ln(x_i gamma_i) = Hfus/R (1/Tm - 1/T)
+ delta_cp/R (Tm/T - 1 - ln(Tm/T)). See Gmehling et al., Chemical Thermodynamics
for Process Simulation (Wiley-VCH, 2012), and chemicals.solubility.solubility_eutectic.
Delta Cp is liquid minus solid and constant. The reference is pure subcooled
liquid, with negligible pressure correction. The model assumes one homogeneous
liquid and pure solids, with no solid solutions, compounds or polymorphs.
Brackets assume single crossings. Single-solid curves can be metastable.

solid_liquid(doc, request) accepts ordered document IDs in 'components' and
optional 'fusion' overrides keyed by ID: 'tm' (K), 'hfus' (J/mol), 'delta_cp'
(J/mol/K, default zero). Missing fusion values come from engine property data.
'activity' is 'document' (default) or 'ideal'. The first ID is the solid except
for the eutectic. Use these request types:

- 'solubility': 't_min', 't_max', optional 'points', and 'solvent_fractions'
  (the other components' mole fractions on a solute-free basis; binary defaults
  to [1]). The x column gives the saturated mole fraction of the first ID.
- 'saturation': 'mole_fractions', 't_min', optional 't_max' (default Tm).
- 'eutectic': two IDs, 't_min', optional 'points'. Both branches use the
  first ID's mole fraction and run from the eutectic to the pure melting points.
"""

from __future__ import annotations

import math
import sys
from dataclasses import asdict
from typing import Any

from fluids.constants import R
from pydantic import ValidationError
from scipy.optimize import brentq

from .adapter import Issue, Severity, Target
from .adapters.correlations import property_data
from .adapters.reference import EOS_PACKAGES, _Thermo
from .diagrams import DiagramError, _column, _subset
from .models import load


def _value(data: dict, key: str, low: float | None = None) -> float:
    if key not in data:
        raise DiagramError("missing_spec", spec=key)
    value = data[key]
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or (low is not None and value <= low)):
        raise DiagramError("out_of_range", spec=key, min=low, max=None)
    return float(value)


def _fractions(values: Any, count: int, name: str) -> list[float]:
    if (not isinstance(values, list) or len(values) != count
            or any(isinstance(x, bool) or not isinstance(x, (int, float)) or not 0 <= x <= 1 for x in values)
            or not math.isclose(total := sum(values), 1.0, rel_tol=0, abs_tol=1e-12)):
        raise DiagramError("invalid_option", option=name)
    return [x / total for x in values]


def _log_fusion(T: float, tm: float, hfus: float, delta_cp: float) -> float:
    d = (tm - T) / T
    value = (-hfus / tm * d + delta_cp * (d - math.log1p(d))) / R
    if not math.isfinite(value):
        raise ValueError("non-finite fusion activity")
    return value


def _grid(low: float, high: float, points: int) -> list[float]:
    return [low + (high - low) * (k / (points - 1)) for k in range(points - 1)] + [high]


def _solve(doc: dict, request: dict) -> dict:
    kind, activity = request.get("type"), request.get("activity", "document")
    if kind not in ("solubility", "saturation", "eutectic"):
        raise DiagramError("invalid_option", option="type")
    if activity not in ("ideal", "document"):
        raise DiagramError("invalid_option", option="activity")
    ids = request.get("components")
    minimum = 1 if kind == "saturation" else 2
    if (not isinstance(ids, list) or not all(isinstance(cid, str) for cid in ids)
            or len(ids) < minimum or (kind == "eutectic" and len(ids) != 2)):
        raise DiagramError("invalid_option", option="components")
    draft = {"format": "opd-flowsheet", "version": "0.1", "name": "solid-liquid",
             "components": doc.get("components", []), "thermo": doc.get("thermo", {"package": "IDEAL"}),
             "units": [], "streams": []}
    fs = _subset(load(draft), ids)
    package = fs.thermo.package if activity == "document" else "IDEAL"
    if package in EOS_PACKAGES or package == "IAPWS97":
        raise DiagramError("ternary_method", package=package)
    if package != "IDEAL" and fs.thermo.henry_components:
        raise DiagramError("invalid_option", option="henry_components")

    overrides = request.get("fusion", {})
    if (not isinstance(overrides, dict) or any(cid not in ids or not isinstance(row, dict)
            or row.keys() - {"tm", "hfus", "delta_cp"} for cid, row in overrides.items())):
        raise DiagramError("invalid_option", option="fusion")
    solids = ids if kind == "eutectic" else ids[:1]
    th = _Thermo(fs) if package != "IDEAL" and len(ids) > 1 else None
    constants = th.constants if th is not None else None
    model = th.flasher.liquid.GibbsExcessModel if th is not None else None
    fusion = {}
    for i, cid in enumerate(solids):
        row = overrides.get(cid, {})
        resolved = {}
        for key, attr, unit in (("tm", "Tms", "K"), ("hfus", "Hfus_Tms", "J/mol")):
            source = "input"
            if key in row:
                value = _value(row, key, 0)
            else:
                if constants is None:
                    constants, _ = property_data(fs.components[:len(solids)])
                value = getattr(constants, attr)[i]
                source = f"engine: thermo.ChemicalConstantsPackage.{attr}"
                if value is None or not math.isfinite(value) or value <= 0:
                    raise DiagramError("missing_spec", target=cid, spec=key)
            resolved[key] = {"value": float(value), "unit": unit, "source": source}
        cp = _value(row, "delta_cp") if "delta_cp" in row else 0.0
        resolved["delta_cp"] = {"value": cp, "unit": "J/(mol*K)",
                                "source": "input" if "delta_cp" in row else "neglected"}
        fusion[cid] = resolved
    values = [tuple(fusion[cid][key]["value"] for key in ("tm", "hfus", "delta_cp")) for cid in solids]
    out = {"ok": True, "type": kind, "activity_model": package, "fusion": fusion,
           "solid_model": "separate pure solids", "issues": [asdict(issue) for issue in th.issues] if th else []}

    def log_activity(i: int, T: float, xs: list[float]) -> float:
        x = xs[i]
        if x == 0:
            return -math.inf
        if x == 1 or model is None:
            return math.log(x)
        gamma = float(model.to_T_xs(T, xs).gammas()[i])
        if not math.isfinite(gamma) or gamma <= 0:
            raise ValueError("invalid liquid activity coefficient")
        return math.log(x) + math.log(gamma)

    def solubility(i: int, T: float, solvent: list[float]) -> float:
        target = _log_fusion(T, *values[i])
        if target == 0:
            return 1.0
        if model is None:
            x = math.exp(target)
            if x > 1:
                raise ValueError("no physical saturation mole fraction")
            return x

        def residual(x: float) -> float:
            xs = [(1 - x) * part for part in solvent]
            xs.insert(i, x)
            return log_activity(i, T, xs) - target

        # A logarithmic composition coordinate resolves dilute roots.
        return math.exp(brentq(lambda log_x: residual(math.exp(log_x)), math.log(sys.float_info.min), 0.0))

    low = _value(request, "t_min", 0)
    upper = min(v[0] for v in values)
    high = _value(request, "t_max", 0) if kind == "solubility" or (
        kind == "saturation" and "t_max" in request) else upper
    if high < low or (high == low and kind != "saturation"):
        if high == upper:  # There is no solid above the lower melting point.
            raise DiagramError("above_melting", kelvin=round(upper, 1), celsius=round(upper - 273.15, 1))
        raise DiagramError("out_of_range", spec="t_min", min=0, max=high)

    if kind == "saturation":
        xs = _fractions(request.get("mole_fractions"), len(ids), "mole_fractions")
        if xs[0] == 0:
            raise DiagramError("out_of_range", target=ids[0], spec="mole_fraction", min=0, max=1)

        def residual(T: float) -> float:
            return log_activity(0, T, xs) - _log_fusion(T, *values[0])

        if xs[0] == 1:
            if not low <= upper <= high:
                raise DiagramError("out_of_range", spec="tm", min=low, max=high)
            T = upper
        else:
            T = float(brentq(residual, low, high))
        return {**out, "temperature": T, "mole_fractions": xs}

    points = request.get("points", 41)
    if type(points) is not int or not 2 <= points <= 201:
        raise DiagramError("out_of_range", spec="points", min=2, max=201)
    if kind == "solubility":
        solvent = _fractions(request.get("solvent_fractions", [1.0]), len(ids) - 1, "solvent_fractions")
        temperatures = _grid(low, high, points)
        return {**out, "columns": {"temperature": _column("K", temperatures),
                "x": _column("1", [solubility(0, T, solvent) for T in temperatures])}}

    first = min(range(2), key=lambda i: values[i][0])
    other = 1 - first

    def composition(T: float) -> list[float]:
        x = solubility(first, T, [1.0])
        return [x, 1 - x] if first == 0 else [1 - x, x]

    def intersection(T: float) -> float:
        return log_activity(other, T, composition(T)) - _log_fusion(T, *values[other])

    T = float(brentq(intersection, low, high))
    xs = composition(T)
    if min(xs) <= 0:
        raise ValueError("eutectic is not an interior composition")
    branches = {}
    for i, cid in enumerate(ids):
        temperatures = _grid(T, values[i][0], points)
        own = [xs[i]] + [solubility(i, temp, [1.0]) for temp in temperatures[1:]]
        branches[cid] = {"temperature": _column("K", temperatures),
                         "x": _column("1", own if i == 0 else [1 - x for x in own])}
    return {**out, "eutectic": {"temperature": T, "mole_fractions": xs}, "branches": branches}


def solid_liquid(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Return a JSON-ready result, including an issue if validation or solving fails."""
    try:
        if not isinstance(doc, dict) or not isinstance(request, dict):
            raise DiagramError("invalid_option", option="document or request")
        return _solve(doc, request)
    except DiagramError as exc:
        code, params = exc.code, exc.params
        params.setdefault("target", "solid_liquid")
    except ValidationError:
        code, params = "invalid_document", {"where": "components or thermo", "detail": "invalid flowsheet data"}
    except Exception as exc:  # A property package can reject the data or a trial state.
        code, params = "calculation_failed", {"target": "solid_liquid", "detail": str(exc)}
    issue = Issue(Severity.ERROR, code, f"issues.{code}", Target("flowsheet"), params)
    return {"ok": False, "issues": [asdict(issue)]}
