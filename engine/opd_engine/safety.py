"""Relief valve and storage tank sizing for a stream of a solved flowsheet (T159E).

`safety(doc, request)` reads the components, thermo and stream results of the document (SI units):

    {"type": "relief", "stream", "case": "gas" | "liquid" | "fire", "set_pressure", "back_pressure",
     "overpressure"?, "rupture_disk"?, "mass_flow"?, "temperature"?, "wetted_area"?, "drainage"?, "environment_factor"?}

    {"type": "tank", "stream", "time", "fill_fraction"?, "height_ratio"?, "count"?,
     "corrosion_allowance"?, "design_stress"?, "test_stress"?}

Relief: orifice area of API 520 Part 1 for gas (critical or subcritical) and liquid as coded in
`fluids`, with the ideal-gas heat capacity ratio and the compressibility factor at relieving
conditions; the next larger orifice of API 526. Fire: heat input of API 521 to the wetted surface,
Q = C F A^0.82 with C = 43 200 (prompt fire fighting and drainage) or 70 900 W, and the heat that
evaporates the whole mixture at the relieving pressure.

Tank: volume from the residence time, and the bottom shell course of API 650 (one-foot method)
with its minimum thicknesses. The roof follows the vapour pressure limits of 40 CFR 60.112b.
"""

from __future__ import annotations

import math
from typing import Any

from .adapter import Issue, Severity, Target
from .adapters.reference import _Thermo
from .diagrams import DiagramError, _number
from .models import load

_ATM = 101325.0
_R = 8.314462618
_FIRE = {True: 43200.0, False: 70900.0}
_MIN_SHELL = ((15.0, 0.005), (36.0, 0.006), (60.0, 0.008), (math.inf, 0.010))  # diameter below, m


def _issue(severity: Severity, code: str, **params: Any) -> Issue:
    return Issue(severity, code, f"issues.{code}", Target("stream", params.get("stream")), params)


def _setting(request: dict[str, Any], name: str, default: float, high: float, low: float = 0.0) -> float:
    if request.get(name) is None:
        return default
    value = _number(request, name, low)
    if value > high:
        raise DiagramError("out_of_range", target=name, spec=name, min=low, max=high)
    return value


def _flash(th: _Thermo, zs: list[float], **spec: float) -> Any:
    try:
        return th.flash_raw(zs, **spec)
    except Exception as exc:  # noqa: BLE001 — no equilibrium, for example above the critical point
        raise DiagramError("diagram_no_equilibrium") from exc


