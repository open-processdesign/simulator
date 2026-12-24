"""Plant data beside the flowsheet: time stamps, tag mapping and averages (T321, pilot).

Read only: the data are compared with the last run, and nothing is written to the document or to a
plant system. `plant_data(doc, request)` takes a solved document and

    {"time": [text, ...],                       # one stamp per row
     "tags": {tag: [text | number | null, ...]},
     "mapping": [{"tag", "kind": "stream" | "unit", "id", "quantity", "component"?, "unit"}, ...],
     "utc_offset": minutes,                     # for stamps that carry no offset of their own
     "date_order"?: "dmy" | "mdy",              # for dates written with slashes
     "start"?, "end"?: text,                    # window; the whole record otherwise
     "max_gap"?: s, "hold"?: bool}

Time stamps. ISO 8601 (`2026-12-24T10:00:00+03:00`, `Z`, blank instead of `T`) and day-first dates
with points (`24.12.2026 10:00`) are read as they are. Dates with slashes need an order; it is taken
from the data only when some day is above 12, and asked for otherwise. A stamp with its own offset
keeps it; the others take `utc_offset`, one fixed offset, so a record that crosses a change of the
clocks must carry offsets. Such a record steps back in time and is reported. Rows are then sorted;
of rows with the same stamp the last counts.

Values that are not finite numbers (`Bad`, `NaN`, empty, ...) are counted as bad and left out.
Averages are weighted with time: ∫ x dt / ∫ dt over the window, linear between readings or, with
`hold`, holding the last reading as a historian with exception reporting stores it. Intervals longer
than `max_gap` (default: five times the median interval) are left out of both integrals, and the
share of the window that is covered is reported.

Drift: least-squares line through the readings of the window. A tag is not steady when the slope
differs from zero (t test, 99 %) and the change over the window is larger than the scatter of the
readings about the line; a small but significant slope of a long record is no reason to reject it.
"""

from __future__ import annotations

import bisect
import math
import re
import statistics
from datetime import datetime, timedelta, timezone
from typing import Any

from .adapter import Issue, Severity
from .diagrams import DiagramError

_ATM = 101325.0
_LB = 0.45359237
# Plant unit -> (dimension, factor to SI, added in SI after the factor).
UNITS: dict[str, tuple[str, float, float]] = {
    "K": ("temperature", 1.0, 0.0), "degC": ("temperature", 1.0, 273.15), "degF": ("temperature", 5 / 9, 459.67 * 5 / 9),
    "Pa": ("pressure", 1.0, 0.0), "kPa": ("pressure", 1e3, 0.0), "MPa": ("pressure", 1e6, 0.0), "bar": ("pressure", 1e5, 0.0),
    "barg": ("pressure", 1e5, _ATM), "kPag": ("pressure", 1e3, _ATM), "psia": ("pressure", 6894.757293168, 0.0), "psig": ("pressure", 6894.757293168, _ATM),
    "kg/s": ("mass_flow", 1.0, 0.0), "kg/h": ("mass_flow", 1 / 3600, 0.0), "t/h": ("mass_flow", 1 / 3.6, 0.0), "lb/h": ("mass_flow", _LB / 3600, 0.0),
    "mol/s": ("molar_flow", 1.0, 0.0), "kmol/h": ("molar_flow", 1 / 3.6, 0.0),
    "m3/s": ("volumetric_flow", 1.0, 0.0), "m3/h": ("volumetric_flow", 1 / 3600, 0.0), "L/min": ("volumetric_flow", 1 / 60000, 0.0),
    "W": ("power", 1.0, 0.0), "kW": ("power", 1e3, 0.0), "MW": ("power", 1e6, 0.0),
    "1": ("fraction", 1.0, 0.0), "%": ("fraction", 0.01, 0.0),
}
SI = {"temperature": "K", "pressure": "Pa", "mass_flow": "kg/s", "molar_flow": "mol/s", "volumetric_flow": "m3/s", "power": "W", "fraction": "1"}
# Quantity of the results -> dimension.
STREAM_QUANTITIES = {"temperature": "temperature", "pressure": "pressure", "mass_flow": "mass_flow", "molar_flow": "molar_flow",
                     "volumetric_flow": "volumetric_flow", "vapor_fraction": "fraction", "mole_fraction": "fraction"}
