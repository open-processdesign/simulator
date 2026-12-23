"""E-factor, process mass intensity and atom economy of a solved flowsheet (T259).

`green_metrics(doc, request)` takes (SI):

    {"outlets": {product unit id: "product" | "waste" | "recycled"},   # default waste
     "product_components": [component id, ...]?,   # only these count as product; the rest of a
                                                   # product stream is waste (impurities)
     "desired": component id?}                     # product of the atom economy key figure

Boundary: the flowsheet itself, gate to gate. Everything that enters through feed units is input;
everything that leaves through product units is product, waste or recycled (sent back outside the
drawing, counted neither as product nor as waste). Water counts in the complete figures and is left
out of the simple ones, as Roschangar, Sheldon and Senanayake, Green Chem. 17 (2015) 752, define
sEF and cEF. Solvents are not told apart from other waste.

- E-factor (Sheldon, Green Chem. 9 (2007) 1273): kg waste per kg product.
- Process mass intensity (ACS GCI Pharmaceutical Roundtable; Jimenez-Gonzalez et al., Org. Process
  Res. Dev. 15 (2011) 912): kg input per kg product. With nothing recycled, PMI = cEF + 1.
- Atom economy (Trost, Science 254 (1991) 1471): ν_P M_P / Σ |ν_R| M_R of a reaction as written in
  a reactor's options, for each product of it.
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Issue, Severity, Target
from .diagrams import DiagramError, _issue
from .models import load

WATER = "7732-18-5"
_ROLES = ("product", "waste", "recycled")


def _q(value: float, unit: str) -> dict[str, Any]:
    return {"value": value, "unit": unit}


def atom_economy(stoichiometry: dict[str, float], masses: dict[str, float]) -> dict[str, float]:
    """Atom economy of each product of one reaction; masses in kg/mol."""
    reactants = math.fsum(-n * masses[c] for c, n in stoichiometry.items() if n < 0)
    if reactants <= 0:
        return {}
    return {c: n * masses[c] / reactants for c, n in stoichiometry.items() if n > 0}


def _calculate(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    from .adapters.reference import _Thermo

    roles = request.get("outlets") or {}
    kinds = {u["id"]: u["type"] for u in doc["units"]}
    if not isinstance(roles, dict) or any(kinds.get(k) != "product" or v not in _ROLES for k, v in roles.items()):
        raise DiagramError("invalid_option", target="green", option="outlets")
    ids = [c["id"] for c in doc["components"]]
    chosen = request.get("product_components")
    if chosen is not None and (not isinstance(chosen, list) or not chosen or any(c not in ids for c in chosen)):
        raise DiagramError("invalid_option", target="green", option="product_components")
    desired = request.get("desired")
    if desired is not None and desired not in ids:
        raise DiagramError("invalid_option", target="green", option="desired")
    results = (doc.get("results") or {}).get("streams") or {}
    if not results:
        raise DiagramError("green_need_results")

    th = _Thermo(load({k: v for k, v in doc.items() if k != "results"}))
    masses = {c: mw / 1000 for c, mw in zip(th.ids, th.constants.MWs)}
    water = {c for c, n in zip(th.ids, th.cas) if str(n) == WATER}
    issues: list[Issue] = []

    def warn(code: str, target: str, **params: Any) -> None:
        issues.append(Issue(Severity.WARNING, code, f"issues.{code}", Target("unit", target), {"target": target, **params}))

    streams: list[dict[str, Any]] = []
    totals = {"input": 0.0, "input_water": 0.0, "product": 0.0, "waste": 0.0, "waste_water": 0.0, "recycled": 0.0}
    for s in doc["streams"]:
        start, end = s["from"]["unit"], s["to"]["unit"]
        if kinds.get(start) != "feed" and kinds.get(end) != "product":
            continue
        state = results.get(s["id"]) or {}
        flow = (state.get("molar_flow") or {}).get("value")
        if flow is None:
            raise DiagramError("green_need_results")
        rates = {c: flow * x * masses[c] for c, x in (state.get("mole_fractions") or {}).items()}
        rate, wet = math.fsum(rates.values()), math.fsum(v for c, v in rates.items() if c in water)
        if kinds.get(start) == "feed":
            totals["input"] += rate
            totals["input_water"] += wet
            streams.append({"id": s["id"], "unit": start, "role": "input", "mass_flow": _q(rate, "kg/s"), "water": _q(wet, "kg/s")})
            continue
        role = roles.get(end, "waste")
        if role == "product" and chosen is not None:
            useful = math.fsum(v for c, v in rates.items() if c in chosen)
            rest = rate - useful
            totals["product"] += useful
            totals["waste"] += rest
            totals["waste_water"] += math.fsum(v for c, v in rates.items() if c in water and c not in chosen)
            streams.append({"id": s["id"], "unit": end, "role": "product", "mass_flow": _q(rate, "kg/s"), "water": _q(wet, "kg/s"),
                            "product": _q(useful, "kg/s"), "impurities": _q(rest, "kg/s")})
            continue
        totals[role] += rate
        if role == "waste":
            totals["waste_water"] += wet
        streams.append({"id": s["id"], "unit": end, "role": role, "mass_flow": _q(rate, "kg/s"), "water": _q(wet, "kg/s")})

    if not totals["product"] > 0:
        raise DiagramError("green_no_product")
    product = totals["product"]
    out = totals["product"] + totals["waste"] + totals["recycled"]
    residual = totals["input"] - out
    if abs(residual) > 1e-6 * max(totals["input"], out):
        warn("green_balance", "green", residual=f"{residual:.3g} kg/s")
    dry_waste = totals["waste"] - totals["waste_water"]

    reactions: list[dict[str, Any]] = []
    for unit in doc["units"]:
        for k, reaction in enumerate((unit.get("options") or {}).get("reactions") or []):
            nu = reaction.get("stoichiometry") if isinstance(reaction, dict) else None
            if not isinstance(nu, dict) or any(c not in masses for c in nu):
                continue
            balance = math.fsum(n * masses[c] for c, n in nu.items())
            scale = math.fsum(abs(n) * masses[c] for c, n in nu.items())
            if abs(balance) > 1e-3 * scale:
                warn("reaction_unbalanced", unit["id"], reaction=k + 1)
            reactions.append({"unit": unit["id"], "index": k + 1, "stoichiometry": nu,
                              "atom_economy": {c: _q(v, "1") for c, v in atom_economy(nu, masses).items()}})
    economy = next((r["atom_economy"][desired]["value"] for r in reactions if desired in r["atom_economy"]), None)
    if desired is not None and economy is None and reactions:
        warn("green_desired_not_made", "green", component=desired)

    values = {
        "input": _q(totals["input"], "kg/s"), "product": _q(product, "kg/s"), "waste": _q(totals["waste"], "kg/s"),
        "waste_water": _q(totals["waste_water"], "kg/s"), "recycled": _q(totals["recycled"], "kg/s"),
        "e_factor": _q(totals["waste"] / product, "1"), "e_factor_simple": _q(dry_waste / product, "1"),
        "pmi": _q(totals["input"] / product, "1"), "pmi_simple": _q((totals["input"] - totals["input_water"]) / product, "1"),
        "mass_yield": _q(product / totals["input"], "1") if totals["input"] > 0 else _q(0.0, "1"),
        "balance_residual": _q(residual, "kg/s"),
        **({"atom_economy": _q(economy, "1")} if economy is not None else {})}
    return {"ok": True, "values": values, "green": {"streams": streams, "reactions": reactions}, "issues": issues}


def green_metrics(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Mass-based green chemistry metrics; never raises for bad input."""
    try:
        return _calculate(doc, request)
    except DiagramError as exc:
        code, params = exc.code, exc.params
    except ValueError as exc:
        code, params = "unknown_component_data", {"detail": str(exc)}
    return {"ok": False, "values": {}, "green": {"streams": [], "reactions": []}, "issues": [_issue(Severity.ERROR, code, **params)]}
