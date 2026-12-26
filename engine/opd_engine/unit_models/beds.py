"""Catalytic beds and gas–liquid reactors on the flowsheet (T407 to T411, T417).

All four take the reactions of the kinetic reactors (`options.reactions`, see `adapters/kinetics.py`), the
state of their feeds and the property package. The reactor's duty closes the energy balance on formation enthalpies.

packed_bed_reactor
    One-dimensional plug flow through `tubes` equal tubes (Fogler; Froment and Bischoff): component balances, energy
    balance with a wall at constant coolant temperature, Ergun's pressure drop. Molar volume and heat capacity from
    the property package along the bed, viscosity at the inlet. Isothermal (`temperature`), cooled
    (`coolant_temperature`) or adiabatic. With `transfer` = film_and_pores a single reaction is slowed by the
    film (Wakao and Funazkri: Sh = 2 + 1.1 Re^0.6 Sc^⅓) and by diffusion in spherical pellets, with the
    generalised Thiele modulus of an n-th order reaction, φ = (d_p/6) √((n + 1)/2 · r/(D_e C)) and
    η = (1/φ)(coth 3φ − 1/(3φ)) (Froment and Bischoff; Levenspiel ch. 18). The pellet has the temperature of the gas.
fluidised_bed_reactor
    The bubbling bed of `fluidised_bed.py` (Kunii and Levenspiel) at one temperature, for one reaction of first order
    in one reactant and dilute gas.
trickle_bed_reactor
    The film-transfer model of `trickle_bed.py` for a reactant that comes with the gas (or dissolved) and reacts in
    first order on the catalyst; Henry's constant is that of the flash of both feeds. The other reactants must be in excess.
gas_liquid_reactor
    A stirred vessel in which A comes from the gas and reacts with B in the liquid, r = k C_A C_B. Film model with
    the enhancement factor of van Krevelen and Hoftijzer (Levenspiel ch. 23): Ha = √(k C_B D_A)/k_L,
    E_i = 1 + D_B C_B H/(b D_A p_A), rate per liquid volume p_A/(H/(k_L a E) + H/(k C_B)), the gas side without
    resistance. p_A and Henry's constant are those of the outlet flash, so transfer, reaction and phase equilibrium are
    solved together. The outlet phases leave in equilibrium.

Catalyst activity (T417) for the three beds: the rate is multiplied by a(t) of `catalyst.py`, da/dt = −k_d aⁿ, at the
given time on stream, so a study over `time_on_stream` shows the run. The whole bed has one activity.
"""

from __future__ import annotations

import math
from typing import Any

from ..calc.core import Problem, warning
from ..flow_correlations import ergun
from . import WARNINGS

R = 8.314462618
_POINTS = 41


class _Reactions:
    """The rate laws of a unit and its feed, on the formation-enthalpy basis."""

    def __init__(self, u, feeds: list, th) -> None:
        from ..adapters.kinetics import KineticsError, check_feed, parse_rate_laws
        from ..adapters.reference import _ZERO_FLOW

        self.th, self.n = th, len(th.ids)
        if sum(f.F for f in feeds) <= _ZERO_FLOW:
            raise Problem("bed_no_flow")
        mws = th.constants.MWs
        try:
            self.laws = parse_rate_laws(u.options["reactions"], th.ids, th)
        except KineticsError as exc:
            raise Problem(exc.code, **exc.params) from exc
        for k, law in enumerate(self.laws, start=1):
            terms = [nu * m for nu, m in zip(law.stoichiometry, mws)]
            if abs(sum(terms)) > 1e-3 * sum(map(abs, terms)):
                raise Problem("unbalanced_reaction", reaction=k, imbalance=round(sum(terms), 4))
        self.flows = [sum(f.F * f.zs[i] for f in feeds if f.zs) for i in range(self.n)]
        if not th.in_loop:
            try:
                check_feed(self.laws, th.ids, self.flows)
            except KineticsError as exc:
                raise Problem(exc.code, **exc.params) from exc
        self.H_in = sum(f.F * (f.H + th.Hf(f.zs)) for f in feeds if f.zs)

    def single(self) -> Any:
        if len(self.laws) != 1:
            raise Problem("bed_one_reaction")
        return self.laws[0]

    def after(self, extents: list[float]) -> list[float]:
        flows = [f + sum(law.stoichiometry[i] * x for law, x in zip(self.laws, extents)) for i, f in enumerate(self.flows)]
        low = min(range(self.n), key=lambda i: flows[i])
        if flows[low] < -1e-9 * sum(self.flows):
            raise Problem("bed_excess", component=self.th.ids[low])
        return [max(f, 0.0) for f in flows]

    def outlet(self, flows: list[float], **spec: float):
        from ..adapters.reference import _scaled

        F = sum(flows)
        return _scaled(self.th.flash([f / F for f in flows], **spec), F)

    def duty(self, out) -> float:
        return out.F * (out.H + self.th.Hf(out.zs)) - self.H_in


