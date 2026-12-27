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

Break-even uses the contribution margin and discounted cash flow methods
described by Turton et al., Analysis, Synthesis, and Design of Chemical
Processes, chapter 10. See break_even for the input and output conventions.
Scenario comparison uses a common discount rate and currency. NPV alone can
mislead for unequal project lives, so compare also reports equivalent annual
value. See compare for the price-basis and annualization conventions.

profitability and after_tax also return ``traces``, the calculation steps of
their results in the format of adapters/trace.py (T1407, D916). The steps hold
the rows and sums of the calculation. The rate of return has no steps yet.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from dataclasses import asdict
from fractions import Fraction
from itertools import accumulate, zip_longest
from sys import float_info

from .adapter import Issue, Severity, Target
from .adapters.trace import q, step, table, trace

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


def _positive(value: object, field: str) -> float:
    number = _number(value, field)
    if number == 0:
        raise _out_of_range(field, 0)
    return number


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


def _money_trace(steps: list[dict]) -> dict:
    return trace(steps, ["turton_economics"])


def _discounting(rows: list[tuple[int, float, float, float]], rate: float, npv: float, currency: str) -> dict:
    """Step for a present value; rows hold year, cash flow, factor and their product."""
    return step("economics.discounting", {"discount_rate": q(rate, "1"), "npv": q(npv, currency)},
                table([("net_cash_flow", currency), ("discount_factor", "1"), ("discounted_cash_flow", currency)],
                      [(str(year), list(values)) for year, *values in rows]))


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
    flows = cash_flow(request)
    if not flows["ok"]:
        return {"ok": False, "npv": None, "irr": _measure(None, "1", "invalid_input"),
                "roi": _measure(None, "1", "invalid_input"),
                "payback": _measure(None, "a", "invalid_input"),
                "discounted_payback": _measure(None, "a", "invalid_input"), "issues": flows["issues"], "traces": {}}
    return _profitability(flows, request)


def _profitability(project: dict, request: dict) -> dict:
    rows, currency = project["years"], project["currency"]
    operating = [row for row in rows if row["phase"] == "operation"]
    # Other columns can overflow when combined even if every net flow is finite.
    ocf = [sum(Fraction(row[key]) for key in ("revenue", "variable_opex", "fixed_opex"))
           for row in operating]
    capital = Fraction(float(request["fixed_capital"]))
    salvage = Fraction(project["totals"]["salvage"])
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
    payback, discounted_payback = _payback(capital, ocf), _payback(discounted_capital, discounted_ocf)

    columns = ("revenue", "variable_opex", "fixed_opex", "fixed_capital", "land", "working_capital", "salvage", "net_cash_flow")
    npv = project["npv"]["value"]
    traces = {"npv": _money_trace([
        step("economics.yearly_cash_flow", {"net_cash_flow": q(project["totals"]["net_cash_flow"], currency)},
             table([(key, currency) for key in columns], [(str(row["year"]), [row[key] for key in columns]) for row in rows])),
        _discounting([(row["year"], row["net_cash_flow"], row["discount_factor"], row["discounted_cash_flow"]) for row in rows],
                     float(request["discount_rate"]), npv, currency)])}
    try:
        if roi["value"] is not None:
            traces["roi"] = _money_trace([step("economics.roi", {
                "operating_cash_flow": q(sum(ocf), currency), "fixed_capital": q(capital, currency), "salvage": q(salvage, currency),
                "operating_years": q(len(ocf), "1"), "investment": q(investment, currency), "roi": q(roi["value"], "1")})])
        for name, found, invested, flows in (("payback", payback, capital, ocf),
                                             ("discounted_payback", discounted_payback, discounted_capital, discounted_ocf)):
            if found["value"]:
                covered = list(accumulate(flows))[:math.ceil(found["value"])]
                traces[name] = _money_trace([step(f"economics.{name}", {
                    "fixed_capital" if name == "payback" else "discounted_capital": q(invested, currency), name: q(found["value"], "a")},
                    table([("operating_cash_flow", currency), ("covered", currency)],
                          [(str(k), [flows[k - 1], total]) for k, total in enumerate(covered, 1)]))])
    except OverflowError:  # a sum too large for a number; the measures say so themselves
        pass
    return {"ok": True, "npv": project["npv"], "irr": _irr(rows), "roi": roi, "payback": payback,
            "discounted_payback": discounted_payback, "issues": [], "traces": traces}


