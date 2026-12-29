"""Which sequences are worth a rigorous solution (T1372).

`screen(comparison)` first asks whether sharp splits are possible at all, then estimates every candidate with its
shortcut columns and leaves out only what is clearly worse. Whatever is inconclusive is kept, with the reason.

1. **Mixture.** For every pair, ln(K_i/K_j) of the boiling liquid at the column pressure is followed over the
   composition: a change of sign is an azeotrope, and a liquid that would split is a second liquid. With an activity
   model, azeotropes of three components are looked for too (ternary.py). Either one halts the comparison.
   Not looked for: azeotropes of three components with an equation of state, and of four or more.
   A pair whose order of volatility is the other way round than stated is an error of the request.
2. **Estimate.** The candidate is solved as it stands (Fenske, Underwood, Gilliland; adapters/reference.py). The measure
   is the yearly cost of its utilities (utilities.py, default prices), which stands for the total cost: the size of the columns
   follows the same vapour flow. Duties alone are not enough, because a condenser below ambient temperature costs more
   than its reboiler. Without a utility for a duty the candidate is kept.
3. **Judgement.** A candidate is left out if its measure exceeds the lowest one by more than `SCREENING_ERROR`.
   It is kept if a column fails, or if an assumption of the method does not hold: volatility of the keys between
   the two ends of a column within `VOLATILITY_RANGE`, volatility of the keys above `LOWEST_VOLATILITY`, products not more
   than `PRODUCT_TOLERANCE` below their targets. Such an estimate does not count as the best one either.

The limits come from rigorous solutions of the sequences on many feeds and their costs (scripts/build_screening_feeds.py,
docs/VALIDATION.md, D771).
"""

from __future__ import annotations

import itertools
import math
from functools import cache
from typing import Any

from pydantic import ValidationError

from .separation_store import SeparationStore
from ..adapter import Severity
from ..adapters.reference import _Thermo
from ..diagrams import DiagramError, _issue, _subset
from ..liquid_stability import _CAN_SPLIT, splits
from ..models import Flowsheet, load
from ..runtime import _load_engine
from ..utilities import utilities
from .contract import Candidate, Comparison, Cost, Figure, Reason, Rigorous, Screening, Source, Verdict
from .sequences import product_flows

SCREENING_ERROR = 0.30  # of the lowest measure (D770, D771)
VOLATILITY_RANGE = 1.5  # highest over lowest volatility of the keys in one column
LOWEST_VOLATILITY = 1.1
PRODUCT_TOLERANCE = 0.01  # mole fraction and recovery
_GRID = (1e-4, 0.01, *(k / 20 for k in range(1, 20)), 0.99, 1 - 1e-4)
_TERNARY_AZEOTROPES = ("WILSON", "REGULAR", "FLORY", "NRTL", "UNIQUAC", "UNIFAC", "UNIFAC_DORTMUND")


def _figure(quantity: str, value: float, measured_in: str, ref: str, **where: str) -> Figure:
    return Figure(quantity=quantity, value=value, unit=measured_in, source=Source(kind="calculation", ref=ref, **where))


def _boil(th: _Thermo, x: list[float], P: float) -> tuple[float, list[float]]:
    """Boiling point and K values of a liquid."""
    state = th.flash_raw(x, P=P, VF=0.0)
    if state.gas is None or state.liquid0 is None:
        raise ValueError("no boiling point")
    return float(state.T), [y / z if z > 0 else math.nan for y, z in zip(state.gas.zs, state.liquid0.zs)]


