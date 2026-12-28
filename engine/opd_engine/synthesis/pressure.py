"""D982, finite utility-based pressure selection for simple columns.

The existing shortcut solver supplies the duties, and the default WVU
catalogue supplies utility temperatures and USD/J. Each candidate uses a
single pressure per column and an isenthalpic inlet pressure adjustment
through the column model. Equipment for that adjustment is outside scope.
"""
from __future__ import annotations

from copy import deepcopy
import math

from ..adapters.reference import _solve_feed, _solve_shortcut_column
from ..diagrams import DiagramError
from ..models import Quantity, load
from ..utilities import _fits, default_utilities, utilities
from .contract import Reason

ATMOSPHERIC = 101325.0  # Pa, one standard atmosphere
APPROACH = 10.0  # K, utilities._calculate default
PORTS = ("distillate", "bottoms")


def _catalogue():
    return {name: entry for name, entry in default_utilities().items()
            if entry["kind"] == "cooling" or entry["medium"] == "steam"}


def _cheapest(catalogue, kind, temperature):
    return min((entry["price"] for entry in catalogue.values()
                if entry["kind"] == kind and _fits(entry, temperature, temperature, APPROACH)), default=None)


def _compositions(problem, column, allocation):
    """Aggregate planned product-component rates into each outlet composition."""
    rates, pure, losses = allocation
    ids = problem.components
    for side in (column.distillate, column.bottoms):
        flows = [0.0] * len(ids)
        total = sum(rates[ids.index(c)] for c in side)
        for component in side:
            i = ids.index(component)
            flows[i] += pure[i]
            if i > 0:
                flows[i - 1] += losses[i - 1][0]
            if i < len(ids) - 1:
                flows[i + 1] += losses[i][1]
        yield [flow / total for flow in flows]


def _boundaries(thermo, catalogue, top, bottom, decomposition):
    targets = []
    for utility in catalogue.values():
        cold = utility["kind"] == "cooling"
        ends = (utility["supply_temperature"], utility["return_temperature"])
        targets.append((top, max(ends) + APPROACH) if cold else (bottom, min(ends) - APPROACH))
    if decomposition is not None:
        targets.append((bottom, decomposition))

    for composition, temperature in targets:
        try:
            state = thermo.flash_raw(composition, T=temperature, VF=0.0)
            if state.gas is not None and state.liquid0 is not None:
                yield float(state.P)
        except Exception:
            # A failed saturation flash defines no boundary for this property method.
            continue


def _candidate_pressures(boundaries, common, critical):
    points = sorted({p for p in (ATMOSPHERIC, common, *boundaries) if ATMOSPHERIC <= p < critical})
    return sorted([*points, *(a + (b - a) / 2 for a, b in zip(points, points[1:]))])


def _below_decomposition(temperatures, limit):
    return limit is None or max(temperatures) < limit


def select(candidate, problem, thermo, allocation, catalogue, check):
    """Select each shortcut pressure, or explain why the train has no qualified selection."""
    fs = load(candidate.document)
    critical = min(thermo.constants.Pcs)
    limit = problem.pressure_selection.decomposition_temperature
    doc = deepcopy(candidate.document)
    units = {u["id"]: u for u in doc["units"]}
    inlets = {s.to.unit: s.id for s in fs.streams}
    outlets = {}
    for stream in fs.streams:
        outlets.setdefault(stream.from_.unit, {})[stream.from_.port] = stream.id
    feed_unit = next(u for u in fs.units if u.type == "feed")
    feed_ports = outlets[feed_unit.id]
    try:
        feed, _ = _solve_feed(feed_unit, {}, feed_ports, thermo, fs)
    except Exception:
        return candidate, Reason(code="screening_not_possible", params={"issue": "sequence_feed"})
    states = {feed_ports[port]: state for port, state in feed.items()}
    for column in candidate.columns:
        uid = column.unit
        unit = fs.unit(uid)
        top, bottom = _compositions(problem, column, allocation)
        boundaries = _boundaries(thermo, catalogue, top, bottom, limit)
        trials = []
        issue = "diagram_no_equilibrium"
        for pressure in _candidate_pressures(boundaries, problem.pressure, critical):
            specs = {**unit.specs, "pressure": Quantity(value=pressure, unit="Pa")}
            try:
                products, values = _solve_shortcut_column(
                    unit.model_copy(update={"specs": specs}), {"in": states[inlets[uid]]}, outlets[uid], thermo, fs)
            except Exception:
                # No shortcut duties for this point.
                continue
            temperatures = [products[port].T for port in PORTS]
            if not _below_decomposition(temperatures, limit):
                issue = "out_of_range"
                continue
            cooling = _cheapest(catalogue, "cooling", temperatures[0])
            heating = _cheapest(catalogue, "heating", temperatures[1])
            if cooling is None or heating is None:
                issue = "no_utility"
                continue
            condenser = values["condenser_duty"]["value"]
            reboiler = values["reboiler_duty"]["value"]
            if not condenser < 0 < reboiler:
                continue
            cost = -condenser * cooling + reboiler * heating
            if math.isfinite(cost):
                trials.append((cost, pressure, products))
        for _, pressure, products in sorted(trials, key=lambda trial: trial[:2]):
            try:
                found, failed = check(pressure)
            except DiagramError as exc:
                issue = exc.code
                continue
            if found or failed:
                issue = found[0].code if found else failed[0]
                continue
            units[uid]["specs"]["pressure"]["value"] = pressure
            states.update({outlets[uid][port]: state for port, state in products.items()})
            break
        else:
            return candidate, Reason(code="shortcut_failed", params={"unit": uid, "issue": issue})
    return candidate.model_copy(update={"document": doc}), None


def has_selection(candidate):
    """The screened OPD document still contains all qualified pressures."""
    pressures = {f.source.unit: f.value for f in candidate.screening.figures if f.quantity == "pressure"}
    specs = {u["id"]: u["specs"] for u in candidate.document["units"] if u["type"] == "shortcut_column"}
    return all(pressures.get(c.unit) == specs[c.unit]["pressure"]["value"] for c in candidate.columns)


def rigorous_limits(doc, selection):
    """Yield failing unit and issue pairs from the actual solved point."""
    if selection.decomposition_temperature is not None:
        for unit, profile in doc["results"].get("profiles", {}).items():
            temperatures = profile["series"]["temperature"]["values"]
            if not _below_decomposition(temperatures, selection.decomposition_temperature):
                yield unit, "out_of_range"
    loads = {row["id"]: row for row in utilities(doc, {})["loads"]}
    for unit in (u["id"] for u in doc["units"] if u["type"] == "distillation_column"):
        for duty, kind in (("condenser_duty", "cooling"), ("reboiler_duty", "heating")):
            row = loads.get(f"{unit}/{duty}")
            if row is None or row["kind"] != kind or row["utility"] in (None, "fired_heat"):
                yield unit, "no_utility"
                break
