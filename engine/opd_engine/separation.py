"""Gas permeation module and fixed-bed adsorber for a stream of a solved flowsheet (T159C).

`separation(doc, request)` reads the stream results and component names of the document (SI):

    {"type": "membrane", "stream", "permeances": {component: mol/(m²·s·Pa)}, "permeate_pressure",
     "flow": "mixed" | "cross" | "counter", exactly one of "area" and "stage_cut"}

    {"type": "adsorber", "stream", "component", "capacity" (mol/kg), "half_pressure" (Pa),
     "rate" (1/s), "bulk_density"?, "porosity"?, "diameter", "length", "breakthrough"?}

Membrane: flux of each component J_i = Q_i (x_i p_feed − y_i p_permeate) at constant pressures and
permeances, without a sweep gas. `mixed` is one well-mixed cell, `cross` a row of cells whose
permeate leaves at once, `counter` a row of cells with the permeate flowing against the feed
(Seader, Henley and Roper, Separation Process Principles, ch. 14).

Adsorber: one component of a gas on a clean, isothermal bed in plug flow with a constant velocity,
a Langmuir isotherm q* = q_m p / (p + p_half) and the linear driving force dq/dt = k (q* − q). In
the variables X = c/c_0, W = q/q_0, ξ = N z/L and τ = k (t − ε z/u) the balances are
∂X/∂ξ = −(W* − W) and ∂W/∂τ = W* − W, solved with the trapezoidal rule along characteristics, so
the front is not smeared by the grid. N = k ρ_b q_0 L / (u c_0) is the number of transfer units.
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Issue, Severity, Target
from .diagrams import DiagramError, _number
from .safety import _setting

_R = 8.314462618
_CELLS = 100
_MAX_UNITS = 2000.0  # a front this sharp is a step for every purpose here
_CURVE = 200  # points of the breakthrough curve


def _q(value: float, unit: str) -> dict[str, Any]:
    return {"value": float(value), "unit": unit}


def _issue(severity: Severity, code: str, **params: Any) -> Issue:
    return Issue(severity, code, f"issues.{code}", Target("stream", params.get("stream")), params)


# --- Membrane --------------------------------------------------------------------------------------

def _mixed(feed: list[float], permeance: list[float], area: float, high: float, low: float) -> list[float]:
    """Permeate flows of one well-mixed cell, from the root of Σ v_i(θ) = θ F."""
    from scipy.optimize import brentq

    total = sum(feed)

    def flows(cut: float) -> list[float]:
        L, V = (1 - cut) * total, cut * total
        return [f * a / (1 + a + q * area * low / V)
                for f, q in zip(feed, permeance) for a in (q * area * high / L,)]

    def balance(cut: float) -> float:
        return sum(flows(cut)) / (cut * total) - 1

    top = 1 - 1e-9
    if balance(top) > 0:
        return list(feed)  # everything permeates
    return flows(brentq(balance, 1e-12, top, xtol=1e-15, rtol=1e-13))


def _module(feed: list[float], permeance: list[float], area: float, high: float, low: float,
            flow: str) -> list[float]:
    """Total permeate flow of every component, mol/s."""
    return module(feed, permeance, area, high, low, flow)["permeate"]


def module(feed: list[float], permeance: list[float], area: float, high: float, low: float, flow: str,
           end: float | None = None, bore: float | None = None) -> dict[str, Any]:
    """`permeate` flow of every component [mol/s] and the `closed_pressure` of the permeate where its channel begins.

    `end`: pressure of the feed side at its outlet, falling evenly from `high`. `bore`: d(P^2)/ds of the permeate per mol/s of its flow
    along the relative length s [Pa^2 s/mol]; the permeate then has `low` only at its outlet (counter and parallel flow).
    """
    import numpy as np

    end = high if end is None else end
    if flow == "mixed":
        return {"permeate": _mixed(feed, permeance, area, end, low), "closed_pressure": low}
    a, retentate, profile = area / _CELLS, list(feed), []
    ups = high + (end - high) * (np.arange(_CELLS) + 0.5) / _CELLS
    for up in ups:  # cross flow: every cell keeps its own permeate
        v = _mixed(retentate, permeance, a, float(up), low) if sum(retentate) > 1e-9 * sum(feed) else list(retentate)
        retentate = [r - p for r, p in zip(retentate, v)]
        profile.append(retentate)
    if flow == "cross" or sum(retentate) <= 1e-6 * sum(feed):
        return {"permeate": [f - r for f, r in zip(feed, retentate)], "closed_pressure": low}
    # Linear balances of each component for given total flows and pressures, repeated until these settle.
    f, q = np.array(feed), np.array(permeance)
    l = np.array(profile)  # noqa: E741 — retentate leaving cell k
    keep = np.eye(_CELLS, k=-1)  # picks the retentate entering cell k
    lows = np.full(_CELLS, low)
    counter = flow == "counter"
    for _ in range(500):
        L = l.sum(axis=1)
        enter = np.concatenate(([f.sum()], L[:-1]))
        V = np.maximum(enter - L[-1] if counter else f.sum() - L, 1e-300)  # permeate leaving cell k
        if bore:
            before = V[::-1] if counter else V  # from the closed end to the outlet
            mean = before - np.diff(np.concatenate(([0.0], before))) / 2
            after = np.cumsum(mean[::-1])[::-1] - mean / 2
            squares = low**2 + bore * after / _CELLS
            wanted = np.sqrt(squares[::-1] if counter else squares)
            lows = 0.5 * (lows + wanted)
        new = np.empty_like(l)
        for i in range(len(f)):
            up, down = q[i] * a * ups / L, q[i] * a * lows / V
            rhs = np.zeros(_CELLS)
            if counter:  # l_{k−1} − l_k = up_k l_k − down_k (l_{k−1} − l_N), with l_0 = f
                m = np.diag(1 + up) - (1 + down)[:, None] * keep
                m[:, -1] += down
                rhs[0] = (1 + down[0]) * f[i]
            else:  # l_{k−1} − l_k = up_k l_k − down_k (f − l_k)
                m = np.diag(1 + up + down) - keep
                rhs += down * f[i]
                rhs[0] += f[i]
            new[:, i] = np.linalg.solve(m, rhs)
        change = float(np.abs(new - l).max() / f.sum())
        l = 0.5 * (l + np.maximum(new, 0.0))  # noqa: E741
        if change < 1e-10 and (not bore or float(np.abs(wanted / lows - 1).max()) < 1e-9):
            closed = lows[-1 if counter else 0] if bore else low
            return {"permeate": [float(v) for v in f - l[-1]], "closed_pressure": float(closed)}
    raise DiagramError("membrane_not_converged")


def _membrane(stream: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    from scipy.optimize import brentq

    name = request["stream"]
    if stream["vapor_fraction"]["value"] < 1 - 1e-6:
        raise DiagramError("separation_gas", stream=name)
    ids = [c for c, x in stream["mole_fractions"].items() if x > 0]
    total = sum(stream["mole_fractions"][c] for c in ids)
    feed = [stream["molar_flow"]["value"] * stream["mole_fractions"][c] / total for c in ids]
    given = request.get("permeances") or {}
    permeance = [_number(given, c) for c in ids]
    high = stream["pressure"]["value"]
    low = _number(request, "permeate_pressure")
    if low >= high:
        raise DiagramError("membrane_pressure", stream=name)
    flow = request.get("flow", "counter")
    if flow not in ("mixed", "cross", "counter"):
        raise DiagramError("invalid_option", target="membrane", option="flow")
    if (request.get("area") is None) == (request.get("stage_cut") is None):
        raise DiagramError("invalid_option", target="membrane", option="area / stage_cut")

    if request.get("area") is not None:
        area = _number(request, "area")
        permeate = _module(feed, permeance, area, high, low, flow)
    else:
        cut = _number(request, "stage_cut")
        if cut > 0.99:
            raise DiagramError("out_of_range", target="stage_cut", spec="stage_cut", min=0, max=0.99)

        def excess(log_area: float) -> float:
            return sum(_module(feed, permeance, math.exp(log_area), high, low, flow)) / sum(feed) - cut

        # Bounds of the flux: only the fastest component at full pressure, and far more than the slowest needs.
        least = math.log(cut * sum(feed) / (max(permeance) * high))
        step = least + 1.0
        while excess(step) < 0:
            step += 1.0
            if step > least + 60:
                raise DiagramError("membrane_not_converged")
        area = math.exp(brentq(excess, step - 1.0 if step > least + 1 else least - 1, step, xtol=1e-9))
        permeate = _module(feed, permeance, area, high, low, flow)
    retentate = [max(f - p, 0.0) for f, p in zip(feed, permeate)]
    P, L, F = sum(permeate), sum(retentate), sum(feed)
    issues = [_issue(Severity.WARNING, "membrane_all_permeates", stream=name)] if L < 1e-6 * F else []

    def share(flows: list[float], sum_: float) -> list[float | None]:
        return [f / sum_ for f in flows] if sum_ > 1e-12 * F else [None] * len(flows)

    return {"ok": True, "issues": issues, "species": ids,
            "fractions": {"feed": share(feed, F), "permeate": share(permeate, P),
                          "retentate": [None] * len(ids) if issues else share(retentate, L),
                          "recovery": [p / f for p, f in zip(permeate, feed)]},
            "values": {"area": _q(area, "m2"), "stage_cut": _q(P / F, "1"), "pressure_ratio": _q(high / low, "1"),
                       "permeate_flow": _q(P, "mol/s"), "retentate_flow": _q(L, "mol/s")}}


# --- Adsorber --------------------------------------------------------------------------------------

def breakthrough_curve(units: float, r: float, end: float) -> tuple[Any, Any]:
    """(τ, X at the bed outlet) from 0 to `end` for N transfer units and a separation factor
    R = p_half / (p_half + p_0): W* = X / (R + (1 − R) X)."""
    import numpy as np

    n = int(min(max(200, 4 * units), 1000))
    m = int(min(max(200, 4 * end), 1500))
    dx, dt = units / n, end / m
    X, W = np.zeros((n + 1, m + 1)), np.zeros((n + 1, m + 1))
    X[0] = 1.0  # inlet: constant concentration, loading in closed form
    W[0] = 1 - np.exp(-np.linspace(0, end, m + 1))
    X[:, 0] = _clean_bed(np.linspace(0, units, n + 1), r)

    def star(x: Any) -> Any:
        return x / (r + (1 - r) * x)

    a, b = 0.5 * dx, 0.5 * dt
    for d in range(2, n + m + 1):  # cells of one antidiagonal do not depend on each other
        i = np.arange(max(1, d - m), min(n, d - 1) + 1)
        j = d - i
        x0 = X[i - 1, j]
        left = x0 - a * (star(x0) - W[i - 1, j])
        below = W[i, j - 1] + b * (star(X[i, j - 1]) - W[i, j - 1])
        # x + a (W*(x) − w) = left and w = (below + b W*(x)) / (1 + b): a quadratic in x
        s = a / (1 + b)
        rhs = left + s * below
        B = r + s - (1 - r) * rhs
        x = np.where(r < 1, (-B + np.sqrt(B * B + 4 * max(1 - r, 1e-300) * r * np.maximum(rhs, 0))) / (2 * max(1 - r, 1e-300)),
                     rhs / (1 + s)) if r < 1 - 1e-9 else rhs / (1 + s)
        x = np.clip(x, 0.0, 1.0)
        X[i, j] = x
        W[i, j] = (below + b * star(x)) / (1 + b)
    return np.linspace(0, end, m + 1), X[n]


def _clean_bed(xi: Any, r: float) -> Any:
    """Gas profile over the still empty bed: dX/dξ = −X/(R + (1 − R)X), so R ln X + (1 − R)(X − 1) = −ξ."""
    import numpy as np
    from scipy.special import lambertw

    if r > 1 - 1e-9:
        return np.exp(-xi)
    g = (1 - r) / r
    # X e^{g X} = e^{g − ξ/R}; the asymptote replaces W(e^y) where e^y would overflow.
    y = g - xi / r + math.log(g)
    big = y > 500
    w = np.where(big, y - np.log(np.maximum(y, 1.0)), 0.0)
    w[~big] = lambertw(np.exp(y[~big])).real
    for _ in range(3):  # Newton on w + ln w = y
        w = np.where(big, w * (1 + y - np.log(np.maximum(w, 1e-300))) / (1 + w), w)
    return w / g


def _adsorber(stream: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    import numpy as np

    name, component = request["stream"], request.get("component")
    if stream["vapor_fraction"]["value"] < 1 - 1e-6:
        raise DiagramError("separation_gas", stream=name)
    x = stream["mole_fractions"].get(component, 0.0)
    if not x > 0:
        raise DiagramError("adsorber_component", stream=name)
    capacity, half = _number(request, "capacity"), _number(request, "half_pressure")
    rate, length, diameter = _number(request, "rate"), _number(request, "length"), _number(request, "diameter")
    density = _setting(request, "bulk_density", 650.0, 5000.0)
    porosity = _setting(request, "porosity", 0.4, 0.95)
    limit = _setting(request, "breakthrough", 0.05, 0.95)
    T, P = stream["temperature"]["value"], stream["pressure"]["value"]
    partial = x * P
    loading = capacity * partial / (partial + half)
    flow = stream["molar_flow"]["value"]
    area = math.pi / 4 * diameter**2
    mass = density * area * length
    volumetric = stream["volumetric_flow"]["value"] if "volumetric_flow" in stream else flow * _R * T / P
    velocity = volumetric / area
    stoichiometric = mass * loading / (flow * x)  # time to saturate the whole bed
    hold_up = porosity * length / velocity
    units = rate * stoichiometric
    shown = min(units, _MAX_UNITS)
    r = half / (half + partial)
    # Long enough for the tail: the front of a linear isotherm widens with √N.
    end = shown * (1 + 5 / math.sqrt(shown)) + 5
    tau, out = breakthrough_curve(shown, r, end)
    times = tau / shown * stoichiometric + hold_up
    above = np.nonzero(out >= limit)[0]
    k = int(above[0])
    if k == 0:
        t_break = hold_up
    else:
        t_break = float(times[k - 1] + (times[k] - times[k - 1]) * (limit - out[k - 1]) / (out[k] - out[k - 1]))
    # Loading at breakthrough from what has not left the bed.
    grid = np.append(times[:k], t_break)
    leaving = np.append(out[:k], limit)
    escaped = float(np.sum(np.diff(grid) * (leaving[1:] + leaving[:-1]) / 2)) if k else 0.0
    used = min(max((t_break - hold_up - escaped) / stoichiometric, 0.0), 1.0)
    issues = []
    if used < 0.3:
        issues.append(_issue(Severity.WARNING, "adsorber_short", stream=name, used=round(100 * used)))
    if x > 0.1:
        issues.append(_issue(Severity.WARNING, "adsorber_concentrated", stream=name, share=round(100 * x)))
    # Points evenly spread in time and in concentration, so that a sharp front keeps its shape.
    pick = np.unique(np.concatenate((np.linspace(0, len(times) - 1, _CURVE // 2).round(),
                                     np.searchsorted(np.maximum.accumulate(out), np.linspace(0, out[-1], _CURVE // 2)))).astype(int))
    return {"ok": True, "issues": issues, "columns": {
        "time": {"unit": "s", "values": [0.0] + times[pick].tolist()},
        "outlet": {"unit": "1", "values": [0.0] + out[pick].tolist()}},
        "values": {"breakthrough_time": _q(t_break, "s"), "stoichiometric_time": _q(stoichiometric + hold_up, "s"),
                   "used_fraction": _q(used, "1"), "unused_length": _q((1 - used) * length, "m"),
                   "adsorbent_mass": _q(mass, "kg"), "loading": _q(loading, "mol/kg"),
                   "adsorbed": _q(used * mass * loading, "mol"), "velocity": _q(velocity, "m/s"),
                   "transfer_units": _q(units, "1")}}


def separation(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Result with `ok`, `type`, `values`, `columns` and `issues`; never raises for bad input."""
    kind, name = request.get("type"), request.get("stream")
    try:
        if kind not in ("membrane", "adsorber"):
            raise DiagramError("invalid_option", target="separation", option="type")
        results = doc.get("results") or {}
        stream = (results.get("streams") or {}).get(name)
        if not results.get("converged") or not stream or not stream.get("mole_fractions") \
                or not (stream.get("molar_flow") or {}).get("value"):
            raise DiagramError("safety_need_results", stream=name)
        return {"type": kind, **(_membrane if kind == "membrane" else _adsorber)(stream, request)}
    except DiagramError as exc:
        return {"ok": False, "type": kind, "values": {}, "issues": [_issue(Severity.ERROR, exc.code, **exc.params)]}
