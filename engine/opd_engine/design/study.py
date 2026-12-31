"""D992 HDA design study using the saved CHEMCAD inputs and Douglas cut orders.

Inputs and results use SI except for operating hours and the labelled cost
basis. Column equations and sizing come from the reference adapter and
hydraulics. The heat network uses the D989 construction and checks.
"""

from contextlib import contextmanager
from copy import deepcopy
from dataclasses import replace
import json
from math import ceil, fsum, hypot
from pathlib import Path
from time import monotonic

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..adapters.reference import ReferenceAdapter
from ..adapters.study import StudyError, StudyRunner
from ..adapters.study_steps import Pause
from ..costing import BASE_CEPCI
from ..hydraulics import hydraulics
from ..models import Study
from . import heat_recovery as heat
from .brief import design_brief
from .changes import same_structure
from .recycle import generate_recycle_candidates

_ROUTE = "hda-benzene-plant-template"
_FEEDS = {"GasFeed": "S1", "LiquidFeed": "S3"}
_COMPONENTS = ("hydrogen", "methane", "benzene", "toluene", "biphenyl")
_CAPACITY_TOL = 0.005
_APPROACH = 10.0
_SCORE = "partial_annual_utility_and_capital_cost"
_STEPS = ("material", "shortcut", "column_seeds", "columns", "size_price", "heat_recovery", "optimise")
_REFLUX_LADDER = (1.25, 1.10, 1.00, 1.50, 2.50)
_COLUMN_IDS = ("LiquidCut1", "LiquidCut2")
_PURGE_LIMITS = (0.13, 0.17)
_COUPLING_PASSES = 6


class _Request(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)

    brief: dict
    max_solves: int = Field(default=24, ge=0, le=500)
    max_seconds: float = Field(default=100, gt=0, le=600)


class _Interrupted(Pause):
    pass


class _Budget:
    def __init__(self, request, stop):
        self.start = monotonic()
        self.request = request
        self.stop = stop
        self.count = 0
        self.adapter = ReferenceAdapter()

    def checkpoint(self, *, solve=False):
        if self.stop is not None and self.stop():
            raise _Interrupted("user")
        if monotonic() - self.start >= self.request.max_seconds:
            raise _Interrupted("time_budget")
        if solve and self.count >= self.request.max_solves:
            raise _Interrupted("solve_budget")

    @contextmanager
    def step(self, candidate, name):
        start, count = monotonic(), self.count
        pricing_before = candidate["steps"]["size_price"]["seconds"]
        try:
            self.checkpoint()
            yield
        finally:
            row = candidate["steps"][name]
            pricing_elapsed = candidate["steps"]["size_price"]["seconds"] - pricing_before
            row["seconds"] += max(0, monotonic() - start - pricing_elapsed)
            row["solves"] += self.count - count

    def solve(self, doc, *, column_trial=False, single_pass=None):
        self.checkpoint(solve=True)
        self.count += 1
        if single_pass is not None:
            adapter = ReferenceAdapter(max_iterations=1, tolerance=1e-7)
            adapter.recorder = single_pass
            return adapter.simulate(doc)
        adapter = ReferenceAdapter(max_iterations=12, tolerance=1e-7) if column_trial else self.adapter
        if column_trial:
            adapter.recorder = lambda *_: self.checkpoint()
        return adapter.simulate(doc)


def _read(root, name):
    return json.loads((root / name).read_text(encoding="utf-8"))


def _quantity(value, unit):
    return {"value": value, "unit": unit}


def _hda_inputs(root):
    case = _read(root, "hda-chemcad-validation.opd.json")
    units = {u["id"]: u for u in case["units"]}
    streams = {s["id"]: s.get("state") for s in case["streams"]}
    components = {c["id"]: c for c in case["components"]}
    reactions = deepcopy(units["R-6"]["options"]["reactions"])
    reactions[1]["reversible"] = True

    def spec(uid, field):
        return units[uid]["specs"][field]["value"]

    roles = ("reactant", "byproduct", "product", "reactant", "byproduct")
    request = {
        "components": [components[c] for c in _COMPONENTS],
        "roles": {c: {"role": role, "light": i < 2, "valuable": role != "byproduct"}
                  for i, (c, role) in enumerate(zip(_COMPONENTS, roles))},
        "thermo": case["thermo"], "gas_feed": streams["S1"], "liquid_feed": streams["S3"],
        "reactions": reactions, "reactor_temperature": spec("R-6", "temperature"),
        "reactor_pressure": spec("K-11", "pressure"), "separator_temperature": spec("F-9", "temperature"),
        "separator_pressure": spec("E-8", "pressure"), "purge_fraction": spec("S-12", "split_out2"),
        "compressor_efficiency": spec("K-11", "efficiency"), "pump_efficiency": spec("P-17", "efficiency"),
    }
    return request, units["T-15"]["specs"]


