"""Reference flowsheet adapter for the air cooler (T210), with SI quantities.

The process side uses the heater's TP or PH flash and enthalpy balance (Felder &
Rousseau, steady-flow energy balance). The duty spec and result are negative
for cooling. Air-side results use the Analysis model's bare outside tube area
basis, and fan shaft power belongs to the ambient-air side.
The available area uses the sized bundle's whole tube count. With an outlet
temperature or a duty the unit sizes a bundle. With `bundle_width` the bundle is
fixed (T424): its face area and the face velocity give the air flow, and the
outlet is where the area that the duty needs equals the area of the bundle, so
the unit shows what an existing cooler does with other air or another feed.
Air-side correlations, standard tube geometry, and limits are in heat_equipment.
"""

from math import isfinite

from .adapters.reference import _InputError, _WARNINGS, _ZERO_FLOW, _error, _solve_heater
from .diagrams import DiagramError
from .heat_equipment import _air_settings, _enthalpy_curve, _rate_air_cooler, _rate_bundle

AIR_SPECS = {
    "air_temperature": {"K"}, "process_coefficient": {"W/m2/K"}, "rows": {"1"},
    "passes": {"1"}, "face_velocity": {"m/s"}, "tube_length": {"m"}, "fan_efficiency": {"1"},
    "bundle_width": {"m"},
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
    width = u.specs.get("bundle_width")
    if width is not None and not (isfinite(width.value) and 0 < width.value <= 100):
        return [_error("out_of_range", "unit", u.id, target=u.id, spec="bundle_width", min=0, max=100)]
    try:
        _air_settings(_settings(u))
    except DiagramError as exc:
        return [_air_issue(u, exc)]
    return []


def _solve_air_cooler(u, inlets, outs, th, fs):
    feed = inlets["in"]
    if feed.F <= _ZERO_FLOW:
        raise _InputError(_error("air_cooler_duty", "unit", u.id, unit=u.id))
    if "bundle_width" in u.specs:
        return _solve_bundle(u, feed, th)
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


def _solve_bundle(u, feed, th):
    from .adapters.reference import _outlet_pressure, _q, _require_positive_pressure, _scaled

    P = _outlet_pressure(u, feed.P)
    _require_positive_pressure(u, P)
    settings = _settings(u)
    air = _air_settings(settings)[0]
    if feed.T <= air:
        raise _InputError(_error("air_cooler_air", "unit", u.id, target=u.id, unit=u.id, outlet=round(feed.T, 1), air=round(air, 1)))
    most = feed.F * (feed.H - th.flash(feed.zs, P=P, T=air).H)

    def curve(heat):
        out = _scaled(th.flash(feed.zs, P=P, H=feed.H - heat / feed.F), feed.F)
        return out, _enthalpy_curve(th, feed.zs, feed.F, (feed.P, feed.T, feed.H), (P, out.T, out.H))

    try:
        rating = _rate_bundle(u.id, lambda heat: curve(heat)[1], most, u.specs["bundle_width"].value, settings)
    except DiagramError as exc:
        raise _InputError(_air_issue(u, exc)) from exc
    duty = rating["values"]["duty"]["value"]
    out, _ = curve(duty)
    results = {"duty": _q(-duty, "W"), "temperature": _q(out.T, "K"), "pressure": _q(P, "Pa"), "vapor_fraction": _q(out.VF, "1")}
    return {"out": out}, {**rating["values"], **results, _WARNINGS: rating["issues"]}
