"""Preliminary capital cost transfer between countries and costing bases.

Use the ratio of location factors for the same plant scope, as in Cornell
Process Design, Estimation of capital, Location Factors:
https://design.cbe.cornell.edu/index.php?title=Estimation_of_capital#Location_Factors

All factors are user inputs normalized to a shared reference and expressed
on a common currency basis. If component shares are given, weight each
target/origin ratio by its share of the origin estimate. Convert the resulting
amount at the entered exchange rate. Duty and freight are independent
fractions of the adjusted imported value before either charge. This is an
estimate and does not represent any jurisdiction's customs valuation rules.
Use factors and input costs excluding any freight and duty added here.

The World Bank ICP construction survey covers common construction inputs,
including equipment hire, and its machinery survey covers a broad basket
across industries. These price measures do not establish installed process
plant costs and their methodology includes some costs added separately here.
See https://www.worldbank.org/en/brief/2025/02/27/icp2021-methodology-p.
There is no published factor table in this module.
"""

from __future__ import annotations

import math
from dataclasses import asdict

from .economics import _InputError, _check_fields, _number, _out_of_range, _positive, _sum

_COMPONENTS = ("equipment", "labour", "bulk_materials")


def _place(data: object, side: str) -> dict:
    _check_fields(data, side, {"country", "basis", "currency", "factor", "factors"})
    for key in ("country", "basis", "currency"):
        value = data.get(key)
        if not isinstance(value, str) or not value.strip():
            raise _InputError("invalid_option", target=side, option=key)
    return data


def _factor(data: dict, side: str, component: str, identity: bool) -> float | None:
    if component == "total":
        values, key, spec = data, "factor", f"{side}.factor"
    else:
        values, key, spec = data.get("factors", {}), component, f"{side}.factors.{component}"
    if key in values:
        return _positive(values[key], spec)
    if not identity:
        raise _InputError("missing_spec", target=data["country"], spec=spec)
    return None


def location(request: dict) -> dict:
    """Convert capital_cost from origin to target and show each calculation.

    Origin and target each specify country, basis (a cost-scope or price-basis
    label) and currency. Supply one factor per side, or supply origin cost
    shares and matching factors per side keyed by equipment, labour and
    bulk_materials. Zero or omitted shares need no factors. An identical
    country and basis has ratio one. With split costs, the pre-charge target
    shares in components can be used as the origin shares on a reverse transfer.

    exchange_rate is target currency per origin unit and is required when
    currencies differ. imported_share defaults to zero and applies to the
    adjusted target subtotal. import_duty and freight are rates defaulting to
    zero, applied independently to that imported amount.
    """
    try:
        _check_fields(request, "request", {"capital_cost", "origin", "target", "shares", "exchange_rate",
                                          "imported_share", "import_duty", "freight"})
        cost = _number(request.get("capital_cost"), "capital_cost")
        origin = _place(request.get("origin"), "origin")
        target = _place(request.get("target"), "target")
        identity = (origin["country"].casefold() == target["country"].casefold()
                    and origin["basis"] == target["basis"])

        shares = {"total": 1.0}
        if "shares" in request:
            _check_fields(request["shares"], "shares", set(_COMPONENTS))
            shares = {key: _number(request["shares"].get(key, 0), f"shares.{key}", 0, 1)
                      for key in _COMPONENTS}
            total_share = math.fsum(shares.values())
            if not math.isclose(total_share, 1.0, rel_tol=0, abs_tol=1e-9):
                raise _out_of_range("shares", 1 - 1e-9, 1 + 1e-9)
            shares = {key: share / total_share for key, share in shares.items() if share}
        for side, data in (("origin", origin), ("target", target)):
            if "shares" in request:
                if "factor" in data:
                    raise _InputError("invalid_option", target=side, option="factor")
                if "factors" in data:
                    _check_fields(data["factors"], f"{side}.factors", set(_COMPONENTS))
                    for key, value in data["factors"].items():
                        _positive(value, f"{side}.factors.{key}")
            elif "factors" in data:
                raise _InputError("invalid_option", target=side, option="factors")

        components = {}
        for key, share in shares.items():
            source_factor = _factor(origin, "origin", key, identity)
            target_factor = _factor(target, "target", key, identity)
            if identity and source_factor is not None and target_factor is not None and source_factor != target_factor:
                raise _InputError("invalid_option", target=target["country"], option=f"{key} factor")
            ratio = 1.0 if identity else _positive(target_factor / source_factor, f"{key} ratio")
            weighted = share * ratio
            components[key] = {"origin_share": share, "origin_factor": source_factor,
                               "target_factor": target_factor, "ratio": ratio, "weighted_ratio": weighted,
                               "origin_cost": cost * share}
        factor = 1.0 if identity else _sum((row["weighted_ratio"] for row in components.values()), "location_factor", 0)
        factor = _positive(factor, "location_factor")
        for row in components.values():
            row["target_share"] = row["weighted_ratio"] / factor
            row["adjusted_cost"] = _sum((cost * row["weighted_ratio"],), "adjusted_cost", 0)
        adjusted = _sum((cost * factor,), "adjusted_cost", 0)

        same_currency = origin["currency"] == target["currency"]
        if "exchange_rate" not in request and not same_currency:
            raise _InputError("missing_spec", target=target["country"], spec="exchange_rate")
        exchange = _positive(request.get("exchange_rate", 1), "exchange_rate")
        if same_currency and exchange != 1:
            raise _out_of_range("exchange_rate", 1, 1)
        converted = _sum((adjusted * exchange,), "converted_cost", 0)
        share = _number(request.get("imported_share", 0), "imported_share", 0, 1)
        duty = _number(request.get("import_duty", 0), "import_duty")
        freight = _number(request.get("freight", 0), "freight")
        imported = converted * share
        duty_cost = _sum((imported * duty,), "duty_cost", 0)
        freight_cost = _sum((imported * freight,), "freight_cost", 0)
        total = _sum((converted, duty_cost, freight_cost), "capital_cost", 0)
    except _InputError as exc:
        return {"ok": False, "issues": [asdict(exc.issue)]}
    return {"ok": True, "status": "estimate", "issues": [],
            "origin": {key: origin[key] for key in ("country", "basis")},
            "target": {key: target[key] for key in ("country", "basis")}, "origin_currency": origin["currency"],
            "currency": target["currency"], "origin_cost": cost, "components": components,
            "location_factor": factor, "adjusted_cost": adjusted, "exchange_rate": exchange,
            "converted_cost": converted, "imported_share": share, "imported_cost": imported,
            "import_duty": duty, "duty_cost": duty_cost, "freight": freight, "freight_cost": freight_cost,
            "capital_cost": total}