def verify(u, ins, outs) -> list[tuple[str, dict[str, Any]]]:
    from ..adapters.reference import _check_kinetics

    named = {c for r in u.options.get("reactions") or [] if isinstance(r, dict) for part in ("stoichiometry", "orders") for c in (r.get(part) or {})}
    return [(i.code, {k: v for k, v in i.params.items() if k != "target"}) for i in _check_kinetics(u, sorted(named))]


def _activity(v: dict[str, Any]) -> float:
    from ..catalyst import activity

    return activity(v["time_on_stream"], v["decay_rate"], v["decay_order"]) if v["time_on_stream"] and v["decay_rate"] else 1.0


def _viscosity(th, feed) -> float:
    from ..adapters.reference import _side_fluid

    try:
        return _side_fluid(th, feed, feed.T, feed.P)[0].mu
    except (ValueError, TypeError) as exc:
        raise Problem("missing_transport_properties") from exc


def _conversions(rx: _Reactions, flows: list[float]) -> dict[str, Any]:
    from ..adapters.reference import _q

    first = next((i for i, nu in enumerate(rx.laws[0].stoichiometry) if nu < 0 and rx.flows[i] > 0), None)
    key = first if first is None else min((i for i, nu in enumerate(rx.laws[0].stoichiometry) if nu < 0 and rx.flows[i] > 0),
                                          key=lambda i: rx.flows[i] / -rx.laws[0].stoichiometry[i])
    return {} if key is None else {"conversion": _q(1 - flows[key] / rx.flows[key], "1")}


# ---- packed bed


def pellet_effectiveness(phi: float) -> float:
    """Sphere with the modulus on volume per surface; 1 for a small modulus."""
    x = 3 * phi
    return 1 - x * x / 15 if x < 1e-3 else 3 * (x / math.tanh(x) - 1) / (x * x)


