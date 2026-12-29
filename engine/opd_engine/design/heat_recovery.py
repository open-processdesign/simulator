"""Translate a T253 exchanger network to a re-solved reference OPD candidate.

D989. The Linnhoff–Flower cascade and Papoulias–Grossmann transshipment
screen are in exchanger_network. The reference exchanger calculates
countercurrent P-H zones, including phase boundaries. Costing uses the
same utility catalogue and Turton bare-module method for both documents.
"""

from copy import deepcopy
from dataclasses import dataclass
from itertools import combinations
from math import fsum, hypot, isfinite

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..adapters.balance import ENERGY_TOLERANCE, MASS_TOLERANCE
from ..adapters.reference import ReferenceAdapter
from ..costing import BASE_CEPCI, costing
from ..exchanger_network import synthesise
from ..models import Flowsheet
from ..utilities import utilities
from .changes import _new_id

_MAX_MATCHES = 6
_ZONES = 100
_TEMP_GROUP_TOL = 1e-7
_COMPONENT_TOL = 1e-5
_STATE_KEYS = ("temperature", "pressure", "molar_flow", "mole_fractions")


class _Basis(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)

    operating_hours: float = Field(gt=0, le=366 * 24)
    capital_charge: float = Field(gt=0)
    relative_uncertainty: float = Field(gt=0)
    approach: float = Field(default=10.0, gt=0)
    cepci: float = Field(default=BASE_CEPCI, gt=0)
    heat_transfer_coefficient: float = Field(default=500.0, gt=0)


@dataclass(frozen=True)
class _Leg:
    inlet: str
    outlet: str
    side: str
    supply: float
    target: float
    duty: float

    def screen(self, uid):
        return {"id": uid, "side": self.side, "supply_temperature": self.supply,
                "target_temperature": self.target,
                "heat_capacity_flow": abs(self.duty / (self.target - self.supply))}


class _Refused(ValueError):
    pass


def _quantity(value, unit):
    return {"value": value, "unit": unit}


def _value(row, key):
    value = row.get(key)
    if not value or not isfinite(value["value"]):
        raise _Refused(f"Missing or nonfinite {key}")
    return value["value"]


def _legs(doc):
    results = doc["results"]
    candidates, excluded = {}, []
    incoming, outgoing = {}, {}
    for stream in doc["streams"]:
        incoming.setdefault(stream["to"]["unit"], []).append(stream["id"])
        outgoing.setdefault(stream["from"]["unit"], []).append(stream["id"])
    for unit in doc["units"]:
        uid = unit["id"]
        if unit["type"] != "heater":
            continue
        duty = _value(results["units"].get(uid, {}), "duty")
        if abs(duty) <= 1.0:
            continue
        if (set(unit.get("specs") or {}) - {"temperature", "pressure", "pressure_drop"}
                or "temperature" not in unit["specs"] or unit.get("options") or unit.get("thermo")
                or len(incoming.get(uid, [])) != 1 or len(outgoing.get(uid, [])) != 1):
            excluded.append({"unit": uid, "reason": "Requires a standard fixed-temperature heater with one inlet and outlet"})
            continue
        inlet, outlet = incoming[uid][0], outgoing[uid][0]
        start, end = (results["streams"][sid] for sid in (inlet, outlet))
        supply, target = (_value(state, "temperature") for state in (start, end))
        if ((target - supply) * duty <= 0 or start.get("solids") or end.get("solids")
                or _value(start, "molar_flow") <= 0):
            excluded.append({"unit": uid, "reason": "Isothermal, temperature/duty sign mismatch, solids or zero flow"})
            continue
        side = "cold" if duty > 0 else "hot"
        candidates[uid] = _Leg(inlet, outlet, side, supply, target, duty)
    return candidates, excluded


def _banks(rows, leg):
    """Group series and identical-span parallel branches in process flow order."""
    side = leg.side
    rows = sorted(rows, key=lambda item: item[1][f"{side}_in"], reverse=side == "hot")
    banks = []
    boundary = leg.supply
    for index, row in rows:
        start, end = (row[f"{side}_{port}"] for port in ("in", "out"))
        if banks and all(abs(a - b) <= _TEMP_GROUP_TOL for a, b in zip(banks[-1][:2], (start, end))):
            banks[-1][2].append((index, row))
        elif abs(start - boundary) <= _TEMP_GROUP_TOL:
            banks.append((start, end, [(index, row)]))
            boundary = end
        else:
            raise _Refused(f"Overlapping or disconnected {side} intervals on stream {leg.inlet}")
    if abs(boundary - leg.target) > _TEMP_GROUP_TOL:
        raise _Refused(f"Incomplete temperature path on stream {leg.inlet}")
    return banks