UNIT_QUANTITIES = {"temperature": "temperature", "pressure": "pressure", "duty": "power", "power": "power",
                   "condenser_duty": "power", "reboiler_duty": "power"}

_ISO = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})")
_POINTS = re.compile(r"(\d{1,2})\.(\d{1,2})\.(\d{4})")
_SLASH = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})")
_CLOCK = re.compile(r"(\d{1,2}):(\d{2})(?::(\d{2})(?:[.,](\d{1,9}))?)?\s*(AM|PM)?\s*(Z|UTC|[+-]\d{2}:?\d{2})?", re.IGNORECASE)


def _issue(severity: Severity, code: str, **params: Any) -> Issue:
    return Issue(severity, code, f"issues.{code}", None, params)  # a tag is nothing on the flowsheet to go to


def parse_time(text: Any, offset: int, order: str | None) -> tuple[float, bool]:
    """Seconds since 1970 UTC, and whether the stamp carried its own offset. Raises ValueError."""
    raw = str(text).strip()
    if m := _ISO.match(raw):
        year, month, day = (int(g) for g in m.groups())
    elif m := _POINTS.match(raw):
        day, month, year = (int(g) for g in m.groups())
    elif (m := _SLASH.match(raw)) and order in ("dmy", "mdy"):
        a, b, year = (int(g) for g in m.groups())
        day, month = (a, b) if order == "dmy" else (b, a)
    else:
        raise ValueError(raw)
    rest = raw[m.end():].lstrip("Tt ,")
    hour = minute = second = micro = 0
    zone = None
    if rest:
        c = _CLOCK.fullmatch(rest.strip())
        if not c:
            raise ValueError(raw)
        hour, minute, second = int(c[1]), int(c[2]), int(c[3] or 0)
        micro = int(((c[4] or "") + "000000")[:6])
        if c[5]:
            if not 1 <= hour <= 12:
                raise ValueError(raw)
            hour = hour % 12 + (12 if c[5].upper() == "PM" else 0)
        zone = c[6]
    if zone and zone.upper() not in ("Z", "UTC"):
        sign, digits = (-1 if zone[0] == "-" else 1), zone[1:].replace(":", "")
        shift = sign * (int(digits[:2]) * 60 + int(digits[2:]))
    else:
        shift = 0 if zone else offset
    stamp = datetime(year, month, day, hour, minute, second, micro, tzinfo=timezone(timedelta(minutes=shift)))
    return stamp.timestamp(), zone is not None


def _date_order(times: list[Any], given: Any) -> str | None:
    if given in ("dmy", "mdy"):
        return given
    pairs = [(int(m[1]), int(m[2])) for t in times if (m := _SLASH.match(str(t).strip()))]
    if not pairs:
        return None
    first, second = any(a > 12 for a, _ in pairs), any(b > 12 for _, b in pairs)
    if first == second:  # never above 12, or a mixture
        raise DiagramError("plant_date_order", target="plant_data")
    return "dmy" if first else "mdy"


def parse_value(raw: Any) -> float | None:
    """A finite number, also with a decimal comma; None for a bad reading."""
    if isinstance(raw, bool) or raw is None:
        return None
    if isinstance(raw, (int, float)):
        return float(raw) if math.isfinite(raw) else None
    text = str(raw).strip().replace("\u00a0", "")
    if re.fullmatch(r"[-+]?(\d+[.,]?\d*|[.,]\d+)([eE][-+]?\d+)?", text):
        value = float(text.replace(",", "."))
        return value if math.isfinite(value) else None
    return None


def average(ts: list[float], xs: list[float], start: float, end: float, max_gap: float, hold: bool) -> tuple[float | None, float]:
    """Time-weighted mean over [start, end] and the time that it covers."""
    area = covered = 0.0
    for a, b, xa, xb in zip(ts, ts[1:], xs, xs[1:]):
        lo, hi = max(a, start), min(b, end)
        if hi <= lo or b - a > max_gap:
            continue
        if hold:
            area += xa * (hi - lo)
        else:
            area += (xa + (xb - xa) * ((lo + hi) / 2 - a) / (b - a)) * (hi - lo)
        covered += hi - lo
    return (area / covered if covered > 0 else None), covered