def packed_bed_reactor(u, v: dict[str, Any], inlets, outs, th, fs):
    from scipy.integrate import solve_ivp
    from scipy.optimize import brentq

    from ..adapters.kinetics import rates
    from ..adapters.reference import _PROFILE, _q

    feed = inlets["in"]
    rx = _Reactions(u, [feed], th)
    phase = u.options.get("phase", "gas")
    model = th.flasher.gas if phase == "gas" else th.flasher.liquid
    laws, n, nr = rx.laws, rx.n, len(rx.laws)
    tubes, D, L, eps, dp = v["tubes"], v["bed_diameter"], v["bed_length"], v["voidage"], v["particle_diameter"]
    density = 1.0
    if any(law.per_mass for law in laws):
        if v["catalyst_density"] is None:
            raise Problem("missing_spec", spec="catalyst_density")
        density = v["catalyst_density"]
    activity = _activity(v)
    area = math.pi / 4 * D * D
    start = [f / tubes for f in rx.flows]
    mws = [m / 1000 for m in th.constants.MWs]
    mass_flux = sum(f * m for f, m in zip(start, mws)) / area
    mu = _viscosity(th, feed)
    viscous, inertial = ergun(dp, eps)
    friction = viscous * mu + inertial * mass_flux  # Pa s/m²: -dP/dx = friction u
    isothermal, coolant = v["temperature"], v["coolant_temperature"]
    T0 = isothermal or feed.T
    formation = th.constants.Hfgs

    def pure_enthalpy(i: int, T: float, P: float) -> float:
        if phase == "gas":
            return formation[i] + th.props.HeatCapacityGases[i].T_dependent_property_integral(298.15, T)
        return formation[i] + model.to(T=T, P=P, zs=[1.0 if j == i else 0.0 for j in range(n)]).H()

    used = [i for i in range(n) if any(law.stoichiometry[i] for law in laws)]
    film = v["transfer"] == "film_and_pores"
    key = order = None
    if film:
        law = rx.single()
        orders = [i for i in range(n) if law.stoichiometry[i] < 0 and law.orders[i] > 0]
        if len(orders) != 1 or law.reverse is not None or law.ln_k is not None or law.adsorption:
            raise Problem("bed_film_law")
        for name in ("gas_diffusivity", "effective_diffusivity"):
            if v[name] is None:
                raise Problem("missing_spec", spec=name)
        key, order = orders[0], law.orders[orders[0]]

    def local(T: float, P: float, flows: list[float]) -> tuple[list[float], float, Any]:
        """Rates per bed volume, overall effectiveness and the fluid."""
        F = sum(flows)
        z = [f / F for f in flows]
        fluid = model.to(T=T, P=P, zs=z)
        Vm = fluid.V()
        plain = [activity * r for r in rates(laws, T, P, z, Vm, density)]
        if not film or plain[0] <= 0:
            return plain, 1.0, fluid
        rho = sum(a * b for a, b in zip(z, mws)) / Vm
        diffusivity = v["gas_diffusivity"]
        sherwood = 2 + 1.1 * (mass_flux * dp / mu) ** 0.6 * (mu / (rho * diffusivity)) ** (1 / 3)
        supply = sherwood * diffusivity / dp * 6 * (1 - eps) / dp  # k_c a, 1/s
        bulk, consumed = z[key] / Vm, -laws[0].stoichiometry[key]

        def at_surface(share: float) -> float:
            """Consumption of the key reactant per bed volume with this share of its bulk concentration at the surface."""
            c = share * bulk
            rate = consumed * plain[0] * share**order
            phi = dp / 6 * math.sqrt((order + 1) / 2 * rate / (1 - eps) / (v["effective_diffusivity"] * c))
            return pellet_effectiveness(phi) * rate

        share = brentq(lambda s: supply * bulk * (1 - s) - at_surface(s), 1e-12, 1.0, xtol=1e-14)
        actual = at_surface(share) / consumed
        return [actual], actual / plain[0], fluid

    def rhs(x: float, y: Any) -> list[float]:
        flows = [max(float(f), 0.0) for f in y[:n]]
        T, P = float(y[n]), max(float(y[n + 1]), 1.0) * 1.0
        r, _, fluid = local(T, P, flows)
        F = sum(flows)
        speed = F * fluid.V() / area
        dF = [area * sum(law.stoichiometry[i] * rk for law, rk in zip(laws, r)) for i in range(n)]
        wall, dT = 0.0, 0.0
        if isothermal is None:
            if coolant is not None:
                wall = v["wall_coefficient"] * math.pi * D * (T - coolant)
            h = {i: pure_enthalpy(i, T, P) for i in used}
            heat = sum(rk * sum(law.stoichiometry[i] * h[i] for i in used) for law, rk in zip(laws, r))
            dT = (-area * heat - wall) / (F * fluid.Cp())
        return [*dF, dT, -friction * speed, *(area * rk for rk in r), wall]

    def empty(x: float, y: Any) -> float:
        return float(y[n + 1]) - 0.02 * feed.P

    empty.terminal = True
    grid = [L * k / (_POINTS - 1) for k in range(_POINTS)]
    F0 = sum(start)
    sol = solve_ivp(rhs, (0.0, L), [*start, T0, feed.P, *([0.0] * nr), 0.0], method="LSODA", t_eval=grid, events=empty, rtol=1e-8,
                    atol=[1e-11 * F0] * n + [1e-7, 1e-3] + [1e-11 * F0] * nr + [1e-6])
    if sol.status == 1:
        raise Problem("bed_pressure", length=round(float(sol.t_events[0][0]), 3))
    if not sol.success:
        raise Problem("reactor_not_converged", detail=str(sol.message))
    extents = [float(e) * tubes for e in sol.y[n + 2:n + 2 + nr, -1]]
    flows = rx.after(extents)
    P_out, T_bed = float(sol.y[n + 1, -1]), float(sol.y[n, -1])
    wall = float(sol.y[-1, -1]) * tubes
    issues = []
    if isothermal is not None:
        out = rx.outlet(flows, T=isothermal, P=P_out)
    else:
        F = sum(flows)
        zs = [f / F for f in flows]
        out = rx.outlet(flows, P=P_out, H=(rx.H_in - wall) / F - th.Hf(zs))
        if abs(out.T - T_bed) > 3:
            issues.append(warning("bed_enthalpy", u.id, bed=round(T_bed, 1), outlet=round(out.T, 1)))
    temperatures = [float(T) for T in sol.y[n]]
    volume = area * L * tubes
    ends = [local(float(sol.y[n, k]), float(sol.y[n + 1, k]), [max(float(f), 0.0) for f in sol.y[:n, k]]) for k in (0, -1)]
    results = {**{f"extent_{k + 1}": _q(e, "mol/s") for k, e in enumerate(extents)}, **_conversions(rx, flows),
               "duty": _q(rx.duty(out), "W"), "temperature": _q(out.T, "K"), "pressure": _q(P_out, "Pa"), "vapor_fraction": _q(out.VF, "1"),
               "bed_pressure_drop": _q(feed.P - P_out, "Pa"), "hot_spot_temperature": _q(max(temperatures), "K"),
               "hot_spot_position": _q(grid[max(range(len(temperatures)), key=temperatures.__getitem__)], "m"), "bed_volume": _q(volume, "m3"),
               "superficial_velocity": _q(sum(start) * ends[0][2].V() / area, "m/s"), "catalyst_activity": _q(activity, "1")}
    if v["catalyst_density"] is not None:
        results["catalyst_mass"] = _q(volume * v["catalyst_density"], "kg")
    if film:
        results["effectiveness_inlet"], results["effectiveness_outlet"] = (_q(e[1], "1") for e in ends)
    totals = [sum(max(float(f), 0.0) for f in sol.y[:n, k]) for k in range(len(sol.t))]
    results[_PROFILE] = {"axis": {"name": "position", "unit": "m", "values": [float(x) for x in sol.t]},
                         "series": {"temperature": {"unit": "K", "values": temperatures}, "pressure": {"unit": "Pa", "values": [float(p) for p in sol.y[n + 1]]},
                                    **{f"x_{cid}": {"unit": "1", "values": [max(float(sol.y[i, k]), 0.0) / totals[k] for k in range(len(sol.t))]} for i, cid in enumerate(th.ids)}}}
    results[WARNINGS] = issues
    return {"out": out}, results


