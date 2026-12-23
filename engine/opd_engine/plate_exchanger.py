"""Gasketed plate heat exchanger for a two-stream exchanger of a solved flowsheet (T209).

`plate_exchanger(doc, request)` reads the duty and the four streams of a solved `heat_exchanger`
unit and finds the number of chevron plates that transfers it (or rates a given number):

    {"unit", "plates"?, "chevron_angle"?, "plate_width"?, "plate_length"?, "corrugation_depth"?,
     "corrugation_pitch"?, "plate_thickness"?, "wall_conductivity"?, "port_diameter"?,
     "fouling_hot"?, "fouling_cold"?, "max_pressure_drop"?}

All values are SI; the chevron angle is in degrees from the main flow direction. Defaults are a
mid-sized stainless-steel plate: 45°, 0.5 m × 1.5 m port to port, 3 mm pressing depth, 10 mm
corrugation pitch, 0.6 mm thick, 16 W/(m·K), 0.1 m ports, no fouling, and at most 100 kPa
pressure drop on either side. Sizing takes the fewest plates that transfer the duty and keep
both pressure drops within that limit.

Model (single pass, counter-current, both sides single-phase):

- Geometry of `fluids.geometry.PlateExchanger`: channel gap b, enlargement factor φ (Martin's
  three-point approximation), hydraulic diameter 2b/φ, flow area b·W per channel. N plates give
  N − 1 channels, split as evenly as possible with the hot side taking the extra one, and an
  effective area (N − 2)·W·L·φ (Kakaç, Liu & Pramuanjaroenkij, Heat Exchangers: Selection,
  Rating, and Thermal Design, 3rd ed., CRC Press 2012, ch. 10).
- Friction factor of H. Martin, Chem. Eng. Process. 35 (1996) 301–310, in the 1999 form of
  `fluids.friction_plate_Martin_1999`; heat transfer by the same paper's Lévêque analogy,
  Nu = 0.122 Pr^1/3 (ξ Re² sin 2φ)^0.374 (`ht.Nu_plate_Martin`), wall viscosity correction 1.
- Channel pressure drop ξ (L/d_h) ρ u²/2, plus 1.4 velocity heads in the ports (Shah and Focke,
  in Kakaç et al., ch. 10).
- Properties at the mean temperature and pressure of each side, as for the shell-and-tube unit;
  the required UA is the zoned UA of the solved heat curves (D028).

Martin's correlations rest on Re from about 200 to 10 000; outside that range, and for channel
velocities outside 0.1–1 m/s (poor distribution or high pressure drop), a warning is given.
"""

from __future__ import annotations

import math
from types import SimpleNamespace
from typing import Any

from .adapter import Issue, Severity, Target
from .adapters.reference import _side_fluid, _Thermo, _zone_ua
from .diagrams import DiagramError
from .heat_equipment import _process_curve
from .models import load
from .safety import _setting

_MAX_PLATES = 1000
_PORT_HEADS = 1.4

_DEFAULTS = {  # name: (default, high, low)
    "chevron_angle": (45.0, 70.0, 20.0),
    "plate_width": (0.5, 5.0, 0.0),
    "plate_length": (1.5, 10.0, 0.0),
    "corrugation_depth": (0.003, 0.02, 0.0),
    "corrugation_pitch": (0.010, 0.1, 0.0),
    "plate_thickness": (0.0006, 0.005, 0.0),
    "wall_conductivity": (16.0, 500.0, 0.0),
    "port_diameter": (0.1, 1.0, 0.0),
    "fouling_hot": (0.0, 0.01, 0.0),
    "fouling_cold": (0.0, 0.01, 0.0),
    "max_pressure_drop": (1e5, 1e7, 0.0),
}


def _q(value: float, unit: str) -> dict[str, Any]:
    return {"value": float(value), "unit": unit}


def _issue(severity: Severity, code: str, unit: str | None, **params: Any) -> Issue:
    return Issue(severity, code, f"issues.{code}", Target("unit", unit), {"unit": unit, **params})


def channels(plates: int) -> tuple[int, int]:
    """Channels of the hot and the cold side for a pack of `plates` plates (single pass)."""
    total = plates - 1
    return (total + 1) // 2, total // 2


def side(fluid: Any, count: int, s: dict[str, float]) -> dict[str, float]:
    """Film coefficient, Reynolds number, velocities and pressure drops of one side."""
    from fluids import friction_plate_Martin_1999
    from ht import Nu_plate_Martin

    gap = s["corrugation_depth"]
    velocity = fluid.m / (fluid.rho * count * gap * s["plate_width"])
    reynolds = fluid.rho * velocity * s["d_h"] / fluid.mu
    friction = friction_plate_Martin_1999(reynolds, s["chevron_angle"])
    nusselt = Nu_plate_Martin(reynolds, fluid.pr, s["chevron_angle"])
    port = fluid.m / (fluid.rho * math.pi * s["port_diameter"] ** 2 / 4)
    channel_drop = friction * s["plate_length"] / s["d_h"] * fluid.rho * velocity ** 2 / 2
    port_drop = _PORT_HEADS * fluid.rho * port ** 2 / 2
    return {"h": nusselt * fluid.k / s["d_h"], "re": reynolds, "friction": friction, "velocity": velocity,
            "port_velocity": port, "channel_drop": channel_drop, "port_drop": port_drop,
            "pressure_drop": channel_drop + port_drop}