def _state_guess(state, *, temperature=None, fraction=1.0):
    guess = {key: deepcopy(state[key]) for key in _STATE_KEYS if state.get(key) is not None}
    if temperature is not None:
        guess["temperature"] = _quantity(temperature, "K")
        guess["molar_flow"]["value"] *= fraction
    return guess


def _build(baseline, legs, rows, selected):
    doc = deepcopy(baseline)
    results = doc.pop("results")
    streams = {s["id"]: s for s in doc["streams"]}
    unit_ids = {u["id"] for u in doc["units"]}
    stream_ids = set(streams)

    def unit(prefix, kind, specs=None, options=None):
        uid = _new_id(prefix, unit_ids)
        unit_ids.add(uid)
        doc["units"].append({"id": uid, "type": kind, "specs": specs or {}, "options": options or {}})
        return uid

    def wire(upstream, target, state, temperature, fraction=1.0):
        downstream = {"unit": target[0], "port": target[1]}
        if isinstance(upstream, dict):
            upstream["to"] = downstream
            return
        sid = _new_id("HR-stream-", stream_ids)
        stream_ids.add(sid)
        doc["streams"].append({"id": sid, "from": {"unit": upstream[0], "port": upstream[1]},
                               "to": downstream, "state": _state_guess(
                                   state, temperature=temperature, fraction=fraction)})

    for sid, stream in streams.items():
        solved = results["streams"].get(sid)
        if solved and not stream.get("state") and not solved.get("solids"):
            stream["state"] = _state_guess(solved)

    exchangers = {
        index: unit("HR-exchanger-", "heat_exchanger", {"duty": _quantity(rows[index]["duty"] * factor, "W")},
                    {"zones": _ZONES})
        for index, factor in selected.items()
    }
    intermediate = {}
    for uid, leg in legs.items():
        relevant = [(i, r) for i, r in enumerate(rows) if r[leg.side] == uid]
        if not any(i in selected for i, _ in relevant):
            continue
        banks = _banks(relevant, leg)
        while banks and not any(i in selected for i, _ in banks[-1][2]):
            banks.pop()  # the original temperature trim supplies the entire tail
        state = results["streams"][leg.inlet]
        upstream = streams[leg.inlet]
        temperature = leg.supply
        for start, end, entries in banks:
            total = fsum(row["duty"] for _, row in entries)
            split = join = None
            if len(entries) > 1:
                split = unit("HR-split-", "splitter", {
                    f"split_out{n}": _quantity(row["duty"] / total, "1")
                    for n, (_, row) in enumerate(entries[:-1], 1)
                })
                join = unit("HR-mixer-", "mixer")
                wire(upstream, (split, "in"), state, temperature)
            for n, (index, row) in enumerate(entries, 1):
                fraction = row["duty"] / total
                if index in selected:
                    block, prefix = exchangers[index], f"{leg.side}_"
                else:
                    signed_duty = row["duty"] if leg.side == "cold" else -row["duty"]
                    block = unit("HR-utility-", "heater", {"duty": _quantity(signed_duty, "W")})
                    intermediate[block] = uid
                    prefix = ""
                source = (split, f"out{n}") if split else upstream
                wire(source, (block, f"{prefix}in"), state, start, fraction)
                outlet = (block, f"{prefix}out")
                if join:
                    wire(outlet, (join, f"in{n}"), state, end, fraction)
            upstream = (join, "out") if join else outlet
            temperature = end
        wire(upstream, (uid, "in"), state, temperature)
    return doc, exchangers, intermediate


def _balance(results):
    report = results.get("balance") or {}
    if not report.get("overall") or not report.get("components"):
        raise _Refused("Missing material and energy balances")
    checks = [report["overall"], *report["units"].values()]
    errors = {"mass": max(abs(_value(row, "mass_error")) for row in checks),
              "energy": max(abs(_value(row, "energy_error")) for row in checks),
              "component_mol_s": max(abs(_value(row, "error")) for row in report["components"].values())}
    if (errors["mass"] > MASS_TOLERANCE or errors["energy"] > ENERGY_TOLERANCE
            or errors["component_mol_s"] > _COMPONENT_TOL):
        raise _Refused(f"Balance limits exceeded: {errors}")
    return errors