# ---- fluidised and trickle beds


def _first_order(law, ids: list[str]) -> int:
    orders = [i for i, order in enumerate(law.orders) if order > 0]
    if (len(orders) != 1 or law.orders[orders[0]] != 1 or law.stoichiometry[orders[0]] >= 0 or law.pressure_basis or law.reverse is not None
            or law.ln_k is not None or law.adsorption or not law.per_mass):
        raise Problem("bed_first_order")
    return orders[0]


def fluidised_bed_reactor(u, v: dict[str, Any], inlets, outs, th, fs):
    from ..adapters.reference import _q
    from ..fluidised_bed import fluidised_bed

    feed = inlets["in"]
    rx = _Reactions(u, [feed], th)
    law = rx.single()
    key = _first_order(law, th.ids)
    T, P = v["temperature"], feed.P
    gas = th.flasher.gas.to(T=T, P=P, zs=feed.zs)
    area = math.pi / 4 * v["bed_diameter"] ** 2
    activity = _activity(v)
    consumed = -law.stoichiometry[key]
    warm = th.flash(feed.zs, T=T, P=P)
    if warm.VF < 1 - 1e-6:
        raise Problem("bed_needs_gas")
    bed = fluidised_bed({
        "superficial_velocity": feed.F * gas.V() / area, "bed_height": v["bed_height"], "bed_area": area, "particle_diameter": v["particle_diameter"], "bubble_diameter": v["bubble_diameter"],
        "particle_density": v["particle_density"], "gas_density": sum(z * m for z, m in zip(feed.zs, th.constants.MWs)) / 1000 / gas.V(), "gas_viscosity": _viscosity(th, _at(feed, warm)), "minimum_voidage": v["minimum_voidage"],
        "rate_constant": consumed * activity * law.k0 * math.exp(-law.Ea / (R * T)), "gas_diffusivity": v["gas_diffusivity"]})
    if not bed["ok"]:
        if "regime" in bed:
            raise Problem("fluidised_velocity", velocity=round(feed.F * gas.V() / area, 3), low=round(bed["minimum_fluidisation_velocity"], 4), high=round(bed["terminal_velocity"], 3))
        raise Problem(bed["issues"][0]["code"], **bed["issues"][0]["params"])
    extent = rx.flows[key] * bed["conversion"] / consumed
    flows = rx.after([extent])
    P_out = P - bed["pressure_drop"]
    if P_out <= 0:
        raise Problem("bed_pressure", length=v["bed_height"])
    out = rx.outlet(flows, T=T, P=P_out)
    issues = []
    change = sum(flows) / sum(rx.flows) - 1
    if abs(change) > 0.05:
        issues.append(warning("bed_not_dilute", u.id, percent=round(100 * change)))
    return {"out": out}, {
        "extent_1": _q(extent, "mol/s"), "conversion": _q(bed["conversion"], "1"), "duty": _q(rx.duty(out), "W"), "temperature": _q(out.T, "K"), "pressure": _q(P_out, "Pa"),
        "bed_pressure_drop": _q(bed["pressure_drop"], "Pa"), "superficial_velocity": _q(feed.F * gas.V() / area, "m/s"),
        "minimum_fluidisation_velocity": _q(bed["minimum_fluidisation_velocity"], "m/s"), "terminal_velocity": _q(bed["terminal_velocity"], "m/s"),
        "bubble_velocity": _q(bed["bubble_velocity"] or 0.0, "m/s"), "bubble_fraction": _q(bed["bubble_fraction"], "1"), "exchange_coefficient": _q(bed["exchange_coefficient"], "1/s"),
        "catalyst_mass": _q(bed["catalyst_mass"], "kg"), "catalyst_activity": _q(activity, "1"), WARNINGS: issues}


