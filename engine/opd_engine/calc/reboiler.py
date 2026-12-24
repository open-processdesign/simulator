"""Rating of reboilers of given geometry (T425 to T427), all quantities in SI.

    {"service": "kettle" | "thermosiphon" | "forced", "stream": id | "fluid": {see phase_change.FLUID, and "conductivity_liquid"},
     "duty": required duty or None, "heating_temperature", "heating_coefficient", "fouling_heating", "fouling_process",
     "tubes", "outer_diameter", "inner_diameter", "length", "wall_conductivity",
     kettle: "pitch", "layout", "shell_diameter", "liquid_level", "feed_temperature", "boiling_method",
     thermosiphon, forced: "liquid_head", "feed_diameter", "feed_length", "return_diameter", "return_length", "roughness";
     forced: "circulation"}

The fluid is the boiling liquid at the pressure of the column (or of the kettle): the composition of
`stream` at its pressure, as in the film coefficient tool. The heating medium has one temperature and
one coefficient (condensing steam).

Kettle: tubes in a pool. The heat flux on the outer surface follows from q = U(q) (T_hot − T_sat), with
Mostinski (1963) or Cooper (1984) for the pool. Limits: the critical flux of a bundle of Palen and Small,
q = K_b (p/d) (λ/√N) [σ g (ρ_L − ρ_V) ρ_V²]^¼ with K_b 0.44 (square) or 0.41 (triangular pitch), of which
0.7 is allowed; vapour velocity at the liquid surface below 0.2 √((ρ_L − ρ_V)/ρ_V). `tubes` counts both
legs of U-tubes and `length` is one leg. Source: Towler and Sinnott, Chemical Engineering Design, 12.11.

Thermosiphon and forced circulation: boiling in vertical tubes, integrated upwards in `_STEPS` parts.
  enthalpy    m dh = q π d_i dz; vapour appears where the liquid reaches T_sat of the local pressure
              (Clausius and Clapeyron)
  heat        Gnielinski (liquid), Liu and Winterton (1991) (boiling), in series with wall, fouling and heating side
  pressure    ρ g with the void fraction of Rouhani and Axelsson, friction of Friedel (Darcy and Clamond for liquid),
              acceleration of separated flow
The feed line loses pressure as liquid and the return line as two-phase flow (Friedel); their lengths include
the equivalent length of fittings. The thermosiphon circulates at the rate at which the liquid head
balances these losses; of several rates the highest, which is the stable one. With forced circulation the rate
is given and the pump supplies the difference.

Constant physical properties of the saturated liquid and vapour. No published example of a circulation rate
with complete data was available to compare with; the tests check the balances and the exact limits.
"""

from __future__ import annotations

import math
from typing import Any

from .core import Problem, answer, choice, known, note, number, optional, q, warning
from .phase_change import FLUID, saturated

_G = 9.80665
_STEPS = 40
_COMMON = ("duty", "heating_temperature", "heating_coefficient", "fouling_heating", "fouling_process", "tubes", "outer_diameter",
           "inner_diameter", "length", "wall_conductivity")
_FIELDS = {
    "kettle": ("pitch", "layout", "shell_diameter", "liquid_level", "feed_temperature", "boiling_method"),
    "thermosiphon": ("liquid_head", "feed_diameter", "feed_length", "return_diameter", "return_length", "roughness"),
}
_FIELDS["forced"] = (*_FIELDS["thermosiphon"], "circulation")
_BUNDLE = {"square": 0.44, "triangular": 0.41}


def pool_coefficient(f: dict[str, float], method: str, flux: float) -> float:
    import ht

    if method == "cooper":
        return ht.Cooper(P=f["pressure"], Pc=f["critical_pressure"], MW=f["molar_mass"] * 1000, q=flux)
    return ht.Montinsky(P=f["pressure"], Pc=f["critical_pressure"], q=flux)


def bundle_limit(f: dict[str, float], layout: str, pitch: float, diameter: float, tubes: float) -> float:
    """Critical heat flux of a bundle in a pool."""
    return (_BUNDLE[layout] * pitch / diameter * f["latent_heat"] / math.sqrt(tubes)
            * (f["surface_tension"] * _G * (f["density_liquid"] - f["density_vapor"]) * f["density_vapor"] ** 2) ** 0.25)


def surface_velocity_limit(f: dict[str, float]) -> float:
    return 0.2 * math.sqrt((f["density_liquid"] - f["density_vapor"]) / f["density_vapor"])


