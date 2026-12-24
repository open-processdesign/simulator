"""Rate-based packed distillation column (T159J2).

`rate_column(doc, request)` recalculates a solved rigorous column with film equations in place of
ideal stages. Feed, pressure, condenser, reflux ratio and distillate rate stay as they are; the
packing and its two heights decide the separation. Request (SI):

    {"unit", "height_above"?, "height_below"?, "diameter"?, "segments"?, and the packing as in
     hydraulics.py: "specific_area", "voidage", "c1", "c2", "c3", "packing_size", "critical_tension",
     "flooding_target": 0.7}

A height that is not given is the one hydraulics.py finds from rates for the ideal stages of that section.

Model, after Krishnamurthy and Taylor (AIChE J. 31 (1985) 449) and Taylor and Krishna, *Multicomponent
Mass Transfer* (Wiley, 1993), chapters 8 and 14:
- each packed section is divided into segments, with the compositions at their ends as unknowns;
- in a segment the vapour loses V_in y_in − V_out y_out = G (ȳ − ȳ*) + ȳ (V_in − V_out), with y* in
  equilibrium with the bulk liquid at the same height and the mean of both ends for ȳ and ȳ*;
- G holds the matrix of overall coefficients, [K]⁻¹ = [k_V]⁻¹ + (c_V/c_L) [M] [k_L]⁻¹. [k] is the inverse
  of the Maxwell–Stefan matrix of the pairs (low flux), each pair with Onda's film
  coefficient for its own diffusion coefficient, and [M] is the slope of the equilibrium line;
- the number of segments of a section keeps each one below one transfer unit (20 to 80);
- the total flows come from energy balances from the top down to every height.

Simplifications: vapour and liquid have the same temperature at a height, the bubble point of the
liquid (no heat transfer resistance), the liquid films are ideal (no thermodynamic factor), and the
condenser and the reboiler are ideal stages. One feed and no side draws.
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Issue, Severity, Target
from .diagrams import DiagramError, _column, _issue, _number
from .hydraulics import _PACKING, _select_packing, _packing, _rate_heights, _settings, _stages, phase_row
from .mass_transfer import _ASSOCIATION, diffusion_volume, gas_diffusion, liquid_diffusion, onda
from .models import load

_ITERATIONS = 200


def film_matrix(z: Any, pairs: Any) -> Any:
    """[k] of c − 1 components from the coefficients of the pairs (Maxwell–Stefan, low flux)."""
    import numpy as np

    n = len(z) - 1
    B = np.empty((n, n))
    for i in range(n):
        for j in range(n):
            B[i, j] = -z[i] * (1 / pairs[i][j] - 1 / pairs[i][n]) if i != j else (
                z[i] / pairs[i][n] + sum(z[k] / pairs[i][k] for k in range(n + 1) if k != i))
    return np.linalg.inv(B)


def conductance(row: dict[str, Any], K: Any, data: list[dict[str, float]], section: float, area: float, size: float,
                critical: float) -> tuple[Any, float]:
    """c × c matrix g in mol/(s·m of packing), whose product with y − y* is the transfer to the liquid
    by diffusion, and the wetted share of the packing."""
    import numpy as np

    c = len(data)
    x, y = np.asarray(row["x"]), np.asarray(row["y"])
    L, V = row["liquid"] / section, row["vapor"] / section
    gas, liquid = np.ones((c, c)), np.ones((c, c))
    wetted = 0.0
    for i in range(c):
        for j in range(i + 1, c):
            a, b = data[i], data[j]
            d_v = gas_diffusion(row["T"], row["P"], a["mass"], b["mass"], a["volume"], b["volume"])
            share = x[i] / max(x[i] + x[j], 1e-30)
            d_l = (liquid_diffusion(row["T"], row["mu_l"], b["mass"], b["association"], a["critical_volume"]) ** (1 - share)
                   * liquid_diffusion(row["T"], row["mu_l"], a["mass"], a["association"], b["critical_volume"]) ** share)
            wetted, k_l, k_v = onda(L, V, row["rho_l"], row["mu_l"], row["sigma"], d_l, row["rho_v"], row["mu_v"], d_v,
                                    area, size, critical)
            gas[i, j] = gas[j, i] = k_v
            liquid[i, j] = liquid[j, i] = k_l
    c_v, c_l = row["rho_v"] / row["mass_v"], row["rho_l"] / row["mass_l"]
    star = K * x
    slope = np.diag(K[:-1]) - np.outer(star[:-1], K[:-1] - K[-1])
    overall = np.linalg.inv(np.linalg.inv(film_matrix(y, gas)) + c_v / c_l * slope @ np.linalg.inv(film_matrix(x, liquid)))
    full = np.zeros((c, c))
    full[:-1, :-1] = overall
    full[-1, :-1] = -overall.sum(axis=0)
    return c_v * wetted * section * full, wetted / area


def solve(fs: Any, th: Any, unit: str, feed: dict[str, Any], P: float, reflux: float, D: float, partial: bool, heights: tuple[float, float],
          segments: int, conduct: Any, start: list[dict[str, Any]], tolerance: float = 1e-5) -> dict[str, Any]:
    """Profiles from the top of the packing to the reboiler. `conduct(row, K)` gives g and the wetted share;
    `start` are the ideal stages of both sections (keys T, x, y)."""
    import numpy as np

    c, n = len(th.ids), segments
    count = 2 * (n + 1)  # nodes: both ends of the segments, first above and then below the feed
    F, z = feed["F"], np.asarray(feed["z"])
    B = F - D
    gas, liquid = th.flasher.gas, th.flasher.liquid
    # Start: the ideal stages stretched over the height, constant molar flows.
    position = np.linspace(0, len(start) - 1, count)
    index = np.arange(len(start))
    X, Y = (np.array([np.interp(position, index, [r[p][i] for r in start]) for i in range(c)]).T for p in "xy")
    X, Y = (np.maximum(p, 1e-15) for p in (X, Y))
    T = np.interp(position, index, [r["T"] for r in start])
    x_b = X[-1].copy()
    V = np.full(count, (reflux + 1) * D)
    above = np.array([0.0] * (n + 1) + [F] * (n + 1))
    dz = [heights[0] / n] * (n + 1) + [heights[1] / n] * (n + 1)
    g: list[Any] = []
    wetted: list[float] = []
    K = np.ones((count, c))
    K_b, T_b = np.ones(c), T[-1]
    change = last = math.inf

    slopes: dict[int, float] = {}  # d ln Σ K x / dT of every node

    def bubble(node: int, x: Any, T: float, y: Any) -> tuple[float, Any]:
        """Bubble point from the last one: Newton on ln Σ K x, a full flash if that fails."""
        zs, start = [float(v) for v in x], T

        def ratios(T: float) -> Any:
            return np.exp(np.array(liquid.to(T=T, P=P, zs=zs).lnphis()) - np.array(gas.to(T=T, P=P, zs=ys).lnphis()))

        ys = [float(v) for v in y]
        for _ in range(12 if iteration > 2 else 0):
            K = ratios(T)
            total = float(K @ x)
            if not math.isfinite(total) or total <= 0 or abs(T - start) > 30:
                break
            before, ys = ys, [float(v) for v in K * x / total]
            if abs(math.log(total)) < 1e-8 and max(abs(a - b) for a, b in zip(before, ys)) < 1e-7:
                return T, K / total
            if node not in slopes:
                slopes[node] = math.log(float(ratios(T + 0.1) @ x) / float(ratios(T) @ x)) / 0.1
            if slopes[node] <= 0:
                break
            T -= math.log(total) / slopes[node]
        res = th.flash_raw(zs, P=P, VF=0.0)
        slopes.pop(node, None)
        return res.T, np.asarray(res.gas.zs) / x

    for iteration in range(1, _ITERATIONS + 1):
        old_T, old_V = T.copy(), V.copy()
        for k in range(count):
            T[k], K[k] = bubble(k, X[k], float(T[k]), K[k] * X[k] / (K[k] @ X[k]))
        T_b, K_b = bubble(count, x_b, float(T_b), K_b * x_b / (K_b @ x_b))
        HL = np.array([liquid.to(T=T[k], P=P, zs=list(X[k])).H() for k in range(count)])
        HV = np.array([gas.to(T=T[k], P=P, zs=list(Y[k])).H() for k in range(count)])
        top = (reflux + 1) * D
        energy = top * HV[0] - reflux * D * HL[0] - above * feed["H"]
        V = (energy + (above - D) * HL) / (HV - HL)
        V[0] = top
        L = V - D + above
        if min(V) <= 0 or min(L) <= 0:
            raise DiagramError("column_not_converged", target=unit, iterations=iteration, reason="negative flow")
        change = max(float(np.max(np.abs(T - old_T))), float(np.max(np.abs(V / old_V - 1))) * 10)
        if change < tolerance and iteration > 2:
            break
        if not g or change > 0.02:
            pairs = []
            for k in range(count):
                try:
                    row = phase_row(fs, th, float(T[k]), P, [float(v) for v in X[k]], [float(v) for v in Y[k]], float(L[k]), float(V[k]))
                    pairs.append(conduct(row, K[k]))
                except Exception as exc:  # noqa: BLE001 — any missing property stops the calculation
                    raise DiagramError("rate_column_properties") from exc
            g, wetted = [p[0] for p in pairs], [p[1] for p in pairs]
        # Linear equations for all compositions with the flows, K-values and coefficients of this pass.
        size = 2 * c * count + c
        A, rhs = np.zeros((size, size)), np.zeros(size)
        eye = np.eye(c)
        line = 0
        # y* close to this pass at constant relative volatility: K_i x_i / Σ K x, linear in x.
        star = [np.diag(k) - np.outer(k * x, k - 1) for k, x in zip([*K, K_b], [*X, x_b])]

        def put(node: int, phase: int, matrix: Any) -> None:
            col = 2 * c * node + c * phase
            A[line:line + c, col:col + c] += matrix

        put(0, 1, V[0] * eye)
        put(0, 0, -L[0] * eye - (D * star[0] if partial else D * eye))
        line += c
        for k in range(count - 1):
            m = k + 1
            if k == n:
                continue
            put(k, 0, L[k] * eye), put(m, 1, V[m] * eye), put(m, 0, -L[m] * eye), put(k, 1, -V[k] * eye)
            line += c
            G = 0.5 * (g[k] + g[m]) * dz[m] / 2
            half = (V[m] - V[k]) / 2 * eye
            put(m, 1, V[m] * eye - G - half), put(k, 1, -V[k] * eye - G - half)
            put(m, 0, G @ star[m]), put(k, 0, G @ star[k])
            line += c
        # Feed: its liquid and vapour join the phases. What more turns into liquid (or vapour) by the
        # heat balance has the composition of the vapour from below (or of the liquid from above).
        up, down = n, n + 1
        extra = L[down] - L[up] - feed["liquid"]
        condensed, evaporated = max(extra, 0.0), max(-extra, 0.0)
        put(down, 0, L[down] * eye), put(up, 0, (evaporated - L[up]) * eye), put(down, 1, -condensed * eye)
        rhs[line:line + c] = feed["liquid"] * np.asarray(feed["x"])
        line += c
        put(up, 1, V[up] * eye), put(down, 1, (condensed - V[down]) * eye), put(up, 0, -evaporated * eye)
        rhs[line:line + c] = (F - feed["liquid"]) * np.asarray(feed["y"])
        line += c
        last = count - 1
        put(last, 0, L[last] * eye), put(last, 1, -V[last] * eye)
        A[line:line + c, -c:] = -B * eye
        line += c
        put(last, 1, eye)
        A[line:line + c, -c:] = -star[-1]
        found = np.linalg.solve(A, rhs)
        nodes = np.maximum(found[:-c].reshape(count, 2, c), 1e-15)
        x_b = np.maximum(found[-c:], 1e-15)
        old = X, Y, x_b
        X, Y = (nodes[:, p] / nodes[:, p].sum(axis=1, keepdims=True) for p in (0, 1))
        x_b = x_b / x_b.sum()
        if change > last and iteration > 3:  # the profile jumps back and forth: go half way
            X, Y, x_b = (0.5 * (a + b) for a, b in zip(old, (X, Y, x_b)))
        last = change
    else:
        raise DiagramError("column_not_converged", target=unit, iterations=_ITERATIONS, reason="iteration limit")
    x_d = K[0] * X[0] if partial else X[0]
    distillate_energy = D * (HV[0] if partial else HL[0])
    if partial:
        distillate_energy = D * gas.to(T=T[0], P=P, zs=list(x_d / x_d.sum())).H()
    condenser = reflux * D * HL[0] + distillate_energy - V[0] * HV[0]
    bottom = B * liquid.to(T=T_b, P=P, zs=list(x_b)).H()
    return {"T": T, "V": V, "L": L, "x": X, "y": Y, "distillate": x_d / x_d.sum(), "bottoms": x_b, "wetted": wetted, "T_bottom": T_b,
            "condenser": condenser, "reboiler": distillate_energy + bottom - F * feed["H"] - condenser, "iterations": iteration}


def _calculate(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    import numpy as np

    from .adapters.reference import _Thermo

    fs = load({k: v for k, v in doc.items() if k != "results"})
    unit = str(request.get("unit"))
    u = fs.unit(unit)
    if u is None or u.type != "distillation_column":
        raise DiagramError("hydraulics_column")
    results = doc.get("results") or {}
    inlets = [s for s in fs.streams if s.to.unit == unit]
    outlets = {s.from_.port: s.id for s in fs.streams if s.from_.unit == unit}
    if len(inlets) != 1 or set(outlets) != {"distillate", "bottoms"}:
        raise DiagramError("rate_column_simple", unit=unit)
    request = _select_packing(request)
    settings = _settings(request, {**{k: v for k, v in _PACKING.items() if k != "hetp"}})
    size, critical = _number(request, "packing_size"), _number(request, "critical_tension")
    diameter = _number(request, "diameter") if request.get("diameter") is not None else None
    given = [_number(request, k) if request.get(k) is not None else None for k in ("height_above", "height_below")]
    stages = _stages(fs, results, unit)
    th = _Thermo(fs)
    data = []
    for i in range(len(th.ids)):
        volume = diffusion_volume(str(th.cas[i]), th.constants.atomss[i], th.constants.smiless[i])
        if volume is None or not th.constants.Vcs[i]:
            raise DiagramError("rate_diffusion", component=fs.components[i].name)
        data.append({"mass": th.constants.MWs[i] / 1000, "volume": volume, "critical_volume": th.constants.Vcs[i],
                     "association": _ASSOCIATION.get(str(th.cas[i]), 1.0)})
    diameter_used, *_ = _packing(stages, {**settings, "hetp": 1.0}, diameter)
    # The feed enters above its stage, so that stage belongs to the lower section.
    feed_stage = next(int(u.specs[k].value) for k in ("feed_stage",) if k in u.specs)
    if None in given:
        hetp = _rate_heights(fs, stages, request, diameter_used, settings["specific_area"])[0]["hetp"]
        parts = [sum(h for r, h in zip(stages, hetp) if (r["stage"] < feed_stage) is top) for top in (True, False)]
        given = [part if value is None else value for value, part in zip(given, parts)]
    heights = (given[0] or 0.0, given[1] or 0.0)
    if min(heights) <= 0:
        raise DiagramError("rate_column_heights", unit=unit)
    P = results["units"][unit]["pressure"]["value"]
    state = results["streams"][inlets[0].id]
    z = [state["mole_fractions"].get(c, 0.0) for c in th.ids]
    vf = state["vapor_fraction"]["value"]
    inlet_P = state["pressure"]["value"]
    entering = th.flash(z, P=inlet_P, **({"VF": vf} if 0 < vf < 1 else {"T": state["temperature"]["value"]}))
    split = th.flash_raw(z, P=P, H=entering.H)
    drops = list(getattr(split, "liquids", None) or [])
    share = min(max(float(split.VF), 0.0), 1.0)
    feed = {"F": state["molar_flow"]["value"], "z": z, "H": entering.H, "liquid": (1 - share) * state["molar_flow"]["value"],
            "x": list(drops[0].zs) if drops else z, "y": list(split.gas.zs) if split.gas is not None else z}
    D = results["streams"][outlets["distillate"]]["molar_flow"]["value"]
    reflux = results["units"][unit]["reflux_rate"]["value"] / D
    section = math.pi / 4 * diameter_used**2

    def conduct(row: dict[str, Any], K: Any) -> tuple[Any, float]:
        return conductance(row, K, data, section, settings["specific_area"], size, critical)

    if request.get("segments") is not None:
        n = int(_settings(request, {"segments": (None, 5, 200)})["segments"])
    else:
        units = [float(np.max(np.linalg.eigvals(conduct(row, np.array(row["y"]) / np.maximum(row["x"], 1e-15))[0]).real))
                 / (row["vapor"] / row["mass_v"]) for row in stages]  # transfer units per metre
        n = min(max(20, math.ceil(max(heights) * max(units))), 80)
    found = solve(fs, th, unit, feed, P, reflux, D, u.options.get("condenser_type") == "partial", heights, n, conduct, stages)
    depth = [heights[0] * k / n for k in range(n + 1)] + [heights[0] + heights[1] * k / n for k in range(n + 1)]
    ids = th.ids
    ideal = {p: results["streams"][outlets[p]]["mole_fractions"] for p in ("distillate", "bottoms")}
    return {
        "ok": True, "unit": unit, "sized": diameter is None, "species": ids,
        "columns": {"depth": _column("m", depth), "temperature": _column("K", [float(v) for v in found["T"]]),
                    "liquid_flow": _column("mol/s", [float(v) for v in found["L"]]), "vapor_flow": _column("mol/s", [float(v) for v in found["V"]]),
                    "wetted_share": _column("1", [float(v) for v in found["wetted"]]),
                    **{f"{p}_{cid}": _column("1", [float(v) for v in found[p][:, i]]) for p in "xy" for i, cid in enumerate(ids)}},
        "compositions": {p: {"rate_based": [float(v) for v in found[p]], "ideal_stages": [float(ideal[p].get(cid, 0.0)) for cid in ids]}
                         for p in ("distillate", "bottoms")},
        "values": {k: {"value": float(v), "unit": unit_} for k, v, unit_ in (
            ("diameter", diameter_used, "m"), ("height_above", heights[0], "m"), ("height_below", heights[1], "m"),
            ("condenser_duty", found["condenser"], "W"), ("reboiler_duty", found["reboiler"], "W"),
            ("bottom_temperature", found["T_bottom"], "K"), ("iterations", found["iterations"], "1"), ("segments", n, "1"))},
        "issues": [Issue(Severity.WARNING, "packing_flooding", "issues.packing_flooding", Target("unit", unit), {"target": unit})]
        if "packing_flooding" in _packing(stages, {**settings, "hetp": 1.0}, diameter_used)[3] else []}


def rate_column(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Profiles and products of the packed column; never raises for bad input."""
    try:
        return _calculate(doc, request)
    except DiagramError as exc:
        code, params = exc.code, exc.params
    except ValueError as exc:
        code, params = "unknown_component_data", {"detail": str(exc)}
    return {"ok": False, "columns": {}, "values": {}, "issues": [_issue(Severity.ERROR, code, **params)]}
