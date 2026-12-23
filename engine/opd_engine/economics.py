"""Annual project cash flows and depreciation schedules.

`cash_flow(request)` takes fixed capital, operating years, annual revenue and a
fractional discount rate. Optional inputs are currency (USD), construction
shares ([1.0]), initial production fractions ([]), land, working capital,
fixed and variable operating costs, and salvage value (all zero). Revenue and
variable costs are given at full production. Production defaults to full after the ramp.

Cash flows are at year end in constant money, before tax and financing.
Construction occupies years 0 to m-1 and operation years m to m+n-1. Land is
bought in year 0 and working capital is paid in year m-1. Both are recovered
in the last operating year, when the plant is also sold for its salvage value.
Income is positive and spending negative.
The year-0 discount factor for year t is (1 + rate)**(-t). With one construction
year and level operation, the browser NPV is reproduced by capital in year 0
and n equal net operating cash flows in years 1 to n.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import asdict
from fractions import Fraction
from itertools import accumulate
from sys import float_info

from .adapter import Issue, Severity, Target

_DEFAULTS = {
    "currency": "USD", "construction": [1.0], "production": [], "land": 0,
    "working_capital": 0, "variable_opex": 0, "fixed_opex": 0, "salvage_value": 0,
}
_REQUIRED = {"fixed_capital", "operating_years", "annual_revenue", "discount_rate"}
_MONEY = ("revenue", "variable_opex", "fixed_opex", "fixed_capital", "land", "working_capital", "salvage")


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


def depreciation(request: dict) -> dict:
    """Return annual charges and closing book values from operating year 1.

    Straight line charges (basis - residual) / life each year. Sum of years'
    digits weights that amount by (life - k + 1) / (life * (life + 1) / 2) in year k.
    Declining balance takes the larger of opening book times factor / life and
    (book - residual) / remaining years, capped at book minus residual.

    MACRS uses the US IRS Publication 946 half-year convention. The annual rate
    is 200% of straight line for 3, 5, 7 and 10 years and 150% for 15 and 20.
    Take half a year's charge in year 1, switch to straight line over the
    remaining time when larger, and charge the balance in year life + 1.
    """
    try:
        if not isinstance(request, dict):
            raise _InputError("invalid_option", target="economics", option="request")
        for field in request:
            if field not in {"currency", "basis", "method", "life", "residual_value", "factor"}:
                option = field if isinstance(field, str) else "request"
                raise _InputError("invalid_option", target="economics", option=option)
        currency = request.get("currency", "USD")
        if not isinstance(currency, str) or not currency:
            raise _InputError("invalid_option", target="economics", option="currency")
        method = request.get("method", "straight_line")
        if not isinstance(method, str) or method not in {"straight_line", "declining_balance", "sum_of_years", "macrs"}:
            raise _InputError("invalid_option", target="economics", option="method")
        if "factor" in request and method != "declining_balance":
            raise _InputError("invalid_option", target="economics", option="factor")

        basis = _number(request.get("basis"), "basis")
        life = request.get("life")
        residual_value = request.get("residual_value", 0)
        whole_years = isinstance(life, int) and not isinstance(life, bool)
        if method == "macrs":
            if not whole_years or life not in (3, 5, 7, 10, 15, 20):
                raise _InputError("invalid_option", target="economics", option="life")
            if isinstance(residual_value, (int, float)) and not isinstance(residual_value, bool) and residual_value:
                raise _InputError("invalid_option", target="economics", option="residual_value")
            residual = _number(residual_value, "residual_value", 0, 0)
            rate = Fraction(2, life) if life <= 10 else Fraction(3, 2 * life)
        else:
            if not whole_years or not 1 <= life <= 100:
                raise _out_of_range("life", 1, 100)
            residual = _number(residual_value, "residual_value", 0, basis)
            if method == "declining_balance":
                factor = _number(request.get("factor", min(2, life)), "factor", 0, life)
                if factor == 0:
                    raise _out_of_range("factor", 0, life)
                rate = Fraction(factor) / life
    except _InputError as exc:
        return {"ok": False, "years": [], "total": None, "issues": [asdict(exc.issue)]}

    # Keep the balance and charge calculations exact until producing money columns.
    book, floor = Fraction(basis), Fraction(residual)
    total = book - floor
    count = life + 1 if method == "macrs" else life
    half = Fraction(1, 2)
    years = []
    for year in range(1, count + 1):
        remaining = life - year + 1
        if year == count:
            charge = book - floor
        elif method == "straight_line":
            charge = total / life
        elif method == "sum_of_years":
            charge = total * remaining / (life * (life + 1) // 2)
        elif method == "declining_balance":
            charge = min(book - floor, max(book * rate, (book - floor) / remaining))
        else:
            time = life if year == 1 else remaining + half
            charge = max(book * rate, book / time) * (half if year == 1 else 1)
        book -= charge
        closing = residual if year == count else float(book)
        years.append({"year": year, "charge": float(charge), "book_value": closing})
    return {"ok": True, "currency": currency, "method": method, "years": years, "total": float(total), "issues": []}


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
    salvage = _number(inputs["salvage_value"], "salvage_value")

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
            "salvage": salvage if last else 0.0,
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
    """Return a JSON-serialisable annual cash flow table or a validation issue.

    Optional salvage_value is a before-tax sale receipt in the last operating year.
    """
    try:
        return _calculate(request)
    except _InputError as exc:
        return {"ok": False, "years": [], "totals": {}, "npv": None, "issues": [asdict(exc.issue)]}


def _measure(value: float | None, unit: str, status: str = "ok") -> dict:
    return {"value": value, "unit": unit, "status": status}


def _signs(values: Iterable[float]) -> list[bool]:
    return [value > 0 for value in values if value]


def _sign_changes(signs: list[bool]) -> int:
    return sum(left != right for left, right in zip(signs, signs[1:]))


def _irr(rows: list[dict]) -> dict:
    flows = [row["net_cash_flow"] for row in rows]
    changes = _sign_changes(_signs(flows))
    if changes == 0:
        return _measure(None, "1", "no_sign_change")
    if changes > 1:
        cumulative = _signs(row["cumulative_cash_flow"] for row in rows)
        if not cumulative or cumulative[0] or _sign_changes(cumulative) != 1:
            return _measure(None, "1", "ambiguous")

    nonzero = [i for i, flow in enumerate(flows) if flow]
    ratios = [flow.as_integer_ratio() for flow in flows[nonzero[0]:nonzero[-1] + 1]]
    scale = max(denominator for _, denominator in ratios)
    coefficients = [numerator * (scale // denominator) for numerator, denominator in ratios]
    at_one = sum(coefficients)
    if at_one == 0:
        if changes == 1:
            return _measure(0.0, "1")
        # A trailing cumulative zero leaves a root at x = 1. Divide out
        # (1 - x) to see whether the remaining root is strictly positive in rate.
        coefficients = list(accumulate(coefficients[:-1]))
        at_one = sum(coefficients)
        if at_one <= 0:
            return _measure(None, "1", "ambiguous")

    # Bisect in x = 1 / (1 + rate), or reverse the polynomial to use 1 / x
    # for a negative rate. Either way the root is bracketed by 0 and 1.
    reciprocal = changes == 1 and (at_one > 0) == (coefficients[0] > 0)
    if reciprocal:
        coefficients.reverse()
    positive_at_zero = coefficients[0] > 0
    terms = coefficients[-2::-1]
    low, high = 0.0, 1.0
    while high - low > 1e-12 * low:
        mid = (low + high) / 2
        if mid == low or mid == high:
            break
        numerator, denominator = mid.as_integer_ratio()
        # Evaluate with integer Horner steps. The denominator is a power of
        # two, so shifts clear it exactly, even for subnormal inputs.
        shift = denominator.bit_length() - 1
        value = coefficients[-1]
        for power, coefficient in enumerate(terms, 1):
            value = value * numerator + (coefficient << (power * shift))
        if value == 0:
            low = high = mid
        elif (value > 0) == positive_at_zero:
            low = mid
        else:
            high = mid

    root = (low + high) / 2
    if root == 0:
        return _measure(None, "1", "out_of_range")
    rate = root - 1 if reciprocal else (1 - root) / root
    if not math.isfinite(rate) or rate <= -1:
        return _measure(None, "1", "out_of_range")
    return _measure(rate, "1")


def _payback(capital: Fraction, flows: list[Fraction]) -> dict:
    if capital == 0:
        return _measure(0.0, "a")
    remaining = capital
    for year, flow in enumerate(flows):
        if flow >= remaining:
            return _measure(year + float(remaining / flow), "a")
        remaining -= flow
    return _measure(None, "a", "not_reached")


def profitability(request: dict) -> dict:
    """Return year-0 NPV and before-tax profitability measures from cash_flow.

    IRR is a rate above -1 that zeros NPV on all net flows, independent of the
    requested rate. With zeros omitted, one flow sign change gives one root
    (Descartes). Multiple changes give the positive root only if cumulative
    flows start negative and change sign once to positive (Norstrom). If the
    final cumulative flow is zero, first remove the zero-rate root and check
    for a strictly positive rate.

    Operating cash flow (OCF) is revenue plus signed variable and fixed costs.
    ROI subtracts fixed capital less salvage value from total OCF, divides by operating years,
    then divides by fixed capital plus working capital and land.
    Payback interpolates within the first operating year whose cumulative OCF
    covers fixed capital, with time measured from the start of operation.
    Discounted payback discounts OCF and each fixed capital installment to
    year 0 using the table factors. Both paybacks exclude working capital,
    land and salvage receipts.

    ROI and paybacks follow Turton et al., Analysis, Synthesis, and Design of
    Chemical Processes, chapter 10, with ROI based on total capital.
    """
    table = cash_flow(request)
    if not table["ok"]:
        return {"ok": False, "npv": None, "irr": _measure(None, "1", "invalid_input"),
                "roi": _measure(None, "1", "invalid_input"),
                "payback": _measure(None, "a", "invalid_input"),
                "discounted_payback": _measure(None, "a", "invalid_input"), "issues": table["issues"]}

    rows = table["years"]
    operating = [row for row in rows if row["phase"] == "operation"]
    # Other columns can overflow when combined even if every net flow is finite.
    ocf = [sum(Fraction(row[key]) for key in ("revenue", "variable_opex", "fixed_opex"))
           for row in operating]
    capital = Fraction(float(request["fixed_capital"]))
    salvage = Fraction(table["totals"]["salvage"])
    investment = capital + sum(Fraction(float(request.get(key, 0))) for key in ("working_capital", "land"))
    roi = _measure(None, "1", "no_investment")
    if investment:
        try:
            roi = _measure(float((sum(ocf) - capital + salvage) / len(ocf) / investment), "1")
        except OverflowError:
            roi = _measure(None, "1", "out_of_range")
    discounted_capital = -sum(Fraction(row["fixed_capital"]) * Fraction(row["discount_factor"])
                              for row in rows)
    discounted_ocf = [flow * Fraction(row["discount_factor"]) for flow, row in zip(ocf, operating)]
    return {"ok": True, "npv": table["npv"], "irr": _irr(rows), "roi": roi,
            "payback": _payback(capital, ocf),
            "discounted_payback": _payback(discounted_capital, discounted_ocf), "issues": []}
