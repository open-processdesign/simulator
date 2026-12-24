"""Pipe flow that changes with time: water hammer and gas line pack (T459), SI.

    {"service": "liquid", "length", "diameter", "roughness", "density", "viscosity", "velocity", "reservoir_head", "wave_speed" or None,
     "bulk_modulus", "wall_modulus", "wall_thickness", "closure_time", "time", "vapor_head"}
    {"service": "gas", "length", "diameter", "roughness", "inlet_pressure", "mass_flow", "new_flow", "temperature", "molar_mass", "compressibility", "viscosity", "time"}

Liquid: a reservoir of constant head, one pipe and a valve that closes evenly within `closure_time` against the pressure level
zero. Method of characteristics (Wylie and Streeter, Fluid Transients), Courant number 1, steady friction factor of Colebrook
at the first velocity:

    C±: H_P = H ∓ (a/(g A)) (Q_P − Q) ∓ R Q|Q|,  R = f Δx/(2 g D A²),   valve Q = τ Q₀ √(H/H₀)

Wave speed a = √(K/ρ)/√(1 + K D/(E e)) (Korteweg and Joukowsky). The liquid column does not break in the model: where the
head falls below `vapor_head`, the tool says so.

Gas: isothermal, inertia left out, as is usual for minutes to hours. The mass in each of 40 cells changes by what flows in and out, and
the flow between cells follows the steady law  P_i² − P_j² = f Δx (ZRT/M) m|m|/(D A²). The inlet keeps its pressure; the outflow steps from
`mass_flow` to `new_flow`.
"""

from __future__ import annotations

import math
from typing import Any

from .core import Problem, answer, choice, known, number, optional, q, warning

G, R = 9.80665, 8.314462618
_SECTIONS, _CELLS = 40, 40
_LIQUID = ("length", "diameter", "roughness", "density", "viscosity", "velocity", "reservoir_head", "wave_speed", "bulk_modulus", "wall_modulus", "wall_thickness", "closure_time", "time", "vapor_head")
_GAS = ("length", "diameter", "roughness", "inlet_pressure", "mass_flow", "new_flow", "temperature", "molar_mass", "compressibility", "viscosity", "time")


