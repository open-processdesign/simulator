"""Material efficiency of a solved, steady-state flowsheet boundary (T259).

Trost, Science 254 (1991), 1471–1477: atom economy is the stoichiometric
mass of a designated product divided by the stoichiometric mass of reactants.
Sheldon, Chem. Ind. (London) (1992), 903–906: E-factor is waste mass per
product mass. The water-inclusive figure adds the water-only outlet fate and
water (CAS 7732-18-5) in waste streams. Neither E-factor charges recovered
outlets. Gross process mass intensity (PMI) counts all selected feed mass,
including water. PMI equals 1 + water-inclusive E-factor + recovered mass per
product mass + the signed balance residual per product mass.

Request: feeds is an optional list of feed unit IDs (default all). outlets
maps product unit IDs to product (default), waste, water, recovered or exclude.
Fates apply to complete streams, unless product_components lists the component
IDs that count as product: the rest of a product outlet is then waste (its water
is water in waste), and carbon efficiency counts only the listed components. Rate and residual fields are in kg/s. Ratios
are fractions, not percentages. Carbon efficiency counts carbon atoms in the
product outlets divided by carbon atoms entering. Reaction mass efficiency
(Curzons et al., Green Chem. 3 (2001), 1–6) uses the actual designated product
mass in product outlets over the mass charged of its stoichiometric reactants.
It is reported for a single declared reaction and with no product in the feeds.
Missing carbon formulas or a zero carbon denominator leave carbon efficiency
unavailable. No utilities, upstream inputs or downstream disposal are inferred.

Optional reactions is a list of {stoichiometry, desired_product}, or references
{unit, reaction, desired_product} to unit options.reactions (one-based index).
Coefficients are negative for reactants and positive for products. Without a
list, document reactions with a desired_product are used. A request-level
desired_product can designate that component in the document reactions making it.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict
from typing import Any

from .adapter import Severity
from .diagrams import DiagramError, _issue
from .models import load

_FATES = ("product", "waste", "water", "recovered", "exclude")
_TARGET = "green_metrics"


def _invalid(option: str) -> DiagramError:
    return DiagramError("invalid_option", target=_TARGET, option=option)


def _finite(value: Any) -> bool:
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def _reactions(units: list, request: dict[str, Any], mass: dict[str, float]) -> tuple[list[dict], list]:
    declared = {}
    for unit in units:
        rows = unit.options.get("reactions", [])
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise _invalid("reactions")
        declared.update({(unit.id, k): row for k, row in enumerate(rows, 1)})
    desired = request.get("desired_product")
    if "desired_product" in request and (not isinstance(desired, str) or desired not in mass):
        raise _invalid("desired_product")
    specs = request.get("reactions")
    if "reactions" not in request:
        specs = []
        for (uid, k), row in declared.items():
            stoich = row.get("stoichiometry")
            coefficient = stoich.get(desired, 0) if isinstance(stoich, dict) else 0
            product = row.get("desired_product") if desired is None else (
                desired if _finite(coefficient) and coefficient > 0 else None)
            if product is not None:
                specs.append({"unit": uid, "reaction": k, "desired_product": product})
        if desired is not None and not specs:
            raise _invalid("desired_product")
    if not isinstance(specs, list) or any(not isinstance(row, dict) for row in specs):
        raise _invalid("reactions")

    economy, reactants = [], []
    for k, spec in enumerate(specs, 1):
        source = {}
        if "unit" in spec or "reaction" in spec:
            uid, index = spec.get("unit"), spec.get("reaction")
            if (not isinstance(uid, str) or type(index) is not int or (uid, index) not in declared
                    or "stoichiometry" in spec):
                raise _invalid("reactions")
            source = {"unit": uid, "reaction": index}
            row = declared[uid, index]
        else:
            row = spec
        stoich = row.get("stoichiometry")
        product = spec.get("desired_product", desired or row.get("desired_product"))
        if (not isinstance(stoich, dict) or not stoich or not isinstance(product, str)
                or not all(c in mass and _finite(v) for c, v in stoich.items())
                or stoich.get(product, 0) <= 0 or not any(v < 0 for v in stoich.values())):
            raise DiagramError("invalid_reaction", target=_TARGET, reaction=k)
        inputs = [c for c, v in stoich.items() if v < 0]
        mass_in = math.fsum(-stoich[c] * mass[c] for c in inputs)
        mass_out = math.fsum(v * mass[c] for c, v in stoich.items() if v > 0)
        if not math.isclose(mass_in, mass_out, rel_tol=1e-3):
            raise DiagramError("unbalanced_reaction", target=_TARGET, reaction=k,
                               imbalance=1000 * (mass_out - mass_in))
        economy.append({**source, "desired_product": product,
                        "atom_economy": stoich[product] * mass[product] / mass_in})
        if not declared or (len(declared) == 1 and next(iter(declared.values())).get("stoichiometry") == stoich):
            reactants.append(inputs)
    return economy, reactants


def _calculate(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    from .adapters.correlations import property_data

    if not isinstance(doc, dict) or not isinstance(request, dict):
        raise _invalid("document or request")
    results = doc.get("results")
    if not isinstance(results, dict) or results.get("converged") is not True:
        raise DiagramError("utilities_need_results")
    fs = load({k: v for k, v in doc.items() if k != "results"})
    kinds = {u.id: u.type for u in fs.units}
    feeds = request.get("feeds", [uid for uid, kind in kinds.items() if kind == "feed"])
    fates = request.get("outlets", {})
    if (not isinstance(feeds, list)
            or any(not isinstance(uid, str) or kinds.get(uid) != "feed" for uid in feeds)
            or len(feeds) != len(set(feeds))):
        raise _invalid("feeds")
    if not isinstance(fates, dict) or any(kinds.get(k) != "product" or v not in _FATES for k, v in fates.items()):
        raise _invalid("outlets")
    counted = request.get("product_components")
    if counted is not None and (not isinstance(counted, list) or not counted
                                or any(c not in [x.id for x in fs.components] for c in counted)):
        raise _invalid("product_components")

    constants, _ = property_data(fs.components)
    mass, atoms, water = {}, {}, set()
    for component, mw, formula in zip(fs.components, constants.MWs, constants.atomss):
        if not _finite(mw) or mw <= 0:
            raise DiagramError("unknown_component_data", detail=component.id)
        mass[component.id] = mw / 1000
        atoms[component.id] = formula.get("C", 0) if formula else None
        if component.cas == "7732-18-5":
            water.add(component.id)
    economy, reactants = _reactions(fs.units, request, mass)

    states = results.get("streams")
    if not isinstance(states, dict):
        raise DiagramError("utilities_need_results")
    boundary = {"feeds": [], "outlets": []}
    moles_in, moles_product = dict.fromkeys(mass, 0.0), dict.fromkeys(mass, 0.0)
    input_rates = []
    outputs: dict[str, list[float]] = {fate: [] for fate in _FATES}
    water_in_waste = []
    for stream in fs.streams:
        start, end = stream.from_.unit, stream.to.unit
        feed = start in feeds
        fate = fates.get(end, "product") if kinds.get(end) == "product" else None
        if not feed and fate in (None, "exclude"):
            continue
        state = states.get(stream.id) or {}
        flow = (state.get("molar_flow") or {}).get("value")
        fractions = state.get("mole_fractions")
        if (not _finite(flow) or flow < 0 or not isinstance(fractions, dict)
                or any(c not in mass or not _finite(x) or not 0 <= x <= 1 for c, x in fractions.items())
                or (flow > 0 and not math.isclose(math.fsum(fractions.values()), 1.0, abs_tol=1e-6))):
            raise DiagramError("utilities_need_results")
        moles = {c: flow * x for c, x in fractions.items()}
        rate = math.fsum(n * mass[c] for c, n in moles.items())
        if feed:
            boundary["feeds"].append({"unit": start, "stream": stream.id, "mass_flow": rate})
            input_rates.append(rate)
            for c, n in moles.items():
                moles_in[c] += n
        if fate and fate != "exclude":
            row = {"unit": end, "stream": stream.id, "fate": fate, "mass_flow": rate}
            boundary["outlets"].append(row)
            if fate != "product":
                outputs[fate].append(rate)
            else:
                useful = {c: n for c, n in moles.items() if counted is None or c in counted}
                rest = [c for c in moles if c not in useful]
                impurities = math.fsum(moles[c] * mass[c] for c in rest)
                outputs["product"].append(math.fsum(n * mass[c] for c, n in useful.items()))
                outputs["waste"].append(impurities)
                water_in_waste.append(math.fsum(moles[c] * mass[c] for c in rest if c in water))
                row["impurities"] = impurities
                for c, n in useful.items():
                    moles_product[c] += n
            if fate == "waste":
                water_in_waste.append(math.fsum(moles.get(c, 0.0) * mass[c] for c in water))

    product, waste, aqueous, recovered = (math.fsum(outputs[k]) for k in _FATES[:-1])
    waste_water = math.fsum(water_in_waste)
    incoming = math.fsum(input_rates)
    outgoing = math.fsum((product, waste, aqueous, recovered))
    if product <= 0:
        raise DiagramError("footprint_no_product")
    if incoming <= 0:
        raise _invalid("feeds")
    residual = incoming - outgoing
    issues = []
    if not math.isclose(incoming, outgoing, rel_tol=1e-6):
        issues.append(asdict(_issue(Severity.WARNING, "mass_balance_open", target=_TARGET,
                                    percent=100 * (abs(residual) / incoming))))

    carbon_efficiency = None
    if all(atoms[c] is not None for c in mass if moles_in[c] or moles_product[c]):
        carbon_in = math.fsum(n * atoms[c] for c, n in moles_in.items() if n)
        carbon_out = math.fsum(n * atoms[c] for c, n in moles_product.items() if n)
        if carbon_in:
            carbon_efficiency = carbon_out / carbon_in
    rme = None
    if len(economy) == len(reactants) == 1:
        desired = economy[0]["desired_product"]
        charged = math.fsum(moles_in[c] * mass[c] for c in reactants[0])
        if charged and not moles_in[desired]:
            rme = moles_product[desired] * mass[desired] / charged

    return {"ok": True, "boundary": boundary, "reactions": economy, "mass_in": incoming,
            "mass_out": outgoing, "mass_balance_residual": residual, "product_mass": product,
            "recovered_mass": recovered, "water_waste_mass": aqueous + waste_water,
            "e_factor_with_water": (waste + aqueous) / product,
            "e_factor_without_water": max(waste - waste_water, 0.0) / product,
            "pmi": incoming / product, "reaction_mass_efficiency": rme,
            "carbon_efficiency": carbon_efficiency, "issues": issues}


def green_metrics(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Calculate material-efficiency metrics from solved OPD boundary streams."""
    try:
        result = _calculate(doc, request)
        json.dumps(result, allow_nan=False)
        return result
    except DiagramError as exc:
        code, params = exc.code, exc.params
    except (ImportError, LookupError, ValueError) as exc:
        code, params = "unknown_component_data", {"detail": str(exc)}
    except (ArithmeticError, AttributeError, TypeError):
        code, params = "invalid_option", {"target": _TARGET, "option": "document or request"}
    return {"ok": False, "issues": [asdict(_issue(Severity.ERROR, code, **params))]}