def _compare_states(before, after, ids):
    maxima = dict.fromkeys(("temperature", "pressure", "vapor_fraction", "component_mol_s"), 0.0)
    for sid in sorted(ids):
        a, b = before["streams"][sid], after["streams"][sid]
        for key, limit in (("temperature", 0.05), ("pressure", 1.0), ("vapor_fraction", 1e-5)):
            delta = abs(_value(a, key) - _value(b, key))
            maxima[key] = max(maxima[key], delta)
            if delta > limit:
                raise _Refused(f"{sid} changed {key}")
        fa, fb = _value(a, "molar_flow"), _value(b, "molar_flow")
        za, zb = a["mole_fractions"] or {}, b["mole_fractions"] or {}
        for component in za.keys() | zb.keys():
            aa, bb = fa * za.get(component, 0), fb * zb.get(component, 0)
            maxima["component_mol_s"] = max(maxima["component_mol_s"], abs(aa - bb))
            if abs(aa - bb) > _COMPONENT_TOL + 1e-6 * max(abs(aa), abs(bb)):
                raise _Refused(f"{sid} changed {component} flow")
    return maxima


def _trial(baseline, legs, rows, selected, basis, endpoints):
    doc, exchangers, intermediate = _build(baseline, legs, rows, selected)
    simulation = ReferenceAdapter().simulate(doc)
    if not simulation.converged:
        raise _Refused("Flowsheet solve failed: " + ", ".join(
            i.code for i in simulation.issues if i.severity == "error"))
    solved = simulation.document
    results = solved["results"]
    profiles, matches = results["profiles"], []
    for index, uid in exchangers.items():
        unit = results["units"][uid]
        profile = profiles[uid]["series"]
        hot = profile["hot_temperature"]["values"]
        cold = profile["cold_temperature"]["values"]
        approach = _value(unit, "minimum_approach")
        if approach < basis.approach - 0.01:
            raise _Refused(f"Match {index + 1} internal approach {approach:.4g} K is below {basis.approach:g} K")
        matches.append({"match": index + 1, "unit": uid, "hot": rows[index]["hot"], "cold": rows[index]["cold"],
                        "duty": _value(unit, "duty"), "hot_in": hot[-1], "hot_out": hot[0],
                        "cold_in": cold[0], "cold_out": cold[-1], "minimum_approach": approach,
                        "area": _value(unit, "ua") / basis.heat_transfer_coefficient})
    for uid, leg in legs.items():
        trim = _value(results["units"][uid], "duty")
        if (leg.duty < 0 and trim > 1) or (leg.duty > 0 and trim < -1):
            raise _Refused(f"Utility trim reversed on {uid}")
    errors = _balance(results)
    changes = _compare_states(baseline["results"], results, endpoints)
    recycle = [issue.params for issue in simulation.issues if issue.code == "recycle_converged"]
    return solved, matches, intermediate, errors, changes, recycle


def _economics(doc, basis, legs, intermediate):
    # Costing and utility capital sizing both use the default utility approach/catalogue.
    plan = utilities(doc, {"operating_time": basis.operating_hours * 3600.0})
    capital = costing(doc, {"cepci": basis.cepci, "heat_transfer_coefficient": basis.heat_transfer_coefficient})
    loads = plan["loads"]
    priced = {row["unit"] for row in capital["equipment"]}
    gaps = sorted({issue.target.id for issue in capital["issues"]
                   if issue.code in {"cost_size_missing", "cost_pressure"} and issue.target}
                  | {row["unit"] for row in loads if row["kind"] in {"heating", "cooling"} and row["unit"] not in priced})
    thermal = {}
    ids = set(legs) | intermediate.keys()
    for kind in ("heating", "cooling"):
        thermal[kind] = fsum(row["duty"]["value"] for row in loads if row["kind"] == kind and row["unit"] in ids)
    utility_bill = plan["totals"]["annual_cost"]["value"]
    bare_module = capital["totals"]["bare_module_cost"]["value"]
    total = utility_bill + bare_module * basis.capital_charge
    return {"screened_utility_duty": thermal, "annual_utility_cost": utility_bill, "bare_module_capital": bare_module,
            "annual_total": total, "annual_uncertainty": basis.relative_uncertainty * total,
            "capital_gaps": gaps, "complete": plan["complete"] and capital["complete"] and not gaps,
            "utility_gaps": [row["id"] for row in loads if row["utility"] is None],
            "equipment": capital["equipment"]}


