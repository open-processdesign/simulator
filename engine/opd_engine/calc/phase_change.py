"""Film coefficients of condensing and boiling fluids (T421, T428, T429), all quantities in SI.

    {"service": "condensing_tube" | "condensing_wall" | "condensing_tubes" | "boiling_tube" | "boiling_pool" | "boiling_plate",
     "stream" | "fluid": {typed saturation properties, see FLUID}, ...the sizes of the service}

With `stream`, the fluid is the stream's composition at the stream's pressure: liquid at its bubble
point, vapour at its dew point, latent heat between the two.

=================  =============================================================================
condensing_tube    inside a tube, between `quality_in` and `quality_out`: Shah (1979), Cavallini, Smith
                   and Zecchin (1974), Boyko and Kruzhilin (1967), Akers, Deans and Crosser (1959)
condensing_wall    film on a vertical wall or tube of `length`: Nusselt up to a film Reynolds number of 30, the
                   wavy film of Kutateladze up to 1800 (Incropera et al., eq. 10.41 and 10.43)
condensing_tubes   film on `rows` horizontal tubes below each other: Nusselt with 0.729 and N^(−1/4) (eq. 10.46)
boiling_tube       flow boiling in a tube at `heat_flux`: Liu and Winterton (1991), Chen with the functions of
                   Bennett and Chen (1980)
boiling_pool       nucleate boiling on a surface at `heat_flux`: Cooper (1984), Stephan and Abdelsalam (1980),
                   Forster and Zuber (1955); critical heat flux of Zuber with 0.149 (Lienhard)
boiling_plate      flow boiling between chevron plates: Amalfi, Vakili-Farahani and Thome (2016), Han, Lee and
                   Kim (2003), Yan and Lin (1999)
=================  =============================================================================

The equations of flow and pool boiling and of condensation in tubes are those of `ht` (MIT), which cites
each paper. The first one in each list gives the result `h`; the others show how far methods differ, often
by 30 % or more. Liu and Winterton had a low error
(33 %) against 1669 measured points for R22 (Zhou, Fang and Li, 2013).

The mean over a tube is over the heat transferred, q uniform along the quality: 1/h = mean(1/h(x)).
Frictional pressure drop: Friedel's method in a tube (`fluids`); between plates the homogeneous model with
Martin's single-phase friction factor, an estimate that was not fitted to boiling. Acceleration: homogeneous model.

The correlations are for pure fluids. In a mixture with a boiling range the coefficient is lower.
"""

from __future__ import annotations

import math
from typing import Any, Callable

from .core import Problem, answer, choice, known, number, q, warning

_G = 9.80665
FLUID = ("saturation_temperature", "pressure", "critical_pressure", "molar_mass", "latent_heat", "density_liquid", "density_vapor",
         "viscosity_liquid", "viscosity_vapor", "conductivity_liquid", "specific_heat_liquid", "surface_tension")
_SIZES = {
    "condensing_tube": ("mass_flow", "diameter", "length", "quality_in", "quality_out"),
    "condensing_wall": ("length", "temperature_difference"),
    "condensing_tubes": ("diameter", "rows", "temperature_difference"),
    "boiling_tube": ("mass_flow", "diameter", "length", "quality_in", "quality_out", "heat_flux"),
    "boiling_pool": ("heat_flux",),
    "boiling_plate": ("mass_flow", "plate_width", "length", "gap", "corrugation_pitch", "chevron_angle", "quality_in", "quality_out", "heat_flux"),
}
_POINTS = 21


def saturated(doc: dict[str, Any], name: Any) -> tuple[dict[str, float], float]:
    """(FLUID properties, boiling range) of a solved stream's composition at its pressure."""
    from .solved import mole_fractions, thermo_of

    results = doc.get("results") or {}
    state = (results.get("streams") or {}).get(name) or {}
    if not results.get("converged") or not state.get("mole_fractions"):
        raise Problem("solve_first")
    th = thermo_of(doc)
    return saturation(th, mole_fractions(th, state), state["pressure"]["value"])


