"""Common-basis screening of complete material routes in the D960 library (D975)."""

from __future__ import annotations

import json
import math
from collections.abc import Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path

from pydantic import Field, FiniteFloat, ValidationError

from ..costing import costing
from ..price_records import price_records
from ..runtime import simulate
from ..utilities import utilities
from .metadata import Strict, Template

_CAPACITY_REL_TOL = 1e-6
_NO_EQUIPMENT = {"feed", "product", "mixer", "splitter"}
_OPEN_LOOP_CODES = {"unconnected_port", "recycle_not_converged", "recycle_pressure_falls"}


@dataclass(frozen=True)
class Route:
    """An audited OPD boundary. Product entries map to (component id, stream id)."""

    example: str
    products: Mapping[str, tuple[str, str]]
    feeds: Mapping[str, str]  # stream id to shared price key for the raw feed grade
    scale_load: bool = False

    @property
    def id(self) -> str:
        return Path(self.example).name.removesuffix(".opd.json")


_ROUTES = (
    Route("hda-benzene-plant-template.opd.json", {"benzene": ("benzene", "S15")},
          {"S1": "hda-toluene-feed", "S3": "hda-hydrogen-feed"}, scale_load=True),
    Route("templates/patil-direct.opd.json",
          {"benzene": ("benzene", "S2"), "toluene": ("toluene", "S4"), "p-xylene": ("p-xylene", "S5")},
          {"S1": "patil-system-1-aromatics"}),
    Route("templates/patil-indirect.opd.json",
          {"benzene": ("benzene", "S3"), "toluene": ("toluene", "S4"), "p-xylene": ("p-xylene", "S5")},
          {"S1": "patil-system-1-aromatics"}),
    Route("acetone-absorber-stripper.opd.json", {"acetone": ("acetone", "S8")},
          {"S1": "acetone-laden-air", "S2": "makeup-water"}),
    Route("butanol-water-decanter.opd.json", {"butanol": ("butanol", "S9")}, {"S1": "wet-butanol"}),
    Route("two-stage-co2-membranes.opd.json", {"co2": ("co2", "S9")}, {"S1": "coal-flue-gas"}),
    Route("baking-soda-carbonation.opd.json", {"nahco3": ("nahco3", "S7")},
          {"S1": "sodium-carbonate-solution", "S2": "carbonation-gas"}),
    Route("salt-works-recycle.opd.json", {"nacl": ("nacl", "S6")}, {"S1": "brine"}),
    Route("glauber-salt-neutralisation.opd.json", {"glauber": ("glauber", "S5")},
          {"S1": "sulfuric-acid-feed", "S2": "caustic-feed"}),
)


class _SourcedValue(Strict):
    value: FiniteFloat = Field(ge=0)
    source: str


class _Basis(Strict):
    capacity: FiniteFloat = Field(gt=0)
    purity: FiniteFloat = Field(gt=0, le=1)
    operating_hours: FiniteFloat = Field(gt=0, le=8784)
    year: int = Field(ge=1900, le=2200)
    cost_index: _SourcedValue
    feed_prices: dict[str, _SourcedValue] = Field(default_factory=dict)
    utility_prices: dict[str, _SourcedValue] = Field(default_factory=dict)


def route_inventory() -> dict[str, list[str]]:
    """Complete routes by designated product id, irrespective of costing coverage."""
    products: dict[str, list[str]] = {}
    for route in _ROUTES:
        for product in route.products:
            products.setdefault(product, []).append(route.id)
    return products


def routes_for_product(product: str, routes: Sequence[Route] = _ROUTES) -> tuple[Route, ...]:
    """Read the complete boundaries for an exact product ID without simulating."""
    return tuple(route for route in routes if product in route.products)


def compare_routes(product: str, basis: dict, *, examples: Path | None = None,
                   routes: Sequence[Route] = _ROUTES) -> dict:
    """Compare one component at a common mol/s, minimum mole fraction and cost year.

    Prices are USD/kg of fresh feed and USD/J of purchased utility. The index
    is on the scale expected by costing(). See docs/PRODUCT_ROUTES.md.
    Supply the examples directory explicitly when using an installed engine.
    """
    matched = routes_for_product(product, routes)
    result = {"ok": True, "product": product, "basis": None, "rows": [], "issues": []}
    if not matched:
        return result | {"status": "no route"}
    try:
        common = _Basis.model_validate(basis)
    except ValidationError as exc:
        fields = [".".join(map(str, issue["loc"])) for issue in exc.errors()]
        return result | {"ok": False, "status": "invalid basis",
                         "issues": [{"code": "invalid_basis", "fields": fields}]}
    if common.cost_index.value == 0:
        return result | {"ok": False, "status": "invalid basis",
                         "issues": [{"code": "invalid_basis", "fields": ["cost_index.value"]}]}

    root = examples if examples is not None else Path(__file__).resolve().parents[3] / "examples"
    rows = [_evaluate(root, route, product, common) for route in matched]
    status = "one route only" if len(rows) == 1 else "not comparable"
    if sum(row["refusal"] is None for row in rows) >= 2:
        status = "comparable"
    return result | {"status": status, "basis": common.model_dump(), "rows": rows}