def _boundary(doc, direction, unit):
    return next(s for s in doc["streams"] if s[direction]["unit"] == unit)


def _unit(doc, uid):
    return next(u for u in doc["units"] if u["id"] == uid)


def _flow(state, component):
    return state["molar_flow"]["value"] * state["mole_fractions"].get(component, 0)


def _product(doc):
    sid = _boundary(doc, "to", "PrimaryProduct")["id"]
    stream = doc["results"]["streams"][sid]
    return {"capacity_mol_s": _flow(stream, "benzene"), "purity": stream["mole_fractions"].get("benzene", 0)}


def _capacity_ok(product, brief):
    return abs(product["capacity_mol_s"] / brief["capacity"] - 1) <= _CAPACITY_TOL


def _scaled(doc, ratio, caps):
    copy = deepcopy(doc)
    copy.pop("results", None)
    feeds = {uid: _boundary(copy, "from", uid)["state"]["molar_flow"] for uid in _FEEDS}
    if any(not 0 < flow["value"] * ratio <= caps[uid] for uid, flow in feeds.items()):
        raise heat._Refused("Fresh feed scale exceeds the template limits")
    for stream in copy["streams"]:
        if "state" in stream and "molar_flow" in stream["state"]:
            stream["state"]["molar_flow"]["value"] *= ratio
    for unit in copy["units"]:
        for field in ("distillate_rate", "duty"):
            if field in unit.get("specs", {}):
                unit["specs"][field]["value"] *= ratio
    return copy


def _warm(doc):
    attempt = deepcopy(doc)
    states = attempt.pop("results")["streams"]
    for stream in attempt["streams"]:
        if stream["from"]["unit"] not in _FEEDS and stream["id"] in states:
            stream["state"] = heat._state_guess(states[stream["id"]])
    return attempt


def _solve(doc, candidate, step, budget, brief, caps, *, correct=True, prepare=False, solve_limit=None):
    trial = {"step": step, "status": "skipped", "reason": "Interrupted before solve", "document": doc,
             "solves": 0, "seconds": 0.0}
    candidate["trials"].append(trial)
    start, count = monotonic(), budget.count
    try:
        if solve_limit is not None and budget.count >= solve_limit:
            raise Pause
        result = budget.solve(doc, column_trial=any(u["type"] == "distillation_column" for u in doc["units"]))
        if not result.converged:
            trial["issues"] = [{"code": i.code, "target": i.target.id if i.target else None}
                               for i in result.issues if i.severity == "error"]
            raise heat._Refused(", ".join(dict.fromkeys(i.code for i in result.issues if i.severity == "error"))
                                or "Flowsheet did not converge")
        trial["document"] = result.document
        balances = heat._balance(result.document["results"])
        if max(balances["mass"], balances["energy"]) > 1e-5:
            raise heat._Refused("D992 relative balance limit exceeded")
        product = _product(result.document)
        trial["product"], trial["balance"] = product, balances
        exchanger_present = False
        for unit in result.document["units"]:
            if unit["type"] == "heat_exchanger":
                exchanger_present = True
                figures = result.document["results"]["units"][unit["id"]]
                approach = figures["minimum_approach"]["value"]
                if approach < _APPROACH - 0.01:
                    raise heat._Refused(f"{unit['id']} approach {approach:.4g} K is below the D989 limit")
        if exchanger_present:
            figures = result.document["results"]["units"]
            if figures["Preheater"]["duty"]["value"] < -1 or figures["Cooler"]["duty"]["value"] > 1:
                raise heat._Refused("Heat recovery reversed a utility trim")
        if correct and not _capacity_ok(product, brief) and product["capacity_mol_s"] > 0:
            correction = brief["capacity"] / product["capacity_mol_s"]
            trial.update(status="screened", reason="Re-solving at corrected fresh-feed scale")
        elif not prepare and not _capacity_ok(product, brief):
            raise heat._Refused("Product capacity outside the 0.5% limit")
        elif not prepare and product["purity"] < brief["purity"]:
            raise heat._Refused("Product purity below the brief minimum")
        else:
            trial.update(status="screened" if prepare else "feasible",
                         reason="Sizing seed" if prepare else "Solved within capacity, purity and balance limits")
            return result
    except _Interrupted as exc:
        trial["reason"] = f"Interrupted by {exc}"
        if step == "columns":
            candidate["column_reason"] = trial["reason"]
        raise
    except heat._Refused as exc:
        trial.update(status="rejected", reason=str(exc))
        return None
    finally:
        trial.update(solves=budget.count - count, seconds=monotonic() - start)
    try:
        scaled = _scaled(_warm(result.document), correction, caps)
    except heat._Refused as exc:
        trial.update(status="rejected", reason=str(exc))
        return None
    return _solve(scaled, candidate, step, budget, brief, caps,
                  correct=False, prepare=prepare, solve_limit=solve_limit)


