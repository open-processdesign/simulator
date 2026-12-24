"""Vapour, liquid and pure solids in equilibrium (T356 dry ice, T357), SI units.

`solid_flash` cools or heats a stream to a temperature, or by a duty, and gives how much of the chosen components freezes, the gas and liquid that stay, and
the heat; it also gives the temperature at which the first solid appears.

A solid is one pure component. It is present if its fugacity in the fluid would be higher than that of the solid; the amount that freezes makes both equal.
Fluid: the property method of the flowsheet. Material closes for every component and the heat includes the heat of the phase change.

Carbon dioxide: f = p_sub φ(T, p_sub) exp(v (P − p_sub)/RT). Sublimation pressure from R. Span and W. Wagner, J. Phys. Chem. Ref. Data 25 (1996) 1509,
equation 3.12, fitted to data from 154 K to the triple point at 216.592 K; density of dry ice 1563 kg/m³ (Particle Data Group, Atomic and nuclear properties).
Heat of sublimation: Clapeyron's equation with the same pressure curve.

Other components: ln(f_solid/f_liquid) = −Δh_fus/R (1/T − 1/T_m), from the melting point and heat of fusion of the property data, with equal heat capacities
of liquid and solid. Pure solids only: no mixed crystals, hydrates or compounds.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from scipy.optimize import brentq

from .core import Problem, answer, choice, known, note, number, q, warning
from .solved import mole_fractions, thermo_of

R = 8.314462618
CO2 = "124-38-9"
T_TRIPLE, P_TRIPLE = 216.592, 517950.0
T_LOW = 154.0
V_DRY_ICE = 0.0440095 / 1563.0


def sublimation_pressure(T: float) -> float:
    d = 1 - T / T_TRIPLE
    return P_TRIPLE * math.exp(T_TRIPLE / T * (-14.740846 * d + 2.4327015 * d**1.9 - 5.3061778 * d**2.9))


def _slope(T: float) -> float:
    """d ln p_sub / dT."""
    d = 1 - T / T_TRIPLE
    inner = -14.740846 * d + 2.4327015 * d**1.9 - 5.3061778 * d**2.9
    return -T_TRIPLE / T**2 * inner - (-14.740846 + 1.9 * 2.4327015 * d**0.9 - 2.9 * 5.3061778 * d**1.9) / T


class Fluid:
    """The fluid phases of `n` moles, and pure phases for the solids."""

    def __init__(self, th: Any, doc: dict[str, Any] | None = None) -> None:
        self.th, self.pure = th, {}
        self.names = [_name(doc or {}, cid) for cid in th.ids]

    def flash(self, n: list[float], T: float, P: float) -> Any:
        total = sum(n)
        try:
            return self.th.flash_raw([x / total for x in n], T=T, P=P)
        except Exception as exc:  # noqa: BLE001 — the property library raises many kinds
            raise Problem("diagram_no_equilibrium") from exc

    def phase(self, index: int, T: float, P: float, liquid: bool) -> Any:
        """A phase of the pure component, also where it is not the stable one."""
        small = 1e-12
        zs = [small] * len(self.th.ids)
        zs[index] = 1 - small * (len(zs) - 1)
        flasher = self.th.flasher
        return (flasher.liquids[0] if liquid else flasher.gas).to(T=T, P=P, zs=zs)

    def solid(self, index: int, T: float, P: float) -> tuple[float, float]:
        """Fugacity (Pa) and molar enthalpy (J/mol, on the basis of the fluid) of the pure solid."""
        key = index, T
        if self.th.cas[index] == CO2:
            if key not in self.pure:
                p = sublimation_pressure(T)
                gas = self.phase(index, T, p, False)
                heat = T * (gas.V() - V_DRY_ICE) * p * _slope(T)
                self.pure[key] = p * math.exp(gas.lnphis()[index]), gas.H() - heat, p
            f, h, p = self.pure[key]
            return f * math.exp(V_DRY_ICE * (P - p) / (R * T)), h + V_DRY_ICE * (P - p)
        Tm, heat = self.th.constants.Tms[index], self.th.constants.Hfus_Tms[index]
        liquid = self.phase(index, T, P, True)
        return float(liquid.fugacities()[index]) * math.exp(-heat / R * (1 / T - 1 / Tm)), float(liquid.H()) - heat

    def melts_at(self, index: int) -> float:
        if self.th.cas[index] == CO2:
            return T_TRIPLE - 1e-6
        Tm, heat = self.th.constants.Tms[index], self.th.constants.Hfus_Tms[index]
        if not Tm or not heat:
            raise Problem("solid_no_fusion_data", name=self.names[index])
        return float(Tm) - 1e-6


@dataclass
class Result:
    T: float
    P: float
    solids: dict[int, float] = field(default_factory=dict)  # mol
    fluid: Any = None
    left: list[float] = field(default_factory=list)
    enthalpy: float = 0.0  # J


def _excess(fluid: Fluid, n: list[float], index: int, T: float, P: float) -> float:
    """ln of the fugacity in the fluid over that of the solid; positive if more freezes."""
    if sum(n) - n[index] <= 1e-12 * n[index]:  # pure: the phase with the lower fugacity is the stable one
        f = min(float(fluid.phase(index, T, P, liquid).fugacities()[index]) for liquid in (False, True))
    else:
        res = fluid.flash(n, T, P)
        f = float((res.gas or res.liquid0).fugacities()[index])
    return math.log(f / fluid.solid(index, T, P)[0])


def flash(fluid: Fluid, n: list[float], solids: list[int], T: float, P: float) -> Result:
    """Amounts n (mol) at T and P; each solid in turn until none changes."""
    frozen = dict.fromkeys(solids, 0.0)
    whole = sum(n)
    for _ in range(60):
        change = 0.0
        for i in solids:
            others = [x - frozen.get(k, 0.0) for k, x in enumerate(n)]

            def excess(s: float, i: int = i, others: list[float] = others) -> float:
                trial = list(others)
                trial[i] = n[i] - s
                return _excess(fluid, trial, i, T, P)

            new = 0.0
            if n[i] > 0 and T < fluid.melts_at(i) and excess(0.0) > 0:
                most = n[i] * (1 - 1e-9)
                if sum(others) - others[i] < 1e-6 * whole:
                    raise Problem("solid_everything", name=fluid.names[i])
                new = most if excess(most) > 0 else float(brentq(excess, 0.0, most, xtol=1e-13 * whole, rtol=1e-13))
            change = max(change, abs(new - frozen[i]))
            frozen[i] = new
        if change <= 1e-11 * whole or len(solids) == 1:
            break
    else:
        raise Problem("calculation_failed", detail="solid balance")
    left = [x - frozen.get(k, 0.0) for k, x in enumerate(n)]
    res = fluid.flash(left, T, P)
    H = sum(left) * float(res.H()) + sum(s * fluid.solid(i, T, P)[1] for i, s in frozen.items() if s > 0)
    return Result(T, P, {i: s for i, s in frozen.items() if s > 0}, res, left, H)


def freezing_point(fluid: Fluid, n: list[float], index: int, P: float, low: float) -> float | None:
    """Highest temperature at which the solid is in equilibrium with the whole mixture; None if it does not freeze above `low`."""
    if n[index] <= 0:
        return None
    high = fluid.melts_at(index)
    if _excess(fluid, n, index, high, P) > 0:
        raise Problem("solid_everything", name=fluid.names[index])
    step = 5.0
    T = high
    while T > low:
        lower = max(T - step, low)
        if _excess(fluid, n, index, lower, P) > 0:
            return float(brentq(lambda t: _excess(fluid, n, index, t, P), lower, T, xtol=1e-7))
        T = lower
    return None


def _name(doc: dict[str, Any], cid: str) -> str:
    return next((c.get("name") or cid for c in doc.get("components", []) if c["id"] == cid), cid)


def solid_flash(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    from ..adapters.reference import EOS_PACKAGES

    known(request, ("stream", "solids", "given", "temperature", "duty", "pressure"))
    state = ((doc.get("results") or {}).get("streams") or {}).get(request.get("stream"))
    if not state or not state.get("mole_fractions"):
        raise Problem("solve_first")
    th = thermo_of(doc)
    if getattr(th, "package", "") not in ("PR", "SRK", "PRSV", "PSRK", "IDEAL", "NRTL", "WILSON", "UNIQUAC", "UNIFAC") or not hasattr(th.flasher, "liquids") or not th.flasher.liquids:
        raise Problem("solid_package")
    fluid = Fluid(th, doc)
    flow = float(state["molar_flow"]["value"])
    n = [z * flow for z in mole_fractions(th, state)]
    dry_ice = [i for i, c in enumerate(th.cas) if c == CO2 and n[i] > 0]
    if choice(request, "solids", ("co2", "all"), "co2") == "co2":
        solids = dry_ice
        if not solids:
            raise Problem("solid_no_co2")
    else:
        solids = [i for i, x in enumerate(n) if x > 0 and (th.cas[i] == CO2 or (th.constants.Tms[i] and th.constants.Hfus_Tms[i]))]
    if dry_ice and th.package not in EOS_PACKAGES:
        raise Problem("solid_package")
    P = number(request, "pressure", float(state["pressure"]["value"]))
    T_in, P_in = (float(state[k]["value"]) for k in ("temperature", "pressure"))
    least = max([T_LOW if i in dry_ice else 0.5 * fluid.melts_at(i) for i in solids] + [60.0])
    H_in = flash(fluid, n, solids, T_in, P_in).enthalpy if T_in >= least else None
    if choice(request, "given", ("temperature", "duty"), "temperature") == "temperature":
        T = number(request, "temperature", low=least, high=2000.0, closed=True)
        found = flash(fluid, n, solids, T, P)
    else:
        if H_in is None:
            raise Problem("out_of_range", spec="temperature", min=least, max=None)
        wanted = H_in + number(request, "duty", low=-math.inf)

        def miss(t: float) -> float:
            return flash(fluid, n, solids, t, P).enthalpy - wanted

        high = max(T_in, 300.0)
        while miss(high) < 0:
            high += 100.0
            if high > 1500:
                raise Problem("calculation_failed", detail="heat balance")
        if miss(least) > 0:
            raise Problem("solid_too_cold", low=round(least, 1))
        found = flash(fluid, n, solids, float(brentq(miss, least, high, xtol=1e-9)), P)
    issues = []
    starts = {i: freezing_point(fluid, n, i, P, least) for i in solids}
    first = max((t for t in starts.values() if t is not None), default=None)
    res = found.fluid
    beta = float(res.VF) if res.VF is not None else float(res.phase == "V")
    rest = sum(found.left)
    amounts = {"solid_flow": sum(found.solids.values()), "gas_flow": rest * beta, "liquid_flow": rest * (1 - beta)}
    values = {"end_temperature": q(found.T, "K"), **{k: q(v, "mol/s") for k, v in amounts.items()}, "solid_share": q(amounts["solid_flow"] / flow, "1")}
    if H_in is not None:
        values["heat"] = q(found.enthalpy - H_in, "W")
    if first is not None:
        values["first_solid"] = q(first, "K")
        values["margin"] = q(found.T - first, "K")
    else:
        issues.append(note("solid_none", low=round(least, 1)))
    if found.solids:
        issues.append(warning("solid_forms"))
    if any(i not in dry_ice for i in found.solids):
        issues.append(note("solid_fusion_data"))
    zero = [0.0] * len(n)
    gas = list(res.gas.zs) if beta > 0 and res.gas else zero
    liquid = list(res.liquid0.zs) if beta < 1 and res.liquid0 else zero
    rows = [[_name(doc, cid), n[i], amounts["gas_flow"] * gas[i], amounts["liquid_flow"] * liquid[i], found.solids.get(i, 0.0), starts.get(i)] for i, cid in enumerate(th.ids)]
    # Freezing line of the first solid over the pressure.
    lead = max((i for i, t in starts.items() if t is not None), key=lambda i: starts[i], default=None)
    columns = None
    if lead is not None:
        grid = [P * 10 ** (-1 + 1.5 * k / 15) for k in range(16)]
        line: list[float | None] = []
        for p in grid:
            try:
                line.append(freezing_point(fluid, n, lead, p, least))
            except (Problem, ArithmeticError, ValueError):
                line.append(None)
        columns = {"line_pressure": {"unit": "Pa", "values": grid}, "freezing_line": {"unit": "K", "values": line}}
    return answer(values, issues, columns=columns, tables={"phases": {"columns": [{"key": "component", "unit": "name"}, {"key": "feed", "unit": "mol/s"}, {"key": "in_gas", "unit": "mol/s"},
                  {"key": "in_liquid", "unit": "mol/s"}, {"key": "in_solid", "unit": "mol/s"}, {"key": "freezes_at", "unit": "K"}], "rows": rows}})
