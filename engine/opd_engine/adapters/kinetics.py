"""Kinetic reactors: CSTR and PFR with power-law, reversible and Langmuir–Hinshelwood rate laws
(T17, T148).

Rate of reaction k (mol·m⁻³·s⁻¹), Arrhenius form with power-law orders:

    r_k = k0_k · exp(−Ea_k / (R·T)) · Π_i C_i^(n_ik),   C_i = z_i / V_m   (mol/m³)

Optional parts of a rate law (T148):

    basis "partial_pressure":  p_i = z_i P (Pa) takes the place of C_i everywhere in the law
    reverse:      − k0' · exp(−Ea'/(R·T)) · Π_i C_i^(n'_i)
    equilibrium:  the forward rate times (1 − Q/K), Q = Π_i (y_i P/P°)^ν_i, P° = 1 bar, with K(T)
                  from formation data or from ln K = a + b/T + c·ln T (gas phase only)
    adsorption:   divided by (1 + Σ_j K0_j · exp(−ΔH_j/(R·T)) · Π_i C_i^(n_ij))^m
    per "catalyst_mass":  the rate is per kg of catalyst (mol·kg⁻¹·s⁻¹)

The forms follow Fogler, ch. 3 (reversible) and ch. 10 (Langmuir–Hinshelwood, packed bed).

V_m is the molar volume of the reacting phase (gas or liquid) from the property package.
Component balances (Fogler, *Elements of Chemical Reaction Engineering*, 5th ed., ch. 1–2):

    CSTR:  0 = F_i,in − F_i,out + V · Σ_k ν_ik r_k(out)        (solved with scipy `root`)
    PFR:   dF_i/dV = Σ_k ν_ik r_k                               (integrated with `solve_ivp`)

Energy: isothermal (outlet temperature given) or a given duty (0 = adiabatic), on the same
formation-enthalpy basis as the conversion reactor; in a PFR the duty is spread evenly over
the volume.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Callable

from .equilibrium import P_REF, correlation_ln_k, ln_k

R_GAS = 8.314462618  # J/(mol·K)


class KineticsError(Exception):
    def __init__(self, code: str, **params: Any) -> None:
        super().__init__(code)
        self.code = code
        self.params = params


@dataclass
class RateLaw:
    stoichiometry: list[float]  # ν_i per component (document order)
    k0: float  # pre-exponential factor, SI (mol/m³/s per (mol/m³)^Σn)
    Ea: float  # activation energy, J/mol
    orders: list[float]  # n_i per component
    pressure_basis: bool = False  # orders apply to partial pressures (Pa), not concentrations
    per_mass: bool = False  # rate per kg of catalyst
    reverse: tuple[float, float, list[float]] | None = None  # k0', Ea', orders'
    ln_k: Callable[[float], float] | None = None  # ln K(T) for the factor (1 − Q/K)
    adsorption: list[tuple[float, float, list[float]]] = field(default_factory=list)  # K0, ΔH, orders
    exponent: float = 1.0  # m of the adsorption term


def _equilibrium_constant(th: Any, nu: list[float], option: dict[str, Any]) -> Callable[[float], float]:
    correlation = option.get("ln_k")
    if correlation:
        return lambda T: correlation_ln_k(correlation, T)
    return lambda T: ln_k(th, nu, T)


def parse_rate_laws(reactions: list[dict[str, Any]], ids: list[str], th: Any = None) -> list[RateLaw]:
    index = {cid: k for k, cid in enumerate(ids)}

    def vector(values: dict[str, Any] | None) -> list[float]:
        out = [0.0] * len(ids)
        for c, v in (values or {}).items():
            out[index[c]] = float(v)
        return out

    laws = []
    for r in reactions:
        nu = vector(r["stoichiometry"])
        law = RateLaw(nu, float(r["k0"]), float(r.get("Ea", 0.0)), vector(r.get("orders")),
                      pressure_basis=r.get("basis") == "partial_pressure", per_mass=r.get("per") == "catalyst_mass")
        if r.get("reverse"):
            back = r["reverse"]
            law.reverse = (float(back["k0"]), float(back.get("Ea", 0.0)), vector(back.get("orders")))
        if r.get("equilibrium") is not None:
            law.ln_k = _equilibrium_constant(th, nu, r["equilibrium"])
        if r.get("adsorption"):
            law.exponent = float(r["adsorption"].get("exponent", 1.0))
            law.adsorption = [(float(t["K0"]), float(t.get("dH", 0.0)), vector(t.get("orders")))
                              for t in r["adsorption"]["terms"]]
        laws.append(law)
    return laws


def _term(k0: float, energy: float, T: float, values: list[float], orders: list[float]) -> float:
    """k0 · exp(−E/(R·T)) · Π_i values_i^orders_i"""
    r = k0 * math.exp(-energy / (R_GAS * T))
    for c, n in zip(values, orders):
        if n:
            r *= max(c, 0.0) ** n
    return r


def rates(laws: list[RateLaw], T: float, P: float, z: list[float], Vm: float, density: float = 1.0) -> list[float]:
    """Rates per m³ of reactor; `density` is the catalyst mass per m³ for laws per catalyst mass."""
    conc = [zi / Vm for zi in z]
    pressures = [zi * P for zi in z]
    out = []
    for law in laws:
        values = pressures if law.pressure_basis else conc
        r = _term(law.k0, law.Ea, T, values, law.orders)
        if law.ln_k is not None:
            # Forward · Q/K, with the reactants' powers combined (n_i − |ν_i| ≥ 0, checked before
            # the run) so that the term stays finite when a reactant runs out.
            to_activity = (1.0 if law.pressure_basis else P * Vm) / P_REF  # y_i P/P° per unit of value
            combined = [n + nu for n, nu in zip(law.orders, law.stoichiometry)]
            r -= _term(law.k0, law.Ea, T, values, combined) * to_activity ** sum(law.stoichiometry) * math.exp(-law.ln_k(T))
        if law.reverse is not None:
            r -= _term(law.reverse[0], law.reverse[1], T, values, law.reverse[2])
        if law.adsorption:
            r /= (1.0 + math.fsum(_term(K0, dH, T, values, orders) for K0, dH, orders in law.adsorption)) ** law.exponent
        out.append(r * density if law.per_mass else r)
    return out


@dataclass
class ReactorSolution:
    flows: list[float]  # outlet component flows, mol/s
    T: float
    extents: list[float]  # mol/s per reaction (V·r for a CSTR, ∫ r dV for a PFR)
    profile: dict[str, Any] | None = None


def molar_volume(th: Any, phase: str, T: float, P: float, z: list[float]) -> float:
    model = th.flasher.gas if phase == "gas" else th.flasher.liquid
    return model.to(T=T, P=P, zs=z).V()


def solve_cstr(th: Any, laws: list[RateLaw], flows_in: list[float], P: float, volume: float,
               phase: str, temperature_of: Callable[[list[float]], float], density: float = 1.0) -> ReactorSolution:
    """`temperature_of(flows)` gives the outlet T (fixed, or from the energy balance)."""
    from scipy.optimize import root

    nc, nr = len(flows_in), len(laws)
    scale = max(sum(flows_in), 1e-12)

    def flows_of(xi: list[float]) -> list[float]:
        return [flows_in[i] + sum(laws[k].stoichiometry[i] * xi[k] for k in range(nr)) for i in range(nc)]

    def state(flows: list[float]) -> tuple[float, list[float]]:
        flows = [max(f, 0.0) for f in flows]
        F = sum(flows)
        z = [f / F for f in flows]
        T = temperature_of(flows)
        Vm = molar_volume(th, phase, T, P, z)
        return T, rates(laws, T, P, z, Vm, density)

    # Unknowns: extents ξ_k = V·r_k(outlet), scaled by the feed flow.
    def residual(u: Any) -> list[float]:
        xi = [float(v) * scale for v in u]
        _, r = state(flows_of(xi))
        return [(xi[k] - volume * r[k]) / scale for k in range(nr)]

    sol = None
    for method in ("hybr", "lm"):
        sol = root(residual, [0.0] * nr, method=method)
        if max(abs(v) for v in residual(sol.x)) < 1e-10:
            break
    else:
        raise KineticsError("reactor_not_converged", detail=str(sol.message))
    xi = [float(v) * scale for v in sol.x]
    flows = flows_of(xi)
    if min(flows) < -1e-9 * scale:
        raise KineticsError("reactor_not_converged", detail="negative outlet flow")
    flows = [max(f, 0.0) for f in flows]
    T, _ = state(flows)
    return ReactorSolution(flows, T, xi)


def solve_pfr(th: Any, laws: list[RateLaw], flows_in: list[float], P: float, volume: float,
              phase: str, temperature_of: Callable[[list[float], float], float],
              density: float = 1.0, points: int = 21) -> ReactorSolution:
    """`temperature_of(flows, v)` gives T at reactor volume v (fixed, or from energy)."""
    from scipy.integrate import solve_ivp

    nc, nr = len(flows_in), len(laws)

    def rhs(v: float, y: Any) -> list[float]:
        flows = [max(float(f), 0.0) for f in y[:nc]]
        F = sum(flows)
        z = [f / F for f in flows]
        T = temperature_of(flows, v)
        Vm = molar_volume(th, phase, T, P, z)
        r = rates(laws, T, P, z, Vm, density)
        dF = [sum(laws[k].stoichiometry[i] * r[k] for k in range(nr)) for i in range(nc)]
        return dF + r  # extents integrate the rates

    grid = [volume * j / (points - 1) for j in range(points)]
    sol = solve_ivp(rhs, (0.0, volume), list(flows_in) + [0.0] * nr, method="LSODA",
                    t_eval=grid, rtol=1e-9, atol=1e-12 * max(sum(flows_in), 1.0))
    if not sol.success:
        raise KineticsError("reactor_not_converged", detail=str(sol.message))
    flows = [max(float(f), 0.0) for f in sol.y[:nc, -1]]
    extents = [float(e) for e in sol.y[nc:, -1]]
    temps, zs = [], []
    for j, v in enumerate(sol.t):
        fl = [max(float(f), 0.0) for f in sol.y[:nc, j]]
        temps.append(temperature_of(fl, float(v)))
        zs.append([f / sum(fl) for f in fl])
    profile = {"volume": [float(v) for v in sol.t], "temperature": temps, "z": zs}
    return ReactorSolution(flows, temps[-1], extents, profile)