def _columns(doc, order, specs, *, rigorous=False):
    new = _warm(doc)
    pairs = [("benzene", "toluene"), ("toluene", "biphenyl")]
    if order == "indirect":
        pairs.reverse()
    for index, (light, heavy) in enumerate(pairs, start=1):
        uid = f"LiquidCut{index}"
        unit = _unit(new, uid)
        if rigorous:
            figures = doc["results"]["units"][uid]
            stages = max(4, ceil(figures["stages"]["value"]))
            feed_stage = min(stages - 1, max(2, round(figures["feed_stage"]["value"])))
            overhead = next(s["id"] for s in new["streams"]
                            if s["from"] == {"unit": uid, "port": "distillate"})
            rate = doc["results"]["streams"][overhead]["molar_flow"]
            unit.update(type="distillation_column", options={}, specs={
                "pressure": specs["pressure"], "number_of_stages": _quantity(stages, "1"),
                "feed_stage": _quantity(feed_stage, "1"), "distillate_rate": rate,
                "reflux_ratio": figures["reflux_ratio"],
            })
        else:
            unit.update(type="shortcut_column", options={"light_key": light, "heavy_key": heavy}, specs={
                "pressure": specs["pressure"], "pressure_drop": specs["pressure_drop"],
                "reflux_ratio_factor": specs["reflux_ratio_factor"],
                "lk_recovery": _quantity(0.995, "1"), "hk_recovery": _quantity(0.995, "1"),
            })
            for stream in new["streams"]:
                if stream["from"] == {"unit": uid, "port": "top"}:
                    stream["from"]["port"] = "distillate"
                if stream["from"] == {"unit": uid, "port": "bottom"}:
                    stream["from"]["port"] = "bottoms"
    return new


def _seed_columns(doc, candidate, specs, budget, brief, caps=None):
    coupled = _columns(doc, candidate["id"], specs, rigorous=True)
    capacity = None
    for uid in _COLUMN_IDS:
        unit = _unit(coupled, uid)
        inlet = _boundary(coupled, "to", uid)
        outlets = [s for s in coupled["streams"] if s["from"]["unit"] == uid]
        standalone = {
            "format": doc["format"], "version": doc["version"], "thermo": doc["thermo"],
            "name": f"HDA standalone {uid}", "components": doc["components"],
            "units": [{"id": "SeedFeed", "type": "feed"}, deepcopy(unit),
                      {"id": "SeedTop", "type": "product"}, {"id": "SeedBottom", "type": "product"}],
            "streams": [
                {**deepcopy(inlet), "from": {"unit": "SeedFeed", "port": "out"},
                 "state": heat._state_guess(doc["results"]["streams"][inlet["id"]])},
                *[{**deepcopy(stream), "to": {
                    "unit": "SeedTop" if stream["from"]["port"] == "distillate" else "SeedBottom",
                    "port": "in"}} for stream in outlets],
            ],
        }
        top = next(s for s in outlets if s["from"]["port"] == "distillate")
        destination = top["to"]["unit"]
        if destination == "PrimaryProduct":
            components, minimum = ("benzene",), brief["purity"]
        elif destination == "LiquidReturn":
            components, minimum = ("toluene",), 0.98
        else:
            components, minimum = ("benzene", "toluene"), 0.98
        initial = unit["specs"]
        initial_stages = initial["number_of_stages"]["value"]
        stages = min(40, initial_stages)
        attempts = ((n, reflux) for n in dict.fromkeys((max(4, stages - 5), stages)) for reflux in _REFLUX_LADDER)
        for n, reflux in attempts:
            trial_doc = deepcopy(standalone)
            settings = _unit(trial_doc, uid)["specs"]
            feed = min(n - 1, max(2, round(initial["feed_stage"]["value"] * n / initial_stages)))
            settings.update(number_of_stages=_quantity(n, "1"), feed_stage=_quantity(feed, "1"),
                            reflux_ratio=_quantity(reflux, "1"))
            row = {"step": "column_seeds", "column": uid, "status": "skipped", "reason": "Interrupted before solve",
                   "document": trial_doc, "solves": 0, "seconds": 0.0}
            candidate["trials"].append(row)
            start = monotonic()
            result = budget.solve(trial_doc)
            row.update(solves=1, seconds=monotonic() - start, status="rejected")
            if not result.converged:
                row["reason"] = ", ".join(dict.fromkeys(i.code for i in result.issues if i.severity == "error"))
                row["issues"] = [{"code": i.code, "params": i.params} for i in result.issues if i.severity == "error"]
                continue
            states = result.document["results"]["streams"]
            fractions = states[top["id"]]["mole_fractions"]
            purity = fsum(fractions.get(c, 0.0) for c in components)
            row.update(document=result.document, purity=purity, minimum_purity=minimum)
            if purity < minimum:
                row["reason"] = f"Standalone overhead purity {purity:.6f} below {minimum:.6f}"
                continue
            row.update(status="screened", reason="Converged standalone column meets the overhead purity target")
            if destination == "PrimaryProduct":
                capacity = _flow(states[top["id"]], "benzene")
            unit["specs"] = settings
            for stream in outlets:
                stream["state"] = heat._state_guess(states[stream["id"]])
            break
        else:
            candidate["column_reason"] = f"{uid}: standalone seed ladder exhausted"
            return None
    if caps is not None and capacity and not _capacity_ok({"capacity_mol_s": capacity}, brief):
        try:
            return _scaled(coupled, brief["capacity"] / capacity, caps)
        except heat._Refused as exc:
            candidate["column_reason"] = str(exc)
            return None
    return coupled


