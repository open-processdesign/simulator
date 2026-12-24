"""Units whose flow and pressure belong together (T460 to T462, T467, T468).

rated_pump
    A pump with its curve (`options.curve`: [{flow, head, efficiency?, npsh?}], as in `pumps.py`): at a given speed the
    outlet pressure follows from the flow, at a given outlet pressure the speed follows (affinity laws). `pumps_parallel` equal
    pumps share the flow and `pumps_series` add their heads. Power F V ΔP/η as in the pump unit. NPSH available
    is (P_in − P_bubble)/(ρ g); the velocity head at the suction flange is left out.
rated_compressor
    A compressor with its map (`options.map`: [{speed, flow, head, efficiency}], head in J/kg polytropic, flow at the inlet), as
    in `compressor_map.py`: corrected speed and flow for the inlet gas, no extrapolation. Below the surge line the
    machine runs on it and the surplus goes round through a recycle that is cooled back to the inlet state, so the power is that
    of the whole machine flow and `recycle_cooling` leaves the unit.
rated_valve
    A control valve with its flow coefficient by IEC 60534-2-1 (`fluids`): the opening for a pressure or the pressure for an
    opening. Kv(h) = Kv₁₀₀ φ(h), φ = R^(h − 1) (equal percentage) or 1/R + (1 − 1/R) h (linear) with the rangeability R. A liquid
    flashes below its bubble pressure P_v and chokes at ΔP = F_L² (P₁ − F_F P_v), F_F = 0.96 − 0.28 √(P_v/P_c); a gas chokes at
    x = F_γ x_T. For liquid mixtures P_v is the bubble pressure and P_c the molar mean of the critical pressures, which is outside
    the standard. Cavitation index σ = (P₁ − P_v)/(P₁ − P₂) (ISA RP75.23); its limit comes from the maker of the valve.
line_manifold
    Feeds joined in a header from which every outlet has its own line to a given pressure: the flows follow from the
    pressures, by the isothermal line equations of `calc/pressure_network.py`. The header takes the pressure that passes
    the whole feed; what the feed has above it is throttled before the header. A line whose end is above the header is shut.
"""

from __future__ import annotations

import math
from typing import Any

from ..calc.core import Problem, note, q, warning
from ..diagrams import DiagramError
from . import WARNINGS

G = 9.80665
_KV_IEC = 0.047  # Kv/(N18 d²), m³/h and mm: largest relative capacity of the sizing equations


def _state(th: Any, feed: Any, P: float, H: float):
    from ..adapters.reference import _scaled

    if P <= 0:
        raise Problem("out_of_range", spec="pressure", min=0, max=None)
    return _scaled(th.flash(feed.zs, P=P, H=H), feed.F)


def _flows(feed: Any) -> bool:
    from ..adapters.reference import _ZERO_FLOW

    return feed.F > _ZERO_FLOW


def _molar_mass(th: Any, zs: list[float]) -> float:
    return sum(z * m for z, m in zip(zs, th.constants.MWs)) / 1000


def _table(rows: Any, needed: tuple[str, ...], code: str) -> list[dict[str, Any]]:
    if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) and all(isinstance(r.get(k), (int, float)) for k in needed) for r in rows):
        raise Problem(code)
    return [{k: v for k, v in r.items() if v is not None} for r in rows]


# ---------------------------------------------------------------------- pump (T461)

