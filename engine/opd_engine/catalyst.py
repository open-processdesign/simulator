"""Catalyst activity decay and the economics of replacing it (T223, T229).

`catalyst_life(request)` works without a flowsheet (SI):

    {"decay": {"order": 1, "rate"? 1/s, or "pre_exponential" 1/s with "activation_energy" J/mol
               and "temperature" K},
     "damkohler": k τ of the fresh catalyst (first-order reaction, plug flow),
     "minimum_conversion"?, "horizon": 3 years,
     "economics"?: {"feed_rate" kg/s, "value" per kg converted, "catalyst_cost" per change,
                    "shutdown_cost" per change, "shutdown_time" s}}

Decay laws, separable, da/dt = −k_d a^n with a(0) = 1 (Levenspiel, *Chemical Reaction Engineering*,
3rd ed., ch. 21; Fogler, *Elements of Chemical Reaction Engineering*, ch. 10):
- n = 1: a = exp(−k_d t); n = 2: a = 1/(1 + k_d t); otherwise a = [1 + (n − 1) k_d t]^(1/(1−n)),
  which for n < 1 reaches zero at t = 1/((1 − n) k_d) and stays there.
- k_d = A exp(−E/RT) when given in Arrhenius form.

Reactor: a first-order reaction in plug flow with the rate scaled by the activity,
X(t) = 1 − exp(−a(t) Da). Time to the minimum conversion: a = −ln(1 − X_min)/Da, inverted.

Replacement: a cycle runs for t_c, then the plant stops for t_s while the catalyst is changed. The
gain per unit time is G(t_c) = [v F ∫₀^t_c X dt − C_cat − C_stop] / (t_c + t_s), the renewal-reward
average over repeated cycles; the best cycle maximises it (bounded search on the horizon). Without a
minimum conversion the economic optimum alone sets the cycle; with one, the cycle is the shorter of
the two.
"""

from __future__ import annotations

import math
from typing import Any

from .diagrams import DiagramError, _issue
from .adapter import Severity

R = 8.314462618
YEAR = 365.25 * 86400


def _q(value: float | None, unit: str) -> dict[str, Any]:
    return {"value": value, "unit": unit}


def _number(table: dict[str, Any], name: str, default: float | None = None, low: float = 0.0, strict: bool = True) -> float:
    value = table.get(name, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or (value <= low if strict else value < low):
        raise DiagramError("out_of_range", target="catalyst", spec=name, min=low, max=None)
    return float(value)


def activity(t: float, rate: float, order: float) -> float:
    if order == 1:
        return math.exp(-rate * t)
    base = 1 + (order - 1) * rate * t
    return base ** (1 / (1 - order)) if base > 0 else 0.0  # below first order the catalyst is dead in finite time


def time_to_activity(a: float, rate: float, order: float) -> float:
    """Inverse of `activity` for 0 < a ≤ 1."""
    if order == 1:
        return -math.log(a) / rate
    return (a ** (1 - order) - 1) / ((order - 1) * rate)


def conversion(t: float, rate: float, order: float, damkohler: float) -> float:
    return 1 - math.exp(-activity(t, rate, order) * damkohler)


def mean_conversion(t: float, rate: float, order: float, damkohler: float, steps: int = 400) -> float:
    """∫₀^t X dt / t by Simpson's rule."""
    if t <= 0:
        return conversion(0.0, rate, order, damkohler)
    n = steps + steps % 2
    h = t / n
    total = conversion(0.0, rate, order, damkohler) + conversion(t, rate, order, damkohler)
    total += sum((4 if k % 2 else 2) * conversion(k * h, rate, order, damkohler) for k in range(1, n))
    return total * h / 3 / t


def _calculate(request: dict[str, Any]) -> dict[str, Any]:
    from scipy.optimize import minimize_scalar

    decay = request.get("decay")
    if not isinstance(decay, dict):
        raise DiagramError("invalid_option", target="catalyst", option="decay")
    order = _number(decay, "order", 1.0, strict=False)
    if decay.get("rate") is not None:
        rate = _number(decay, "rate")
    else:
        rate = _number(decay, "pre_exponential") * math.exp(-_number(decay, "activation_energy", low=0.0, strict=False)
                                                             / (R * _number(decay, "temperature")))
        if not rate > 0:
            raise DiagramError("out_of_range", target="catalyst", spec="rate", min=0, max=None)
    damkohler = _number(request, "damkohler")
    horizon = _number(request, "horizon", 3 * YEAR)
    values: dict[str, dict[str, Any]] = {"decay_rate": _q(rate, "1/s"), "fresh_conversion": _q(conversion(0, rate, order, damkohler), "1")}
    limit = None
    if request.get("minimum_conversion") is not None:
        x_min = _number(request, "minimum_conversion")
        if x_min >= 1:
            raise DiagramError("out_of_range", target="catalyst", spec="minimum_conversion", min=0, max=1)
        needed = -math.log(1 - x_min) / damkohler
        if needed >= 1:
            raise DiagramError("catalyst_never_reaches")
        limit = time_to_activity(needed, rate, order)
        values["life_to_minimum"] = _q(limit, "s")
        values["activity_at_minimum"] = _q(needed, "1")
    cycle = limit
    economics = request.get("economics")
    if economics is not None:
        if not isinstance(economics, dict):
            raise DiagramError("invalid_option", target="catalyst", option="economics")
        feed, value = _number(economics, "feed_rate"), _number(economics, "value", low=0.0, strict=False)
        cost = _number(economics, "catalyst_cost", 0.0, strict=False) + _number(economics, "shutdown_cost", 0.0, strict=False)
        stop = _number(economics, "shutdown_time", 0.0, strict=False)

        def gain(t: float) -> float:
            return (value * feed * mean_conversion(t, rate, order, damkohler) * t - cost) / (t + stop)

        top = min(horizon, limit) if limit else horizon
        found = minimize_scalar(lambda t: -gain(t), bounds=(top * 1e-4, top), method="bounded", options={"xatol": top * 1e-7})
        best = float(found.x)
        values.update({"economic_cycle": _q(best, "s"), "gain_rate": _q(gain(best), "1/s"),
                       "economic_mean_conversion": _q(mean_conversion(best, rate, order, damkohler), "1")})
        cycle = best
        if limit and best >= limit * (1 - 1e-6):
            values["economic_cycle_limited"] = _q(1.0, "1")
    if cycle is not None:
        values["cycle"] = _q(cycle, "s")
        values["cycle_mean_conversion"] = _q(mean_conversion(cycle, rate, order, damkohler), "1")
    end = cycle if cycle else horizon
    points = [end * k / 100 for k in range(101)]
    return {"ok": True, "values": values,
            "catalyst": {"time": points, "activity": [activity(t, rate, order) for t in points],
                         "conversion": [conversion(t, rate, order, damkohler) for t in points]}, "issues": []}


def catalyst_life(request: dict[str, Any]) -> dict[str, Any]:
    """Activity, conversion and the best replacement cycle; never raises for bad input."""
    try:
        return _calculate(request)
    except DiagramError as exc:
        return {"ok": False, "values": {}, "catalyst": {"time": [], "activity": [], "conversion": []},
                "issues": [_issue(Severity.ERROR, exc.code, **exc.params)]}
