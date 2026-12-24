"""Multiple-effect evaporator on the flowsheet (T432).

The effects are those of `opd_engine.evaporator` (T157): mass and energy balances of each effect solved
together, equal areas, steam from IAPWS-IF97. `solvent` is the water of the flowsheet; all other components
are the solute and stay in the liquid. The solution's heat capacity and its boiling-point rise come from the
property package, or the rise at the product's strength is given and taken in proportion to the solute.
The heat-transfer coefficients go in equal steps from the first to the last effect.

Outlets: the concentrate at the boiling point of the effect it leaves; the vapour of the last effect; and the
condensate of the other vapours, saturated liquid at the pressure of each and mixed at the last pressure.
Heating steam is a utility. `duty` closes the energy balance with the property package's enthalpies; `steam_duty`
is the train's own figure with steam-table latent heats, and a difference above 10 % is reported.
"""

from __future__ import annotations

from typing import Any

from ..calc.core import Problem, warning
from ..diagrams import DiagramError
from . import WARNINGS

_WATER = "7732-18-5"
_VOLATILE = 150.0  # K above water: with less the solute would leave with the vapour


def _solution(th, k: int, others: list[float], low: float, high: float, P: float) -> tuple[list[float], list[float]]:
    """(cp = a + b x, rise = a1 x + a2 x²) of the solution between two solute mass fractions."""
    mw = [m / 1000 for m in th.constants.MWs]
    solute = sum(n * m for n, m in zip(others, mw))
    water_T = th.flash(_pure(len(mw), k), P=P, VF=0.0).T

    def at(x: float) -> tuple[float, float]:
        flows = [n / solute * x for n in others]
        flows[k] = (1 - x) / mw[k]
        total = sum(flows)
        zs = [f / total for f in flows]
        T = th.flash(zs, P=P, VF=0.0).T
        a, b = th.flash(zs, P=P * 1.5, T=T - 20.0), th.flash(zs, P=P * 1.5, T=T - 5.0)
        return (b.H - a.H) / 15.0 * total, max(T - water_T, 0.0)

    (cp1, _), (cp2, _) = at(max(low, 1e-3)), at(high)
    slope = (cp2 - cp1) / (high - max(low, 1e-3))
    mid = high / 2
    r_mid, r_high = at(mid)[1], at(high)[1]
    a2 = (r_high - 2 * r_mid) / (high**2 - 2 * mid**2)
    return [cp1 - slope * max(low, 1e-3), slope], [r_high / high - a2 * high, a2]


def _pure(n: int, k: int) -> list[float]:
    return [1.0 if i == k else 0.0 for i in range(n)]


def multi_effect_evaporator(u, v: dict[str, Any], inlets, outs, th, fs):
    from chemicals import Tb

    from ..adapters.reference import _empty, _q, _scaled, _ZERO_FLOW
    from ..evaporator import _calculate

    feed, k = inlets["in"], th.ids.index(v["solvent"])
    if th.cas[k] != _WATER:
        raise Problem("evaporator_solvent")
    if feed.F <= _ZERO_FLOW or not 0 < feed.zs[k] < 1:
        raise Problem("evaporator_feed")
    issues = []
    for i, cas in enumerate(th.cas):
        boiling = Tb(cas) if i != k and feed.zs[i] > 0 else None
        if boiling is not None and boiling < 373.15 + _VOLATILE:
            raise Problem("evaporator_volatile", component=th.ids[i])
    mw = [m / 1000 for m in th.constants.MWs]
    amounts = [feed.F * z for z in feed.zs]
    others = [0.0 if i == k else n for i, n in enumerate(amounts)]
    mass, solute = sum(n * m for n, m in zip(amounts, mw)), sum(n * m for n, m in zip(others, mw))
    x_feed, n = solute / mass, int(v["effects"])
    target = v["product_fraction"]
    if target is not None and target <= x_feed:
        raise Problem("evaporator_product")
    if n > 1 and "condensate" not in outs:
        raise Problem("unconnected_port", port="condensate")
    first, last = v["first_coefficient"], v["last_coefficient"]

    def run(strength: float) -> dict[str, Any]:
        """The train with the solution's properties fitted between the feed and this strength."""
        cp, rise = _solution(th, k, others, x_feed, strength, v["last_pressure"])
        if v["boiling_point_rise"] is not None:
            rise = [v["boiling_point_rise"] / strength]
        return _calculate({
            "arrangement": v["arrangement"], "feed": {"mass_flow": mass, "temperature": feed.T, "solute_fraction": x_feed},
            "steam_pressure": v["steam_pressure"], "last_pressure": v["last_pressure"], "heat_capacity": cp, "boiling_point_rise": rise,
            "heat_transfer_coefficients": [first + (last - first) * i / max(n - 1, 1) for i in range(n)],
            **({"product_fraction": target} if target is not None else {"area": v["effect_area"]})})

    try:
        strength = target or (x_feed + 1) / 2
        for _ in range(1 if target is not None else 12):  # rating: the strength is a result
            train = run(strength)
            found = train["values"]["product_fraction"]["value"]
            done, strength = abs(found - strength) < 1e-5, found
            if done:
                break
    except DiagramError as exc:
        raise Problem(exc.code, **exc.params) from exc
    issues += train["issues"]
    effects, values = train["effects"], train["values"]
    liquid = effects[-1 if v["arrangement"] == "forward" else 0]
    water_left = values["product_flow"]["value"] - solute
    flows = [o if i != k else water_left / mw[k] for i, o in enumerate(others)]
    total = sum(flows)
    zs = [f / total for f in flows]
    concentrate = _scaled(th.flash(zs, P=liquid["pressure"]["value"], VF=0.0), total)
    water, P_last = _pure(len(mw), k), effects[-1]["pressure"]["value"]
    vapour = _scaled(th.flash(water, P=P_last, VF=1.0), effects[-1]["evaporation"]["value"] / mw[k])
    rates = [e["evaporation"]["value"] / mw[k] for e in effects[:-1]]
    if rates:
        heat = sum(r * th.flash(water, P=e["pressure"]["value"], VF=0.0).H for r, e in zip(rates, effects))
        condensate = _scaled(th.flash(water, P=P_last, H=heat / sum(rates)), sum(rates))
    else:
        condensate = _empty(vapour.T, P_last)
    out = {"concentrate": concentrate, "vapor": vapour, "condensate": condensate}
    duty = sum(s.F * s.H for s in out.values() if s.H is not None) - feed.F * feed.H
    steam_duty = effects[0]["duty"]["value"]
    if abs(duty - steam_duty) > 0.1 * steam_duty:
        issues.append(warning("evaporator_enthalpy", u.id, percent=round(100 * abs(duty / steam_duty - 1))))
    results = {"duty": _q(duty, "W"), "steam_duty": _q(steam_duty, "W"), "steam_mass_flow": values["steam"], "steam_economy": values["steam_economy"],
               "effect_area": values["area"], "total_area": values["total_area"], "evaporated_mass_flow": values["evaporation"],
               "product_fraction": values["product_fraction"], "boiling_point_rise": _q(liquid["temperature"]["value"] - liquid["saturation"]["value"], "K"),
               "first_effect_pressure": effects[0]["pressure"], "last_effect_temperature": effects[-1]["temperature"], WARNINGS: issues}
    return {port: s for port, s in out.items() if port in outs}, results