def _price(doc, basis):
    sized = deepcopy(doc)
    columns = {}
    for unit in sized["units"]:
        uid = unit["id"]
        if unit["type"] != "distillation_column":
            continue
        sizing = hydraulics(sized, {"unit": uid})
        columns[uid] = {"ok": sizing["ok"], "issues": [i.code for i in sizing["issues"]]}
        if sizing["ok"]:
            for field, key in (("column_diameter", "diameter"), ("column_active_height", "height"),
                               ("column_actual_trays", "actual_trays")):
                q = sizing["values"][key]
                sized["results"]["units"][uid][field] = q
                columns[uid][key] = q
    legs, _ = heat._legs(sized)
    values = heat._economics(sized, basis, legs, {})
    values["column_sizes"] = columns
    values["objective"] = _SCORE
    return sized, values


def _timed_price(doc, candidate, basis):
    start = monotonic()
    try:
        return _price(doc, basis)
    finally:
        candidate["steps"]["size_price"]["seconds"] += monotonic() - start


def _recover(candidate, doc, budget, brief, caps):
    legs, _ = heat._legs(doc)
    target = heat.synthesise({"approach": _APPROACH, "streams": [leg.screen(uid) for uid, leg in legs.items()]})
    if not target["ok"]:
        return
    rows = target["matches"]
    matches = [i for i, row in enumerate(rows) if row["hot"] is not None and row["cold"] is not None]
    if not matches or len(matches) > 6:
        return
    endpoints = {s["id"] for s in doc["streams"] if _unit(doc, s["to"]["unit"])["type"] == "product"
                 or _unit(doc, s["from"]["unit"])["type"] == "heater"}
    warm_baseline = _warm(doc) | {"results": doc["results"]}
    fractions = (1.0,)
    if len(matches) == 1:
        fractions = (0.95, 0.5) if candidate["cost"]["column_sizes"] else (1.0, 0.95, 0.5)
    for fraction in fractions:
        budget.checkpoint()
        try:
            trial_doc, exchangers, _ = heat._build(warm_baseline, legs, rows, dict.fromkeys(matches, fraction))
        except heat._Refused as exc:
            candidate["trials"].append({"step": "heat_recovery", "status": "rejected", "reason": str(exc),
                                        "document": doc, "solves": 0, "seconds": 0.0})
            return
        solved = _solve(trial_doc, candidate, "heat_recovery", budget, brief, caps, correct=False)
        if solved is None:
            continue
        try:
            heat._compare_states(doc["results"], solved.document["results"], endpoints)
            for uid, leg in legs.items():
                duty = solved.document["results"]["units"][uid]["duty"]["value"]
                if leg.duty * duty < 0 and abs(duty) > 1:
                    raise heat._Refused(f"Utility trim reversed on {uid}")
        except heat._Refused as exc:
            candidate["trials"][-1].update(status="rejected", reason=str(exc))
            continue
        candidate["heat_recovery"] = {"target_fraction": fraction, "exchangers": list(exchangers.values()),
                                      "pinch_target": target["targets"]}
        return solved.document


def _gas_loop(doc):
    """The flowsheet without its columns and return pump: the column feed leaves, the returned liquid enters as a feed."""
    new = deepcopy(doc)
    feed = next(s for s in new["streams"] if s["to"]["unit"] in _COLUMN_IDS and s["from"]["unit"] not in _COLUMN_IDS)
    back = _boundary(new, "from", "LiquidReturn")
    left_out = {*_COLUMN_IDS, "LiquidReturn"}
    feed["to"] = {"unit": "ColumnFeed", "port": "in"}
    back["from"] = {"unit": "ColumnReturn", "port": "out"}
    new["streams"] = [s for s in new["streams"] if not {s["from"]["unit"], s["to"]["unit"]} & left_out]
    new["units"] += [{"id": "ColumnFeed", "type": "product", "label": "Column feed"},
                     {"id": "ColumnReturn", "type": "feed", "label": "Returned liquid"}]
    used = {end["unit"] for s in new["streams"] for end in (s["from"], s["to"])}
    new["units"] = [u for u in new["units"] if u["id"] in used]
    return new


