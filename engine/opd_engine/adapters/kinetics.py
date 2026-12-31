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

The forms follow Fogler, ch. 3 (reversible) and ch. 10 (catalysis and packed beds).

Published laws lump adsorption steps into the rate constant (D800). So Ea may be negative, and the forward rate and
the adsorption terms may have negative orders, for example p(H2O)/p(H2). Such a law has no value where that component
is absent: an adsorption term then stops the reaction, and a forward order asks for the component in the feed
(`check_feed`). The same holds for a reactant whose order is below |ν| in a law with an equilibrium factor.

Eley–Rideal (T222), with one adsorbed reactant A and one fluid reactant B:
    r = k0 exp(-Ea/RT) b_A b_B / (1 + K_A(T)b_A + Σ K_I(T)b_I)
    K_j(T) = K0_j exp(-dH_j/RT).
This is the single-site surface reaction proportional to adsorbed A coverage and
fluid B, with the numerator's adsorption pre-exponential folded into k0 and its
adsorption enthalpy folded into the apparent Ea. At fixed apparent k0 and Ea, zero
denominator adsorption gives a second-order power law. Competitive inhibitors are
single-site terms. This form is irreversible and uses no independent orders.

The reaction has eley_rideal: {adsorbed: A, fluid: B, K0, dH?, inhibitors?},
where inhibitors is a list of {component, K0, dH?}. Both energies are in J/mol,
Ea >= 0 and dH signed. K0 >= 0 takes reciprocal basis units (m3/mol or 1/Pa),
and k0 > 0 takes rate units divided by the square of the basis units. Optional
K0_unit on each adsorption entry and k0_unit on the reaction must match these
SI units exactly (see _ELEY_UNITS). Bare numbers are already in those units.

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

import numpy as np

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


_ELEY_UNITS = {
    ("concentration", "volume"): ("m3/(mol*s)", "m3/mol"),
    ("concentration", "catalyst_mass"): ("m6/(kg*mol*s)", "m3/mol"),
    ("partial_pressure", "volume"): ("mol/(m3*s*Pa^2)", "1/Pa"),
    ("partial_pressure", "catalyst_mass"): ("mol/(kg*s*Pa^2)", "1/Pa"),
}


def _eley_rideal_terms(r: dict[str, Any], ids: list[str]) -> tuple[dict, list[dict]]:
    def invalid(option: str) -> KineticsError:
        return KineticsError("invalid_option", option=option)

    def finite(value: Any) -> bool:
        return type(value) in (int, float) and math.isfinite(value)

    block = r["eley_rideal"]
    basis, per = r.get("basis", "concentration"), r.get("per", "volume")
    if basis not in ("concentration", "partial_pressure") or per not in ("volume", "catalyst_mass"):
        raise invalid("basis or per")
    k_unit, K_unit = _ELEY_UNITS[basis, per]
    if not isinstance(block, dict) or any(r.get(key) is not None for key in ("reverse", "equilibrium", "adsorption")):
        raise invalid("eley_rideal")
    a, b = block.get("adsorbed"), block.get("fluid")
    nu = r.get("stoichiometry")
    if (not isinstance(nu, dict) or any(c not in ids or not finite(v) for c, v in nu.items())
            or a not in ids or b not in ids or a == b or {c for c, v in nu.items() if v < 0} != {a, b}
            or not any(v > 0 for v in nu.values())):
        raise invalid("eley_rideal reactants")
    orders = {a: 1, b: 1}
    supplied = r.get("orders")
    if supplied is not None and (supplied != orders or any(not finite(v) for v in supplied.values())):
        raise invalid("orders")
    k0, Ea = r.get("k0"), r.get("Ea", 0)
    if not finite(k0) or k0 <= 0 or not finite(Ea) or Ea < 0 or r.get("k0_unit", k_unit) != k_unit:
        raise invalid("k0 or Ea")
    inhibitors = block.get("inhibitors", [])
    if not isinstance(inhibitors, list) or any(not isinstance(t, dict) for t in inhibitors):
        raise invalid("eley_rideal inhibitors")
    terms = []
    for component, term in [(a, block)] + [(t.get("component"), t) for t in inhibitors]:
        K0, dH = term.get("K0"), term.get("dH", 0)
        if (component not in ids or not finite(K0) or K0 < 0 or not finite(dH)
                or term.get("K0_unit", K_unit) != K_unit):
            raise invalid("eley_rideal adsorption term")
        terms.append({"K0": K0, "dH": dH, "orders": {component: 1}})
    return orders, terms


