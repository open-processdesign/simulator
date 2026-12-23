"""Annual physical releases from a solved OPD flowsheet (T269).

``outlets`` maps product unit IDs to vented, burned, water, product or other.
Vented and water releases retain the whole stream's composition. Burned
streams send all C to CO2, H to H2O and S to SO2 in air, by elemental balance,
including these atoms in species already oxidised at the inlet. There is no
prediction of combustion efficiency, other flue gas species or partitioning.
Stream CO2 agrees with the CO2 contribution in footprint, which weights
additional vented gases by GWP. Product and other outlets have no release.

Utility inputs and annual CO2 (including any net electricity generation
credits) come from utilities.py. Utility CO2 is attributed to air. Operating
time is in s/year and is shared with utilities. There is no supply chain
inventory beyond those utility factors. An empty unit-results map has no
reported utility loads. When a source has missing data, totals include only
its calculable releases and the inventory is marked incomplete.

Optional ``factors`` are additive records {kind, id, medium, substance,
factor, basis, reference, basis_stream?}. Kind is unit or stream, medium
air or water. Substance names are matched exactly, using CAS where the
engine knows it. Reference is caller-supplied source text. Basis is kg/s
(an emission rate) or kg/kg (per mass through one stream). For kg/kg on a
unit, identify a connected inlet or outlet via basis_stream. A stream factor
uses the stream itself. Do not repeat releases already in a calculated source.
All reported annual masses are kg. Molecular weights come from chemicals,
with footprint's CO2 molecular weight shared verbatim for burned streams.
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from typing import Any

from .diagrams import DiagramError
from .footprint import _CO2
from .hazop import _array, _record, _text
from .models import load
from .runtime import _issue_dict
from .utilities import _calculate as _utilities
from .utilities import _q
from .waste import _chemistry, _error, _nonnegative, _result_value, _stream_composition

_CO2_CAS, _WATER_CAS, _SO2_CAS = "124-38-9", "7732-18-5", "7446-09-5"
_FATES = ("vented", "burned", "water", "product", "other")
_UTILITY_FIELDS = ("approach", "operating_time", "motor_efficiency", "utilities", "assignments")
_NOT_COVERED = ("unselected_releases", "solid_releases", "upstream_except_utility_co2",
                "utility_non_co2_without_factor", "combustion_nox_without_factor",
                "combustion_co_without_factor", "combustion_dust_without_factor",
                "other_combustion_species_without_factor")


def emissions(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Return annual releases by source and totals by receiving medium and substance."""
    from chemicals.elements import molecular_weight

    try:
        doc, request = _record(doc, "doc"), _record(request, "request")
        results = _record(doc.get("results", {}), "results")
        if results.get("converged") is not True:
            raise DiagramError("utilities_need_results")
        states = _record(results.get("streams", {}), "results.streams")
        fs = load({k: v for k, v in doc.items() if k != "results"})
        streams = {s.id: s for s in fs.streams}
        units = {u.id: u.type for u in fs.units}
        ids = {c.id for c in fs.components}
        fates = _record(request.get("outlets", {}), "outlets")
        if any(units.get(uid) != "product" or fate not in _FATES for uid, fate in fates.items()):
            raise ValueError("outlets")
        factors = _array(request.get("factors", []), "factors")
        utility_settings = {k: request[k] for k in _UTILITY_FIELDS if k in request}
        for key in ("utilities", "assignments"):
            if key in utility_settings:
                _record(utility_settings[key], key)
        unit_states = _record(results.get("units", {}), "results.units")
        # Utilities expects a nonempty result map even for a plant with no duties.
        utility_doc = doc if unit_states else {**doc, "results": {**results, "units": dict.fromkeys(units, {})}}
        supply = _utilities(utility_doc, utility_settings)
        time = supply["settings"]["operating_time"]["value"]
        selected = {uid: fate for uid, fate in fates.items() if fate in ("vented", "burned", "water")}
        data = _chemistry(fs) if selected or factors else None
        mass = {c.id: mw / 1000 for c, mw in zip(fs.components, data.MWs)} if data else {}
        atoms = dict(zip((c.id for c in fs.components), data.atomss)) if data else {}
        substances = {c.id: cas or c.id for c, cas in zip(fs.components, data.CASs)} if data else {}
        products = (("C", _CO2_CAS, _CO2), ("H", _WATER_CAS, molecular_weight({"H": 2, "O": 1}) / 2000),
                    ("S", _SO2_CAS, molecular_weight({"S": 1, "O": 2}) / 1000))
        sources, missing = [], []
        grouped: dict[tuple[str, str, str], list] = defaultdict(list)
        totals: dict[str, dict] = {"air": defaultdict(list), "water": defaultdict(list)}

        def add(source: str, sid: str, medium: str, released: dict, **extra: Any) -> None:
            for substance, amount in released.items():
                totals[medium][substance].append(amount)
            sources.append({"source": source, "id": sid, "medium": medium,
                            "annual_mass": {s: _q(v, "kg") for s, v in released.items()},
                            "total_mass": _q(math.fsum(released.values()), "kg"), **extra})

        connected = set()
        for sid, stream in streams.items():
            outlet = stream.to.unit
            if outlet not in selected:
                continue
            connected.add(outlet)
            fate = selected[outlet]
            medium = "water" if fate == "water" else "air"
            flow, fractions = _stream_composition(_record(states.get(sid, {}), "results.streams"), sid, ids)
            if flow is None or (flow and not fractions):
                missing.append({"code": "missing_spec", "source": fate, "id": sid,
                                "field": "molar_flow" if flow is None else "mole_fractions"})
                continue
            rate = {c: flow * x for c, x in fractions.items() if flow * x}
            if fate == "burned":
                missing.extend({"code": "missing_formula", "source": fate, "id": sid, "component": c}
                               for c in rate if not atoms[c])
                released = {substance: time * mw * math.fsum(n * (atoms[c] or {}).get(element, 0) for c, n in rate.items())
                            for element, substance, mw in products}
            else:
                terms = defaultdict(list)
                for c, n in rate.items():
                    terms[substances[c]].append(n * mass[c])
                released = {substance: time * math.fsum(values) for substance, values in terms.items()}
            add(fate, sid, medium, released, outlet=outlet)
        missing.extend({"code": "missing_spec", "source": fate, "id": outlet, "field": "stream"}
                       for outlet, fate in selected.items() if outlet not in connected)

        for uid, row in supply["utilities"].items():
            add("utility", uid, "air", {_CO2_CAS: row["annual_co2"]["value"]})

        for index, record in enumerate(factors):
            factor = _record(record, "factors")
            kind, sid = factor.get("kind"), _text(factor.get("id"), "factor.id")
            medium, basis = factor.get("medium"), factor.get("basis")
            if (kind not in ("unit", "stream") or sid not in (units if kind == "unit" else streams)
                    or medium not in ("air", "water") or basis not in ("kg/s", "kg/kg")):
                raise ValueError("factors")
            substance = _text(factor.get("substance"), "factor.substance")
            reference = _text(factor.get("reference"), "factor.reference")
            value = _nonnegative(factor.get("factor"), sid, "factor")
            basis_stream = factor.get("basis_stream")
            throughput = 1.0
            if basis == "kg/kg":
                if kind == "stream" and basis_stream is None:
                    basis_stream = sid
                basis_stream = _text(basis_stream, "factor.basis_stream")
                stream = streams.get(basis_stream)
                if stream is None or (kind == "stream" and sid != basis_stream) or (
                        kind == "unit" and sid not in (stream.from_.unit, stream.to.unit)):
                    raise ValueError("factor.basis_stream")
                state = _record(states.get(basis_stream, {}), "results.streams")
                throughput = _result_value(state, "mass_flow", "kg/s", basis_stream)
                if throughput is None:
                    flow, fractions = _stream_composition(state, basis_stream, ids)
                    if flow == 0 or (flow is not None and fractions):
                        throughput = flow * math.fsum(x * mass[c] for c, x in fractions.items())
            elif basis_stream is not None:
                raise ValueError("factor.basis_stream")
            if throughput is None:
                missing.append({"code": "missing_spec", "source": "factor", "id": sid,
                                "factor_index": index, "stream": basis_stream, "field": "mass_flow"})
            amount = value * throughput * time if throughput is not None else None
            grouped[kind, sid, medium].append({"substance": substance, "reference": reference,
                                               "factor": _q(value, basis), "basis_stream": basis_stream,
                                               "annual_mass": _q(amount, "kg") if amount is not None else None})
        for (kind, sid, medium), records in grouped.items():
            terms = defaultdict(list)
            for record in records:
                if record["annual_mass"] is not None:
                    terms[record["substance"]].append(record["annual_mass"]["value"])
            add("factor", sid, medium, {s: math.fsum(v) for s, v in terms.items()}, kind=kind, factors=records)

        answer = {"ok": True, "operating_time": _q(time, "s"), "sources": sources,
                  "totals": {medium: {s: _q(math.fsum(v), "kg") for s, v in terms.items()}
                             for medium, terms in totals.items()},
                  "complete": supply["complete"] and not missing, "missing": missing,
                  "not_covered": list(_NOT_COVERED), "issues": [_issue_dict(i) for i in supply["issues"]]}
        json.dumps(answer, allow_nan=False)
        return answer
    except (DiagramError, ValueError, TypeError, KeyError, AttributeError, ArithmeticError) as exc:
        return _error("emissions", exc)
