"""Flowsheets of salt solutions with crystals: mixing, evaporation, cooling, filtration and recycles (T187B, T519).

Every stream holds water, dissolved salt and crystals in equilibrium at its temperature (`adapters/pitzer.py`, PHREEQC's data).
Salts are counted as formula units. The salts below share an ion and settle without water of crystallisation, so the crystals of
every salt are known from the balances. Evaporation is an input, not a prediction of the boiling rate; the vapour is pure water.

Enthalpy (J), zero for liquid water and dissolved ions at infinite dilution at 298.15 K, so that it can be added and split like mass:

- solution: excess enthalpy at 298.15 K from Pitzer's model, −R T² ∂(G/RT)/∂T, then the heat capacity of Laliberté
  (J. Chem. Eng. Data 54 (2009) 1725) from 298.15 K to T at constant composition;
- crystals: minus the heat of solution at infinite dilution at 298.15 K, from the solubility product, then their heat capacity
  (CRC Handbook of Chemistry and Physics, 298.15 K);
- vapour: liquid water at T and the heat of vaporisation (IAPWS-95).
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any

from scipy.optimize import brentq

from ..adapter import Issue, Severity, Target
from ..data.electrolytes import LALIBERTE
from ..electrolytes import SUBSTANCES
from .balance import balance_issues
from .pitzer import MW_WATER, Solution, equilibrate
from .recycle import Accelerator, Edge, solve_plan

R = 8.314462618
T0 = 298.15
LOW, HIGH = 273.15, 373.15
WATER = "7732-18-5"
# CAS number: formula, crystals, kg/mol, heat capacity of the crystals in J/(mol K)
SALTS = {"7647-14-5": ("NaCl", "Halite", 0.058443, 50.5), "7447-40-7": ("KCl", "Sylvite", 0.074551, 51.3)}
_TOLERANCE, _PASSES = 1e-10, 500

SPECS = {"feed": ((), ()), "product": ((), ()), "mixer": ((), ("pressure",)), "splitter": ((), ()), "heater": ((), ("temperature", "duty")),
         "filter": (("solids_recovery", "cake_liquid_fraction"), ()), "crystallizer": (("temperature",), ()),
         "evaporator": (("temperature", "water_fraction"), ())}  # needed and allowed; `check` knows the rest


def q(value: float, unit: str) -> dict[str, Any]:
    if not math.isfinite(value):
        raise ValueError("Non-finite brine result")
    return {"value": float(value), "unit": unit}


def number(quantity: Any, unit: str) -> float:
    if quantity is None or quantity.unit != unit or not math.isfinite(quantity.value):
        raise ValueError(f"Expected a finite quantity in {unit}")
    return quantity.value


class BrineError(ValueError):
    """A reason that the app can say in its own words."""

    def __init__(self, code: str, detail: str, **params: Any) -> None:
        super().__init__(detail)
        self.code, self.params = code, params


class Salts:
    """Properties of the salt solutions of one flowsheet, with the calls that the solvers use for a fluid (`ids`, `flash`)."""

    def __init__(self, fs: Any) -> None:
        self.ids = [c.id for c in fs.components]
        cas = [c.cas for c in fs.components]
        if cas.count(WATER) != 1 or len(cas) < 2 or len(set(cas)) < len(cas) or set(cas) - SALTS.keys() - {WATER}:
            raise BrineError("brine_components", "Select water with sodium chloride, potassium chloride or both")
        self.water = cas.index(WATER)
        self.salts = [(k, *SALTS[c]) for k, c in enumerate(cas) if c != WATER]
        self.mw = [MW_WATER if c == WATER else SALTS[c][2] for c in cas]
        self.in_loop = False
        self.solid0 = {k: self._solid_enthalpy(crystal) for k, _, crystal, _, _ in self.salts}
        self._excess: dict[tuple[float, ...], float] = {}

    @staticmethod
    def _solid_enthalpy(crystal: str) -> float:
        from ..calc.electrolyte_flash import _solid_ln_k

        d = 0.05
        return -R * T0 * T0 * (_solid_ln_k(crystal, T0 + d) - _solid_ln_k(crystal, T0 - d)) / (2 * d)

    def solution(self, flows: list[float], T: float, precipitate: bool = True) -> Solution:
        ions: dict[str, float] = {}
        for k, formula, *_ in self.salts:
            for ion, count in SUBSTANCES[formula].items():
                ions[ion] = ions.get(ion, 0.0) + count * flows[k]
        return equilibrate(ions, flows[self.water] * MW_WATER, T, precipitate=precipitate)

    def excess(self, zs: list[float]) -> float:
        """J per mol of solution at 298.15 K."""
        from ..calc.electrolyte_flash import gibbs

        if not any(zs[k] > 0 for k, *_ in self.salts):
            return 0.0
        key = tuple(zs)
        if key not in self._excess:
            if len(self._excess) > 500:
                self._excess.clear()
            s, d = self.solution(zs, T0, precipitate=False), 0.05
            self._excess[key] = -R * T0 * T0 * (gibbs(s, T0 + d) - gibbs(s, T0 - d)) / (2 * d)
        return self._excess[key]

    def warming(self, zs: list[float], T: float) -> float:
        """J per mol of solution from 298.15 K to T (Simpson's rule)."""
        from thermo.electrochem import Laliberte_heat_capacity_mix

        mass = [z * m for z, m in zip(zs, self.mw)]
        held = [(mass[k] / sum(mass), LALIBERTE[("Na+" if formula == "NaCl" else "K+", "Cl-")][2]) for k, formula, *_ in self.salts if zs[k] > 0]
        columns = [list(c) for c in zip(*(row for _, row in held))] or [[]] * 6
        cp = [Laliberte_heat_capacity_mix(T0 + (T - T0) * k / 4, [w for w, _ in held], *columns) for k in range(5)]
        return sum(mass) * (T - T0) / 12 * (cp[0] + 4 * cp[1] + 2 * cp[2] + 4 * cp[3] + cp[4])

    def enthalpy(self, zs: list[float], T: float) -> float:
        return self.excess(zs) + self.warming(zs, T)

    def crystals(self, held: dict[int, float], T: float) -> float:
        """W of crystal flows (mol/s, by component)."""
        return sum(held.get(k, 0.0) * (self.solid0[k] + cp * (T - T0)) for k, _, _, _, cp in self.salts)

    def flash(self, zs: list[float], T: float | None = None, P: float = 101325.0, H: float | None = None) -> Any:
        """The solution alone, as it is, at T or at an enthalpy."""
        from .reference import _State

        if T is None:
            first = self.excess(zs)
            T = float(brentq(lambda t: first + self.warming(zs, t) - H, LOW - 20, HIGH + 20, xtol=1e-10))
        return _State(T, P, 1.0, list(zs), self.enthalpy(zs, T), 0.0)

    def state(self, flows: list[float], T: float, P: float) -> tuple[Any, Solution | None]:
        """Solution and crystals in equilibrium from all that the stream holds (mol/s)."""
        if self.in_loop:  # a pass before the loop is full can overshoot what the converged loop keeps to
            T = min(max(T, LOW), HIGH)
        if not (LOW <= T <= HIGH and P > 0):
            raise BrineError("brine_range", f"The solution leaves 273.15 to 373.15 K: {T:.2f} K", temperature=round(T - 273.15, 1))
        if not (flows[self.water] > 0 and min(flows) >= 0):
            raise BrineError("brine_dry", "The stream holds no water")
        liquid, held, found = list(flows), {}, None
        if any(flows[k] > 0 for k, *_ in self.salts):
            found = self.solution(flows, T)
            known = {crystal: k for k, _, crystal, _, _ in self.salts}
            if found.solids.keys() - known.keys():
                raise ValueError("Unexpected crystalline phase")
            held = {known[name]: n for name, n in found.solids.items() if n > 0}
            for k, n in held.items():
                liquid[k] = max(liquid[k] - n, 0.0)
        return self.laden(liquid, held, T, P), found

    def laden(self, liquid: list[float], held: dict[int, float], T: float, P: float) -> Any:
        F = sum(liquid)
        state = self.flash([n / F for n in liquid], T=T, P=P)
        state.F = F
        state.solids = {self.ids[k]: {"mass_flow": held.get(k, 0.0) * self.mw[k]} for k, *_ in self.salts}
        return state

    def held(self, state: Any) -> dict[int, float]:
        """Crystals of a stream, mol/s."""
        solids = getattr(state, "solids", None) or {}
        return {k: solids[self.ids[k]]["mass_flow"] / self.mw[k] for k, *_ in self.salts if solids.get(self.ids[k])}

    def flows(self, state: Any) -> list[float]:
        """All that a stream holds, mol/s."""
        held = self.held(state)
        return [state.F * z + held.get(k, 0.0) for k, z in enumerate(state.zs)]

    def heat(self, state: Any) -> float:
        """Enthalpy flow with the crystals, W."""
        return state.F * state.H + self.crystals(self.held(state), state.T) if state.F > 0 else 0.0

    def settle(self, flows: list[float], H: float, P: float, near: float) -> tuple[Any, Solution | None]:
        """Equilibrium at an enthalpy flow; it rises with T."""
        size = sum(flows) * 75.0  # W/K, about the heat capacity of the stream
        off = lambda T: (self.heat(self.state(flows, T, P)[0]) - H) / size
        a = b = min(max(near, LOW), HIGH)
        first = last = off(a)
        while last * first > 0:
            a, b = b, min(max(b - 1.5 * last - math.copysign(0.05, last), LOW), HIGH)
            if a == b:
                return self.state(flows, LOW - 1 if b == LOW else HIGH + 1, P)  # not possible, or the limit within a loop
            last = off(b)
        return self.state(flows, a if first == 0 else brentq(off, a, b, xtol=1e-10, rtol=1e-14), P)

    def properties(self, state: Any) -> dict[str, Any]:
        """Results of a stream."""
        out = {"temperature": q(state.T, "K"), "pressure": q(state.P, "Pa"), "molar_flow": q(state.F, "mol/s")}
        if state.F > 0:
            out |= {"mole_fractions": dict(zip(self.ids, state.zs)), "vapor_fraction": q(state.VF, "1"),
                    "mass_flow": q(state.F * sum(z * m for z, m in zip(state.zs, self.mw)), "kg/s")}
            solids = {cid: s for cid, s in (getattr(state, "solids", None) or {}).items() if s["mass_flow"] > 0}
            if solids:
                out["solids"] = solids
        return out


def _specs(u: Any, src: dict[str, str], dst: dict[str, str]) -> None:
    if u.type not in SPECS or u.options:
        raise BrineError("brine_unit", "This unit is not available with salt solutions")
    needed, allowed = SPECS[u.type]
    given = set(u.specs)
    ports = {"feed": (set(), {"out"}), "product": ({"in"}, set()), "mixer": (set(src), {"out"}), "splitter": ({"in"}, set(dst)),
             "filter": ({"in"}, {"cake", "filtrate"}), "evaporator": ({"in"}, {"out", "vapor"})}.get(u.type, ({"in"}, {"out"}))
    fits = (set(src), set(dst)) == ports and set(needed) <= given and (u.type == "splitter" or given <= {*needed, *allowed})
    if u.type == "splitter":
        fits = fits and given <= {f"split_{p}" for p in dst} and len(given) == len(dst) - 1
    if u.type == "heater":
        fits = fits and len(given) == 1
    if not fits or (u.type == "mixer" and not src):
        raise ValueError("Check brine unit, ports and required specs")
    if "temperature" in given and not LOW <= number(u.specs["temperature"], "K") <= HIGH:
        raise BrineError("brine_range", "Require 273.15 to 373.15 K", temperature=round(u.specs["temperature"].value - 273.15, 1))
    if u.type == "evaporator" and not 0 < number(u.specs["water_fraction"], "1") < 1:
        raise ValueError("Water removal must be strictly between zero and one")
    shares = [number(u.specs[name], "1") for name in given if name.startswith("split_") or name in SPECS["filter"][0]]
    if any(not 0 <= s <= 1 for s in shares) or (u.type == "splitter" and sum(shares) > 1 + 1e-12):
        raise ValueError("Shares must lie between zero and one")


def _feed(stream: Any, th: Salts) -> tuple[Any, Solution | None]:
    state = stream.state
    if not state or not state.mole_fractions or state.vapor_fraction is not None:
        raise ValueError("Specify liquid feed flow, composition, temperature and pressure")
    T, P, F = number(state.temperature, "K"), number(state.pressure, "Pa"), number(state.molar_flow, "mol/s")
    flows = [F * state.mole_fractions.get(cid, 0.0) for cid in th.ids]
    for cid, solid in (state.solids or {}).items():
        if not solid.mass_flow:
            continue
        if cid not in th.ids or th.ids.index(cid) == th.water:
            raise ValueError("Only the selected salts can enter as crystals")
        k = th.ids.index(cid)
        flows[k] += solid.mass_flow / th.mw[k]
    return th.state(flows, T, P)


def solve_unit(u: Any, inlets: dict[str, Any], outs: dict[str, str], fs: Any, th: Salts) -> tuple[dict[str, Any], dict[str, Any]]:
    """Outlet states by port, and results. ValueError if the unit cannot be calculated."""
    from .reference import _empty, _State

    if u.type == "product":
        return {}, {}
    results: dict[str, Any] = {}
    if u.type == "feed":
        out, found = _feed(fs.stream(outs["out"]), th)
    else:
        flowing = [s for s in inlets.values() if s.F > 0]
        if any(s.VF for s in flowing):
            raise ValueError("Brine stages require a liquid inlet")
        if not flowing:
            some = next(iter(inlets.values()))
            return {port: _empty(some.T, some.P) for port in outs}, {}
        feed = flowing[0]
        spec = lambda name: number(u.specs[name], {"temperature": "K", "duty": "W", "pressure": "Pa"}.get(name, "1"))
        if u.type in ("splitter", "filter"):
            held = th.held(feed)
            liquid = [feed.F * z for z in feed.zs]
            if u.type == "splitter":
                shares = {port: spec(f"split_{port}") for port in outs if f"split_{port}" in u.specs}
                shares |= {port: max(0.0, 1 - sum(shares.values())) for port in outs if port not in shares}
                parts = {port: (s, s) for port, s in shares.items()}
                results = {f"split_{port}": q(s, "1") for port, s in shares.items()}
            else:
                wet, dry = spec("cake_liquid_fraction"), spec("solids_recovery")
                parts = {"cake": (wet, dry), "filtrate": (1 - wet, 1 - dry)}
                results = {"cake_moisture": q(_moisture(th, feed, held, wet, dry), "1")}
            out_states = {}
            for port, (wet, dry) in parts.items():
                if wet == 0 and dry * sum(held.values()) > 0:
                    raise BrineError("brine_dry_cake", "Crystals leave without any solution; let some liquid go with them")
                out_states[port] = th.laden([n * wet for n in liquid], {k: n * dry for k, n in held.items()}, feed.T, feed.P) if wet > 0 else _empty(feed.T, feed.P)
            return out_states, results
        flows = [math.fsum(n) for n in zip(*(th.flows(s) for s in flowing))]
        H, P = math.fsum(th.heat(s) for s in flowing), min(s.P for s in flowing)
        if u.type == "mixer":
            P = spec("pressure") if "pressure" in u.specs else P
            out, found = th.settle(flows, H, P, sum(s.F * s.T for s in flowing) / sum(s.F for s in flowing))
        elif "duty" in u.specs:
            out, found = th.settle(flows, H + spec("duty"), P, feed.T)
            results["duty"] = q(spec("duty"), "W")
        else:
            T, steam, vapour = spec("temperature"), 0.0, None
            if u.type == "evaporator":
                from ..calc.electrolyte_flash import vaporisation

                steam = flows[th.water] * spec("water_fraction")
                flows[th.water] -= steam
                pure = [float(k == th.water) for k in range(len(th.ids))]
                vapour = _State(T, P, steam, pure, th.enthalpy(pure, T) + vaporisation(T) * MW_WATER, 1.0)
            out, found = th.state(flows, T, P)
            results["duty"] = q(th.heat(out) + (steam * vapour.H if vapour else 0.0) - H, "W")
            if vapour:
                results |= _numbers(out, found)
                return {"out": out, "vapor": vapour}, results
    return {"out": out}, results | _numbers(out, found)


def _moisture(th: Salts, feed: Any, held: dict[int, float], wet: float, dry: float) -> float:
    """Mass fraction of solution in the wet cake."""
    liquid = wet * feed.F * sum(z * m for z, m in zip(feed.zs, th.mw))
    whole = liquid + dry * sum(n * th.mw[k] for k, n in held.items())
    return liquid / whole if whole > 0 else 0.0


def _numbers(out: Any, found: Solution | None) -> dict[str, Any]:
    return {"water_activity": q(math.exp(found.ln_water) if found else 1.0, "1"),
            "ionic_strength": q(found.ionic_strength if found else 0.0, "mol/kg"),
            "crystal_flow": q(sum(s["mass_flow"] for s in out.solids.values()), "kg/s")}


def _failure(uid: str | None, exc: Exception) -> Issue:
    if isinstance(exc, BrineError):
        return Issue(Severity.ERROR, exc.code, f"issues.{exc.code}", Target("unit", uid) if uid else Target("thermo"), {"target": uid or "PITZER", **exc.params})
    return Issue(Severity.ERROR, "calculation_failed", "issues.calculation_failed", Target("unit", uid) if uid else Target("thermo"),
                 {"target": uid or "PITZER", "detail": str(exc)})


def check(fs: Any, ins: Any, outs: Any, custom: Any) -> list[Issue]:
    """What can be seen without solving."""
    uid = None
    try:
        if custom or fs.thermo.henry_components or fs.thermo.binary_parameters:
            raise ValueError("Unsupported Pitzer options")
        th = Salts(fs)
        for u in fs.units:
            uid = u.id
            _specs(u, ins.get(uid, {}), outs.get(uid, {}))
            if u.type == "feed":
                _feed(fs.stream(outs[uid]["out"]), th)
    except (ValueError, ArithmeticError, KeyError) as exc:
        return [_failure(uid, exc)]
    return []


def _balance(fs: Any, th: Salts, states: dict[str, Any], units: dict[str, Any]) -> dict[str, Any]:
    """Like `balance.flowsheet_balance`; a salt counts with its crystals."""

    def rates(sids: list[str]) -> list[float]:
        return [math.fsum(n) for n in zip(*(th.flows(states[s]) for s in sids if states[s].F > 0))] or [0.0] * len(th.ids)

    def close(into: list[str], out: list[str], heat: float) -> dict[str, Any]:
        mass = [math.fsum(f * m for f, m in zip(rates(sids), th.mw)) for sids in (into, out)]
        energy = [math.fsum(th.heat(states[s]) for s in sids) for sids in (into, out)]
        scale = max(abs(energy[0]), abs(energy[1]), abs(heat))
        return {"mass_in": q(mass[0], "kg/s"), "mass_out": q(mass[1], "kg/s"), "mass_error": q((mass[1] - mass[0]) / mass[0] if mass[0] > 0 else 0.0, "1"),
                "heat": q(heat, "W"), "work": q(0.0, "W"), "enthalpy_in": q(energy[0], "W"), "enthalpy_out": q(energy[1], "W"),
                "energy_error": q((energy[1] - energy[0] - heat) / scale if scale > 0 else 0.0, "1")}

    kinds = {u.id: u.type for u in fs.units}
    heats = {uid: units.get(uid, {}).get("duty", {"value": 0.0})["value"] for uid, kind in kinds.items() if kind not in ("feed", "product")}
    feeds, products = [s.id for s in fs.streams if kinds[s.from_.unit] == "feed"], [s.id for s in fs.streams if kinds[s.to.unit] == "product"]
    return {"overall": close(feeds, products, math.fsum(heats.values())),
            "components": {cid: {"in": q(a, "mol/s"), "out": q(b, "mol/s"), "generated": q(0.0, "mol/s"), "error": q(b - a, "mol/s")} for cid, a, b in zip(th.ids, rates(feeds), rates(products))},
            "units": {uid: close([s.id for s in fs.streams if s.to.unit == uid], [s.id for s in fs.streams if s.from_.unit == uid], heat) for uid, heat in heats.items()}}


def calculate(fs: Any, ins: Any, outs: Any) -> tuple[dict[str, Any], list[Issue]]:
    """Unit after unit; loops by repeated passes (Wegstein). No results if an error is among the issues."""
    from .reference import _empty

    uid = None
    issues: list[Issue] = []
    try:
        th = Salts(fs)
        states: dict[str, Any] = {}
        units: dict[str, Any] = {}

        def solve(uid: str) -> None:
            inlets = {port: states[sid] for port, sid in ins.get(uid, {}).items()}
            found, units[uid] = solve_unit(fs.unit(uid), inlets, outs.get(uid, {}), fs, th)
            states.update({outs[uid][port]: state for port, state in found.items()})

        def row(state: Any) -> list[float]:
            held = th.held(state)
            liquid = [state.F * z for z in state.zs] if state.F > 0 else [0.0] * len(th.ids)
            return [*liquid, *(held.get(k, 0.0) for k, *_ in th.salts), state.T, state.P]

        def back(v: list[float]) -> Any:
            n = len(th.ids)
            if min(v) < 0 or not v[th.water] > 0:
                raise ValueError("overshot")
            return th.laden(v[:n], {k: m for (k, *_), m in zip(th.salts, v[n:])}, v[-2], v[-1])

        for block in solve_plan([u.id for u in fs.units], [Edge(s.id, s.from_.unit, s.to.unit) for s in fs.streams]):
            if not block.is_loop:
                uid = block.units[0]
                solve(uid)
                continue
            states.update({sid: _empty(T0, 101325.0) for sid in block.tears})
            accelerator, width = Accelerator(method="wegstein"), len(th.ids) + len(th.salts) + 2
            th.in_loop = True
            for count in range(1, _PASSES + 1):
                x = [v for sid in block.tears for v in row(states[sid])]
                for uid in block.units:
                    solve(uid)
                g = [v for sid in block.tears for v in row(states[sid])]
                scale = [s for k in range(0, len(g), width) for s in [max(sum(g[k:k + width - 2]), 1e-9)] * (width - 2) + g[k + width - 2:k + width]]
                residual = max(abs(a - b) / s for a, b, s in zip(x, g, scale))
                if residual <= _TOLERANCE:
                    th.in_loop = False
                    for uid in block.units:
                        solve(uid)
                    issues.append(Issue(Severity.INFO, "recycle_converged", "issues.recycle_converged", Target("stream", block.tears[0]),
                                        {"streams": block.tears, "iterations": count, "method": "wegstein", "passes": count}))
                    break
                try:
                    new = accelerator.next(x, g)
                    states.update({sid: back(new[k * width:(k + 1) * width]) for k, sid in enumerate(block.tears)})
                except (ValueError, ArithmeticError):
                    pass  # the plain pass stands
            else:
                return {}, [Issue(Severity.ERROR, "recycle_not_converged", "issues.recycle_not_converged", Target("stream", block.tears[0]),
                                  {"target": block.tears[0], "streams": block.tears, "iterations": _PASSES, "residual": float(f"{residual:.3g}")})]
        balance = _balance(fs, th, states, units)
        return {"converged": True, "engine": "reference", "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"), "balance": balance, "units": {k: v for k, v in units.items() if v},
                "streams": {sid: th.properties(state) for sid, state in states.items()}}, issues + balance_issues(balance)
    except (ValueError, ArithmeticError, KeyError) as exc:
        return {}, [_failure(uid, exc)]