def _kettle(f: dict[str, float], g: dict[str, Any]) -> tuple[dict[str, Any], list]:
    from scipy.optimize import brentq

    layout, method = g["layout"], g["boiling_method"]
    if g["pitch"] <= g["outer_diameter"]:
        raise Problem("out_of_range", spec="pitch", min=g["outer_diameter"], max=None)
    if g["liquid_level"] >= g["shell_diameter"]:
        raise Problem("out_of_range", spec="liquid_level", min=0, max=g["shell_diameter"])
    d_o, d_i = g["outer_diameter"], g["inner_diameter"]
    rest = (g["fouling_process"] + d_o * math.log(d_o / d_i) / (2 * g["wall_conductivity"])
            + d_o / d_i * (g["fouling_heating"] + 1 / g["heating_coefficient"]))
    dT = g["heating_temperature"] - f["saturation_temperature"]
    flux = brentq(lambda x: x * (rest + 1 / pool_coefficient(f, method, x)) - dT, dT * 1e-6, dT / rest, xtol=1e-6, rtol=1e-12)
    h = pool_coefficient(f, method, flux)
    area = g["tubes"] * math.pi * d_o * g["length"]
    duty = flux * area
    limit = bundle_limit(f, layout, g["pitch"], d_o, g["tubes"])
    sensible = 0.0
    if g["feed_temperature"] is not None:
        sensible = f["specific_heat_liquid"] * (f["saturation_temperature"] - g["feed_temperature"])
        if sensible < 0:
            raise Problem("out_of_range", spec="feed_temperature", min=0, max=f["saturation_temperature"])
    vapour = (g["duty"] or duty) / (f["latent_heat"] + sensible)
    width = 2 * math.sqrt(g["liquid_level"] * (g["shell_diameter"] - g["liquid_level"]))
    velocity = vapour / f["density_vapor"] / (width * g["length"])
    issues = []
    if flux > 0.7 * limit:
        issues.append(warning("near_critical_heat_flux", share=round(100 * flux / limit)))
    if velocity > surface_velocity_limit(f):
        issues.append(warning("kettle_entrainment", velocity=round(velocity, 2), limit=round(surface_velocity_limit(f), 2)))
    if g["shell_diameter"] - g["liquid_level"] < 0.25:
        issues.append(note("kettle_freeboard", freeboard=round(g["shell_diameter"] - g["liquid_level"], 2)))
    return {
        "available_duty": q(duty, "W"), "area": q(area, "m2"), "u_overall": q(flux / dT, "W/m2/K"), "h_boiling": q(h, "W/m2/K"),
        "heat_flux": q(flux, "W/m2"), "critical_heat_flux": q(limit, "W/m2"), "allowed_heat_flux": q(0.7 * limit, "W/m2"),
        "vapor_mass_flow": q(vapour, "kg/s"), "surface_velocity": q(velocity, "m/s"),
        "surface_velocity_limit": q(surface_velocity_limit(f), "m/s")}, issues


def _line(m: float, x: float, f: dict[str, float], D: float, L: float, roughness: float) -> float:
    """Friction loss of a line at constant quality."""
    from fluids.friction import friction_factor
    from fluids.two_phase import Friedel

    if x > 0:
        return float(Friedel(m=m, x=min(x, 0.9999), rhol=f["density_liquid"], rhog=f["density_vapor"], mul=f["viscosity_liquid"], mug=f["viscosity_vapor"],
                             sigma=f["surface_tension"], D=D, roughness=roughness, L=L))
    G = m / (math.pi / 4 * D * D)
    return friction_factor(G * D / f["viscosity_liquid"], roughness / D) * L / D * G * G / (2 * f["density_liquid"])


def _void(x: float, f: dict[str, float], m: float, D: float) -> float:
    from fluids.two_phase_voidage import Rouhani_1

    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    return min(max(float(Rouhani_1(x=x, rhol=f["density_liquid"], rhog=f["density_vapor"], sigma=f["surface_tension"], m=m, D=D)), 0.0), 1.0)


def _momentum(x: float, void: float, G: float, f: dict[str, float]) -> float:
    if x <= 0 or void <= 0:
        return G * G / f["density_liquid"]
    if x >= 1 or void >= 1:
        return G * G / f["density_vapor"]
    return G * G * (x * x / (f["density_vapor"] * void) + (1 - x) ** 2 / (f["density_liquid"] * (1 - void)))


