"""Constant-molar-overflow equilibrium stages with liquid reaction (T227).

Request: feed (component: mol/s), relative_volatilities (component: positive alpha,
same on each stage), stages (including total condenser 1 and partial reboiler N),
feed_stage (2..N, saturated liquid), distillate_rate (mol/s), reflux_ratio (L/D).
Optionally give reaction with stoichiometry (one isomolar reaction, caller supplies
balanced coefficients) and reactive_stages, a list of stage specifications (2..N).
An equilibrium stage spec has stage and equilibrium_constant (dimensionless),
or temperature (K) and the engine's ln_k correlation (a + b/T + c ln T).
A kinetic stage spec instead has stage, temperature (K), pressure (Pa),
molar_volume (m³/mol) and liquid_holdup (m³) or catalyst_mass (kg), as appropriate
for the concentration-based engine rate law given in reaction (k0, orders, Ea,
per, reverse and adsorption as in adapters.kinetics).

Seader, Henley & Roper, Separation Process Principles, 3rd ed., ch. 10: steady
stage component balances are inflow + nu * extent = outflow, with
y_i = alpha_i x_i / sum(alpha x) on equilibrium stages. The initial nonreactive
profile uses the rigorous column's tridiagonal balance solver with frozen K.
The final solve adjusts compositions and reaction extents together, enforcing
liquid normalization and each stage's reaction condition. Equilibrium uses
sum(nu_i ln x_i) = ln K (ideal liquid activities, same convention as
adapters.equilibrium); kinetic extent is the engine rate times liquid volume or
catalyst mass. The total condenser sets reflux and distillate compositions equal
to its incoming vapour. No energy balance, temperature prediction or property
package is used. Conversion is net consumption divided by feed for each reactant.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict
from typing import Any

from .adapter import Severity
from .adapters.column import _thomas
from .adapters.equilibrium import correlation_ln_k
from .adapters.kinetics import parse_rate_laws, rates
from .diagrams import DiagramError, _issue, _number

_TARGET = "reactive_distillation"


def _invalid(name: str) -> DiagramError:
    return DiagramError("invalid_option", target=_TARGET, option=name)


def _stage(spec: dict[str, Any], key: str, last: int) -> int:
    value = spec.get(key)
    if type(value) is not int or not 2 <= value <= last:
        raise DiagramError("out_of_range", target=_TARGET, spec=key, min=2, max=last)
    return value - 1


def _reaction(request: dict[str, Any], ids: list[str], count: int) -> tuple:
    import numpy as np

    selected = request.get("reactive_stages", [])
    reaction = request.get("reaction")
    if not isinstance(selected, list):
        raise _invalid("reactive_stages")
    if not selected and reaction is None:
        return np.zeros(len(ids)), None, {}
    if not selected or not isinstance(reaction, dict):
        raise _invalid("reaction")
    stoich = reaction.get("stoichiometry")
    if not isinstance(stoich, dict) or stoich.keys() - set(ids):
        raise _invalid("stoichiometry")
    if any(type(v) not in (int, float) or not math.isfinite(v) for v in stoich.values()):
        raise _invalid("stoichiometry")
    nu = np.array([float(stoich.get(cid, 0)) for cid in ids])
    if nu.min() >= 0 or nu.max() <= 0 or abs(nu.sum()) > 1e-12 * sum(abs(nu)):
        raise _invalid("stoichiometry")

    conditions = {}
    law = None
    for spec in selected:
        if not isinstance(spec, dict):
            raise _invalid("reactive_stages")
        j = _stage(spec, "stage", count)
        if j in conditions:
            raise _invalid("reactive_stages")
        if "equilibrium_constant" in spec or "ln_k" in spec:
            if "ln_k" in spec:
                correlation = spec["ln_k"]
                if (not isinstance(correlation, dict) or not correlation
                        or correlation.keys() - {"a", "b", "c"}
                        or any(type(v) not in (float, int) for v in correlation.values())
                        or "equilibrium_constant" in spec):
                    raise _invalid("ln_k")
                conditions[j] = correlation_ln_k(correlation, _number(spec, "temperature"))
            else:
                conditions[j] = math.log(_number(spec, "equilibrium_constant"))
            continue
        if law is None:
            from .adapters.reference import _check_kinetics
            from .models import Unit

            unit = Unit(id=_TARGET, type="cstr", options={"reactions": [reaction], "phase": "liquid"})
            problems = _check_kinetics(unit, ids)
            if problems:
                raise DiagramError(problems[0].code, **problems[0].params)
            law = parse_rate_laws([reaction], ids)[0]
        size = "catalyst_mass" if law.per_mass else "liquid_holdup"
        conditions[j] = tuple(_number(spec, key) for key in ("temperature", "pressure", "molar_volume", size))
    return nu, law, conditions


def _calculate(request: dict[str, Any]) -> dict[str, Any]:
    import numpy as np
    from scipy.optimize import least_squares

    count = request.get("stages")
    if type(count) is not int or count < 2:
        raise DiagramError("out_of_range", target=_TARGET, spec="stages", min=2, max=None)
    feed_stage = _stage(request, "feed_stage", count)
    feed, alpha = request.get("feed"), request.get("relative_volatilities")
    if (not isinstance(feed, dict) or not feed or not isinstance(alpha, dict)
            or not all(isinstance(cid, str) for cid in alpha) or feed.keys() - alpha.keys()):
        raise _invalid("feed or relative_volatilities")
    ids = list(alpha)
    volatilities = np.array([_number(alpha, cid) for cid in ids])
    volatilities /= volatilities.max()
    if any(type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in feed.values()):
        raise _invalid("feed")
    amounts = np.array([float(feed.get(cid, 0)) for cid in ids])
    total = math.fsum(amounts)
    distillate = _number(request, "distillate_rate")
    reflux = _number(request, "reflux_ratio")
    if distillate >= total:
        raise DiagramError("column_distillate_rate", D=distillate, F=total)

    nu, law, options = _reaction(request, ids, count)
    if (any(not isinstance(spec, tuple) for spec in options.values())
            and np.any((nu < 0) & (amounts == 0)) and np.any((nu > 0) & (amounts == 0))):
        raise DiagramError("column_not_converged", iterations=0, reason="reaction participants unavailable")
    active = (amounts > 0) | (nu != 0)
    reactive = nu != 0
    composition = amounts / total
    feed_flows = np.zeros((count, len(ids)))
    feed_flows[feed_stage] = composition
    # Work in units of total feed molar flow to scale the nonlinear residuals.
    d = distillate / total
    vapor = np.full(count, (reflux + 1) * d)
    vapor[0] = 0
    liquid = np.full(count, reflux * d)
    liquid[feed_stage:] += 1
    liquid[-1] = 1 - d
    liquid_out = liquid.copy()
    liquid_out[0] += d
    sub = np.r_[0, liquid[:-1]]
    initial = []
    for i in np.flatnonzero(active):
        ki = volatilities[i] / (volatilities @ composition)
        initial.append(_thomas(sub.tolist(), (-(liquid_out + vapor * ki)).tolist(),
                               np.r_[vapor[1:] * ki, 0].tolist(), (-feed_flows[:, i]).tolist()))
    start = np.maximum(np.array(initial).T, 1e-5)
    start /= start.sum(axis=1, keepdims=True)
    nvars = start.size

    def state(values: Any) -> tuple:
        x = np.zeros_like(feed_flows)
        x[:, active] = values[:nvars].reshape(start.shape)
        y = x * volatilities
        y /= y.sum(axis=1, keepdims=True)
        y[0] = y[1]  # total condenser has no outgoing vapour
        extent = np.zeros(count)
        extent[list(options)] = values[nvars:]
        balance = feed_flows + extent[:, None] * nu - liquid_out[:, None] * x - vapor[:, None] * y
        balance[1:] += liquid[:-1, None] * x[:-1]
        balance[:-1] += vapor[1:, None] * y[1:]
        conditions = []
        for j, spec in options.items():
            if isinstance(spec, tuple):
                T, P, vm, size = spec
                conditions.append(extent[j] - size * rates([law], T, P, x[j].tolist(), vm)[0] / total)
            else:
                conditions.append(nu[reactive] @ np.log(np.maximum(x[j, reactive], 1e-300)) - spec)
        return x, y, extent, balance, conditions

    def residual(values: Any) -> Any:
        x, _, _, balance, conditions = state(values)
        return np.r_[balance[:, active].ravel(), x.sum(axis=1) - 1, conditions]

    lower = np.r_[np.zeros(nvars), np.full(len(options), -np.inf)]
    solution = least_squares(residual, np.r_[start.ravel(), np.zeros(len(options))],
                             bounds=(lower, np.inf), ftol=1e-12, xtol=1e-12, gtol=1e-13, max_nfev=300)
    error = max(abs(residual(solution.x)))
    if not solution.success or not error <= 1e-9:
        raise DiagramError("column_not_converged", iterations=solution.nfev, reason="stage residuals")
    x, y, extent, balance, _ = state(solution.x)
    extent *= total
    balance *= total

    def by_component(values: Any) -> dict[str, float]:
        return dict(zip(ids, map(float, values)))

    top, bottom = d * total * x[0], liquid[-1] * total * x[-1]
    overall = amounts + nu * extent.sum() - top - bottom
    if not max(abs(overall)) <= 1e-9 * total:
        raise DiagramError("column_not_converged", iterations=solution.nfev, reason="overall residuals")
    profile = [{"stage": j + 1, "liquid_flow": float(liquid[j] * total), "vapour_flow": float(vapor[j] * total),
                "x": by_component(x[j]), "y": by_component(y[j]) if j else None,
                "extent": float(extent[j]), "component_residuals": by_component(balance[j])}
               for j in range(count)]
    conversion = {cid: float(-nu[i] * extent.sum() / amounts[i]) if amounts[i] > 0 else None
                  for i, cid in enumerate(ids) if nu[i] < 0 or (not options and amounts[i] > 0)}
    return {"ok": True, "model": "constant_molar_overflow", "profile": profile, "conversion": conversion,
            "distillate": by_component(top), "bottoms": by_component(bottom),
            "component_residuals": by_component(overall), "issues": []}


def reactive_distillation(request: dict[str, Any]) -> dict[str, Any]:
    """Return a balanced constant-molar-overflow profile or an issue."""
    try:
        if not isinstance(request, dict):
            raise _invalid("request")
        json.dumps(request, allow_nan=False)
        result = _calculate(request)
        json.dumps(result, allow_nan=False)
        return result
    except DiagramError as exc:
        code, params = exc.code, exc.params
    except (ArithmeticError, AttributeError, ImportError, KeyError, RuntimeError, TypeError, ValueError):
        code, params = "calculation_failed", {"target": _TARGET, "detail": "column calculation failed"}
    return {"ok": False, "issues": [asdict(_issue(Severity.ERROR, code, **params))]}
