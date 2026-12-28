"""Verdict on every candidate of a comparison, and the report of evidence and reasons (T1375, D772).

    judge(comparison)  -> Comparison with `verdict` filled
    report(comparison) -> the report below, from the judged comparison

The verdict follows from what the other parts stored, in this order:

    halted by an azeotrope or a second liquid      undecided, for that reason
    left out by the screening                      rejected, with the reason and numbers of the screening
    not solved, not converged, or not costed       undecided, with the reason of that part
    four components and more                       undecided: outside the rigorous part of the prototype
    targets out of reach                           rejected, with what was required and reached
    solved and costed                              compared with the lowest annual cost, see below
    a part has not run yet                         pending

With C the annual cost and u its uncertainty, a candidate is `costlier` than the best one, and rejected, if

    ΔC = C − C_best > √(u² + u_best²)

and otherwise the two cannot be distinguished and both are accepted. The root of the sum of squares is the
propagation of uncorrelated uncertainties (JCGM 100:2008, eq. 10). Candidates share prices and cost
correlations, so their errors are positively correlated and the true uncertainty of ΔC is smaller (eq. 13):
the rule may call two candidates equal that differ, but does not claim a difference that is not there.

The report holds no text and no language: codes, names and figures, like the issues of the engine.
`web/locales/tools.json` has the sentence of each code in English and Turkish (`sequence_report`), and
`web/src/report/sequences.ts` joins them in the units of the user:

    {"version", "origin", "validation": "ternary" | "not_validated",
     "notes": [line],                       what to read first; codes of NOTES
     "halted": [line],                      why the comparison stopped, if it did
     "components": [{"id", "name", "letter"}],   the letters of `structure`
     "problem": [figure], "basis": [figure],     feed, targets, settings; economic basis
     "currency"?, "cost_year"?,
     "candidates": [{"id", "structure", "columns": [{"unit", "light_key", "heavy_key"}],
                     "status": accepted | rejected | undecided | pending, "reasons": [line],
                     "evidence": [{"part": screening | rigorous | cost, "status", "reasons": [line], "figures": [figure]}]}],
     "sources": [source]}                   as in contract.py
    line   = {"code", "params", "figures": [figure]}
    figure = {"quantity", "value", "unit", "source": number of the source, counted from 1, "component"?}

Numbers appear only as figures, so each one leads to its source. There is no reliability score. A comparison of
invented test data carries the note `fixture` first. Accepted candidates come first, the cheapest on top.
"""

from __future__ import annotations

import math
from typing import Any, Iterable

from pydantic import ValidationError

from ..adapter import Severity
from ..diagrams import _issue
from .contract import Candidate, Comparison, Figure, Reason, Source, Verdict

#: Note code -> its parameters (names and ids).
NOTES: dict[str, tuple[str, ...]] = {
    "fixture": (),
    "halted": (),
    "not_validated": (),
    "best": ("best",),
    "best_shared": ("best", "others"),
    "none_accepted": (),
    "undecided": ("candidates",),
    "pending": ("candidates",),
    "search_stopped": (),
    "search_budget": (),
}
_ORDER = ("accepted", "undecided", "pending", "rejected")
_JUDGE = Source(kind="calculation", ref="synthesis.report:judge")


def _verdict(comparison: Comparison, candidate: Candidate) -> Verdict | None:
    """What can be said without the other candidates; None if the cost decides."""
    rigorous, cost = candidate.rigorous, candidate.cost
    if comparison.halted:
        return Verdict(status="undecided", reasons=comparison.halted)
    if (candidate.screening.status == "eliminated" and rigorous.status in ("not_run", "not_solved")
            and not any(r.code == "budget_used" for r in rigorous.reasons)):
        return Verdict(status="rejected", reasons=candidate.screening.reasons)
    if candidate.validation == "not_validated":
        return Verdict(status="undecided", reasons=rigorous.reasons or [Reason(code="outside_rigorous_scope")])
    if rigorous.status == "infeasible":
        return Verdict(status="rejected", reasons=rigorous.reasons)
    if rigorous.status in ("not_converged", "not_solved"):
        return Verdict(status="undecided", reasons=rigorous.reasons)
    if cost.status in ("incomplete", "not_costed"):
        return Verdict(status="undecided", reasons=cost.reasons)
    if rigorous.status == "not_run" or cost.status == "not_run":
        return Verdict()
    return None


def difference_uncertainty(first: float, second: float) -> float:
    """D772 uncertainty of a difference for uncorrelated estimates."""
    return math.hypot(first, second)


