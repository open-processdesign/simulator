"""Counter-flow wet cooling tower: heat and water balances (T216).

`cooling_tower(request)` takes, in SI units:

    {"water_flow" (kg/s), "hot_water_temperature", "cold_water_temperature", "wet_bulb_temperature",
     "dry_bulb_temperature"?, "pressure"? (101325 Pa), "liquid_gas_ratio"? or "ratio_to_minimum"? (1.3),
     "drift"? (0.0002 of the circulating water), "cycles"? (4)}

Moist air follows ASHRAE Handbook — Fundamentals (2017), ch. 1: humidity ratio
W = 0.621945 p_w / (p − p_w), enthalpy h = 1.006 t + W (2501 + 1.86 t) kJ/kg dry air with t in °C,
and the humidity of air with a given wet bulb from eq. 33. Saturation pressure of water is
IAPWS-IF97 (`chemicals.iapws.Psat_IAPWS`). The dry bulb defaults to the wet bulb (saturated air).

Merkel's method (Merkel 1925; CTI ATC-105) with a constant water heat capacity of
4.186 kJ/(kg·K): the air leaves on the operating line h = h_in + (L/G) c_p (T − T_cold) and the
tower characteristic is KaV/L = ∫ c_p dT / (h_s(T) − h), integrated here by Simpson's rule on 200
intervals. The largest L/G is where the operating line first touches the saturation curve; a
ratio_to_minimum of 1.3 takes 1/1.3 of that L/G, i.e. 1.3 times the least air.

Water balance (Perry's Chemical Engineers' Handbook, 9th ed., §12): the air is taken to leave
saturated at the enthalpy of the operating line, so evaporation is G (W_out − W_in); drift is a
fraction of the circulating water; blowdown B = E / (C − 1) − D keeps C cycles of
concentration (never below zero); makeup M = E + D + B.
"""

from __future__ import annotations

import math
from typing import Any

from chemicals.iapws import Psat_IAPWS
from scipy.optimize import brentq

from .adapter import Issue, Severity, Target
from .diagrams import DiagramError

_CP = 4.186  # kJ/(kg·K), Merkel's constant water heat capacity
_RATIO = 0.621945
_INTERVALS = 200


def _q(value: float, unit: str) -> dict[str, Any]:
    return {"value": float(value), "unit": unit}


def saturation_ratio(T: float, P: float) -> float:
    """Humidity ratio of saturated air, kg water per kg dry air."""
    pw = Psat_IAPWS(T)
    if pw >= P:
        raise DiagramError("out_of_range", target="cooling_tower", spec="temperature", min=None, max=T)
    return _RATIO * pw / (P - pw)


def enthalpy(T: float, W: float) -> float:
    """Moist air enthalpy, kJ/kg dry air, from 0 °C dry air and liquid water."""
    t = T - 273.15
    return 1.006 * t + W * (2501 + 1.86 * t)


def saturated_enthalpy(T: float, P: float) -> float:
    return enthalpy(T, saturation_ratio(T, P))


def humidity_from_wet_bulb(T: float, T_wet: float, P: float) -> float:
    """ASHRAE Fundamentals ch. 1, eq. 33 (wet bulb above 0 °C)."""
    t, tw = T - 273.15, T_wet - 273.15
    ws = saturation_ratio(T_wet, P)
    return ((2501 - 2.326 * tw) * ws - 1.006 * (t - tw)) / (2501 + 1.86 * t - 4.186 * tw)


def merkel(T_cold: float, T_hot: float, h_in: float, lg: float, P: float, intervals: int = _INTERVALS) -> float:
    """KaV/L by Simpson's rule; inf if the operating line reaches the saturation curve."""
    step = (T_hot - T_cold) / intervals
    total = 0.0
    for k in range(intervals + 1):
        T = T_cold + k * step
        gap = saturated_enthalpy(T, P) - (h_in + lg * _CP * (T - T_cold))
        if gap <= 0:
            return math.inf
        weight = 1 if k in (0, intervals) else 4 if k % 2 else 2
        total += weight * _CP / gap
    return total * step / 3


def _largest_ratio(T_cold: float, T_hot: float, h_in: float, P: float) -> float:
    """L/G at which the operating line touches the saturation curve (Brent on the closest gap)."""
    points = [T_cold + (T_hot - T_cold) * k / _INTERVALS for k in range(1, _INTERVALS + 1)]
    return min((saturated_enthalpy(T, P) - h_in) / (_CP * (T - T_cold)) for T in points)


def _number(request: dict[str, Any], name: str, default: float | None = None, low: float = 0.0,
            high: float = math.inf, zero: bool = False) -> float:
    value = request.get(name, default)
    if value is None:
        raise DiagramError("missing_spec", target="cooling_tower", spec=name)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) \
            or not (low <= value if zero else low < value) or value > high:
        raise DiagramError("out_of_range", target=name, spec=name, min=low, max=None if math.isinf(high) else high)
    return float(value)


