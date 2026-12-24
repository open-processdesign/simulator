"""Gas permeation and reverse osmosis on the flowsheet (T450 to T452).

gas_membrane
    Flux of each component J_i = Q_i (x_i P_feed − y_i P_permeate) with constant permeances Q_i, as in the calculator of
    `separation.py` (Seader, Henley and Roper, ch. 14; Geankoplis, ch. 13): one mixed cell, cross flow, counter or parallel flow.
    The feed side loses `pressure_drop` evenly along the module. With the size of the fibres the permeate flows through their
    bores by Hagen–Poiseuille for a gas, d(P²)/dz = 256 µ R T V/(π d⁴ n), closed at one end and at `permeate_pressure` at
    the outlet. The module is adiabatic and both products leave at one temperature, so a real gas cools by its expansion.
    Stages are joined on the flowsheet, with compressors and recycles.

reverse_osmosis
    Solution–diffusion along the feed path (Wijmans and Baker, J. Membr. Sci. 107 (1995) 1): water J = A (ΔP − Δπ), solute
    J c_p = B (c_m − c_p), film theory (c_m − c_p)/(c_b − c_p) = exp(J/k). The permeate leaves where it is made. π = φ R T Σ ν_i c_i with the
    ions ν_i per formula and one osmotic coefficient φ; concentrations are per volume of water. Work: a feed pump up to `feed_pressure` and,
    if wanted, a turbine on the concentrate. Both products leave at one temperature.
"""

from __future__ import annotations

import math
from typing import Any

from ..calc.core import Problem, q, warning
from . import WARNINGS, carrier

R = 8.314462618


def gas_membrane(u, v, inlets, outs, th, fs):
    from scipy.optimize import brentq

    from ..adapters.reference import stream_properties
    from ..separation import module

    feed = inlets["in"]
    low, high = v["permeate_pressure"], feed.P
    end = high - v["pressure_drop"]
    if end <= 0 or low >= end:
        raise Problem("membrane_pressures", feed=round(end / 1e5, 3), permeate=round(low / 1e5, 3))
    if not carrier.flowing(feed):
        return {"permeate": carrier.state_at(th, None, 0, feed.T, low), "retentate": carrier.state_at(th, None, 0, feed.T, end)}, {"stage_cut": q(0.0, "1")}
    if (feed.VF if feed.VF is not None else 1.0) < 1 - 1e-6:
        raise Problem("membrane_gas")
    permeance = [v["permeances"][c] for c in th.ids]
    ids = [i for i, z in enumerate(feed.zs) if z > 0]
    flows, perm = [feed.F * feed.zs[i] for i in ids], [permeance[i] for i in ids]
    if max(perm) <= 0:
        raise Problem("membrane_permeance")
    fibre = [v[n] for n in ("fibre_inner_diameter", "fibre_outer_diameter", "fibre_length")]
    if any(x is not None for x in fibre):
        if None in fibre:
            raise Problem("membrane_fibre")
        if fibre[0] >= fibre[1]:
            raise Problem("membrane_fibre_wall")
        if v["flow_pattern"] not in ("counter", "parallel"):
            raise Problem("membrane_fibre_flow")
    else:
        fibre = None
    visc = None

    def bore(area: float) -> float:
        """d(P²)/dz per mol/s of permeate, over the whole module [Pa² s/mol]."""
        inner, outer, length = fibre
        return 256 * visc * R * feed.T * length / (math.pi * inner**4 * (area / (math.pi * outer * length)))

    def run(area: float):
        return module(flows, perm, area, high, low, v["flow_pattern"], end=end, bore=bore(area) if fibre else None)

    if fibre:  # viscosity of the gas that the fastest permeation makes; its composition matters little
        made = module(flows, perm, 1e-3 * sum(flows) / (max(perm) * high), high, low, "cross")["permeate"]
        state = th.flash([made[ids.index(i)] / sum(made) if i in ids else 0.0 for i in range(len(th.ids))], T=feed.T, P=low)
        found = stream_properties(th, state)
        if "viscosity" not in found:
            raise Problem("solids_carrier_property", property="viscosity")
        visc = found["viscosity"]["value"]
    if v["membrane_area"] is not None:
        area = v["membrane_area"]
    else:
        cut = v["stage_cut"]
        fast = sum(f for f, p in zip(flows, perm) if p > 0) / sum(flows)
        if cut >= fast:
            raise Problem("membrane_cut", most=round(100 * fast, 2))
        share = lambda x: sum(run(math.exp(x))["permeate"]) / sum(flows) - cut  # noqa: E731
        a = math.log(cut * sum(flows) / (max(perm) * high)) - 1
        b = a + 2
        while share(b) < 0:
            b += 1
            if b > a + 40:
                raise Problem("membrane_not_converged")
        area = math.exp(brentq(share, max(a, b - 2), b, xtol=1e-10))
    result = run(area)
    through = [0.0] * len(th.ids)
    for i, x in zip(ids, result["permeate"]):
        through[i] = min(x, feed.F * feed.zs[i])
    P, L = math.fsum(through), feed.F - math.fsum(through)
    if L < 1e-6 * feed.F:
        raise Problem("membrane_all_through")
    kept = [max(feed.F * z - x, 0.0) for z, x in zip(feed.zs, through)]
    both = [([x / P for x in through], P, low), ([x / L for x in kept], L, end)]
    states = _one_temperature(th, both, carrier.heat(feed), feed.T)
    issues = []
    if (states[1].VF if states[1].VF is not None else 1.0) < 1 - 1e-6:
        issues.append(warning("membrane_condenses", u.id))
    values = {"membrane_area": q(area, "m2"), "stage_cut": q(P / feed.F, "1"), "pressure_ratio": q(high / low, "1"), "temperature": q(states[1].T, "K")}
    if fibre:
        drop = result["closed_pressure"] - low
        values |= {"fibres": q(area / (math.pi * fibre[1] * fibre[2]), "1"), "bore_drop": q(drop, "Pa")}
        if drop > 0.1 * low:
            issues.append(warning("membrane_bore_drop", u.id, percent=round(100 * drop / low)))
    return {"permeate": states[0], "retentate": states[1]}, {**values, WARNINGS: issues}