def _at(feed, state):
    from ..adapters.reference import _scaled

    return _scaled(state, feed.F)


def _two_phases(th, flows: list[float], T: float, P: float, gone: bool = False) -> dict[str, Any]:
    """Equilibrium of all material: phase flows, fractions, the liquid's molar volume."""
    F = sum(flows)
    zs = [f / F for f in flows]
    res = th.flash_raw(zs, T=T, P=P)
    from ..adapters.reference import _vapor_fraction

    vf = _vapor_fraction(res)
    if vf <= 1e-9 and gone:  # all the gas has dissolved or reacted
        return {"gas": 0.0, "liquid": F, "y": None, "x": zs, "Vl": th.liquid_volume(zs, T, P)}
    if not 1e-9 < vf < 1 - 1e-9:
        raise Problem("bed_two_phases")
    y, x = list(res.gas.zs), list(res.liquid0.zs)
    return {"gas": F * vf, "liquid": F * (1 - vf), "y": y, "x": x, "Vl": th.liquid_volume(x, T, P), "Vg": res.gas.V()}


def _leave(rx: _Reactions, flows: list[float], T: float, P: float) -> tuple[dict[str, Any], float]:
    """The outlets `vapor` and `liquid` in equilibrium, and the duty."""
    from ..adapters.reference import _empty, _scaled

    res = _two_phases(rx.th, flows, T, P, gone=True)
    if res["y"] is None:
        out = {"vapor": _empty(T, P), "liquid": rx.outlet(flows, T=T, P=P)}
        return out, rx.duty(out["liquid"])
    out = {"vapor": _scaled(rx.th.flash(res["y"], P=P, VF=1.0), res["gas"]), "liquid": _scaled(rx.th.flash(res["x"], P=P, VF=0.0), res["liquid"])}
    duty = sum(s.F * (s.H + rx.th.Hf(s.zs)) for s in out.values()) - rx.H_in
    return out, duty


