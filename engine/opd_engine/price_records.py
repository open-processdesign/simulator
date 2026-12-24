"""Price records with currency and date, and cost index series (T245, T247).

`price_records(doc, request)` brings dated prices and costs to one currency and date:

    {"target": {"currency", "date"}, "operating_hours"?: h per year,
     "prices": [{"stream", "price", "currency", "per", "date", "source"?}, ...],
     "costs"?: [{"name", "amount", "currency", "date", "source"?}, ...],
     "rates"?: [{"currency", "date", "value"}, ...],     # target currency per one unit of `currency`
     "index"?: {"name"?, "points": [{"date", "value"}, ...]}}

Dates are a year, a month or a day (`2024`, `2024-06`, `2024-06-15`). A value of a year or month
stands for the whole period. A series is read at a date in this order: the value of the same period;
the mean of the values inside the period (monthly values for a year); a straight line between the
middles of the neighbouring periods. Nothing is extrapolated: a date outside the series is an error,
because a wrong year is easy to miss in a plausible cost.

A price is first converted at the exchange rate of its own date and then escalated with the index in
the target currency, amount · rate(date) · index(target)/index(date) (index ratio: Peters, Timmerhaus
and West, *Plant Design and Economics for Chemical Engineers*, 5th ed., 2003, ch. 6). Escalating in
the original currency and exchanging at the target date is another convention and gives another
answer, so every factor is shown.

The module ships no index or price. CEPCI values are licensed by *Chemical Engineering*; the user
enters the values of their own licence, or an open index, with its name.

Streams that leave a feed are costs and streams that enter a product are revenue. The yearly amount
is price · flow of the last run · operating hours.
"""

from __future__ import annotations

import calendar
import math
import re
from typing import Any

from .adapter import Issue, Severity
from .diagrams import DiagramError

_LB = 0.45359237
# per -> (flow of the stream results, SI amount in one unit)
PER = {"kg": ("mass_flow", 1.0), "t": ("mass_flow", 1000.0), "lb": ("mass_flow", _LB),
       "kmol": ("molar_flow", 1000.0), "m3": ("volumetric_flow", 1.0)}


def _issue(severity: Severity, code: str, **params: Any) -> Issue:
    return Issue(severity, code, f"issues.{code}", None, params)