def _check_fields(value: object, field: str, allowed: set[str]) -> None:
    if not isinstance(value, dict):
        raise _InputError("invalid_option", target="economics", option=field)
    for key in value:
        if key not in allowed:
            raise _InputError("invalid_option", target="economics", option=key if isinstance(key, str) else field)


def _loan(financing: dict | None, capital: float, operating_years: int) -> tuple[float, float, list[float]]:
    if financing is None:
        return 0.0, 0.0, []
    _check_fields(financing, "financing", {"debt_share", "interest_rate", "term", "repayment"})
    debt = capital * _number(financing.get("debt_share"), "debt_share", 0, 1)
    rate = _number(financing.get("interest_rate"), "interest_rate")
    term = financing.get("term")
    if isinstance(term, bool) or not isinstance(term, int) or not 1 <= term <= operating_years:
        raise _out_of_range("term", 1, operating_years)
    repayment = financing.get("repayment", "annuity")
    if not isinstance(repayment, str) or repayment not in ("annuity", "equal_principal"):
        raise _InputError("invalid_option", target="economics", option="repayment")

    # In a level payment loan, principal grows by 1 + rate each year.
    # Scale the installments relative to the last one before allocating the debt.
    growth = 1 + rate if repayment == "annuity" else 1.0
    weights = [growth ** -years_left for years_left in reversed(range(term))]
    total = math.fsum(weights)
    return debt, rate, [debt * (weight / total) for weight in weights]


def _tax(income: float, carried: float, rate: float, losses: str) -> tuple[float, float]:
    if losses == "immediate":
        return income * rate, 0.0
    available = _sum((income, -carried), "taxable_income")
    return max(0.0, available) * rate, max(0.0, -available) if losses == "carry_forward" else 0.0


def _tax_view(rows: list[dict], view: str, currency: str, factors: list[float], rate_field: str) -> dict:
    field = f"{view}_cash_flow"
    flows = [row[field] for row in rows]
    irr_rows = [{"net_cash_flow": flow, "cumulative_cash_flow": _sum(flows[:i + 1], field)}
                for i, flow in enumerate(flows)]
    return {
        "npv": {"value": _sum((flow * factor for flow, factor in zip(flows, factors)), rate_field, -1),
                "unit": currency},
        "irr": _irr(irr_rows),
        "total_tax": {"value": _sum((row[f"{view}_tax"] for row in rows), f"{view}_tax"), "unit": currency},
    }


