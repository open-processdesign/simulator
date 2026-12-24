"""Crystalliser on the flowsheet (T435).

The mother liquor is saturated at the outlet temperature, by a table of the solubility (kg of anhydrous solute per kg of
solvent). A hydrate of the molar-mass ratio R takes solvent with it. Solvent can be evaporated; it leaves as pure vapour at the outlet
temperature. Sizes are those of a mixed crystalliser with growth independent of size (Randolph and Larson): the mass finer
than x = L/(G τ) is 1 − e^-x (1 + x + x²/2 + x³/6). Crystals of the same name that enter are added, without growth.

Duty: the property method gives the solution before and the vapour; `crystallisation_heat` (heat set free per kg of crystals)
is the user's. The property method has no solid, so no energy balance is checked over the unit.
"""

from __future__ import annotations

import math
from typing import Any

from ..calc.core import Problem, q
from . import SOLIDS, carrier, particles


def finer(x: float) -> float:
    return 1 - math.exp(-x) * (1 + x + x * x / 2 + x**3 / 6)


def distribution(size: float) -> list[dict[str, float]]:
    """Cumulative mass by size for the characteristic length G τ."""
    limits = particles.grid(12 * size, 16)
    return [{"size": d, "passing": finer(d / size) if d < limits[-1] else 1.0} for d in limits]


def solubility(rows: Any, T: float) -> float:
    found = particles.table(rows, ("temperature", "solubility"), "solubility_table")
    if len(found) == 1:
        return found[0]["solubility"]
    if not found[0]["temperature"] - 1e-6 <= T <= found[-1]["temperature"] + 1e-6:
        raise Problem("solubility_range", low=round(found[0]["temperature"], 1), high=round(found[-1]["temperature"], 1))
    for a, b in zip(found, found[1:]):
        if T <= b["temperature"] + 1e-6:
            return a["solubility"] + (b["solubility"] - a["solubility"]) * (T - a["temperature"]) / (b["temperature"] - a["temperature"])
    return found[-1]["solubility"]


def solution_crystallizer(u, v, inlets, outs, th, fs, solids):
    from ..flowsheet_solids import _mix

    feed, seeds = inlets["in"], solids.get("in", {})
    liquid = carrier.fluid(th, feed, "liquid")
    ids, mw = th.ids, [m / 1000 for m in th.constants.MWs]
    a, w = ids.index(v["solute"]), ids.index(v["crystal_solvent"])
    if a == w:
        raise Problem("crystallizer_same")
    T, P, R = v["temperature"], v["pressure"] or feed.P, v["hydrate_ratio"]
    flows = [feed.F * z for z in feed.zs]
    solute, solvent = flows[a] * mw[a], flows[w] * mw[w]
    if solute <= 0 or solvent <= 0:
        raise Problem("crystallizer_same")
    limit = solubility(v["solubility"], T)
    vapor = v["evaporated_share"] * solvent
    surplus = solute - limit * (solvent - vapor)
    if surplus <= 0:
        raise Problem("crystallizer_unsaturated")
    slope = 1 / R - limit * (1 - 1 / R)
    crystals = surplus / slope if slope > 0 else math.inf
    if crystals > solute * R * (1 + 1e-12) or crystals * (1 - 1 / R) >= solvent - vapor:
        raise Problem("crystallizer_no_liquor")
    flows[w] -= vapor / mw[w]
    before = carrier.state_at(th, [f / sum(flows) for f in flows], sum(flows), T, P)
    flows[a] -= crystals / R / mw[a]
    flows[w] -= crystals * (1 - 1 / R) / mw[w]
    after = carrier.state_at(th, [f / sum(flows) for f in flows], sum(flows), T, P)
    pure = [1.0 if k == w else 0.0 for k in range(len(ids))]
    outlets = {"slurry": after}
    steam = 0.0
    if "vapor" in outs:
        from ..adapters.reference import _empty, _scaled

        outlets["vapor"] = _scaled(th.flash(pure, T=T, VF=1.0), vapor / mw[w]) if vapor > 0 else _empty(T, P)
        steam = carrier.heat(outlets["vapor"])
    elif vapor > 0:
        raise Problem("unconnected_port", port="vapor")
    size = v["growth_rate"] * v["residence_time"]
    made = {"mass_flow": crystals, "density": v["crystal_density"], "psd": distribution(size)}
    if v["crystal_heat_capacity"] is not None:
        made["specific_heat"] = v["crystal_heat_capacity"]
    results = {"crystal_flow": q(crystals, "kg/s"), "crystal_yield": q(crystals / R / solute, "1"), "mean_size": q(particles.passing_size(made, 0.5), "m"),
               "mother_liquor_solubility": q(limit, "1"), "evaporated_mass_flow": q(vapor, "kg/s"),
               "crystallizer_volume": q(v["residence_time"] * (crystals / v["crystal_density"] + (liquid["mass_flow"] - vapor - crystals) / liquid["density"]), "m3")}
    if v["crystallisation_heat"] is not None:
        C = carrier.capacity(seeds) or 0.0
        results["duty"] = q(carrier.heat(before) + steam - carrier.heat(feed) + C * (T - feed.T) - v["crystallisation_heat"] * crystals, "W")
    return outlets, {**results, SOLIDS: {"slurry": _mix([p for p in (seeds, {v["solute"]: made}) if p])}}