def parse_rate_laws(reactions: list[dict[str, Any]], ids: list[str], th: Any = None) -> list[RateLaw]:
    index = {cid: k for k, cid in enumerate(ids)}

    def vector(values: dict[str, Any] | None) -> list[float]:
        out = [0.0] * len(ids)
        for c, v in (values or {}).items():
            out[index[c]] = float(v)
        return out

    laws = []
    for r in reactions:
        if "eley_rideal" in r:
            orders, terms = _eley_rideal_terms(r, ids)
            r = {**r, "orders": orders, "adsorption": {"terms": terms}}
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


# Mole fraction at which a species whose concentration is not in the rate stops the reaction that uses it.
_EXHAUSTED = 1e-9


def _term(k0: float, energy: float, T: float, values: list[float], orders: list[float]) -> float:
    """k0 · exp(−E/(R·T)) · Π_i values_i^orders_i; for a negative order at least a trace of the component is assumed."""
    r = k0 * math.exp(-energy / (R_GAS * T))
    for c, n in zip(values, orders):
        if n > 0:
            r *= max(c, 0.0) ** n
        elif n < 0:
            r *= max(c, _EXHAUSTED * math.fsum(values)) ** n
    return r


def check_feed(laws: list[RateLaw], ids: list[str], flows: list[float]) -> None:
    """Refuse a law whose rate has no finite value in this feed, because a component with a negative power is absent."""
    for k, law in enumerate(laws, start=1):
        back = [n + nu for n, nu in zip(law.orders, law.stoichiometry)] if law.ln_k is not None else law.orders
        for cid, flow, n, m in zip(ids, flows, law.orders, back):
            if min(n, m) < 0 and flow <= 0:
                raise KineticsError("order_needs_component", component=cid, reaction=k)


def _adsorption_factor(law: RateLaw, T: float, values: list[float]) -> float:
    return (1.0 + math.fsum(_term(K0, dH, T, values, orders)
                             for K0, dH, orders in law.adsorption)) ** law.exponent


def eley_rideal(request: dict[str, Any]) -> dict[str, Any]:
    """Evaluate an Eley–Rideal reaction at temperature (K) and component basis_values (SI).

    Supply zero for absent components, including products. The returned rate is
    per reactor volume or catalyst mass according to the reaction's per setting.
    """
    from dataclasses import asdict

    from ..adapter import Issue, Severity, Target

    code, params = "invalid_option", {"option": "request"}
    try:
        T, values, reaction = request["temperature"], request["basis_values"], request["reaction"]
        if (type(T) not in (int, float) or not math.isfinite(T) or T <= 0 or not isinstance(values, dict)
                or any(not isinstance(c, str) or type(v) not in (int, float) or not math.isfinite(v) or v < 0
                       for c, v in values.items())
                or not isinstance(reaction, dict) or "eley_rideal" not in reaction):
            raise KineticsError("invalid_option", option="request")
        law, = parse_rate_laws([reaction], list(values))
        activities = list(values.values())
        rate = _term(law.k0, law.Ea, T, activities, law.orders) / _adsorption_factor(law, T, activities)
        if math.isfinite(rate):
            return {"ok": True, "rate": rate, "unit": "mol/(kg*s)" if law.per_mass else "mol/(m3*s)", "issues": []}
        params = {"option": "rate"}
    except KineticsError as exc:
        code, params = exc.code, exc.params
    except (ArithmeticError, KeyError, TypeError, ValueError):
        pass
    issue = Issue(Severity.ERROR, code, f"issues.{code}", Target("unit", None), {"target": "eley_rideal", **params})
    return {"ok": False, "issues": [asdict(issue)]}


def _stop_when_exhausted(law: RateLaw, r: float, z: list[float]) -> float:
    """A zero-order step runs at full speed until its reactant is gone, and then stops.

    The rate itself does not know that, and would go on making products from nothing. Reactants that are in
    the rate need no help: it falls to zero with them."""
    consumed = -1.0 if r > 0 else 1.0
    orders = law.orders if r > 0 else (law.reverse[2] if law.reverse is not None else None)
    if orders is None:
        return r
    for zi, nu, n in zip(z, law.stoichiometry, orders):
        if nu * consumed > 0 and n == 0:
            r *= max(zi, 0.0) / (max(zi, 0.0) + _EXHAUSTED)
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
            # Forward · Q/K, with the reactants' powers combined (n_i − |ν_i|) so that the term
            # stays finite when a reactant of order |ν_i| or more runs out.
            to_activity = (1.0 if law.pressure_basis else P * Vm) / P_REF  # y_i P/P° per unit of value
            combined = [n + nu for n, nu in zip(law.orders, law.stoichiometry)]
            r -= _term(law.k0, law.Ea, T, values, combined) * to_activity ** sum(law.stoichiometry) * math.exp(-law.ln_k(T))
        if law.reverse is not None:
            r -= _term(law.reverse[0], law.reverse[1], T, values, law.reverse[2])
        if law.adsorption:
            r /= _adsorption_factor(law, T, values)
        r = _stop_when_exhausted(law, r, z)
        out.append(r * density if law.per_mass else r)
    return out


