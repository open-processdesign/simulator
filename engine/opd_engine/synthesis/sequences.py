"""Every sequence of simple distillation columns for an ordered mixture (T1371).

Request, SI: {"components"?: [ids from light to heavy], "feed": stream state (temperature and/or
vapor_fraction, pressure, molar_flow, mole_fractions), "targets": [{"component", "purity", "recovery"}],
"pressure"?: Pa of all columns (default: that of the feed), "reflux_ratio_factor"?: R/Rmin (default 1.2),
"pressure_selection"?: {"decomposition_temperature"?: K} to select pressures during screening,
"heat_integration"?: {"donor"?: "first" | "second"} for a rigorous ternary column pair}.
Use "feed_flash": {} for a same-pressure adiabatic flash ahead of a direct ternary train (D985).
Use `feeds` instead of `feed` to mix at the inlet, and `product_groups` instead of `targets`
to split only between contiguous product groups (D984).
`components` defaults to the order of the document. The order is taken as given; whether the volatilities
follow it is checked by the screening (T1372).

A simple column has one feed, two products and a sharp split between neighbours, so n components need
n − 1 columns, and the number of sequences is the Catalan number (2n − 2)!/(n!(n − 1)!): 2, 5, 14 and 42 for 3 to 6
components (Thompson and King, AIChE J. 18 (1972) 941, doi.org/10.1002/aic.690180510).

Each candidate is an ordinary flowsheet with shortcut columns. Their key recoveries come from the targets:
every pair of neighbours is split exactly once in any sequence, and what is lost in that split ends up in the
product of the neighbour. The losses allowed by purity and by recovery are shared equally between the two
splits of a component, so all candidates aim at the same products. Only the keys are counted; the small
amounts of the other components on the wrong side come out of the solution.
"""

from __future__ import annotations

from typing import Any, Iterator, Union

from pydantic import ValidationError

from ..adapter import Severity
from ..diagrams import DiagramError, _issue, _number, _subset
from ..models import FRACTION_TOLERANCE, Flowsheet, StreamState, load
from .contract import (MAX_COMPONENTS, MIN_COMPONENTS, RIGOROUS_COMPONENTS, Candidate, Column,
                       Comparison, FeedFlash, HeatIntegration, PressureSelection, Problem, ProductGroup, Target)

Tree = Union[int, tuple["Tree", "Tree"]]  # a component, or (distillate, bottoms) of a column
_LETTERS = "ABCDEF"
_DX, _DY = 200, 210  # px between units, as in the examples
REFLUX_RATIO_FACTOR = 1.2


def trees(first: int, last: int) -> Iterator[Tree]:
    """Every sequence for the components first … last; the lightest split comes first."""
    if first == last:
        yield first
    for split in range(first, last):
        for top in trees(first, split):
            for bottom in trees(split + 1, last):
                yield top, bottom


def _members(tree: Tree) -> list[int]:
    return [tree] if isinstance(tree, int) else _members(tree[0]) + _members(tree[1])


def key_losses(flows: list[float], targets: list[Target] | list[ProductGroup]) -> list[tuple[float, float]]:
    """For each pair of neighbours (i, i + 1): mol/s of i lost to the bottoms and of i + 1 lost to the distillate."""
    n = len(flows)
    sides = [1 if i in (0, n - 1) else 2 for i in range(n)]
    lost = [f * (1 - t.recovery) / s for f, t, s in zip(flows, targets, sides)]
    # impurity that the smallest amount of product allowed by the recovery can carry
    foreign = [f * t.recovery * (1 - t.purity) / t.purity / s for f, t, s in zip(flows, targets, sides)]
    return [(min(lost[i], foreign[i + 1]), min(lost[i + 1], foreign[i])) for i in range(n - 1)]


def product_flows(problem: Problem) -> list[float]:
    feed = problem.feed
    return [feed.molar_flow.value * sum(feed.mole_fractions[c] for c in t.members)
            for t in problem.product_targets]