def pipe_transient(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    service = choice(request, "service", ("liquid", "gas"), "liquid")
    known(request, ("service", *(_LIQUID if service == "liquid" else _GAS)))
    return _liquid(request) if service == "liquid" else _gas(request)


def _factor(Re: float, eD: float) -> float:
    from fluids.friction import friction_factor

    if eD >= 1:
        raise Problem("pipe_geometry")
    return friction_factor(Re=max(Re, 1e-3), eD=eD)


def _liquid(request: dict[str, Any]) -> dict[str, Any]:
    import numpy as np

    L, D, rho, mu, V0, Hr, end = (number(request, n) for n in ("length", "diameter", "density", "viscosity", "velocity", "reservoir_head", "time"))
    eps, closing = (number(request, n, 0.0, closed=True) for n in ("roughness", "closure_time"))
    vapor = number(request, "vapor_head", -10.0, low=-math.inf)
    a = optional(request, "wave_speed")
    if a is None:
        K, E, wall = number(request, "bulk_modulus"), number(request, "wall_modulus"), number(request, "wall_thickness")
        a = math.sqrt(K / rho / (1 + K * D / (E * wall)))
    area, f = math.pi * D * D / 4, _factor(rho * V0 * D / mu, eps / D)
    dx, dt = L / _SECTIONS, L / _SECTIONS / a
    steps = math.ceil(end / dt)
    if steps > 40000:
        raise Problem("transient_too_long", most=round(40000 * dt, 1))
    Q0, B, Rf = V0 * area, a / (G * area), f * dx / (2 * G * D * area**2)
    H = Hr - Rf * Q0 * Q0 * np.arange(_SECTIONS + 1)
    if H[-1] <= 0:
        raise Problem("transient_reservoir_low")
    H0, Q = float(H[-1]), np.full(_SECTIONS + 1, Q0)
    start, store = H.copy(), G * area / a**2 * dx
    times, at_valve, middle, outflow = [0.0], [H0], [float(H[_SECTIONS // 2])], [Q0]
    lowest, passed = float(H.min()), 0.0
    for n in range(1, steps + 1):
        plus = H[:-1] + B * Q[:-1] - Rf * Q[:-1] * np.abs(Q[:-1])
        minus = H[1:] - B * Q[1:] + Rf * Q[1:] * np.abs(Q[1:])
        new_H, new_Q = np.empty_like(H), np.empty_like(Q)
        new_H[1:-1] = (plus[:-1] + minus[1:]) / 2
        new_Q[1:-1] = (plus[:-1] - minus[1:]) / (2 * B)
        new_H[0], new_Q[0] = Hr, (Hr - minus[0]) / B
        open_ = max(0.0, 1 - n * dt / closing) if closing > 0 else 0.0
        c = (open_ * Q0) ** 2 / H0
        # Q² = c H (backwards when H < 0) with H = C⁺ − B Q
        head = float(plus[-1])
        root = math.copysign((math.sqrt((B * c) ** 2 + 4 * c * abs(head)) - B * c) / 2, head)
        new_Q[-1], new_H[-1] = root, head - B * root
        passed += dt * (new_Q[0] + Q[0] - new_Q[-1] - Q[-1]) / 2
        H, Q = new_H, new_Q
        times.append(n * dt)
        at_valve.append(float(H[-1]))
        middle.append(float(H[_SECTIONS // 2]))
        outflow.append(float(Q[-1]))
        lowest = min(lowest, float(H.min()))
    change = H - start
    stored = store * (float(change.sum()) - float(change[0] + change[-1]) / 2)
    keep = range(0, len(times), max(1, math.ceil(len(times) / 600)))
    peak = max(at_valve)
    issues = [warning("transient_column_separation", head=round(lowest, 1))] if lowest < vapor else []
    if f * L / D * V0 * V0 / (2 * G) > 0.25 * a * V0 / G:
        issues.append(warning("transient_line_packing"))
    return answer(
        {"wave_speed": q(a, "m/s"), "joukowsky_head": q(a * V0 / G, "m"), "highest_head": q(peak, "m"), "highest_pressure": q(rho * G * peak, "Pa"), "lowest_head": q(lowest, "m"), "steady_valve_head": q(H0, "m"),
         "reflection_time": q(2 * L / a, "s"), "roughness": q(eps, "m"), "volume_error": q((passed - stored) / (Q0 * L / a), "1")}, issues,
        {"time": {"unit": "s", "values": [times[k] for k in keep]}, "valve_head": {"unit": "m", "values": [at_valve[k] for k in keep]}, "middle_head": {"unit": "m", "values": [middle[k] for k in keep]},
         "outflow": {"unit": "m3/s", "values": [outflow[k] for k in keep]}})


def _gas(request: dict[str, Any]) -> dict[str, Any]:
    import numpy as np
    from scipy.integrate import solve_ivp

    L, D, P0, T, M, mu, end = (number(request, n) for n in ("length", "diameter", "inlet_pressure", "temperature", "molar_mass", "viscosity", "time"))
    eps, before, after = (number(request, n, 0.0, closed=True) for n in ("roughness", "mass_flow", "new_flow"))
    c2 = number(request, "compressibility", 1.0, high=3.0) * R * T / M
    if max(before, after) <= 0:
        raise Problem("out_of_range", spec="mass_flow", min=0, max=None)
    area, dx = math.pi * D * D / 4, L / _CELLS
    f = _factor(4 * max(before, after) / (math.pi * D * mu), eps / D)
    resistance = f * c2 / (D * area**2)

    def steady(m: float, x: Any) -> Any:
        return P0**2 - resistance * m * m * x

    centres = (np.arange(_CELLS) + 0.5) * dx
    if steady(before, L) <= (0.02 * P0) ** 2:
        raise Problem("transient_gas_start")
    spacing = np.full(_CELLS, dx)
    spacing[0] = dx / 2
    small = (1e-4 * P0) ** 2

    def flows(P: Any) -> Any:
        left = np.concatenate(([P0], P[:-1]))
        gap = (left**2 - P**2) / (resistance * spacing)
        return gap / np.sqrt(np.sqrt(gap**2 + (small / (resistance * dx)) ** 2))  # sign(x)√|x|, smooth at zero

    def rhs(_: float, y: Any) -> Any:
        P = y[:-2]
        m = flows(P)
        out = np.concatenate((m[1:], [after]))
        return np.concatenate((c2 / (area * dx) * (m - out), [m[0], after]))

    def empty(_: float, y: Any) -> float:
        return float(y[_CELLS - 1]) - 0.02 * P0

    empty.terminal = True
    first = np.concatenate((np.sqrt(steady(before, centres)), [0.0, 0.0]))
    sol = solve_ivp(rhs, (0.0, end), first, method="BDF", rtol=1e-7, atol=1e-4, t_eval=[end * k / 200 for k in range(201)], events=empty)
    P = sol.y[:-2]
    inventory = area * dx / c2 * P.sum(axis=0)
    outlet = np.sqrt(np.maximum(P[-1] ** 2 - resistance * after * after * dx / 2, 0.0))
    outlet[0] = math.sqrt(steady(before, L))
    inflow = np.array([flows(P[:, k])[0] for k in range(P.shape[1])])
    issues = [warning("transient_gas_empty", minutes=round(float(sol.t_events[0][0]) / 60, 1))] if len(sol.t_events[0]) else []
    final = steady(after, L)
    if final <= 0 and not issues:
        issues.append(warning("transient_gas_end"))
    speed = max(before, after) * c2 / (area * float(outlet.min())) if outlet.min() > 0 else math.inf
    if speed / math.sqrt(c2) > 0.3:
        issues.append(warning("transient_gas_fast"))
    return answer(
        {"start_outlet_pressure": q(float(outlet[0]), "Pa"), "end_outlet_pressure": q(float(outlet[-1]), "Pa"), "steady_outlet_pressure": q(math.sqrt(max(final, 0.0)), "Pa"), "start_inventory": q(float(inventory[0]), "kg"),
         "end_inventory": q(float(inventory[-1]), "kg"), "roughness": q(eps, "m"), "volume_error": q(float((inventory[-1] - inventory[0] - sol.y[-2][-1] + sol.y[-1][-1]) / inventory[0]), "1")}, issues,
        {"time": {"unit": "s", "values": [float(t) for t in sol.t]}, "outlet_pressure": {"unit": "Pa", "values": [float(p) for p in outlet]}, "inflow": {"unit": "kg/s", "values": [float(m) for m in inflow]},
         "inventory": {"unit": "kg", "values": [float(m) for m in inventory]}})