def trickle_bed_reactor(u, v: dict[str, Any], inlets, outs, th, fs):
    from ..adapters.reference import _q
    from ..trickle_bed import trickle_bed

    gas_in, liquid_in = inlets["gas_in"], inlets["liquid_in"]
    rx = _Reactions(u, [gas_in, liquid_in], th)
    law = rx.single()
    key = _first_order(law, th.ids)
    T, P = v["temperature"], min(gas_in.P, liquid_in.P)
    met = _two_phases(th, rx.flows, T, P)
    area, consumed, activity = math.pi / 4 * v["bed_diameter"] ** 2, -law.stoichiometry[key], _activity(v)
    if min(met["x"][key], met["y"][key]) <= 0:
        raise Problem("bed_no_reactant", component=th.ids[key])
    henry = met["y"][key] * P * met["Vl"] / met["x"][key]
    Vl = th.liquid_volume(liquid_in.zs, T, P)
    Vg = th.flasher.gas.to(T=T, P=P, zs=gas_in.zs).V()
    bed = trickle_bed({
        "length": v["bed_length"], "bed_area": area, "gas_flow": gas_in.F * Vg, "liquid_flow": liquid_in.F * Vl, "gas_concentration": gas_in.zs[key] / Vg, "liquid_concentration": liquid_in.zs[key] / Vl,
        "temperature": T, "henry_constant": henry, "k_gl_a": v["gas_liquid_transfer"], "k_ls_a": v["liquid_solid_transfer"], "catalyst_density": v["catalyst_density"],
        "rate_constant": consumed * activity * law.k0 * math.exp(-law.Ea / (R * T)), "effectiveness_factor": v["effectiveness"], "wetting_efficiency": v["wetting"]})
    if not bed["ok"]:
        raise Problem(bed["issues"][0]["code"], **bed["issues"][0]["params"])
    extent = bed["reaction_extent"] / consumed
    P_out = P - (v["pressure_drop"] or 0.0)
    if P_out <= 0:
        raise Problem("out_of_range", spec="pressure_drop", min=0, max=P)
    out, duty = _leave(rx, rx.after([extent]), T, P_out)
    shares = bed["resistance_shares"]
    return out, {
        "extent_1": _q(extent, "mol/s"), "conversion": _q(bed["conversion"], "1"), "duty": _q(duty, "W"), "temperature": _q(T, "K"), "pressure": _q(P_out, "Pa"),
        "henry_volume_constant": _q(henry, "Pa*m3/mol"), **{f"resistance_{k}": _q(s, "1") for k, s in shares.items() if s is not None},
        "liquid_velocity": _q(liquid_in.F * Vl / area, "m/s"), "gas_velocity": _q(gas_in.F * Vg / area, "m/s"),
        "catalyst_mass": _q(area * v["bed_length"] * v["catalyst_density"], "kg"), "catalyst_activity": _q(activity, "1")}


# ---- gas–liquid reactor


def enhancement(ha: float, limit: float) -> float:
    """van Krevelen and Hoftijzer's implicit equation for a second-order reaction; `limit` is that of an instant one."""
    from scipy.optimize import brentq

    if ha < 1e-6 or limit <= 1 + 1e-12:
        return 1.0

    def value(e: float) -> float:
        m = ha * math.sqrt(max(limit - e, 0.0) / (limit - 1))
        return (m / math.tanh(m) if m > 1e-9 else 1.0) - e

    top = min(limit, ha / math.tanh(ha))
    return top if value(top) >= 0 else brentq(value, 1.0, top, xtol=1e-12 * top)