def after_tax(request: dict) -> dict:
    """Return annual after-tax cash flows and project and equity measures.

    The tax rules are generic and use the supplied rate. There is no inflation.
    Interest and cash flows are on the same basis.

    Depreciation starts in the first operating year and stops at sale in the
    last operating year. Once the schedule ends, book value stays at residual
    value. Sale adds salvage less the closing book value to taxable income,
    including a loss if the difference is negative. Land and working capital
    are recovered at cost and untaxed.

    Taxable income is revenue plus signed operating costs, less depreciation,
    plus any gain on sale, less interest for equity. Tax is paid as it arises.
    Carry-forward losses offset later profits without expiry during the project.
    Unused losses expire at the end. Immediate losses produce a same-year tax
    credit against other company income. The 'none' rule discards losses.

    Fixed-capital debt is drawn at construction year ends in proportion to
    spending. Cash interest accrues on each year's opening balance and is
    deductible, including during construction. Repayment starts in the first
    operating year and clears the balance in term years. Annuities use level
    total payments, or level principal at zero interest. Equal principal uses
    level principal throughout.

    Project cash flows exclude financing and use discount_rate. Equity cash
    flows subtract taxes computed after interest deductions, add drawdowns,
    subtract interest and principal, and use equity_discount_rate.
    """
    extra = {"tax_rate", "losses", "depreciation", "financing", "equity_discount_rate"}
    try:
        if not isinstance(request, dict):
            raise _InputError("invalid_option", target="economics", option="request")
        base = _calculate({key: value for key, value in request.items() if key not in extra})
        currency = base["currency"]
        tax_rate = _number(request.get("tax_rate"), "tax_rate", 0, 1)
        losses = request.get("losses", "carry_forward")
        if not isinstance(losses, str) or losses not in ("carry_forward", "immediate", "none"):
            raise _InputError("invalid_option", target="economics", option="losses")
        equity_rate = _number(request.get("equity_discount_rate", request["discount_rate"]),
                              "equity_discount_rate", -1)
        if equity_rate == -1:
            raise _out_of_range("equity_discount_rate", -1)

        capital = float(request["fixed_capital"])
        dep = request.get("depreciation")
        _check_fields(dep, "depreciation", {"method", "life", "residual_value", "factor"})
        schedule = depreciation({**dep, "basis": capital, "currency": currency})
        if not schedule["ok"]:
            return {"ok": False, "years": [], "project": None, "equity": None, "issues": schedule["issues"]}

        operating_years = request["operating_years"]
        debt, rate, installments = _loan(request.get("financing"), capital, operating_years)
        shares = request.get("construction", _DEFAULTS["construction"])
        share_total = math.fsum(shares)
        charges = schedule["years"]
        sale_book = charges[min(operating_years, len(charges)) - 1]["book_value"]

        years = []
        balance = project_loss = equity_loss = 0.0
        for row in base["years"]:
            year = row["year"]
            operating = year - len(shares)
            charge = charges[operating]["charge"] if 0 <= operating < len(charges) else 0.0
            gain = row["salvage"] - sale_book if operating == operating_years - 1 else 0.0
            project_income = _sum((row["revenue"], row["variable_opex"], row["fixed_opex"], -charge, gain),
                                  "project_taxable_income")
            project_tax, project_loss = _tax(project_income, project_loss, tax_rate, losses)

            drawdown = debt * (shares[year] / share_total) if operating < 0 else 0.0
            interest = balance * rate
            principal = 0.0
            if 0 <= operating < len(installments):
                principal = balance if operating == len(installments) - 1 else min(balance, installments[operating])
            balance = _sum((balance, drawdown, -principal), "loan_balance")
            equity_income = _sum((project_income, -interest), "equity_taxable_income")
            equity_tax, equity_loss = _tax(equity_income, equity_loss, tax_rate, losses)
            net = row["net_cash_flow"]
            years.append({
                "year": year, "phase": row["phase"], "net_cash_flow": net, "depreciation": charge,
                "gain_on_sale": gain, "project_taxable_income": project_income, "project_tax": project_tax,
                "project_cash_flow": _sum((net, -project_tax), "project_cash_flow"),
                "drawdown": drawdown, "interest": interest, "principal": principal, "loan_balance": balance,
                "equity_taxable_income": equity_income, "equity_tax": equity_tax,
                "equity_cash_flow": _sum((net, -equity_tax, drawdown, -interest, -principal), "equity_cash_flow"),
            })

        factors = [row["discount_factor"] for row in base["years"]]
        equity_factors = factors
        if equity_rate != request["discount_rate"]:
            try:
                equity_factors = [1.0 / (1.0 + equity_rate) ** row["year"] for row in years]
            except (OverflowError, ZeroDivisionError):
                raise _out_of_range("equity_discount_rate", -1) from None
        project = _tax_view(years, "project", currency, factors, "discount_rate")
        equity = _tax_view(years, "equity", currency, equity_factors, "equity_discount_rate")
    except _InputError as exc:
        return {"ok": False, "years": [], "project": None, "equity": None, "issues": [asdict(exc.issue)]}
    traces = {}
    for view, found, view_factors, discount in (("project", project, factors, request["discount_rate"]),
                                                ("equity", equity, equity_factors, equity_rate)):
        columns = ["net_cash_flow", "depreciation", f"{view}_taxable_income", f"{view}_tax",
                   *(("drawdown", "interest", "principal") if view == "equity" else ()), f"{view}_cash_flow"]
        traces[f"{view}_npv"] = _money_trace([
            step(f"economics.{view}_tax", {"tax_rate": q(tax_rate, "1"), "total_tax": q(found["total_tax"]["value"], currency)},
                 table([(key, currency) for key in columns], [(str(row["year"]), [row[key] for key in columns]) for row in years])),
            _discounting([(row["year"], flow, factor, flow * factor)
                          for row, flow, factor in zip(years, (row[f"{view}_cash_flow"] for row in years), view_factors)],
                         float(discount), found["npv"]["value"], currency)])
    return {"ok": True, "currency": currency, "years": years, "project": project, "equity": equity, "issues": [], "traces": traces}