def saturation(th: Any, zs: list[float], P: float) -> tuple[dict[str, float], float]:
    try:
        bubble, dew = th.flash_raw(zs, P=P, VF=0.0), th.flash_raw(zs, P=P, VF=1.0)
        gas = dew.gas
    except Exception as exc:  # noqa: BLE001 — above the critical point, or no equilibrium
        raise Problem("no_saturation") from exc
    T, props = float(bubble.T), th.props
    mw = sum(z * m for z, m in zip(zs, th.constants.MWs))
    ws = [z * m / mw for z, m in zip(zs, th.constants.MWs)]
    found = {
        "saturation_temperature": T, "pressure": P, "critical_pressure": sum(z * p for z, p in zip(zs, th.constants.Pcs)),
        "molar_mass": mw / 1000, "latent_heat": float(dew.H() - bubble.H()) / mw * 1000,
        "density_liquid": mw / 1000 / th.liquid_volume(zs, T, P), "density_vapor": float(gas.rho_mass()),
        "viscosity_liquid": props.ViscosityLiquidMixture.mixture_property(T, P, zs, ws),
        "viscosity_vapor": props.ViscosityGasMixture.mixture_property(float(dew.T), P, zs, ws),
        "conductivity_liquid": props.ThermalConductivityLiquidMixture.mixture_property(T, P, zs, ws),
        "specific_heat_liquid": props.HeatCapacityLiquidMixture.mixture_property(T, P, zs, ws) / mw * 1000,
        "surface_tension": props.SurfaceTensionMixture.mixture_property(T, P, zs, ws),
    }
    if not all(isinstance(v, (int, float)) and math.isfinite(v) and v > 0 for v in found.values()):
        raise Problem("missing_transport_properties")
    return {k: float(v) for k, v in found.items()}, float(dew.T) - T


def _slope(f: dict[str, float]) -> float:
    """dP_sat/dT of Clausius and Clapeyron."""
    return f["latent_heat"] / (f["saturation_temperature"] * (1 / f["density_vapor"] - 1 / f["density_liquid"]))


def _at_flux(h: Callable[[float], float], flux: float) -> float:
    """h of a method that asks for the wall superheat, at a given heat flux: h(ΔT) ΔT = q."""
    from scipy.optimize import brentq

    low, high = 1e-4, 1.0
    while h(high) * high < flux and high < 1e4:
        high *= 2
    superheat = brentq(lambda t: h(t) * t - flux, low, high, xtol=1e-10, rtol=1e-12) if h(low) * low < flux else low
    return h(superheat)


def _phases(f: dict[str, float]) -> dict[str, float]:
    return {"rhol": f["density_liquid"], "rhog": f["density_vapor"], "mul": f["viscosity_liquid"], "kl": f["conductivity_liquid"]}


def _in_tube(f: dict[str, float], s: dict[str, float], boiling: bool) -> dict[str, Callable[[float], float]]:
    import ht

    m, D, base, cp = s["mass_flow"], s["diameter"], _phases(f), f["specific_heat_liquid"]
    if not boiling:
        return {
            "shah": lambda x: ht.Shah(m=m, x=x, D=D, rhol=base["rhol"], mul=base["mul"], kl=base["kl"], Cpl=cp, P=f["pressure"], Pc=f["critical_pressure"]),
            "cavallini": lambda x: ht.Cavallini_Smith_Zecchin(m=m, x=x, D=D, mug=f["viscosity_vapor"], Cpl=cp, **base),
            "boyko": lambda x: ht.Boyko_Kruzhilin(m=m, x=x, D=D, Cpl=cp, **base),
            "akers": lambda x: ht.Akers_Deans_Crosser(m=m, x=x, D=D, Cpl=cp, **base),
        }
    flux, slope = s["heat_flux"], _slope(f)
    return {
        "liu_winterton": lambda x: _at_flux(lambda t: ht.Liu_Winterton(m=m, x=x, D=D, Cpl=cp, MW=f["molar_mass"] * 1000, P=f["pressure"], Pc=f["critical_pressure"], Te=t, **base), flux),
        "chen": lambda x: _at_flux(lambda t: ht.Chen_Bennett(m=m, x=x, D=D, mug=f["viscosity_vapor"], Cpl=cp, Hvap=f["latent_heat"], sigma=f["surface_tension"], dPsat=slope * t, Te=t, **base), flux),
    }


def _pool(f: dict[str, float], flux: float) -> dict[str, float]:
    import ht

    base = _phases(f)
    common = {**base, "Cpl": f["specific_heat_liquid"], "Hvap": f["latent_heat"], "sigma": f["surface_tension"]}
    return {
        "cooper": ht.Cooper(P=f["pressure"], Pc=f["critical_pressure"], MW=f["molar_mass"] * 1000, q=flux),
        "stephan": ht.Stephan_Abdelsalam(Tsat=f["saturation_temperature"], q=flux, **common),
        "forster": _at_flux(lambda t: ht.Forster_Zuber(dPsat=_slope(f) * t, Te=t, **common), flux),
    }