def _couple(doc, budget, limit):
    """Start values for a recycle loop with MESH columns after its purge changed (T1539).

    A pass through the columns takes seconds, and near the solution the gas loop moves slowly
    (about 15 % of the error per pass). The rates of both distillates are specified, so the liquid that
    returns to the reactor hardly depends on the gas loop: it is held, the gas loop is converged alone, and
    one pass through the columns gives the next liquid. The result is only a start: the caller solves the
    whole flowsheet with the usual tolerance and checks.
    """
    warm = _warm(doc)
    back = _boundary(warm, "from", "LiquidReturn")
    last = None
    for _ in range(_COUPLING_PASSES):
        if budget.count + 2 >= limit:
            raise Pause
        loop = budget.solve(_gas_loop(warm))
        if not loop.converged:
            raise heat._Refused("Gas loop with a held liquid return did not converge")
        states = loop.document["results"]["streams"]
        for stream in warm["streams"]:
            if stream["from"]["unit"] not in _FEEDS and stream["id"] in states:
                stream["state"] = heat._state_guess(states[stream["id"]])
        passed = {}
        result = budget.solve(warm, single_pass=lambda _block, _before, after, ids: passed.update(
            (sid, (st.T, dict(zip(ids, (st.F * z for z in st.zs))))) for sid, st in after.items()))
        if not passed:
            raise heat._Refused(", ".join(dict.fromkeys(i.code for i in result.issues if i.severity == "error")))
        temperature, flows = passed[back["id"]]
        total = fsum(flows.values())
        step = [flows[c] - _flow(back["state"], c) for c in _COMPONENTS]
        done = result.converged or max(map(abs, step)) <= 1e-6 * total
        if last is not None and not done:
            # Successive steps shrink by a nearly constant ratio: go to the end of the series (Aitken).
            ratio = fsum(a * b for a, b in zip(step, last)) / fsum(b * b for b in last)
            if abs(ratio) < 0.8:
                ahead = [flows[c] + d * ratio / (1.0 - ratio) for c, d in zip(_COMPONENTS, step)]
                if min(ahead) >= 0.0:
                    flows, step = dict(zip(_COMPONENTS, ahead)), None
        last = step
        back["state"]["temperature"] = _quantity(temperature, "K")
        back["state"]["molar_flow"]["value"] = total
        back["state"]["mole_fractions"] = {c: max(0.0, flows[c]) / fsum(flows.values()) for c in _COMPONENTS}
        if done:
            break
    return warm


class _PurgeStudy(StudyRunner):
    def _output(self, result, variable):
        return _quantity(result.document["results"]["study"][_SCORE], "USD/year")


def _optimise(candidate, budget, brief, caps, basis, allowance):
    base = _warm(candidate["document"])
    start = budget.count
    spec = Study.model_validate({"optimize": {
        "goal": "minimize", "objective": {"kind": "unit", "id": "Bleed", "field": _SCORE},
        "variables": [{"variable": {"kind": "unit", "id": "Bleed", "field": "split_out1"},
                       "lower": _PURGE_LIMITS[0], "upper": _PURGE_LIMITS[1]}],
    }})

    def evaluate(doc):
        budget.checkpoint()
        if budget.count - start >= allowance:
            raise Pause
        solved = _solve(doc, candidate, "optimise", budget, brief, caps, solve_limit=start + allowance)
        if solved is None:
            raise StudyError(candidate["trials"][-1]["reason"])
        sized, cost = _timed_price(solved.document, candidate, basis)
        candidate["trials"][-1]["cost"] = cost
        # Preserve the incumbent independently of the optimiser's termination.
        outcome = "Higher partial annual cost"
        if not _comparable(cost, candidate["cost"]):
            outcome = "Different cost coverage"
        elif cost["annual_total"] <= candidate["cost"]["annual_total"]:
            candidate.update(document=sized, cost=cost, product=_product(sized))
            outcome = "Retained as the lowest comparable partial estimate"
        candidate["trials"][-1]["reason"] += ". " + outcome
        # Expose the score just to StudyRunner. Leave the saved OPD unchanged.
        results = solved.document["results"] | {"study": {_SCORE: cost["annual_total"]}}
        return replace(solved, document=solved.document | {"results": results})

    try:
        candidate["optimisation"] = _PurgeStudy(base, spec)._optimize(evaluate)
    except _Interrupted:
        raise
    except Pause:
        candidate["optimisation"] = {"reason": "Order solve allowance reached"}
    except StudyError as exc:
        candidate["optimisation"] = {"reason": str(exc)}


