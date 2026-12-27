"""Where the parameters behind a solved flowsheet come from, and which are used outside their range (T1402; D902).

`origins` gives one line for every correlation and pair parameter that the solution uses:

    {"kind": "property" | "pair" | "k_value" | "method", "name": property, "kij", "nrtl", ..., "components": [ids], "names": [names],
     "enters": "balance" | "stream_table", "origin": "user" | "data" | "estimate" | "missing" | "default", "source": text,
     "range": [low, high] in K or None, "used": [low, high] in K or None, "beyond": {"below": K, "above": K} or None,
     "values": [[T, value], ...] or [[name, value], ...], "unit": text, "above_critical": bool, "units": [ids] of units with their own method}

*Data quality* (T314) lists the properties of the components whether the method needs them or not. Here a line exists only if the
number is part of the solution: Peng–Robinson takes no vapour pressure, so its range does not matter there. `used` spans the solved
streams and the stages of the columns where the engine reads the correlation (`_where`). A pair counts where its phases are in equilibrium
and both components are present, as in the warning of the solver (T1345).
"""

from __future__ import annotations

import math
import re
import warnings
from collections.abc import Iterable, Mapping
from typing import Any

from ..models import Component, Flowsheet, load
from .match import PRESENT, _phases, _value

ROOM = 0.5  # K, as in Data quality
PAIR_AMOUNT = 1e-3  # as in the warning of the solver
_LIQUID, _GAS, _ANY, _ONE_LIQUID, _ONE_GAS = "liquid", "gas", "any", "only liquid", "only gas"
_LIQUID_CP_END = 0.9  # of the critical temperature: from there on the liquid of the activity models follows the gas (liquid_enthalpy.py)
_OWN_VOLUME = {"TCPR", "BWRS", "GERG2008"}  # methods whose liquid volumes replace the correlations
_OWN_DATA = {"IAPWS97", "PITZER"}  # methods that bring all their data
_ACTIVITY = {"IDEAL", "NRTL", "WILSON", "UNIQUAC", "UNIFAC", "UNIFAC_DORTMUND", "MARGULES", "VANLAAR", "REGULAR", "FLORY"}
_ORIGIN = {"database": "data", "literature": "data", "regression": "data", "estimated": "estimate", "user": "user", "missing": "missing",
           "default": "default"}
_TABLES = {"nrtl": "ChemSep", "wilson": "ChemSep", "uniquac": "ChemSep"}
_SPAN = re.compile(r"(\d+(?:\.\d+)?)(?:–(\d+(?:\.\d+)?))? K\b")


def uses(package: str, enthalpy: str | None) -> dict[str, tuple[str, str]]:
    """Property correlations that enter a solution with this method: {property: (phase in which it is used, where it enters)}."""
    if package in _OWN_DATA:
        return {}
    out = {"gas_heat_capacity": (_ANY, "balance"), "liquid_viscosity": (_ONE_LIQUID, "stream_table"), "gas_viscosity": (_ONE_GAS, "stream_table"),
           "liquid_heat_capacity": (_ONE_LIQUID, "stream_table")}
    if package not in _OWN_VOLUME:
        out["liquid_density"] = (_LIQUID, "stream_table")
    if package in _ACTIVITY or package == "KVALUE":
        out["vapor_pressure"] = (_LIQUID, "balance")
    if (enthalpy or ("IDEAL" if package == "KVALUE" else package)) in _ACTIVITY:  # h of the liquid: see adapters/liquid_enthalpy.py
        out |= {"heat_of_vaporization": (_LIQUID, "balance"), "liquid_heat_capacity": (_LIQUID, "balance")}
    return out


