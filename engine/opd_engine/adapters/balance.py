"""Material and energy balance check of a solved flowsheet (T146).

Steady-state balances around every unit and around the whole flowsheet (e.g. Felder &
Rousseau, *Elementary Principles of Chemical Processes*, ch. 4 and 7-9):

    material:  sum(m_in) = sum(m_out)
    energy:    sum(H_in) + Q + W = sum(H_out),   H = F (H_T,P + sum z_i dHf_i)

Q is heat added and W work done on the process. The formation enthalpies make the energy
balance valid across reactors without a separate heat-of-reaction term. The check is made
from the reported streams, duties and powers, independently of how each unit was solved.
"""

from __future__ import annotations

import math
from typing import Any

from ..adapter import Issue, Severity, Target
from ..unit_models import MODELS

_MAKES_SOLIDS = {t for t, m in MODELS.items() if m.creates_solids}
_REACTORS = {"conversion_reactor", "cstr", "pfr", "equilibrium_reactor", "gibbs_reactor", "yield_reactor"} | {t for t, m in MODELS.items() if m.reaction or m.creates_solids}
#: Reported result -> sign that turns it into heat added to the process.
_HEAT = {"duty": 1.0, "condenser_duty": 1.0, "reboiler_duty": 1.0, "surroundings_duty": 1.0, "intercooling_duty": -1.0}
#: Result of a unit with its own property method: Σ F ΔH between the two methods, outlets minus inlets (T344).
METHOD_CHANGE = "method_change"
MASS_TOLERANCE = 1e-4  # relative to the mass entering
ENERGY_TOLERANCE = 1e-3  # relative to the largest energy term


def _q(value: float, unit: str) -> dict[str, Any]:
    return {"value": value, "unit": unit}


def flowsheet_balance(fs: Any, th: Any, states: dict[str, Any],
                      unit_results: dict[str, dict[str, Any]], solids: dict | None = None) -> dict[str, Any]:
    """`{"overall": {...}, "components": {...}, "units": {...}}` in SI units."""
    solids = solids or {}
    n = len(th.ids)
    molar_masses = [m / 1000 for m in th.constants.MWs]
    formation = getattr(th.constants, "Hfgs", None)
    has_formation = formation is not None and len(formation) == n and all(
        h is not None and math.isfinite(h) for h in formation)

    def rates(sids: list[str]) -> list[float]:
        return [math.fsum(states[s].F * states[s].zs[i] for s in sids if states[s].zs is not None)
                for i in range(n)]

    def solid_mass(sids: list[str], cid: str | None = None) -> float:
        return math.fsum(s["mass_flow"] for sid in sids for name, s in solids.get(sid, {}).items()
                         if cid is None or cid == name)

    def enthalpy(sids: list[str]) -> float:
        flows = rates(sids)
        sensible = math.fsum(states[s].F * states[s].H for s in sids if states[s].H is not None)
        sensible += math.fsum(s["mass_flow"] * s["specific_heat"] * (states[sid].T - 298.15)
                             for sid in sids for s in solids.get(sid, {}).values())
        return sensible + (math.fsum(f * h for f, h in zip(flows, formation)) if has_formation else 0.0)

    def close(ins: list[str], outs: list[str], heat: float, work: float, energy: bool, shift: float = 0.0) -> dict[str, Any]:
        mass_in = math.fsum(f * m for f, m in zip(rates(ins), molar_masses)) + solid_mass(ins)
        mass_out = math.fsum(f * m for f, m in zip(rates(outs), molar_masses)) + solid_mass(outs)
        entry = {"mass_in": _q(mass_in, "kg/s"), "mass_out": _q(mass_out, "kg/s"),
                 "mass_error": _q((mass_out - mass_in) / mass_in if mass_in > 0 else 0.0, "1"),
                 "heat": _q(heat, "W"), "work": _q(work, "W")}
        if energy and all("specific_heat" in s for sid in ins + outs for s in solids.get(sid, {}).values()):
            h_in, h_out = enthalpy(ins), enthalpy(outs)
            scale = max(abs(h_in), abs(h_out), abs(heat), abs(work))
            entry |= {"enthalpy_in": _q(h_in, "W"), "enthalpy_out": _q(h_out, "W"),
                      "energy_error": _q((h_out - h_in - heat - work - shift) / scale if scale > 0 else 0.0, "1")}
        return entry

    units: dict[str, dict[str, Any]] = {}
    generated = [0.0] * n
    heat_total = work_total = shift_total = 0.0
    reactors_covered = True
    for u in fs.units:
        ins = [s.id for s in fs.streams if s.to.unit == u.id and s.id in states]
        outs = [s.id for s in fs.streams if s.from_.unit == u.id and s.id in states]
        if u.type in ("feed", "product"):
            continue
        results = unit_results.get(u.id, {})
        # An exchanger's duty passes between its own streams, so it is not heat added.
        heat = 0.0 if u.type == "heat_exchanger" else math.fsum(
            sign * results[name]["value"] for name, sign in _HEAT.items() if name in results)
        work = results["power"]["value"] if "power" in results else 0.0
        if u.type == "expander":
            work = -work  # reported as power produced
        # A unit with its own property method: its streams have another enthalpy there than here.
        shift = results[METHOD_CHANGE]["value"] if METHOD_CHANGE in results else 0.0
        energy = (has_formation or u.type not in _REACTORS) and u.type not in _MAKES_SOLIDS
        reactors_covered = reactors_covered and energy
        units[u.id] = close(ins, outs, heat, work, energy, shift)
        shift_total += shift
        heat_total += heat
        work_total += work
        if u.type in _REACTORS:
            generated = [g + b - a for g, a, b in zip(generated, rates(ins), rates(outs))]

    kinds = {u.id: u.type for u in fs.units}
    feeds = [s.id for s in fs.streams if kinds[s.from_.unit] == "feed" and s.id in states]
    products = [s.id for s in fs.streams if kinds[s.to.unit] == "product" and s.id in states]
    entering, leaving = rates(feeds), rates(products)
    components = {cid: {"in": _q(a, "mol/s"), "out": _q(b, "mol/s"), "generated": _q(g, "mol/s"),
                        "error": _q(b - a - g, "mol/s")}
                  for cid, a, b, g in zip(th.ids, entering, leaving, generated)}
    result = {"overall": close(feeds, products, heat_total, work_total, reactors_covered, shift_total),
              "components": components, "units": units}
    if solids:
        result["solid_components"] = {}
        for cid in sorted({cid for part in solids.values() for cid in part}):
            a, b = solid_mass(feeds, cid), solid_mass(products, cid)
            result["solid_components"][cid] = {"in": _q(a, "kg/s"), "out": _q(b, "kg/s"),
                                               "error": _q(b - a, "kg/s")}
    return result


def balance_issues(balance: dict[str, Any]) -> list[Issue]:
    """A warning for every balance that does not close within the tolerances."""
    found = []
    entries = [(None, balance["overall"]), *balance["units"].items()]
    for uid, entry in entries:
        for kind, limit in (("mass", MASS_TOLERANCE), ("energy", ENERGY_TOLERANCE)):
            error = entry.get(f"{kind}_error", {"value": 0.0})["value"]
            if abs(error) > limit:
                code = f"{kind}_balance_open" if uid else f"{kind}_balance_open_overall"
                found.append(Issue(Severity.WARNING, code, f"issues.{code}",
                                   Target("unit", uid) if uid else None,
                                   {"target": uid, "percent": float(f"{100 * error:.3g}")}))
    return found