def climb(f: dict[str, float], g: dict[str, Any], circulation: float) -> dict[str, Any]:
    """One pass up the tubes at a total `circulation`, kg/s; pressures are above that of the column."""
    import ht
    from fluids.friction import friction_factor
    from scipy.optimize import brentq

    d_o, d_i, rough = g["outer_diameter"], g["inner_diameter"], g["roughness"]
    m, dz = circulation / g["tubes"], g["length"] / _STEPS
    G = m / (math.pi / 4 * d_i * d_i)
    cp, latent, rho = f["specific_heat_liquid"], f["latent_heat"], f["density_liquid"]
    rest = (g["fouling_process"] + d_i * math.log(d_o / d_i) / (2 * g["wall_conductivity"])
            + d_i / d_o * (g["fouling_heating"] + 1 / g["heating_coefficient"]))  # on the inner surface
    warming = f["saturation_temperature"] * (1 / f["density_vapor"] - 1 / rho) / latent  # dT_sat/dP
    re, pr = G * d_i / f["viscosity_liquid"], cp * f["viscosity_liquid"] / f["conductivity_liquid"]
    if re > 3000:
        fd = friction_factor(re, rough / d_i)
        nu = fd / 8 * (re - 1000) * pr / (1 + 12.7 * math.sqrt(fd / 8) * (pr ** (2 / 3) - 1))
    else:
        nu = 4.36
    h_liquid = nu * f["conductivity_liquid"] / d_i
    feed_loss = _line(circulation, 0.0, f, g["feed_diameter"], g["feed_length"], rough)
    P = rho * _G * g["liquid_head"] - feed_loss
    h, static, friction, boiling_from = 0.0, 0.0, 0.0, None  # h: enthalpy above the saturated liquid of the column
    momentum = first = _momentum(0.0, 0.0, G, f)
    rows = []
    for k in range(_STEPS):
        T_sat = f["saturation_temperature"] + warming * P
        x = (h - cp * warming * P) / latent
        T = T_sat if x > 0 else f["saturation_temperature"] + h / cp
        dT = g["heating_temperature"] - T
        if dT <= 0:
            coefficient, flux = h_liquid, 0.0
        elif x <= 0:
            coefficient = h_liquid
            flux = dT / (rest + 1 / h_liquid)
        else:
            def film(te: float) -> float:
                return ht.Liu_Winterton(m=m, x=min(x, 0.99), D=d_i, rhol=rho, rhog=f["density_vapor"], mul=f["viscosity_liquid"],
                                        kl=f["conductivity_liquid"], Cpl=cp, MW=f["molar_mass"] * 1000, P=f["pressure"], Pc=f["critical_pressure"], Te=te)

            te = brentq(lambda t: film(t) * t * rest + t - dT, 1e-6 * dT, dT, xtol=1e-7)
            coefficient = film(te)
            flux = coefficient * te
            if boiling_from is None:
                boiling_from = k * dz
        rows.append((k * dz + dz / 2, max(x, 0.0), T, P + f["pressure"], coefficient, flux))
        h += flux * math.pi * d_i * dz / m
        x_mean, x_end = ((h - flux * math.pi * d_i * dz / m / 2 - cp * warming * P) / latent, (h - cp * warming * P) / latent)
        void = _void(x_mean, f, m, d_i)
        weight = (void * f["density_vapor"] + (1 - void) * rho) * _G * dz
        rub = _line(m, max(x_mean, 0.0), f, d_i, dz, rough)
        after = _momentum(max(x_end, 0.0), _void(x_end, f, m, d_i), G, f)
        P -= weight + rub + after - momentum
        static, friction, momentum = static + weight, friction + rub, after
        if x_mean > 0.95:
            break
    x_out = max((h - cp * warming * max(P, 0.0)) / latent, 0.0)
    return_loss = _line(circulation, x_out, f, g["return_diameter"], g["return_length"], rough)
    return {"excess": P - return_loss, "duty": h * circulation, "quality": x_out, "feed_loss": feed_loss, "return_loss": return_loss, "static": static,
            "friction": friction, "acceleration": momentum - first, "boiling_from": boiling_from, "rows": rows, "mass_flux": G,
            "dry": len(rows) < _STEPS}


def balance(f: dict[str, float], g: dict[str, Any]) -> dict[str, Any]:
    """The pass at the highest rate at which the liquid head carries the losses."""
    from scipy.optimize import brentq

    area = g["tubes"] * math.pi / 4 * g["inner_diameter"] ** 2
    # friction of the liquid alone in the tubes at 0.01 bounds the rate from above
    high = area * math.sqrt(2 * f["density_liquid"] ** 2 * _G * g["liquid_head"] / (0.01 * g["length"] / g["inner_diameter"]))
    rate, before = high, None
    while rate > high * 1e-3:
        run = climb(f, g, rate)
        if run["excess"] > 0 and not run["dry"]:
            if before is None:
                raise Problem("no_circulation")
            root = brentq(lambda m: climb(f, g, m)["excess"], rate, before, xtol=1e-8 * high, rtol=1e-9)
            return {**climb(f, g, root), "circulation": root}
        before, rate = rate, rate * 0.85
    raise Problem("no_circulation")