class _Point:
    """A place in the solution: a stream, or a stage of a column. The stream table gives a viscosity and a heat capacity for
    streams of one phase only, and nothing for a stage."""

    def __init__(self, T: float, liquid: bool, gas: bool, fractions: Iterable[Mapping[str, float]], equilibrium: bool, stage: bool = False) -> None:
        one = set() if liquid == gas or stage else {_ONE_LIQUID if liquid else _ONE_GAS}
        self.T, self.phases, self.equilibrium, self.stage = T, {_ANY, *([_LIQUID] if liquid else []), *([_GAS] if gas else [])} | one, equilibrium, stage
        self.x: dict[str, float] = {}
        for f in fractions:
            for c, x in f.items():
                self.x[c] = max(self.x.get(c, 0.0), x)


def _points(doc: Mapping[str, Any], units: set[str] | None) -> list[_Point]:
    """All places of the solution; with `units` those of these units only."""
    results, types = doc["results"], {u["id"]: u for u in doc["units"]}
    out = []
    for s in doc["streams"]:
        state = results["streams"].get(s["id"])
        if state is None or not _value(state, "molar_flow") or _value(state, "temperature") is None:
            continue
        if units is not None and not {s["from"]["unit"], s["to"]["unit"]} & units:
            continue
        vapour = _value(state, "vapor_fraction")
        source = types[s["from"]["unit"]]
        apart = source["type"] not in ("feed", "product") and bool(_phases(source, []))
        out.append(_Point(_value(state, "temperature"), vapour is None or vapour < 1, vapour is None or vapour > 0,
                          [state.get("mole_fractions") or {}], apart or (vapour is not None and 0 < vapour < 1)))
    for uid, profile in (results.get("profiles") or {}).items():
        if units is not None and uid not in units:
            continue
        rows = {name: s["values"] for name, s in profile["series"].items()}
        stages = profile["axis"]["name"] == "stage"  # other profiles run along one phase
        if stages:
            for k, T in enumerate(rows.get("temperature", [])):
                out.append(_Point(T, True, True, [{n[2:]: v[k] for n, v in rows.items() if n[:2] == side} for side in ("x_", "y_")], True, stage=True))
    return out


def _span(points: list[_Point], present: Iterable[str], phase: str = _ANY, amount: float = PRESENT, equilibrium: bool = False) -> list[float] | None:
    present = list(present)
    found = [p.T for p in points if phase in p.phases and (p.equilibrium or not equilibrium) and all(p.x.get(c, 0.0) > amount for c in present)]
    return [min(found), max(found)] if found else None


def beyond(used: list[float] | None, limits: list[float] | None) -> dict[str, float] | None:
    """By how many kelvin the use leaves the range, on each side; None if it does not, or if one of the two is unknown."""
    if used is None or limits is None:
        return None
    below, above = limits[0] - used[0], used[1] - limits[1]
    if max(below, above) <= ROOM:
        return None
    return {"below": max(below, 0.0) if below > ROOM else 0.0, "above": max(above, 0.0) if above > ROOM else 0.0}


def _line(kind: str, name: str, ids: list[str], names: Mapping[str, str], **values: Any) -> dict[str, Any]:
    line = {"kind": kind, "name": name, "components": ids, "names": [names[c] for c in ids], "enters": "balance", "origin": "data", "source": "",
            "range": None, "used": None, "values": [], "unit": "", "above_critical": False, "units": [], **values}
    return {**line, "beyond": beyond(line["used"], line["range"])}


def _where(name: str, points: list[_Point], component: Component, enters: str, critical: Mapping[str, float | None], Tb: float | None) -> list[_Point]:
    """Places where the engine reads a correlation. Three have conditions of their own:

    - the heat of vaporization is read at the normal boiling point only (liquid_enthalpy.py);
    - the heat capacity of a liquid enters the balances of an activity model up to 0.9 Tc;
    - the density of a liquid comes from the correlations as long as no component is above its critical temperature (D830)."""
    Tc = critical[component.id]
    if name == "heat_of_vaporization":
        return [_Point(Tb, True, True, [{component.id: 1.0}], True)] if Tb and any(component.id in p.x and _LIQUID in p.phases for p in points) else []
    if name == "liquid_heat_capacity" and enters == "balance" and Tc:
        return [p for p in points if p.T < _LIQUID_CP_END * Tc]
    if name == "liquid_density":
        return [p for p in points if not p.stage and all(x <= 1e-9 or not critical[c] or p.T < critical[c] for c, x in p.x.items() if c in critical)]
    return points


