"""Characterise user-selected waste outlets of a solved OPD flowsheet (T268).

Request: ``operating_time`` in s/year (default 8000 operating hours, as in
utilities), ``outlets`` keyed by product unit ID, and optional ``organic``
overrides keyed by component ID (bool). Each outlet has a ``type`` (liquid,
gas, solid or mixed), optional ``classification`` ({list, code}, both user
text), and optional ``limits`` ([{metric, component?, max}], in reported SI
units). Omit component for a stream total. Outlet type is independent of the
solved phase, which is read or inferred from the solved vapour fraction.

Mass and elemental flows use engine molecular weights and formulas. Bulk
concentrations divide by solved whole-stream volume at its T and P. For
C_a H_b O_c N_d, balance to CO2, H2O and NH3: ThOD = a+(b-3d)/4-c/2 mol
O2/mol. Formulas needing other products or yielding negative demand have
no ThOD in this convention. TOC is the mass of organic carbon. By default,
carbon-free compounds, elemental carbon, CO, CO2 and carbonic acid
are inorganic, and C/H compounds are treated as organic except HCN. Other
carbon compounds require an override. This formula-based screen cannot
identify all inorganic carbon species. Neither calculation is a lab assay.

Heating value is the mass-weighted higher standard heat of combustion from
the engine's thermo constants (Hcs_mass, with heat release positive). H2O,
CO2, N2, O2 and noble gases contribute zero by stoichiometry. A total with
an unknown contributing term is missing. No legal limits are supplied.
"""

from __future__ import annotations

import json
import math
from typing import Any

from .adapter import Severity
from .diagrams import DiagramError, _issue, _number
from .hazop import _array, _record, _text
from .models import load
from .runtime import _issue_dict
from .utilities import _q

THOD_DEFINITION = "Complete oxidation to CO2 and H2O with nitrogen as NH3"
_TYPES = ("liquid", "gas", "solid", "mixed")
_STATE_UNITS = {"temperature": "K", "pressure": "Pa"}
_TOTAL_UNITS = {"mass_flow": "kg/s", "annual_mass": "kg", "concentration": "kg/m3",
                "volumetric_flow": "m3/s", "annual_volume": "m3", "theoretical_oxygen_demand": "kg/m3",
                "total_organic_carbon": "kg/m3", "higher_heating_value": "J/kg"}
_LOAD_UNITS = {f"{metric}_{suffix}": unit
               for metric in ("theoretical_oxygen_demand", "total_organic_carbon")
               for suffix, unit in (("flow", "kg/s"), ("annual_mass", "kg"))}
_TOTAL_UNITS.update(_LOAD_UNITS)
_COMPONENT_UNITS = {k: _TOTAL_UNITS[k] for k in (
    "mass_flow", "annual_mass", "concentration", "theoretical_oxygen_demand", "total_organic_carbon")}
_COMPONENT_UNITS.update(_LOAD_UNITS)
_COMPONENT_UNITS["mass_fraction"] = "1"


def _nonnegative(value: Any, target: str, spec: str, maximum: float | None = None) -> float:
    if (type(value) not in (int, float) or not math.isfinite(value) or value < 0
            or (maximum is not None and value > maximum)):
        raise DiagramError("out_of_range", target=target, spec=spec, min=0, max=maximum)
    return float(value)


def _result_value(state: dict, name: str, unit: str, target: str,
                  maximum: float | None = None) -> float | None:
    entry = state.get(name)
    if entry is None:
        return None
    entry = _record(entry, name)
    if entry.get("unit") != unit:
        raise ValueError(name)
    return _nonnegative(entry.get("value"), target, name, maximum)


def _stream_composition(state: dict, stream: str, components: set[str]) -> tuple[float | None, dict]:
    flow = _result_value(state, "molar_flow", "mol/s", stream)
    entry = state.get("mole_fractions")
    fractions = {} if entry is None else _record(entry, "mole_fractions")
    if fractions.keys() - components:
        raise ValueError("mole_fractions")
    fractions = {c: _nonnegative(x, stream, "mole_fractions", 1) for c, x in fractions.items()}
    if fractions and not math.isclose(math.fsum(fractions.values()), 1.0, abs_tol=1e-6):
        raise DiagramError("out_of_range", target=stream, spec="mole_fractions", min=0, max=1)
    return flow, fractions


def _chemistry(flowsheet: Any) -> Any:
    from .adapters.correlations import property_data

    try:
        return property_data(flowsheet.components)[0]
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        raise DiagramError("unknown_component_data", detail=str(exc)) from exc


