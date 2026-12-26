"""Steady, single-phase, pseudo-homogeneous packed bed (T224).

Request, in SI: length, diameter (bed inside), particle_diameter (spheres), voidage,
inlet_flows ({component: mol/s}, including products), temperature, pressure, phase
("gas", default, or "liquid"), mass_flow (kg/s), viscosity (Pa s), and molar_cp
(J/(mol K)). Gas uses the ideal gas law. Liquid additionally needs constant density
(kg/m³) and uses constant volumetric flow. Mixture viscosity and molar heat capacity
are constant. The entered mass flow must be consistent with the feed and reactions.

Optional: pressure_drop (default true), isothermal (default false), reactions (PFR
rate-law dictionaries with heat_of_reaction in J/mol of extent, required unless
isothermal), catalyst_density (kg catalyst per m³ of bed for per-mass laws),
effectiveness (0 to 1, default 1), or effective_diffusivity (m²/s). Equilibrium rate
laws require a user ln_k correlation. Optional coolant: {temperature, ua_per_length
(W/(m K)), heat_capacity_flow? (W/K)}. Without heat_capacity_flow the coolant stays
at its specified temperature. Otherwise it enters with the feed and flows co-currently.

Fogler, Elements of Chemical Reaction Engineering, 5th ed., packed-bed mole and
energy balances: dF_i/dx = A Σ nu_ij eta r_j, F Cp dT/dx = -A Σ dH_j eta r_j
- U a_w (T-Tc), with the opposite wall heat term in the coolant balance. Ergun
(1952), Chem. Eng. Prog. 48, 89–94: -dP/dx = 150 mu u (1-eps)^2/(dp² eps³)
+ 1.75 rho u²(1-eps)/(dp eps³), u = volumetric flow / empty bed area. Gas integrates
(P/P_in)^2 to locate zero pressure without a singular pressure derivative.

Fogler, internal diffusion in a spherical pellet: eta = 3(phi coth(phi)-1)/phi²,
phi = (dp/2) sqrt(k_pellet/D_eff). The analytical factor applies to one irreversible
first-order concentration law with one consumed species. k_pellet is its consumption
constant per solid volume, obtained by dividing the bed-based value by (1-eps).
No film resistance, radial gradients, axial dispersion, or phase changes are modeled.
The model requires rate laws that shut off consumption as reactants are depleted.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict
from typing import Any

from .adapter import Severity
from .adapters.kinetics import R_GAS, KineticsError, check_feed, parse_rate_laws, rates
from .adapters.reference import _check_kinetics
from .flow_correlations import ergun
from .diagrams import DiagramError, _issue, _number
from .models import Unit

_TARGET = "packed_bed"
_POINTS = 41


def _invalid(option: str) -> DiagramError:
    return DiagramError("invalid_option", target=_TARGET, option=option)


def _scalar(value: Any) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def _nonnegative(value: Any, spec: str, upper: float | None = None) -> float:
    if not _scalar(value) or value < 0 or (upper is not None and value > upper):
        raise DiagramError("out_of_range", target=_TARGET, spec=spec, min=0, max=upper)
    return float(value)


def _solve(request: dict[str, Any]) -> dict[str, Any]:
    from scipy.integrate import solve_ivp
    from scipy.optimize import brentq

    feed = request.get("inlet_flows")
    if not isinstance(feed, dict) or not feed or any(not isinstance(c, str) or not c for c in feed):
        raise _invalid("inlet_flows")
    ids = list(feed)
    flows = [_nonnegative(feed[c], "inlet_flows") for c in ids]
    inlet_total = math.fsum(flows)
    if inlet_total <= 0:
        raise _invalid("inlet_flows")
    length, diameter, particle, eps, T0, P0, mass, mu, cp = (
        _number(request, k) for k in ("length", "diameter", "particle_diameter", "voidage",
                                      "temperature", "pressure", "mass_flow", "viscosity", "molar_cp"))
    if eps >= 1:
        raise DiagramError("out_of_range", target=_TARGET, spec="voidage", min=0, max=1)
    phase = request.get("phase", "gas")
    if phase not in ("gas", "liquid"):
        raise _invalid("phase")
    gas = phase == "gas"
    liquid_volume_flow = None if gas else mass / _number(request, "density")
    loss, isothermal = request.get("pressure_drop", True), request.get("isothermal", False)
    if type(loss) is not bool or type(isothermal) is not bool:
        raise _invalid("pressure_drop or isothermal")
    coolant = request.get("coolant")
    Tc0, ua, coolant_cp = T0, 0.0, None
    if coolant is not None:
        if not isinstance(coolant, dict):
            raise _invalid("coolant")
        Tc0 = _number(coolant, "temperature")
        ua = _nonnegative(coolant.get("ua_per_length"), "ua_per_length")
        if "heat_capacity_flow" in coolant:
            coolant_cp = _number(coolant, "heat_capacity_flow")
        if ua and isothermal:
            raise _invalid("coolant with isothermal")

    reactions = request.get("reactions", [])
    if not isinstance(reactions, list):
        raise _invalid("reactions")
    heats = []
    for r in reactions:
        if (not isinstance(r, dict) or not isinstance(r.get("stoichiometry"), dict)
                or not all(_scalar(v) for v in r["stoichiometry"].values())
                or (r.get("orders") is not None and not isinstance(r["orders"], dict))):
            raise _invalid("reactions")
        eq = r.get("equilibrium")
        if eq is not None:
            corr = eq.get("ln_k") if isinstance(eq, dict) else None
            if not isinstance(corr, dict) or not corr or any(not _scalar(v) for v in corr.values()):
                raise _invalid("equilibrium ln_k")
        heat = 0.0 if isothermal else r.get("heat_of_reaction")
        if not _scalar(heat):
            raise _invalid("heat_of_reaction")
        heats.append(heat)
    if reactions:
        unit = Unit(id=_TARGET, type="pfr", options={"reactions": reactions, "phase": phase})
        problems = _check_kinetics(unit, ids)
        if problems:
            return {"ok": False, "issues": [asdict(issue) for issue in problems]}
    laws = parse_rate_laws(reactions, ids)
    check_feed(laws, ids, flows)
    catalyst = _number(request, "catalyst_density") if any(law.per_mass for law in laws) else 1.0
    factor = _nonnegative(request.get("effectiveness", 1.0), "effectiveness", 1.0)
    diffusivity, pellet_k = None, 0.0
    if "effective_diffusivity" in request:
        if len(laws) != 1 or "effectiveness" in request:
            raise _invalid("effective_diffusivity")
        law = laws[0]
        reactants = [i for i, nu in enumerate(law.stoichiometry) if nu < 0]
        if (len(reactants) != 1 or sum(law.orders) != 1 or law.orders[reactants[0]] != 1
                or law.pressure_basis or law.reverse is not None or law.ln_k is not None or law.adsorption):
            raise _invalid("effective_diffusivity requires first-order concentration kinetics")
        diffusivity = _number(request, "effective_diffusivity")
        pellet_k = -law.stoichiometry[reactants[0]] * law.k0 * (catalyst if law.per_mass else 1.0) / (1 - eps)

    area = math.pi * diameter**2 / 4
    viscous, inertial = ergun(particle, eps)
    friction = viscous * mu + inertial * mass / area  # Pa s/m²: -dP/dx = friction u
    nc = len(flows)

    def rhs(x: float, y: Any) -> list[float]:
        current = [max(0.0, float(f)) for f in y[:nc]]
        T, p_state, Tc = map(float, y[nc:])
        total = math.fsum(current)
        if T <= 0 or total <= 0:
            raise DiagramError("reactor_not_converged", target=_TARGET, detail="nonpositive temperature or molar flow")
        # LSODA can evaluate trial states beyond the terminal pressure event.
        p_ratio = max(p_state, 1e-14)**0.5 if gas else max(p_state, 1e-14)
        P = P0 * p_ratio
        # u_scaled = u * (P/P0) for a gas. rho*u is the constant mass flux.
        u_scaled = (total * R_GAS * T / P0 if gas else liquid_volume_flow) / area
        dp = -friction * u_scaled / P0 * (2 if gas else 1) if loss else 0.0
        Vm = R_GAS * T / P if gas else liquid_volume_flow / total
        eta = factor
        if diffusivity is not None:
            phi2 = (particle / 2)**2 * pellet_k * math.exp(-laws[0].Ea / (R_GAS * T)) / diffusivity
            if phi2 < 1e-6:
                eta = 1 - phi2 / 15  # small-phi expansion of the spherical solution
            else:
                phi = math.sqrt(phi2)
                eta = 3 * (phi / math.tanh(phi) - 1) / phi2
        extent = [area * eta * r for r in rates(laws, T, P, [f / total for f in current], Vm, catalyst)]
        dF = [sum(law.stoichiometry[i] * v for law, v in zip(laws, extent)) for i in range(nc)]
        wall = ua * (T - Tc)
        dT = 0.0 if isothermal else (-sum(h * v for h, v in zip(heats, extent)) - wall) / (total * cp)
        return dF + [dT, dp, wall / coolant_cp if coolant_cp is not None else 0.0]

    def zero_pressure(x: float, y: Any) -> float:
        return float(y[nc + 1])

    zero_pressure.terminal = True
    zero_pressure.direction = -1
    flow_tol = 1e-12 * inlet_total
    sol = solve_ivp(rhs, (0.0, length), flows + [T0, 1.0, Tc0], method="LSODA",
                    dense_output=True, events=zero_pressure if loss else None, max_step=length / (_POINTS - 1),
                    rtol=1e-9, atol=[flow_tol] * nc + [1e-9, 1e-12, 1e-9])
    if (loss and sol.status == 1) or sol.y[nc + 1, -1] <= 0:
        raise DiagramError("reactor_not_converged", target=_TARGET,
                           detail=f"Ergun pressure reaches zero at {float(sol.t[-1]):.6g} m")
    if not sol.success:
        raise DiagramError("reactor_not_converged", target=_TARGET, detail=str(sol.message))
    grid = [length * (j / (_POINTS - 1)) for j in range(_POINTS)]
    profile = sol.sol(grid)
    if min(profile[:nc].flat) < -100 * flow_tol or min(profile[nc]) <= 0:
        raise DiagramError("reactor_not_converged", target=_TARGET, detail="negative flow or nonpositive temperature")
    component_flows = {c: [max(float(f), 0.0) for f in profile[i]] for i, c in enumerate(ids)}
    pressure = [P0 * (float(p)**0.5 if gas else float(p)) for p in profile[nc + 1]]
    temperature = [float(T) for T in profile[nc]]
    hot_position = grid[max(range(_POINTS), key=temperature.__getitem__)]
    hot_temperature = max(temperature)
    if not isothermal:
        def slope(x: float) -> float:
            return rhs(x, sol.sol(x))[nc]

        slopes = [slope(x) for x in sol.t]
        for left, right, rising, falling in zip(sol.t, sol.t[1:], slopes, slopes[1:]):
            if rising > 0 >= falling:
                position = float(brentq(slope, left, right))
                peak = float(sol.sol(position)[nc])
                if peak > hot_temperature:
                    hot_position, hot_temperature = position, peak
    profiles = {"position": grid, "temperature": temperature, "pressure": pressure, "flows": component_flows}
    if coolant is not None:
        profiles["coolant_temperature"] = [float(T) for T in profile[nc + 2]]
    return {"ok": True, "profiles": profiles, "outlet_pressure": pressure[-1],
            "hot_spot": {"position": hot_position, "temperature": hot_temperature},
            "conversion": {c: 1 - component_flows[c][-1] / f for c, f in zip(ids, flows) if f > 0},
            "issues": []}


def packed_bed(request: dict[str, Any]) -> dict[str, Any]:
    """Return axial SI profiles, net inlet component conversions and the hot spot."""
    try:
        if not isinstance(request, dict):
            raise _invalid("request")
        json.dumps(request, allow_nan=False)
        result = _solve(request)
        json.dumps(result, allow_nan=False)
        return result
    except (DiagramError, KineticsError) as exc:
        code, params = exc.code, {"target": _TARGET, **exc.params}
    except (ArithmeticError, KeyError, TypeError, ValueError):
        code, params = "invalid_option", {"target": _TARGET, "option": "request or rate law"}
    return {"ok": False, "issues": [asdict(_issue(Severity.ERROR, code, **params))]}
