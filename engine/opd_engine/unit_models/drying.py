"""Dryers with the balances of the solids and of the gas (T436, T437, T438).

The moist solid is a solid and the liquid of its stream; one component of that liquid, the moisture, evaporates into the gas until
its mass per mass of dry solid reaches `outlet_moisture`. The solid leaves at a given temperature, or at the temperature of
adiabatic saturation of the entering gas; the energy balance, with a given heat loss, then gives the temperature of the gas.

rotary_dryer
    Number of heat-transfer units ln((T_in − T_s)/(T_out − T_s)) of the gas against the saturation temperature T_s, and the volumetric coefficient
    U a = 237 G^0.67/d (W/(m³ K), G in kg/(m² s), d in m; the correlation and the design example are in the NPTEL course on mass transfer). Heating of the solid has no
    zone of its own. The diameter follows from the gas mass velocity, or is given; with a given length the outlet moisture follows.
tunnel_dryer
    Continuous dryer with gas along the solid, against it or with it. Drying surface A = L_s ∫ dX/(R f), R = h (T_gas − T_s)/λ, f = 1 above the
    critical moisture and (X − X*)/(X_c − X*) below; the gas temperature is linear in the moisture taken up.
batch_dryer
    The same rates with the entering gas over all of the solid (trays in cross flow), as in `solids.py` (T159B). The streams are the
    averages over a cycle of drying and turnaround; the inventory and the number of chambers follow.
"""

from __future__ import annotations

import math
from typing import Any

from ..calc.core import Problem, q
from . import SOLIDS, carrier, particles


class _Case:
    """Balances of one dryer for any outlet moisture."""

    def __init__(self, th: Any, v: dict, inlets: dict, solids: dict) -> None:
        self.th, self.v = th, v
        self.wet, self.gas = inlets["in"], inlets["gas_in"]
        self.part = solids.get("in", {})
        if solids.get("gas_in"):
            raise Problem("dryer_dusty_gas")
        carrier.need_solids(self.part)
        carrier.fluid(th, self.wet, "liquid"), carrier.fluid(th, self.gas, "gas")
        self.k, self.mw = th.ids.index(v["moisture"]), [m / 1000 for m in th.constants.MWs]
        self.dry, self.C = particles.mass(self.part), particles.heat_capacity_flow(self.part)
        self.liquid = [self.wet.F * z for z in self.wet.zs]
        self.start = self.liquid[self.k] * self.mw[self.k] / self.dry
        self.P = min(self.wet.P, self.gas.P)
        self.surface = saturation_temperature(th, self.gas, self.k, self.P)
        self.out_T = v["solid_temperature"] or self.surface

    def outlets(self, moisture: float) -> tuple[Any, Any]:
        n = (self.start - moisture) * self.dry / self.mw[self.k]
        liquid = [f - (n if i == self.k else 0.0) for i, f in enumerate(self.liquid)]
        gas = [self.gas.F * z + (n if i == self.k else 0.0) for i, z in enumerate(self.gas.zs)]
        F = max(sum(liquid), 0.0)
        solid = carrier.state_at(self.th, [max(f, 0.0) / F for f in liquid] if F > 1e-12 else None, F, self.out_T, self.P)
        energy = carrier.heat(self.wet, self.gas) + self.C * (self.wet.T - self.out_T) - carrier.heat(solid) - self.v["dryer_heat_loss"]
        total = sum(gas)
        try:
            (leaving,) = carrier.balanced(self.th, [([f / total for f in gas], total)], self.P, energy, 0.0, self.gas.T)
        except Problem as exc:
            raise Problem("dryer_gas_short") from exc
        if (leaving.VF or 0.0) < 1 - 1e-9 or leaving.T <= self.surface:
            raise Problem("dryer_gas_short")
        return solid, leaving

    def latent(self) -> float:
        pure = [1.0 if i == self.k else 0.0 for i in range(len(self.mw))]
        return (self.th.flash(pure, T=self.surface, VF=1.0).H - self.th.flash(pure, T=self.surface, VF=0.0).H) / self.mw[self.k]

    def gas_mass(self) -> float:
        return self.gas.F * sum(z * m for z, m in zip(self.gas.zs, self.mw))

    def finish(self, moisture: float, solid: Any, leaving: Any, results: dict) -> tuple[dict, dict]:
        dry_gas = self.gas_mass() - self.gas.F * self.gas.zs[self.k] * self.mw[self.k]
        common = {"inlet_moisture": q(self.start, "1"), "outlet_moisture": q(moisture, "1"), "evaporated_mass_flow": q((self.start - moisture) * self.dry, "kg/s"),
                  "saturation_temperature": q(self.surface, "K"), "outlet_humidity": q(leaving.F * leaving.zs[self.k] * self.mw[self.k] / dry_gas, "1") if dry_gas > 0 else None}
        if self.v["dryer_heat_loss"]:
            common["duty"] = q(-self.v["dryer_heat_loss"], "W")
        return {"solid": solid, "gas": leaving}, {**{k: x for k, x in common.items() if x}, **results, SOLIDS: {"solid": self.part}}

    def checked(self, moisture: float) -> float:
        if not 0 <= moisture < self.start:
            raise Problem("dryer_target", high=round(self.start, 4))
        return moisture


