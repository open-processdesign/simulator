"""Cyclic adsorption beds on the flowsheet (T453, T455).

adsorption_beds
    `beds` equal beds adsorb while `regenerating_beds` are regenerated, so each bed adsorbs for `adsorption_time` or until a component breaks
    through. The adsorption step is the fixed bed of `calc/adsorption.py` (competitive Langmuir, extended or ideal adsorbed solution, linear driving
    force, isothermal at the feed temperature). The streams are the means over a cycle in steady operation; what a bed takes up it gives back.

    Regeneration by temperature: the gas of `regeneration_in`, heated to `regeneration_temperature` during `heating_share` of the time and cold for the
    rest. The hot bed keeps the loading in equilibrium with that gas, and
    takes up what the same gas gives it while it cools. The hot gas must bring the heat of the adsorbent, the vessel and
    desorption: Q = (m c_a + C_v)(T_r − T_f) + Σ n_i ΔH_i, plus the loss; the wall and the adsorbent give their heat back to the cold gas. The heat of
    adsorption leaves with the treated gas.
    Regeneration by pressure: the bed is let down to `regeneration_pressure` and, if connected, purged with `regeneration_in`. It keeps the loading in
    equilibrium with the purge gas, or without a purge with the gas that leaves. It is filled again with treated gas, so the gas in the voids
    counts. Both products leave at one temperature; blowers and vacuum pumps are units of their own.
    Both take regeneration to equilibrium as complete, which is the best case. There is no check of the time it needs in pressure swing.
"""

from __future__ import annotations

import math

from ..calc.core import Problem, q, warning
from . import WARNINGS, carrier
from .membranes import R, _one_temperature