def _error(report: str, exc: Exception) -> dict:
    if isinstance(exc, DiagramError):
        code, params = exc.code, exc.params
    else:
        code, params = "invalid_option", {"target": report, "option": str(exc) or report}
    # Some delegated errors quote an invalid user value in their parameters.
    try:
        json.dumps(params, allow_nan=False)
    except (ValueError, TypeError):
        code, params = "invalid_option", {"target": report, "option": report}
    return {"ok": False, "issues": [_issue_dict(_issue(Severity.ERROR, code, **params))]}


def _organic(atoms: dict | None) -> bool | None:
    if not atoms:
        return None
    if ("C" not in atoms or atoms.keys() == {"C"} or atoms in (
            {"C": 1, "H": 1, "N": 1}, {"C": 1, "O": 1}, {"C": 1, "O": 2}, {"C": 1, "H": 2, "O": 3})):
        return False
    return True if "H" in atoms else None


def _loads(rate: float | None, volume: float | None, time: float) -> tuple:
    return (rate / volume if rate is not None and volume else None, rate,
            rate * time if rate is not None else None)


def _characterise(state: dict, sid: str, ids: list[str], constants: Any,
                  organic: dict, time: float) -> tuple[dict, dict, list]:
    from chemicals.elements import molecular_weight

    flow, fractions = _stream_composition(state, sid, set(ids))
    volume = _result_value(state, "volumetric_flow", "m3/s", sid)
    mass = _result_value(state, "mass_flow", "kg/s", sid)
    vf = _result_value(state, "vapor_fraction", "1", sid, 1)
    phase = state.get("phase")
    if phase is not None:
        _text(phase, "phase")
    elif vf is not None:
        phase = "liquid" if vf == 0 else "gas" if vf == 1 else "mixed"

    weighted = {c: fractions.get(c, 0) * mw / 1000 for c, mw in zip(ids, constants.MWs)}
    mw_mix = math.fsum(weighted.values())
    if flow is not None and (mw_mix or flow == 0):
        mass = flow * mw_mix
    carbon_mw = molecular_weight({"C": 1}) / 1000
    oxygen_mw = molecular_weight({"O": 2}) / 1000
    rows, missing = {}, []
    heat, carbon, oxygen = [], [], []
    for c, atoms, heat_of_combustion in zip(ids, constants.atomss, constants.Hcs_mass):
        moles = flow * fractions.get(c, 0) if flow == 0 or (flow is not None and fractions) else None
        component_mass = flow * weighted[c] if moles is not None else None
        row = dict(zip(("concentration", "mass_flow", "annual_mass"), _loads(component_mass, volume, time)))
        row["mass_fraction"] = weighted[c] / mw_mix if mw_mix else None
        is_organic = organic.get(c, _organic(atoms))
        row["organic"] = is_organic
        if fractions.get(c, 0) and flow != 0:
            if not atoms:
                missing.append({"code": "missing_formula", "component": c, "field": "formula"})
            elif is_organic is None:
                missing.append({"code": "missing_spec", "component": c, "field": "organic"})
        c_rate = o_rate = None
        if moles == 0 or is_organic is False:
            c_rate = o_rate = 0.0
        elif moles is not None and is_organic and atoms:
            c_rate = moles * atoms.get("C", 0) * carbon_mw
            demand = atoms.get("C", 0) + (atoms.get("H", 0) - 3 * atoms.get("N", 0)) / 4 - atoms.get("O", 0) / 2
            if atoms.keys() <= {"C", "H", "O", "N"} and demand >= 0:
                o_rate = moles * demand * oxygen_mw
        if fractions.get(c, 0) and (c_rate is None or o_rate is None):
            missing.extend({"code": "missing_spec", "component": c, "field": field}
                           for field, rate in (("total_organic_carbon", c_rate), ("theoretical_oxygen_demand", o_rate))
                           if rate is None)
        for metric, rate in (("total_organic_carbon", c_rate), ("theoretical_oxygen_demand", o_rate)):
            row.update(zip((metric, f"{metric}_flow", f"{metric}_annual_mass"), _loads(rate, volume, time)))
        carbon.append(c_rate)
        oxygen.append(o_rate)
        if weighted[c]:
            if atoms in ({"H": 2, "O": 1}, {"C": 1, "O": 2}, {"N": 2}, {"O": 2}) or (
                    atoms and atoms.keys() <= {"He", "Ne", "Ar", "Kr", "Xe", "Rn"}):
                heat.append(0.0)
            elif type(heat_of_combustion) in (int, float) and math.isfinite(heat_of_combustion) and heat_of_combustion < 0:
                heat.append(-heat_of_combustion * weighted[c] / mw_mix)
            else:
                heat.append(None)
                missing.append({"code": "missing_spec", "component": c, "field": "higher_heating_value"})
        rows[c] = row

    total = dict(zip(("concentration", "mass_flow", "annual_mass"), _loads(mass, volume, time)))
    total["volumetric_flow"] = volume
    total["annual_volume"] = volume * time if volume is not None else None
    total["higher_heating_value"] = math.fsum(heat) if mw_mix and None not in heat else None
    for metric, values in (("total_organic_carbon", carbon), ("theoretical_oxygen_demand", oxygen)):
        rate = math.fsum(values) if values and None not in values else None
        total.update(zip((metric, f"{metric}_flow", f"{metric}_annual_mass"), _loads(rate, volume, time)))
    total.update({k: _result_value(state, k, unit, sid) for k, unit in _STATE_UNITS.items()})
    total["phase"] = phase
    for field in ("temperature", "pressure", "phase", "volumetric_flow", "mass_flow", "higher_heating_value"):
        if total[field] is None and not any(item["field"] == field for item in missing):
            missing.append({"code": "missing_spec", "field": field})
    if not fractions and flow != 0:
        missing.append({"code": "missing_spec", "field": "mole_fractions"})
    if flow is None:
        missing.append({"code": "missing_spec", "field": "molar_flow"})
    return total, rows, missing