def _optimise_columns(candidate, utility, budget, brief, caps, basis, allowance):
    """Purge search of a design with MESH columns: few trials, each solved without and then with heat recovery.

    `utility` is the solved design before heat recovery: there the reactor outlet is not part of the recycle.
    Steps of 0.01 from the present purge while the cost falls, then the lowest point of the parabola through
    the best three."""
    limit = budget.count + allowance
    start = round(_unit(utility, "Bleed")["specs"]["split_out1"]["value"], 6)
    costs = {start: candidate["cost"]["annual_total"]}
    tried = []

    def trial(purge):
        budget.checkpoint()
        doc = deepcopy(utility)
        _unit(doc, "Bleed")["specs"]["split_out1"]["value"] = purge
        tried.append(purge)
        before, count = monotonic(), budget.count
        try:
            warm = _couple(doc, budget, limit)
        except heat._Refused as exc:
            candidate["trials"].append({"step": "optimise", "status": "rejected", "reason": str(exc), "document": doc,
                                        "solves": budget.count - count, "seconds": monotonic() - before})
            return None
        solved = _solve(warm, candidate, "optimise", budget, brief, caps, solve_limit=limit)
        if solved is None:
            return None
        if budget.count >= limit:
            raise Pause
        kept = candidate.get("heat_recovery")
        network = _recover(candidate, solved.document, budget, brief, caps)
        if network is None and kept is not None:
            return None
        sized, cost = _timed_price(network or solved.document, candidate, basis)
        costs[purge] = cost["annual_total"]
        row = candidate["trials"][-1]
        row["cost"] = cost
        if not _comparable(cost, candidate["cost"]):
            row["reason"] += ". Different cost coverage"
            candidate["heat_recovery"] = kept
            return None
        if cost["annual_total"] < candidate["cost"]["annual_total"]:
            if network is not None:
                _, plain = _timed_price(solved.document, candidate, basis)
                candidate["heat_recovery"]["baseline_partial_annual_cost"] = plain["annual_total"]
            candidate.update(document=sized, cost=cost, product=_product(sized))
            row["reason"] += ". Retained as the lowest comparable partial estimate"
        else:
            candidate["heat_recovery"] = kept
            row["reason"] += ". Higher partial annual cost"
        return cost["annual_total"]

    reason = None
    try:
        for direction in (0.01, -0.01):
            here = start
            while _PURGE_LIMITS[0] <= round(here + direction, 6) <= _PURGE_LIMITS[1]:
                value = trial(round(here + direction, 6))
                if value is None or value >= costs[here]:
                    break
                here = round(here + direction, 6)
            if here != start:
                break
        best = min(costs, key=costs.get)
        left, right = round(best - 0.01, 6), round(best + 0.01, 6)
        if left in costs and right in costs:
            a, b, c = costs[left], costs[best], costs[right]
            vertex = round(best + 0.005 * (a - c) / (a - 2 * b + c), 4) if a - 2 * b + c > 0 else best
            if abs(vertex - best) >= 5e-4:
                trial(vertex)
    except Pause:
        reason = "Order solve allowance reached"
    best = min(costs, key=costs.get)
    candidate["optimisation"] = {"purge": best, "annual_total": costs[best],
                                 "points": [{"purge": p, "annual_total": costs.get(p)} for p in [start, *tried]],
                                 "at_limit": best in _PURGE_LIMITS}
    if reason:
        candidate["optimisation"]["reason"] = reason


def _comparable(left, right):
    return all(left[key] == right[key] for key in ("capital_gaps", "utility_gaps"))


def _douglas(doc):
    # Table transcription and basis from validation/t1535/README.md.
    references = dict(zip(_COMPONENTS, (198.7, 298.0, 265.0, 0.0, 4.2)))
    states = doc["results"]["streams"]
    fresh = states[_boundary(doc, "from", "LiquidFeed")["id"]]
    factor = 273.4 / _flow(fresh, "toluene")
    outputs = [states[s["id"]] for s in doc["streams"] if _unit(doc, s["to"]["unit"])["type"] == "product"]
    calculated = {c: fsum(_flow(s, c) for s in outputs) * factor for c in references}
    references["total"] = 765.9
    calculated["total"] = fsum(calculated.values())
    return {"source": "Douglas (1988) Table 12.2-1", "comparison": "contextual_physical_vs_sharp",
            "fresh_toluene_table_basis": 273.4, "absolute_limit": 0.15,
            "outlets": {c: {"reference": ref, "calculated": calculated[c], "difference": calculated[c] - ref,
                            "within_limit": abs(calculated[c] - ref) <= 0.15} for c, ref in references.items()}}