def minimum_price(request: dict) -> dict:
    """Return the minimum price held constant over the project life in constant money.

    The target rate is therefore a real rate without inflation. After tax it must
    not be negative: with carried losses the NPV could then fall as the price rises.
    """
    result = {"ok": False, "price": None, "annual_revenue": None, "npv": None, "issues": []}
    price_fields = {"quantity", "quantity_unit", "byproduct_revenue", "target_rate", "view"}
    try:
        if not isinstance(request, dict):
            raise _InputError("invalid_option", target="economics", option="request")
        view = request.get("view", "before_tax")
        if not isinstance(view, str) or view not in ("before_tax", "project", "equity"):
            raise _InputError("invalid_option", target="economics", option="view")
        allowed = price_fields | _DEFAULTS.keys() | {"fixed_capital", "operating_years"}
        if view != "before_tax":
            allowed |= {"tax_rate", "losses", "depreciation", "financing"}
        _check_fields(request, "request", allowed)
        quantity = _number(request.get("quantity"), "quantity")
        rate = _number(request.get("target_rate"), "target_rate", -1)
        if quantity == 0:
            raise _out_of_range("quantity", 0)
        if rate == -1:
            raise _out_of_range("target_rate", -1)
        if view != "before_tax" and rate < 0:
            raise _out_of_range("target_rate", 0)
        unit = request.get("quantity_unit", "kg")
        if not isinstance(unit, str) or not unit:
            raise _InputError("invalid_option", target="economics", option="quantity_unit")
        byproduct = _number(request.get("byproduct_revenue", 0), "byproduct_revenue")
        inputs = {key: value for key, value in request.items() if key not in price_fields}
        inputs["discount_rate"] = rate

        def evaluate(revenue: float) -> tuple[dict, float]:
            data = {**inputs, "annual_revenue": revenue}
            if view == "before_tax":
                table = _calculate(data)
                return table, table["npv"]["value"]
            table = after_tax(data)
            if not table["ok"]:
                issue = table["issues"][0]
                raise _InputError(issue["code"], **issue["params"])
            return table, table[view]["npv"]["value"]

        table, npv = evaluate(byproduct)
        currency = table["currency"]
        price_unit = f"{currency}/{unit}"
        price = 0.0
        revenue = byproduct
        if npv < 0:
            rows = table["years"]
            if view == "before_tax":
                fractions = [row["production"] for row in rows]
                factors = [row["discount_factor"] for row in rows]
            else:
                ramp = inputs.get("production", [])
                operating_years = inputs["operating_years"]
                fractions = [0.0] * (len(rows) - operating_years) + ramp + [1.0] * (operating_years - len(ramp))
                factors = [1.0 / (1.0 + rate) ** row["year"] for row in rows]
            tax_rate = inputs.get("tax_rate", 0)
            losses = inputs.get("losses", "carry_forward")
            if not any(fractions) or (tax_rate == 1 and losses == "immediate"):
                return {**result, "ok": True, "price": _measure(None, price_unit, "not_reached")}
            slope = _sum((fraction * factor for fraction, factor in zip(fractions, factors)), "annual_revenue")
            if slope == 0:
                raise _out_of_range("annual_revenue", 0)

            if view == "before_tax":
                revenue = byproduct - npv / slope
            else:
                incomes = [row[f"{view}_taxable_income"] for row in rows]
                low = byproduct
                high = None
                if tax_rate == 1:
                    # Beyond this revenue each producing year absorbs even the
                    # sum of all baseline losses. NPV then stays constant.
                    loss = _sum((-min(0.0, income) for income in incomes), "annual_revenue")
                    increment = loss / min(filter(None, fractions))
                    candidate = max(low, byproduct + increment)
                    if candidate == byproduct or evaluate(candidate)[1] < 0:
                        return {**result, "ok": True, "price": _measure(None, price_unit, "not_reached")}
                    high = candidate

                if high is None:
                    step = max(-npv / slope, math.ulp(low))
                    for _ in range(57):
                        high = low + step
                        if evaluate(high)[1] >= 0:
                            break
                        low = high
                        step *= 2
                    else:
                        raise _out_of_range("annual_revenue", 0)
                while high - low > 1e-10 * high:
                    middle = low + (high - low) / 2
                    if middle == low or middle == high:
                        break
                    if evaluate(middle)[1] < 0:
                        low = middle
                    else:
                        high = middle
                revenue = high

            def at_price(revenue: float) -> tuple[float, float, float]:
                price = _number((revenue - byproduct) / quantity, "price")
                actual = byproduct + price * quantity
                if actual < revenue:
                    price = _number(math.nextafter(price, math.inf), "price")
                    actual = byproduct + price * quantity
                return price, actual, evaluate(actual)[1]

            price, revenue, npv = at_price(revenue)
            if view == "before_tax" and npv < 0:
                price, revenue, npv = at_price(math.nextafter(revenue - npv / slope, math.inf))
            if npv < 0:
                raise _out_of_range("price", 0)

        return {"ok": True, "price": _measure(price, price_unit), "issues": [],
                "annual_revenue": {"value": revenue, "unit": currency}, "npv": {"value": npv, "unit": currency}}
    except _InputError as exc:
        return {**result, "issues": [asdict(exc.issue)]}


