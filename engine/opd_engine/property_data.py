"""Property correlations of a component, for display (T186).

    request: {"component": id, "property"?: name, "temperature"?: K, "T_min"?: K, "T_max"?: K}

`properties` lists every property with the correlation in use: its kind ("user", "data" for fitted
measurements, "estimate"), source, temperature range and value at `temperature`. `columns` is the
curve of one property, with up to three other sources in the range where each holds.
"""

from __future__ import annotations

import math
import warnings
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .adapter import Issue, Severity, Target
from .adapters.correlations import MEASURED, PROPERTIES, CorrelationError, property_data
from .data.property_fits import ARTICLES, RATIOS, VAPOR_PRESSURES
from .models import Component, CorrelatedProperty

_POINTS = 60
_ZABRANSKY = "Zábranský et al. (1996), recommended heat capacities"
# Methods of thermo that are fitted to measurements, and where they come from.
_DATA = {
    "HEOS_FIT_TRCIG": "reference equation of state (CoolProp), above its range TRC, Kabo et al. (1994)",
    "HEOS_FIT_WEBBOOK_SHOMATE": "reference equation of state (CoolProp), above its range Shomate, NIST WebBook",
    "HEOS_FIT_NASA": "reference equation of state (CoolProp), above its range NASA TM-4513 (1993)",
    "HEOS_FIT": "reference equation of state (CoolProp)", "REFPROP_FIT": "reference equation (REFPROP)",
    "IAPWS_PSAT": "IAPWS", "IAPWS_SIGMA": "IAPWS", "HUBER_LAESECKE_FRIEND_2006": "Huber, Laesecke & Friend (2006)",
    "ALCOCK_ELEMENTS": "Alcock et al. (1984)", "DIPPR_PERRY_8E": "Perry's Handbook, 8th ed.",
    "VDI_PPDS": "VDI Heat Atlas", "VDI_TABULAR": "VDI Heat Atlas, table", "LANDOLT": "Landolt–Börnstein",
    "ANTOINE_WEBBOOK": "Antoine, NIST WebBook", "ANTOINE_POLING": "Antoine, Poling et al. (2001)",
    "ANTOINE_EXTENDED_POLING": "extended Antoine, Poling et al. (2001)", "WAGNER_POLING": "Wagner, Poling et al. (2001)",
    "WAGNER_MCGARRY": "Wagner, McGarry (1983)", "DIPPR101_JOINED": "measured data joined with the boiling and critical point",
    "TRCIG": "TRC, Kabo et al. (1994)", "WEBBOOK_SHOMATE": "Shomate, NIST WebBook", "POLING_POLY": "Poling et al. (2001)",
    "POLING_CONST": "Poling et al. (2001), one value", "CRCSTD": "CRC Handbook, one value", "JANAF": "JANAF",
    "RACKETTFIT": "Rackett, fitted", "HTCOSTALDFIT": "COSTALD, fitted", "MMSNM0FIT": "Mchaweh et al., fitted",
    "CRC_INORG_L": "CRC Handbook", "CRC_INORG_L_CONST": "CRC Handbook, one value", "JASPER": "Jasper (1972)",
    "SOMAYAJULU": "Somayajulu (1988)", "SOMAYAJULU2": "Mulero et al. (2012)", "REFPROP": "Mulero et al. (2012)",
    "DUTT_PRASAD": "Viswanath & Natarajan (1989)", "VISWANATH_NATARAJAN_2": "Viswanath & Natarajan (1989)",
    "VISWANATH_NATARAJAN_2E": "Viswanath & Natarajan (1989)", "VISWANATH_NATARAJAN_3": "Viswanath & Natarajan (1989)",
    "Fit 2023": "fit of thermo to collected data (2023)",
}
_ESTIMATES = {
    "AMBROSE_WALTON_TB": "Ambrose–Walton through the boiling point", "AMBROSE_WALTON": "Ambrose–Walton",
    "MORGAN_KOBAYASHI": "Morgan–Kobayashi", "RIEDEL": "Riedel", "JOBACK": "Joback groups", "LASTOVKA_SHAW": "Lastovka–Shaw",
    "DADGOSTAR_SHAW": "Dadgostar–Shaw", "ROWLINSON_POLING": "Rowlinson–Poling", "MMSNM0": "Mchaweh et al.", "YAMADA_GUNN": "Yamada–Gunn",
    "LETSOU_STIEL": "Letsou–Stiel", "GHARAGHEIZI": "Gharagheizi et al.", "GHARAGHEIZI_L": "Gharagheizi et al.",
    "GHARAGHEIZI_G": "Gharagheizi et al.", "YOON_THODOS": "Yoon–Thodos", "DIPPR_9B": "DIPPR procedure 9B",
    "MIQUEU": "Miqueu et al.", "BROCK_BIRD": "Brock–Bird",
}


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")

    component: str
    property: CorrelatedProperty = "vapor_pressure"
    temperature: float = Field(default=298.15, gt=0, le=5000)
    T_min: float | None = Field(default=None, gt=0, le=5000)
    T_max: float | None = Field(default=None, gt=0, le=5000)