def _finish(candidates, result, budget):
    eligible = [c for c in candidates if c["status"] == "feasible"]
    # A reported incumbent is a reproducible screen. D772 decides the cost verdict.
    incumbent = min(eligible, key=lambda c: (
        -sum(size["ok"] for size in c["cost"]["column_sizes"].values()), c["cost"]["annual_total"]),
        default=None)
    result["best_so_far_basis"] = "most sized columns, then lowest partial estimate"
    for c in candidates:
        verdict = {"status": "undecided", "reason": c["reason"]}
        if c["status"] == "feasible":
            ref = incumbent["cost"]
            cost = c["cost"]
            delta = cost["annual_total"] - ref["annual_total"]
            uncertainty = hypot(cost["annual_uncertainty"], ref["annual_uncertainty"])
            verdict.update(difference=delta, uncertainty=uncertainty)
            if cost["complete"] and ref["complete"]:
                verdict.update(status="costlier" if delta > uncertainty else "cannot_be_distinguished",
                               reason="D772 combined cost uncertainty")
            else:
                verdict["reason"] = "Incomplete capital or utility costs"
        c["cost_verdict"] = verdict
        c["solves"] = sum(row["solves"] for row in c["steps"].values())
        c["seconds"] = sum(row["seconds"] for row in c["steps"].values())
    for step in _STEPS:
        result["steps"][step] = {"solves": sum(c["steps"][step]["solves"] for c in candidates),
                                 "seconds": sum(c["steps"][step]["seconds"] for c in candidates)}
    result.update(ok=incumbent is not None, best_so_far=incumbent["id"] if incumbent else None,
                  solves=budget.count, seconds=monotonic() - budget.start)
    return result


