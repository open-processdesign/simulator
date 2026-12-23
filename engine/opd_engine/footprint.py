"""Carbon footprint of a solved flowsheet, cradle to gate (T159I2).

`footprint(doc, request)` adds up, per year (nothing is simulated; SI):

    {"feeds": {feed unit id: kg CO2e per kg},   # made before the gate; no built-in values
     "outlets": {product unit id: "product" | "burned" | "vented" | "other"},   # default product
     "allocation": "mass" | product unit id,    # all on one product, or shared by mass
     and every field of `utilities` ("operating_time", "utilities", "assignments", ...)}

- Utilities: the CO2 of `utilities.py` (fuel burned and average grid electricity, not their supply chain).
- Burned: all carbon of the stream leaves as CO2; the heat of the flame is not credited.
- Vented: CO2, CH4 and N2O of the stream with the 100-year potentials 1, 29.8 (fossil) and 273 of
  IPCC AR6, WG I, table 7.15. Other gases count as nothing and are named in a warning.
- Other: leaves without impact, for example waste water.

Equipment, transport, use and end of life are outside the boundary.
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Issue, Severity, Target
from .diagrams import DiagramError, _issue
from .models import load
from .utilities import _calculate as _utilities
from .utilities import _q

GWP = {"124-38-9": 1.0, "74-82-8": 29.8, "10024-97-2": 273.0}
_CO2 = 0.0440095  # kg/mol
_FATES = ("product", "burned", "vented", "other")
# Released to the air these warm it neither directly nor as a trace gas.
_HARMLESS = {"7732-18-5", "7727-37-9", "7782-44-7", "7440-37-1", "7440-59-7"}


def _calculate(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    from .adapters.reference import _Thermo

    factors, fates = request.get("feeds") or {}, request.get("outlets") or {}
    allocation = request.get("allocation", "mass")
    fields = ("approach", "operating_time", "motor_efficiency", "utilities", "assignments")
    supply = _utilities(doc, {k: request[k] for k in fields if k in request})
    time = supply["settings"]["operating_time"]["value"]
    kinds = {u["id"]: u["type"] for u in doc["units"]}
    if not isinstance(factors, dict) or any(kinds.get(k) != "feed" for k in factors):
        raise DiagramError("invalid_option", target="footprint", option="feeds")
    if not isinstance(fates, dict) or any(kinds.get(k) != "product" or v not in _FATES for k, v in fates.items()):
        raise DiagramError("invalid_option", target="footprint", option="outlets")
    for uid, value in factors.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise DiagramError("out_of_range", target=uid, spec="footprint", min=None, max=None)

    th = _Thermo(load({k: v for k, v in doc.items() if k != "results"}))
    carbon = {c: (atoms or {}).get("C", 0) for c, atoms in zip(th.ids, th.constants.atomss)}
    mass = {c: mw / 1000 for c, mw in zip(th.ids, th.constants.MWs)}
    cas = {c: str(n) for c, n in zip(th.ids, th.cas)}
    names = {c["id"]: c.get("name") or c["id"] for c in doc["components"]}
    results = doc["results"]["streams"]
    issues: list[Issue] = list(supply["issues"])

    def warn(code: str, unit: str, **params: Any) -> None:
        issues.append(Issue(Severity.WARNING, code, f"issues.{code}", Target("unit", unit), {"target": unit, **params}))

    sources: list[dict[str, Any]] = []
    products: list[tuple[str, float]] = []
    for s in doc["streams"]:
        state = results.get(s["id"]) or {}
        flow = (state.get("molar_flow") or {}).get("value")
        if flow is None:
            continue
        moles = {c: flow * x for c, x in (state.get("mole_fractions") or {}).items()}
        rate = math.fsum(n * mass[c] for c, n in moles.items())
        start, end = s["from"]["unit"], s["to"]["unit"]
        if kinds.get(start) == "feed":
            if start in factors:
                sources.append({"source": "feed", "id": start, "co2e": _q(rate * factors[start] * time, "kg")})
            else:
                warn("footprint_feed_missing", start)
        if kinds.get(end) != "product":
            continue
        fate = fates.get(end, "product")
        if fate == "product":
            products.append((end, rate * time))
        elif fate == "burned":
            sources.append({"source": "burned", "id": end, "co2e": _q(
                time * _CO2 * math.fsum(n * carbon[c] for c, n in moles.items()), "kg")})
        elif fate == "vented":
            sources.append({"source": "vented", "id": end, "co2e": _q(
                time * math.fsum(n * mass[c] * GWP.get(cas[c], 0.0) for c, n in moles.items()), "kg")})
            ignored = [names[c] for c, n in moles.items() if n > 1e-9 * flow and cas[c] not in GWP and cas[c] not in _HARMLESS]
            if ignored:
                warn("footprint_vent_ignored", end, components=ignored)
    sources += [{"source": "utility", "id": k, "co2e": _q(v["annual_co2"]["value"], "kg")}
                for k, v in supply["utilities"].items() if v["annual_co2"]["value"]]
    total = math.fsum(s["co2e"]["value"] for s in sources)

    if allocation != "mass" and allocation not in [p for p, _ in products]:
        raise DiagramError("footprint_no_product")
    basis = [m if allocation in ("mass", p) else 0.0 for p, m in products]
    if not math.fsum(basis) > 0:
        raise DiagramError("footprint_no_product")
    shares = [b / math.fsum(basis) for b in basis]
    return {
        "ok": True,
        "sources": sorted(sources, key=lambda s: -abs(s["co2e"]["value"])),
        "products": [{"id": p, "mass": _q(m, "kg"), "share": _q(share, "1"), "co2e": _q(share * total, "kg"),
                      "intensity": _q(share * total / m if m else 0.0, "1")} for (p, m), share in zip(products, shares)],
        "totals": {"co2e": _q(total, "kg"), "product_mass": _q(math.fsum(basis), "kg"),
                   "intensity": _q(total / math.fsum(basis), "1")},
        "complete": supply["complete"] and all(i.code != "footprint_feed_missing" for i in issues),
        "issues": issues}


def footprint(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Greenhouse gases per year and per kilogram of product; never raises for bad input."""
    try:
        return _calculate(doc, request)
    except DiagramError as exc:
        code, params = exc.code, exc.params
    except ValueError as exc:
        code, params = "unknown_component_data", {"detail": str(exc)}
    return {"ok": False, "sources": [], "products": [], "totals": {}, "complete": False,
            "issues": [_issue(Severity.ERROR, code, **params)]}