def _plates(f: dict[str, float], s: dict[str, float]) -> tuple[dict[str, Callable[[float], float]], float, float]:
    """(methods, hydraulic diameter, flow area) of one channel."""
    import ht
    from fluids.geometry import PlateExchanger

    plate = PlateExchanger(amplitude=s["gap"] / 2, wavelength=s["corrugation_pitch"], chevron_angles=(s["chevron_angle"],) * 2)
    d_h, area = float(plate.D_hydraulic), s["gap"] * s["plate_width"]
    common = {**_phases(f), "m": s["mass_flow"], "Dh": d_h, "Hvap": f["latent_heat"], "q": s["heat_flux"], "A_channel_flow": area}
    return {
        "amalfi": lambda x: ht.h_boiling_Amalfi(x=x, mug=f["viscosity_vapor"], sigma=f["surface_tension"], chevron_angle=s["chevron_angle"], **common),
        "han_lee_kim": lambda x: ht.h_boiling_Han_Lee_Kim(x=x, Cpl=f["specific_heat_liquid"], wavelength=s["corrugation_pitch"], chevron_angle=s["chevron_angle"], **common),
        "yan_lin": lambda x: ht.h_boiling_Yan_Lin(x=x, Cpl=f["specific_heat_liquid"], **common),
    }, d_h, area


def film_wall(f: dict[str, float], length: float, dT: float) -> tuple[float, float]:
    """(mean coefficient, film Reynolds number at the lower end) on a vertical surface."""
    rho, mu, k = f["density_liquid"], f["viscosity_liquid"], f["conductivity_liquid"]
    latent = f["latent_heat"] + 0.68 * f["specific_heat_liquid"] * dT
    h = 0.943 * (_G * rho * (rho - f["density_vapor"]) * k**3 * latent / (mu * dT * length)) ** 0.25
    re = 4 * h * length * dT / (mu * latent)
    if re > 30:
        re = (3.70 * k * length * dT / (mu * latent * ((mu / rho) ** 2 / _G) ** (1 / 3)) + 4.8) ** 0.82
        h = re * mu * latent / (4 * length * dT)
    return h, re


def film_tubes(f: dict[str, float], diameter: float, rows: float, dT: float) -> float:
    """Mean coefficient of `rows` horizontal tubes in a vertical line."""
    rho = f["density_liquid"]
    latent = f["latent_heat"] + 0.68 * f["specific_heat_liquid"] * dT
    return 0.729 * (_G * rho * (rho - f["density_vapor"]) * f["conductivity_liquid"] ** 3 * latent / (rows * f["viscosity_liquid"] * dT * diameter)) ** 0.25


def _pressure_drop(f: dict[str, float], s: dict[str, float], xs: list[float], d_h: float, area: float, plates: bool) -> tuple[float, float]:
    """(friction, acceleration) over `length` with the quality linear along it; condensation gains pressure."""
    from fluids import friction_plate_Martin_1999
    from fluids.two_phase import Friedel

    m, step = s["mass_flow"], s["length"] / len(xs)
    G = m / area
    friction = 0.0
    for x in xs:
        if plates:
            volume = x / f["density_vapor"] + (1 - x) / f["density_liquid"]
            mu = 1 / (x / f["viscosity_vapor"] + (1 - x) / f["viscosity_liquid"])
            friction += friction_plate_Martin_1999(G * d_h / mu, s["chevron_angle"]) * step / d_h * G**2 * volume / 2
        else:
            friction += Friedel(m=m, x=x, rhol=f["density_liquid"], rhog=f["density_vapor"], mul=f["viscosity_liquid"], mug=f["viscosity_vapor"],
                                sigma=f["surface_tension"], D=d_h, roughness=0.0, L=step)
    return friction, G**2 * (s["quality_out"] - s["quality_in"]) * (1 / f["density_vapor"] - 1 / f["density_liquid"])


def _sizes(request: dict[str, Any], service: str) -> dict[str, float]:
    limits: dict[str, dict[str, Any]] = {"quality_in": {"high": 1.0, "closed": True}, "quality_out": {"high": 1.0, "closed": True},
                                         "rows": {"high": 200, "whole": True}, "chevron_angle": {"low": 20.0, "high": 70.0, "closed": True}}
    s = {name: number(request, name, **limits.get(name, {})) for name in _SIZES[service]}
    if "quality_in" in s and (s["quality_in"] == s["quality_out"] or (s["quality_in"] < s["quality_out"]) != service.startswith("boiling")):
        raise Problem("quality_direction")
    return s