def _finite(value: Any, positive: bool, target: str, spec: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or (positive and value <= 0):
        raise DiagramError("out_of_range", target=target, spec=spec, min=0 if positive else None, max=None)
    return float(value)


def parse_period(text: Any) -> tuple[float, float]:
    """Start and end of a year, month or day in years, e.g. 2024-06 -> 2024.4148, 2024.4973."""
    m = re.fullmatch(r"(\d{4})(?:-(\d{1,2})(?:-(\d{1,2}))?)?", str(text).strip())
    if not m or not 1900 <= int(m[1]) <= 2200:
        raise DiagramError("price_date", text=str(text)[:20])
    year = int(m[1])
    if m[2] is None:
        return float(year), float(year + 1)
    month = int(m[2])
    if not 1 <= month <= 12 or (m[3] and not 1 <= int(m[3]) <= calendar.monthrange(year, month)[1]):
        raise DiagramError("price_date", text=str(text)[:20])
    length = 366 if calendar.isleap(year) else 365
    before = sum(calendar.monthrange(year, k)[1] for k in range(1, month))
    first = before + (int(m[3]) - 1 if m[3] else 0)
    days = 1 if m[3] else calendar.monthrange(year, month)[1]
    return year + first / length, year + (first + days) / length


class Series:
    """Positive values of periods, e.g. a cost index or an exchange rate."""

    def __init__(self, points: Any, name: str) -> None:
        if not isinstance(points, list) or not points:
            raise DiagramError("price_series", name=name)
        self.name = name
        rows = []
        for p in points:
            if not isinstance(p, dict):
                raise DiagramError("price_series", name=name)
            rows.append((*parse_period(p.get("date")), _finite(p.get("value"), True, name, str(p.get("date")))))
        self.rows = sorted(rows)
        if len({r[:2] for r in rows}) < len(rows):
            raise DiagramError("price_series_twice", name=name)

    def at(self, date: Any) -> tuple[float, str]:
        """Value at a date and how it was found: "given", "mean" or "interpolated"."""
        start, end = parse_period(date)
        for a, b, v in self.rows:
            if (a, b) == (start, end):
                return v, "given"
        inside = [v for a, b, v in self.rows if start - 1e-9 <= a and b <= end + 1e-9]
        if inside:
            return math.fsum(inside) / len(inside), "mean"
        # The shortest period that holds the date, e.g. the month of a day.
        holding = [(b - a, v) for a, b, v in self.rows if a - 1e-9 <= start and end <= b + 1e-9]
        middle = (start + end) / 2
        points = sorted(((a + b) / 2, v) for a, b, v in self.rows)
        for (ta, va), (tb, vb) in zip(points, points[1:]):
            if ta <= middle <= tb and tb > ta:
                return va + (vb - va) * (middle - ta) / (tb - ta), "interpolated"
        if holding:
            return min(holding)[1], "given"
        raise DiagramError("price_series_range", name=self.name, date=str(date))


def _calculate(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    target = request.get("target") or {}
    currency, date = str(target.get("currency") or "").strip().upper(), target.get("date")
    if not currency:
        raise DiagramError("price_currency", name="target")
    parse_period(date)
    hours = _finite(request.get("operating_hours", 8000.0), True, "prices", "operating_hours")
    if hours > 8784:
        raise DiagramError("out_of_range", target="prices", spec="operating_hours", min=0, max=8784)
    tables: dict[str, list[dict[str, Any]]] = {}
    for row in request.get("rates") or []:
        tables.setdefault(str(row.get("currency") or "").strip().upper(), []).append(row)
    rates = {name: Series(rows, name) for name, rows in tables.items()}
    index = request.get("index") or {}
    series = Series(index["points"], str(index.get("name") or "index")) if index.get("points") else None
    issues: list[Issue] = []
    missing_source: list[str] = []

    def bring(amount: float, row: dict[str, Any], label: str) -> dict[str, Any]:
        own = str(row.get("currency") or "").strip().upper()
        if not own:
            raise DiagramError("price_currency", name=label)
        parse_period(row.get("date"))
        if own == currency:
            rate, rate_from = 1.0, "same"
        elif own in rates:
            rate, rate_from = rates[own].at(row["date"])
        else:
            raise DiagramError("price_rate_missing", name=label, currency=own, target=currency)
        factor, index_from = 1.0, None
        if series is not None:
            (now, how_now), (then, how_then) = series.at(date), series.at(row["date"])
            factor = now / then
            index_from = "interpolated" if "interpolated" in (how_now, how_then) else "mean" if "mean" in (how_now, how_then) else "given"
        if not str(row.get("source") or "").strip():
            missing_source.append(label)
        return {"currency": own, "date": str(row["date"]), "exchange_rate": rate, "exchange_from": rate_from, "index_factor": factor,
                "index_from": index_from, "amount": amount, "converted": amount * rate * factor, "source": str(row.get("source") or "")}

    units = {u["id"]: u["type"] for u in doc.get("units", [])}
    streams = {s["id"]: s for s in doc.get("streams", [])}
    results = (doc.get("results") or {}).get("streams") or {}
    prices = []
    for row in request.get("prices") or []:
        name = row.get("stream")
        if name not in streams:
            raise DiagramError("plant_unknown_target", target="prices", id=str(name))
        ends = units.get(streams[name]["from"]["unit"]), units.get(streams[name]["to"]["unit"])
        role = "feed" if ends[0] == "feed" else "product" if ends[1] == "product" else None
        if role is None:
            raise DiagramError("price_stream_boundary", id=str(name))
        if row.get("per") not in PER:
            raise DiagramError("invalid_option", target=str(name), option="per")
        quantity, size = PER[row["per"]]
        flow = ((results.get(name) or {}).get(quantity) or {}).get("value")
        if flow is None:
            raise DiagramError("safety_need_results", stream=name)
        entry = bring(_finite(row.get("price"), False, str(name), "price"), row, str(name))
        yearly = flow / size * 3600 * hours
        prices.append({"stream": name, "role": role, "per": row["per"], "yearly_quantity": yearly, "yearly_amount": entry["converted"] * yearly, **entry})
    if len({p["stream"] for p in prices}) < len(prices):
        raise DiagramError("price_stream_twice")
    costs = [{"name": str(row.get("name") or f"#{k + 1}"), **bring(_finite(row.get("amount"), False, str(row.get("name") or k + 1), "amount"), row, str(row.get("name") or f"#{k + 1}"))}
             for k, row in enumerate(request.get("costs") or [])]
    if not prices and not costs:
        raise DiagramError("price_need_records")
    if series is None and any(parse_period(r["date"]) != parse_period(date) for r in (*prices, *costs)):
        issues.append(_issue(Severity.WARNING, "price_not_escalated"))
    if missing_source:
        issues.append(_issue(Severity.INFO, "price_no_source", items=missing_source))
    boundary = [s for s, x in streams.items() if units.get(x["from"]["unit"]) == "feed" or units.get(x["to"]["unit"]) == "product"]
    unpriced = [s for s in boundary if s not in {p["stream"] for p in prices} and ((results.get(s) or {}).get("molar_flow") or {}).get("value")]
    if prices and unpriced:
        issues.append(_issue(Severity.INFO, "price_unpriced", items=unpriced))
    revenue = math.fsum(p["yearly_amount"] for p in prices if p["role"] == "product")
    material = math.fsum(p["yearly_amount"] for p in prices if p["role"] == "feed")
    money = lambda v: {"value": v, "unit": currency}  # noqa: E731
    return {"ok": True, "issues": issues, "values": {"revenue": money(revenue), "material_cost": money(material), "margin": money(revenue - material)},
            "price_records": {"currency": currency, "date": str(date), "index": series.name if series else None, "prices": prices, "costs": costs}}


def price_records(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Prices and costs in one currency at one date. Never raises for bad input."""
    try:
        return _calculate(doc, request)
    except DiagramError as exc:
        return {"ok": False, "values": {}, "issues": [_issue(Severity.ERROR, exc.code, **exc.params)]}