def _source(method: str, component: Component, name: str) -> tuple[str, str]:
    if method == "USER":
        entry = next((c for c in component.correlations if c.property == name), None)
        return "user", (entry.reference or entry.equation) if entry else ""
    if method == MEASURED:
        fits = VAPOR_PRESSURES if name == "vapor_pressure" else RATIOS[PROPERTIES[name][0]]
        first, *others = fits[component.cas or ""][1]
        return "data", f"NIST ThermoML, doi:{ARTICLES[first]}" + (f" and {len(others)} more" if others else "")
    base = next((m for m in _DATA if method == m or method.startswith(m + "_")), None)
    if method.startswith("ZABRANSKY"):
        return "data", _ZABRANSKY
    if base:
        return "data", _DATA[base]
    return "estimate", _ESTIMATES.get(method, method.replace("_", " ").capitalize())


def _limits(target: Any, component: Component, attribute: str) -> tuple[float, float]:
    """Where the method holds; for a method scaled to measurements, the measured temperatures."""
    if target.method == MEASURED and component.cas in RATIOS.get(attribute, {}):
        return RATIOS[attribute][component.cas][0][:2]
    return target.T_limits[target.method]


def _value(target: Any, name: str, T: float, method: str | None = None) -> float | None:
    try:
        v = target.T_dependent_property(T) if method is None else target.calculate(T, method)
    except Exception:  # noqa: BLE001 — thermo raises many kinds outside a method's range
        return None
    if not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
        return None
    return 1 / v if name == "liquid_density" else float(v)


def properties(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    def failed(code: str, **params: Any) -> dict[str, Any]:
        return {"ok": False, "issues": [Issue(Severity.ERROR, code, f"issues.{code}", Target("thermo", None), params)]}

    try:
        req = Request.model_validate(request)
        data = next((c for c in doc.get("components", []) if c.get("id") == req.component), None)
        if data is None:
            raise ValueError(f"no component {req.component}")
        component = Component.model_validate(data)
    except ValidationError as exc:
        return failed("invalid_request", detail=exc.errors()[0]["msg"])
    except ValueError as exc:
        return failed("invalid_request", detail=str(exc))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            constants, props = property_data([component])
        except CorrelationError as exc:
            return failed("invalid_correlation", detail=str(exc))
        except ValueError as exc:
            return failed("unknown_component_data", detail=str(exc))
        rows = []
        for name, (attribute, unit) in PROPERTIES.items():
            target = getattr(props, attribute)[0]
            if target.method is None:
                rows.append({"property": name, "kind": "missing", "source": "", "T_min": None, "T_max": None, "value": None, "unit": unit})
                continue
            kind, source = _source(target.method, component, name)
            low, high = _limits(target, component, attribute)
            rows.append({"property": name, "kind": kind, "source": source, "T_min": float(low), "T_max": float(high),
                         "value": _value(target, name, req.temperature), "unit": unit})
        return {"ok": True, "issues": [], "properties": rows, "columns": _curve(component, constants, props, req)}


def _curve(component: Component, constants: Any, props: Any, req: Request) -> dict[str, Any]:
    attribute, unit = PROPERTIES[req.property]
    target = getattr(props, attribute)[0]
    if target.method is None:
        return {}
    Tc, Tb = constants.Tcs[0], constants.Tbs[0]
    gas = req.property.startswith("gas_")
    low = req.T_min or (298.15 if gas else max(0.6 * Tb, min(constants.Tms[0] or 0, 0.95 * Tb)))
    high = req.T_max or (max(1000.0, low + 100) if gas else 0.98 * Tc)
    if high <= low:
        low, high = high * 0.6, high
    temperatures = [low + (high - low) * k / (_POINTS - 1) for k in range(_POINTS)]
    columns = {"temperature": {"unit": "K", "values": temperatures},
               "in_use": {"unit": unit, "values": [_value(target, req.property, T) for T in temperatures],
                          "label": _source(target.method, component, req.property)[1]}}
    seen, others = {columns["in_use"]["label"]}, []
    for method in sorted(target.all_methods - {target.method}):
        kind, source = _source(method, component, req.property)
        limits = target.T_limits.get(method)
        if kind != "data" or source in seen or not limits or limits[0] >= min(limits[1], high) or limits[1] <= low:
            continue
        values = [_value(target, req.property, T, method) if limits[0] <= T <= limits[1] else None for T in temperatures]
        if sum(v is not None for v in values) >= 2:
            seen.add(source)
            others.append((-sum(v is not None for v in values), source, values))
    for k, (_, source, values) in enumerate(sorted(others)[:3], 1):
        columns[f"other_{k}"] = {"unit": unit, "values": values, "label": source}
    return columns
