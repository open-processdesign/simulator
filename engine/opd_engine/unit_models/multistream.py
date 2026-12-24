"""Exchanger with up to three hot and three cold streams, such as a cold box (T419, T420).

Every stream keeps its own pressure drop and passes the exchanger from end to end. All outlet temperatures
but one are given; the energy balance gives the last. With a target UA or a target approach a second one is
left open and is found from the target.

The hot and the cold streams are added up to composite curves: at each temperature the heat that all streams
of a side exchange below it (Linnhoff's composite curves; Kays and London for the assumption that all streams
of a side have one temperature at each place). Between the curves UA = Σ ΔQ/ΔT_lm over the common heat
intervals, and the smallest distance is the approach. A stream's T–H curve has `_POINTS` equal parts and its
bubble and dew points, at a pressure that falls in proportion to the heat, so condensing and boiling mixtures
follow the property package. The model gives no geometry and no heat leak from outside.
"""

from __future__ import annotations

import math
from typing import Any

from ..calc.core import Problem, warning
from . import WARNINGS

_POINTS = 24
_STEP = 1e-7  # K between two points of equal temperature, so that heat stays a function of temperature


def sides(u) -> list[str]:
    from . import _SIDES

    return list(_SIDES)


def verify(u, ins, outs) -> list[tuple[str, dict[str, Any]]]:
    found: list[tuple[str, dict[str, Any]]] = []
    used = [s for s in sides(u) if s in ins or f"{s}_out" in outs]
    for s in used:
        if s not in ins or f"{s}_out" not in outs:
            found.append(("unconnected_port", {"port": f"{s}_out" if s in ins else s}))
    if not any(s.startswith("hot") for s in used) or not any(s.startswith("cold") for s in used):
        found.append(("multistream_sides", {}))
    open_ones = [s for s in used if f"outlet_temperature_{s}" not in u.specs]
    wanted = 2 if {"target_ua", "target_approach"} & set(u.specs) else 1
    if not found and len(open_ones) != wanted:
        found.append(("multistream_open", {"open": len(open_ones), "needed": wanted}))
    return found


def curve(th, feed, out) -> tuple[list[float], list[float]]:
    """(temperatures rising, heat from the cold end in W) of one stream between its inlet and outlet states."""
    cold, hot = (out, feed) if feed.H >= out.H else (feed, out)
    span = hot.H - cold.H
    if span <= 0:
        return [cold.T, cold.T + _STEP], [0.0, 0.0]
    shares = {k / _POINTS for k in range(_POINTS + 1)}
    for vf in (0.0, 1.0):  # the kinks, taken at the pressure of the cold end and then of their place
        share = None
        for _ in range(3):
            try:
                P = cold.P + (hot.P - cold.P) * (share or 0.0)
                share = (th.flash(feed.zs, P=P, VF=vf).H - cold.H) / span
            except Exception:  # noqa: BLE001 — no saturation at this pressure
                share = None
                break
            if not 0 < share < 1:
                break
        if share is not None and 0 < share < 1:
            shares.add(share)
    ordered = sorted(shares)
    temperatures = [cold.T]
    for k in ordered[1:-1]:
        temperatures.append(max(th.flash(feed.zs, P=cold.P + (hot.P - cold.P) * k, H=cold.H + span * k).T, temperatures[-1] + _STEP))
    temperatures.append(max(hot.T, temperatures[-1] + _STEP))
    return temperatures, [feed.F * span * k for k in ordered]


def composite(curves: list[tuple[list[float], list[float]]]):
    import numpy as np

    nodes = np.unique(np.concatenate([c[0] for c in curves]))
    return nodes, sum(np.interp(nodes, T, Q) for T, Q in curves)


def match(hot: list, cold: list) -> dict[str, Any]:
    """UA and approach between the composite curves of equal duty, both from the cold end."""
    import numpy as np

    (T_hot, Q_hot), (T_cold, Q_cold) = composite(hot), composite(cold)
    total = float(Q_hot[-1])
    Q_cold = Q_cold * (total / float(Q_cold[-1]))
    heat = np.unique(np.concatenate([Q_hot, Q_cold]))
    keep = np.concatenate([[True], np.diff(heat) > 1e-12 * total])
    heat = heat[keep]
    # two temperatures at one heat (a gap between streams): the closer of the two for each side
    th_low, tc_high = np.interp(heat, Q_hot, T_hot), np.interp(heat, Q_cold, T_cold)
    gaps = th_low - tc_high
    k = int(np.argmin(gaps))
    ua = math.inf
    if gaps[k] > 0:
        a, b = gaps[:-1], gaps[1:]
        with np.errstate(divide="ignore", invalid="ignore"):
            mean = np.where(np.abs(a - b) < 1e-9 * np.maximum(a, b), (a + b) / 2, (a - b) / np.log(a / b))
        ua = float(np.sum(np.diff(heat) / mean))
    return {"ua": ua, "approach": float(gaps[k]), "pinch_hot": float(th_low[k]), "pinch_cold": float(tc_high[k]), "duty": total,
            "cold_end": float(gaps[0]), "warm_end": float(gaps[-1]), "heat": heat, "hot": th_low, "cold": tc_high}


