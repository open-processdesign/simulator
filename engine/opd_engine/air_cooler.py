"""Reference flowsheet adapter for the air cooler (T210), with SI quantities.

The process side uses the heater's TP or PH flash and enthalpy balance (Felder &
Rousseau, steady-flow energy balance). The duty spec and result are negative
for cooling. Air-side results use the Analysis model's bare outside tube area
basis, and fan shaft power belongs to the ambient-air side.
The available area uses the sized bundle's whole tube count. This sizes a
bundle for the requested process outlet, with no fixed-bundle off-design model.
Air-side correlations, standard tube geometry, and limits are in heat_equipment.
"""

from .adapters.reference import _InputError, _WARNINGS, _ZERO_FLOW, _error, _solve_heater
from .diagrams import DiagramError
from .heat_equipment import _air_settings, _enthalpy_curve, _rate_air_cooler

AIR_SPECS = {
    "air_temperature": {"K"}, "process_coefficient": {"W/m2/K"}, "rows": {"1"},
    "passes": {"1"}, "face_velocity": {"m/s"}, "tube_length": {"m"}, "fan_efficiency": {"1"},
}


def _settings(u):
    values = {name: u.specs[name].value for name in AIR_SPECS if name in u.specs}
    for name in ("rows", "passes"):
        count = values.get(name)
        if count is not None and count.is_integer():
            values[name] = int(count)
    return values


def _air_issue(u, exc):
    return _error(exc.code, "unit", u.id, **{**exc.params, "target": u.id})


def _check_air_specs(u):
    try:
        _air_settings(_settings(u))
    except DiagramError as exc:
        return [_air_issue(u, exc)]
    return []


def _solve_air_cooler(u, inlets, outs, th, fs):
    feed = inlets["in"]
    if feed.F <= _ZERO_FLOW:
        raise _InputError(_error("air_cooler_duty", "unit", u.id, unit=u.id))
    outlets, results = _solve_heater(u, inlets, outs, th, fs)
    out = outlets["out"]
    try:
        if results["duty"]["value"] >= 0:
            raise DiagramError("air_cooler_duty", unit=u.id)
        curve = _enthalpy_curve(th, feed.zs, feed.F, (feed.P, feed.T, feed.H), (out.P, out.T, out.H))
        rating = _rate_air_cooler(u.id, curve, _settings(u))
    except DiagramError as exc:
        raise _InputError(_air_issue(u, exc)) from exc
    return outlets, {**rating["values"], **results, _WARNINGS: rating["issues"]}
