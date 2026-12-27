"""Columns of equilibrium stages with any combination of condenser and reboiler (T382, T383, T386, T388, T394).

stage_column
    Stages from the top (1) to the bottom (N) by simultaneous correction (`stage_column.py`). Without condenser and reboiler it is
    an adiabatic absorber or stripper, with a reboiler a reboiled absorber or stripper, with a condenser a refluxed
    stripper or rectifier, with both a distillation column. Every exchanger asks for one specification: reflux ratio
    (L₁ over distillate), mass of the reflux, boil-up ratio (vapour over bottoms), the rate of one product or the duty of the reboiler. Stages work at the balance
    of heat, or at given temperatures (linear from top to bottom). `murphree_efficiency` holds for the vapour of
    every stage but condenser and reboiler; such stages are real trays.
    The pressure rises downwards by `stage_pressure_drop`, or by the drop that the vapour and the liquid of every stage
    have on a sieve tray (`hydraulics.py`: Sinnott, ch. 11) or in a packing (Stichlmair, Bravo and Fair) of the given
    diameter: separation and hydraulics are repeated until the pressures agree within 1 Pa (T388).
    A column can have several steady states with the same specifications. `steady_state` "cold" or "hot" searches for them
    (`column_states.py`, T1230), names them in a warning and shows the one with the lowest or highest mean temperature.
reactive_column
    The same column with the reactions of the kinetic reactors in the liquid of the stages from `first_reactive_stage` to
    `last_reactive_stage`, each with the holdup `stage_holdup`. For equilibrium give the reverse rate and a large holdup.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from ..calc.core import Problem, q, warning
from ..diagrams import DiagramError
from ..liquid_stability import two_liquids
from .. import solver_traces
from ..stage_column import _TOLERANCE, Specs, StageError, StageFeed, solve_stages
from . import WARNINGS

FEEDS = {"in": "feed_stage", "in2": "feed_stage_in2", "in3": "feed_stage_in3"}
PRODUCT_SPECS = ("reflux_ratio", "reflux_mass_rate", "top_rate", "bottom_rate", "boilup_ratio", "reboiler_duty")
_TRAY = {"tray_spacing": "tray_spacing", "weir_height": "weir_height", "hole_diameter": "tray_hole_diameter", "hole_area_fraction": "hole_area_fraction",
         "downcomer_area_fraction": "downcomer_area_fraction"}
_PACKING = {"hetp": "stage_packing_height", "specific_area": "packing_area", "voidage": "voidage", "c1": "packing_c1", "c2": "packing_c2", "c3": "packing_c3"}


def verify(u: Any, ins: dict[str, str], outs: dict[str, str]) -> list[tuple[str, dict[str, Any]]]:
    found: list[tuple[str, dict[str, Any]]] = []
    value = {name: s.value for name, s in u.specs.items()}
    last = int(value["number_of_stages"])
    for port, name in FEEDS.items():
        if port in ins and name not in value:
            found.append(("missing_spec", {"spec": name}))
        elif port in ins and value[name] > last:
            found.append(("out_of_range", {"spec": name, "min": 1, "max": last}))
    condenser, reboiler = u.options.get("condenser", "none") != "none", u.options.get("reboiler", "none") != "none"
    given = [n for n in PRODUCT_SPECS if n in value]
    wrong = {"top_rate", "bottom_rate"} <= set(given) or (not condenser and {"reflux_ratio", "reflux_mass_rate"} & set(given)) or (
        not reboiler and {"boilup_ratio", "reboiler_duty"} & set(given))
    if len(given) != condenser + reboiler or wrong:
        found.append(("stage_column_specs", {"needed": condenser + reboiler, "given": len(given)}))
    if last < 1 + condenser + reboiler:
        found.append(("out_of_range", {"spec": "number_of_stages", "min": 1 + condenser + reboiler, "max": 200}))
    if "bottom_temperature" in value and "temperature" not in value:
        found.append(("missing_spec", {"spec": "temperature"}))
    if "temperature" in value and "stage_heat_loss" in value:
        found.append(("conflicting_specs", {"specs": ["temperature", "stage_heat_loss"]}))
    if u.type == "rate_based_column":
        from .rate_columns import verify as internals

        return found + internals(u, ins, outs)
    needed = {"trays": ("column_diameter",), "packing": ("column_diameter", *(_PACKING[k] for k in ("specific_area", "voidage", "c1", "c2", "c3")))}
    found += [("missing_spec", {"spec": n}) for n in needed.get(u.options.get("pressure_profile", "given"), ()) if n not in value]
    if u.type == "reactive_column":
        from .beds import verify as kinetics

        first, end = (value.get(n) for n in ("first_reactive_stage", "last_reactive_stage"))
        if first is not None and end is not None and not first <= end <= last:
            found.append(("out_of_range", {"spec": "last_reactive_stage", "min": int(first), "max": last}))
        found += kinetics(u, ins, outs)
    return found


def _drops(fs: Any, th: Any, profile: Any, v: dict[str, Any], first: int, last: int) -> tuple[list[float], list[float], set[str]]:
    """Pressure drop (Pa) of every stage between condenser and reboiler, its share of flooding, and warnings."""
    from ..hydraulics import _TRAYS, _packing, _trays, phase_row

    rows = []
    for j in range(first, last):
        l, g = profile.l[j], profile.v[j]  # noqa: E741
        try:
            rows.append({"stage": j + 1.0, **phase_row(fs, th, float(profile.T[j]), float(profile.P[j]), [float(a) for a in l / l.sum()], [float(a) for a in g / g.sum()],
                                                      float(l.sum()), float(g.sum()))})
        except Exception as exc:  # noqa: BLE001 - any missing property stops the calculation
            raise Problem("hydraulics_properties", stage=j + 1) from exc
    trays = v["pressure_profile"] == "trays" or v.get("internals") == "trays"
    names = _TRAY if trays else _PACKING
    settings = {**({k: d[0] for k, d in _TRAYS.items()} if trays else {}), **{k: v[name] for k, name in names.items()}}
    try:
        _, columns, _, issues = (_trays if trays else _packing)(rows, {**settings, "tray_efficiency": 1.0, "flooding_target": 0.8}, v["column_diameter"])
    except DiagramError as exc:
        raise Problem(exc.code, **{k: x for k, x in exc.params.items() if k != "target"}) from exc
    flooding = columns["flooding"]["values"]
    if trays:
        return columns["pressure_drop"]["values"], flooding, issues
    drops = columns["pressure_gradient"]["values"]
    if None in drops:
        raise Problem("stage_column_flooded", stage=first + 1 + drops.index(None))
    return [d * v["stage_packing_height"] for d in drops], flooding, issues


def _solve(u: Any, v: dict[str, Any], inlets: dict[str, Any], th: Any, fs: Any, react: Any = None, nu: Any = None, solver: Any = solve_stages):
    from ..adapters.reference import _TRACE, _ZERO_FLOW, _PROFILE, _State

    N = int(v["number_of_stages"])
    feeds = [(int(v[name]), inlets[port]) for port, name in FEEDS.items() if port in inlets and inlets[port].F > _ZERO_FLOW]
    if not feeds:
        raise Problem("column_empty_feed")
    if len(th.ids) < 2:
        raise Problem("column_needs_two_components")
    condenser, reboiler = v["condenser"], v["reboiler"] != "none"
    first, last = int(condenser != "none"), N - int(reboiler)
    top = v["pressure"] if v["pressure"] is not None else min(f.P for _, f in feeds)
    pressures = [top + v["stage_pressure_drop"] * j for j in range(N)]
    temperatures = None
    if v["temperature"] is not None:
        end = v["bottom_temperature"] if v["bottom_temperature"] is not None else v["temperature"]
        temperatures = [float(t) for t in np.linspace(v["temperature"], end, N)]
    given = {n: v[n] for n in PRODUCT_SPECS if v[n] is not None}
    specs = Specs(N, condenser, reboiler, given, v.get("murphree_efficiency", 1.0), -(v["stage_heat_loss"] or 0.0), temperatures,
                  v.get("liquid_phases") == "two")
    sources = ["naphtali_sandholm"] + ([] if solver is solve_stages else ["krishnamurthy_taylor"])
    issues = []
    total = sum(f.F for _, f in feeds)
    for name in ("top_rate", "bottom_rate"):
        if th.in_loop and react is None and given.get(name, 0.0) >= 0.99 * total:  # a loop starts with small flows
            given[name] = 0.95 * total
            issues.append(warning("stage_column_limited", u.id, spec=name, feed=round(total, 4)))

    def entering(P: list[float]) -> list[StageFeed]:
        out = []
        for stage, f in feeds:
            state = th.flash_raw(f.zs, P=P[stage - 1], H=f.H)
            vapor, _ = th.split_phases(state)
            share = vapor.F if vapor is not None else 0.0
            if share == 1 and state.V() < sum(z * (Vc or 0.0) for z, Vc in zip(f.zs, th.constants.Vcs)):
                share = 0.0  # a cold liquid above its critical pressure is labelled a gas, but it is denser than at the critical point
            out.append(StageFeed(stage, f.F, list(f.zs), f.H, [f.F * share * y for y in vapor.zs] if share > 0 else [0.0] * len(th.ids), state.T,
                                 vapor.H if share > 0 else 0.0))
        return out

    wanted = v.get("steady_state") or "first"
    kept = th.__dict__.setdefault("column_starts", {})  # while a recycle iterates, a pass starts from the last one and stays in the state that the first pass chose
    begin = kept.get(u.id) if th.in_loop else None
    more = {"start": begin[0], "before": begin[1]} if begin and solver is solve_stages else {}
    if wanted != "first":
        more["states"] = wanted
    try:
        entered = entering(pressures)
        profile, X = solver(th, entered, pressures, specs, react=react, nu=nu, **more)
        found = profile.states
        kept[u.id] = X, entered
        flooding = None
        if v["pressure_profile"] != "given":
            for turn in range(20):
                drops, flooding, codes = _drops(fs, th, profile, v, first, last)
                new = [top] * N
                for j in range(1, N):
                    new[j] = new[j - 1] + (drops[j - 1 - first] if first <= j - 1 < last else 0.0)
                change = max(abs(a - b) for a, b in zip(new, pressures))
                if change < 1.0:
                    break
                pressures = new
                profile, X = solver(th, entering(pressures), pressures, specs, react=react, nu=nu, start=X)
            else:
                raise Problem("column_not_converged", iterations=20, reason="pressure profile")
            issues += [warning(code, u.id) for code in sorted(codes)]
    except StageError as exc:
        problem = Problem(exc.code, **exc.params)
        problem.trace = (solver_traces.stage_column, specs.log, _TOLERANCE, False, sources)
        raise problem from exc

    l, g = profile.l, profile.v  # noqa: E741
    liquid_top = condenser == "total"
    top_flows = profile.distillate if liquid_top else g[0]
    ends = {"top": (0, top_flows, profile.HL[0] if liquid_top else profile.HV[0], 0.0 if liquid_top else 1.0), "bottom": (N - 1, l[-1], profile.HL[-1], 0.0)}
    T_top = profile.T if liquid_top or profile.TV is None else profile.TV
    states = {port: _State(float((T_top if port == "top" else profile.T)[j]), pressures[j], float(f.sum()), [float(a) for a in f / f.sum()], float(H), VF) for port, (j, f, H, VF) in ends.items()}

    # duties from the balance of every stage, with the enthalpies of formation where there are reactions
    formation = np.array([h or 0.0 for h in th.constants.Hfgs]) if react else np.zeros(len(th.ids))
    HL, HV = l.sum(axis=1) * profile.HL + l @ formation, g.sum(axis=1) * profile.HV + g @ formation
    duty = HL + HV
    duty[1:] -= HL[:-1]
    duty[:-1] -= HV[1:]
    if liquid_top:
        duty[0] += profile.distillate.sum() * profile.HL[0] + profile.distillate @ formation
    for stage, f in feeds:
        duty[stage - 1] -= f.F * (f.H + formation @ np.asarray(f.zs))
    results = {"top_temperature": q(T_top[0], "K"), "bottom_temperature": q(profile.T[-1], "K"), "pressure": q(top, "Pa"),
               "column_pressure_drop": q(pressures[-1] - top, "Pa"), "iterations": q(profile.iterations, "1")}
    if condenser != "none":
        results |= {"condenser_duty": q(duty[0], "W"), "reflux_rate": q(l[0].sum(), "mol/s"), "reflux_ratio": q(l[0].sum() / top_flows.sum(), "1")}
    if reboiler:
        results |= {"reboiler_duty": q(duty[-1], "W"), "boilup_rate": q(g[-1].sum(), "mol/s"), "boilup_ratio": q(g[-1].sum() / l[-1].sum(), "1")}
    results["duty"] = q(duty[first:last].sum(), "W")
    if condenser != "none" and duty[0] > 1e-6 * abs(HV).max() or reboiler and duty[-1] < 0:
        issues.append(warning("stage_column_duty_sign", u.id))
    if profile.second is None:
        issues += two_liquids(u.id, th, profile.T, pressures, l)
    if len(found) > 1:
        issues.append(warning("column_steady_states", u.id, count=len(found), shown=1 if wanted == "cold" else len(found),
                              states="; ".join(f"{k}: {a:.2f} K, {b:.2f} K" for k, (a, b) in enumerate(found, start=1))))
    if flooding is not None:
        results["maximum_flooding"] = q(max(flooding), "1")
    x, y = (f / np.maximum(f.sum(axis=1, keepdims=True), 1e-300) for f in (l, g))
    if liquid_top:
        y[0] = x[0]
    series = {"temperature": ("K", profile.T), "pressure": ("Pa", pressures), "liquid_flow": ("mol/s", l.sum(axis=1)), "vapor_flow": ("mol/s", g.sum(axis=1)),
              **{f"{p}_{cid}": ("1", z[:, i]) for p, z in (("x", x), ("y", y)) for i, cid in enumerate(th.ids)}}
    if profile.TV is not None:
        series |= {"vapor_temperature": ("K", profile.TV), "interface_temperature": ("K", profile.TI)}
    results[_PROFILE] = {"axis": {"name": "stage", "unit": "1", "values": [float(j + 1) for j in range(N)]},
                         "series": {k: {"unit": unit, "values": [float(a) for a in values]} for k, (unit, values) in series.items()}}
    if profile.second is not None:
        results[_PROFILE]["series"]["second_liquid"] = {"unit": "1", "values": [float(a) for a in profile.second]}
    if issues:
        results[WARNINGS] = issues
    results[_TRACE] = (solver_traces.stage_column, specs.log, _TOLERANCE, True, sources)
    return states, results, profile


def stage_column(u, v, inlets, outs, th, fs):
    states, results, _ = _solve(u, v, inlets, th, fs)
    return states, results


def reactive_column(u, v, inlets, outs, th, fs):
    from ..adapters.kinetics import molar_volume, rates
    from .beds import _conversions, _Reactions

    rx = _Reactions(u, list(inlets.values()), th)
    holdup, density = v["stage_holdup"], v["catalyst_density"]
    if density is None and any(law.per_mass for law in rx.laws):
        raise Problem("missing_spec", spec="catalyst_density")
    first, last = int(v["first_reactive_stage"]) - 1, int(v["last_reactive_stage"])
    pressure = v["pressure"] if v["pressure"] is not None else min(f.P for f in inlets.values())

    def react(j: int, T: float, x: Any) -> list[float]:
        if not first <= j < last:
            return [0.0] * len(rx.laws)
        z = [float(a) for a in x]
        return [holdup * r for r in rates(rx.laws, T, pressure, z, molar_volume(th, "liquid", T, pressure, z), density or 1.0)]

    states, results, profile = _solve(u, v, inlets, th, fs, react, [law.stoichiometry for law in rx.laws])
    extents = profile.extents.sum(axis=0)
    leaving = [sum(s.F * s.zs[i] for s in states.values()) for i in range(len(th.ids))]
    if not all(math.isfinite(e) for e in extents):
        raise Problem("column_not_converged", iterations=profile.iterations, reason="reaction")
    return states, {**{f"extent_{k + 1}": q(e, "mol/s") for k, e in enumerate(extents)}, **_conversions(rx, leaving), **results}