def _relief(th: _Thermo, zs: list[float], stream: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    from fluids.compressible import is_critical_flow
    from fluids.safety_valve import API520_A_g, API520_A_l, API526_A, API526_letters

    name, case = request["stream"], request.get("case", "gas")
    if case not in ("gas", "liquid", "fire"):
        raise DiagramError("invalid_option", target="relief", option="case")
    set_pressure = _number(request, "set_pressure", _ATM)
    over = _setting(request, "overpressure", 0.21 if case == "fire" else 0.10, 0.5)
    back = _setting(request, "back_pressure", _ATM, math.inf)
    relieving = _ATM + (set_pressure - _ATM) * (1 + over)
    if back >= relieving:
        raise DiagramError("relief_back_pressure")
    disk = 0.9 if request.get("rupture_disk") else 1.0
    molar_mass = sum(z * m for z, m in zip(zs, th.constants.MWs)) / 1000
    extra = {}

    if case == "fire":
        area = _number(request, "wetted_area")
        factor = _setting(request, "environment_factor", 1.0, 1.0)
        bubble, dew = _flash(th, zs, P=relieving, VF=0.0), _flash(th, zs, P=relieving, VF=1.0)
        latent = (float(dew.gas.H()) - float(bubble.liquid0.H())) / molar_mass
        if not latent > 0:
            raise DiagramError("diagram_no_equilibrium")
        heat = _FIRE[request.get("drainage", True) is not False] * factor * area**0.82
        flow, T = heat / latent, float(dew.T)
        extra = {"heat_input": {"value": heat, "unit": "W"}, "latent_heat": {"value": latent, "unit": "J/kg"}}
    else:
        flow = _number(request if request.get("mass_flow") is not None else {"mass_flow": stream["mass_flow"]["value"]}, "mass_flow")
        T = _setting(request, "temperature", stream["temperature"]["value"], math.inf)
        fraction = _vapor_fraction(_flash(th, zs, T=T, P=relieving))
        if abs(fraction - (case == "gas")) > 1e-4:
            raise DiagramError("relief_phase", stream=name, vapor=round(fraction, 3))

    critical = None
    if case == "liquid":
        density = molar_mass / th.liquid_volume(zs, T, relieving)
        mu = th.props.ViscosityLiquidMixture.mixture_property(
            T, relieving, zs, [z * m / molar_mass / 1000 for z, m in zip(zs, th.constants.MWs)])
        viscosity = float(mu) if mu and math.isfinite(mu) and mu > 0 else None
        # API 520 10th ed.: no viscosity correction below 0.1 Pa·s.
        thick = viscosity if viscosity and viscosity >= 0.1 else None
        needed = API520_A_l(m=flow, rho=density, P1=relieving, P2=back, overpressure=over, Kc=disk, mu=thick,
                            Kw=1.0, Kv=None if thick else 1.0)
        extra["density"] = {"value": density, "unit": "kg/m3"}
    else:
        capacity = sum(z * c.T_dependent_property(T) for z, c in zip(zs, th.props.HeatCapacityGases) if z > 0)
        k = capacity / (capacity - _R)
        if th.package == "IAPWS97":
            Z = relieving * float(_flash(th, zs, **({"P": relieving, "VF": 1.0} if case == "fire" else {"T": T, "P": relieving})).gas.V()) / (_R * T)
        else:
            Z = float(th.flasher.gas.to(T=T, P=relieving, zs=zs).Z())
        needed = API520_A_g(m=flow, T=T, Z=Z, MW=1000 * molar_mass, k=k, P1=relieving, P2=back, Kc=disk)
        critical = bool(is_critical_flow(relieving, back, k))
        extra.update(heat_capacity_ratio={"value": k, "unit": "1"}, compressibility={"value": Z, "unit": "1"})
    if not math.isfinite(needed) or needed <= 0:
        raise DiagramError("diagram_no_equilibrium")

    count = math.ceil(needed / API526_A[-1])
    size = next(i for i, a in enumerate(API526_A) if a * count >= needed * (1 - 1e-12))
    chosen = API526_A[size] * count
    return {"ok": True, "issues": list(th.issues),
            "valve": {"letter": API526_letters[size], "count": count, "critical": critical},
            "values": {"area": {"value": needed, "unit": "m2"}, "orifice_area": {"value": chosen, "unit": "m2"},
                       "mass_flow": {"value": flow, "unit": "kg/s"},
                       "capacity": {"value": flow * chosen / needed, "unit": "kg/s"},
                       "relieving_pressure": {"value": relieving, "unit": "Pa"},
                       "temperature": {"value": T, "unit": "K"}, **extra}}


def _vapor_fraction(res: Any) -> float:
    return float(res.VF) if res.VF is not None else float(res.phase == "V")


def _roof(volume: float, pressure: float) -> str:
    """Fixed roof, floating roof or closed (pressure) storage, by 40 CFR 60.112b."""
    if pressure >= 76.6e3:
        return "pressure"
    limit = 5.2e3 if volume >= 151 else 27.6e3 if volume >= 75 else math.inf
    return "floating" if pressure >= limit else "fixed"


def _tank(th: _Thermo, zs: list[float], stream: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    name = request["stream"]
    if stream["vapor_fraction"]["value"] > 1e-4 or "volumetric_flow" not in stream:
        raise DiagramError("tank_liquid", stream=name)
    flow, density = stream["volumetric_flow"]["value"], stream["density"]["value"]
    time = _number(request, "time")
    fill = _setting(request, "fill_fraction", 0.9, 1.0)
    ratio = _setting(request, "height_ratio", 0.5, 5.0)
    count = request.get("count", 1)
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= 100:
        raise DiagramError("out_of_range", target="count", spec="count", min=1, max=100)
    corrosion = _setting(request, "corrosion_allowance", 0.0015, 0.02) if request.get("corrosion_allowance") != 0 else 0.0
    design = _setting(request, "design_stress", 160e6, 1e9)  # A 36M plate, API 650
    test = _setting(request, "test_stress", 171e6, 1e9)
    liquid = flow * time
    volume = liquid / fill / count
    diameter = (4 * volume / (math.pi * ratio)) ** (1 / 3)
    height = ratio * diameter
    # t(mm) = 4.9 D (H − 0.3) G / S(MPa); the test is with water.
    load = 4.9e-3 * diameter * max(height - 0.3, 0.0) * 1e6
    shell = max(load * density / 1000 / design + corrosion, load / test,
                next(t for limit, t in _MIN_SHELL if diameter < limit or limit == math.inf))
    vapor_pressure = float(_flash(th, zs, T=stream["temperature"]["value"], VF=0.0).P)
    issues = list(th.issues)
    if diameter > 61:
        issues.append(_issue(Severity.WARNING, "tank_diameter", stream=name))
    roof = _roof(volume, vapor_pressure)
    if roof == "pressure":
        issues.append(_issue(Severity.WARNING, "tank_vapor_pressure", stream=name))
    return {"ok": True, "issues": issues, "roof": roof, "values": {
        "volume": {"value": volume, "unit": "m3"}, "liquid_volume": {"value": liquid, "unit": "m3"},
        "diameter": {"value": diameter, "unit": "m"}, "height": {"value": height, "unit": "m"},
        "shell_thickness": {"value": shell, "unit": "m"}, "vapor_pressure": {"value": vapor_pressure, "unit": "Pa"},
        "stored_mass": {"value": liquid * density, "unit": "kg"}}}


def safety(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Result with `ok`, `type`, `values` and `issues`; never raises for bad input."""
    kind, name = request.get("type"), request.get("stream")
    failed = {"ok": False, "type": kind, "values": {}}
    try:
        if kind not in ("relief", "tank"):
            raise DiagramError("invalid_option", target="safety", option="type")
        results = doc.get("results") or {}
        stream = (results.get("streams") or {}).get(name)
        if not results.get("converged") or not stream or not stream.get("mole_fractions") or "mass_flow" not in stream:
            raise DiagramError("safety_need_results", stream=name)
        fs = load({"format": "opd-flowsheet", "version": "0.1", "name": doc.get("name") or "draft",
                   "components": doc.get("components", []), "thermo": doc.get("thermo", {"package": "PR"}),
                   "units": [], "streams": []})
        th = _Thermo(fs)
        zs = [max(stream["mole_fractions"].get(cid, 0.0), 0.0) for cid in th.ids]
        zs = [z / sum(zs) for z in zs]
        return {"type": kind, **(_relief if kind == "relief" else _tank)(th, zs, stream, request)}
    except DiagramError as exc:
        return {**failed, "issues": [_issue(Severity.ERROR, exc.code, **exc.params)]}
    except ValueError as exc:
        return {**failed, "issues": [_issue(Severity.ERROR, "unknown_component_data", detail=str(exc))]}