def _pair(fs: Flowsheet, light: str, heavy: str, P: float) -> list[Reason]:
    """Second liquid or azeotropes of two components at P; DiagramError if the heavy one is the more volatile."""
    from scipy.optimize import brentq

    th = _Thermo(_subset(fs, [light, heavy])).one_liquid()
    if P >= min(th.constants.Pcs):
        raise ValueError("above a critical pressure the liquid does not boil over the whole range")

    def advantage(x: float) -> float:  # of the light component, ln(K_light / K_heavy)
        K = _boil(th, [x, 1 - x], P)[1]
        return math.log(K[0] / K[1])

    values: list[tuple[float, float]] = []
    vapour: list[float] = []
    missing = False
    for x in _GRID:
        try:
            T, K = _boil(th, [x, 1 - x], P)
        except Exception:  # noqa: BLE001 — near an azeotrope the two phases can be too alike to be told apart
            missing = True
            continue
        values.append((x, math.log(K[0] / K[1])))
        vapour.append(K[0] * x)
        # Over a stable liquid, more of a component in the liquid gives more of it in the vapour.
        if (not missing and len(vapour) > 1 and vapour[-1] < vapour[-2] - 1e-6) or (th.package in _CAN_SPLIT and splits(th.flasher.liquid, T, P, [x, 1 - x])):
            ref = "synthesis.screening:screen"
            return [Reason(code="second_liquid", params={"components": [light, heavy]}, figures=[
                _figure("temperature", T, "K", ref), _figure("pressure", P, "Pa", ref), _figure(f"x_{light}", x, "1", ref)])]
    found = []
    for (a, fa), (b, fb) in zip(values, values[1:]):
        if fa * fb < 0:
            try:
                x = float(brentq(advantage, a, b, xtol=1e-9))
                T = _boil(th, [x, 1 - x], P)[0]
            except Exception:  # noqa: BLE001 — as above: between two points a twentieth apart
                x = a + (b - a) * fa / (fa - fb)
                T = _boil(th, [a, 1 - a], P)[0]
            found.append(_azeotrope([light, heavy], T, P, [x, 1 - x]))
    if found:
        return found
    if missing or not values:
        raise ValueError("the boiling liquid is not known over the whole range")
    if max(v for _, v in values) <= 0:
        raise DiagramError("sequence_order", light=light, heavy=heavy)
    return []


def _azeotrope(ids: list[str], T: float, P: float, x: list[float]) -> Reason:
    ref = "synthesis.screening:screen"
    return Reason(code="azeotrope", params={"components": ids}, figures=[
        _figure("temperature", T, "K", ref), _figure("pressure", P, "Pa", ref),
        *(_figure(f"x_{c}", v, "1", ref) for c, v in zip(ids, x))])


def obstacles(fs: Flowsheet, ids: list[str], P: float) -> tuple[list[Reason], list[str]]:
    """What rules out sharp splits at P, and the issue codes of checks that could not be made."""
    found: list[Reason] = []
    failed: list[str] = []
    for light, heavy in itertools.combinations(ids, 2):
        try:
            found += _pair(fs, light, heavy, P)
        except DiagramError:
            raise
        except Exception:  # noqa: BLE001 — above a critical point, or no convergence: not known, not absent
            failed.append("diagram_no_equilibrium")
    if not found and fs.thermo.package in _TERNARY_AZEOTROPES:
        from .. import ternary

        for three in itertools.combinations(ids, 3):
            try:
                mix = ternary._Mixture(fs, {"components": list(three)}, _TERNARY_AZEOTROPES)
                middle = sum(float(p.solve_property(P)) for p in mix.vapor_pressures) / 3
                for x in ternary._ternary_azeotropes(lambda x: mix.boil(x, P, middle)):
                    found.append(_azeotrope(list(three), mix.boil(x, P, middle)[0], P, [float(v) for v in x]))
            except Exception:  # noqa: BLE001 — as above
                failed.append("diagram_no_equilibrium")
    return found, sorted(set(failed))


