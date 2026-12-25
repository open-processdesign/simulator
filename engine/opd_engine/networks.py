"""Liquid pipe networks and the economic pipe diameter (T205, T207).

`networks(doc, request)` takes the liquid of a solved stream (density and viscosity from the
property method; the liquid is taken as incompressible and isothermal) and either

    {"type": "network", "stream",
     "nodes": [{"id", "elevation"?, "pressure"?, "demand"?}],   # m; Pa (fixed); m3/s leaving the net
     "pipes": [{"id", "from", "to", "length", "diameter", "roughness"?, "fittings"?}]}

or

    {"type": "economic_diameter", "stream", "length", "schedule"?, "roughness"?, "fittings"?,
     "flow"?, "hours", "power_price", "pump_efficiency", "cost_reference", "reference_diameter",
     "cost_exponent", "annual_factor"?, "rate"?, "years"?}

Network (T205): the global gradient algorithm of Todini and Pilati ("A gradient algorithm for the
analysis of pipe networks", in *Computer Applications in Water Supply*, Wiley, 1988, pp. 1–20),
Newton's method on the pipe flows and the heads of the free nodes together. Head loss per pipe
h = (f L/D + K) Q|Q| / (2 g A²) with the Darcy factor of Colebrook (laminar 64/Re) at the current
flow and fittings by the 2-K or 3-K method; the Jacobian treats f and K as constant, as in the
original method. At least one node must have a fixed pressure; every other node has a demand
(zero if not given). Nodes are at a given elevation; the head is P/(ρ g) + z.

Economic diameter (T207): for each steel size of one schedule, the annual cost is the pumping
energy, ΔP·Q/η times hours times the power price, plus the annualized installed cost of the pipe,
C = C_ref (D/D_ref)^n per metre (Peters, Timmerhaus and West, *Plant Design and Economics for
Chemical Engineers*, 5th ed., McGraw-Hill, 2003, ch. 12, for the form). The capital is annualized
with the capital recovery factor i(1+i)^N/((1+i)^N − 1), or with a given annual factor. The cost
parameters have no default: they depend on the material, the place and the year.
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Issue, Severity, Target
from .diagrams import DiagramError, _number

_G = 9.80665


def _issue(severity: Severity, code: str, **params: Any) -> Issue:
    return Issue(severity, code, f"issues.{code}", Target("stream", params.get("stream")), params)


# ---------------------------------------------------------------------- one pipe

class _Pipe:
    def __init__(self, spec: dict[str, Any], rho: float, mu: float) -> None:
        self.id = str(spec.get("id"))
        self.L, self.D = _number(spec, "length"), _number(spec, "diameter")
        self.eps = float(spec.get("roughness") or 0.0)
        if not (0 <= self.eps < self.D):
            raise DiagramError("pipe_geometry")
        self.fittings = [(str(f.get("method", "2K")), str(f.get("name")), int(f.get("count", 1)))
                         for f in spec.get("fittings") or [] if isinstance(f, dict)]
        self.area = math.pi * self.D**2 / 4
        self.rho, self.mu = rho, mu

    def coefficients(self, Q: float) -> tuple[float, float, float]:
        """Resistance r with h = r Q|Q|, and the Reynolds number and Darcy factor at Q."""
        from fluids.friction import friction_factor

        from .piping import fitting_k

        v = abs(Q) / self.area
        Re = max(self.rho * v * self.D / self.mu, 1e-3)
        f = friction_factor(Re=Re, eD=self.eps / self.D)
        K = sum(fitting_k(m, n, Re, self.D) * c for m, n, c in self.fittings)
        return (f * self.L / self.D + K) / (2 * _G * self.area**2), Re, f

    def head_loss(self, Q: float) -> float:
        return self.coefficients(Q)[0] * Q * abs(Q)


# ---------------------------------------------------------------------- network (T205)

def solve_network(nodes: list[dict[str, Any]], pipes: list[dict[str, Any]], rho: float, mu: float,
                  tolerance: float = 1e-10, max_iterations: int = 100) -> dict[str, Any]:
    """Flows [m3/s] of the pipes and heads [m] of the nodes (GGA of Todini and Pilati)."""
    import numpy as np

    ids = [str(n.get("id")) for n in nodes]
    if len(set(ids)) != len(ids) or not ids:
        raise DiagramError("network_nodes")
    index = {nid: k for k, nid in enumerate(ids)}
    lines = [_Pipe(p, rho, mu) for p in pipes]
    if not lines or len({p.id for p in lines}) != len(lines):
        raise DiagramError("network_pipes")
    ends = []
    for spec in pipes:
        a, b = str(spec.get("from")), str(spec.get("to"))
        if a not in index or b not in index or a == b:
            raise DiagramError("network_pipes")
        ends.append((index[a], index[b]))
    elevation = [float(n.get("elevation") or 0.0) for n in nodes]
    fixed = [k for k, n in enumerate(nodes) if n.get("pressure") is not None]
    if not fixed:
        raise DiagramError("network_no_pressure")
    free = [k for k in range(len(nodes)) if k not in fixed]
    head_fixed = {k: float(nodes[k]["pressure"]) / (rho * _G) + elevation[k] for k in fixed}
    demand = [float(nodes[k].get("demand") or 0.0) for k in free]
    if any(nodes[k].get("demand") for k in fixed):
        raise DiagramError("network_nodes")

    # Every free node must reach a fixed node, or its head is undefined.
    adjacent: dict[int, set[int]] = {k: set() for k in range(len(nodes))}
    for a, b in ends:
        adjacent[a].add(b)
        adjacent[b].add(a)
    reached, stack = set(fixed), list(fixed)
    while stack:
        for nxt in adjacent[stack.pop()]:
            if nxt not in reached:
                reached.add(nxt)
                stack.append(nxt)
    if len(reached) != len(nodes):
        raise DiagramError("network_disconnected")

    m, n = len(lines), len(free)
    col = {k: j for j, k in enumerate(free)}
    A12 = np.zeros((m, n))  # pipe–free-node incidence: −1 at the start, +1 at the end
    A10 = np.zeros(m)       # known heads entering each pipe equation
    for i, (a, b) in enumerate(ends):
        for k, sign in ((a, -1.0), (b, 1.0)):
            if k in col:
                A12[i, col[k]] = sign
            else:
                A10[i] += sign * head_fixed[k]
    Q = np.array([0.1 * p.area for p in lines])  # 0.1 m/s to start
    q = np.array(demand)
    H = np.zeros(n)
    for iteration in range(1, max_iterations + 1):
        r = np.array([p.coefficients(Qi)[0] for p, Qi in zip(lines, Q)])
        Qs = np.maximum(np.abs(Q), 1e-9 * np.array([p.area for p in lines]))
        a11 = r * Qs              # head loss per flow: h = a11·Q
        d = 2.0 * r * Qs          # its derivative
        # Energy per pipe a→b: a11·Q + (H_b − H_a) = 0; continuity at free nodes: A12ᵀ Q = q.
        # Newton step on both (Todini and Pilati), with D = diag(d):
        Dinv = 1.0 / d
        lhs = A12.T @ (Dinv[:, None] * A12)
        rhs = -(A12.T @ (Dinv * (a11 * Q + A10)) - (A12.T @ Q) + q) if n else np.zeros(0)
        H_new = np.linalg.solve(lhs, rhs) if n else H
        Q_new = Q - Dinv * (a11 * Q + A12 @ H_new + A10)
        change = float(np.max(np.abs(Q_new - Q)) / max(float(np.max(np.abs(Q_new))), 1e-12))
        Q, H = Q_new, H_new
        if change < tolerance:
            break
    else:
        raise DiagramError("network_not_converged", iterations=max_iterations)
    heads = [0.0] * len(nodes)
    for k in fixed:
        heads[k] = head_fixed[k]
    for k, j in col.items():
        heads[k] = float(H[j])
    return {"flows": [float(x) for x in Q], "heads": heads, "iterations": iteration, "lines": lines,
            "ends": ends, "elevation": elevation, "ids": ids}


def _network(rho: float, mu: float, request: dict[str, Any]) -> dict[str, Any]:
    nodes, pipes = request.get("nodes"), request.get("pipes")
    if not isinstance(nodes, list) or not isinstance(pipes, list):
        raise DiagramError("network_nodes")
    s = solve_network(nodes, pipes, rho, mu)
    pipe_rows, node_rows = [], []
    for p, Q, (a, b) in zip(s["lines"], s["flows"], s["ends"]):
        _, Re, f = p.coefficients(Q)
        pipe_rows.append({"id": p.id, "from": s["ids"][a], "to": s["ids"][b], "flow": {"value": Q, "unit": "m3/s"},
                          "velocity": {"value": Q / p.area, "unit": "m/s"},
                          "head_loss": {"value": p.head_loss(Q), "unit": "m"},
                          "pressure_drop": {"value": rho * _G * p.head_loss(Q), "unit": "Pa"},
                          "reynolds": {"value": Re, "unit": "1"}, "darcy_factor": {"value": f, "unit": "1"},
                          "roughness": {"value": p.eps, "unit": "m"}})
    supplied = [0.0] * len(nodes)
    for Q, (a, b) in zip(s["flows"], s["ends"]):
        supplied[a] -= Q
        supplied[b] += Q
    for k, nid in enumerate(s["ids"]):
        node_rows.append({"id": nid, "head": {"value": s["heads"][k], "unit": "m"},
                          "pressure": {"value": rho * _G * (s["heads"][k] - s["elevation"][k]), "unit": "Pa"},
                          "inflow": {"value": supplied[k], "unit": "m3/s"}})
    issues = []
    if any(row["pressure"]["value"] <= 0 for row in node_rows):
        issues.append(_issue(Severity.WARNING, "network_negative_pressure", stream=request.get("stream")))
    return {"ok": True, "issues": issues, "pipes": pipe_rows, "nodes": node_rows, "iterations": s["iterations"],
            "values": {"density": {"value": rho, "unit": "kg/m3"}, "viscosity": {"value": mu, "unit": "Pa*s"}}}


# ---------------------------------------------------------------------- economic diameter (T207)

def _economic(rho: float, mu: float, stream: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    from .piping import pipe_sizes

    length = _number(request, "length")
    flow = _number(request, "flow") if request.get("flow") is not None else stream["mass_flow"]["value"] / rho
    hours = _number(request, "hours")
    if hours > 8784:
        raise DiagramError("out_of_range", target="hours", spec="hours", min=0, max=8784)
    price = _number(request, "power_price", 0.0)
    eta = _number(request, "pump_efficiency")
    if eta > 1:
        raise DiagramError("out_of_range", target="pump_efficiency", spec="pump_efficiency", min=0, max=1)
    c_ref, d_ref = _number(request, "cost_reference", 0.0), _number(request, "reference_diameter")
    exponent = _number(request, "cost_exponent", 0.0)
    if request.get("annual_factor") is not None:
        factor = _number(request, "annual_factor", 0.0)
    else:
        rate, years = _number(request, "rate", 0.0), _number(request, "years")
        factor = 1 / years if rate == 0 else rate * (1 + rate) ** years / ((1 + rate) ** years - 1)
    roughness = float(request.get("roughness") if request.get("roughness") is not None else 4.6e-5)
    schedule = str(request.get("schedule", "40"))
    rows = []
    for size in pipe_sizes(schedule):
        D = size["inner"]
        if D <= roughness:
            continue
        pipe = _Pipe({"id": "line", "length": length, "diameter": D, "roughness": roughness,
                      "fittings": request.get("fittings")}, rho, mu)
        drop = rho * _G * pipe.head_loss(flow)
        power = drop * flow / eta
        energy = power * hours * 3600 / 3.6e6 * price  # kWh times price per kWh
        capital = c_ref * (D / d_ref) ** exponent * length
        rows.append({"nps": size["nps"], "diameter": {"value": D, "unit": "m"},
                     "velocity": {"value": flow / pipe.area, "unit": "m/s"},
                     "pressure_drop": {"value": drop, "unit": "Pa"}, "power": {"value": power, "unit": "W"},
                     "energy_cost": {"value": energy, "unit": "money"},
                     "capital": {"value": capital, "unit": "money"},
                     "capital_cost": {"value": capital * factor, "unit": "money"},
                     "total_cost": {"value": energy + capital * factor, "unit": "money"}})
    if not rows:
        raise DiagramError("pipe_geometry")
    best = min(rows, key=lambda r: r["total_cost"]["value"])
    issues = []
    if best is rows[0] or best is rows[-1]:
        issues.append(_issue(Severity.WARNING, "economic_diameter_edge", stream=request.get("stream")))
    return {"ok": True, "issues": issues, "diameters": rows, "best": best["nps"],
            "values": {"flow": {"value": flow, "unit": "m3/s"}, "annual_factor": {"value": factor, "unit": "1"},
                       "diameter": best["diameter"], "velocity": best["velocity"], "total_cost": best["total_cost"],
                       "pressure_drop": best["pressure_drop"], "power": best["power"],
                       "roughness": {"value": roughness, "unit": "m"}}}


# ---------------------------------------------------------------------- tool

def _liquid(doc: dict[str, Any], stream: dict[str, Any]) -> tuple[float, float]:
    from .adapters.reference import _Thermo
    from .models import load

    fs = load({"format": "opd-flowsheet", "version": "0.1", "name": doc.get("name") or "draft",
               "components": doc.get("components", []), "thermo": doc.get("thermo", {"package": "PR"}),
               "units": [], "streams": []})
    th = _Thermo(fs)
    zs = [max(stream["mole_fractions"].get(cid, 0.0), 0.0) for cid in th.ids]
    zs = [z / sum(zs) for z in zs]
    T, P = stream["temperature"]["value"], stream["pressure"]["value"]
    try:
        res = th.flash_raw(zs, T=T, P=P)
    except Exception as exc:  # noqa: BLE001
        raise DiagramError("diagram_no_equilibrium") from exc
    if res.VF is not None and float(res.VF) > 1e-6:
        raise DiagramError("pump_liquid_required")
    liquid = res.liquids[0] if getattr(res, "liquids", None) else res.liquid0 or res
    masses = th.constants.MWs
    mw = sum(z * m for z, m in zip(zs, masses))
    mu = th.props.ViscosityLiquidMixture.mixture_property(T, P, zs, [z * m / mw for z, m in zip(zs, masses)])
    rho = mw / 1000 / th.liquid_molar_volume(zs, T, P, liquid)
    if not (mu and math.isfinite(mu) and mu > 0 and rho > 0):
        raise DiagramError("pipe_missing_properties")
    return rho, float(mu)


def networks(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """A pipe network or the economic diameter of a line, for a solved liquid stream. Never raises."""
    kind = request.get("type", "network")
    failed = {"ok": False, "type": kind, "values": {}}
    try:
        if kind not in ("network", "economic_diameter"):
            raise DiagramError("invalid_option", target="networks", option="type")
        name = request.get("stream")
        results = doc.get("results") or {}
        stream = (results.get("streams") or {}).get(name)
        if not results.get("converged") or not stream or not stream.get("mole_fractions") or "mass_flow" not in stream:
            raise DiagramError("safety_need_results", stream=name)
        rho, mu = _liquid(doc, stream)
        answer = _network(rho, mu, request) if kind == "network" else _economic(rho, mu, stream, request)
        return {"type": kind, **answer}
    except DiagramError as exc:
        return {**failed, "issues": [_issue(Severity.ERROR, exc.code, **exc.params)]}
    except ValueError as exc:
        return {**failed, "issues": [_issue(Severity.ERROR, "unknown_component_data", detail=str(exc))]}