def _one_temperature(th: Any, parts: list, energy: float, guess: float) -> list[Any]:
    """States of (composition, flow, pressure) that share the temperature at which their enthalpy is `energy` [W]."""
    from scipy.optimize import brentq

    at = lambda T: [carrier.state_at(th, zs, F, T, P) for zs, F, P in parts]  # noqa: E731
    gap = lambda T: carrier.heat(*at(T)) - energy  # noqa: E731
    start = gap(guess)
    if abs(start) <= 1e-9 * max(abs(energy), 1.0):
        return at(guess)
    a, fa, step = guess, start, -0.5 if start > 0 else 0.5
    for _ in range(60):
        b = a + step
        if not 50 < b < 3000:
            break
        fb = gap(b)
        if fa * fb <= 0:
            return at(float(brentq(gap, *sorted((a, b)), xtol=1e-12, rtol=1e-14)))
        a, fa, step = b, fb, step * 1.6
    raise Problem("solids_no_temperature")


# ---------------------------------------------------------------------- reverse osmosis (T452)

def reverse_osmosis(u, v, inlets, outs, th, fs):
    from scipy.integrate import solve_ivp
    from scipy.optimize import brentq

    feed = inlets["in"]
    solvent = th.ids.index(v["solvent"])
    high, low = v["feed_pressure"] if v["feed_pressure"] is not None else feed.P, v["permeate_pressure"]
    drop = v["pressure_drop"]
    end = high - drop
    if not carrier.flowing(feed):
        return {"permeate": carrier.state_at(th, None, 0, feed.T, low), "concentrate": carrier.state_at(th, None, 0, feed.T, max(end, 1.0))}, {"power": q(0.0, "W")}
    if (feed.VF or 0.0) > 1e-9 or feed.zs[solvent] < 0.5:
        raise Problem("osmosis_feed")
    if high < feed.P * (1 - 1e-12):
        raise Problem("out_of_range", spec="feed_pressure", min=feed.P, max=None)
    if end <= low:
        raise Problem("membrane_pressures", feed=round(end / 1e5, 3), permeate=round(low / 1e5, 3))
    molar = th.liquid_volume([float(i == solvent) for i in range(len(th.ids))], feed.T, feed.P)  # m³ per mol of water
    ids = [i for i, z in enumerate(feed.zs) if z > 0 and i != solvent]
    B = [v["solute_permeability"][th.ids[i]] for i in ids]
    push = [v["osmotic_coefficient"] * v["ions"][th.ids[i]] * R * feed.T for i in ids]
    A, k = v["water_permeability"], v["film_velocity"]
    V0, n0 = feed.F * feed.zs[solvent] * molar, [feed.F * feed.zs[i] for i in ids]

    def local(c: list[float], dP: float) -> tuple[float, list[float], list[float]]:
        """Flux [m/s] and the concentrations at the membrane and in the permeate."""
        def split(J: float) -> tuple[list[float], list[float]]:
            film = math.exp(-J / k) if k else 1.0
            wall = [x * (J + b) / (b + J * film) if J > 0 else x for x, b in zip(c, B)]
            return wall, [w * b / (J + b) if J + b > 0 else 0.0 for w, b in zip(wall, B)]

        def gap(J: float) -> float:
            wall, through = split(J)
            return J - A * (dP - sum(p * (w - t) for p, w, t in zip(push, wall, through)))

        top = A * dP
        if gap(1e-9 * top) >= 0:
            return 0.0, *split(0.0)
        J = brentq(gap, 1e-9 * top, top, xtol=1e-16 + 1e-13 * top, rtol=1e-13)
        return J, *split(J)

    def along(area: float) -> tuple[float, list[float], dict[str, float]]:
        """Water [m³/s] and solutes [mol/s] left on the feed side of the whole area; no water when the feed runs dry."""
        dry = lambda at, x: x[0] - 0.005  # noqa: E731
        dry.terminal = True
        # Shares of the feed: x[0] scaled by V0 and x[1:] by n0, so concentrations are n0/V0 · x[i]/x[0].
        def scaled(at: float, x):
            J, _, through = local([m * max(y, 0.0) / (V0 * x[0]) for y, m in zip(x[1:], n0)], high - drop * at - low)
            return [-J * area / V0, *(-J * area * t / m for t, m in zip(through, n0))]

        run = solve_ivp(scaled, (0.0, 1.0), [1.0] * (1 + len(n0)), method="LSODA", rtol=1e-9, atol=1e-12, events=dry)
        x = run.y[:, -1]
        J, wall, _ = local([m / V0 for m in n0], high - low)
        seen = {"first_flux": J, "polarisation": wall[0] * V0 / n0[0] if n0 else 1.0, "last_flux": local([m * y / (V0 * x[0]) for y, m in zip(x[1:], n0)], end - low)[0]}
        return (0.0 if run.t[-1] < 1 else float(x[0]) * V0), [float(y) * m for y, m in zip(x[1:], n0)], seen

    if v["membrane_area"] is not None:
        area = v["membrane_area"]
    else:
        want = v["recovery"]
        miss = lambda a: 1 - along(a)[0] / V0 - want  # noqa: E731
        a, b = 0.0, 1.5 * want * V0 / (A * (high - low))
        while miss(b) < 0:
            a, b = b, 1.6 * b
            if b > 1e4 * V0 / (A * (high - low)):
                raise Problem("osmosis_recovery")
        area = brentq(miss, a, b, xtol=1e-12 * b, rtol=1e-12)
    V, n, seen = along(area)
    if V <= 0:
        raise Problem("osmosis_dry")
    made = V0 - V
    if made <= 1e-9 * V0:
        raise Problem("osmosis_no_flux", osmotic=round(sum(p * x / V0 for p, x in zip(push, n0)) / 1e5, 2))
    through = [0.0] * len(th.ids)
    through[solvent] = made / molar
    for i, x, y in zip(ids, n0, n):
        through[i] = x - y
    P = math.fsum(through)
    kept = [feed.F * z - x for z, x in zip(feed.zs, through)]
    volume = th.liquid_volume(feed.zs, feed.T, feed.P) * feed.F
    pump = volume * (high - feed.P) / v["efficiency"]
    out_pressure, gained = end, 0.0
    if v["recovery_efficiency"] > 0:
        out_pressure = v["concentrate_pressure"]
        if not 0 < out_pressure < end:
            raise Problem("out_of_range", spec="concentrate_pressure", min=0, max=end)
        gained = (volume - made) * (end - out_pressure) * v["recovery_efficiency"]
    power = pump - gained
    states = _one_temperature(th, [([x / P for x in through], P, low), ([x / (feed.F - P) for x in kept], feed.F - P, out_pressure)], carrier.heat(feed) + power, feed.T)
    osmotic = sum(p * x / V0 for p, x in zip(push, n0))
    values = {"power": q(power, "W"), "membrane_area": q(area, "m2"), "recovery": q(made / V0, "1"), "water_flux": q(made / area, "m/s"), "first_flux": q(seen["first_flux"], "m/s"), "last_flux": q(seen["last_flux"], "m/s"),
              "osmotic_pressure": q(osmotic, "Pa"), "concentrate_osmotic_pressure": q(sum(p * x / V for p, x in zip(push, n)), "Pa"), "temperature": q(states[0].T, "K")}
    if ids:
        values["salt_rejection"] = q(1 - sum(x - y for x, y in zip(n0, n)) / made / (sum(n0) / V0), "1")
        values["polarisation"] = q(seen["polarisation"], "1")
        r = made / V0
        values["least_energy"] = q(-osmotic / r * math.log(1 - r), "J/m3")
    if v["feed_pressure"] is not None:
        values |= {"pump_power": q(pump, "W"), "recovered_power": q(gained, "W"), "specific_energy": q(power / made, "J/m3")}
    issues = [warning("osmosis_polarisation", u.id, factor=round(seen["polarisation"], 2))] if ids and seen["polarisation"] > 1.2 else []
    return {"permeate": states[0], "concentrate": states[1]}, {**values, WARNINGS: issues}