def rated_pump(u, v, inlets, outs, th, fs):
    from ..pumps import PumpCurve

    feed = inlets["in"]
    curve_of = _pump_curve(v["curve"])
    if not _flows(feed):
        return {"out": feed}, {"power": q(0.0, "W")}
    if (feed.VF or 0.0) > 1e-9:
        raise Problem("pump_vapor_inlet", vapor_fraction=round(feed.VF, 4))
    volume = th.liquid_volume(feed.zs, feed.T, feed.P)
    rho = _molar_mass(th, feed.zs) / volume
    flow = feed.F * volume / v["pumps_parallel"]
    speed, issues = v["speed_ratio"], []
    if v["pressure"] is not None:
        if v["pressure"] <= feed.P:
            raise Problem("out_of_range", spec="pressure", min=feed.P, max=None)
        speed = _pump_speed(v["curve"], flow, (v["pressure"] - feed.P) / (rho * G) / v["pumps_series"])
    curve = curve_of if speed == 1 else PumpCurve(v["curve"], speed)
    low, high = curve.range
    if not low * (1 - 1e-9) <= flow <= high * (1 + 1e-9):
        raise Problem("curve_flow_range", flow=float(f"{flow * 3600:.4g}"), low=float(f"{low * 3600:.4g}"), high=float(f"{high * 3600:.4g}"))
    flow = min(max(flow, low), high)
    head = curve.head(flow)
    P = feed.P + rho * G * head * v["pumps_series"]
    eta = curve.efficiency(flow) if curve.efficiency is not None else None
    if eta is None:
        eta = v["efficiency"]
        if eta is None:
            raise Problem("curve_efficiency")
    power = feed.F * volume * (P - feed.P) / eta
    results = {"power": q(power, "W"), "pressure_increase": q(P - feed.P, "Pa"), "speed_ratio": q(speed, "1"), "efficiency": q(eta, "1"), "pump_head": q(head, "m"), "flow_per_pump": q(flow, "m3/s")}
    if curve.efficiency is not None:
        best = max((low + (high - low) * k / 200 for k in range(201)), key=lambda x: curve.efficiency(x) or 0.0)
        results["best_flow_share"] = q(flow / best, "1")
        if not 0.7 <= flow / best <= 1.2:
            issues.append(warning("pump_off_best_point", u.id, percent=round(100 * flow / best)))
    try:
        available = (feed.P - float(th.flash_raw(feed.zs, T=feed.T, VF=0.0).P)) / (rho * G)
        results["npsh_available"] = q(available, "m")
    except Exception:  # noqa: BLE001 — above the critical temperature of a light component there is no bubble point
        available = None
    needed = curve.npsh(flow) if curve.npsh is not None else None
    if needed is not None:
        results["npsh_required"] = q(needed, "m")
        if available is not None and available < needed:
            issues.append(warning("rated_pump_cavitation", u.id, available=round(available, 2), needed=round(needed, 2)))
    out = _state(th, feed, P, feed.H + power / feed.F)
    return {"out": out}, {**results, "temperature": q(out.T, "K"), WARNINGS: issues}


def _pump_curve(rows: Any):
    from ..pumps import PumpCurve

    try:
        return PumpCurve(_table(rows, ("flow", "head"), "pump_curve_points"))
    except DiagramError as exc:
        raise Problem(exc.code, **exc.params) from exc


def _pump_speed(rows: Any, flow: float, head: float) -> float:
    """Lowest speed at which the curve gives the head at the flow."""
    from scipy.optimize import brentq

    curve = _pump_curve(rows)
    low, high = curve.range
    first, last = max(0.2, flow / high), min(2.0, flow / low if low > 0 else 2.0)
    gap = lambda r: r * r * curve.head(min(max(flow / r, low), high)) - head  # noqa: E731
    if first >= last:
        raise Problem("curve_no_speed")
    grid = [first + (last - first) * k / 200 for k in range(201)]
    for a, b in zip(grid, grid[1:]):
        if gap(a) == 0:
            return a
        if gap(a) < 0 <= gap(b):
            return float(brentq(gap, a, b, xtol=1e-13, rtol=1e-14))
    raise Problem("curve_no_speed")


# ---------------------------------------------------------------------- compressor (T462)