def phase_change(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    known(request, ["service", "stream", "fluid", *{n for names in _SIZES.values() for n in names}])
    service = choice(request, "service", _SIZES)
    s = _sizes(request, service)
    if "fluid" in request:
        if not isinstance(request["fluid"], dict):
            raise Problem("invalid_option", option="fluid")
        known(request["fluid"], FLUID)
        f, glide = {name: number(request["fluid"], name) for name in FLUID}, 0.0
    else:
        f, glide = saturated(doc, request.get("stream"))
    if f["density_vapor"] >= f["density_liquid"] or f["pressure"] >= f["critical_pressure"]:
        raise Problem("no_saturation")
    issues = []
    if glide > 0.5:
        issues.append(warning("phase_change_mixture", range=round(glide, 1)))
    values = {name: q(f[name], unit) for name, unit in (("saturation_temperature", "K"), ("latent_heat", "J/kg"))}
    columns = None

    if service in ("condensing_wall", "condensing_tubes"):
        dT = s["temperature_difference"]
        if service == "condensing_wall":
            h, re = film_wall(f, s["length"], dT)
            values["film_reynolds"] = q(re, "1")
            if re > 1800:
                issues.append(warning("film_turbulent", re=round(re)))
            means = {"nusselt" if re <= 30 else "wavy": h}
        else:
            means = {"nusselt": film_tubes(f, s["diameter"], s["rows"], dT)}
        h = next(iter(means.values()))
        values.update(heat_flux=q(h * dT, "W/m2"), condensation_rate=q(h * dT / (f["latent_heat"] + 0.68 * f["specific_heat_liquid"] * dT), "kg/m2/s"))
        rows = [[name, v, v, v] for name, v in means.items()]
    elif service == "boiling_pool":
        import ht

        means = _pool(f, s["heat_flux"])
        h = means["cooper"]
        limit = ht.Zuber(sigma=f["surface_tension"], Hvap=f["latent_heat"], rhol=f["density_liquid"], rhog=f["density_vapor"], K=0.149)
        values.update(superheat=q(s["heat_flux"] / h, "K"), critical_heat_flux=q(limit, "W/m2"))
        if s["heat_flux"] > 0.7 * limit:
            issues.append(warning("near_critical_heat_flux", share=round(100 * s["heat_flux"] / limit)))
        rows = [[name, v, v, v] for name, v in means.items()]
    else:
        plates = service == "boiling_plate"
        if plates:
            methods, d_h, area = _plates(f, s)
        else:
            methods, d_h, area = _in_tube(f, s, service == "boiling_tube"), s["diameter"], math.pi * s["diameter"] ** 2 / 4
        a, b = s["quality_in"], s["quality_out"]
        xs = [a + (b - a) * (k + 0.5) / _POINTS for k in range(_POINTS)]
        curves = {name: [float(method(x)) for x in xs] for name, method in methods.items()}
        rows = [[name, _POINTS / sum(1 / v for v in hs), min(hs), max(hs)] for name, hs in curves.items()]
        h = rows[0][1]
        friction, acceleration = _pressure_drop(f, s, xs, d_h, area, plates)
        G = s["mass_flow"] / area
        values.update(mass_flux=q(G, "kg/m2/s"), liquid_reynolds=q(G * d_h / f["viscosity_liquid"], "1"),
                      friction_drop=q(friction, "Pa"), acceleration_drop=q(acceleration, "Pa"), pressure_drop=q(friction + acceleration, "Pa"))
        if "heat_flux" in s:
            values["superheat"] = q(s["heat_flux"] / h, "K")
            if max(a, b) > 0.8:
                issues.append(warning("dry_out_possible"))
            wetted = (2 * s["plate_width"] if plates else math.pi * s["diameter"]) * s["length"]
            taken, needed = s["heat_flux"] * wetted, s["mass_flow"] * (b - a) * f["latent_heat"]
            values["heat_flux_from_balance"] = q(needed / wetted, "W/m2")
            if abs(taken - needed) > 0.1 * needed:
                issues.append(warning("heat_flux_balance", share=round(100 * taken / needed)))
        if friction + acceleration > 0.1 * f["pressure"]:
            issues.append(warning("saturation_pressure_changes"))
        columns = {"quality": {"unit": "1", "values": xs}, **{name: {"unit": "W/m2/K", "values": hs} for name, hs in curves.items()}}
    spread = max(r[1] for r in rows) / min(r[1] for r in rows) - 1
    if spread > 1:
        issues.append(warning("methods_differ", factor=round(1 + spread, 1)))
    table = {"columns": [{"key": "method", "unit": "1"}, {"key": "mean", "unit": "W/m2/K"}, {"key": "lowest", "unit": "W/m2/K"}, {"key": "highest", "unit": "W/m2/K"}], "rows": rows}
    return answer({"h": q(h, "W/m2/K"), **values}, issues, columns, {"methods": table})