def design_study(request, *, examples=None, stop=None):
    """Run a bounded HDA design study. A stop callback is checked between solves."""
    candidates = []
    result = {"ok": False, "issues": [], "validation": "not_validated", "candidates": candidates,
              "solves": 0, "seconds": 0.0, "best_so_far": None, "termination": "finished", "steps": {}}
    try:
        ask = _Request.model_validate(request)
    except ValidationError as exc:
        result["issues"].append({"code": "invalid_design_study", "reason": str(exc)})
        return result
    budget = _Budget(ask, stop)
    root = examples if examples is not None else Path(__file__).resolve().parents[3] / "examples"
    intake = design_brief(ask.brief, examples=root)
    result["brief"] = intake
    brief = intake["accepted"]
    if (not intake["ok"] or _ROUTE not in intake["next_step"]["routes"] or
            brief["objective"] != "meet_specifications" or brief["investment_limit"] is not None or
            any(brief.get(key) for key in ("cost_basis", "feed_prices", "utility_prices"))):
        result["issues"].append({"code": "design_study_brief_refused",
                                 "reason": "Requires an eligible HDA brief on the D992 screening cost basis"})
        return _finish(candidates, result, budget)
    basis = heat._Basis(operating_hours=brief["operating_hours"], capital_charge=0.20, relative_uncertainty=0.10)
    result["basis"] = {"currency": "USD", "utility_tariffs": "WVU catalogue, year unstated",
                       "capital_index": BASE_CEPCI, **basis.model_dump()}
    try:
        inputs, specs = _hda_inputs(root)
        route = next(r for r in intake["routes"] if r["route"] == _ROUTE)
        limits = route["capacity"]["fresh_feed_limits"]
        caps = {"GasFeed": limits["hda-hydrogen-feed"]["upper"],
                "LiquidFeed": limits["hda-toluene-feed"]["upper"]}
        generated = generate_recycle_candidates(inputs)
        if not generated["ok"]:
            result["issues"].extend(generated["issues"])
            return _finish(candidates, result, budget)
    except (OSError, ValueError, KeyError) as exc:
        result["issues"].append({"code": "hda_inputs_unavailable", "reason": str(exc)})
        return _finish(candidates, result, budget)
    for source in generated["candidates"]:
        doc = source["document"]
        doc["name"] = f"HDA design study - {source['id']}"
        candidates.append({"id": source["id"], "status": "skipped", "reason": "Budget or stop before evaluation",
                           "document": doc, "cost": None, "product": None, "trials": [],
                           "generation_reasons": source["reasons"], "steps": {
                               step: {"solves": 0, "seconds": 0.0} for step in _STEPS}})
    result["distinct_cut_orders"] = not same_structure(*(c["document"] for c in candidates))
    result["steps"]["brief_and_generation"] = {"solves": 0, "seconds": monotonic() - budget.start}

    def retain(candidate, doc):
        # Price immediately after acceptance so a stopped study retains a costed project.
        sized, cost = _timed_price(doc, candidate, basis)
        candidate.update(status="feasible", reason="Solved within capacity, purity and balance limits",
                         document=sized, cost=cost, product=_product(sized))

    def recover(candidate):
        with budget.step(candidate, "heat_recovery"):
            before = candidate["cost"]["annual_total"]
            recovered = _recover(candidate, candidate["document"], budget, brief, caps)
            if recovered is not None:
                retain(candidate, recovered)
                candidate["heat_recovery"]["baseline_partial_annual_cost"] = before

    try:
        seeds, sized = {}, {}
        for c in candidates:
            with budget.step(c, "material"):
                c.update(status="rejected", reason="Material screening failed")
                try:
                    doc = _scaled(c["document"], brief["capacity"] / inputs["liquid_feed"]["molar_flow"]["value"], caps)
                except heat._Refused as exc:
                    c["reason"] = str(exc)
                    continue
                solved = _solve(doc, c, "material", budget, brief, caps)
                if solved is not None:
                    retain(c, solved.document)
                else:
                    c["reason"] = c["trials"][-1]["reason"]
                    c["document"] = c["trials"][-1]["document"]
        for c in candidates:
            if c["status"] != "feasible":
                continue
            with budget.step(c, "shortcut"):
                seed = _solve(_columns(c["document"], c["id"], specs), c, "shortcut", budget, brief, caps, prepare=True)
                if seed is not None:
                    seeds[c["id"]] = seed.document
                    measured = _product(seed.document)
                    if _capacity_ok(measured, brief) and measured["purity"] >= brief["purity"]:
                        retain(c, seed.document)
        for index, c in enumerate(candidates):
            if c["id"] in seeds:
                with budget.step(c, "column_seeds"):
                    rigorous_doc = _seed_columns(seeds[c["id"]], c, specs, budget, brief, caps)
                if rigorous_doc is not None:
                    with budget.step(c, "columns"):
                        rigorous = _solve(rigorous_doc, c, "columns", budget, brief, caps)
                        if rigorous is not None:
                            retain(c, rigorous.document)
                        else:
                            c["column_reason"] = c["trials"][-1]["reason"]
            if c["status"] != "feasible":
                continue
            # Reserve heat recovery and at least two seeds and a loop solve
            # for every later order that reached the shortcut stage.
            later = candidates[index + 1:]
            reserve = 3 + 6 * sum(other["id"] in seeds for other in later)
            allowance = max(0, ask.max_solves - budget.count - reserve)
            if c["cost"]["column_sizes"]:
                # The purge search with columns waits until every order has its columns.
                sized[c["id"]] = c["document"]
                recover(c)
                continue
            with budget.step(c, "optimise"):
                if allowance:
                    _optimise(c, budget, brief, caps, basis, allowance)
                else:
                    c["optimisation"] = {"reason": "Order solve allowance reached"}
            recover(c)
        for index, c in enumerate(waiting := [c for c in candidates if c["id"] in sized]):
            with budget.step(c, "optimise"):
                _optimise_columns(c, sized[c["id"]], budget, brief, caps, basis,
                                  (ask.max_solves - budget.count) // (len(waiting) - index))
        if budget.count == ask.max_solves:
            result["termination"] = "solve_budget"
        else:
            budget.checkpoint()
    except _Interrupted as exc:
        result["termination"] = str(exc)
        for c in candidates:
            if c["status"] == "rejected" and c["trials"] and c["trials"][-1]["status"] == "skipped":
                c.update(status="skipped", reason=f"Interrupted by {exc}")
                previous = next((t for t in reversed(c["trials"]) if "product" in t), None)
                if previous is not None:
                    c.update(document=previous["document"], product=previous["product"])
    start = monotonic()
    for c in candidates:
        if c["status"] == "feasible":
            c["cuts"] = {uid: _unit(c["document"], uid)["type"] for uid in ("Stabilizer", "LiquidCut1", "LiquidCut2")}
            if result["termination"] != "finished" and any(c["cuts"][uid] != "distillation_column" for uid in _COLUMN_IDS):
                c.setdefault("column_reason", f"Rigorous column evaluation incomplete at {result['termination']}")
            c["separation_gaps"] = {uid: ("Ideal split. Separation duty and equipment cost are missing."
                                          if kind == "component_splitter"
                                          else "FUG thermal duties. Shell and tray sizing and cost are missing.")
                                      for uid, kind in c["cuts"].items() if kind != "distillation_column"}
            c["published_comparison"] = _douglas(c["document"])
    result["steps"]["published_comparison"] = {"solves": 0, "seconds": monotonic() - start}
    return _finish(candidates, result, budget)
