"""Air cooler and fired heater for a heater or cooler of a solved flowsheet (T159D).

`heat_equipment(doc, request)` reads the unit, its streams and the results of the document (SI):

    {"type": "air_cooler", "unit", "air_temperature"?, "process_coefficient"?, "rows"?, "passes"?,
     "face_velocity"?, "tube_length"?, "fan_efficiency"?}

    {"type": "fired_heater", "unit", "fuel": "methane" | "ethane" | "propane" | "hydrogen",
     "excess_air"?, "stack_temperature"?, "air_temperature"?, "heat_loss"?}

Air cooler: a bundle of the usual high-fin tubes (25.4 mm steel tube, 15.9 mm aluminium fins,
394 per metre, 63.5 mm triangular pitch). For a chosen number of rows and face velocity the air
outlet temperature follows from Q = U A F ΔT = m c_p ΔT_air. Air side: Briggs and Young (1963) for
heat transfer and ESDU (1986) for the pressure drop, as coded in `ht`; crossflow correction of
Roetzel and Nicole (1975). The process side is followed in zones of equal duty (D028), so
condensation is treated correctly. `process_coefficient` includes fouling and refers to the bare
outside tube area, as do `area` and `u_overall`. `required_area` is from heat transfer,
and `available_area` is from the sized bundle rounded up to whole tubes per row.

Fired heater: complete combustion with excess dry air; heat balance between fuel at 298.15 K, air
and flue gas at the stack temperature, with a loss through the casing given as a fraction of the
fuel's lower heating value. Dissociation is neglected.
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Any

from .adapter import Issue, Severity, Target
from .adapters.reference import _Thermo, _zone_ua
from .diagrams import DiagramError
from .models import load
from .safety import _setting

_ATM, _R, _T0 = 101325.0, 8.314462618, 298.15
_AIR_MW, _AIR_CP = 0.0289652, 1007.0
_STANDARD_DENSITY = 1.2  # kg/m³ at 21 °C, the basis of face velocities
_ZONES = 10
_K_WALL, _K_FIN = 45.0, 205.0  # carbon steel tube, aluminium fin, W/(m·K)
_TUBE = {"tube_diameter": 0.0254, "tube_thickness": 0.0021, "fin_thickness": 0.0004, "fin_density": 394.0,
         "fin_height": 0.0159, "pitch_normal": 0.0635, "pitch_parallel": 0.0635 * math.sqrt(3) / 2}

_CAS = {"CO2": "124-38-9", "H2O": "7732-18-5", "N2": "7727-37-9", "O2": "7782-44-7",
        "methane": "74-82-8", "ethane": "74-84-0", "propane": "74-98-6", "hydrogen": "1333-74-0"}
_FUELS = {"methane": (1, 4), "ethane": (2, 6), "propane": (3, 8), "hydrogen": (0, 2)}  # C, H atoms
_MW = {"C": 0.0120107, "H": 0.00100794, "CO2": 0.0440095, "H2O": 0.01801528, "N2": 0.0280134, "O2": 0.0319988}


def _q(value: float, unit: str) -> dict[str, Any]:
    return {"value": float(value), "unit": unit}


def _issue(severity: Severity, code: str, **params: Any) -> Issue:
    return Issue(severity, code, f"issues.{code}", Target("unit", params.get("unit")), params)


def _whole(request: dict[str, Any], name: str, default: int, high: int) -> int:
    value = request.get(name, default)
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= high:
        raise DiagramError("out_of_range", target=name, spec=name, min=1, max=high)
    return value


def _air_side(rows: int, passes: int, velocity: float, T: float) -> tuple[float, float, float]:
    """(coefficient on the bare area, bare area per face area, pressure drop) at the mean air temperature."""
    from fluids.geometry import AirCooledExchanger
    from ht import dP_ESDU_high_fin, h_Briggs_Young

    bank = AirCooledExchanger(tube_rows=rows, tube_passes=passes, tubes_per_row=50, tube_length=1.0, **_TUBE)
    rho = _ATM * _AIR_MW / (_R * T)
    mu = 1.716e-5 * (T / 273.15) ** 1.5 * (273.15 + 110.4) / (T + 110.4)  # Sutherland
    k = 0.0241 * (T / 273.15) ** 1.5 * (273.15 + 194.0) / (T + 194.0)
    face = 50 * _TUBE["pitch_normal"]
    m = _STANDARD_DENSITY * velocity * face
    h = h_Briggs_Young(m=m, A=bank.A, A_min=bank.A_min, A_increase=bank.A_increase, A_fin=bank.A_fin,
                       A_tube_showing=bank.A_tube_showing, tube_diameter=bank.tube_diameter,
                       fin_diameter=bank.fin_diameter, bare_length=bank.bare_length,
                       fin_thickness=bank.fin_thickness, rho=rho, Cp=_AIR_CP, mu=mu, k=k, k_fin=_K_FIN)
    drop = dP_ESDU_high_fin(m=m, A_min=bank.A_min, A_increase=bank.A_increase,
                            flow_area_contraction_ratio=bank.flow_area_contraction_ratio,
                            tube_diameter=bank.tube_diameter, pitch_parallel=bank.pitch_parallel,
                            pitch_normal=bank.pitch_normal, tube_rows=rows, rho=rho, mu=mu)
    return float(h), bank.A_bare_tube / face, float(drop)


def _process_curve(doc: dict[str, Any], inlet: dict[str, Any], outlet: dict[str, Any]) -> tuple[float, list[float], list[float]]:
    """Duty removed, and the process temperature against it from the cold end, zones of equal duty."""
    fs = load({"format": "opd-flowsheet", "version": "0.1", "name": "draft", "components": doc.get("components", []),
               "thermo": doc.get("thermo", {"package": "PR"}), "units": [], "streams": []})
    th = _Thermo(fs)
    zs = [max(inlet["mole_fractions"].get(cid, 0.0), 0.0) for cid in th.ids]
    zs = [z / sum(zs) for z in zs]

    def enthalpy(s: dict[str, Any]) -> float:
        vf, P, T = (s[k]["value"] for k in ("vapor_fraction", "pressure", "temperature"))
        try:  # also a saturated liquid or vapour, whose phase T and P alone do not tell
            saturated = th.flash(zs, P=P, VF=vf)
            if 0 < vf < 1 or abs(saturated.T - T) < 1e-3:
                return float(saturated.H)  # type: ignore[arg-type]
        except Exception:  # noqa: BLE001 — no saturation at this pressure
            pass
        return float(th.flash(zs, P=P, T=T).H)  # type: ignore[arg-type]

    try:
        h_in, h_out = enthalpy(inlet), enthalpy(outlet)
    except Exception as exc:  # noqa: BLE001
        raise DiagramError("diagram_no_equilibrium") from exc
    return _enthalpy_curve(th, zs, inlet["molar_flow"]["value"],
                           (inlet["pressure"]["value"], inlet["temperature"]["value"], h_in),
                           (outlet["pressure"]["value"], outlet["temperature"]["value"], h_out))


def _enthalpy_curve(th, zs, flow, inlet, outlet):
    P_in, T_in, h_in = inlet
    P_out, T_out, h_out = outlet
    try:
        inner = [float(th.flash(zs, P=P_out + (P_in - P_out) * k / _ZONES, H=h_out + (h_in - h_out) * k / _ZONES).T)
                 for k in range(1, _ZONES)]
    except Exception as exc:  # noqa: BLE001 — no equilibrium at one of the points
        raise DiagramError("diagram_no_equilibrium") from exc
    duty = flow * (h_in - h_out)
    return duty, [duty * k / _ZONES for k in range(_ZONES + 1)], [T_out, *inner, T_in]


def _air_settings(request):
    air_in = _setting(request, "air_temperature", 308.15, 333.15, 223.15)
    h_process = _setting(request, "process_coefficient", 1000.0, 1e5)
    velocity = _setting(request, "face_velocity", 3.0, 6.0, 0.5)
    length = _setting(request, "tube_length", 9.0, 20.0)
    efficiency = _setting(request, "fan_efficiency", 0.65, 1.0)
    rows, passes = _whole(request, "rows", 4, 10), _whole(request, "passes", 1, 10)
    if passes > rows:
        raise DiagramError("out_of_range", target="passes", spec="passes", min=1, max=rows)
    return air_in, h_process, velocity, length, efficiency, rows, passes


def _bundle_state(curve, settings, air_out):
    """Coefficients, air flow and areas of a bundle whose air leaves at `air_out`."""
    from ht import Ft_aircooler

    air_in, h_process, velocity, _, _, rows, passes = settings
    heat, qs, t_hot = curve
    d_out = _TUBE["tube_diameter"]
    wall = d_out * math.log(d_out / (d_out - 2 * _TUBE["tube_thickness"])) / (2 * _K_WALL)
    h, ratio, drop = _air_side(rows, passes, velocity, 0.5 * (air_in + air_out))
    u = 1 / (1 / h + wall + 1 / h_process)
    mass = heat / (_AIR_CP * (air_out - air_in))
    face = mass / (_STANDARD_DENSITY * velocity)
    ua, _, _ = _zone_ua(qs, t_hot, [air_in + (air_out - air_in) * k / _ZONES for k in range(_ZONES + 1)])
    f = float(Ft_aircooler(Thi=t_hot[-1], Tho=t_hot[0], Tci=air_in, Tco=air_out, Ntp=passes, rows=rows)) \
        if math.isfinite(ua) else 0.0
    f = min(f, 1.0)
    needed = ua / f / u if f > 0.05 else math.inf  # bare area from the heat transfer equation
    return {"h": h, "drop": drop, "u": u, "mass": mass, "face": face, "f": f, "mtd": heat / ua,
            "needed": needed, "area": ratio * face}


def _excess(s):  # from +1 (much area) to −1 (no driving force)
    return 1.0 if s["needed"] == 0 else -1.0 if math.isinf(s["needed"]) else \
        (s["area"] - s["needed"]) / (s["area"] + s["needed"])


def _rate_air_cooler(unit, curve, request):
    from scipy.optimize import brentq

    settings = _air_settings(request)
    air_in = settings[0]
    heat, _, t_hot = curve
    if not heat > 0:
        raise DiagramError("air_cooler_duty", unit=unit)
    if min(t_hot) <= air_in:
        raise DiagramError("air_cooler_air", unit=unit, outlet=round(min(t_hot), 1), air=round(air_in, 1))

    def excess(air_out: float) -> float:
        return _excess(_bundle_state(curve, settings, air_out))

    low, high = air_in + 1e-3, t_hot[-1] - 1e-6
    air_out = float(brentq(excess, low, high, xtol=1e-7)) if excess(low) > 0 > excess(high) else math.nan
    if not math.isfinite(air_out) or abs(excess(air_out)) > 1e-4:
        raise DiagramError("air_cooler_no_solution", unit=unit)
    s = _bundle_state(curve, settings, air_out)
    return _bundle_result(unit, heat, s, air_out, s["face"] / settings[3], settings)


def _rate_bundle(unit, curve, most, width, request):
    """What a bundle of `width` removes: `curve(heat)` gives the process side, `most` is the heat down to the air temperature."""
    from scipy.optimize import brentq

    settings = _air_settings(request)
    air_in, _, velocity, length, *_ = settings
    capacity = width * length * _STANDARD_DENSITY * velocity * _AIR_CP

    def state(heat: float):
        return _bundle_state(curve(heat), settings, air_in + heat / capacity)

    def excess(heat: float) -> float:
        process = curve(heat)
        if process[2][0] <= air_in or air_in + heat / capacity >= process[2][-1]:
            return -1.0
        return _excess(_bundle_state(process, settings, air_in + heat / capacity))

    low, high = most * 1e-6, most * (1 - 1e-9)
    if not excess(low) > 0 > excess(high):
        raise DiagramError("air_cooler_no_solution", unit=unit)
    heat = float(brentq(excess, low, high, xtol=most * 1e-10, rtol=1e-12))
    s = state(heat)
    if abs(_excess(s)) > 1e-4:
        raise DiagramError("air_cooler_no_solution", unit=unit)
    return _bundle_result(unit, heat, s, air_in + heat / capacity, width, settings)


def _bundle_result(unit, heat, s, air_out, width, settings):
    air_in, _, _, length, efficiency, rows, _ = settings
    d_out = _TUBE["tube_diameter"]
    tubes = rows * math.ceil(width / _TUBE["pitch_normal"] - 1e-9)
    volume = s["mass"] * _R * air_in / (_ATM * _AIR_MW)
    issues = []
    if s["f"] < 0.8:
        issues.append(_issue(Severity.WARNING, "air_cooler_correction", unit=unit, factor=round(s["f"], 2)))
    values = {
        "duty": _q(heat, "W"), "area": _q(s["area"], "m2"), "face_area": _q(s["face"], "m2"),
        "required_area": _q(s["needed"], "m2"), "available_area": _q(tubes * math.pi * d_out * length, "m2"),
        "width": _q(width, "m"), "tubes": _q(tubes, "1"),
        "u_overall": _q(s["u"], "W/m2/K"), "air_coefficient": _q(s["h"], "W/m2/K"),
        "mean_temperature_difference": _q(s["mtd"], "K"), "f_correction": _q(s["f"], "1"),
        "air_outlet_temperature": _q(air_out, "K"), "air_flow": _q(s["mass"], "kg/s"),
        "air_pressure_drop": _q(s["drop"], "Pa"), "fan_power": _q(s["drop"] * volume / efficiency, "W")}
    if not all(math.isfinite(q["value"]) for q in values.values()):
        raise DiagramError("air_cooler_no_solution", unit=unit)
    return {"ok": True, "issues": issues, "values": values}


@lru_cache(maxsize=None)
def _gas(name: str) -> Any:
    from thermo import HeatCapacityGas

    return HeatCapacityGas(CASRN=_CAS[name])


def _sensible(flows: dict[str, float], T: float) -> float:
    """Enthalpy of an ideal gas mixture above 298.15 K, J for the amounts in `flows` (mol)."""
    return sum(n * _gas(c).T_dependent_property_integral(_T0, T) for c, n in flows.items() if n > 0)


def lower_heating_value(fuel: str) -> float:
    """J/mol at 298.15 K, water as a gas, from the enthalpies of formation."""
    from chemicals import Hfg

    c, h = _FUELS[fuel]
    return Hfg(_CAS[fuel]) - c * Hfg(_CAS["CO2"]) - h / 2 * Hfg(_CAS["H2O"])


def _fired_heater(unit: str, duty: float, inlet: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    from scipy.optimize import brentq

    fuel = request.get("fuel", "methane")
    if fuel not in _FUELS:
        raise DiagramError("invalid_option", target="fired_heater", option="fuel")
    if duty <= 0:
        raise DiagramError("fired_heater_duty", unit=unit)
    excess = _setting(request, "excess_air", 0.15, 5.0) if request.get("excess_air") != 0 else 0.0
    stack = _setting(request, "stack_temperature", 473.15, 1500.0, _T0)
    air_in = _setting(request, "air_temperature", _T0, 900.0, 223.15)
    loss = _setting(request, "heat_loss", 0.02, 0.5) if request.get("heat_loss") != 0 else 0.0
    if stack <= inlet["temperature"]["value"]:
        raise DiagramError("fired_heater_stack", unit=unit, stack=round(stack, 1),
                           inlet=round(inlet["temperature"]["value"], 1))
    c, h = _FUELS[fuel]
    oxygen = c + h / 4
    air = {"O2": oxygen * (1 + excess), "N2": oxygen * (1 + excess) * 79 / 21}
    flue = {"CO2": c, "H2O": h / 2, "O2": oxygen * excess, "N2": air["N2"]}
    lhv = lower_heating_value(fuel)
    supplied = lhv + _sensible(air, air_in)
    absorbed = supplied - _sensible(flue, stack) - loss * lhv
    if absorbed <= 0:
        raise DiagramError("fired_heater_no_heat", unit=unit)
    flame = float(brentq(lambda T: _sensible(flue, T) - supplied, _T0, 6000.0))
    n = duty / absorbed  # mol/s of fuel
    fuel_mass = n * (c * _MW["C"] + h * _MW["H"])
    air_mass = n * sum(v * _MW[k] for k, v in air.items())
    # Water dew point of the flue gas at 1 atm (Buck, 1981); acid gases are not considered.
    water = _ATM * flue["H2O"] / sum(flue.values())
    x = math.log(water / 611.21)
    dew = 273.15 + 257.14 * x / (18.678 - x) if x > 0 else 273.15
    issues = []
    if stack < dew + 20:
        issues.append(_issue(Severity.WARNING, "fired_heater_dew", unit=unit, dew=round(dew, 1)))
    dry = sum(flue.values()) - flue["H2O"]
    return {"ok": True, "issues": issues, "values": {
        "duty": _q(duty, "W"), "fuel_energy": _q(n * lhv, "W"), "efficiency": _q(absorbed / lhv, "1"),
        "fuel_flow": _q(fuel_mass, "kg/s"), "air_flow": _q(air_mass, "kg/s"),
        "flue_flow": _q(fuel_mass + air_mass, "kg/s"), "co2_flow": _q(n * c * _MW["CO2"], "kg/s"),
        "flame_temperature": _q(flame, "K"), "dew_temperature": _q(dew, "K"),
        "stack_loss": _q(n * (_sensible(flue, stack) - _sensible(air, air_in)), "W"),
        "casing_loss": _q(n * loss * lhv, "W"), "flue_oxygen": _q(flue["O2"] / dry, "1")}}


def heat_equipment(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Result with `ok`, `type`, `values` and `issues`; never raises for bad input."""
    kind, name = request.get("type"), request.get("unit")
    failed = {"ok": False, "type": kind, "values": {}}
    try:
        if kind not in ("air_cooler", "fired_heater"):
            raise DiagramError("invalid_option", target="heat_equipment", option="type")
        results = doc.get("results") or {}
        unit = next((u for u in doc.get("units", []) if u.get("id") == name and u.get("type") == "heater"), None)
        streams, ends = results.get("streams") or {}, {}
        for s in doc.get("streams", []):
            for end, key in (("to", "inlet"), ("from", "outlet")):
                if unit and (s.get(end) or {}).get("unit") == name:
                    ends[key] = streams.get(s["id"]) or {}
        duty = ((results.get("units") or {}).get(name) or {}).get("duty")
        if not results.get("converged") or not duty or not all((ends.get(k) or {}).get("mole_fractions") for k in ("inlet", "outlet")):
            raise DiagramError("heat_equipment_need_results", unit=name)
        if (doc.get("thermo") or {}).get("package") == "IAPWS97" and kind == "air_cooler":
            raise DiagramError("unsupported_thermo", package="IAPWS97", engine="reference")
        if kind == "air_cooler":
            if duty["value"] >= 0:
                raise DiagramError("air_cooler_duty", unit=name)
            curve = _process_curve(doc, ends["inlet"], ends["outlet"])
            result = _rate_air_cooler(name, curve, request)
        else:
            result = _fired_heater(name, duty["value"], ends["inlet"], request)
        return {"type": kind, **result}
    except DiagramError as exc:
        return {**failed, "issues": [_issue(Severity.ERROR, exc.code, **exc.params)]}
    except ValueError as exc:
        return {**failed, "issues": [_issue(Severity.ERROR, "unknown_component_data", detail=str(exc))]}
