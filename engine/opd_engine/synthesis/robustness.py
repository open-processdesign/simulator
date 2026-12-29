"""D988 scenario sensitivity of solved simple-column comparisons.

Utility prices are in USD/J, saved loads in W, throughput in mol/s, and
operating time in h/year. Annual cost is capital charge plus the sum of
delivered energy times price. Annual utility CO2 uses the factors and
boundaries of utilities.py. D772 applies to each scenario's cost difference.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass
from itertools import combinations
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, ValidationError

from ..diagrams import DiagramError
from ..models import Thermo
from ..utilities import _CO2_SOURCE, _PRICE_SOURCE, default_utilities, utilities
from .contract import Candidate, Comparison, Problem
from .evaluate import _match, _price, _solve
from .report import difference_uncertainty

_PRICE_LIMIT = 1e-6
_HOURS_LIMIT = 8784
_FLOW_TOLERANCE = 0.01
_COST_TOLERANCE = 1.0
_OPERATING_HOURS = 8000
_NONNEGATIVE = Annotated[FiniteFloat, Field(ge=0, strict=True)]
_PRICE = Annotated[_NONNEGATIVE, Field(le=_PRICE_LIMIT)]
_HOURS = Annotated[_NONNEGATIVE, Field(le=_HOURS_LIMIT)]


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operating_hours: _HOURS | None = None
    relative_uncertainty: Annotated[_NONNEGATIVE, Field(le=1)] = 0.10
    include_capital: bool = False
    prices: dict[str, _PRICE] = Field(default_factory=dict)
    price_ranges: dict[str, tuple[_PRICE, _PRICE]] = Field(default_factory=dict)
    hours_range: tuple[_HOURS, _HOURS] | None = None
    feed_range: tuple[_NONNEGATIVE, _NONNEGATIVE] | None = None
    feed_pair: tuple[str, str] | None = None
    feed_budget: Annotated[int, Field(strict=True, ge=2, le=24)] = 24
    methods: list[Thermo] = Field(default_factory=list)


@dataclass
class _Point:
    loads: dict[str, float]
    capital_charge: float
    co2_per_hour: float | None
    missing_factors: list[str]

    def utility_cost_per_hour(self, prices: dict[str, float]) -> float:
        return math.fsum(3600 * load * prices[name] for name, load in self.loads.items())

    def cost(self, prices: dict[str, float], hours: float) -> float:
        return self.capital_charge + hours * self.utility_cost_per_hour(prices)


def _point(candidate: Candidate, comparison: Comparison, include_capital: bool, *, resize: bool = False):
    rigorous = candidate.rigorous
    if rigorous.status != "solved":
        return None, rigorous.status, [reason.model_dump(mode="json") for reason in rigorous.reasons]
    plan = utilities(rigorous.document, {})
    if not plan["ok"] or not plan["complete"]:
        return None, "utilities_incomplete", [issue.code for issue in plan["issues"]]

    annual_capital = 0.0
    if include_capital:
        cost = _price(candidate, comparison.basis, 0.0) if resize else candidate.cost
        capital = next((f for f in cost.figures if f.quantity == "total_module_cost" and f.unit == "USD"), None)
        if cost.status != "costed" or capital is None or capital.value < 0:
            return None, "capital_incomplete", []
        annual_capital = comparison.basis.capital_charge.value * capital.value

    loads = {name: row["consumption"]["value"] for name, row in plan["utilities"].items()}
    factors = {name: row["co2"]["value"] for name, row in plan["catalogue"].items() if row.get("co2") is not None}
    missing = [name for name, load in loads.items() if load != 0 and name not in factors]
    co2 = None if missing else 3600 * math.fsum(load * factors[name] for name, load in loads.items() if load != 0)
    return _Point(loads, annual_capital, co2, missing), "solved", []


def _pair(ids, costs, uncertainty):
    first, second = (costs[name] for name in ids)
    gap = first - second
    band = difference_uncertainty(uncertainty * first, uncertainty * second)
    lower = None if abs(gap) <= band else ids[0 if gap < 0 else 1]
    return {"candidates": list(ids), "gap": gap, "uncertainty": band, "lower_cost": lower}


def _snapshot(points, prices, hours, uncertainty):
    costs, emissions, rows = {}, {}, []
    for name, (point, status, reasons) in points.items():
        row = {"candidate": name, "status": status, "reasons": reasons}
        if point is not None:
            costs[name] = point.cost(prices, hours)
            emissions[name] = None if point.co2_per_hour is None else point.co2_per_hour * hours
            row.update(annual_cost=costs[name], annual_utility_co2=emissions[name],
                       utility_loads=point.loads, missing_emission_factors=point.missing_factors,
                       annual_capital_charge=point.capital_charge)
        rows.append(row)

    pairs = [_pair(ids, costs, uncertainty) for ids in combinations(costs, 2)]
    covered = {name for name, value in emissions.items() if value is not None}
    dominated = set()
    for pair in pairs:
        better = pair["lower_cost"]
        if better is not None and set(pair["candidates"]) <= covered:
            other = next(name for name in pair["candidates"] if name != better)
            if emissions[better] <= emissions[other]:
                dominated.add(other)
    return {"points": rows, "pairs": pairs, "frontier": [name for name in points if name in covered - dominated],
            "frontier_excluded": [name for name in points if name not in covered]}


def _quadratic_roots(a, b, c):
    if a == 0:
        return [] if b == 0 else [-c / b]
    discriminant = b * b - 4 * a * c
    if discriminant < 0:
        return []
    stable = -0.5 * (b + math.copysign(math.sqrt(discriminant), b))
    return [-b / (2 * a)] if stable == 0 else [stable / a, c / stable]


def _affine(ids, start, end, coefficients, evaluate_costs, uncertainty):
    """Equality from the affine coefficients, band edges from its squared D772 inequality."""
    a, b = coefficients[ids[0]]
    c, d = coefficients[ids[1]]
    intercept, slope = a - c, b - d
    equality = -intercept / slope if slope else None
    crossing = None
    status = "none_in_range"
    if slope == 0:
        status = "coincident" if intercept == 0 else "constant_gap"
    elif start <= equality <= end:
        status = "turning_point" if start < equality < end else "endpoint_equality"
        check = evaluate_costs(equality)
        crossing = {"value": equality, "annual_costs": check, **_pair(ids, check, uncertainty)}
        # The analytic equality is exact; the substituted residual is retained.
        crossing["lower_cost"] = None

    # Scale the independent variable to [0, 1] before forming the polynomial.
    aa, cc = a + b * start, c + d * start
    bb, dd = b * (end - start), d * (end - start)
    g, h, u2 = aa - cc, bb - dd, uncertainty**2
    breaks = sorted({0.0, 1.0, *(t for t in _quadratic_roots(
        h*h - u2*(bb*bb + dd*dd), 2*(g*h - u2*(aa*bb + cc*dd)), g*g - u2*(aa*aa + cc*cc)
    ) if 0 < t < 1)})
    edges = [start + t * (end - start) for t in breaks]
    intervals = [{"range": [lo, hi], "lower_cost": _pair(ids, evaluate_costs((lo + hi) / 2), uncertainty)["lower_cost"]}
                 for lo, hi in zip(edges, edges[1:])]
    return {"candidates": list(ids), "status": status, "equality": crossing, "algebraic_equality": equality,
            "intervals": intervals, "band_edges": edges[1:-1],
            "endpoints": [{"value": x, **_pair(ids, evaluate_costs(x), uncertainty)} for x in (start, end)]}


def _sweep(points, prices, hours, uncertainty, limits, service=None):
    eligible = {name: point for name, (point, _, _) in points.items() if point is not None}
    if service is None:
        coefficients = {name: (point.capital_charge, point.utility_cost_per_hour(prices))
                        for name, point in eligible.items()}
    else:
        zero = prices | {service: 0.0}
        coefficients = {name: (point.cost(zero, hours), 3600 * hours * point.loads.get(service, 0.0))
                        for name, point in eligible.items()}

    def costs(value):
        tariff, time = (prices, value) if service is None else (prices | {service: value}, hours)
        return {name: point.cost(tariff, time) for name, point in eligible.items()}

    return {"range": list(limits), "unit": "h/year" if service is None else "USD/J",
            "pairs": [_affine(ids, *limits, coefficients, costs, uncertainty) for ids in combinations(eligible, 2)],
            "excluded": [name for name in points if name not in eligible]}


def _trial(candidate: Candidate, problem: Problem, flow: float, thermo: Thermo | None):
    document = deepcopy(candidate.rigorous.document)
    document.pop("results", None)
    ratio = flow / problem.feed.molar_flow.value
    feed = next(unit["id"] for unit in document["units"] if unit["type"] == "feed")
    for stream in document["streams"]:
        if stream["from"]["unit"] == feed:
            stream["state"]["molar_flow"]["value"] = flow
    for unit in document["units"]:
        if unit["type"] == "distillation_column":
            unit["specs"]["distillate_rate"]["value"] *= ratio
    if thermo is not None:
        document["thermo"] = thermo.model_dump(mode="json", exclude_none=True)
    state = problem.feed.molar_flow.model_copy(update={"value": flow})
    problem = problem.model_copy(update={"feed": problem.feed.model_copy(update={"molar_flow": state})})
    solve = _match if len(problem.components) == 3 and problem.product_groups is None else _solve
    rigorous = solve(candidate, problem, document)
    return candidate.model_copy(update={"rigorous": rigorous})


def _feed_search(limits, budget, solve: Callable[[float], dict[str, Any]]):
    trials = []

    def measure(value):
        row = solve(value)
        trials.append({"value": value, **row})
        return row["pairs"][0]["gap"] if row["pairs"] else None

    lo, hi = limits
    left, right = measure(lo), measure(hi)
    status, equality = "trial_unresolved", None
    if left is not None and right is not None:
        if left == 0 or right == 0:
            status, equality = ("coincident_endpoints", None) if left == right else (
                "endpoint_equality", lo if left == 0 else hi)
        elif (left > 0) == (right > 0):
            status = "none_bracketed"
        else:
            status = "budget_exhausted"
            while len(trials) < budget:
                middle = (lo + hi) / 2
                if middle in (lo, hi):
                    status = "resolution_limit"
                    break
                gap = measure(middle)
                if gap is None:
                    status = "trial_unresolved"
                    break
                if gap == 0 or (hi - lo <= _FLOW_TOLERANCE and abs(gap) <= _COST_TOLERANCE):
                    status, equality = "turning_point", middle
                    break
                if (gap > 0) == (left > 0):
                    lo, left = middle, gap
                else:
                    hi = middle
    return {"status": status, "unit": "mol/s", "range": list(limits), "bracket": [lo, hi],
            "equality": equality, "trials": trials, "budget": budget}


def _validate(comparison, request, catalogue):
    if comparison.halted or not any(c.rigorous.status == "solved" for c in comparison.candidates):
        raise ValueError("a solved comparison is required")
    if (request.prices.keys() | request.price_ranges.keys()) - catalogue.keys():
        raise ValueError("unknown utility service")
    for limits in [*request.price_ranges.values(), request.hours_range, request.feed_range]:
        if limits is not None and limits[0] >= limits[1]:
            raise ValueError("sweep limits must be strictly increasing")
    if request.feed_range is not None and request.feed_range[0] <= 0:
        raise ValueError("feed range must be positive")
    if request.feed_pair is not None and request.feed_range is None:
        raise ValueError("feed_pair requires feed_range")
    if request.include_capital:
        basis = comparison.basis
        if basis is None or basis.currency != "USD" or basis.capital_charge.unit != "1/year" or basis.capital_charge.value < 0:
            raise ValueError("annual capital requires a common USD costing basis")
    if request.feed_range is not None or request.methods:
        if comparison.problem.feeds is not None or not comparison.problem.feed.molar_flow:
            raise ValueError("rigorous trials require one fresh feed")
        allowed = {"feed", "product", "distillation_column"}
        for candidate in comparison.candidates:
            doc = candidate.rigorous.document
            if candidate.rigorous.status == "solved" and (
                any(unit["type"] not in allowed or unit.get("thermo") for unit in doc["units"])
                or sum(unit["type"] == "feed" for unit in doc["units"]) != 1
            ):
                raise ValueError("rigorous trials require stand-alone columns with common flowsheet thermo")


def _run(comparison, request, catalogue):
    candidates = {c.id: c for c in comparison.candidates}
    points = {name: _point(c, comparison, request.include_capital) for name, c in candidates.items()}
    prices = {name: row["price"] for name, row in catalogue.items()} | request.prices
    hours = request.operating_hours
    if hours is None:
        saved = comparison.basis.operating_hours if comparison.basis else None
        hours = saved.value if saved else _OPERATING_HOURS
        if (saved and saved.unit != "h/year") or not 0 <= hours <= _HOURS_LIMIT:
            raise ValueError("saved operating hours are out of range")
    uncertainty = request.relative_uncertainty

    def snapshot(rows):
        return _snapshot(rows, prices, hours, uncertainty)

    def scenario(names, flow, thermo=None):
        rows = {}
        for name in names:
            baseline = candidates[name]
            rows[name] = points[name]
            if baseline.rigorous.status == "solved":
                same_method = thermo is None or thermo == Thermo.model_validate(baseline.rigorous.document["thermo"])
                if flow != comparison.problem.feed.molar_flow.value or not same_method:
                    result = _trial(baseline, comparison.problem, flow, thermo)
                    rows[name] = _point(result, comparison, request.include_capital, resize=True)
        return snapshot(rows)

    result = {"ok": True, "issues": [], "validation": "not_validated",
              "units": {"annual_cost": "USD/year", "annual_utility_co2": "kg/year", "utility_loads": "W"},
              "basis": {"operating_hours": hours, "relative_uncertainty": uncertainty, "prices_USD_per_J": prices,
                        "include_capital": request.include_capital, "default_price_source": _PRICE_SOURCE,
                        "overridden_prices": list(request.prices),
                        "emission_factors": {name: {"kg_per_J": row.get("co2"),
                                                    "source": _CO2_SOURCE.get(name, "utilities.default_utilities")}
                                             for name, row in catalogue.items()}},
              "base": snapshot(points), "price_sweeps": {}, "methods": []}
    for service, limits in request.price_ranges.items():
        result["price_sweeps"][service] = _sweep(points, prices, hours, uncertainty, limits, service)
    if request.hours_range is not None:
        result["hours_sweep"] = _sweep(points, prices, hours, uncertainty, request.hours_range)
    if request.feed_range is not None:
        pair = request.feed_pair if request.feed_pair is not None else tuple(candidates)
        if len(pair) != 2 or len(set(pair)) != 2 or any(name not in points or points[name][0] is None for name in pair):
            raise ValueError("feed_range requires two eligible candidates; use feed_pair for a larger comparison")
        result["feed"] = _feed_search(request.feed_range, request.feed_budget, lambda flow: scenario(pair, flow))
    for thermo in request.methods:
        result["methods"].append({"thermo": thermo.model_dump(mode="json", exclude_none=True),
                                  **scenario(candidates, comparison.problem.feed.molar_flow.value, thermo)})
    return result


def sequence_robustness(comparison: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Evaluate independent scenarios without changing the submitted comparison."""
    try:
        comparison = Comparison.model_validate(comparison)
        request = _Request.model_validate(request)
        catalogue = default_utilities()
        _validate(comparison, request, catalogue)
        return _run(comparison, request, catalogue)
    except (ValidationError, DiagramError, ValueError, OverflowError) as exc:
        return {"ok": False, "issues": [{"severity": "error", "code": "invalid_option",
                                        "message_key": "issues.invalid_option", "target": None,
                                        "params": {"target": "sequence_robustness", "option": str(exc)[:200]}}]}