def _estimate(candidate: Candidate, comparison: Comparison, th: _Thermo, store=None) -> tuple[list[Figure], Reason | None]:
    """The numbers of the shortcut columns, and why they are not to be relied on, if so."""
    ref = "adapters.reference:shortcut_column"
    result = None
    if store is not None:
        try:
            result = store.estimate(candidate)
        except Exception:
            # Repeat through the adapter for its normal diagnostic and issue target.
            result = None
    if result is None:
        result = _load_engine("reference").simulate(candidate.document)
    if not result.converged:
        issue = next(i for i in result.issues if i.severity == Severity.ERROR)
        unit = issue.target.id if issue.target is not None and issue.target.id else candidate.columns[0].unit
        return [], Reason(code="shortcut_failed", params={"unit": unit, "issue": issue.code})
    results = result.document["results"]
    plan = utilities(result.document, {})
    if not plan["complete"] and len(comparison.problem.components) not in (4, 5) and not comparison.problem.extended:
        return [], Reason(code="screening_not_possible", params={"issue": plan["issues"][0].code})
    figures = []
    for column in candidate.columns:
        figures += [_figure(name, results["units"][column.unit][name]["value"], of, ref, unit=column.unit)
                    for name, of in (("reboiler_duty", "W"), ("stages", "1"), ("reflux_ratio", "1"))]
    if not plan["complete"]:
        return figures, Reason(code="screening_not_possible", params={"issue": plan["issues"][0].code})
    # The price list is per 8000 h; the ratio of two sequences does not depend on the hours.
    figures.insert(0, _figure("screening_measure", plan["totals"]["annual_cost"]["value"], "USD/year", "utilities.utilities"))

    ports = {(s["from"]["unit"], s["from"]["port"]): s["id"] for s in candidate.document["streams"]}
    specs = {u["id"]: u["specs"] for u in candidate.document["units"]
             if u["type"] == "shortcut_column"} if comparison.problem.pressure_selection is not None else None
    doubt: Reason | None = None
    for column in candidate.columns:
        P = comparison.problem.pressure if specs is None else specs[column.unit]["pressure"]["value"]
        light, heavy = (th.ids.index(c) for c in column.keys)
        ends = []
        for port in ("distillate", "bottoms"):
            x = results["streams"][ports[column.unit, port]]["mole_fractions"]
            K = _boil(th, [x.get(c, 0.0) for c in th.ids], P)[1]
            ends.append(K[light] / K[heavy])
        low, high = min(ends), max(ends)
        numbers = [_figure("volatility_top", ends[0], "1", ref, unit=column.unit), _figure("volatility_bottom", ends[1], "1", ref, unit=column.unit)]
        figures += numbers
        assumption = "key_volatility" if low < LOWEST_VOLATILITY else "constant_volatility" if high > VOLATILITY_RANGE * low else None
        if assumption and doubt is None:
            doubt = Reason(code="assumption_not_met", params={"unit": column.unit, "assumption": assumption}, figures=numbers)
    for target, fed in zip(comparison.problem.product_targets, product_flows(comparison.problem)):
        state = results["streams"][candidate.products[target.component]]
        x = sum(state["mole_fractions"].get(c, 0.0) for c in target.members)
        recovery = x * state["molar_flow"]["value"] / fed
        if doubt is None and (x < target.purity - PRODUCT_TOLERANCE or recovery < target.recovery - PRODUCT_TOLERANCE):
            stream = candidate.products[target.component]
            unit = next(s["from"]["unit"] for s in candidate.document["streams"] if s["id"] == stream)
            doubt = Reason(code="assumption_not_met", params={"unit": unit, "assumption": "sharp_split"}, figures=[
                _figure("purity", x, "1", ref, stream=stream), _figure("recovery", recovery, "1", ref, stream=stream)])
    return figures, doubt


def _screen_pressures(comparison: Comparison, fs: Flowsheet) -> Comparison:
    from .evaluate import _allocation
    from .pressure import _catalogue, select

    problem = comparison.problem
    th = _Thermo(fs)
    catalogue, allocation = _catalogue(), _allocation(problem)

    @cache
    def check(pressure):
        return obstacles(fs, problem.components, pressure)

    selected = []
    for original in comparison.candidates:
        candidate, failure = select(original, problem, th, allocation, catalogue, check)
        if failure is not None:
            screening = Screening(status="kept", reasons=[failure])
        else:
            figures, doubt = _estimate(candidate, comparison, th)
            figures.extend(_figure("pressure", u["specs"]["pressure"]["value"], "Pa",
                                   "synthesis.pressure:select", unit=u["id"])
                           for u in candidate.document["units"] if u["type"] == "shortcut_column")
            # The common-pressure elimination calibration does not apply here.
            reason = doubt or Reason(code="screening_not_possible", params={"issue": "not_validated"})
            screening = Screening(status="kept", reasons=[reason], figures=figures)
        selected.append(candidate.model_copy(update={"screening": screening, "rigorous": Rigorous(),
                                                     "heat_integration": None,
                                                     "cost": Cost(), "verdict": Verdict(),
                                                     "validation": "not_validated"}))
    return comparison.model_copy(update={"candidates": selected, "halted": [], "basis": None, "search": None})