@dataclass
class ReactorSolution:
    flows: list[float]  # outlet component flows, mol/s
    T: float
    extents: list[float]  # mol/s per reaction (V·r for a CSTR, ∫ r dV for a PFR)
    profile: dict[str, Any] | None = None
    states: list[float] = field(default_factory=list)  # CSTR: outlet temperatures of all steady states, if they were sought


def molar_volume(th: Any, phase: str, T: float, P: float, z: list[float]) -> float:
    return th.flasher.gas.to(T=T, P=P, zs=z).V() if phase == "gas" else th.liquid_molar_volume(z, T, P)


def solve_cstr(th: Any, laws: list[RateLaw], flows_in: list[float], P: float, volume: float,
               phase: str, temperature_of: Callable[[list[float]], float], density: float = 1.0,
               seek: bool = False, hot: bool = False) -> ReactorSolution:
    """`temperature_of(flows)` gives the outlet T (fixed, or from the energy balance).

    The solver starts without reaction and so ends at the coldest steady state. An exothermic reaction can have
    three (van Heerden, Ind. Eng. Chem. 45 (1953) 1242: the heat made follows an S-shaped curve, the heat taken
    away a line), and every further reaction can add two. With `seek`, and for `hot`, all of them are searched: over the
    extent of a single reaction, over the temperature of several (`_steady_temperatures`). `hot` returns the one
    with the largest extent, of several reactions the hottest."""
    from scipy.optimize import brentq, root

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

    def search() -> list[float]:
        """Every extent of a single reaction that solves the equations, from a grid that is fine at both ends."""
        most = min((n / -v for n, v in zip(flows_in, laws[0].stoichiometry) if v < 0), default=0.0) / scale
        ends = [most * 10.0**-k for k in range(2, 8)]
        grid = sorted({0.0, *ends, *(most * k / 24 for k in range(1, 24)), *(most - e for e in ends), most})
        off = [residual([u])[0] for u in grid]
        return [a if fa == 0 else float(brentq(lambda u: residual([u])[0], a, b, xtol=1e-14, rtol=1e-13))
                for a, b, fa, fb in zip(grid, grid[1:], off, off[1:]) if fa * fb < 0 or fa == 0]

    def every() -> list[list[float]]:
        if nr == 1:
            return [[u] for u in search()]
        return [[x / scale for x in xi] for xi in _steady_temperatures(th, laws, flows_in, P, volume, phase, temperature_of, density)]

    found = every() if seek or hot else []
    sol = None
    for method in ("hybr", "lm"):
        sol = root(residual, [0.0] * nr, method=method)
        if max(abs(v) for v in residual(sol.x)) < 1e-10:
            break
    else:  # a feed that lights by itself is far from the start without reaction
        found = found or every()
        if not found:
            raise KineticsError("reactor_not_converged", detail=str(sol.message))
        sol.x = found[0]
    xi = [float(v) * scale for v in (found[-1] if hot and found else sol.x)]
    flows = flows_of(xi)
    if min(flows) < -1e-9 * scale:
        raise KineticsError("reactor_not_converged", detail="negative outlet flow")
    flows = [max(f, 0.0) for f in flows]
    T, _ = state(flows)
    return ReactorSolution(flows, T, xi, states=[state(flows_of([v * scale for v in u]))[0] for u in found])


