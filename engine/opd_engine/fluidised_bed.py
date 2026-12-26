"""Isothermal bubbling fluidised bed for a dilute gas reactant (T225).

Request (SI): superficial_velocity (m/s), bed_height (expanded, m), bed_area (m²),
particle_diameter and bubble_diameter (m), particle_density and gas_density (kg/m³),
gas_viscosity (Pa s), minimum_voidage, rate_constant (m³ gas/(kg catalyst s)),
and gas_diffusivity (m²/s) or an override exchange_coefficient (1/s).

Kunii and Levenspiel, Fluidization Engineering, 2nd ed. (1991), bubbling-bed model:
u_b = u - u_mf + 0.711 sqrt(g d_b), bubble holdup = (u - u_mf)/u_b.
K_bc = 4.5 u_mf/d_b + 5.85 D^0.5 g^0.25/d_b^1.25 and
K_ce = 6.77 sqrt(eps_mf D u_b/d_b³) are based on bubble volume. Eliminate the
cloud inventory and treat these exchange steps in series: 1/K_be = 1/K_bc + 1/K_ce.
Bubble and emulsion gas are parallel plug flows with superficial velocities
u-u_mf and u_mf. Catalyst is confined to the emulsion, where r = k C per kg.
For infinite exchange, the combined gas obeys one ideal plug-flow balance.

Ergun (Chem. Eng. Prog. 48, 1952, pp. 89–94) at minimum voidage gives u_mf by
equating friction to the buoyant solids weight per volume. Pressure drop is
above the gas hydrostatic head and equals buoyant solids weight per area.
The isolated spherical particle drag balance uses fluids.drag.v_terminal
(Barati et al., Powder Technology 258, 2014, pp. 334–339, high-Re drag curve).
Terminal velocity is a ceiling. The model assumes bubbling within that ceiling
and omits slugging, entrainment, axial dispersion and heat effects.
Gravity is standard gravity (CGPM, 1901).
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict
from typing import Any

from .adapter import Severity
from .flow_correlations import ergun
from .diagrams import DiagramError, _issue, _number

_G = 9.80665


def _nonnegative(request: dict[str, Any], key: str) -> float:
    value = request.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise DiagramError("out_of_range", target="fluidised_bed", spec=key, min=0, max=None)
    return float(value)


def _calculate(request: dict[str, Any]) -> dict[str, Any]:
    from fluids.drag import v_terminal
    from scipy.linalg import expm

    u = _nonnegative(request, "superficial_velocity")
    k = _nonnegative(request, "rate_constant")
    height, area, dp, db, rho_s, rho_g, mu, eps = (
        _number(request, name) for name in ("bed_height", "bed_area", "particle_diameter",
                                            "bubble_diameter", "particle_density", "gas_density",
                                            "gas_viscosity", "minimum_voidage")
    )
    if eps >= 1:
        raise DiagramError("out_of_range", target="fluidised_bed", spec="minimum_voidage", min=0, max=1)
    if rho_s <= rho_g:
        raise DiagramError("out_of_range", target="fluidised_bed", spec="particle_density", min=rho_g, max=None)
    weight = (rho_s - rho_g) * _G
    # a u + b u² = (1 - eps) weight: the friction of the bed carries its solids
    viscous, inertial = ergun(dp, eps)
    a, b = viscous * mu / (1 - eps), inertial * rho_g / (1 - eps)
    umf = 2 * weight / (a + math.sqrt(a**2 + 4 * b * weight))
    ut = v_terminal(dp, rho_s, rho_g, mu, Method="Barati_high")
    result = {"minimum_fluidisation_velocity": umf, "terminal_velocity": ut}
    if not umf <= u < ut:
        issue = _issue(Severity.ERROR, "out_of_range", target="fluidised_bed", spec="superficial_velocity",
                       min=umf, max=ut)
        regime = "below_minimum_fluidisation" if u < umf else "at_or_above_terminal_velocity"
        return {"ok": False, "regime": regime, **result, "issues": [asdict(issue)]}

    bubble_flow = u - umf
    ub = bubble_flow + 0.711 * math.sqrt(_G * db)
    delta = bubble_flow / ub
    if "exchange_coefficient" in request:
        exchange = _nonnegative(request, "exchange_coefficient")
    else:
        diffusivity = _number(request, "gas_diffusivity")
        kbc = 4.5 * umf / db + 5.85 * math.sqrt(diffusivity) * _G**0.25 / db**1.25
        kce = 6.77 * math.sqrt(eps * diffusivity * ub / db**3)
        exchange = 1 / (1 / kbc + 1 / kce)

    solids = (1 - delta) * (1 - eps)
    sink = k * rho_s * solids
    if bubble_flow == 0 or k == 0:
        cb = 1.0 if bubble_flow > 0 else None
        ce = math.exp(-height * sink / umf)
    else:
        eb, ee = exchange / ub, exchange * delta / umf
        # Concentrations relative to the common inlet concentration.
        matrix = [[-height * eb, height * eb], [height * ee, -height * (ee + sink / umf)]]
        cb, ce = map(float, expm(matrix) @ [1.0, 1.0])
    outlet = (bubble_flow * (cb or 0.0) + umf * ce) / u
    return {"ok": True, "regime": "bubbling" if bubble_flow else "minimum_fluidisation", **result,
            "bubble_velocity": ub if bubble_flow else None, "bubble_fraction": delta,
            "exchange_coefficient": exchange, "catalyst_mass": solids * rho_s * area * height,
            "pressure_drop": weight * solids * height, "conversion": 1 - outlet if k else 0.0,
            "bubble_outlet_ratio": cb, "emulsion_outlet_ratio": ce, "issues": []}


def fluidised_bed(request: dict[str, Any]) -> dict[str, Any]:
    """Return hydrodynamics and first-order conversion for a bubbling bed."""
    try:
        if not isinstance(request, dict):
            raise DiagramError("invalid_option", target="fluidised_bed", option="request")
        result = _calculate(request)
        json.dumps(result, allow_nan=False)
        return result
    except DiagramError as exc:
        code, params = exc.code, exc.params
    except (ArithmeticError, ValueError, RuntimeError, ImportError):
        code, params = "calculation_failed", {"target": "fluidised_bed", "detail": "bed calculation failed"}
    return {"ok": False, "issues": [asdict(_issue(Severity.ERROR, code, **params))]}