def cooling_tower(request: dict[str, Any]) -> dict[str, Any]:
    """Result with `ok`, `values` and `issues`; never raises for bad input."""
    try:
        if not isinstance(request, dict):
            raise DiagramError("invalid_option", target="cooling_tower", option="request")
        allowed = {"water_flow", "hot_water_temperature", "cold_water_temperature", "wet_bulb_temperature",
                   "dry_bulb_temperature", "pressure", "liquid_gas_ratio", "ratio_to_minimum", "drift", "cycles"}
        unknown = sorted(map(str, set(request) - allowed))
        if unknown:
            raise DiagramError("invalid_option", target="cooling_tower", option=unknown[0])
        if "liquid_gas_ratio" in request and "ratio_to_minimum" in request:
            raise DiagramError("invalid_option", target="cooling_tower", option="ratio_to_minimum")
        L = _number(request, "water_flow")
        T_hot = _number(request, "hot_water_temperature", high=373.15)
        T_cold = _number(request, "cold_water_temperature", high=373.15)
        T_wet = _number(request, "wet_bulb_temperature", low=273.15, high=373.15)
        T_dry = _number(request, "dry_bulb_temperature", T_wet, high=373.15)
        P = _number(request, "pressure", 101325.0, low=5e4, high=2e5)
        drift = _number(request, "drift", 0.0002, high=0.01, zero=True)
        cycles = _number(request, "cycles", 4.0, low=1.0, high=50.0)
        if T_dry < T_wet:
            raise DiagramError("cooling_tower_dry_bulb")
        if T_hot <= T_cold:
            raise DiagramError("cooling_tower_range")
        if T_cold <= T_wet:
            raise DiagramError("cooling_tower_approach")

        W_in = humidity_from_wet_bulb(T_dry, T_wet, P)
        h_in = enthalpy(T_dry, W_in)
        largest = _largest_ratio(T_cold, T_hot, h_in, P)
        if "liquid_gas_ratio" in request:
            lg = _number(request, "liquid_gas_ratio")
            if lg >= largest:
                raise DiagramError("cooling_tower_too_little_air", largest=round(largest, 3))
        else:
            factor = _number(request, "ratio_to_minimum", 1.3, low=1.0, high=10.0)
            lg = largest / factor
        G = L / lg
        heat = L * _CP * (T_hot - T_cold)  # kW
        h_out = h_in + heat / G
        # Leaving air: saturated at the temperature whose saturated enthalpy is h_out, always below the hot water.
        T_out = brentq(lambda T: saturated_enthalpy(T, P) - h_out, 250.0, T_hot, xtol=1e-10)
        W_out = saturation_ratio(T_out, P)
        evaporation = G * (W_out - W_in)
        drift_loss = drift * L
        blowdown = max(0.0, evaporation / (cycles - 1) - drift_loss) if cycles > 1 else math.inf
        issues = []
        if not math.isfinite(blowdown):
            raise DiagramError("out_of_range", target="cycles", spec="cycles", min=1, max=50)
        if evaporation / (cycles - 1) < drift_loss:
            issues.append(Issue(Severity.WARNING, "cooling_tower_no_blowdown", "issues.cooling_tower_no_blowdown",
                                Target("unit", None), {}))
        approach = T_cold - T_wet
        if approach < 2.8:  # 5 °F, below which towers are rarely bought (Perry's §12)
            issues.append(Issue(Severity.WARNING, "cooling_tower_close_approach", "issues.cooling_tower_close_approach",
                                Target("unit", None), {"value": round(approach, 2)}))
        kav = merkel(T_cold, T_hot, h_in, lg, P)
        air_volume = G * 287.042 * T_dry * (1 + 1.607858 * W_in) / P  # ASHRAE ch. 1, eq. 26
        return {"ok": True, "issues": issues, "values": {
            "heat_load": _q(heat * 1e3, "W"), "range": _q(T_hot - T_cold, "K"), "approach": _q(approach, "K"),
            "liquid_gas_ratio": _q(lg, "1"), "largest_liquid_gas_ratio": _q(largest, "1"),
            "merkel_number": _q(kav, "1"), "air_flow": _q(G, "kg/s"), "air_volume_flow": _q(air_volume, "m3/s"),
            "inlet_humidity": _q(W_in, "1"), "outlet_humidity": _q(W_out, "1"),
            "inlet_enthalpy": _q(h_in * 1e3, "J/kg"), "outlet_enthalpy": _q(h_out * 1e3, "J/kg"),
            "outlet_air_temperature": _q(T_out, "K"), "evaporation": _q(evaporation, "kg/s"),
            "drift_loss": _q(drift_loss, "kg/s"), "blowdown": _q(blowdown, "kg/s"),
            "makeup": _q(evaporation + drift_loss + blowdown, "kg/s"),
            "evaporation_fraction": _q(evaporation / L, "1"),
        }, "profile": [
            {"temperature": T, "saturated_enthalpy": saturated_enthalpy(T, P) * 1e3,
             "air_enthalpy": (h_in + lg * _CP * (T - T_cold)) * 1e3}
            for T in (T_cold + (T_hot - T_cold) * k / 20 for k in range(21))]}
    except DiagramError as exc:
        return {"ok": False, "values": {}, "profile": [], "issues": [
            Issue(Severity.ERROR, exc.code, f"issues.{exc.code}", Target("unit", None), dict(exc.params))]}