def _tax_break_even(npv: Callable[[float], float], base: float, step: float,
                    limit: float) -> tuple[float | None, str]:
    """Zero of the after-tax NPV: between zero and the base value, else above it by doubling."""
    start, bottom = npv(base), npv(0.0)
    if start == 0:
        return (None, "indeterminate") if bottom == npv(min(step, limit)) == 0 else (base, "ok")
    low, high, sign = 0.0, base, bottom < 0
    if bottom == 0 or (bottom < 0) == (start < 0):
        if bottom == 0:
            return 0.0, "ok"
        low, high = base, base
        for _ in range(20):
            if high >= limit:
                return None, "not_reached"
            low, high = high, min(limit, 2 * high or step)
            value = npv(high)
            if value == 0 or (value < 0) != sign:
                break
        else:
            return None, "not_reached"
    while high - low > 1e-11 * high:
        middle = low + (high - low) / 2
        if middle in (low, high):
            break
        value = npv(middle)
        if value and (value < 0) == sign:
            low = middle
        else:
            high = middle
    return high, "ok"

def break_even(request: dict) -> dict:
    """Return yearly production thresholds and single-input zero-NPV values.

    Inputs follow minimum_price, with a required nonnegative price and
    discount_rate in place of target_rate. Yearly results are before tax at
    steady operation, independent of the ramp. Product and by-product revenue
    and variable costs scale with production. Divide fixed annual cost (plus
    the full fixed capital divided by operating life for the write-off case)
    by the full-rate contribution. Margin of safety is one minus the threshold,
    so thresholds above full production give negative margins.

    Project results vary one input at a time, holding the other inputs fixed.
    Capital is in currency, and variable and fixed costs are yearly amounts at
    full production, expressed in the same currency.
    Production factor multiplies every operating year's ramp fraction and is
    limited to [0, 1]. Price, capital and full-rate costs are nonnegative.
    Fixed capital changes preserve the salvage and depreciation residual
    fractions of capital. With zero base capital, salvage stays at its input
    amount and residual remains zero. The loan's debt share stays fixed.
    Relative change is (threshold / base) - 1, or null for a zero base.

    Before tax, solve the affine NPV equation directly. After tax, bracket and
    bisect NPV using the annual cash flows and loss rules of after_tax. A nonnegative
    real discount rate is required after tax. Look between zero and the input value
    first, then above it up to about a million times. A constant zero NPV is indeterminate. A positive NPV at
    zero price alone does not make zero price a break-even point.
    """
    result = {"ok": False, "yearly": None, "project": None, "npv": None, "issues": []}
    fields = {"quantity", "quantity_unit", "byproduct_revenue", "price", "view"}
    try:
        if not isinstance(request, dict):
            raise _InputError("invalid_option", target="economics", option="request")
        view = request.get("view", "before_tax")
        if not isinstance(view, str) or view not in ("before_tax", "project", "equity"):
            raise _InputError("invalid_option", target="economics", option="view")
        allowed = fields | _DEFAULTS.keys() | {"fixed_capital", "operating_years", "discount_rate"}
        if view != "before_tax":
            allowed |= {"tax_rate", "losses", "depreciation", "financing"}
        _check_fields(request, "request", allowed)
        quantity = _number(request.get("quantity"), "quantity")
        if quantity == 0:
            raise _out_of_range("quantity", 0)
        rate = _number(request.get("discount_rate"), "discount_rate", -1 if view == "before_tax" else 0)
        unit = request.get("quantity_unit", "kg")
        if not isinstance(unit, str) or not unit:
            raise _InputError("invalid_option", target="economics", option="quantity_unit")
        byproduct = _number(request.get("byproduct_revenue", 0), "byproduct_revenue")
        price = _number(request.get("price"), "price")
        revenue = _sum((price * quantity, byproduct), "annual_revenue", 0)
        inputs = {key: value for key, value in request.items() if key not in fields}
        inputs["annual_revenue"] = revenue

        def evaluate(data: dict) -> dict:
            if view == "before_tax":
                return _calculate(data)
            table = after_tax(data)
            if not table["ok"]:
                issue = table["issues"][0]
                raise _InputError(issue["code"], **issue["params"])
            return table

        table = evaluate(inputs)
        currency = table["currency"]
        capital = float(inputs["fixed_capital"])
        years = inputs["operating_years"]
        variable, fixed, salvage = (float(inputs.get(key, 0))
                                   for key in ("variable_opex", "fixed_opex", "salvage_value"))
        ramp = inputs.get("production", [])
        ramp = ramp + [1.0] * (years - len(ramp))
        contribution = revenue - variable
        yearly = {}
        for key, charge in (("cash", 0.0), ("with_writeoff", capital / years)):
            point = (fixed / contribution + charge / contribution) if contribution > 0 else None
            status = "no_positive_contribution" if point is None else "ok"
            if point is not None and not math.isfinite(point):
                point, status = None, "out_of_range"
            yearly[key] = {**_measure(point, "1", status),
                           "margin_of_safety": None if point is None else 1 - point}

        factors = [1.0 / (1.0 + rate) ** row["year"] for row in table["years"]]
        base_npv = (table if view == "before_tax" else table[view])["npv"]
        base_value = base_npv["value"]
        if view == "before_tax":
            operating = factors[-years:]
            weighted_ramp = _sum((f * r for f, r in zip(operating, ramp)), "production")
            capital_weight = _sum((f * s for f, s in zip(factors, inputs.get("construction", [1.0]))),
                                  "fixed_capital")
            salvage_weight = salvage / capital * factors[-1] if capital else 0.0
            slopes = (contribution * weighted_ramp, quantity * weighted_ramp,
                      salvage_weight - capital_weight, -weighted_ramp, -_sum(operating, "fixed_opex"))

        project = {}
        variables = (
            ("production_factor", 1.0, "1"), ("price", price, f"{currency}/{unit}"),
            ("fixed_capital", capital, currency), ("variable_opex", variable, currency),
            ("fixed_opex", fixed, currency),
        )
        for index, (field, base, value_unit) in enumerate(variables):
            value, status = None, "not_reached"
            if view == "before_tax":
                slope = slopes[index]
                if slope:
                    root = base - base_value / slope
                    if not math.isfinite(slope) or not math.isfinite(root):
                        status = "out_of_range"
                    elif root >= 0 and (field != "production_factor" or root <= 1):
                        value, status = root, "ok"
                elif base_value == 0:
                    status = "indeterminate"
            else:
                def at(value: float) -> dict:
                    if value == base:
                        return table
                    data = inputs.copy()
                    if field == "production_factor":
                        data["production"] = [fraction * value for fraction in ramp]
                    elif field == "price":
                        data["annual_revenue"] = _sum((value * quantity, byproduct), "annual_revenue", 0)
                    else:
                        data[field] = value
                        if field == "fixed_capital" and capital:
                            dep = inputs["depreciation"]
                            data["salvage_value"] = salvage / capital * value
                            data["depreciation"] = {**dep, "residual_value":
                                                    (dep.get("residual_value", 0) / capital) * value}
                    return evaluate(data)

                scale = max(revenue, variable, fixed, capital) or 1.0
                step = base or (scale / quantity if field == "price" else scale)
                limit = 1.0 if field == "production_factor" else math.inf
                try:
                    value, status = _tax_break_even(lambda x: at(x)[view]["npv"]["value"], base, step, limit)
                except _InputError:
                    status = "out_of_range"
            relative = value / base - 1 if base and value is not None else None
            project[field] = {**_measure(value, value_unit, status),
                              "relative_change": relative if relative is None or math.isfinite(relative) else None}
    except _InputError as exc:
        return {**result, "issues": [asdict(exc.issue)]}
    return {"ok": True, "yearly": yearly, "project": project, "npv": base_npv, "issues": []}


