"""Vacuum system load, pump-down time and liquid jet pumps (T215).

`vacuum(request)` works without a flowsheet (SI). Two kinds:

    {"type": "load", "volume", "pressure", "temperature": 298.15, "atmosphere": 101325,
     "correlation": "HEI2633" | "Seider" | "Ryans_Croll" | "Coker_Worthington",
     "process_gas": 0, "process_molar_mass": 0.02897, "saturated": true,
     "speed"?, "start_pressure"?}
    {"type": "liquid_jet", "primary_density", "secondary_density", five of "d_nozzle", "d_mixing",
     "primary_flow", "secondary_flow", "motive_pressure", "suction_pressure", "discharge_pressure",
     and loss coefficients "Kp": 0, "Ks": 0.1, "Km": 0.15, "Kd": 0.1}

Load: air leaking into a vessel by four published estimates, as implemented in `fluids`
(HEI 2633 fits for commercially tight vessels; Seider, Seader and Lewin; Ryans and Croll (1981);
Coker after Worthington (1955)), all given so the spread is visible; the chosen one sets the load.
The correlations take the depth of vacuum (atmospheric less absolute pressure). Seider's first
constant is 0.0298 in its printed equation and 0.0289 in the code of `fluids`; the code is used.
Process gas is added. With `saturated`, the gas leaves saturated with water at the suction
temperature (IAPWS-95 vapour pressure), m_w = n_gas M_w p_w / (P − p_w) by Dalton's law.

Pump-down of the vessel at a constant pumping speed S with an air leak throughput Q (isothermal ideal
gas, V dP/dt = −S P + Q; O'Hanlon, *A User's Guide to Vacuum Technology*, 3rd ed., ch. 13):
t = (V/S) ln((P0 − Q/S)/(P − Q/S)). The speed cannot hold P when S P ≤ Q.

Liquid jet pump: the one-dimensional momentum model of `fluids.liquid_jet_pump` (Karassik et al.,
*Pump Handbook*, and ESDU 85032); the two unknowns are solved from the five values given. Steam jet
ejectors are not modelled: their motive steam needs vendor or HEI performance data.
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Issue, Severity, Target
from .diagrams import DiagramError, _issue

R = 8.314462618
WATER = 0.01801528
CORRELATIONS = ("HEI2633", "Seider", "Ryans_Croll", "Coker_Worthington")
_JET = {"d_nozzle": "d_nozzle", "d_mixing": "d_mixing", "primary_flow": "Qp", "secondary_flow": "Qs",
        "motive_pressure": "P1", "suction_pressure": "P2", "discharge_pressure": "P5"}


def _q(value: float, unit: str) -> dict[str, Any]:
    return {"value": value, "unit": unit}


def _number(request: dict[str, Any], name: str, default: float | None = None, low: float = 0.0, strict: bool = True) -> float:
    value = request.get(name, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or (value <= low if strict else value < low):
        raise DiagramError("out_of_range", target="vacuum", spec=name, min=low, max=None)
    return float(value)


def leakage(volume: float, pressure: float, atmosphere: float) -> dict[str, float]:
    """Air leaking in, kg/s, by each correlation."""
    import fluids

    return {"HEI2633": fluids.vacuum_air_leakage_HEI2633(volume, pressure, atmosphere),
            "Seider": fluids.vacuum_air_leakage_Seider(volume, pressure, atmosphere),
            "Ryans_Croll": fluids.vacuum_air_leakage_Ryans_Croll(volume, pressure, atmosphere),
            "Coker_Worthington": fluids.vacuum_air_leakage_Coker_Worthington(pressure, atmosphere)}


def pump_down(volume: float, speed: float, start: float, end: float, leak: float) -> float | None:
    """Time to go from `start` to `end` Pa at a speed in m3/s with a leak throughput in Pa·m3/s."""
    floor = leak / speed
    if end <= floor:
        return None
    return volume / speed * math.log((start - floor) / (end - floor))


def _load(request: dict[str, Any]) -> dict[str, Any]:
    from chemicals.iapws import iapws95_Psat

    volume = _number(request, "volume")
    pressure = _number(request, "pressure")
    atmosphere = _number(request, "atmosphere", 101325.0)
    if pressure >= atmosphere:
        raise DiagramError("out_of_range", target="vacuum", spec="pressure", min=0, max=atmosphere)
    temperature = _number(request, "temperature", 298.15)
    chosen = request.get("correlation", "HEI2633")
    if chosen not in CORRELATIONS:
        raise DiagramError("invalid_option", target="vacuum", option="correlation")
    process = _number(request, "process_gas", 0.0, strict=False)
    molar = _number(request, "process_molar_mass", 0.02897)
    air = leakage(volume, pressure, atmosphere)
    gas_moles = air[chosen] / 0.02897 + process / molar
    issues: list[Issue] = []
    water = 0.0
    if request.get("saturated", True):
        vapour = iapws95_Psat(temperature) if 273.16 <= temperature < 647.096 else math.inf
        if vapour >= pressure:
            issues.append(Issue(Severity.WARNING, "vacuum_water_boils", "issues.vacuum_water_boils", Target("unit", "vacuum"), {"target": "vacuum"}))
        else:
            water = gas_moles * WATER * vapour / (pressure - vapour)
    total_moles = gas_moles + water / WATER
    values = {f"leak_{k}": _q(v, "kg/s") for k, v in air.items()}
    values.update({"air_leak": _q(air[chosen], "kg/s"), "process_gas": _q(process, "kg/s"), "water_vapour": _q(water, "kg/s"),
                   "total_load": _q(air[chosen] + process + water, "kg/s"),
                   "suction_volume_flow": _q(total_moles * R * temperature / pressure, "m3/s")})
    if request.get("speed") is not None:
        speed = _number(request, "speed")
        start = _number(request, "start_pressure", atmosphere)
        if start <= pressure:
            raise DiagramError("out_of_range", target="vacuum", spec="start_pressure", min=pressure, max=None)
        throughput = air[chosen] / 0.02897 * R * temperature
        time = pump_down(volume, speed, start, pressure, throughput)
        values["leak_throughput"] = _q(throughput, "Pa*m3/s")
        values["lowest_pressure"] = _q(throughput / speed, "Pa")
        if time is None:
            issues.append(Issue(Severity.WARNING, "vacuum_speed_too_small", "issues.vacuum_speed_too_small", Target("unit", "vacuum"), {"target": "vacuum"}))
        else:
            values["pump_down_time"] = _q(time, "s")
    return {"ok": True, "values": values, "issues": issues}


def _jet(request: dict[str, Any]) -> dict[str, Any]:
    import fluids

    rhop, rhos = _number(request, "primary_density"), _number(request, "secondary_density")
    known = {key: _number(request, name) for name, key in _JET.items() if request.get(name) is not None}
    if len(known) != 5:
        raise DiagramError("vacuum_jet_five")
    losses = {k: _number(request, k, d, strict=False) for k, d in (("Kp", 0.0), ("Ks", 0.1), ("Km", 0.15), ("Kd", 0.1))}
    try:
        found = fluids.liquid_jet_pump(rhop=rhop, rhos=rhos, nozzle_retracted=False, max_variations=10000, **losses, **known)
    except Exception as exc:  # the solver raises plain exceptions when no solution is found
        raise DiagramError("vacuum_jet_no_solution", detail=str(exc)) from exc
    back = {v: k for k, v in _JET.items()}
    units = {"d_nozzle": "m", "d_mixing": "m", "primary_flow": "m3/s", "secondary_flow": "m3/s"}
    values = {back[k]: _q(float(v), units.get(back[k], "Pa")) for k, v in found.items() if k in back}
    values.update({"flow_ratio": _q(float(found["M"]), "1"), "area_ratio": _q(float(found["R"]), "1"),
                   "head_ratio": _q(float(found["N"]), "1"), "efficiency": _q(float(found["efficiency"]), "1")})
    issues = []
    if not 0 < found["efficiency"] < 1:
        issues.append(Issue(Severity.WARNING, "vacuum_jet_efficiency", "issues.vacuum_jet_efficiency", Target("unit", "vacuum"), {"target": "vacuum"}))
    return {"ok": True, "values": values, "issues": issues}


def vacuum(request: dict[str, Any]) -> dict[str, Any]:
    """Vacuum load and pump-down, or a liquid jet pump; never raises for bad input."""
    try:
        kind = request.get("type", "load")
        if kind == "load":
            return _load(request)
        if kind == "liquid_jet":
            return _jet(request)
        raise DiagramError("invalid_option", target="vacuum", option="type")
    except DiagramError as exc:
        code, params = exc.code, exc.params
    except ValueError as exc:
        code, params = "unknown_component_data", {"detail": str(exc)}
    return {"ok": False, "values": {}, "issues": [_issue(Severity.ERROR, code, **params)]}