def _steady_temperatures(th: Any, laws: list[RateLaw], flows_in: list[float], P: float, volume: float, phase: str,
                         temperature_of: Callable[[list[float]], float], density: float) -> list[list[float]]:
    """The extents (mol/s) of every steady state of a stirred tank with several reactions, the coldest first.

    At a given temperature the mole balances alone give the extents, and the energy balance turns those into a temperature.
    A steady state is where the two agree. The difference is followed from the coldest to the hottest temperature that
    the feed can reach at all, a linear programme over the extents; the extents of one step start those of the next.
    A tank that has several states at one and the same temperature (a reaction that its product speeds up) is followed on one of them."""
    from scipy.integrate import solve_ivp
    from scipy.optimize import brentq, linprog, minimize_scalar

    n0, nu = np.array(flows_in, float), np.array([law.stoichiometry for law in laws], float)
    nr, scale = len(laws), max(float(n0.sum()), 1e-12)

    def made(T: float, xi: Any) -> Any:
        flows = np.maximum(n0 + xi @ nu, 0.0)
        z = [float(f) for f in flows / flows.sum()]
        return volume * np.array(rates(laws, T, P, z, molar_volume(th, phase, T, P, z), density))

    def extents(T: float, xi: Any) -> Any:
        """Mole balances at T by Newton's method, or by filling the tank in time where that fails."""
        for _ in range(40):
            r = xi - made(T, xi)
            J = np.eye(nr)
            for k in range(nr):
                step = 1e-7 * scale * (1 if (n0 + xi @ nu + 1e-7 * scale * nu[k]).min() >= 0 else -1)
                moved = xi.copy()
                moved[k] += step
                J[:, k] = (moved - made(T, moved) - r) / step
            size = np.abs(J).max(axis=1)
            if np.abs(r / size).max() < 1e-13 * scale and (n0 + xi @ nu).min() > -1e-9 * scale:
                return xi
            step = np.linalg.solve(J / size[:, None], -r / size)
            flows, change = n0 + xi @ nu, step @ nu
            falls = change < -1e-12 * scale
            share = min(1.0, float((0.99 * np.maximum(flows[falls], 0.0) / -change[falls]).min())) if falls.any() else 1.0
            xi = xi + max(share, 1e-6) * step
        filled = solve_ivp(lambda t, x: made(T, x) - x, (0, 1e3), np.zeros(nr), method="BDF", rtol=1e-10, atol=1e-13 * scale).y[:, -1]
        if np.abs(filled - made(T, filled)).max() > 1e-6 * scale:
            raise ArithmeticError("no extents")
        return filled

    # how much every reaction warms the feed with a trace of everything, so that no reactant is missing
    base = n0 + 1e-3 * scale
    warm = np.array([temperature_of([float(f) for f in base + 2e-4 * scale * row]) for row in nu]) - temperature_of([float(f) for f in base])
    bounds = [(-1e3 * scale if law.ln_k is not None or law.reverse is not None else 0.0, 1e3 * scale) for law in laws]
    ends = [temperature_of(flows_in)]
    for sign in (1.0, -1.0):
        best = linprog(sign * warm / max(float(np.abs(warm).max()), 1e-12), A_ub=-nu.T, b_ub=n0, bounds=bounds)
        if best.success:
            ends.append(temperature_of([max(float(f), 0.0) for f in n0 + best.x @ nu]))
    margin = 1.0 + 0.02 * (max(ends) - min(ends))
    grid = np.linspace(max(min(ends) - margin, 50.0), max(ends) + margin, max(41, min(int((max(ends) - min(ends)) / 5), 300)))

    known: dict[float, Any] = {}

    def excess(T: float) -> float:
        near = min(known, key=lambda t: abs(t - T), default=None)
        known[T] = extents(T, known[near] if near is not None else np.zeros(nr))
        return temperature_of([max(float(f), 0.0) for f in n0 + known[T] @ nu]) - T

    T_at, off = [], []
    for T in grid:
        try:
            off.append(excess(float(T)))
            T_at.append(float(T))
        except (ArithmeticError, ValueError, np.linalg.LinAlgError):  # the property package or the balances fail here
            continue
    for a, b, c, fa, fb, fc in list(zip(T_at, T_at[1:], T_at[2:], off, off[1:], off[2:])):
        if fa * fb > 0 and fb * fc > 0 and abs(fb) < min(abs(fa), abs(fc)):  # a curve that turns near zero may cross it twice
            turn = float(minimize_scalar(lambda T: abs(excess(float(T))), bounds=(a, c), method="bounded", options={"xatol": 1e-3}).x)
            value = excess(turn)
            if value * fb < 0:
                T_at.append(turn)
                off.append(value)
    order = sorted(zip(T_at, off))
    found = []
    for (a, fa), (b, fb) in zip(order, order[1:]):
        if fa == 0 or fa * fb < 0:
            T = a if fa == 0 else float(brentq(lambda t: excess(float(t)), a, b, xtol=1e-10, rtol=1e-14))
            excess(T)
            found.append([float(x) for x in known[T]])
    return found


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

    # Multiplying and dividing the endpoint can round it above the integration span.
    grid = [volume * j / (points - 1) for j in range(points - 1)]
    grid.append(volume)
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