def waste(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Return characterisation, limit checks and missing fields by marked outlet."""
    try:
        doc, request = _record(doc, "doc"), _record(request, "request")
        results = _record(doc.get("results", {}), "results")
        if results.get("converged") is not True:
            raise DiagramError("safety_need_results")
        states = _record(results.get("streams", {}), "results.streams")
        fs = load({k: v for k, v in doc.items() if k != "results"})
        outlets = _record(request.get("outlets", {}), "outlets")
        products = {u.id for u in fs.units if u.type == "product"}
        if outlets.keys() - products:
            raise ValueError("outlets")
        organic = _record(request.get("organic", {}), "organic")
        ids = [c.id for c in fs.components]
        components = set(ids)
        if organic.keys() - components or any(type(flag) is not bool for flag in organic.values()):
            raise ValueError("organic")
        time = _number(request, "operating_time") if "operating_time" in request else 8000 * 3600.0
        _nonnegative(time, "operating_time", "operating_time", 366 * 86400)
        constants = _chemistry(fs) if outlets else None
        inlet = {s.to.unit: s.id for s in fs.streams}
        rows, exceedances = [], []
        for outlet, entry in outlets.items():
            entry = _record(entry, "outlets")
            waste_type = entry.get("type")
            if waste_type not in _TYPES:
                raise DiagramError("invalid_option", target=outlet, option="type")
            classification = entry.get("classification")
            if classification is not None:
                classification = _record(classification, "classification")
                classification = {k: _text(classification.get(k), k) for k in ("list", "code")}
            sid = inlet.get(outlet)
            state = _record(states.get(sid, {}), "results.streams")
            total, by_component, missing = _characterise(state, sid or outlet, ids, constants, organic, time)
            limits = []
            for limit in _array(entry.get("limits", []), "limits"):
                limit = _record(limit, "limits")
                component, metric = limit.get("component"), _text(limit.get("metric"), "metric")
                units = _TOTAL_UNITS if component is None else _COMPONENT_UNITS
                if metric not in units or (component is not None and _text(component, "component") not in components):
                    raise ValueError("limits")
                maximum = _nonnegative(limit.get("max"), outlet, metric)
                value = (total if component is None else by_component[component])[metric]
                check = {"metric": metric, "component": component, "max": _q(maximum, units[metric]),
                         "actual": _q(value, units[metric]) if value is not None else None,
                         "exceeded": value > maximum if value is not None else None}
                limits.append(check)
                if check["exceeded"]:
                    exceedances.append({"outlet": outlet, **check})
            total_units = _TOTAL_UNITS | _STATE_UNITS
            rows.append({"outlet": outlet, "stream": sid, "type": waste_type, "classification": classification,
                         "totals": {k: _q(v, total_units[k]) if v is not None and k in total_units else v
                                    for k, v in total.items()},
                         "components": {c: {k: _q(v, _COMPONENT_UNITS[k]) if v is not None and k != "organic" else v
                                            for k, v in row.items()} for c, row in by_component.items()},
                         "missing": missing, "limits": limits})
        answer = {"ok": True, "operating_time": _q(time, "s"), "outlets": rows, "exceedances": exceedances,
                  "theoretical_oxygen_demand_definition": THOD_DEFINITION, "issues": []}
        json.dumps(answer, allow_nan=False)
        return answer
    except (DiagramError, ValueError, TypeError, KeyError, AttributeError, ArithmeticError) as exc:
        return _error("waste", exc)
