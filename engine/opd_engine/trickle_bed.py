"""Isothermal co-current downflow trickle bed for a dilute reactant (T226).

Request (SI): length (m), bed_area (m²), gas_flow and liquid_flow (constant m³/s),
gas_concentration and liquid_concentration (inlet mol/m³ of each phase),
temperature (K), henry_constant H for p = H C_l (Pa m³/mol), k_gl_a and k_ls_a
(liquid-concentration basis, per bed volume, s⁻¹), catalyst_density (kg catalyst
per m³ of bed), rate_constant (m³ liquid/(kg catalyst s)), effectiveness_factor
and wetting_efficiency (fractions). k_ls_a is the full-wetting value.

Film transfer with a first-order catalyst sink (Fogler, Elements of Chemical
Reaction Engineering, 5th ed., chapters on external and internal diffusion):
J_gl = k_gl_a (RT C_g/H - C_l), and J_ls = wetting k_ls_a (C_l - C_surface)
= wetting effectiveness rate_constant catalyst_density C_surface.
Eliminate C_surface by adding the liquid-solid and reaction resistances.
Q_g dC_g/dz = -A J_gl and Q_l dC_l/dz = A (J_gl - J_ls).
The matrix exponential solves both balances and independently integrates A J_ls.
Resistance shares describe the local series pathway on the liquid concentration
basis. Axial liquid transport permits J_gl and J_ls to differ. Coefficients,
properties and carrier flows are constant. Only the disappearing reactant is
tracked.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict
from typing import Any

from .adapter import Severity
from .adapters.kinetics import R_GAS
from .diagrams import DiagramError, _issue, _number


def _coefficient(request: dict[str, Any], key: str, high: float | None = None) -> float:
    value = request.get(key)
    if (isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value)
            or value < 0 or (high is not None and value > high)):
        raise DiagramError("out_of_range", target="trickle_bed", spec=key, min=0, max=high)
    return float(value)


def _calculate(request: dict[str, Any]) -> dict[str, Any]:
    import numpy as np
    from scipy.linalg import expm

    length, area, qg, ql, temperature, henry, density = (
        _number(request, key) for key in ("length", "bed_area", "gas_flow", "liquid_flow",
                                          "temperature", "henry_constant", "catalyst_density")
    )
    gas, liquid, gl, ls, k = (_coefficient(request, key) for key in
                              ("gas_concentration", "liquid_concentration", "k_gl_a", "k_ls_a", "rate_constant"))
    wetting = _coefficient(request, "wetting_efficiency", 1.0)
    effectiveness = _coefficient(request, "effectiveness_factor", 1.0)
    ls *= wetting
    kinetic = k * density * effectiveness * wetting
    sink = min(ls, kinetic) / (1 + min(ls, kinetic) / max(ls, kinetic)) if ls and kinetic else 0.0
    conductances = {"gas_liquid": gl, "liquid_solid": ls, "reaction": kinetic}
    minimum = min(conductances.values())
    if minimum > 0:
        weights = {key: minimum / value for key, value in conductances.items()}
        shares = {key: weight / sum(weights.values()) for key, weight in weights.items()}
    elif list(conductances.values()).count(0) == 1:
        shares = {key: float(value == 0) for key, value in conductances.items()}
    else:
        shares = dict.fromkeys(conductances)

    g_in, l_in = qg * gas, ql * liquid
    initial = g_in + l_in
    if initial <= 0:
        raise DiagramError("out_of_range", target="trickle_bed", spec="reactant_feed", min=0, max=None)
    forward, back = gl * (R_GAS * temperature / henry) / qg, gl / ql
    consumption = sink / ql
    matrix = np.array([[-forward, back, 0], [forward, -back - consumption, 0],
                       [0, consumption, 0]])
    steps = 20
    advance = expm(matrix * (area * length / steps))
    state = np.array([g_in, l_in, 0.0])
    profile = []
    for j in range(steps + 1):
        fg, fl, reacted = map(float, state)
        profile.append({"distance": length * j / steps, "gas_reactant_flow": fg, "liquid_reactant_flow": fl,
                        "gas_concentration": fg / qg, "liquid_concentration": fl / ql})
        if j < steps:
            state = advance @ state

    return {"ok": True, "profile": profile, "conversion": reacted / initial,
            "reaction_extent": reacted, "resistance_shares": shares,
            "component_balance_residual": initial - fg - fl - reacted, "issues": []}


def trickle_bed(request: dict[str, Any]) -> dict[str, Any]:
    """Return gas and liquid profiles and the disappearing-reactant balance."""
    try:
        if not isinstance(request, dict):
            raise DiagramError("invalid_option", target="trickle_bed", option="request")
        result = _calculate(request)
        json.dumps(result, allow_nan=False)
        return result
    except DiagramError as exc:
        code, params = exc.code, exc.params
    except (ArithmeticError, ValueError, RuntimeError, ImportError):
        code, params = "calculation_failed", {"target": "trickle_bed", "detail": "bed calculation failed"}
    return {"ok": False, "issues": [asdict(_issue(Severity.ERROR, code, **params))]}
