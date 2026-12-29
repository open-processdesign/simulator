"""D987 intake and template screening, without simulation or flowsheet generation.

The v1 contract uses mol/s of product, minimum outlet mole fraction, hours
and mol per operating year, and optional D975 costs on an explicit USD year.
See docs/DESIGN_BRIEF.md for the request and handoff rules.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Annotated, Literal

from pydantic import ConfigDict, Field, FiniteFloat, StringConstraints, TypeAdapter, ValidationError

from ..templates.metadata import Strict, Template
from ..templates.routes import Route, routes_for_product

_ID = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9_-]*$")]
_Positive = Annotated[FiniteFloat, Field(gt=0)]
_Hours = Annotated[FiniteFloat, Field(gt=0, le=8784)]
_Purity = Annotated[FiniteFloat, Field(gt=0, le=1)]


class _Price(Strict):
    value: FiniteFloat = Field(ge=0)
    source: str


class _Index(Strict):
    value: _Positive
    source: str


class _CostBasis(Strict):
    currency: Literal["USD"]
    year: int = Field(ge=1900, le=2200)
    cost_index: _Index | None = None


_PriceMap = dict[_ID, _Price]
_FIELDS = {
    "version": Literal["1"],
    "product": _ID,
    "capacity": _Positive,
    "purity": _Purity,
    "raw_materials": Annotated[list[_ID], Field(min_length=1)],
    "operating_hours": _Hours,
    "annual_amount": _Positive,
    "objective": Literal["meet_specifications", "minimize_capital_cost", "minimize_operating_cost"],
    "investment_limit": _Positive | None,
    "cost_basis": _CostBasis | None,
    "feed_prices": _PriceMap,
    "utility_prices": _PriceMap,
}
_ADAPTERS = {key: TypeAdapter(annotation, config=ConfigDict(strict=True))
             for key, annotation in _FIELDS.items()}
_REQUIRED = ("version", "product", "capacity", "purity", "raw_materials", "objective", "investment_limit")

# Audited structural noncoverage under D975. Additional sizing/utility gaps
# can only be discovered when a permitted template is solved.
_CAPITAL_GAPS = {
    "acetone-absorber-stripper": {"stage_column"},
    "baking-soda-carbonation": {"crystallizer", "filter"},
    "butanol-water-decanter": {"stage_column", "decanter"},
    "glauber-salt-neutralisation": {"crystallizer", "filter"},
    "hda-benzene-plant-template": {"conversion_reactor", "valve"},
    "patil-direct": {"stage_column"},
    "patil-indirect": {"stage_column"},
    "salt-works-recycle": {"crystallizer", "evaporator", "filter"},
    "two-stage-co2-membranes": {"gas_membrane", "valve"},
}
_CHEMISTRY = {
    "ammonia": "templates/ammonia-equilibrium.opd.json",
    "cumene": "cumene-unit-800-validation.opd.json",
    "dme": "dme-unit-200-validation.opd.json",
    "hydrogen": "templates/steam-reforming-equilibrium.opd.json",
    "methanol": "templates/methanol-bed.opd.json",
    "mtbe": "mtbe-liquid-equilibrium.opd.json",
}


def _issue(code: str, *fields: str, **details) -> dict:
    return {"code": code, "fields": list(fields), **details}


def _read_request(request: object) -> tuple[dict, list[str], list[dict]]:
    if not isinstance(request, dict):
        return {}, [], [_issue("invalid_request", "$", reason="object_required")]
    values = {}
    missing = [field for field in _REQUIRED if field not in request]
    contradictions = []
    for key, value in request.items():
        if key not in _ADAPTERS:
            contradictions.append(_issue("unknown_field", str(key)))
            continue
        adapter = _ADAPTERS[key]
        try:
            values[key] = adapter.dump_python(adapter.validate_python(value), mode="json")
        except ValidationError as exc:
            for error in exc.errors():
                path = ".".join(map(str, (key, *error["loc"])))
                if error["type"] == "missing":
                    missing.append(path)
                else:
                    contradictions.append(_issue("invalid_field", path, reason=error["type"]))
    if "operating_hours" not in request:
        values["operating_hours"] = 8000.0  # price_records.py
    return values, missing, contradictions


def _route_coverage(root: Path, route: Route, product: str, materials: set[str] | None,
                    feed_prices: dict | None) -> dict:
    _, outlet = route.products[product]
    needed = sorted(route.feeds.values())
    row = {
        "route": route.id,
        "project": route.example,
        "product_stream": outlet,
        "required_raw_materials": needed,
        "missing_raw_materials": sorted(set(needed) - materials) if materials is not None else None,
        "missing_feed_prices": sorted(set(needed) - feed_prices.keys()) if feed_prices is not None else [],
        "available": False,
        "coverage": "not_covered",
    }
    project = root / route.example
    try:
        doc = json.loads(project.read_text(encoding="utf-8"))
        sidecar = project.with_name(route.id + ".template.json")
        meta = Template.model_validate_json(sidecar.read_text(encoding="utf-8"))
        if meta.example != project.name:
            raise ValueError("Template and project references disagree")
        units = {unit["id"]: unit["type"] for unit in doc["units"]}
        feeds = {s["id"] for s in doc["streams"] if units.get(s["from"]["unit"]) == "feed"}
        outlets = {s["id"] for s in doc["streams"] if units.get(s["to"]["unit"]) == "product"}
        if feeds != set(route.feeds) or outlet not in outlets:
            raise ValueError("Incomplete route boundary")
        for variable in meta.variables:
            variable.value(doc)
        bounded = {v.id: v for v in meta.variables
                   if v.kind == "stream" and v.field == "molar_flow" and v.unit == "mol/s" and v.limits}
        if route.scale_load and not feeds <= bounded.keys():
            raise ValueError("Missing fresh-feed load limits")
    except (OSError, TypeError, ValueError, KeyError, AttributeError) as exc:
        return row | {"refusal": {"code": "template_unavailable", "detail": str(exc)}}

    audit = _CAPITAL_GAPS.get(route.id)
    uncosted = [{"unit": uid, "type": kind} for uid, kind in units.items() if kind in (audit or ())]
    # An empty, explicit audit would attest coverage of the estimator path.
    # An absent audit, or a changed project that lost an audited gap, requires review.
    capital = "supported" if audit == set() else "incomplete" if uncosted else "unaudited"
    return row | {
        "available": True,
        "coverage": "template_with_cost" if capital == "supported" else "template_without_cost",
        "source": meta.source,
        "capacity": {
            "unit": "mol/s",
            "range": None,
            "mode": "bounded_feed_scaling" if route.scale_load else "saved_point_only",
            "fresh_feed_limits": {
                route.feeds[sid]: {"unit": "mol/s", **bounded[sid].limits.model_dump()}
                for sid in route.feeds if route.scale_load
            },
            "status": "requires_template_check",
        },
        "purity": {"unit": "1", "range": None, "status": "requires_template_check"},
        "costs": {
            "capital": capital,
            "uncosted_units": uncosted,
            "feed_price_keys": dict(route.feeds),
            "purchased_utility_price_keys": None,
        },
        "validation": {"status": meta.validation, "cases": meta.cases,
                       "evidence": meta.evidence.model_dump() if meta.evidence else None},
    }


def design_brief(request: object, *, examples: Path | None = None) -> dict:
    """Return JSON-compatible intake results and a bounded template handoff or refusal."""
    values, missing, contradictions = _read_request(request)
    result = {
        "version": "1",
        "ok": False,
        "accepted": values,
        "missing": missing,
        "contradictions": contradictions,
        "annual_amount_from_capacity": None,
        "coverage": None,
        "routes": [],
        "chemistry_examples": [],
        "validation": "not_validated",
        "next_step": None,
        "refusal": None,
    }
    if "capacity" in values and "operating_hours" in values:
        expected = values["capacity"] * (values["operating_hours"] * 3600)
        if not math.isfinite(expected) or expected <= 0:
            contradictions.append(_issue("annual_amount_out_of_range", "capacity", "operating_hours"))
        else:
            result["annual_amount_from_capacity"] = {"value": expected, "unit": "mol/year"}
            if "annual_amount" in values and not math.isclose(values["annual_amount"], expected, rel_tol=1e-6):
                contradictions.append(_issue("annual_amount_mismatch", "annual_amount", "capacity", "operating_hours"))

    material_list = values.get("raw_materials")
    materials = set(material_list) if material_list is not None else None
    if materials is not None and len(material_list) != len(materials):
        contradictions.append(_issue("duplicate_raw_materials", "raw_materials"))

    objective = values.get("objective")
    needs_capital = objective == "minimize_capital_cost" or values.get("investment_limit") is not None
    needs_prices = objective == "minimize_operating_cost"
    basis = values.get("cost_basis")
    if needs_capital or needs_prices or values.get("feed_prices") or values.get("utility_prices"):
        if basis is None and ("cost_basis" not in request or "cost_basis" in values):
            missing.append("cost_basis")
            if values.get("investment_limit") is not None:
                contradictions.append(_issue("investment_requires_cost_basis", "investment_limit", "cost_basis"))
        elif basis is not None and needs_capital and basis["cost_index"] is None:
            missing.append("cost_basis.cost_index")
    if needs_prices and not values.get("utility_prices"):
        if "utility_prices" not in request or "utility_prices" in values:
            missing.append("utility_prices")

    product = values.get("product")
    root = examples if examples is not None else Path(__file__).resolve().parents[3] / "examples"
    product_routes = routes_for_product(product) if product is not None else ()
    if material_list and product_routes:
        unused = sorted(materials - {grade for route in product_routes for grade in route.feeds.values()})
        if unused:
            contradictions.append(_issue("unused_raw_materials", "raw_materials", ids=unused))
    rows = [_route_coverage(root, route, product, materials, values.get("feed_prices", {}) if needs_prices else None)
            for route in product_routes]
    result["routes"] = rows
    available = [row for row in rows if row["available"]]
    matching = [row for row in available if row["missing_raw_materials"] == []]
    if product is not None:
        if available:
            levels = [row["coverage"] for row in (matching or available)]
            result["coverage"] = "template_with_cost" if "template_with_cost" in levels else "template_without_cost"
        elif not rows and product in _CHEMISTRY and (root / _CHEMISTRY[product]).is_file():
            result["coverage"] = "chemistry_only"
            result["chemistry_examples"] = [_CHEMISTRY[product]]
        else:
            result["coverage"] = "not_covered"

    if materials is not None and available and not matching:
        contradictions.append(_issue("no_matching_raw_material_set", "raw_materials"))
    objective_routes = [row for row in matching if not needs_capital or row["costs"]["capital"] == "supported"]
    eligible = [row for row in objective_routes if not row["missing_feed_prices"]]
    if needs_prices and matching and all(row["missing_feed_prices"] for row in matching):
        if "feed_prices" not in request or "feed_prices" in values:
            missing.extend(sorted({f"feed_prices.{key}" for row in matching for key in row["missing_feed_prices"]}))

    if contradictions:
        refusal = "contradictory_brief"
    elif missing:
        refusal = "incomplete_brief"
    elif not available:
        refusal = "template_unavailable" if rows else result["coverage"]
    elif not objective_routes:
        refusal = "capital_coverage_unavailable"
    elif not eligible:
        refusal = "feed_price_coverage_unavailable"
    else:
        return result | {"ok": True, "next_step": {"action": "check_template_specifications",
                                                    "routes": [row["route"] for row in eligible]}}
    return result | {"refusal": {"code": refusal}}