def saturation_temperature(th: Any, gas: Any, k: int, P: float) -> float:
    """Temperature of adiabatic saturation of a gas with liquid that is fed at that temperature."""
    from scipy.optimize import brentq

    n = len(gas.zs)
    pure = [1.0 if i == k else 0.0 for i in range(n)]
    if gas.zs[k] > 0.999:
        raise Problem("dryer_carrier_gas")

    def gap(T: float) -> float:
        mixed = [(z + 3 * p) / 4 for z, p in zip(gas.zs, pure)]
        res = th.flash_raw(mixed, T=T, P=P)
        if res.gas is None or res.VF >= 1 - 1e-9:
            return -1e6  # all of the liquid evaporates: far above saturation
        ys = list(res.gas.zs)
        total = (1 - gas.zs[k]) / (1 - ys[k])  # mol of saturated gas per mol of entering gas
        added = total - 1
        return gas.H + added * th.flash(pure, T=T, P=P * 1.0001).H - total * th.flash(ys, T=T, P=P * 0.9999).H

    low = max(200.0, min(273.16, gas.T - 60))
    try:
        return float(brentq(gap, low, gas.T, xtol=1e-8))
    except ValueError as exc:
        raise Problem("dryer_saturated_gas") from exc


# ---------------------------------------------------------------------- rotary dryer (T436)

def rotary_dryer(u, v, inlets, outs, th, fs, solids):
    from scipy.optimize import brentq

    case = _Case(th, v, inlets, solids)
    mass = case.gas_mass()
    if v["dryer_diameter"] is not None:
        diameter = v["dryer_diameter"]
        velocity = mass / (math.pi / 4 * diameter**2)
    else:
        velocity = v["gas_mass_velocity"]
        diameter = math.sqrt(4 * mass / (math.pi * velocity))
    coefficient = 237 * velocity**0.67 / diameter

    def size(moisture: float) -> tuple[float, float, Any, Any]:
        solid, leaving = case.outlets(moisture)
        same = th.flash(case.gas.zs, T=leaving.T, P=case.P)
        heat = (case.gas.H - same.H) * case.gas.F / mass / (case.gas.T - leaving.T)  # J/(kg K)
        units = math.log((case.gas.T - case.surface) / (leaving.T - case.surface))
        return units * velocity * heat / coefficient, units, solid, leaving

    if v["dryer_length"] is not None:
        def gap(x: float) -> float:
            try:
                return size(x * case.start)[0] - v["dryer_length"]
            except Problem as exc:
                if exc.code != "dryer_gas_short":
                    raise
                return 1e6

        if gap(0.0) <= 0:
            raise Problem("dryer_too_long")
        if gap(1 - 1e-6) >= 0:
            raise Problem("dryer_too_short")
        moisture = case.start * float(brentq(gap, 0.0, 1 - 1e-6, xtol=1e-10))
    else:
        moisture = case.checked(v["outlet_moisture"])
    length, units, solid, leaving = size(moisture)
    results = {"equipment_diameter": q(diameter, "m"), "equipment_length": q(length, "m"), "transfer_units": q(units, "1"), "volumetric_coefficient": q(coefficient, "W/m3/K")}
    if v["solids_fill"] is not None:
        bulk = v["bulk_density"]
        if bulk is None:
            raise Problem("missing_spec", spec="bulk_density")
        held = v["solids_fill"] * math.pi / 4 * diameter**2 * length * bulk
        results |= {"solids_holdup": q(held, "kg"), "residence_time": q(held / case.dry, "s")}
    return case.finish(moisture, solid, leaving, results)


# ---------------------------------------------------------------------- continuous and batch dryer (T437, T438)

def _surface(case: _Case, moisture: float, v: dict, first: float, last: float) -> float:
    """∫ dX/(R f) from the inlet to the outlet moisture [m² s/kg]; gas temperature `first` where the solid enters, `last` where it leaves."""
    from scipy.integrate import quad

    critical, rest, start, latent = v["critical_moisture"], v["equilibrium_moisture"], case.start, case.latent()
    if critical <= rest:
        raise Problem("dryer_critical")
    if moisture <= rest:
        raise Problem("dryer_equilibrium")

    def inverse(X: float) -> float:
        T = last + (first - last) * (X - moisture) / (start - moisture)
        f = 1.0 if X >= critical else (X - rest) / (critical - rest)
        return latent / (v["film_coefficient"] * (T - case.surface) * f)

    knee = min(max(critical, moisture), start)
    parts = [quad(inverse, a, b, epsrel=1e-11, epsabs=0)[0] for a, b in ((moisture, knee), (knee, start)) if b > a]
    return math.fsum(parts)


def tunnel_dryer(u, v, inlets, outs, th, fs, solids):
    case = _Case(th, v, inlets, solids)
    moisture = case.checked(v["outlet_moisture"])
    solid, leaving = case.outlets(moisture)
    first, last = (leaving.T, case.gas.T) if v["gas_direction"] == "counter" else (case.gas.T, leaving.T)
    integral = _surface(case, moisture, v, first, last)
    time = v["solids_loading"] * integral
    return case.finish(moisture, solid, leaving, {"drying_surface": q(case.dry * integral, "m2"), "drying_time": q(time, "s"), "solids_holdup": q(case.dry * time, "kg")})


def batch_dryer(u, v, inlets, outs, th, fs, solids):
    case = _Case(th, v, inlets, solids)
    moisture = case.checked(v["outlet_moisture"])
    solid, leaving = case.outlets(moisture)
    time = v["solids_loading"] * _surface(case, moisture, v, case.gas.T, case.gas.T)
    cycle = time + v["turnaround_time"]
    held = case.dry * cycle
    chambers = max(math.ceil(held / v["batch_mass"] - 1e-9), 1)
    return case.finish(moisture, solid, leaving, {
        "drying_time": q(time, "s"), "cycle_time": q(cycle, "s"), "solids_holdup": q(held, "kg"), "drying_surface": q(v["batch_mass"] / v["solids_loading"] * chambers, "m2"),
        "chambers": q(chambers, "1"), "batches_per_day": q(86400 * case.dry / v["batch_mass"], "1")})
