"""Measurement reconciliation with mass and energy balances and gross error tests (T292).

`reconcile(doc, request)` takes a solved document and (SI):

    {"measurements": {stream id: {"value": kg/s, "sigma": kg/s}},
     "duties": {unit id: {"value": W, "sigma": W}},      # optional measured duties or powers
     "energy": true, "confidence": 0.95}

Variables are the mass flow of every stream and the heat and work each unit takes in (duty plus
power). Each unit other than feeds and products gives a mass balance, Σ in − Σ out = 0, and with
`energy` an energy balance, Σ h m in − Σ h m out + q = 0, with the specific enthalpy h of each
stream fixed at the value of the last run (so the balances stay linear). A unit is adiabatic (q = 0)
when its run reports neither duty nor power and its enthalpies close; otherwise q is unknown. That
covers columns, whose q is reboiler plus condenser, and reactors, whose q includes the heat of
reaction because the enthalpies hold no formation part. A unit with a stream of unknown enthalpy
has no energy balance.

Linear reconciliation with unmeasured variables by the projection of Crowe, Garcia Campos and
Hrymak, AIChE J. 29 (1983) 881; tests after Narasimhan and Jordache, *Data Reconciliation and Gross
Error Detection* (2000), ch. 3 and 7. With A x + B u = 0 (x measured, u unmeasured) and P a basis of
the left null space of B, G = P A:

- x̂ = y − V Gᵀ (G V Gᵀ)⁻¹ G y; W = V Gᵀ (G V Gᵀ)⁻¹ G V is the covariance of the adjustments, and the
  standard deviation of x̂ is √diag(V − W).
- Global test: γ = (G y)ᵀ (G V Gᵀ)⁻¹ (G y) against χ² with rank(G) degrees of freedom.
- Measurement test: z_i = |y_i − x̂_i| / √W_ii against the normal quantile at 1 − (1 − c)/2.
- A measurement is redundant when its column of G is not zero; an unmeasured variable is
  observable when B has full column rank on it; u = −B⁺ A x̂.
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Issue, Severity, Target
from .diagrams import DiagramError, _issue

_ROUND = 1e-9


def _q(value: float | None, unit: str) -> dict[str, Any]:
    return {"value": value, "unit": unit}


def _measure(table: Any, ids: set[str], option: str) -> dict[str, tuple[float, float]]:
    if table is None:
        return {}
    if not isinstance(table, dict) or any(k not in ids for k in table):
        raise DiagramError("invalid_option", target="reconcile", option=option)
    out = {}
    for key, entry in table.items():
        value, sigma = (entry or {}).get("value") if isinstance(entry, dict) else None, (entry or {}).get("sigma") if isinstance(entry, dict) else None
        if any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) for x in (value, sigma)) or sigma <= 0:
            raise DiagramError("out_of_range", target=key, spec="sigma", min=0, max=None)
        out[key] = (float(value), float(sigma))
    return out


def _calculate(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    import numpy as np
    from scipy.linalg import null_space
    from scipy.stats import chi2, norm

    results = (doc.get("results") or {})
    flows = results.get("streams") or {}
    if not flows:
        raise DiagramError("reconcile_need_results")
    kinds = {u["id"]: u["type"] for u in doc["units"]}
    streams = [s["id"] for s in doc["streams"]]
    measured = _measure(request.get("measurements"), set(streams), "measurements")
    nodes = [u for u, kind in kinds.items() if kind not in ("feed", "product")]
    unit_results = results.get("units") or {}
    if len(measured) < 1:
        raise DiagramError("reconcile_need_measurements")
    energy = bool(request.get("energy", True))
    confidence = request.get("confidence", 0.95)
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not 0.5 <= confidence < 1:
        raise DiagramError("out_of_range", target="reconcile", spec="confidence", min=0.5, max=1)

    specific = {}
    for sid in streams:
        state = flows.get(sid) or {}
        mass, enthalpy = (state.get("mass_flow") or {}).get("value"), (state.get("enthalpy_flow") or {}).get("value")
        if mass is None:
            raise DiagramError("reconcile_need_results")
        specific[sid] = 0.0 if not mass else None if enthalpy is None else enthalpy / mass

    def adiabatic(unit: str) -> bool:
        if any(k in (unit_results.get(unit) or {}) for k in ("duty", "power")):
            return False
        heats = [(1 if s["to"]["unit"] == unit else -1) * specific[s["id"]] * flows[s["id"]]["mass_flow"]["value"]
                 for s in doc["streams"] if unit in (s["to"]["unit"], s["from"]["unit"]) and specific[s["id"]] is not None]
        return abs(math.fsum(heats)) <= 1e-5 * max(map(abs, heats), default=0.0)

    open_units = [u for u in nodes if not adiabatic(u)]
    duties = _measure(request.get("duties"), set(open_units), "duties")
    variables = [("stream", s) for s in streams] + ([("unit", u) for u in open_units] if energy else [])
    index = {v: k for k, v in enumerate(variables)}
    rows = []
    for u in nodes:
        mass_row, energy_row = np.zeros(len(variables)), np.zeros(len(variables))
        known = True
        for s in doc["streams"]:
            sign = 1.0 if s["to"]["unit"] == u else -1.0 if s["from"]["unit"] == u else 0.0
            if sign:
                known = known and specific[s["id"]] is not None
                mass_row[index[("stream", s["id"])]] += sign
                energy_row[index[("stream", s["id"])]] += sign * (specific[s["id"]] or 0.0)
        if np.any(mass_row):
            rows.append(mass_row)
        if energy and known:
            if u in open_units:
                energy_row[index[("unit", u)]] = 1.0
            # Scale the energy rows by a typical specific enthalpy so both kinds weigh alike.
            scale = max(np.max(np.abs(energy_row)), 1.0)
            if np.any(energy_row):
                rows.append(energy_row / scale)
    A_full = np.array(rows) if rows else np.zeros((0, len(variables)))
    meas = [("stream", s) for s in measured] + [("unit", u) for u in duties if energy]
    values = {**{("stream", k): v for k, v in measured.items()}, **{("unit", k): v for k, v in duties.items()}}
    free = [v for v in variables if v not in values]
    A = A_full[:, [index[v] for v in meas]]
    B = A_full[:, [index[v] for v in free]]
    y = np.array([values[v][0] for v in meas])
    V = np.diag([values[v][1] ** 2 for v in meas])
    P = null_space(B.T).T if B.shape[1] else np.eye(A.shape[0])
    G = P @ A if P.size else np.zeros((0, len(meas)))
    # Drop dependent reduced constraints.
    if G.shape[0]:
        u_, s_, vt = np.linalg.svd(G, full_matrices=False)
        keep = s_ > _ROUND * max(1.0, s_.max())
        G = (np.diag(s_[keep]) @ vt[keep]) if keep.any() else np.zeros((0, len(meas)))
    dof = G.shape[0]
    issues: list[Issue] = []
    if dof:
        M = G @ V @ G.T
        Minv = np.linalg.inv(M)
        residual = G @ y
        x_hat = y - V @ G.T @ Minv @ residual
        W = V @ G.T @ Minv @ G @ V
        gamma = float(residual @ Minv @ residual)
        p_value = float(chi2.sf(gamma, dof))
    else:
        x_hat, W, gamma, p_value = y.copy(), np.zeros_like(V), 0.0, 1.0
    redundant = np.linalg.norm(G, axis=0) > _ROUND if dof else np.zeros(len(meas), dtype=bool)
    critical = float(norm.ppf(1 - (1 - confidence) / 2))
    table = []
    for k, v in enumerate(meas):
        spread = math.sqrt(max(W[k, k], 0.0))
        z = abs(y[k] - x_hat[k]) / spread if spread > _ROUND * max(abs(y[k]), 1.0) else 0.0
        unit = "kg/s" if v[0] == "stream" else "W"
        table.append({"kind": v[0], "id": v[1], "measured": _q(float(y[k]), unit), "sigma": _q(values[v][1], unit),
                      "reconciled": _q(float(x_hat[k]), unit), "adjustment": _q(float(x_hat[k] - y[k]), unit),
                      "reconciled_sigma": _q(math.sqrt(max(V[k, k] - W[k, k], 0.0)), unit), "z": _q(z, "1"),
                      "redundant": bool(redundant[k]), "suspect": bool(z > critical)})
    # Unmeasured: u = −B⁺ A x̂, observable where B has full column rank on them.
    unmeasured = []
    if free:
        solution, *_ = np.linalg.lstsq(B, -A @ x_hat, rcond=None)
        null_B = null_space(B) if B.shape[0] else np.eye(len(free))
        for k, v in enumerate(free):
            observable = not null_B.size or bool(np.all(np.abs(null_B[k]) < 1e-8))
            unit = "kg/s" if v[0] == "stream" else "W"
            unmeasured.append({"kind": v[0], "id": v[1], "estimate": _q(float(solution[k]) if observable else None, unit), "observable": observable})
        if not all(e["observable"] for e in unmeasured):
            issues.append(Issue(Severity.WARNING, "reconcile_unobservable", "issues.reconcile_unobservable", Target("unit", "reconcile"),
                                {"target": "reconcile", "items": [e["id"] for e in unmeasured if not e["observable"]]}))
    if dof and p_value < 1 - confidence:
        issues.append(Issue(Severity.WARNING, "reconcile_gross_error", "issues.reconcile_gross_error", Target("unit", "reconcile"),
                            {"target": "reconcile", "suspects": [r["id"] for r in table if r["suspect"]]}))
    if not dof:
        issues.append(Issue(Severity.WARNING, "reconcile_no_redundancy", "issues.reconcile_no_redundancy", Target("unit", "reconcile"), {"target": "reconcile"}))
    return {"ok": True, "values": {"global_test": _q(gamma, "1"), "degrees_of_freedom": _q(float(dof), "1"), "p_value": _q(p_value, "1"),
                                   "critical_z": _q(critical, "1")},
            "reconciliation": {"measured": table, "unmeasured": unmeasured}, "issues": issues}


def reconcile(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Reconciled flows and duties with gross error tests; never raises for bad input."""
    try:
        return _calculate(doc, request)
    except DiagramError as exc:
        code, params = exc.code, exc.params
    except (ValueError, ArithmeticError) as exc:
        code, params = "unknown_component_data", {"detail": str(exc)}
    return {"ok": False, "values": {}, "reconciliation": {"measured": [], "unmeasured": []}, "issues": [_issue(Severity.ERROR, code, **params)]}