def _properties(component: Component, points: list[_Point], method: tuple[str, str | None], solute: bool, names: Mapping[str, str],
                data: tuple[Any, Any], critical: Mapping[str, float | None]) -> list[dict[str, Any]]:
    from ..adapters.correlations import PROPERTIES
    from ..property_data import _limits, _source, _value as evaluate

    constants, props = data
    Tc, Tb = constants.Tcs[0], constants.Tbs[0]
    out = []
    for name, (phase, enters) in uses(*method).items():
        if solute and name in ("vapor_pressure", "heat_of_vaporization"):  # Henry's law takes their place
            continue
        used = _span(_where(name, points, component, enters, critical, Tb), [component.id], phase)
        if used is None:
            continue
        attribute, unit = PROPERTIES[name]
        target = getattr(props, attribute)[0]
        if target.method is None:
            out.append(_line("property", name, [component.id], names, enters=enters, origin="missing", used=used, unit=unit))
            continue
        origin, source = _source(target.method, component, name)
        low, high = _limits(target, component, attribute)
        values = [[T, evaluate(target, name, T)] for T in dict.fromkeys(used)]
        out.append(_line("property", name, [component.id], names, enters=enters, origin=origin, source=source, range=[float(low), float(high)], used=used,
                         values=values, unit=unit, above_critical=bool(Tc and phase in (_LIQUID, _ONE_LIQUID) and used[1] > Tc)))
    return out


def _pair_range(name: str, source: str | None, cas: list[str | None]) -> tuple[list[float] | None, str]:
    """Temperatures of the measurements behind a pair, where its source gives them."""
    from ..data import wilson_pairs
    from ..data.henry_iapws import IAPWS

    if name == "wilson" and source is None and wilson_pairs.find(*cas):
        return [307.0, 360.0], wilson_pairs.SOURCE  # the range is that of its docstring
    if name == "henry" and source == "IAPWS G7-04" and cas[0] in IAPWS:
        return [273.15, 473.15], source
    found = _SPAN.search(source or "")
    return ([float(found[1]), float(found[2] or found[1])] if found else None), source or _TABLES.get(name, "")


def _pairs(fs: Flowsheet, points: list[_Point], names: Mapping[str, str]) -> list[dict[str, Any]]:
    from ..adapters.reference import binary_parameter_table, henry_solutes

    cas = {c.id: c.cas for c in fs.components}
    given = {(p.i, p.j, p.name.lower()): p.reference for p in fs.thermo.binary_parameters}
    solutes = henry_solutes(fs)
    groups: dict[tuple[str, tuple[str, str]], list[dict[str, Any]]] = {}
    for row in binary_parameter_table(fs):
        name = row["name"].split("_")[0]
        # Henry's constants have a direction, solute in solvent; the others belong to the pair.
        pair = (row["i"], row["j"]) if name == "henry" else tuple(sorted((row["i"], row["j"]), key=list(cas).index))
        groups.setdefault((name, pair), []).append(row)
    out = []
    for (name, pair), rows in groups.items():
        used = _span(points, pair, _LIQUID, PRESENT if solutes & set(pair) else PAIR_AMOUNT, equilibrium=True)
        if used is None:
            continue
        # The weakest of the parameters decides, as in Data quality; a default α says nothing.
        order = ("missing", "estimated", "database", "regression", "literature", "user", "default")
        weakest = min(rows, key=lambda r: order.index(r["source"]))
        reference = weakest.get("reference") or given.get((weakest["i"], weakest["j"], weakest["name"]))
        limits, source = _pair_range(name, reference, [cas[c] for c in pair]) if weakest["source"] == "database" else (None, reference or "")
        out.append(_line("pair", name, list(pair), names, origin=_ORIGIN[weakest["source"]], source=source, range=limits, used=used,
                         values=[[f"{r['name']} {names[r['i']]} → {names[r['j']]}" if len(rows) > 1 and not name == "henry" else r["name"], r["value"]] for r in rows]))
    return out