def planned_losses(problem: Problem, flows: list[float]) -> list[tuple[float, float]]:
    targets = problem.product_targets
    losses = key_losses(flows, targets)
    if problem.product_groups is None:
        return losses
    feed = problem.feed
    key_limits = [
        [feed.molar_flow.value * feed.mole_fractions[c] * (1 - t.recovery) /
         (1 if i in (0, len(targets) - 1) else 2) for c in (t.members[0], t.members[-1])]
        for i, t in enumerate(targets)
    ]
    return [(min(down, key_limits[i][1]), min(up, key_limits[i + 1][0]))
            for i, (down, up) in enumerate(losses)]


def _document(fs: Flowsheet, problem: Problem, tree: Tree) -> tuple[dict[str, Any], str, list[Column], dict[str, str]]:
    ids = problem.components
    fractions = problem.feed.mole_fractions or {}
    flow = problem.feed.molar_flow.value  # type: ignore[union-attr]
    left = [flow * fractions[c] for c in ids]  # of each component on its way through the sequence, keys only
    groups = [t.members for t in problem.product_targets]
    losses = planned_losses(problem, product_flows(problem))
    indices = {c: i for i, c in enumerate(ids)}

    def q(value: float, unit: str) -> dict[str, Any]:
        return {"value": value, "unit": unit}

    units: list[dict[str, Any]] = [{"id": "FEED-1", "type": "feed", "label": "Feed"}]
    streams: list[dict[str, Any]] = []
    layout: dict[str, dict[str, float]] = {}
    columns: list[Column] = []
    products: dict[str, str] = {}
    deepest = 0

    def connect(source: tuple[str, str], target: tuple[str, str], state: dict[str, Any] | None = None) -> str:
        name = f"S{len(streams) + 1}"
        streams.append({"id": name, "from": {"unit": source[0], "port": source[1]}, "to": {"unit": target[0], "port": target[1]},
                        **({"state": state} if state else {})})
        return name

    def place(part: Tree, source: tuple[str, str], depth: int, state: dict[str, Any] | None = None) -> float:
        """Adds the column or product fed from `source` and returns its height on the sheet."""
        nonlocal deepest
        if isinstance(part, int):
            name = f"PROD-{part + 1}"
            members = groups[part]
            products[members[0]] = connect(source, (name, "in"))
            label = fs.components[indices[members[0]]].name if len(members) == 1 else (
                " / ".join(fs.components[indices[c]].name for c in members)[:60])
            units.append({"id": name, "type": "product", "label": label})
            layout[name] = {"x": 0, "y": part * _DY}
            return part * _DY
        deepest = max(deepest, depth)
        above, below = _members(part[0]), _members(part[1])
        top = [c for i in above for c in groups[i]]
        bottom = [c for i in below for c in groups[i]]
        light, heavy = indices[top[-1]], indices[bottom[0]]
        name = f"T-{len(columns) + 1}"
        columns.append(Column(unit=name, distillate=top, bottoms=bottom))
        down, up = losses[above[-1]]
        specs = {"lk_recovery": q(1 - down / left[light], "1"), "hk_recovery": q(1 - up / left[heavy], "1"),
                 "reflux_ratio_factor": q(problem.reflux_ratio_factor, "1"), "pressure": q(problem.pressure, "Pa")}
        left[light] -= down
        left[heavy] -= up
        units.append({"id": name, "type": "shortcut_column", "label": f"{ids[light]} / {ids[heavy]}"[:60], "specs": specs,
                      "options": {"light_key": ids[light], "heavy_key": ids[heavy]}})
        connect(source, (name, "in"), state)
        y = (place(part[0], (name, "distillate"), depth + 1) + place(part[1], (name, "bottoms"), depth + 1)) / 2
        layout[name] = {"x": depth * _DX, "y": y}
        return y

    if problem.feeds is None:
        y = place(tree, ("FEED-1", "out"), 1, problem.feed.model_dump(by_alias=True, exclude_none=True))
        layout["FEED-1"] = {"x": 0, "y": y}
    else:
        units.append({"id": "MIX-1", "type": "mixer", "label": "Feed mixer"})
        for index, feed in enumerate(problem.feeds, start=1):
            uid = f"FEED-{index}"
            if index > 1:
                units.append({"id": uid, "type": "feed", "label": f"Feed {index}"})
            connect((uid, "out"), ("MIX-1", f"in{index}"), feed.model_dump(by_alias=True, exclude_none=True))
        y = place(tree, ("MIX-1", "out"), 2)
        layout["MIX-1"] = {"x": _DX, "y": y}
        for index in range(1, len(problem.feeds) + 1):
            layout[f"FEED-{index}"] = {"x": 0, "y": y + (index - (len(problem.feeds) + 1) / 2) * _DY}
    for name in layout:
        if name.startswith("PROD-"):
            layout[name]["x"] = (deepest + 1) * _DX
    description = "Generated sequence of simple columns, designed with the shortcut method."
    if len(ids) > RIGOROUS_COMPONENTS:
        description += " Results for four components and more are not validated."
    if problem.pressure_selection is not None:
        description = "Generated sequence for utility-based column pressure screening. Not validated."
    if problem.extended:
        description = "Generated sequence with an extended feed or product basis. Not validated."
    letters = dict(zip(ids, _LETTERS))
    structure = ", ".join("/".join("".join(letters[c] for c in side) for side in (s.distillate, s.bottoms)) for s in columns)
    setup = fs.to_dict()
    return {"format": "opd-flowsheet", "version": "0.1", "name": f"Sequence {structure}", "description": description,
            "components": setup["components"], "thermo": setup["thermo"], "units": units, "streams": streams,
            "layout": layout}, structure, columns, products