def _comparison_scenario(scenario: dict, view: str, rate: float, currency: str,
                         exchange_rates: dict, cost_index: float | None) -> tuple[dict, list[float]]:
    _check_fields(scenario, "scenario", {"name", "request", "cost_index"})
    original = scenario.get("request")
    if not isinstance(original, dict):
        raise _InputError("invalid_option", target="economics", option="request")
    source = original.get("currency", _DEFAULTS["currency"])
    if not isinstance(source, str) or not source.strip():
        raise _InputError("invalid_option", target="economics", option="currency")
    exchange = 1.0
    if source != currency:
        field = f"exchange_rates.{source}"
        if source not in exchange_rates:
            raise _InputError("missing_spec", target="economics", spec=field)
        exchange = _positive(exchange_rates[source], field)

    basis = 1.0
    inputs = {**original, "discount_rate": rate}
    if cost_index is not None:
        if "cost_index" not in scenario:
            raise _InputError("missing_spec", target="economics", spec="cost_index")
        basis = _positive(cost_index / _positive(scenario["cost_index"], "cost_index"), "cost_index")
        for field in ("fixed_capital", "salvage_value"):
            if field in inputs:
                inputs[field] = _number(inputs[field], field) * basis
        dep = inputs.get("depreciation")
        if view != "before_tax" and isinstance(dep, dict) and "residual_value" in dep:
            residual = _number(dep["residual_value"], "residual_value") * basis
            inputs["depreciation"] = {**dep, "residual_value": residual}
    elif "cost_index" in scenario:
        raise _InputError("invalid_option", target="economics", option="cost_index")

    if view == "before_tax":
        table = _calculate(inputs)
        measures = _profitability(table, inputs)
        flow_field = "net_cash_flow"
    else:
        table = after_tax({**inputs, "equity_discount_rate": rate})
        if not table["ok"]:
            issue = table["issues"][0]
            raise _InputError(issue["code"], **issue["params"])
        measures = table[view]
        flow_field = f"{view}_cash_flow"

    rows = table["years"]
    life = rows[-1]["year"]
    annuity = _sum(((1 + rate) ** -year for year in range(1, life + 1)), "equivalent_annual_value", 0)
    flows = [_sum((row[flow_field] * exchange,), flow_field) for row in rows]
    npv = _sum((measures["npv"]["value"] * exchange,), "npv")
    annual = _sum((npv / annuity,), "equivalent_annual_value")
    capital = _sum((inputs.get(key, 0) * exchange for key in ("fixed_capital", "land", "working_capital")),
                   "capital")
    if view == "equity":
        capital = _sum((capital, *(-row["drawdown"] * exchange for row in rows)), "capital")
    metrics = {"npv": _measure(npv, currency), "irr": measures["irr"],
               "capital": _measure(capital, currency),
               "equivalent_annual_value": _measure(annual, f"{currency}/a")}
    for key in ("roi", "payback", "discounted_payback"):
        if key in measures:
            metrics[key] = measures[key]
    return {"name": scenario["name"], "project_years": life, "operating_years": inputs["operating_years"],
            "source_currency": source, "exchange_rate": exchange, "cost_index_factor": basis,
            "metrics": metrics}, flows