def _recover(baseline, basis):
    if not baseline.results or baseline.results.converged is not True or baseline.results.engine != "reference":
        raise _Refused("Supply a converged reference OPD document")
    doc = baseline.model_dump(mode="json", by_alias=True, exclude_none=True)
    base_balance = _balance(doc["results"])
    legs, excluded = _legs(doc)
    if {leg.side for leg in legs.values()} != {"hot", "cold"}:
        return {"ok": False, "issues": [{"code": "heat_recovery_refused",
                                        "reason": "Eligible fixed-temperature heating and cooling loads are both required"}],
                "excluded_loads": excluded}
    synthesis = synthesise({"approach": basis.approach, "streams": [leg.screen(uid) for uid, leg in legs.items()]})
    if not synthesis["ok"]:
        raise _Refused(f"T253 synthesis failed: {synthesis['issues']}")
    rows = synthesis["matches"]
    candidates = tuple(i for i, row in enumerate(rows) if row["hot"] is not None and row["cold"] is not None)
    if not candidates or len(candidates) > _MAX_MATCHES:
        raise _Refused(f"Expected one to {_MAX_MATCHES} T253 process matches, found {len(candidates)}")
    products = {u["id"] for u in doc["units"] if u["type"] == "product"}
    heaters = {u["id"] for u in doc["units"] if u["type"] == "heater"}
    endpoints = {s["id"] for s in doc["streams"]
                 if s["to"]["unit"] in products or s["from"]["unit"] in heaters}
    subsets = [group for count in range(len(candidates), 0, -1) for group in combinations(candidates, count)]
    subsets.sort(key=lambda group: -fsum(rows[i]["duty"] for i in group))
    trials = [dict.fromkeys(group, 1.0) for group in subsets]
    if len(candidates) == 1:
        trials.extend({candidates[0]: fraction} for fraction in (0.5, 0.25, 0.125))
    attempts = []

    def run(selected):
        try:
            return _trial(doc, legs, rows, selected, basis, endpoints)
        except _Refused as exc:
            attempts.append({"matches": {i + 1: factor for i, factor in selected.items()}, "reason": str(exc)})

    for selected in trials:
        accepted = run(selected)
        if accepted is None:
            continue
        if len(candidates) == 1 and selected[candidates[0]] < 1.0:
            index = candidates[0]
            low = selected[index]
            high = 2 * low
            for _ in range(8):
                middle = (low + high) / 2
                trial = run({index: middle})
                if trial is None:
                    high = middle
                else:
                    low, accepted = middle, trial
            selected = {index: low}
        solved, matches, intermediate, errors, changes, recycle = accepted
        before, after = _economics(doc, basis, legs, {}), _economics(solved, basis, legs, intermediate)
        difference = after["annual_total"] - before["annual_total"]
        uncertainty = hypot(before["annual_uncertainty"], after["annual_uncertainty"])
        verdict = "undecided"
        if before["complete"] and after["complete"]:
            verdict = ("cannot_be_distinguished" if abs(difference) <= uncertainty else
                       "network_costs_more" if difference > 0 else "network_costs_less")
        omissions = []
        for i in candidates:
            remaining = rows[i]["duty"] * (1 - selected.get(i, 0))
            if remaining > 0:
                reason = next(attempt["reason"] for attempt in reversed(attempts) if i + 1 in attempt["matches"])
                omissions.append({"match": i + 1, "hot": rows[i]["hot"], "cold": rows[i]["cold"],
                                  "omitted_duty": remaining, "reason": reason})
        targets = synthesis["targets"]
        return {"ok": True, "issues": [], "document": solved, "matches": matches,
                "omissions": omissions, "attempts": attempts, "excluded_loads": excluded, "pinch_targets": targets,
                "utility_excess": {kind: after["screened_utility_duty"][kind] - targets[kind]
                                   for kind in ("heating", "cooling")},
                "before": before, "after": after, "balance": {"before": base_balance, "after": errors},
                "endpoint_changes": changes,
                "recycle": recycle, "basis": basis.model_dump(), "status": "not validated",
                "annual_cost_difference": difference, "difference_uncertainty": uncertainty, "cost_verdict": verdict}
    return {"ok": False, "issues": [{"code": "heat_recovery_refused", "reason": "No T253 process match passed D989"}],
            "pinch_targets": synthesis["targets"], "attempts": attempts, "excluded_loads": excluded,
            "omissions": [{"match": i + 1, "hot": rows[i]["hot"], "cold": rows[i]["cold"], "omitted_duty": rows[i]["duty"],
                           "reason": next(a["reason"] for a in attempts if i + 1 in a["matches"])}
                          for i in candidates]}


def recover_heat(solved: dict, request: dict) -> dict:
    """Return an audited, re-solved OPD network and like-for-like cost estimates."""
    try:
        return _recover(Flowsheet.model_validate(solved), _Basis.model_validate(request))
    except (ValidationError, _Refused, KeyError) as exc:
        return {"ok": False, "issues": [{"code": "heat_recovery_refused", "reason": str(exc)}]}
