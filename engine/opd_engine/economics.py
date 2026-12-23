"""Annual project cash flows (T241).

`cash_flow(request)` takes fixed capital, operating years, annual revenue and a
fractional discount rate. Optional inputs are currency (USD), construction
shares ([1.0]), initial production fractions ([]), land, working capital, and
fixed and variable operating costs (all zero). Revenue and variable costs are
given at full production. Production defaults to full after the ramp.

Cash flows are at year end in constant money, before tax and financing.
Construction occupies years 0 to m-1 and operation years m to m+n-1. Land is
bought in year 0 and working capital is paid in year m-1. Both are recovered
in the last operating year. Income is positive and spending negative.
The year-0 discount factor for year t is (1 + rate)**(-t). With one construction
year and level operation, the browser NPV is reproduced by capital in year 0
and n equal net operating cash flows in years 1 to n.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import asdict
from sys import float_info

from .adapter import Issue, Severity, Target

_DEFAULTS = {
    "currency": "USD", "construction": [1.0], "production": [], "land": 0,
    "working_capital": 0, "variable_opex": 0, "fixed_opex": 0,
}
_REQUIRED = {"fixed_capital", "operating_years", "annual_revenue", "discount_rate"}
_MONEY = ("revenue", "variable_opex", "fixed_opex", "fixed_capital", "land", "working_capital")


class _InputError(ValueError):
    def __init__(self, code: str, **params: object) -> None:
        super().__init__(code)
        self.issue = Issue(Severity.ERROR, code, f"issues.{code}", Target("thermo"), params)


def _out_of_range(field: str, low: float | None, high: float | None = None) -> _InputError:
    return _InputError("out_of_range", target=field, spec=field, min=low, max=high)


def _number(value: object, field: str, low: float = 0, high: float | None = None) -> float:
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not low <= value <= (float_info.max if high is None else high)):
        raise _out_of_range(field, low, high)
    return float(value)


def _sum(values: Iterable[float], field: str, low: float | None = None) -> float:
    try:
        total = math.fsum(values)
    except (OverflowError, ValueError):
        raise _out_of_range(field, low) from None
    if not math.isfinite(total):
        raise _out_of_range(field, low)
    return total


def _calculate(request: dict) -> dict:
    if not isinstance(request, dict):
        raise _InputError("invalid_option", target="economics", option="request")
    for field in request:
        if field not in _DEFAULTS and field not in _REQUIRED:
            option = field if isinstance(field, str) else "request"
            raise _InputError("invalid_option", target="economics", option=option)
    inputs = {**_DEFAULTS, **request}
    currency = inputs["currency"]
    if not isinstance(currency, str) or not currency:
        raise _InputError("invalid_option", target="economics", option="currency")

    n = inputs.get("operating_years")
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 100:
        raise _out_of_range("operating_years", 1, 100)
    rate = _number(inputs.get("discount_rate"), "discount_rate", -1)
    if rate == -1:
        raise _out_of_range("discount_rate", -1)

    construction, production = inputs["construction"], inputs["production"]
    for field, values in (("construction", construction), ("production", production)):
        if not isinstance(values, list):
            raise _InputError("invalid_option", target="economics", option=field)
    m = len(construction)
    if not 1 <= m <= 20:
        raise _out_of_range("construction", 1, 20)
    if len(production) > n:
        raise _out_of_range("production", 0, n)
    shares = [_number(share, "construction") for share in construction]
    share_total = _sum(shares, "construction", 0)
    if not math.isclose(share_total, 1.0, rel_tol=0, abs_tol=1e-9):
        raise _out_of_range("construction", 1 - 1e-9, 1 + 1e-9)
    ramp = [_number(fraction, "production", 0, 1) for fraction in production]
    ramp += [1.0] * (n - len(ramp))

    capital = _number(inputs.get("fixed_capital"), "fixed_capital")
    revenue = _number(inputs.get("annual_revenue"), "annual_revenue")
    variable = _number(inputs["variable_opex"], "variable_opex")
    fixed = _number(inputs["fixed_opex"], "fixed_opex")
    land = _number(inputs["land"], "land")
    working = _number(inputs["working_capital"], "working_capital")

    years = []
    for year in range(m + n):
        building = year < m
        last = year == m + n - 1
        fraction = 0.0 if building else ramp[year - m]
        row = {
            "year": year, "phase": "construction" if building else "operation", "production": fraction,
            "revenue": revenue * fraction, "variable_opex": -variable * fraction,
            "fixed_opex": 0.0 if building else -fixed,
            "fixed_capital": -capital * shares[year] if building else 0.0,
            "land": -land if year == 0 else land if last else 0.0,
            "working_capital": -working if year == m - 1 else working if last else 0.0,
        }
        if not math.isfinite(row["fixed_capital"]):
            raise _out_of_range("fixed_capital", 0)
        net = _sum((row[key] for key in _MONEY), "net_cash_flow")
        try:
            factor = 1.0 / (1.0 + rate) ** year
        except (OverflowError, ZeroDivisionError):
            raise _out_of_range("discount_rate", -1) from None
        row.update(net_cash_flow=net, discount_factor=factor, discounted_cash_flow=net * factor)
        years.append(row)
        row["cumulative_cash_flow"] = _sum((r["net_cash_flow"] for r in years), "net_cash_flow")
        row["cumulative_discounted_cash_flow"] = _sum(
            (r["discounted_cash_flow"] for r in years), "discount_rate", -1)

    totals = {key: _sum((row[key] for row in years), "annual_revenue" if key == "revenue" else key)
              for key in (*_MONEY, "net_cash_flow")}
    return {"ok": True, "currency": currency, "years": years, "totals": totals,
            "npv": {"value": years[-1]["cumulative_discounted_cash_flow"], "unit": currency}, "issues": []}


def cash_flow(request: dict) -> dict:
    """Return a JSON-serialisable annual cash flow table or a validation issue."""
    try:
        return _calculate(request)
    except _InputError as exc:
        return {"ok": False, "years": [], "totals": {}, "npv": None, "issues": [asdict(exc.issue)]}