def multistream_exchanger(u, v: dict[str, Any], inlets, outs, th, fs):
    from scipy.optimize import brentq

    from ..adapters.reference import _q, _scaled, _ZERO_FLOW

    used = [s for s in sides(u) if s in inlets]
    feeds = {s: inlets[s] for s in used}
    if any(f.F <= _ZERO_FLOW for f in feeds.values()):
        raise Problem("multistream_no_flow")
    pressures = {}
    for s in used:
        pressures[s] = feeds[s].P - (v[f"pressure_drop_{s}"] or 0.0)
        if pressures[s] <= 0:
            raise Problem("out_of_range", spec=f"pressure_drop_{s}", min=0, max=feeds[s].P)
    known = {}
    for s in used:
        T = v[f"outlet_temperature_{s}"]
        if T is None:
            continue
        if (T >= feeds[s].T) == s.startswith("hot") and T != feeds[s].T:
            raise Problem("multistream_direction", port=s)
        known[s] = _scaled(th.flash(feeds[s].zs, P=pressures[s], T=T), feeds[s].F)
    open_ones = [s for s in used if s not in known]
    fixed = {s: curve(th, feeds[s], out) for s, out in known.items()}

    def heat_of(states):
        return sum(feeds[s].F * (feeds[s].H - out.H) for s, out in states.items())

    def close(states):
        """The outlet of the last open stream from the balance."""
        last = open_ones[-1]
        H = feeds[last].H + heat_of(states) / feeds[last].F
        if (H <= feeds[last].H) == last.startswith("cold"):
            raise Problem("multistream_balance", port=last)
        return _scaled(th.flash(feeds[last].zs, P=pressures[last], H=H), feeds[last].F)

    def solved(states):
        states = {**states, open_ones[-1]: close(states)}
        curves = {**fixed, **{s: curve(th, feeds[s], states[s]) for s in open_ones}}
        return states, match([curves[s] for s in used if s.startswith("hot")], [curves[s] for s in used if s.startswith("cold")])

    if len(open_ones) == 1:
        states, found = solved(known)
    else:
        free = open_ones[0]
        others = [feeds[s].T for s in used if s.startswith("cold") == free.startswith("hot")]
        limit = min(others) if free.startswith("hot") else max(others)
        name = "target_approach" if v["target_ua"] is None else "target_ua"

        def trial(share: float):
            T = feeds[free].T + share * (limit - feeds[free].T)
            return solved({**known, free: _scaled(th.flash(feeds[free].zs, P=pressures[free], T=T), feeds[free].F)})

        def error(share: float) -> float:  # rises with the heat exchanged
            try:
                found = trial(share)[1]
            except Problem:
                return 1.0
            except Exception:  # noqa: BLE001 — no state at this enthalpy: too much heat was asked for
                return 1.0
            if name == "target_approach":
                return max(min((v[name] - found["approach"]) / v[name], 1.0), -1.0)
            return 1.0 if found["approach"] <= 0 else (found["ua"] - v[name]) / (found["ua"] + v[name])

        if error(1e-4) >= 0:
            raise Problem("multistream_target")
        shares = [1e-4 + (1 - 2e-4) * k / 12 for k in range(13)]
        high = next((x for x in shares[1:] if error(x) > 0), None)
        if high is None:
            raise Problem("multistream_target")
        share = brentq(error, 1e-4, high, xtol=1e-9, rtol=1e-12)
        states, found = trial(share)
        if abs(error(share)) > 1e-4:
            raise Problem("multistream_target")
    if found["approach"] <= 0:
        raise Problem("multistream_cross", hot=round(found["pinch_hot"], 1), cold=round(found["pinch_cold"], 1))
    results = {"exchanged_heat": _q(found["duty"], "W"), "ua": _q(found["ua"], "W/K"), "minimum_approach": _q(found["approach"], "K"),
               "mean_temperature_difference": _q(found["duty"] / found["ua"], "K"), "pinch_temperature_hot": _q(found["pinch_hot"], "K"),
               "pinch_temperature_cold": _q(found["pinch_cold"], "K"), "approach_cold_end": _q(found["cold_end"], "K"), "approach_warm_end": _q(found["warm_end"], "K"),
               **{f"outlet_temperature_{s}": _q(states[s].T, "K") for s in open_ones}}
    if found["approach"] < 1.0:
        results[WARNINGS] = [warning("multistream_approach", u.id, approach=round(found["approach"], 2))]
    return {f"{s}_out": states[s] for s in used}, results