def _feed(data: Any, ids: list[str], *, allow_absent: bool = False) -> StreamState:
    try:
        feed = StreamState.model_validate(data)
    except ValidationError:
        raise DiagramError("sequence_feed") from None
    given = feed.model_dump(exclude_none=True)
    for name, unit in (("pressure", "Pa"), ("molar_flow", "mol/s")):
        quantity = given.get(name)
        if quantity is None:
            raise DiagramError("missing_spec", target="feed", spec=name)
        if quantity["unit"] != unit:
            raise DiagramError("sequence_feed")
        _number({name: quantity["value"]}, name)
    if sum(k in given for k in ("temperature", "vapor_fraction")) != 1 or feed.solids:
        raise DiagramError("sequence_feed")
    fractions = feed.mole_fractions or {}
    # A component that is left out of the comparison may be listed with zero, as the app does.
    if any(x > 0 for c, x in fractions.items() if c not in ids) or abs(sum(fractions.values()) - 1) > FRACTION_TOLERANCE:
        raise DiagramError("sequence_feed")
    for c in ids:
        if not allow_absent and not fractions.get(c, 0) > 0:
            raise DiagramError("sequence_absent", component=c)
    return feed.model_copy(update={"mole_fractions": {c: fractions.get(c, 0.0) for c in ids}})


def _combine(feeds: list[StreamState], ids: list[str]) -> StreamState:
    """Material basis only. The flowsheet mixer calculates the thermal state."""
    total = sum(f.molar_flow.value for f in feeds)
    # Match the adapter's normalisation of submitted compositions within tolerance.
    shares = [f.molar_flow.value / sum(f.mole_fractions.values()) for f in feeds]
    fractions = {c: sum(rate * f.mole_fractions[c] for rate, f in zip(shares, feeds)) / total for c in ids}
    for c in ids:
        if not fractions[c] > 0:
            raise DiagramError("sequence_absent", component=c)
    return StreamState(pressure=min((f.pressure for f in feeds), key=lambda p: p.value),
                       molar_flow={"value": total, "unit": "mol/s"}, mole_fractions=fractions)


