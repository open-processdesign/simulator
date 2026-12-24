"""Isothermal equilibrium stages with specified solvent removal (T187B).

Use adapters.pitzer equilibrium and its PHREEQC data. Analytical salt flows
are formula units. Only anhydrous NaCl and KCl crystals are supported.
Evaporation is imposed, not a prediction of boiling rate or heat duty.
"""
import math

from ..adapter import Issue, Severity, Target
from ..electrolytes import SUBSTANCES
from .pitzer import MW_WATER, equilibrate
from .recycle import Edge, solve_plan

SALTS = {"7647-14-5": ("NaCl", "Halite", 0.058443),
         "7447-40-7": ("KCl", "Sylvite", 0.074551)}


def q(value, unit):
    if not math.isfinite(value):
        raise ValueError("Non-finite brine result")
    return {"value": float(value), "unit": unit}


def number(quantity, unit):
    if quantity is None or quantity.unit != unit or not math.isfinite(quantity.value):
        raise ValueError(f"Expected a finite quantity in {unit}")
    return quantity.value


def calculate(fs, ins, outs, custom):
    uid = None
    try:
        if custom or fs.study or fs.thermo.henry_components or fs.thermo.binary_parameters:
            raise ValueError("Unsupported Pitzer options")
        components = {c.cas: c.id for c in fs.components}
        if len(fs.components) != 2 or "7732-18-5" not in components or len(components.keys() & SALTS.keys()) != 1:
            raise ValueError("Select water and either sodium chloride or potassium chloride")
        cas = next(iter(components.keys() & SALTS.keys()))
        water, salt = components["7732-18-5"], components[cas]
        formula, phase, mw = SALTS[cas]
        streams, units, inventory = {}, {}, {}
        edges = [Edge(s.id, s.from_.unit, s.to.unit) for s in fs.streams]
        for block in solve_plan([u.id for u in fs.units], edges):
            uid = block.units[0]
            u = fs.unit(uid)
            src, dst = ins.get(uid, {}), outs.get(uid, {})
            if block.is_loop or u.options:
                raise ValueError("Brine loops and unit options are unsupported")
            ports = {"feed": (set(), {"out"}, set()), "product": ({"in"}, set(), set()),
                     "crystallizer": ({"in"}, {"out"}, {"temperature"}),
                     "evaporator": ({"in"}, {"out", "vapor"}, {"temperature", "water_fraction"})}
            if ports.get(u.type) != (set(src), set(dst), set(u.specs)):
                raise ValueError("Check brine unit, ports and required specs")
            if u.type == "product":
                continue
            if u.type == "feed":
                state = fs.stream(dst["out"]).state
                if not state or not state.mole_fractions or state.vapor_fraction is not None:
                    raise ValueError("Specify liquid feed flow, composition, temperature and pressure")
                T = number(state.temperature, "K")
                P = number(state.pressure, "Pa")
                flow = number(state.molar_flow, "mol/s")
                w = flow * state.mole_fractions.get(water, 0)
                n = flow * state.mole_fractions.get(salt, 0)
                if state.solids:
                    if set(state.solids) != {salt}:
                        raise ValueError("Only the selected salt can enter as crystals")
                    n += state.solids[salt].mass_flow / mw
            else:
                if src["in"] not in inventory:
                    raise ValueError("Brine stages require a liquid inlet")
                w, n, P = inventory[src["in"]]
                T = number(u.specs["temperature"], "K")
            if not (273.15 <= T <= 373.15 and P > 0 and w > 0 and n > 0):
                raise ValueError("Require positive water, salt and pressure and 273.15 to 373.15 K")
            if u.type == "evaporator":
                fraction = number(u.specs["water_fraction"], "1")
                if not 0 < fraction < 1:
                    raise ValueError("Water removal must be strictly between zero and one")
                vapor = w * fraction
                w -= vapor
                streams[dst["vapor"]] = {
                    "temperature": q(T, "K"), "pressure": q(P, "Pa"), "molar_flow": q(vapor, "mol/s"),
                    "mole_fractions": {water: 1., salt: 0.}, "vapor_fraction": q(1, "1"),
                    "mass_flow": q(vapor * MW_WATER, "kg/s")}
            sol = equilibrate({ion: n * count for ion, count in SUBSTANCES[formula].items()}, w * MW_WATER, T)
            if set(sol.solids) - {phase}:
                raise ValueError("Unexpected crystalline phase")
            solid = sol.solids.get(phase, 0.)
            dissolved = n - solid
            if not 0 <= solid <= n:
                raise ValueError("Invalid salt split")
            inventory[dst["out"]] = w, n, P
            streams[dst["out"]] = {
                "temperature": q(T, "K"), "pressure": q(P, "Pa"),
                "molar_flow": q(w + dissolved, "mol/s"), "vapor_fraction": q(0, "1"),
                "mole_fractions": {water: w / (w + dissolved), salt: dissolved / (w + dissolved)},
                "mass_flow": q(w * MW_WATER + dissolved * mw, "kg/s"),
                **({"solids": {salt: {"mass_flow": float(solid * mw)}}} if solid else {})}
            units[uid] = {"water_activity": q(math.exp(sol.ln_water), "1"),
                          "ionic_strength": q(sol.ionic_strength, "mol/kg"),
                          "crystal_flow": q(solid * mw, "kg/s")}
        return {"converged": True, "engine": "reference", "units": units, "streams": streams}, []
    except (ValueError, ArithmeticError, KeyError) as exc:
        return {}, [Issue(Severity.ERROR, "calculation_failed", "issues.calculation_failed",
                          Target("unit", uid) if uid else Target("thermo"),
                          {"target": uid or "PITZER", "detail": str(exc)})]