def _vertical(f: dict[str, float], g: dict[str, Any], forced: bool) -> tuple[dict[str, Any], list, dict[str, Any]]:
    run = {**climb(f, g, g["circulation"]), "circulation": g["circulation"]} if forced else balance(f, g)
    if run["dry"]:
        raise Problem("tubes_run_dry")
    area = g["tubes"] * math.pi * g["outer_diameter"] * g["length"]
    x, m, rows = run["quality"], run["circulation"], run["rows"]
    issues = []
    if run["boiling_from"] is None:
        issues.append(note("reboiler_no_boiling"))
    if x > 0.3:
        issues.append(warning("reboiler_quality_high", quality=round(100 * x)))
    values = {
        "available_duty": q(run["duty"], "W"), "area": q(area, "m2"),
        "u_overall": q(run["duty"] / area / (g["heating_temperature"] - f["saturation_temperature"]), "W/m2/K"),
        "heat_flux": q(run["duty"] / area, "W/m2"), "circulation": q(m, "kg/s"), "vapor_mass_flow": q(m * x, "kg/s"), "outlet_quality": q(x, "1"),
        "mass_flux": q(run["mass_flux"], "kg/m2/s"), "sensible_length": q(run["boiling_from"] if run["boiling_from"] is not None else g["length"], "m"),
        "liquid_head_pressure": q(f["density_liquid"] * _G * g["liquid_head"], "Pa"), "feed_line_drop": q(run["feed_loss"], "Pa"),
        "static_drop": q(run["static"], "Pa"), "friction_drop": q(run["friction"], "Pa"), "acceleration_drop": q(run["acceleration"], "Pa"),
        "return_line_drop": q(run["return_loss"], "Pa")}
    if x > 0:
        values["circulation_ratio"] = q(1 / x, "1")
    if forced:
        values["pump_pressure"] = q(max(-run["excess"], 0.0), "Pa")
        if run["excess"] > 0:
            issues.append(note("reboiler_head_enough", spare=round(run["excess"] / 1000, 1)))
    columns = {name: {"unit": unit, "values": [r[k] for r in rows]} for k, (name, unit) in enumerate((
        ("height", "m"), ("quality", "1"), ("temperature", "K"), ("pressure", "Pa"), ("coefficient", "W/m2/K"), ("local_flux", "W/m2")))}
    return values, issues, columns


def _geometry(request: dict[str, Any], service: str) -> dict[str, Any]:
    g: dict[str, Any] = {"duty": optional(request, "duty"), "fouling_heating": number(request, "fouling_heating", 0.0, closed=True),
                         "fouling_process": number(request, "fouling_process", 0.0, closed=True), "tubes": number(request, "tubes", high=20000, whole=True)}
    for name in ("heating_temperature", "heating_coefficient", "outer_diameter", "inner_diameter", "length", "wall_conductivity"):
        g[name] = number(request, name)
    if g["inner_diameter"] >= g["outer_diameter"]:
        raise Problem("out_of_range", spec="inner_diameter", min=0, max=g["outer_diameter"])
    if service == "kettle":
        g.update({name: number(request, name) for name in ("pitch", "shell_diameter", "liquid_level")}, feed_temperature=optional(request, "feed_temperature"),
                 layout=choice(request, "layout", _BUNDLE, "square"), boiling_method=choice(request, "boiling_method", ("mostinski", "cooper"), "mostinski"))
        return g
    g.update({name: number(request, name) for name in _FIELDS[service] if name != "roughness"})
    g["roughness"] = number(request, "roughness", 4.6e-5, high=0.002, closed=True)
    return g


def reboiler(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    service = choice(request, "service", _FIELDS)
    known(request, ["service", "stream", "fluid", *_COMMON, *{n for names in _FIELDS.values() for n in names}])
    g = _geometry(request, service)
    if "fluid" in request:
        if not isinstance(request["fluid"], dict):
            raise Problem("invalid_option", option="fluid")
        known(request["fluid"], FLUID)
        f, glide = {name: number(request["fluid"], name) for name in FLUID}, 0.0
    else:
        f, glide = saturated(doc, request.get("stream"))
    if f["density_vapor"] >= f["density_liquid"] or f["pressure"] >= f["critical_pressure"]:
        raise Problem("no_saturation")
    if g["heating_temperature"] <= f["saturation_temperature"]:
        raise Problem("heating_too_cold", boiling=round(f["saturation_temperature"], 1))
    columns = None
    if service == "kettle":
        values, issues = _kettle(f, g)
    else:
        values, issues, columns = _vertical(f, g, service == "forced")
    if glide > 0.5:
        issues.append(warning("phase_change_mixture", range=round(glide, 1)))
    if g["duty"] is not None:
        share = values["available_duty"]["value"] / g["duty"]
        values["duty_share"] = q(share, "1")
        if share < 1:
            issues.append(warning("reboiler_too_small", share=round(100 * share)))
    return answer({"saturation_temperature": q(f["saturation_temperature"], "K"), **values}, issues, columns)