def _problem(doc: dict[str, Any], request: dict[str, Any]) -> tuple[Flowsheet, Problem]:
    fs = load({"format": "opd-flowsheet", "version": "0.1", "name": doc.get("name") or "draft", "components": doc.get("components", []),
               "thermo": doc.get("thermo", {"package": "PR"}), "units": [], "streams": []})
    ids = request.get("components", [c.id for c in fs.components])
    if not isinstance(ids, list) or not all(isinstance(c, str) for c in ids):
        raise DiagramError("invalid_option", target="components", option="components")
    if not MIN_COMPONENTS <= len(ids) <= MAX_COMPONENTS:
        raise DiagramError("sequence_components", count=len(ids), min=MIN_COMPONENTS, max=MAX_COMPONENTS)
    fs = _subset(fs, ids)
    keep = [k for k in fs.thermo.k_values if k.component in ids]
    if len(keep) < len(fs.thermo.k_values):
        fs = fs.model_copy(update={"thermo": fs.thermo.model_copy(update={"k_values": keep})})

    feeds = None
    if "feeds" in request:
        raw = request["feeds"]
        if "feed" in request or not isinstance(raw, list) or not raw:
            raise DiagramError("sequence_feed")
        if len(raw) == 1:
            feed = _feed(raw[0], ids)
        else:
            feeds = [_feed(entry, ids, allow_absent=True) for entry in raw]
            feed = _combine(feeds, ids)
    else:
        feed = _feed(request.get("feed"), ids)

    entries = request.get("targets")
    targets, groups = [], None
    if "product_groups" in request:
        raw = request["product_groups"]
        if "targets" in request or not isinstance(raw, list) or len(raw) < 2:
            raise ValueError("provide either targets or at least two product groups")
        groups = [ProductGroup.model_validate(group) for group in raw]
        if [c for group in groups for c in group.members] != ids:
            raise ValueError("product groups must partition the ordered components")
        if all(len(g.members) == 1 and not g.composition_ranges for g in groups):
            targets = [Target(component=g.component, purity=g.purity, recovery=g.recovery) for g in groups]
            groups = None
    else:
        entries = [t for t in entries if isinstance(t, dict)] if isinstance(entries, list) else []
        for c in ids:
            own = [t for t in entries if t.get("component") == c]
            try:
                if len(own) != 1:
                    raise DiagramError("sequence_target", component=c)
                targets.append(Target.model_validate(own[0]))
            except ValidationError:
                raise DiagramError("sequence_target", component=c) from None
    pressure = _number(request, "pressure") if request.get("pressure") is not None else feed.pressure.value
    factor = _number(request, "reflux_ratio_factor", 1.0) if request.get("reflux_ratio_factor") is not None else REFLUX_RATIO_FACTOR
    selection = request.get("pressure_selection")
    heat = request.get("heat_integration")
    flash = request.get("feed_flash")
    return fs, Problem(components=ids, feed=feed, targets=targets, pressure=pressure, reflux_ratio_factor=factor,
                       pressure_selection=None if selection is None else PressureSelection.model_validate(selection),
                       heat_integration=None if heat is None else HeatIntegration.model_validate(heat),
                       feeds=feeds, product_groups=groups,
                       feed_flash=None if flash is None else FeedFlash.model_validate(flash))


def generate(doc: dict[str, Any], request: dict[str, Any]) -> Comparison:
    """All candidates, not yet calculated. Raises DiagramError for input it cannot use."""
    fs, problem = _problem(doc, request)
    n = len(problem.components)
    candidates = []
    for k, tree in enumerate(trees(0, len(problem.product_targets) - 1), start=1):
        document, structure, columns, products = _document(fs, problem, tree)
        candidates.append(Candidate(id=f"SEQ-{k}", structure=structure, columns=columns, products=products, document=document,
                                    validation="ternary" if n <= RIGOROUS_COMPONENTS
                                    and not problem.extended and problem.pressure_selection is None
                                    and problem.heat_integration is None
                                    and problem.feed_flash is None
                                    else "not_validated"))
    return Comparison(problem=problem, candidates=candidates)


def sequences(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """{"ok", "comparison", "issues"}; never raises for bad input."""
    try:
        return {"ok": True, "comparison": generate(doc, request).to_dict(), "issues": []}
    except DiagramError as exc:
        return {"ok": False, "comparison": None, "issues": [_issue(Severity.ERROR, exc.code, **exc.params)]}
    except (ValidationError, ValueError, TypeError, OverflowError) as exc:
        return {"ok": False, "comparison": None, "issues": [_issue(Severity.ERROR, "invalid_document", where="document", detail=str(exc)[:200])]}
