"""Uncertainty of project capital and of its economics (T508).

Every row is an amount with a base value and its limits: capital (year 0), revenue or operating cost (per year, the same every year). Latin hypercube
samples of all rows, and of the discount rate if it has limits, give the distribution of the capital, the net present value

    NPV = -C + (R - O) [1 - (1 + i)^-n] / i,

the internal rate of return and the payback time C / (R - O), before tax. Limits are the ends of a triangular distribution with its peak at the base value, the
ends of a uniform one, or the 95 % limits of a normal one (whose mean is then the middle of the limits).

Estimates of equipment made with one method and one index are high or low together. `correlation` is the correlation of the normal
scores of the capital rows (one common factor); 0 lets errors cancel and gives too narrow a range for the total.
"""

from __future__ import annotations

import math
from statistics import NormalDist
from typing import Any

from ..uncertainty import _quantile, latin_hypercube, rank_correlation
from .core import Problem, answer, choice, known, number, optional, q

_N = NormalDist()
_Z95 = _N.inv_cdf(0.975)
ROLES = ("capital", "revenue", "operating_cost")


def quantile(kind: str, low: float, base: float, high: float, p: float) -> float:
    if high <= low:
        return base
    if kind == "uniform":
        return low + p * (high - low)
    if kind == "normal":
        return (low + high) / 2 + _N.inv_cdf(p) * (high - low) / (2 * _Z95)
    cut = (base - low) / (high - low)
    return low + math.sqrt(p * (high - low) * (base - low)) if p < cut else high - math.sqrt((1 - p) * (high - low) * (high - base))


def annuity(rate: float, years: float) -> float:
    return years if abs(rate) < 1e-12 else -math.expm1(-years * math.log1p(rate)) / rate


def irr(capital: float, net: float, years: float) -> float:
    """Rate at which `net` a year pays `capital` back in `years`; NaN if it never does."""
    if capital <= 0 or net <= 0:
        return math.nan
    low, high = -0.99, 1.0
    while annuity(high, years) * net > capital:
        high *= 2
    if annuity(low, years) * net < capital:
        return math.nan
    for _ in range(200):
        mid = (low + high) / 2
        low, high = (mid, high) if annuity(mid, years) * net > capital else (low, mid)
        if high - low < 1e-12:
            break
    return (low + high) / 2


def economic_risk(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    known(request, ("items", "distribution", "correlation", "discount_rate", "low_discount_rate", "high_discount_rate", "operating_years", "samples", "seed"))
    kind = choice(request, "distribution", ("triangular", "uniform", "normal"), "triangular")
    rho = number(request, "correlation", 0.0, high=1.0, closed=True)
    years = number(request, "operating_years", high=100)
    samples = number(request, "samples", 2000, low=50, high=20000, closed=True, whole=True)
    seed = number(request, "seed", 1, high=1e9, closed=True, whole=True)
    rate = number(request, "discount_rate", high=1.0, closed=True)
    rows, given = [], request.get("items")
    if not isinstance(given, list) or not 1 <= len(given) <= 40:
        raise Problem("missing_spec", spec="items")
    for row in given:
        known(row, ("name", "role", "base", "low", "high"))
        name = str(row.get("name", "")).strip()
        base = number(row, "base", closed=True)
        low, high = (base if row.get(k) is None else number(row, k, closed=True) for k in ("low", "high"))
        if not name or name in {r[0] for r in rows} or row.get("role") not in ROLES or not low <= base <= high:
            raise Problem("risk_row", name=name or "?")
        rows.append((name, row["role"], low, base, high))
    if not any(r[1] == "capital" and r[3] > 0 for r in rows):
        raise Problem("missing_spec", spec="capital")
    limits = [optional(request, k, high=1.0, closed=True) for k in ("low_discount_rate", "high_discount_rate")]
    low_rate, high_rate = (rate if v is None else v for v in limits)
    if not low_rate <= rate <= high_rate:
        raise Problem("risk_row", name="discount_rate")
    rows.append(("discount_rate", "rate", low_rate, rate, high_rate))

    def project(amounts: list[float]) -> tuple[float, float, float, float]:
        part = {role: math.fsum(v for v, r in zip(amounts, rows) if r[1] == role) for role in (*ROLES, "rate")}
        net = part["revenue"] - part["operating_cost"]
        capital = part["capital"]
        return capital, net * annuity(part["rate"], years) - capital, irr(capital, net, years), capital / net if net > 0 else math.nan

    base_case = project([r[3] for r in rows])
    drawn, found = [], []
    for point in latin_hypercube(samples, len(rows) + 1, seed):
        common = _N.inv_cdf(point[-1])
        chances = [_N.cdf(math.sqrt(rho) * common + math.sqrt(1 - rho) * _N.inv_cdf(p)) if rho and r[1] == "capital" else p for p, r in zip(point, rows)]
        values = [quantile(kind, r[2], r[3], r[4], min(max(p, 1e-12), 1 - 1e-12)) for p, r in zip(chances, rows)]
        drawn.append(values)
        found.append(project(values))
    capital, worth = (sorted(f[k] for f in found) for k in (0, 1))
    rates = sorted(-math.inf if math.isnan(f[2]) else f[2] for f in found)

    def p(ordered: list[float], share: float) -> float:
        return _quantile(ordered, share)

    mean = math.fsum(worth) / samples
    out = {"base_capital": q(base_case[0], "USD"), "base_npv": q(base_case[1], "USD"),
           "capital_p10": q(p(capital, 0.1), "USD"), "capital_p50": q(p(capital, 0.5), "USD"), "capital_p90": q(p(capital, 0.9), "USD"),
           "contingency": q(p(capital, 0.9) / base_case[0] - 1, "1"),
           "npv_mean": q(mean, "USD"), "npv_deviation": q(math.sqrt(math.fsum((v - mean) ** 2 for v in worth) / (samples - 1)), "USD"),
           "npv_p10": q(p(worth, 0.1), "USD"), "npv_p90": q(p(worth, 0.9), "USD"), "loss_chance": q(sum(v < 0 for v in worth) / samples, "1")}
    if not math.isnan(base_case[2]):
        out["base_irr"] = q(base_case[2], "1")
        out["base_payback"] = q(base_case[3], "a")
    for key, share in (("irr_p10", 0.1), ("irr_p90", 0.9)):
        value = p(rates, share)
        if math.isfinite(value):
            out[key] = q(value, "1")
    steps = [(k + 0.5) / 60 for k in range(60)]
    varied = [k for k, r in enumerate(rows) if r[4] > r[2]]
    table = [[rows[k][0], rows[k][1], *(rank_correlation([d[k] for d in drawn], [f[j] for f in found]) if j or rows[k][1] == "capital" else None for j in (0, 1))] for k in varied]
    table.sort(key=lambda row: -abs(row[3] or 0.0))
    return answer(out, columns={"npv": {"unit": "USD", "values": [p(worth, s) for s in steps]}, "chance": {"unit": "1", "values": steps}},
                  tables={"influence": {"columns": [{"key": "item", "unit": "text"}, {"key": "role", "unit": "text"}, {"key": "on_capital", "unit": "1"}, {"key": "on_npv", "unit": "1"}], "rows": table}} if table else None)