def _drift(ts: list[float], xs: list[float], span: float) -> tuple[float, bool]:
    """Change over the window by a least-squares line, and whether the tag is steady."""
    from scipy.stats import t as student

    n = len(ts)
    if n < 5:
        return 0.0, True
    tm, xm = math.fsum(ts) / n, math.fsum(xs) / n
    sxx = math.fsum((t - tm) ** 2 for t in ts)
    slope = math.fsum((t - tm) * (x - xm) for t, x in zip(ts, xs)) / sxx
    scatter = math.sqrt(math.fsum((x - xm - slope * (t - tm)) ** 2 for t, x in zip(ts, xs)) / (n - 2))
    change = slope * span
    if abs(change) <= 1e-12 * max(abs(xm), 1e-300):
        return change, True
    significant = scatter == 0 or abs(slope) / (scatter / math.sqrt(sxx)) > float(student.ppf(0.995, n - 2))
    return change, not (significant and abs(change) > scatter)


def _model(doc: dict[str, Any], row: dict[str, Any]) -> tuple[float | None, str]:
    """The value of the last run and its dimension."""
    results = doc.get("results") or {}
    kind, name, quantity = row.get("kind"), row.get("id"), row.get("quantity")
    known = {"stream": STREAM_QUANTITIES, "unit": UNIT_QUANTITIES}.get(kind)
    if known is None or quantity not in known:
        raise DiagramError("invalid_option", target=str(row.get("tag")), option="quantity")
    if name not in {x["id"] for x in doc.get("streams" if kind == "stream" else "units", [])}:
        raise DiagramError("plant_unknown_target", target=str(row.get("tag")), id=str(name))
    found = (results.get("streams" if kind == "stream" else "units") or {}).get(name) or {}
    if quantity == "mole_fraction":
        component = row.get("component")
        if component not in {c["id"] for c in doc.get("components", [])}:
            raise DiagramError("plant_unknown_target", target=str(row.get("tag")), id=str(component))
        return (found.get("mole_fractions") or {}).get(component), "fraction"
    value = (found.get(quantity) or {}).get("value")
    return (None if value is None else float(value)), known[quantity]