def rated_compressor(u, v, inlets, outs, th, fs):
    from ..compressor_map import _Gas, _calculate

    feed = inlets["in"]
    rows = _table(v["map"], ("speed", "flow", "head", "efficiency"), "compressor_map_points")
    speeds = sorted({r["speed"] for r in rows})
    lines = [{"speed": n, "points": [r for r in rows if r["speed"] == n]} for n in speeds]
    if not _flows(feed):
        return {"out": feed}, {"power": q(0.0, "W")}
    if (feed.VF if feed.VF is not None else 1.0) < 1 - 1e-9:
        raise Problem("compressor_liquid_inlet", vapor_fraction=round(feed.VF or 0.0, 4))
    reference = None
    if v["map_temperature"] is not None or v["map_molar_mass"] is not None:
        if v["map_temperature"] is None or v["map_molar_mass"] is None:
            raise Problem("compressor_map_gas_data")
        reference = {"temperature": v["map_temperature"], "molar_mass": v["map_molar_mass"], "compressibility": v["map_compressibility"]}
    request = {"type": "rate", "speed": v["speed"]} if v["speed"] is not None else {"type": "speed", "pressure": v["pressure"]}
    try:
        gas = _Gas(th, feed.zs, feed.T, feed.P, u.id)
        found = _calculate(gas, feed.F * gas.M, u.id, {**request, "lines": lines, **({"reference": reference} if reference else {})})
    except DiagramError as exc:
        raise Problem(exc.code, **exc.params) from exc
    failed = next((i for i in found["issues"] if i.severity.value == "error"), None)
    if failed:
        raise Problem(failed.code, **{k: x for k, x in failed.params.items() if k != "stream"})
    got = {k: x["value"] for k, x in found["values"].items()}
    P = v["pressure"] if v["pressure"] is not None else got["discharge_pressure"]
    rise = got["head"] / got["efficiency"] * gas.M  # J/mol of the gas that goes through
    out = _state(th, feed, P, feed.H + rise)
    recycle = got.get("recycle_flow", 0.0)
    issues = [warning(i.code, u.id) for i in found["issues"]]
    return {"out": out}, {
        "power": q(got["power"], "W"), "duty": q(-(got["power"] - feed.F * rise), "W"), "pressure_increase": q(P - feed.P, "Pa"), "temperature": q(out.T, "K"), "speed": q(got["speed"], "1"),
        "efficiency": q(got["efficiency"], "1"), "polytropic_head": q(got["head"], "J/kg"), "inlet_flow": q(got["flow"], "m3/s"), "surge_flow": q(got["surge_flow"], "m3/s"), "choke_flow": q(got["choke_flow"], "m3/s"),
        "surge_margin": q(got["surge_margin"], "1"), "recycle_flow": q(recycle, "m3/s"), WARNINGS: issues}


# ---------------------------------------------------------------------- control valve (T467, T468)

def opening_of(share: float, kind: str, rangeability: float) -> float:
    """Travel for a share of the full flow coefficient."""
    if kind == "linear":
        return (share - 1 / rangeability) / (1 - 1 / rangeability)
    return 1 + math.log(share) / math.log(rangeability)


def share_of(opening: float, kind: str, rangeability: float) -> float:
    if kind == "linear":
        return 1 / rangeability + (1 - 1 / rangeability) * opening
    return rangeability ** (opening - 1)


