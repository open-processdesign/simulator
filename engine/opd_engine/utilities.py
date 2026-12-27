"""Utilities for the heat duties and powers of a solved flowsheet (T153).

`utilities(doc, request)` reads the `results` of a simulated document; nothing is simulated.
Each heating or cooling duty gets the cheapest utility that is hot or cold enough at both ends
of a countercurrent exchanger; shaft power is electricity. Fired heat is used only where no steam
is hot enough: its fuel is cheap per joule, but a furnace is not (it is not in these costs). All request fields are optional (SI):

    {"approach": K, "operating_time": s per year, "motor_efficiency",
     "utilities": {id: {"price": USD/J, "co2": kg/J, "supply_temperature", "return_temperature"}},
     "assignments": {"<unit>/<result>": utility id}}

Default prices: utility costs of the West Virginia University design projects (ethylbenzene,
appendix 1), USD per GJ, of unstated year. They are for comparing cases, not for budgets.

Default CO2 factors: natural gas 56.1 kg/GJ (IPCC 2006 Guidelines, vol. 2, table 2.2),
electricity 473 g/kWh (world average 2024, Ember, Global Electricity Review 2025).

Assumptions of this module: boiler efficiency 85 % and fired-heater efficiency 90 % on the lower
heating value; refrigeration rejects its heat at 40 °C with 60 % of the Carnot efficiency (used
for its CO2 only); refrigerant at −20 °C; the power of cooling-water pumps and fans is neglected.

`traces` holds the calculation steps of each load, under its id, and of the yearly totals, under "total" (T1407, D916).
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Issue, Severity, Target
from .adapters.trace import q, step, table, trace
from .diagrams import DiagramError, _issue, _number

GJ, KWH = 1e9, 3.6e6
_GAS_PRICE, _GAS_CO2 = 6.00 / GJ, 56.1 / GJ
_BOILER, _FURNACE = 0.85, 0.90
_POWER_CO2 = 0.473 / KWH
_REJECT_T, _CARNOT = 313.15, 0.6
_WATER_P = 516e3
#: Sources of the default prices and CO2 factors, as named in `trace.refs` of the app. Cooling water has a factor of zero by assumption.
_PRICE_SOURCE = "wvu_utilities"
_CO2_SOURCE = {**dict.fromkeys(("lp_steam", "mp_steam", "hp_steam", "fired_heat"), "ipcc_2006"),
               **dict.fromkeys(("refrigerated_water", "refrigeration", "electricity"), "ember_2025")}
_NEGLIGIBLE = 1.0  # W; what is left of the duty of an adiabatic flash after convergence


def _cold_co2(T: float) -> float:
    """CO2 of the electricity that removes one joule at T."""
    return _POWER_CO2 * (_REJECT_T - T) / (T * _CARNOT)


def _steam(P: float, price: float) -> dict[str, Any]:
    from .adapters.steam import _saturation

    T = _saturation(P)[0]
    return {"kind": "heating", "supply_temperature": T, "return_temperature": T, "price": price / GJ,
            "co2": _GAS_CO2 / _BOILER, "medium": "steam"}


def default_utilities() -> dict[str, dict[str, Any]]:
    def cold(supply: float, back: float, price: float, co2: float, medium: str | None) -> dict[str, Any]:
        return {"kind": "cooling", "supply_temperature": supply, "return_temperature": back,
                "price": price / GJ, "co2": co2, "medium": medium}

    return {
        "lp_steam": _steam(618e3, 7.78),
        "mp_steam": _steam(1135e3, 8.22),
        "hp_steam": _steam(4237e3, 9.83),
        # Radiant heat from a flame: hot enough at both ends for any process stream here.
        "fired_heat": {"kind": "heating", "supply_temperature": 1500.0, "return_temperature": 1500.0,
                       "price": _GAS_PRICE / _FURNACE, "co2": _GAS_CO2 / _FURNACE, "medium": None},
        "cooling_water": cold(303.15, 313.15, 0.354, 0.0, "water"),
        "refrigerated_water": cold(283.15, 293.15, 4.43, _cold_co2(283.15), "water"),
        "refrigeration": cold(253.15, 253.15, 7.89, _cold_co2(253.15), None),
        "electricity": {"kind": "power", "price": 0.06 / KWH, "co2": _POWER_CO2, "medium": None},
    }


def _catalogue(request: dict[str, Any]) -> dict[str, dict[str, Any]]:
    out = default_utilities()
    changes = request.get("utilities") or {}
    if not isinstance(changes, dict):
        raise DiagramError("invalid_option", target="utilities", option="utilities")
    for uid, change in changes.items():
        if uid not in out or not isinstance(change, dict):
            raise DiagramError("unknown_utility", utility=uid)
        for name, value in change.items():
            temperature = name.endswith("_temperature")
            if name not in out[uid] or name in ("kind", "medium"):
                raise DiagramError("invalid_option", target=uid, option=name)
            if (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
                    or value < 0 or (temperature and value == 0)):
                raise DiagramError("out_of_range", target=uid, spec=name, min=0, max=None)
            out[uid][name] = float(value)
        u = out[uid]
        if u["kind"] != "power" and (u["supply_temperature"] - u["return_temperature"]) * (
                1 if u["kind"] == "heating" else -1) < 0:
            raise DiagramError("utility_temperatures", utility=uid)
    return out


def _fits(utility: dict[str, Any], low: float, high: float, approach: float) -> bool:
    supply, back = utility["supply_temperature"], utility["return_temperature"]
    tolerance = 1e-6
    if utility["kind"] == "heating":
        return supply >= high + approach - tolerance and back >= low + approach - tolerance
    return supply <= low - approach + tolerance and back <= high - approach + tolerance


def _loads(doc: dict[str, Any]) -> list[dict[str, Any]]:
    """Every duty with the temperature range of the process side, and every power."""
    results = doc["results"]
    streams, units = results.get("streams", {}), results.get("units", {})
    ends: dict[tuple[str, str], list[float]] = {}
    ports: dict[tuple[str, str], float] = {}
    for s in doc.get("streams", []):
        T = (streams.get(s["id"], {}).get("temperature") or {}).get("value")
        if T is None:
            continue
        for side, end in (("in", s["to"]), ("out", s["from"])):
            ends.setdefault((side, end["unit"]), []).append(T)
            ports[end["unit"], end["port"]] = T
    loads = []

    def add(unit: str, name: str, kind: str, amount: float, temperatures: list[float]) -> None:
        if amount > _NEGLIGIBLE:
            loads.append({"id": f"{unit}/{name}", "unit": unit, "result": name, "kind": kind, "duty": amount,
                          "low": min(temperatures, default=None), "high": max(temperatures, default=None)})

    for u in doc.get("units", []):
        uid, kind, res = u["id"], u["type"], units.get(u["id"], {})

        def value(name: str) -> float | None:
            return (res.get(name) or {}).get("value")

        # Exchangers use another process stream or their own ambient-air circuit.
        duty = value("duty")
        if duty and kind not in ("heat_exchanger", "air_cooler"):
            # Only a heater follows its stream from inlet to outlet; vessels work at the outlet temperature.
            span = ends.get(("out", uid), []) + (ends.get(("in", uid), []) if kind in ("heater", "fired_heater") else [])
            add(uid, "duty", "heating" if duty > 0 else "cooling", abs(duty), span)
        for name, port in (("condenser_duty", "distillate"), ("reboiler_duty", "bottoms")):
            duty = value(name)
            if duty:
                T = ports.get((uid, port), value("top_temperature" if name == "condenser_duty" else "bottom_temperature"))
                add(uid, name, "heating" if duty > 0 else "cooling", abs(duty), [] if T is None else [T])
        duty = value("intercooling_duty")
        if duty:
            T = ((u.get("specs") or {}).get("intercool_temperature") or {}).get("value")
            add(uid, "intercooling_duty", "cooling", duty, [] if T is None else [T])
        power = value("power")
        if power:
            produced = kind == "expander"
            add(uid, "power", "generation" if produced == (power > 0) else "power", abs(power), [])
        if kind == "air_cooler":
            add(uid, "fan_power", "power", value("fan_power") or 0.0, [])
    return loads


def _water_heat(utility: dict[str, Any]) -> float | None:
    """Heat per kilogram of steam (condensing) or water (between supply and return), J/kg, from IF97."""
    from .adapters.steam import _at_tp, _saturation
    from chemicals.iapws import Psat_IAPWS

    try:
        T, back = utility["supply_temperature"], utility["return_temperature"]
        if utility["medium"] == "steam":
            _, liquid, gas = _saturation(Psat_IAPWS(T))
            return gas.enthalpy_mass - liquid.enthalpy_mass
        if utility["medium"] == "water" and back > T:
            a, b = (_at_tp(t, _WATER_P).liquid0 for t in (T, back))
            return b.enthalpy_mass - a.enthalpy_mass if a and b else None
    except (ValueError, ZeroDivisionError):
        pass
    return None


def _q(value: float, unit: str) -> dict[str, Any]:
    return {"value": value, "unit": unit}


def _calculate(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    results = doc.get("results") or {}
    if not results.get("converged") or not results.get("units"):
        raise DiagramError("utilities_need_results")
    settings = {"approach": 10.0, "operating_time": 8000 * 3600.0, "motor_efficiency": 0.95}
    settings = {k: _number(request, k) if request.get(k) is not None else v for k, v in settings.items()}
    if settings["motor_efficiency"] > 1:
        raise DiagramError("out_of_range", target="motor_efficiency", spec="motor_efficiency", min=0, max=1)
    time = settings["operating_time"]
    if time > 366 * 86400:
        raise DiagramError("out_of_range", target="operating_time", spec="operating_time", min=0, max=366 * 86400)
    catalogue = _catalogue(request)
    loads = _loads(doc)
    chosen = request.get("assignments") or {}
    by_id = {load["id"]: load for load in loads}
    if not isinstance(chosen, dict) or set(chosen) - set(by_id):
        raise DiagramError("unknown_utility_load", loads=sorted(set(chosen) - set(by_id)) if isinstance(chosen, dict) else [])

    issues: list[Issue] = []
    rows, totals, traces = [], {}, {}
    defaults = default_utilities()
    for load in loads:
        kind, amount = load["kind"], load["duty"]
        row = {"id": load["id"], "unit": load["unit"], "result": load["result"], "kind": kind,
               "duty": _q(amount, "W"), "utility": None}
        if load["low"] is not None:
            row |= {"low_temperature": _q(load["low"], "K"), "high_temperature": _q(load["high"], "K")}
        rows.append(row)
        target = Target("unit", load["unit"])

        def warn(code: str, **params: Any) -> None:
            issues.append(Issue(Severity.WARNING, code, f"issues.{code}", target, {"load": load["id"], **params}))

        given = chosen.get(load["id"])
        if kind in ("power", "generation"):
            if given not in (None, "electricity"):
                raise DiagramError("unknown_utility", utility=given)
            name = "electricity"
            used = amount / settings["motor_efficiency"] if kind == "power" else -amount * settings["motor_efficiency"]
            steps = [step("utility.motor" if kind == "power" else "utility.generator", {
                "power": q(amount, "W"), "motor_efficiency": q(settings["motor_efficiency"], "1"), "consumption": q(used, "W")})]
        else:
            options = {k: v for k, v in catalogue.items() if v["kind"] == kind}
            if given is not None and given not in options:
                raise DiagramError("unknown_utility", utility=given)
            fitting = [] if load["low"] is None else [
                k for k, v in options.items() if _fits(v, load["low"], load["high"], settings["approach"])]
            if given is None and not fitting:
                warn("no_utility", low=load["low"], high=load["high"])
                continue
            name = given or min(fitting, key=lambda k: (k == "fired_heat", options[k]["price"]))
            if given is not None and given not in fitting:
                warn("utility_temperature_cross", utility=given)
            used = amount
            listed = [name] if given is not None else sorted(fitting, key=lambda k: (k == "fired_heat", options[k]["price"]))
            steps = [step("utility.chosen" if given is not None else "utility.cheapest", {
                **({} if load["low"] is None else {"low_temperature": q(load["low"], "K"), "high_temperature": q(load["high"], "K")}),
                "approach": q(settings["approach"], "K"), "duty": q(amount, "W"),
            }, table([("supply_temperature", "K"), ("return_temperature", "K"), ("price", "USD/J")],
                     [(k, [options[k]["supply_temperature"], options[k]["return_temperature"], options[k]["price"]]) for k in listed]))]
        utility = catalogue[name]
        heat = _water_heat(utility) if utility["medium"] else None
        cost, co2 = used * time * utility["price"], used * time * utility["co2"]
        row |= {"utility": name, "consumption": _q(used, "W"), "annual_cost": _q(cost, "USD"), "annual_co2": _q(co2, "kg")}
        steps += [
            step("utility.annual_cost", {"consumption": q(used, "W"), "operating_time": q(time, "s"), "price": q(utility["price"], "USD/J"),
                                         "annual_cost": q(cost, "USD")}),
            step("utility.annual_co2", {"consumption": q(used, "W"), "operating_time": q(time, "s"), "co2_factor": q(utility["co2"], "kg/J"),
                                        "annual_co2": q(co2, "kg")}),
        ]
        if heat:
            row["mass_flow"] = _q(used / heat, "kg/s")
            steps.append(step("utility.mass_flow", {"consumption": q(used, "W"), "heat_per_mass": q(heat, "J/kg"), "mass_flow": q(used / heat, "kg/s")}))
        # A source is named only for a number that comes from it: a price or factor of the user has none.
        sources = [ref for ref, own in ((_PRICE_SOURCE, utility["price"] == defaults[name]["price"]),
                                        (_CO2_SOURCE.get(name), utility["co2"] == defaults[name]["co2"]), ("iapws_if97", heat)) if ref and own]
        traces[load["id"]] = trace(steps, sources)
        total = totals.setdefault(name, {})
        for key in ("consumption", "mass_flow", "annual_cost", "annual_co2"):
            if key in row:
                total[key] = _q(total.get(key, {"value": 0.0})["value"] + row[key]["value"], row[key]["unit"])
    if totals:
        columns = [("consumption", "W"), ("annual_cost", "USD"), ("annual_co2", "kg")]
        traces["total"] = trace([step("utility.sum", {
            k: q(math.fsum(t[k]["value"] for t in totals.values()), unit) for k, unit in columns[1:]
        }, table(columns, [(name, [t[k]["value"] for k, _ in columns]) for name, t in totals.items()]))], [])
    units = {"supply_temperature": "K", "return_temperature": "K", "price": "USD/J", "co2": "kg/J"}
    return {
        "ok": True, "loads": rows, "utilities": totals, "traces": traces,
        "totals": {k: _q(math.fsum(t[k]["value"] for t in totals.values()), unit)
                   for k, unit in (("annual_cost", "USD"), ("annual_co2", "kg"))},
        "complete": all(row["utility"] for row in rows),
        "settings": {k: _q(v, {"approach": "K", "operating_time": "s", "motor_efficiency": "1"}[k])
                     for k, v in settings.items()},
        "catalogue": {uid: {"kind": u["kind"], **{k: _q(u[k], unit) for k, unit in units.items() if k in u}}
                      for uid, u in catalogue.items()},
        "issues": issues,
    }


def utilities(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Loads, totals per utility, annual cost and CO2; never raises for bad input."""
    try:
        return _calculate(doc, request)
    except DiagramError as exc:
        return {"ok": False, "loads": [], "utilities": {}, "totals": {}, "traces": {}, "complete": False,
                "issues": [_issue(Severity.ERROR, exc.code, **exc.params)]}