def gas_liquid_reactor(u, v: dict[str, Any], inlets, outs, th, fs):
    from scipy.optimize import brentq

    from ..adapters.reference import _q

    rx = _Reactions(u, [inlets["gas_in"], inlets["liquid_in"]], th)
    law = rx.single()
    a, b = (th.ids.index(v[name]) for name in ("gas_reactant", "liquid_reactant"))
    others = [i for i, order in enumerate(law.orders) if order > 0 and i not in (a, b)]
    if (a == b or law.orders[a] != 1 or law.orders[b] != 1 or others or min(-law.stoichiometry[a], -law.stoichiometry[b]) <= 0 or law.pressure_basis or law.per_mass
            or law.reverse is not None or law.ln_k is not None or law.adsorption):
        raise Problem("gas_liquid_law")
    T, P, V = v["temperature"], min(s.P for s in inlets.values()) - (v["pressure_drop"] or 0.0), v["liquid_volume"]
    if P <= 0:
        raise Problem("out_of_range", spec="pressure_drop", min=0, max=None)
    k = -law.stoichiometry[a] * law.k0 * math.exp(-law.Ea / (R * T))  # consumption of A
    ratio = law.stoichiometry[b] / law.stoichiometry[a]
    kla, kl, Da, Db = v["gas_liquid_transfer"], v["gas_liquid_transfer"] / v["interfacial_area"], v["gas_reactant_diffusivity"], v["liquid_reactant_diffusivity"]
    most = min(rx.flows[a], rx.flows[b] / ratio)
    if most <= 0:
        raise Problem("bed_no_reactant", component=th.ids[a if rx.flows[a] <= 0 else b])

    def state(taken: float) -> dict[str, float]:
        found = _two_phases(th, rx.after([taken / -law.stoichiometry[a]]), T, P, gone=True)
        cb = found["x"][b] / found["Vl"]
        if found["y"] is None:  # what is dissolved goes on reacting
            return {"rate": k * found["x"][a] / found["Vl"] * cb, "ha": 0.0, "e": 1.0, "limit": 1.0, "film": 0.0, "henry": 0.0, "cb": cb}
        pressure = found["y"][a] * P
        if min(pressure, cb, found["x"][a]) <= 0:
            return {"rate": 0.0, "ha": 0.0, "e": 1.0, "limit": 1.0, "film": 1.0, "henry": 0.0, "cb": cb}
        henry = pressure * found["Vl"] / found["x"][a]
        ha = math.sqrt(k * cb * Da) / kl
        limit = 1 + Db * cb * henry / (ratio * Da * pressure)
        e = enhancement(ha, limit)
        film, bulk = henry / (kla * e), henry / (k * cb)
        return {"rate": pressure / (film + bulk), "ha": ha, "e": e, "limit": limit, "film": film / (film + bulk), "henry": henry, "cb": cb}

    def error(share: float) -> float:
        return state(share * most)["rate"] * V / most - share

    issues: list = []
    high = 1 - 1e-9
    share = high if error(high) >= 0 else brentq(error, 0.0, high, xtol=1e-12)
    taken, s = share * most, state(share * most)
    if s["henry"] == 0:
        issues = [warning("gas_liquid_gas_gone", u.id, component=th.ids[a])]
    out, duty = _leave(rx, rx.after([taken / -law.stoichiometry[a]]), T, P)
    return out, {
        "extent_1": _q(taken / -law.stoichiometry[a], "mol/s"), "conversion_gas_reactant": _q(taken / rx.flows[a], "1"), "conversion_liquid_reactant": _q(taken * ratio / rx.flows[b], "1"),
        "duty": _q(duty, "W"), "temperature": _q(T, "K"), "pressure": _q(P, "Pa"), "hatta_number": _q(s["ha"], "1"), "enhancement_factor": _q(s["e"], "1"), "enhancement_limit": _q(s["limit"], "1"),
        "resistance_film": _q(s["film"], "1"), "henry_volume_constant": _q(s["henry"], "Pa*m3/mol"), "reaction_rate_volume": _q(s["rate"], "mol/m3/s"), "liquid_reactant_concentration": _q(s["cb"], "mol/m3"), WARNINGS: issues}
