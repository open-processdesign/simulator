"""Tools for the batch rectifier of `batch_column`: a run with steps and cuts (T396-T402) and the best cycle (T403).

`batch_rectifier`: charge, column, liquid held, list of steps. Answers with the amounts, mass and composition of every receiver, the times of the steps,
heats, and the profiles over time. `energy_error` compares the heat put in with the heat removed, the enthalpy of the distillate and the change of enthalpy
of the liquid in the column.

`batch_cycle`: one product. The column starts at total reflux until the drum changes by less than 0.1 % of itself in the time that the still boils one drum volume (but at least
`total_reflux_time` if that is given), then draws product at a constant reflux ratio until the average purity of the product falls to
`product_purity`. The reflux ratio that gives the largest product per time, t_batch + `turnaround`, is found by a scan of 7 ratios and a bounded search between the
neighbours of the best; the recovery must be at least `lowest_recovery` and the batch no longer than `longest_batch`.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from .batch_column import G, Column, read_steps
from .boiling import Boiling
from .core import Problem, answer, choice, known, note, number, optional, q

_COLUMN = ("charge", "pressure", "stages", "drum_holdup", "stage_liquid", "stage_holdup", "tray_area", "weir_length", "weir_height", "packing_area", "packed_height", "column_area")


def _document(doc: dict[str, Any]) -> Any:
    from ..adapters.reference import _Thermo
    from ..models import load

    if not doc.get("components"):
        raise Problem("batch_charge")
    draft = {"format": "opd-flowsheet", "version": "0.1", "name": "batch", "components": doc["components"], "thermo": doc.get("thermo", {"package": "PR"}), "units": [], "streams": []}
    fs = load(draft)
    if fs.thermo.package == "IAPWS97":
        raise Problem("unsupported_thermo", package="IAPWS97", engine="reference")
    return _Thermo(fs)


def build(doc: dict[str, Any], request: dict[str, Any], receivers: int) -> tuple[Column, Any, list[str]]:
    """(column, thermodynamics, ids of the charged components)."""
    th = _document(doc)
    given = request.get("charge")
    if not isinstance(given, dict) or set(given) - set(th.ids) or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v < math.inf for v in given.values()):
        raise Problem("batch_charge")
    active = [i for i, cid in enumerate(th.ids) if given.get(cid)]
    if len(active) < 2:
        raise Problem("batch_mixture")
    charge = np.array([float(given[th.ids[i]]) for i in active])
    stages = int(number(request, "stages", low=1, high=60, closed=True, whole=True))
    drum = number(request, "drum_holdup")
    boiling = Boiling(th, number(request, "pressure"), active)
    z = charge / charge.sum()
    kind = choice(request, "stage_liquid", ("constant", "weir", "packing"), "constant")
    if kind == "constant":
        holdup: dict[str, Any] = {"kind": kind, "moles": number(request, "stage_holdup")}
    else:
        T = boiling(z[None, :])[0][0]
        phase = th.flasher.liquid.to(T=float(T), P=boiling.P, zs=boiling._full(z))
        holdup = {"kind": kind, "molar_volume": float(phase.V())}
        if kind == "weir":
            holdup |= {"area": number(request, "tray_area"), "weir_length": number(request, "weir_length"), "weir_height": number(request, "weir_height", closed=True)}
        else:
            density = float(sum(v * th.constants.MWs[i] for i, v in zip(active, z))) / 1000 / holdup["molar_volume"]
            holdup |= {"area": number(request, "column_area"), "volume": number(request, "column_area") * number(request, "packed_height"), "film": 12 * _viscosity(th, float(T), boiling._full(z)) * number(request, "packing_area") ** 2 / (density * G)}
    column = Column(boiling, charge, stages, holdup, drum, receivers)
    return column, th, [th.ids[i] for i in active]


def _viscosity(th: Any, T: float, zs: list[float]) -> float:
    """Of the liquid charge (Pa s): mole average of ln viscosity."""
    logs = [z * math.log(th.props.ViscosityLiquids[i].T_dependent_property(T)) for i, z in enumerate(zs) if z > 0]
    return math.exp(math.fsum(logs))


def content(column: Column, state: np.ndarray) -> float:
    """Enthalpy of the liquid in drum, stages and still, each at its bubble point (J)."""
    n = np.maximum(state[:(column.N + 2) * column.nc].reshape(column.N + 2, column.nc), 0.0)
    M = n.sum(axis=1)
    here = M > 0
    return float((M[here] * column.boil(n[here] / M[here, None])[2]).sum())


def batch_rectifier(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    known(request, (*_COLUMN, "steps"))
    ids = [c["id"] for c in doc.get("components") or []]
    given = request.get("charge") if isinstance(request.get("charge"), dict) else {}
    active = [cid for cid in ids if given.get(cid)]
    steps = read_steps(request.get("steps"), active)
    count = max(s["receiver"] for s in steps)
    column, th, active = build(doc, request, count)
    run = column.simulate(steps)
    nc, N = column.nc, column.N
    states = [s[:column.rows * nc].reshape(column.rows, nc) for s in run["states"]]
    masses = np.array([th.constants.MWs[i] for i in column.boil.active]) / 1000

    began = [0.0, *(t for t, _ in run["ends"])]
    rows, series = [], {k: [] for k in ("time", "bottom_temperature", "top_temperature", "reflux", "boilup", "amount_in_still")}
    drums = {cid: [] for cid in active}
    stills = {cid: [] for cid in active}
    owners = run["owner"]
    for t, s, k in zip(run["times"], run["states"], owners):
        f = column.flows(s, steps[k], t - began[k])
        ratio = f["split"] / (1 - f["split"]) if f["split"] < 0.999 else None
        for key, v in (("time", t), ("bottom_temperature", f["T"][-1]), ("top_temperature", f["T"][1]), ("reflux", ratio), ("boilup", f["V"][-1]), ("amount_in_still", f["M"][N + 1])):
            series[key].append(None if v is None else float(v))
        for i, cid in enumerate(active):
            drums[cid].append(float(f["x"][0][i]))
            stills[cid].append(float(f["x"][N + 1][i]))
    last = {k: j for j, k in enumerate(owners)}
    for k, step in enumerate(steps):
        j = last.get(k)
        if j is None:
            rows.append([step["name"], began[k], 0.0, None, None, None, None])
            continue
        previous = max((v for i, v in last.items() if i < k), default=0)
        drawn = float(states[j][N + 1 + step["receiver"]].sum() - states[previous][N + 1 + step["receiver"]].sum())
        rows.append([step["name"], began[k], began[k + 1] - began[k], drawn if abs(drawn) > 1e-9 else 0.0, series["reflux"][j], series["top_temperature"][j], series["bottom_temperature"][j]])
    end = states[-1]
    places = [*((f"receiver_{r}", end[N + 1 + r]) for r in range(1, count + 1)), ("still", end[N + 1]), ("stages_and_drum", end[:N + 1].sum(axis=0))]
    cuts = [[name, float(n.sum()), float(n @ masses), *(float(v / n.sum()) if n.sum() > 0 else None for v in n)] for name, n in places]
    heat_in, heat_out, carried = (float(v) for v in run["states"][-1][-4:-1])
    change = carried + content(column, run["states"][-1]) - content(column, run["states"][0])
    charge = float(column.start.sum())
    product = end[N + 2]
    values = {"batch_time": q(run["times"][-1], "s"), "product_amount": q(product.sum(), "mol"), "product_mass": q(product @ masses, "kg"), "still_left": q(end[N + 1].sum(), "mol"),
              "column_left": q(end[:N + 1].sum(), "mol"), "heat_in": q(heat_in, "J"), "heat_out": q(heat_out, "J"),
              "material_error": q(np.abs(end.sum(axis=0) - column.start).max() / charge, "1"), "energy_error": q((heat_in - heat_out - change) / heat_in, "1")}
    if product.sum() > 0:
        values["product_purity"] = q(product.max() / product.sum(), "1")
        values["product_recovery"] = q(product.max() / column.start[int(product.argmax())], "1")
    issues = [*th.issues]
    if column.boil.error[0]:
        issues.append(note("batch_fitted", k=float(f"{100 * column.boil.error[0]:.2g}"), t=float(f"{column.boil.error[1]:.2g}")))
    elif len(active) > 2 and column.boil.fit is None:
        issues.append(note("batch_rigorous"))
    names = {c["id"]: c.get("name") or c["id"] for c in doc["components"]}
    units = {"time": "s", "bottom_temperature": "K", "top_temperature": "K", "reflux": "1", "boilup": "mol/s", "amount_in_still": "mol"}
    columns = {k: {"unit": units[k], "values": v} for k, v in series.items()}
    columns |= {f"drum_{cid}": {"unit": "1", "values": v, "label": names[cid]} for cid, v in drums.items()} | {f"still_{cid}": {"unit": "1", "values": v, "label": names[cid]} for cid, v in stills.items()}
    n = end[:N + 2]
    f = column.flows(run["states"][-1], steps[-1], 0.0)
    profile = [[k if 0 < k <= N else None, *([f["T"][k], n[k].sum()]), *(float(v) for v in f["x"][k])] for k in range(N + 2)]
    return answer(values, issues, columns=columns, tables={
        "steps_done": {"columns": [{"key": "name", "unit": "name"}, {"key": "start", "unit": "s"}, {"key": "duration", "unit": "s"}, {"key": "drawn", "unit": "mol"}, {"key": "reflux", "unit": "1"}, {"key": "top_temperature", "unit": "K"}, {"key": "bottom_temperature", "unit": "K"}], "rows": rows},
        "cuts": {"columns": [{"key": "place", "unit": "text"}, {"key": "amount", "unit": "mol"}, {"key": "mass", "unit": "kg"}, *({"key": cid, "unit": "1", "label": names[cid]} for cid in active)], "rows": cuts},
        "profile": {"columns": [{"key": "stage", "unit": "1"}, {"key": "temperature", "unit": "K"}, {"key": "amount", "unit": "mol"}, *({"key": cid, "unit": "1", "label": names[cid]} for cid in active)], "rows": profile}})


def batch_cycle(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    from scipy.optimize import minimize_scalar

    known(request, (*_COLUMN, "duty", "component", "product_purity", "lowest_recovery", "longest_batch", "turnaround", "total_reflux_time", "lowest_ratio", "highest_ratio"))
    column, th, active = build(doc, request, 1)
    key = choice(request, "component", active, active[0])
    i, purity = active.index(key), number(request, "product_purity", high=0.9999)
    duty, idle = number(request, "duty"), number(request, "turnaround", 0.0, closed=True)
    least, longest = number(request, "lowest_recovery", 0.0, high=1.0, closed=True), optional(request, "longest_batch")
    low, high = number(request, "lowest_ratio", 0.5), number(request, "highest_ratio", 20.0)
    if low >= high:
        raise Problem("out_of_range", spec="highest_ratio", min=low, max=None)
    mass = th.constants.MWs[column.boil.active[i]] / 1000
    warm = optional(request, "total_reflux_time")
    start = _settled(column, duty, warm)
    if start[1][:column.nc][i] / start[1][:column.nc].sum() <= purity:
        raise Problem("batch_cycle_purity", reached=float(f"{start[1][:column.nc][i] / start[1][:column.nc].sum():.4g}"))
    done: dict[float, dict[str, float] | None] = {}

    def batch(ratio: float) -> dict[str, float] | None:
        ratio = float(ratio)
        if ratio not in done:
            step = read_steps([{"reflux": "ratio", "ratio": ratio, "duty": duty, "until": "receiver_fraction", "component": key, "value": purity}], active)
            try:
                run = column.simulate(step, points=2, rtol=1e-6, state=start[1], now=start[0])
            except Problem as exc:
                if exc.code not in ("batch_step_dry", "batch_step_end"):
                    raise
                done[ratio] = None
                return None
            n = run["states"][-1][(column.N + 2) * column.nc:(column.N + 3) * column.nc]
            t = run["times"][-1]
            done[ratio] = {"time": t, "amount": float(n.sum()), "purity": float(n[i] / n.sum()) if n.sum() > 0 else 0.0, "recovery": float(n[i] / column.start[i]), "rate": float(n.sum() / (t + idle))}
        return done[ratio]

    def merit(ratio: float) -> float:
        """-rate, with the distance to a broken limit in its place."""
        r = batch(ratio)
        if r is None or r["amount"] <= 0:
            return 10.0
        over = max(least - r["recovery"], 0.0) + (max(r["time"] / longest - 1, 0.0) if longest else 0.0)
        return over if over > 1e-9 else -r["rate"]

    scan = [low * (high / low) ** (k / 6) for k in range(7)]
    best = min(scan, key=merit)
    k = scan.index(best)
    minimize_scalar(merit, bounds=(scan[max(k - 1, 0)], scan[min(k + 1, 6)]), method="bounded", options={"xatol": 2e-3 * best, "maxiter": 10})
    ratio = min((*done,), key=merit)
    if merit(ratio) >= 0:
        raise Problem("batch_cycle_limits")
    r = done[ratio]
    rows = [[v, d["time"], d["amount"], d["recovery"], d["rate"], "yes" if merit(v) < 0 else "no"] for v, d in sorted(done.items()) if d and d["amount"] > 0]
    values = {"best_ratio": q(ratio, "1"), "batch_time": q(r["time"], "s"), "cycle_time": q(r["time"] + idle, "s"), "start_up_time": q(start[0], "s"), "product_amount": q(r["amount"], "mol"), "product_of_component": q(r["amount"] * r["purity"] * mass, "kg"),
              "average_purity": q(r["purity"], "1"), "product_recovery": q(r["recovery"], "1"), "product_rate": q(r["rate"], "mol/s"), "batches_per_year": q(8000 * 3600 / (r["time"] + idle), "1")}
    issues = [*th.issues]
    if ratio <= low * 1.01 or ratio >= high * 0.99:
        issues.append(note("batch_cycle_edge"))
    return answer(values, issues, columns={"ratio": {"unit": "1", "values": [r[0] for r in rows]}, "product_rate": {"unit": "mol/s", "values": [r[4] for r in rows]}, "product_recovery": {"unit": "1", "values": [r[3] for r in rows]}},
                  tables={"runs": {"columns": [{"key": "ratio", "unit": "1"}, {"key": "batch_time", "unit": "s"}, {"key": "product_amount", "unit": "mol"}, {"key": "product_recovery", "unit": "1"}, {"key": "product_rate", "unit": "mol/s"}, {"key": "allowed", "unit": "text"}], "rows": rows}})


def _settled(column: Column, duty: float, given: float | None) -> tuple[float, np.ndarray]:
    """(time, state) at the end of the total reflux at the start."""
    step = {"reflux": "total", "duty": duty, "until": "time", "receiver": 1, "name": "start"}
    if given:
        run = column.simulate([{**step, "value": given}], points=1)
        return run["times"][-1], run["states"][-1]
    state = column.initial(duty)
    slice_ = max(column.drum / abs(column.flows(state, step, 0.0)["V"][0]), 1.0)
    now, old = 0.0, None
    for _ in range(400):
        run = column.simulate([{**step, "value": slice_}], points=1, state=state, now=now)
        now, state = run["times"][-1], run["states"][-1]
        x = state[:column.nc] / state[:column.nc].sum()
        if old is not None and np.abs(x - old).max() < 1e-3:
            return now, state
        old = x
    raise Problem("batch_not_converged")