def adsorption_beds(u, v, inlets, outs, th, fs):
    import numpy as np

    from ..calc.adsorption import Isotherms, bed, breakthrough_time

    feed, purge = inlets["in"], inlets.get("regeneration_in")
    swing = v["regeneration"]
    nc = len(th.ids)
    P, T = feed.P, feed.T
    end = P - v["pressure_drop"]
    if purge is not None and not carrier.flowing(purge):
        purge = None
    if swing == "temperature":
        if purge is None:
            raise Problem("adsorber_no_purge")
        if v["regeneration_temperature"] is None or v["regeneration_temperature"] <= max(T, purge.T):
            raise Problem("adsorber_temperature", feed=round(T, 1))
        if v["adsorbent_heat_capacity"] is None:
            raise Problem("missing_spec", spec="adsorbent_heat_capacity")
        low, hot = v["regeneration_pressure"] or purge.P, v["regeneration_temperature"]
    else:
        if v["regeneration_pressure"] is None:
            raise Problem("missing_spec", spec="regeneration_pressure")
        low, hot = v["regeneration_pressure"], T
        if low >= end:
            raise Problem("adsorber_pressure", feed=round(end / 1e5, 3))
    if end <= 0 or (purge is not None and low > purge.P * (1 + 1e-9)):
        raise Problem("adsorber_pressure", feed=round((end if end <= 0 else purge.P) / 1e5, 3))
    if not carrier.flowing(feed):
        raise Problem("adsorber_no_feed")
    if (feed.VF if feed.VF is not None else 1.0) < 1 - 1e-6 or (purge is not None and (purge.VF if purge.VF is not None else 1.0) < 1 - 1e-6):
        raise Problem("membrane_gas")
    column = lambda name: np.array([v[name][c] for c in th.ids], float)  # noqa: E731
    capacity, heat, rate = column("adsorption_capacity"), column("adsorption_heat"), column("uptake_rate")
    if not np.any(capacity * column("adsorption_affinity") > 0):
        raise Problem("adsorption_nothing")
    missing = [c for c, a, k in zip(th.ids, capacity, rate) if a > 0 and k <= 0]
    if missing:
        raise Problem("adsorber_rate", component=missing[0])
    none = np.zeros(nc)
    iso = Isotherms(capacity, column("adsorption_affinity"), np.ones(nc), none, none, "iast" if v["mixture_rule"] == "ideal" else "extended")
    T_ref = v["isotherm_temperature"] or T
    cold, warm = iso.at(T, T_ref, heat), iso.at(hot, T_ref, heat)
    key = th.ids.index(v["key_component"])
    z = np.array(feed.zs, float)
    if z[key] <= 0 or capacity[key] <= 0:
        raise Problem("adsorber_key")
    beds, regenerating = v["beds"], v["regenerating_beds"]
    mass, flow = v["adsorbent_mass"], z * feed.F / beds
    voids = v["bed_voidage"] * mass / v["bulk_density"]
    saturated = cold.loading(z * P)
    fresh = 1.6 * mass * float(np.max(saturated[z > 0] / flow[z > 0])) + 5 * voids * P / (R * T * flow.sum())
    horizon = v["adsorption_time"] or fresh
    free = np.where(np.arange(nc) == key, 0.0, z)  # first guess of the gas that fills the bed
    if free.sum() <= 0:
        raise Problem("adsorber_no_product")
    gas = free / free.sum()
    swept = np.array(purge.zs, float) if purge is not None else None
    leaving = z.copy() if swept is None else swept
    seen: list = []
    for _ in range(60):  # the fill of the bed and, without a purge, its residual loading depend on the products
        heel = warm.loading(leaving * low)
        cooled = np.maximum(heel, cold.loading(swept * low)) if swing == "temperature" else heel
        if cooled[key] >= saturated[key] * (1 - 1e-9):
            raise Problem("adsorber_no_capacity")
        short = np.maximum(cold.loading(gas * P) - cooled, 0.0)  # taken up from the gas that brings the bed to pressure
        main = int(np.argmax(gas))
        start = cooled + np.minimum(short, short[main] * gas / gas[main])  # traces come only with that gas
        run = bed(cold, rate, flow, P, T, mass, voids, horizon, start=start, gas=gas, cells=60, steps=160)
        t = v["adsorption_time"]
        if t is None:
            t = breakthrough_time(run, key, v["outlet_limit"] if v["outlet_limit"] is not None else 0.05, z[key])
            if t is None:
                raise Problem("adsorption_not_converged")
            if t <= 0:
                raise Problem("adsorber_slips")
        out, into = run.out_at(t), t * flow
        refill = mass * (start - cooled) + run.gas * (gas - low / P * leaving)  # treated gas that brings the bed back to pressure
        product = out - refill
        if product.min() < -1e-9 * into.sum() or product.sum() <= 1e-9 * into.sum():
            raise Problem("adsorber_no_product")
        product = np.maximum(product, 0.0)
        given = into - product  # adsorbed and gas in the voids, given back per bed and cycle
        fill = out / out.sum()
        off = given / given.sum() if swept is None else swept
        change = max(float(np.abs(fill - gas).max()), float(np.abs(off - leaving).max()))
        if change < 1e-7:
            break
        mixed = _next(seen, np.concatenate((gas, leaving)), np.concatenate((fill, off)))
        gas, leaving = mixed[:nc] / mixed[:nc].sum(), mixed[nc:] / mixed[nc:].sum()
        horizon = v["adsorption_time"] or min(fresh, 1.3 * t)
    else:
        if change > 1e-5:
            raise Problem("adsorption_not_converged")
    if horizon != t:
        run = bed(cold, rate, flow, P, T, mass, voids, t, start=start, gas=gas, cells=60, steps=160)
    adsorbed = np.maximum(mass * (run.loading.mean(0) - heel), 0.0)
    cycles = beds / t  # adsorption steps per second of the whole plant
    pure, back = product * cycles, given * cycles
    back = np.maximum(back + (np.array(purge.zs) * purge.F if purge is not None else 0.0), 0.0)
    energy = carrier.heat(feed) + (carrier.heat(purge) if purge is not None else 0.0)
    issues, values = [], {}
    released = float(np.sum(adsorbed * heat)) * cycles
    ok = lambda n, P: (list(map(float, n / n.sum())), float(n.sum()), P)  # noqa: E731
    if swing == "temperature":
        span = t * regenerating / beds
        heating = v["heating_share"] * span
        bare = mass * v["adsorbent_heat_capacity"] + v["vessel_heat_capacity"]
        need = (bare * (hot - T) + float(np.sum(adsorbed * heat))) * (1 + v["heat_loss"])
        at = lambda x: carrier.state_at(th, purge.zs, purge.F, x, low)  # noqa: E731
        gives = (at(hot).H - at(T).H) * purge.F / regenerating * heating
        least = purge.F * need / gives
        if gives < need:
            raise Problem("adsorber_heat_short", needed=round(least, 3), given=round(purge.F, 3))
        heater = (at(hot).H - purge.H) * purge.F * v["heating_share"]
        lost = need * v["heat_loss"] / (1 + v["heat_loss"]) * cycles
        treated = _one_temperature(th, [ok(pure, end)], carrier.heat(carrier.state_at(th, *ok(pure, end)[:2], T, end)) + released, T)[0]
        rest = _one_temperature(th, [ok(back, low)], energy + heater - lost - carrier.heat(treated), hot)[0]
        values = {"duty": q(heater - lost, "W"), "regeneration_heat": q(heater, "W"), "bed_heat": q(need, "J"), "least_regeneration_flow": q(least, "mol/s"), "heat_use": q(need / gives, "1")}
        if treated.T - T > 10:
            issues.append(warning("adsorber_warm", u.id, rise=round(treated.T - T, 1)))
    else:
        treated, rest = _one_temperature(th, [ok(pure, end), ok(back, low)], energy, T)
        rise = float(np.sum(adsorbed * heat)) / (mass * v["adsorbent_heat_capacity"]) if v["adsorbent_heat_capacity"] else None
        if rise is not None:
            values["bed_swing"] = q(rise, "K")
            if rise > 10:
                issues.append(warning("adsorber_swing", u.id, rise=round(rise, 1)))
    caught = float(run.loading[:, key].mean() - cooled[key])
    slip = float(pure[key] / (feed.F * z[key]))
    values |= {"adsorption_time": q(t, "s"), "cycle_time": q(t * (1 + regenerating / beds), "s"), "working_capacity": q(caught, "mol/kg"), "residual_loading": q(float(cooled[key]), "mol/kg"), "saturation_loading": q(float(saturated[key]), "mol/kg"),
               "bed_use": q(caught / float(saturated[key] - cooled[key]), "1"), "key_removal": q(1 - slip, "1"), "product_yield": q(float(pure.sum() / feed.F), "1"),
               "total_adsorbent": q(mass * (beds + regenerating), "kg"), "bed_volume": q(mass / v["bulk_density"], "m3"), "temperature": q(treated.T, "K")}
    if v["bed_diameter"] is not None:
        area = math.pi / 4 * v["bed_diameter"] ** 2
        speed = feed.F / beds * R * T / P / area
        values |= {"bed_length": q(mass / v["bulk_density"] / area, "m"), "superficial_velocity": q(speed, "m/s")}
    return {"treated": treated, "regeneration_out": rest}, {**values, WARNINGS: issues}


def _next(seen: list, x, g, depth: int = 3):
    """Anderson's mixing of the last results g(x) of a fixed-point iteration, kept in `seen`."""
    import numpy as np

    seen.append((x, g))
    del seen[: -depth - 1]
    if len(seen) == 1:
        return g
    f = [b - a for a, b in seen]
    steps = np.array([f[-1] - other for other in f[:-1]]).T
    weights = np.linalg.lstsq(steps, f[-1], rcond=1e-10)[0]
    new = g - sum(w * (g - other) for w, (_, other) in zip(weights, seen[:-1]))
    return np.maximum(new, 0.0) if new.min() > -0.05 else g