def rated_valve(u, v, inlets, outs, th, fs):
    from fluids.constants import R
    from fluids.control_valve import N18, FF_critical_pressure_ratio_l, cavitation_index, size_control_valve_g, size_control_valve_l
    from scipy.optimize import brentq

    from ..adapters.reference import _supercritical

    feed, issues = inlets["in"], []
    if not _flows(feed):
        return {"out": feed if v["pressure"] is None else type(feed)(**{**feed.__dict__, "P": v["pressure"]})}, {}
    vapor = feed.VF if feed.VF is not None else 1.0
    if 1e-8 < vapor < 1 - 1e-8:
        raise Problem("rated_valve_two_phase")
    state = th.flash_raw(feed.zs, T=feed.T, P=feed.P)
    fl, D, d = v["valve_fl"], v["valve_diameter"] or v["valve_size"], v["valve_size"]
    common = dict(P1=feed.P, D1=D, D2=D, d=d, FL=fl, Fd=v["valve_fd"], full_output=True)
    results: dict[str, Any] = {}
    if vapor <= 1e-8:
        liquid = state.liquid0
        try:
            boil = float(th.flash_raw(feed.zs, T=feed.T, VF=0.0).P)
        except Exception:  # noqa: BLE001 — no bubble point: nothing can flash
            boil = 0.0
        critical = sum(z * P for z, P in zip(feed.zs, th.constants.Pcs))
        if sum(z > 1e-6 for z in feed.zs) > 1:
            issues.append(note("rated_valve_mixture", u.id))
        volume = th.liquid_volume(feed.zs, feed.T, feed.P)
        choke = feed.P - fl**2 * (feed.P - FF_critical_pressure_ratio_l(min(boil, critical), critical) * boil)
        results["choked_drop"] = q(feed.P - choke, "Pa")
        size = lambda P2: size_control_valve_l(rho=_molar_mass(th, feed.zs) / volume, Psat=boil, Pc=critical, mu=liquid.mu(), P2=P2, Q=feed.F * volume, **common)  # noqa: E731
    else:
        gas = state.liquid0 if _supercritical(state) else state.gas
        gamma = gas.Cp() / gas.Cv()
        choke = feed.P * (1 - gamma / 1.4 * v["valve_xt"])
        results["choked_drop"] = q(feed.P - choke, "Pa")
        size = lambda P2: size_control_valve_g(T=feed.T, MW=gas.MW(), mu=gas.mu(), gamma=gamma, Z=gas.Z(), P2=P2, Q=feed.F * R * 273.15 / 101325, xT=v["valve_xt"], **common)  # noqa: E731
    full, kind, span = v["valve_kv_full"], v["characteristic"], v["rangeability"]

    def needed(P2: float) -> float:
        return float(size(P2)["Kv"]) / 3600

    if v["opening"] is not None:
        kv = full * share_of(v["opening"], kind, span)
        floor = max(choke, 1e-3 * feed.P)
        least = needed(floor)
        if kv < least:
            raise Problem("rated_valve_small", percent=round(100 * kv / least, 1))
        gap = lambda P2: needed(P2) / kv - 1  # noqa: E731
        top = feed.P * (1 - 1e-9)
        P = float(brentq(gap, floor, top, xtol=1e-6 * feed.P * 1e-3, rtol=1e-12)) if gap(top) > 0 else feed.P
        opening = v["opening"]
    else:
        P = v["pressure"] if v["pressure"] is not None else feed.P - v["pressure_drop"]
        if not 0 < P < feed.P:
            raise Problem("rated_valve_pressure")
        kv = needed(P)
        opening = opening_of(kv / full, kind, span)
        if opening > 1:
            issues.append(warning("rated_valve_full_open", u.id, percent=round(100 * kv / full)))
        elif opening < 0.1:
            issues.append(warning("rated_valve_nearly_shut", u.id, percent=max(round(100 * opening), 0)))
    drop = feed.P - P
    if P < choke:
        issues.append(warning("rated_valve_choked", u.id))
    if vapor <= 1e-8 and drop > 0:
        sigma = cavitation_index(feed.P, P, boil)
        results["cavitation_index"] = q(sigma, "1")
        if P < boil:
            issues.append(warning("rated_valve_flashing", u.id))
        elif v["cavitation_limit"] is not None and sigma < v["cavitation_limit"]:
            issues.append(warning("rated_valve_cavitation", u.id, index=round(sigma, 2), limit=v["cavitation_limit"]))
    if kv * 3600 / (N18 * (d * 1000) ** 2) > _KV_IEC:
        issues.append(warning("rated_valve_relative_capacity", u.id))
    out = _state(th, feed, P, feed.H)
    return {"out": out}, {**results, "valve_kv": q(kv, "m3/s"), "opening": q(opening, "1"), "pressure_drop": q(drop, "Pa"), "temperature": q(out.T, "K"), "vapor_fraction": q(out.VF or 0.0, "1"), WARNINGS: issues}