def _calculate(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    times, tags, mapping = request.get("time"), request.get("tags"), request.get("mapping")
    if not (doc.get("results") or {}).get("converged"):
        raise DiagramError("plant_need_results")
    if not isinstance(times, list) or len(times) < 2 or not isinstance(tags, dict) or any(not isinstance(v, list) or len(v) != len(times) for v in tags.values()):
        raise DiagramError("plant_table")
    if not isinstance(mapping, list) or not mapping:
        raise DiagramError("plant_need_mapping")
    offset = request.get("utc_offset", 0)
    if isinstance(offset, bool) or not isinstance(offset, int) or abs(offset) > 14 * 60:
        raise DiagramError("out_of_range", target="plant_data", spec="utc_offset", min=-840, max=840)
    order = _date_order(times, request.get("date_order"))

    def stamp(text: Any, row: int | str) -> tuple[float, bool]:
        try:
            return parse_time(text, offset, order)
        except (ValueError, OverflowError) as exc:
            raise DiagramError("plant_time", target="plant_data", row=row, text=str(text)[:40]) from exc

    issues: list[Issue] = []
    parsed = [stamp(t, k + 1) for k, t in enumerate(times)]
    seconds = [p[0] for p in parsed]
    back = [k for k in range(1, len(parsed)) if seconds[k] < seconds[k - 1]]
    forward = sum(b > a for a, b in zip(seconds, seconds[1:]))
    # A record in falling order is only sorted; single steps back in a rising one are worth a look.
    if back and forward >= len(back):
        issues.append(_issue(Severity.WARNING, "plant_time_order", target="plant_data", row=back[0] + 1, count=len(back)))
    last_of = {s: k for k, s in enumerate(seconds)}
    order_rows = [last_of[s] for s in sorted(last_of)]
    if len(order_rows) < len(seconds):
        issues.append(_issue(Severity.INFO, "plant_duplicates", target="plant_data", count=len(seconds) - len(order_rows)))
    ts = [seconds[k] for k in order_rows]
    start = stamp(request["start"], "start")[0] if request.get("start") else ts[0]
    end = stamp(request["end"], "end")[0] if request.get("end") else ts[-1]
    if not start < end or end <= ts[0] or start >= ts[-1]:
        raise DiagramError("plant_window", target="plant_data")
    given_gap = request.get("max_gap")
    if given_gap is not None and (isinstance(given_gap, bool) or not isinstance(given_gap, (int, float)) or not given_gap > 0):
        raise DiagramError("out_of_range", target="plant_data", spec="max_gap", min=0, max=None)
    hold = bool(request.get("hold", False))

    rows, series = [], {}
    seen: set[str] = set()
    for row in mapping:
        tag = row.get("tag") if isinstance(row, dict) else None
        if tag not in tags or tag in seen:
            raise DiagramError("plant_need_mapping")
        seen.add(tag)
        model, dimension = _model(doc, row)
        unit = UNITS.get(row.get("unit"))
        if unit is None or unit[0] != dimension:
            raise DiagramError("plant_unit", target=str(tag))
        cells = [parse_value(tags[tag][k]) for k in order_rows]
        inside = [k for k, t in enumerate(ts) if start <= t <= end]
        bad = sum(cells[k] is None for k in inside)
        good = [(t, c * unit[1] + unit[2]) for t, c in zip(ts, cells) if c is not None]
        gt, gx = [g[0] for g in good], [g[1] for g in good]
        gap = float(given_gap) if given_gap is not None else 5 * statistics.median(b - a for a, b in zip(gt, gt[1:])) if len(gt) > 1 else math.inf
        mean, covered = average(gt, gx, start, end, gap, hold)
        i, j = bisect.bisect_left(gt, start), bisect.bisect_right(gt, end)
        wt, wx = gt[i:j], gx[i:j]
        entry: dict[str, Any] = {"tag": tag, "kind": row["kind"], "id": row["id"], "quantity": row["quantity"], "component": row.get("component"),
                                 "readings": len(wx), "bad": bad, "coverage": covered / (end - start)}
        si = SI[dimension]
        def q(v: float | None, u: str = si) -> dict[str, Any]:
            return {"value": v, "unit": u}
        entry["model"] = q(model)
        if mean is None or len(wx) < 2:
            issues.append(_issue(Severity.WARNING, "plant_no_data", target=str(tag)))
            rows.append({**entry, "mean": q(None), "deviation": q(None), "difference": q(None), "drift": q(None), "steady": None, "agrees": None})
            continue
        spread = statistics.stdev(wx)
        change, steady = _drift(wt, wx, end - start)
        if not steady:
            issues.append(_issue(Severity.WARNING, "plant_not_steady", target=str(tag)))
        if entry["coverage"] < 0.8:
            issues.append(_issue(Severity.WARNING, "plant_coverage", target=str(tag), percent=round(100 * entry["coverage"])))
        difference = None if model is None else mean - model
        rows.append({**entry, "mean": q(mean), "deviation": q(spread), "minimum": q(min(wx)), "maximum": q(max(wx)), "difference": q(difference),
                     "drift": q(change), "steady": steady,
                     "agrees": None if difference is None else abs(difference) <= max(2 * spread, 1e-9 * abs(mean))})
        step = max(1, math.ceil(len(wt) / 400))
        series[tag] = {"time": [t - start for t in wt[::step]], "value": wx[::step], "unit": si}
    iso = lambda s: datetime.fromtimestamp(s, timezone(timedelta(minutes=offset))).isoformat()  # noqa: E731
    return {"ok": True, "issues": issues, "values": {}, "plant": {
        "tags": rows, "series": series, "start": iso(start), "end": iso(end), "rows": len(ts), "own_offsets": sum(p[1] for p in parsed), "date_order": order}}


def plant_data(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Averages of mapped plant tags against the last run. Never raises for bad input."""
    try:
        return _calculate(doc, request)
    except DiagramError as exc:
        return {"ok": False, "values": {}, "issues": [_issue(Severity.ERROR, exc.code, **exc.params)]}