def compare(request: dict) -> dict:
    """Compare 2–20 named scenario requests using the existing economics views.

    The request has scenarios (each with name and request), discount_rate,
    view (before_tax uses cash_flow inputs, project and equity use after_tax
    inputs), currency (default USD) and optional base (scenario name, first
    by default). The common rate overrides both
    scenario rates. Exchange rates map source currencies to units of the common
    currency per source unit. Each scenario needs an index when a common
    cost_index is given. The common/source index ratio rebases fixed capital,
    salvage and depreciation residual. All other amounts already have the
    intended price basis. Exchange rates are constant for the whole project.

    NPV by itself can mislead for unequal lives. Equivalent annual value is
    NPV divided by the present value of a unit annuity from year 1 through the
    last project year, including elapsed construction time. This is the
    standard discounted cash flow annualization (Turton et al., Analysis,
    Synthesis, and Design of Chemical Processes, chapter 10). An annualized
    ranking assumes comparable service and repeatability where applicable.
    Capital includes fixed capital, land and working capital, less loan
    drawdowns in the equity view. Paybacks and ROI follow profitability and
    are available in the before-tax view. Payback timing is unchanged.

    Deltas are scenario minus base, in the original measure's unit. Incremental
    IRR applies the profitability IRR rules to year-aligned common-currency
    cash flow differences, using zeros beyond the shorter project's last year.
    Rankings are descending with ties in input order. Conflicts name strict
    reversals between defined IRRs and NPV.
    """
    result = {"ok": False, "scenarios": [], "rankings": {}, "irr_npv_conflicts": [], "issues": []}
    target = None
    try:
        _check_fields(request, "request",
                      {"scenarios", "discount_rate", "view", "currency", "base", "cost_index", "exchange_rates"})
        scenarios = request.get("scenarios")
        if not isinstance(scenarios, list) or not 2 <= len(scenarios) <= 20:
            raise _out_of_range("scenarios", 2, 20)
        view = request.get("view", "before_tax")
        if view not in ("before_tax", "project", "equity"):
            raise _InputError("invalid_option", target="economics", option="view")
        rate = _number(request.get("discount_rate"), "discount_rate", -1)
        if rate == -1:
            raise _out_of_range("discount_rate", -1)
        currency = request.get("currency", _DEFAULTS["currency"])
        if not isinstance(currency, str) or not currency.strip():
            raise _InputError("invalid_option", target="economics", option="currency")
        exchanges = request.get("exchange_rates", {})
        if not isinstance(exchanges, dict):
            raise _InputError("invalid_option", target="economics", option="exchange_rates")
        index = _positive(request["cost_index"], "cost_index") if "cost_index" in request else None

        reports, cash_flows = {}, {}
        for i, scenario in enumerate(scenarios, 1):
            name = scenario.get("name") if isinstance(scenario, dict) else None
            target = f"scenarios[{i}]"
            if not isinstance(name, str) or not name.strip():
                raise _InputError("invalid_option", target=target, option="name")
            target = name
            if name in reports:
                raise _InputError("invalid_option", target=target, option="name")
            reports[name], cash_flows[name] = _comparison_scenario(scenario, view, rate, currency, exchanges, index)

        target = None
        base = request.get("base", next(iter(reports)))
        if not isinstance(base, str) or base not in reports:
            raise _InputError("invalid_option", target="economics", option="base")
        base_metrics = reports[base]["metrics"]
        for name, report in reports.items():
            target = name
            deltas = {}
            for key, metric in report["metrics"].items():
                reference = base_metrics[key]
                value, origin = metric["value"], reference["value"]
                if value is None or origin is None:
                    status = metric["status"] if value is None else reference["status"]
                    deltas[key] = _measure(None, metric["unit"], status)
                else:
                    delta = _sum((value, -origin), key)
                    deltas[key] = _measure(delta, metric["unit"])

            differences = [_sum((a, -b), "incremental_cash_flow")
                           for a, b in zip_longest(cash_flows[name], cash_flows[base], fillvalue=0.0)]
            rows = [{"net_cash_flow": flow,
                     "cumulative_cash_flow": _sum(differences[:i + 1], "incremental_cash_flow")}
                    for i, flow in enumerate(differences)]
            report.update(deltas=deltas, incremental_irr=_irr(rows))
    except _InputError as exc:
        issue = asdict(exc.issue)
        if target is not None:
            issue["params"]["target"] = target
        return {**result, "issues": [issue]}

    rankings = {key: sorted(reports, key=lambda name: reports[name]["metrics"][key]["value"], reverse=True)
                for key in ("npv", "equivalent_annual_value")}
    conflicts = []
    npv_order = rankings["npv"]
    for i, higher in enumerate(npv_order):
        first = reports[higher]["metrics"]
        for lower in npv_order[i + 1:]:
            second = reports[lower]["metrics"]
            a, b = first["irr"]["value"], second["irr"]["value"]
            if a is not None and b is not None and a < b and first["npv"]["value"] > second["npv"]["value"]:
                conflicts.append({"higher_npv": higher, "higher_irr": lower})
    return {"ok": True, "base": base, "view": view, "currency": currency, "discount_rate": rate,
            "scenarios": list(reports.values()), "rankings": rankings, "irr_npv_conflicts": conflicts, "issues": []}