def screen(comparison: Comparison) -> Comparison:
    """The same comparison with `screening` filled in for every candidate, or halted. Raises DiagramError for a wrong order."""
    problem = comparison.problem
    fs = load(comparison.candidates[0].document)
    if problem.pressure_selection is not None:
        return _screen_pressures(comparison, fs)
    found, failed = obstacles(fs, problem.components, problem.pressure)
    if found:
        halted = comparison.model_copy(update={"halted": found})
        if problem.feed_flash is not None:
            from .feed_flash import screen_options

            return screen_options(halted)
        return halted
    screened: list[Screening] = []
    if failed:  # an azeotrope may have been missed, so nothing may be left out
        screened = [Screening(status="kept", reasons=[Reason(code="screening_not_possible", params={"issue": code}) for code in failed])
                    for _ in comparison.candidates]
    else:
        th = _Thermo(fs)  # the same in every candidate
        store = SeparationStore(fs, problem, th) if len(problem.components) in (4, 5) and not problem.extended else None
        estimates = [_estimate(c, comparison, th, store) for c in comparison.candidates]
        sure = [(figures[0], c.id) for (figures, doubt), c in zip(estimates, comparison.candidates) if doubt is None]
        best, best_id = min(sure, key=lambda entry: entry[0].value) if sure else (None, "")
        for (figures, doubt), candidate in zip(estimates, comparison.candidates):
            if problem.extended:
                reason = doubt or Reason(code="screening_not_possible", params={"issue": "not_validated"})
                screened.append(Screening(status="kept", reasons=[reason], figures=figures))
                continue
            if doubt is not None or best is None:
                screened.append(Screening(status="kept", reasons=[doubt] if doubt else [], figures=figures))
                continue
            measure = figures[0]
            numbers = [measure, best.model_copy(update={"quantity": "best_measure"}),
                       _figure("screening_error", SCREENING_ERROR, "1", "docs/VALIDATION.md")]
            if candidate.id == best_id:
                reason = Reason(code="best_of_screening", figures=[measure])
            else:
                worse = measure.value > (1 + SCREENING_ERROR) * best.value
                reason = Reason(code="clearly_worse" if worse else "within_screening_error", params={"best": best_id}, figures=numbers)
            screened.append(Screening(status="eliminated" if reason.code == "clearly_worse" else "kept", reasons=[reason], figures=figures))
    result = comparison.model_copy(update={"candidates": [
        c.model_copy(update={"screening": s, "heat_integration": None})
        for c, s in zip(comparison.candidates, screened)]})
    if problem.feed_flash is not None:
        from .feed_flash import screen_options

        return screen_options(result)
    return result


def screening(data: dict[str, Any]) -> dict[str, Any]:
    """`screen` for a comparison in JSON: {"ok", "comparison", "issues"}; never raises for bad input."""
    try:
        return {"ok": True, "comparison": screen(Comparison.model_validate(data)).to_dict(), "issues": []}
    except DiagramError as exc:
        return {"ok": False, "comparison": None, "issues": [_issue(Severity.ERROR, exc.code, **exc.params)]}
    except (ValidationError, ValueError, TypeError) as exc:
        return {"ok": False, "comparison": None, "issues": [_issue(Severity.ERROR, "invalid_document", where="comparison", detail=str(exc)[:200])]}
