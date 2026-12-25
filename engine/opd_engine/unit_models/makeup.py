"""Solvent of a loop kept at its circulation and strength (T1281).

solvent_makeup
    An absorber and its regenerator lose solvent with the gases that leave. How much is a result, so a fresh feed of a fixed amount would let the loop
    fill or run dry. This unit takes the returning solvent, compares its solvent (such as water) and its absorbent (such as an amine or a glycol) with
    the wanted mass flow of both together and the wanted share of the absorbent, and draws the difference from the stream at `makeup`:

        F_makeup,i = max(0, w_i m / M_i − F_in,i)          for the two components; all others pass

    The stream at `makeup` comes straight from a feed. Its temperature and pressure hold; its flow and composition are results. When more comes back
    than wanted, as water that condensed from a wet gas, the surplus leaves by `bleed`.
"""

from __future__ import annotations

from typing import Any

from ..calc.core import q
from . import INLETS


def verify(u: Any, ins: dict[str, str], outs: dict[str, str]) -> list[tuple[str, dict[str, Any]]]:
    return [("makeup_components", {})] if u.options.get("solvent") == u.options.get("absorbent") else []


def solvent_makeup(u, v, inlets, outs, th, fs):
    from ..adapters.reference import _State, _empty

    feed, fresh = inlets["in"], inlets["makeup"]
    flows = [feed.F * z for z in feed.zs] if feed.F > 0 else [0.0] * len(th.ids)
    share = v["absorbent_fraction"]
    wanted = {th.ids.index(v["solvent"]): 1 - share, th.ids.index(v["absorbent"]): share}
    P = min(feed.P, fresh.P) if feed.F > 0 else fresh.P
    added, surplus = [0.0] * len(flows), [0.0] * len(flows)
    for k, w in wanted.items():
        missing = w * v["solvent_mass_flow"] / (th.constants.MWs[k] / 1000) - flows[k]
        added[k], surplus[k] = max(missing, 0.0), max(-missing, 0.0)

    def stream(amounts: list[float], T: float, p: float) -> Any:
        total = sum(amounts)
        if total <= 1e-12:
            return _empty(T, p)
        zs = [a / total for a in amounts]
        found = th.flash(zs, T=T, P=p)
        return _State(T=T, P=p, F=total, zs=zs, H=found.H, VF=found.VF)

    drawn = stream(added, fresh.T, fresh.P)
    bleed = stream(surplus, feed.T, P)
    out = [f + a - s for f, a, s in zip(flows, added, surplus)]
    total = sum(out)
    zs = [a / total for a in out]
    enthalpy = sum(s.F * s.H * sign for s, sign in ((feed, 1), (drawn, 1), (bleed, -1)) if s.F > 0) / total
    mixed = th.flash(zs, P=P, H=enthalpy)
    outlets = {"out": _State(T=mixed.T, P=P, F=total, zs=zs, H=enthalpy, VF=mixed.VF), "bleed": bleed}
    solvent, absorbent = wanted
    mass = [a * th.constants.MWs[k] / 1000 for k, a in enumerate(out)]
    results = {"makeup_solvent": q(added[solvent], "mol/s"), "makeup_absorbent": q(added[absorbent], "mol/s"), "surplus_flow": q(sum(surplus), "mol/s"),
               "absorbent_strength": q(mass[absorbent] / (mass[solvent] + mass[absorbent]), "1"), "temperature": q(mixed.T, "K")}
    return outlets, {**results, INLETS: {"makeup": drawn}}