def _method_lines(fs: Flowsheet, points: list[_Point], names: Mapping[str, str]) -> list[dict[str, Any]]:
    from ..adapters import gerg_mixture, k_models

    out = []
    for row in fs.thermo.k_values if fs.thermo.package == "KVALUE" else []:
        used = _span(points, [row.component], _ANY, equilibrium=True)
        if used is not None:
            curve = k_models.KCurve(row)
            limits = [curve.T_min, curve.T_max] if curve.T_min > 0 and math.isfinite(curve.T_max) else None
            out.append(_line("k_value", "k_value", [row.component], names, origin="user", source=row.reference or "", range=limits, used=used,
                             values=[[T, math.exp(curve.ln_k(T))] for T in dict.fromkeys(used)], unit="1"))
    if "GERG2008" in (fs.thermo.package, fs.thermo.enthalpy) and (used := _span(points, [])):
        out.append(_line("method", "GERG2008", [], names, source="GERG-2008", range=list(gerg_mixture.T_RANGE), used=used))
    return out


def _own_method(name: str, points: list[_Point], names: Mapping[str, str]) -> list[dict[str, Any]]:
    """Methods that bring all their data: one line with the range of the whole."""
    source, limits = {"IAPWS97": ("IAPWS-IF97", [273.15, 2273.15]), "PITZER": ("Pitzer", [273.15, 373.15])}[name]
    used = _span(points, [])
    return [_line("method", name, [], names, source=source, range=limits, used=used)] if used else []


def origins(doc: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Lines for the solved flowsheet; units with a method of their own get lines of their own."""
    from ..adapters.correlations import property_data

    fs = load({k: v for k, v in doc.items() if k != "results"})
    names = {c.id: c.name for c in fs.components}
    scopes: list[tuple[Any, list[str]]] = []
    own = {u.id for u in fs.units if u.thermo is not None}
    scopes.append((fs.thermo, []))
    for unit in fs.units:
        if unit.thermo is None:
            continue
        known = next((ids for thermo, ids in scopes[1:] if thermo == unit.thermo), None)
        if known is None:
            scopes.append((unit.thermo, [unit.id]))
        else:
            known.append(unit.id)
    others = {u.id for u in fs.units if u.type not in ("feed", "product")} - own
    out = []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        data = {c.id: property_data([c]) for c in fs.components} if any(t.package not in _OWN_DATA for t, _ in scopes) else {}
        critical = {c: constants.Tcs[0] for c, (constants, _) in data.items()}
        for thermo, units in scopes:
            points = _points(doc, set(units) or (others if own else None))
            part = fs.model_copy(update={"thermo": thermo})
            if thermo.package in _OWN_DATA:
                out += [{**line, "units": units} for line in _own_method(thermo.package, points, names)]
                continue
            solutes = set(thermo.henry_components) if thermo.package in ("NRTL", "WILSON") else set()
            lines = [line for c in fs.components for line in _properties(c, points, (thermo.package, thermo.enthalpy), c.id in solutes, names,
                                                                                    data[c.id], critical)]
            lines += _pairs(part, points, names) if len(fs.components) > 1 else []
            out += [{**line, "units": units} for line in lines + _method_lines(part, points, names)]
    return out


def summary(lines: Iterable[Mapping[str, Any]]) -> dict[str, int]:
    """Counts of what a reader has to look at. A line can be in more than one."""
    lines = list(lines)
    return {"lines": len(lines), "outside": sum(x["beyond"] is not None for x in lines), "estimate": sum(x["origin"] == "estimate" for x in lines),
            "missing": sum(x["origin"] == "missing" for x in lines), "without_range": sum(x["range"] is None and x["origin"] == "data" for x in lines)}