def judge(comparison: Comparison) -> Comparison:
    """The comparison with a verdict on every candidate. Verdicts that it already has are replaced."""
    verdicts = {c.id: _verdict(comparison, c) for c in comparison.candidates}
    costed = [c for c in comparison.candidates if verdicts[c.id] is None]
    if costed:
        best = min(costed, key=lambda c: c.cost.annual_cost.value)  # type: ignore[union-attr]
        lowest = best.cost.annual_cost
        shared: list[Reason] = []
        for c in costed:
            if c is best:
                continue
            own = c.cost.annual_cost
            difference = Figure(quantity="difference", value=own.value - lowest.value, unit=own.unit, source=_JUDGE)
            uncertainty = Figure(quantity="uncertainty", value=difference_uncertainty(c.cost.uncertainty.value, best.cost.uncertainty.value), unit=own.unit, source=_JUDGE)
            if difference.value > uncertainty.value:
                verdicts[c.id] = Verdict(status="rejected", reasons=[Reason(code="costlier", params={"best": best.id}, figures=[
                    own.model_copy(update={"quantity": "annual_cost"}), lowest.model_copy(update={"quantity": "best_cost"}), difference, uncertainty])])
            else:
                verdicts[c.id] = Verdict(status="accepted", reasons=[
                    Reason(code="cannot_be_distinguished", params={"other": best.id}, figures=[difference, uncertainty])])
                shared.append(Reason(code="cannot_be_distinguished", params={"other": c.id}, figures=[difference, uncertainty]))
        verdicts[best.id] = Verdict(status="accepted", reasons=[
            Reason(code="lowest_cost", figures=[lowest.model_copy(update={"quantity": "annual_cost"})]), *shared])
    judged = [c.model_copy(update={"verdict": verdicts[c.id]}) for c in comparison.candidates]
    # Built anew, so that the rules of the contract hold for the verdicts too.
    return Comparison.model_validate(comparison.model_copy(update={"candidates": judged}).to_dict())


class _Sources:
    """Numbers the sources in the order in which the figures use them."""

    def __init__(self) -> None:
        self.found: list[Source] = []

    def figure(self, figure: Figure, component: str | None = None) -> dict[str, Any]:
        if figure.source not in self.found:
            self.found.append(figure.source)
        return {"quantity": figure.quantity, "value": figure.value, "unit": figure.unit,
                "source": self.found.index(figure.source) + 1, **({"component": component} if component else {})}

    def lines(self, reasons: Iterable[Reason]) -> list[dict[str, Any]]:
        return [{"code": r.code, "params": r.params, "figures": [self.figure(f) for f in r.figures]} for r in reasons]


def _notes(comparison: Comparison, order: list[Candidate]) -> list[dict[str, Any]]:
    of = {status: [c.id for c in order if c.verdict.status == status] for status in _ORDER}
    accepted, notes = of["accepted"], []

    def note(code: str, **params: str | list[str]) -> None:
        notes.append({"code": code, "params": params, "figures": []})

    if comparison.origin == "fixture":
        note("fixture")
    if comparison.halted:
        note("halted")
        return notes
    if any(c.validation == "not_validated" for c in order):
        note("not_validated")
        return notes
    if len(accepted) == 1:
        note("best", best=accepted[0])
    elif accepted:
        note("best_shared", best=accepted[0], others=accepted[1:])
    elif not of["pending"]:
        note("none_accepted")
    if accepted and of["undecided"]:
        note("undecided", candidates=of["undecided"])
    if of["pending"]:
        note("pending", candidates=of["pending"])
    if comparison.search is not None and comparison.search.stopped != "finished":
        note("search_stopped" if comparison.search.stopped == "user" else "search_budget")
    return notes


def _problem(comparison: Comparison, sources: _Sources) -> list[dict[str, Any]]:
    problem = comparison.problem

    def given(quantity: str, value: float, unit: str, ref: str, component: str | None = None) -> dict[str, Any]:
        return sources.figure(Figure(quantity=quantity, value=value, unit=unit, source=Source(kind="input", ref=ref)), component)

    figures = []
    feed_sources = [("feed", problem.feed)] if problem.feeds is None else [
        (f"feeds[{i}]", feed) for i, feed in enumerate(problem.feeds)]
    for ref, feed in feed_sources:
        figures += [given(name, value.value, value.unit, ref) for name in ("molar_flow", "temperature", "vapor_fraction", "pressure")
                    if (value := getattr(feed, name)) is not None]
        figures += [given("mole_fraction", (feed.mole_fractions or {}).get(c, 0.0), "1", ref, c) for c in problem.components]
    ref = "targets" if problem.product_groups is None else "product_groups"
    for target in problem.product_targets:
        figures += [given("purity", target.purity, "1", ref, target.component),
                    given("recovery", target.recovery, "1", ref, target.component)]
    for group in problem.product_groups or []:
        for c, (low, high) in group.composition_ranges.items():
            figures += [given("composition_lower", low, "1", ref, c), given("composition_upper", high, "1", ref, c)]
    pressure = "column_pressure" if problem.pressure_selection is None else "trial_pressure"
    return [*figures, given(pressure, problem.pressure, "Pa", "pressure"),
            given("reflux_ratio_factor", problem.reflux_ratio_factor, "1", "reflux_ratio_factor")]


