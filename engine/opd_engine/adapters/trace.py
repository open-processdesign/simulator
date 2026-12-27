"""Solution traces for "show the calculation" (T130, DECISIONS.md D050).

A trace records, per unit, the steps the reference engine took: which equation, the
numbers that went into it and the result. Every number comes from the solve itself;
nothing is recomputed from rounded values. Text and equations live in the web app's
catalog (`web/src/results/traceCatalog.ts`) and locales under the same step keys, so the
OPD document stays language-neutral.

Shape (also in `schema/flowsheet.schema.json`, ``$defs/trace``)::

    {"references": ["felder", ...],
     "steps": [{"key": "flash.rachford_rice",
                "values": {"vapor_fraction": {"value": 0.45, "unit": "1"}, ...},
                "table": {"columns": [{"name": "K", "unit": "1"}, ...],
                          "rows": [{"label": "benzene", "values": [2.1, ...]}, ...]}}]}

Sources: Felder, Rousseau & Bullard, *Elementary Principles of Chemical Processes*,
4th ed. (2016), ch. 4 and 8 (material and energy balances); Rachford & Rice,
J. Pet. Technol. 4 (1952) 19, and Seader, Henley & Roper, *Separation Process
Principles*, 3rd ed. (2011), §4.4 (isothermal flash).
"""

from __future__ import annotations

from typing import Any

# Rachford–Rice illustration: Newton's method from V/F = 0.5 with the converged K-values.
_RR_START = 0.5
_RR_MAX_ITER = 30
_RR_TOL = 1e-10

# Literature for each property package's K-value expression.
PACKAGE_REFERENCES = {
    "IDEAL": "raoult",
    "PR": "peng_robinson",
    "PRSV": "prsv",
    "SRK": "soave",
    "NRTL": "nrtl",
    "WILSON": "wilson",
    "UNIQUAC": "uniquac",
    "PCSAFT": "pcsaft",
    "CPA": "cpa",
    "MARGULES": "margules",
    "VANLAAR": "van_laar",
    "REGULAR": "regular_solution",
    "FLORY": "flory_huggins",
    "TCPR": "tcpr",
    "BWRS": "bwrs",
    "GERG2008": "gerg2008",
    "PSRK": "psrk",
    "GRAYSON": "grayson_streed",
    "LKP": "lkp",
    "UNIFAC": "unifac",
    "UNIFAC_DORTMUND": "unifac_dortmund",
    "IAPWS97": "iapws_if97",
}


def q(value: float, unit: str) -> dict[str, Any]:
    return {"value": float(value), "unit": unit}


def step(key: str, values: dict[str, dict[str, Any]] | None = None,
         table: dict[str, Any] | None = None, limits: dict[str, tuple[float, float]] | None = None) -> dict[str, Any]:
    """`limits`: lowest and highest number for which the source of the equation gives it, by the name of the value and in its unit (T1411)."""
    out: dict[str, Any] = {"key": key}
    if values:
        out["values"] = values
    if table:
        out["table"] = table
    if limits:
        out["limits"] = {name: [float(low), float(high)] for name, (low, high) in limits.items()}
    return out


def table(columns: list[tuple[str, str]], rows: list[tuple[str, list[float]]]) -> dict[str, Any]:
    return {"columns": [{"name": n, "unit": u} for n, u in columns],
            "rows": [{"label": label, "values": [float(v) for v in vals]} for label, vals in rows]}


def trace(steps: list[dict[str, Any]], references: list[str]) -> dict[str, Any]:
    return {"references": references, "steps": steps}


def k_value_family(package: str) -> str:
    """Which K-value expression the package uses: ideal, activity or eos, a curve of the user or that of Grayson and Streed."""
    if package == "KVALUE":
        return "curve"
    if package == "GRAYSON":
        return "grayson"
    if package == "IDEAL":
        return "ideal"
    if package in ("NRTL", "WILSON", "UNIQUAC", "UNIFAC", "UNIFAC_DORTMUND", "MARGULES", "VANLAAR", "REGULAR", "FLORY"):
        return "activity"
    return "eos"


def rachford_rice(zs: list[float], ks: list[float]) -> tuple[list[tuple[str, list[float]]], float | None]:
    """Solve Σ z_i (K_i − 1) / (1 + β (K_i − 1)) = 0 for β = V/F by Newton's method.

    Returns the iteration rows (n, β, f(β), f'(β)) and the root, or None if the
    K-values do not bracket a two-phase solution (Σ z K ≤ 1 or Σ z / K ≤ 1).
    Steps that would leave (0, 1) are halved towards the bound (Seader et al. §4.4)."""
    if sum(z * k for z, k in zip(zs, ks)) <= 1 or sum(z / k for z, k in zip(zs, ks)) <= 1:
        return [], None
    beta = _RR_START
    rows: list[tuple[str, list[float]]] = []
    for n in range(1, _RR_MAX_ITER + 1):
        f = sum(z * (k - 1) / (1 + beta * (k - 1)) for z, k in zip(zs, ks))
        df = -sum(z * (k - 1) ** 2 / (1 + beta * (k - 1)) ** 2 for z, k in zip(zs, ks))
        rows.append((str(n), [beta, f, df]))
        if abs(f) < _RR_TOL:
            return rows, beta
        new = beta - f / df
        if new <= 0:
            new = beta / 2
        elif new >= 1:
            new = (1 + beta) / 2
        beta = new
    return rows, beta