# ---------------------------------------------------------------------- header with lines (T460)

def line_manifold(u, v, inlets, outs, th, fs):
    from scipy.optimize import brentq

    from ..adapters.reference import _ZERO_FLOW, _empty, _scaled
    from ..calc.pressure_network import Fluid, Pipe

    feeds = [f for f in inlets.values() if f.F > _ZERO_FLOW]
    ends = {port: v[f"end_pressure_{port}"] for port in outs}
    for port, P in ends.items():
        for name in ("end_pressure", "line_length", "line_diameter"):
            if v[f"{name}_{port}"] is None:
                raise Problem("missing_spec", spec=f"{name}_{port}")
    if not feeds:
        T = min(f.T for f in inlets.values())
        return {port: _empty(T, P) for port, P in ends.items()}, {}
    total, top = sum(f.F for f in feeds), min(f.P for f in feeds)
    zs = [sum(f.F * f.zs[i] for f in feeds) / total for i in range(len(th.ids))]
    H = sum(f.F * f.H for f in feeds) / total
    if top <= min(ends.values()):
        raise Problem("manifold_pressure", needed="", given=round(top / 1000))
    mass = total * _molar_mass(th, zs)
    mixed = th.flash(zs, P=top, H=H)
    fluid = Fluid(th, zs, mixed.T, 0.5 * min(ends.values()), top)
    pipes = {port: Pipe({"length": v[f"line_length_{port}"], "diameter": v[f"line_diameter_{port}"], "roughness": v["line_roughness"], "loss_coefficient": v[f"line_loss_{port}"], "flow_direction": "one_way"},
                        fluid, "Beggs-Brill", 10, v[f"line_rise_{port}"], 0.0) for port in outs}

    def through(port: str, P: float) -> float:
        """Mass flow of a line from the header at P."""
        pipe, end = pipes[port], ends[port]
        gap = lambda m: pipe.residual(P, end, m)  # noqa: E731
        if gap(1e-9 * pipe.start) <= 0:
            return 0.0
        high = pipe.start
        while gap(high) > 0:
            high *= 2
        return float(brentq(gap, 1e-9 * pipe.start, high, rtol=1e-13, xtol=1e-14 * pipe.start))

    surplus = lambda P: sum(through(port, P) for port in outs) / mass - 1  # noqa: E731
    if surplus(top) < 0:
        raise Problem("manifold_pressure", needed=round(100 * (1 + surplus(top))), given=round(top / 1000))
    header = float(brentq(surplus, min(ends.values()), top, xtol=1e-7 * top, rtol=1e-13)) if surplus(top) > 0 else top
    flows = {port: through(port, header) for port in outs}
    scale, outlets, results, issues = sum(flows.values()), {}, {}, []
    for port, m in flows.items():
        share, pipe = m / scale, pipes[port]
        if m == 0:
            outlets[port] = _empty(mixed.T, ends[port])
            issues.append(warning("manifold_line_shut", u.id, port=port))
        else:
            outlets[port] = _scaled(th.flash(zs, P=ends[port], H=H), share * total)
            speed = m / pipe.area / fluid.density(ends[port])
            if fluid.kind == "gas" and speed * math.sqrt(max(float(fluid.slope(ends[port])), 0.0)) > 1:
                raise Problem("network_choked", line=port)
            results[f"line_velocity_{port}"] = q(speed, "m/s")
        results[f"split_{port}"] = q(share, "1")
    return outlets, {"header_pressure": q(header, "Pa"), "throttled_pressure": q(top - header, "Pa"), "temperature": q(mixed.T, "K"), **results, WARNINGS: issues}