def _evidence(candidate: Candidate, sources: _Sources) -> list[dict[str, Any]]:
    """What each part found, for the parts that have run."""
    screening, rigorous, cost = candidate.screening, candidate.rigorous, candidate.cost
    products = [(f, p.component) for p in rigorous.products for f in (p.purity, p.recovery)]
    products += [(f, c) for p in rigorous.products for c, f in (p.composition or {}).items()]
    totals = [f for f in (cost.annual_cost, cost.uncertainty) if f is not None]
    parts: list[tuple[str, Any, list[tuple[Figure, str | None]]]] = [
        ("screening", screening, [(f, None) for f in screening.figures]),
        ("rigorous", rigorous, [*products, *((f, None) for f in rigorous.figures)]),
        ("cost", cost, [(f, None) for f in (*totals, *cost.figures)])]
    return [{"part": name, "status": part.status, "reasons": sources.lines(part.reasons), "figures": [sources.figure(f, c) for f, c in figures]}
            for name, part, figures in parts if part.status != "not_run"]


def _heat_evidence(candidate: Candidate, sources: _Sources) -> dict[str, Any]:
    link = candidate.heat_integration
    if link is None:
        return {}
    return {"heat_integration": {
        "status": link.status, "donor": link.donor, "receiver": link.receiver, "issues": link.issues,
        "figures": [sources.figure(f) for f in link.figures],
        "products": [sources.figure(f, p.component) for p in (link.rigorous.products if link.rigorous else [])
                     for f in (p.purity, p.recovery)],
    }}


def report(comparison: Comparison) -> dict[str, Any]:
    """The report of a comparison (shape above). It judges the comparison first."""
    judged = judge(comparison)
    ids = judged.problem.components
    names = {c["id"]: c.get("name", c["id"]) for c in judged.candidates[0].document["components"]} if judged.candidates else {}

    def place(c: Candidate) -> tuple[int, float]:
        return _ORDER.index(c.verdict.status), c.cost.annual_cost.value if c.cost.annual_cost else math.inf

    order = sorted(judged.candidates, key=place)
    sources = _Sources()
    basis = judged.basis
    result = {
        "version": judged.version, "origin": judged.origin,
        "validation": "ternary" if all(c.validation == "ternary" for c in order) else "not_validated",
        "notes": _notes(judged, order), "halted": sources.lines(judged.halted),
        "components": [{"id": c, "name": names.get(c, c), "letter": "ABCDEF"[k]} for k, c in enumerate(ids)],
        "problem": _problem(judged, sources),
        **({"pressure_selection": judged.problem.pressure_selection.model_dump()}
           if judged.problem.pressure_selection is not None else {}),
        **({"heat_integration": judged.problem.heat_integration.model_dump()}
           if judged.problem.heat_integration is not None else {}),
        **({"product_groups": [g.members for g in judged.problem.product_groups]}
           if judged.problem.product_groups is not None else {}),
        "basis": [sources.figure(f) for f in (basis.cost_index, basis.operating_hours, basis.capital_charge, *basis.utility_prices)] if basis else [],
        **({"currency": basis.currency, "cost_year": str(basis.cost_year)} if basis else {}),
        "candidates": [{"id": c.id, "structure": c.structure,
                        "columns": [{"unit": s.unit, "light_key": s.keys[0], "heavy_key": s.keys[1]} for s in c.columns],
                        "status": c.verdict.status, "reasons": sources.lines(c.verdict.reasons),
                        "evidence": _evidence(c, sources), **_heat_evidence(c, sources)} for c in order],
    }
    return {**result, "sources": [s.model_dump(exclude_none=True) for s in sources.found]}


def sequence_report(comparison: dict[str, Any]) -> dict[str, Any]:
    """{"ok", "comparison" with its verdicts, "report", "issues"}; never raises for bad input."""
    try:
        judged = judge(Comparison.model_validate(comparison))
    except (ValidationError, ValueError, TypeError) as exc:
        return {"ok": False, "comparison": None, "report": None,
                "issues": [_issue(Severity.ERROR, "invalid_document", where="comparison", detail=str(exc)[:200])]}
    return {"ok": True, "comparison": judged.to_dict(), "report": report(judged), "issues": []}