def _cell(value: float, unit: str, source: str) -> dict:
    return {"value": value, "unit": unit, "source": source}


def _product_rate(doc: dict, outlet: str, component: str) -> tuple[float, float]:
    stream = doc["results"]["streams"][outlet]
    fluid_rate = stream["molar_flow"]["value"]
    fluid_purity = (stream.get("mole_fractions") or {}).get(component, 0.0)
    capacity = fluid_rate * fluid_purity
    solids = stream.get("solids") or {}
    if not solids:
        return capacity, fluid_purity

    from ..adapters.salt_components import COMPONENTS

    cas_by_id = {c["id"]: c["cas"] for c in doc["components"]}
    crystal_rates = {key: solid["mass_flow"] / COMPONENTS[cas_by_id[key]].mw
                     for key, solid in solids.items()}
    capacity += crystal_rates.get(component, 0.0)
    total = fluid_rate + math.fsum(crystal_rates.values())
    return capacity, capacity / total if total > 0 else 0.0


def _evaluate(root: Path, route: Route, product: str, basis: _Basis) -> dict:
    project = root / route.example
    sidecar = project.with_name(route.id + ".template.json")
    component, outlet = route.products[product]
    values: dict = {}
    row = {"route": route.id, "project": route.example, "source": route.example, "product_stream": outlet,
           "feed_price_keys": dict(route.feeds), "values": values, "refusal": None, "warnings": []}

    def refuse(code: str, **details) -> dict:
        return row | {"refusal": {"code": code, **details}}

    try:
        doc = json.loads(project.read_text(encoding="utf-8"))
        meta = Template.model_validate_json(sidecar.read_text(encoding="utf-8"))
        if meta.example != project.name:
            raise ValueError("Template and project references disagree")
        for var in meta.variables:
            var.value(doc)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return refuse("template_unavailable", detail=str(exc))
    row["source"] = meta.source
    doc.pop("results", None)
    units = {unit["id"]: unit["type"] for unit in doc["units"]}
    feeds = {s["id"] for s in doc["streams"] if units.get(s["from"]["unit"]) == "feed"}
    outlets = {s["id"] for s in doc["streams"] if units.get(s["to"]["unit"]) == "product"}
    if feeds != set(route.feeds) or outlet not in outlets:
        return refuse("open_loop", detail="Incomplete route boundary")

    def failed_solve(answer: dict) -> dict:
        codes = [issue["code"] for issue in answer["issues"]]
        return refuse("open_loop" if _OPEN_LOOP_CODES.intersection(codes) else "solve_failed", issues=codes)

    answer = simulate(doc)
    if not answer["converged"]:
        return failed_solve(answer)
    try:
        capacity, purity = _product_rate(answer["document"], outlet, component)
    except KeyError as exc:
        return refuse("product_rate_unavailable", detail=str(exc))
    factor = 1.0
    if route.scale_load and capacity > 0 and not math.isclose(capacity, basis.capacity, rel_tol=_CAPACITY_REL_TOL):
        factor = basis.capacity / capacity
        limits = {v.id: v.limits for v in meta.variables
                  if v.kind == "stream" and v.field == "molar_flow" and v.unit == "mol/s"}
        for stream in doc["streams"]:
            flow = (stream.get("state") or {}).get("molar_flow")
            if flow is None:
                continue
            scaled = flow["value"] * factor
            if stream["id"] in feeds:
                bound = limits.get(stream["id"])
                if bound is None or scaled <= 0 or not bound.lower <= scaled <= bound.upper:
                    return refuse("outside_template_range", stream=stream["id"], source=meta.source)
            flow["value"] = scaled
        answer = simulate(doc)
        if not answer["converged"]:
            return failed_solve(answer)
        try:
            capacity, purity = _product_rate(answer["document"], outlet, component)
        except KeyError as exc:
            return refuse("product_rate_unavailable", detail=str(exc))
    source = f"reference simulation of {route.example}, stream {outlet}"
    values.update(capacity=_cell(capacity, "mol/s", source), purity=_cell(purity, "1", source),
                  scale=_cell(factor, "1", f"D975 using {meta.source}"))
    if not math.isclose(capacity, basis.capacity, rel_tol=_CAPACITY_REL_TOL):
        code = "capacity_not_reached" if route.scale_load else "outside_template_range"
        return refuse(code, required=basis.capacity)
    if purity < basis.purity:
        return refuse("purity_not_reached", minimum=basis.purity)

    solved = answer["document"]
    row["warnings"] = [i["code"] for i in answer["issues"] if i["severity"] == "warning"]
    year = str(basis.year)
    feed_records = []
    for stream, key in route.feeds.items():
        tariff = basis.feed_prices.get(key)
        if tariff is None:
            return refuse("missing_price", kind="feed_prices", key=key)
        feed_records.append({"stream": stream, "date": year, "currency": "USD", "per": "kg",
                             "price": tariff.value, "source": tariff.source})
    # The brine adapter reports the liquor mass and crystal masses separately.
    pricing_doc = deepcopy(solved)
    for stream in feeds:
        amounts = pricing_doc["results"]["streams"][stream]
        solids = amounts.get("solids") or {}
        if solids:
            liquid_mass = amounts.get("mass_flow", {}).get("value", 0.0)
            amounts["mass_flow"] = {"value": liquid_mass + math.fsum(s["mass_flow"] for s in solids.values()),
                                    "unit": "kg/s"}
    feed_cost = price_records(pricing_doc, {"target": {"date": year, "currency": "USD"},
                                      "operating_hours": basis.operating_hours, "prices": feed_records})
    if not feed_cost["ok"]:
        return refuse("feed_cost_unavailable", issues=[i.code for i in feed_cost["issues"]])

    utility_request = {"operating_time": basis.operating_hours * 3600}
    plan = utilities(solved, utility_request)
    if not plan["complete"]:
        return refuse("utility_unavailable", issues=[i.code for i in plan["issues"]],
                      loads=[load["id"] for load in plan["loads"] if load["utility"] is None])
    purchased = {load["utility"] for load in plan["loads"] if load["kind"] != "generation"}
    for key in sorted(purchased):
        if key not in basis.utility_prices:
            return refuse("missing_price", kind="utility_prices", key=key)
    plan = utilities(solved, utility_request | {
        "assignments": {load["id"]: load["utility"] for load in plan["loads"]},
        "utilities": {key: {"price": basis.utility_prices[key].value} for key in purchased},
    })
    if not plan["complete"] or plan["issues"]:
        return refuse("utility_unavailable", issues=[i.code for i in plan["issues"]])

    equipment = costing(solved, {"cepci": basis.cost_index.value})
    costed = {item["unit"] for item in equipment["equipment"]}
    missing = sorted(uid for uid, kind in units.items() if kind not in _NO_EQUIPMENT and uid not in costed)
    if missing or not equipment["complete"]:
        return refuse("unit_without_cost", units=missing, issues=[i.code for i in equipment["issues"]],
                      affected_units=sorted({i.target.id for i in equipment["issues"] if i.target is not None}))
    row["warnings"] += [i.code for i in equipment["issues"]]
    values.update(
        annual_feed_cost=_cell(feed_cost["values"]["material_cost"]["value"], "USD/year",
                               "price_records using " + ", ".join(p["source"] for p in feed_records)),
        annual_utility_cost=_cell(math.fsum(load["annual_cost"]["value"] for load in plan["loads"]
                                            if load["kind"] != "generation"), "USD/year",
                                  "utilities using " + ", ".join(basis.utility_prices[k].source for k in sorted(purchased))
                                  if purchased else "utilities: no purchased loads"),
        total_module_cost=_cell(equipment["totals"]["total_module_cost"]["value"], "USD",
                                "costing.costing using cost index from " + basis.cost_index.source),
    )
    return row | {
        "estimate_class": "Class 5 screening",
        "feed_cost_records": feed_cost["price_records"]["prices"],
        "utility_cost_records": [
            load | {"price": _cell(basis.utility_prices[load["utility"]].value, "USD/J",
                                   basis.utility_prices[load["utility"]].source)}
            for load in plan["loads"] if load["kind"] != "generation"
        ],
    }