def _settings(request: dict[str, Any]) -> dict[str, float]:
    s = {name: 0.0 if name.startswith("fouling") and request.get(name) == 0 else _setting(request, name, *limits)
         for name, limits in _DEFAULTS.items()}
    from fluids.geometry import PlateExchanger

    plate = PlateExchanger(amplitude=s["corrugation_depth"] / 2, wavelength=s["corrugation_pitch"],
                           chevron_angles=(s["chevron_angle"], s["chevron_angle"]), width=s["plate_width"], length=s["plate_length"])
    s["enlargement"] = float(plate.plate_enlargement_factor)
    s["d_h"] = float(plate.D_hydraulic)
    return s


def _ends(doc: dict[str, Any], name: Any) -> tuple[dict[str, Any], float]:
    results = doc.get("results") or {}
    unit = next((u for u in doc.get("units", []) if u.get("id") == name and u.get("type") == "heat_exchanger"), None)
    states = results.get("streams") or {}
    ends: dict[str, Any] = {}
    for s in doc.get("streams", []):
        for end in ("to", "from"):
            point = s.get(end) or {}
            if unit and point.get("unit") == name:
                ends[point.get("port")] = states.get(s["id"]) or {}
    duty = ((results.get("units") or {}).get(name) or {}).get("duty")
    ports = ("hot_in", "hot_out", "cold_in", "cold_out")
    if (unit is None or not results.get("converged") or not duty
            or not all((ends.get(p) or {}).get("mole_fractions") for p in ports)):
        raise DiagramError("plate_exchanger_need_results", unit=name)
    return ends, abs(float(duty["value"]))


def _phase_change(state_in: dict[str, Any], state_out: dict[str, Any]) -> bool:
    fractions = [s.get("vapor_fraction", {}).get("value") for s in (state_in, state_out)]
    if any(v is None for v in fractions):
        return False
    return any(1e-6 < v < 1 - 1e-6 for v in fractions) or abs(fractions[0] - fractions[1]) > 1e-6


def plate_exchanger(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Result with `ok`, `values`, `sides` and `issues`; never raises for bad input."""
    name = request.get("unit") if isinstance(request, dict) else None
    failed = {"ok": False, "values": {}, "sides": {}}
    try:
        if not isinstance(request, dict):
            raise DiagramError("invalid_option", target="plate_exchanger", option="request")
        unknown = set(request) - set(_DEFAULTS) - {"unit", "plates"}
        if unknown:
            raise DiagramError("invalid_option", target="plate_exchanger", option=sorted(map(str, unknown))[0])
        ends, duty = _ends(doc, name)
        if (doc.get("thermo") or {}).get("package") == "IAPWS97":
            raise DiagramError("unsupported_thermo", package="IAPWS97", engine="reference")
        for kind in ("hot", "cold"):
            if _phase_change(ends[f"{kind}_in"], ends[f"{kind}_out"]):
                raise DiagramError(f"plate_exchanger_phase_change_{kind}", unit=name)
        s = _settings(request)
        given = request.get("plates")
        if given is not None and (isinstance(given, bool) or not isinstance(given, int) or not 3 <= given <= _MAX_PLATES):
            raise DiagramError("out_of_range", target="plates", spec="plates", min=3, max=_MAX_PLATES)

        # Required UA from the solved heat curves of both sides, q counted from the cold end.
        hot_q, qs, t_hot = _process_curve(doc, ends["hot_in"], ends["hot_out"])
        cold_q, _, t_cold = _process_curve(doc, ends["cold_out"], ends["cold_in"])
        ua_needed, approach, _ = _zone_ua(qs, t_hot, t_cold)
        if not math.isfinite(ua_needed):
            raise DiagramError("plate_exchanger_cross", unit=name)

        fs = load({"format": "opd-flowsheet", "version": "0.1", "name": "draft", "components": doc.get("components", []),
                   "thermo": doc.get("thermo", {"package": "PR"}), "units": [], "streams": []})
        th = _Thermo(fs)
        fluids = {}
        for kind in ("hot", "cold"):
            a, b = ends[f"{kind}_in"], ends[f"{kind}_out"]
            zs = [max(a["mole_fractions"].get(cid, 0.0), 0.0) for cid in th.ids]
            total = sum(zs)
            state = SimpleNamespace(zs=[z / total for z in zs], F=a["molar_flow"]["value"])
            T = 0.5 * (a["temperature"]["value"] + b["temperature"]["value"])
            P = 0.5 * (a["pressure"]["value"] + b["pressure"]["value"])
            try:
                fluids[kind], _ = _side_fluid(th, state, T, P)
            except (ValueError, TypeError) as exc:
                raise DiagramError("missing_transport_properties", target=name) from exc

        plate_area = s["plate_width"] * s["plate_length"] * s["enlargement"]
        wall = s["plate_thickness"] / s["wall_conductivity"]

        def rate(plates: int) -> dict[str, Any]:
            n_hot, n_cold = channels(plates)
            hot, cold = side(fluids["hot"], n_hot, s), side(fluids["cold"], n_cold, s)
            u = 1 / (1 / hot["h"] + s["fouling_hot"] + wall + s["fouling_cold"] + 1 / cold["h"])
            area = (plates - 2) * plate_area
            return {"plates": plates, "hot": hot, "cold": cold, "u": u, "area": area, "ua": u * area,
                    "channels": (n_hot, n_cold)}

        if given is None:
            # More plates lower the velocity and U, but U·A still grows with the area.
            limit = s["max_pressure_drop"]
            best = next((r for r in map(rate, range(3, _MAX_PLATES + 1)) if r["ua"] >= ua_needed
                         and max(r["hot"]["pressure_drop"], r["cold"]["pressure_drop"]) <= limit), None)
            if best is None:
                raise DiagramError("plate_exchanger_too_large", unit=name, plates=_MAX_PLATES)
        else:
            best = rate(given)

        issues = []
        for kind in ("hot", "cold"):
            r = best[kind]
            if not 200 <= r["re"] <= 10000:
                issues.append(_issue(Severity.WARNING, f"plate_exchanger_reynolds_{kind}", name, value=round(r["re"])))
            if not 0.1 <= r["velocity"] <= 1.0:
                issues.append(_issue(Severity.WARNING, f"plate_exchanger_velocity_{kind}", name,
                                     value=round(r["velocity"], 3)))
        if given is not None and best["ua"] < ua_needed:
            issues.append(_issue(Severity.WARNING, "plate_exchanger_undersized", name, plates=given))
        if given is not None and max(best["hot"]["pressure_drop"], best["cold"]["pressure_drop"]) > s["max_pressure_drop"]:
            issues.append(_issue(Severity.WARNING, "plate_exchanger_pressure_drop", name, plates=given))
        sides = {kind: {
            "channels": _q(best["channels"][k], "1"), "mass_flow": _q(fluids[kind].m, "kg/s"),
            "density": _q(fluids[kind].rho, "kg/m3"), "viscosity": _q(fluids[kind].mu, "Pa*s"),
            "prandtl": _q(fluids[kind].pr, "1"), "velocity": _q(best[kind]["velocity"], "m/s"),
            "reynolds": _q(best[kind]["re"], "1"), "friction_factor": _q(best[kind]["friction"], "1"),
            "coefficient": _q(best[kind]["h"], "W/m2/K"), "port_velocity": _q(best[kind]["port_velocity"], "m/s"),
            "channel_pressure_drop": _q(best[kind]["channel_drop"], "Pa"),
            "port_pressure_drop": _q(best[kind]["port_drop"], "Pa"),
            "pressure_drop": _q(best[kind]["pressure_drop"], "Pa"),
        } for k, kind in enumerate(("hot", "cold"))}
        values = {
            "duty": _q(duty, "W"), "plates": _q(best["plates"], "1"), "area": _q(best["area"], "m2"),
            "u_overall": _q(best["u"], "W/m2/K"), "ua_required": _q(ua_needed, "W/K"),
            "area_required": _q(ua_needed / best["u"], "m2"), "overdesign": _q(best["ua"] / ua_needed - 1, "1"),
            "mean_temperature_difference": _q(duty / ua_needed, "K"), "minimum_approach": _q(approach, "K"),
            "enlargement_factor": _q(s["enlargement"], "1"), "hydraulic_diameter": _q(s["d_h"], "m"),
            "plate_area": _q(plate_area, "m2"),
        }
        # Both heat curves come from the solved states; a large gap would point to a bad document.
        if abs(hot_q - cold_q) > 1e-3 * max(abs(hot_q), 1.0):
            issues.append(_issue(Severity.WARNING, "plate_exchanger_balance", name))
        return {"ok": True, "values": values, "sides": sides, "issues": issues}
    except DiagramError as exc:
        params = dict(exc.params)
        target = params.get("unit", name)
        return {**failed, "issues": [Issue(Severity.ERROR, exc.code, f"issues.{exc.code}", Target("unit", target), params)]}
    except ValueError as exc:
        return {**failed, "issues": [_issue(Severity.ERROR, "unknown_component_data", name, detail=str(exc))]}
