"""Vapour, up to two liquids and pure solids in equilibrium (T356 dry ice, T357, T358), SI units.

`solid_flash` cools or heats a stream to a temperature, or by a duty, and gives how much of the chosen components freezes, the gas and the liquids that stay,
and the heat; it also gives the temperature at which the first solid appears.

A solid is one pure component. It is present if its fugacity in the fluid would be higher than that of the solid; the amount that freezes makes both equal.
All phases are found together (`adapters/phase_split.py`, `with_solids`). Where the heat jumps at one temperature, as for two components at a eutectic or
where a solid, two liquids and gas meet, the answer is the mixture of both ends of the jump that has the heat asked for.
Fluid: the property method of the flowsheet. Material closes for every component and the heat includes the heat of the phase change.

Carbon dioxide: f = p_sub φ(T, p_sub) exp(v (P − p_sub)/RT). Sublimation pressure from R. Span and W. Wagner, J. Phys. Chem. Ref. Data 25 (1996) 1509,
equation 3.12, fitted to data from 154 K to the triple point at 216.592 K. Below 154 K it falls behind the measurements, by 8 % at 124 K and 19 % at 112 K:
there the shape of the polynomial of N. Fray and B. Schmitt, Planet. Space Sci. 57 (2009) 2053 (40 to 194.7 K) is used, joined at 154 K. Density of dry ice 1563 kg/m³ (Particle Data Group, Atomic and nuclear properties).
Heat of sublimation: Clapeyron's equation with the same pressure curve.

Other components: ln(f_solid/f_liquid) = −Δh_fus/R (1/T − 1/T_m), from the melting point and heat of fusion of the property data, with equal heat capacities
of liquid and solid. Pure solids only: no mixed crystals, hydrates or compounds.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from ..adapters.phase_split import NotSettled, Part, with_solids
from .core import Problem, answer, choice, known, note, number, q, warning
from .solved import mole_fractions, thermo_of

R = 8.314462618
CO2 = "124-38-9"
T_TRIPLE, P_TRIPLE = 216.592, 517950.0
T_LOW = 90.0  # methane, the solvent of interest, freezes at 90.7 K
T_JOIN = 154.0
_COLD = (-2571.0, -7.781e4, 4.325e6, -1.207e8, 1.350e9)  # ln p = constant + Σ A_i / T^i
V_DRY_ICE = 0.0440095 / 1563.0


def sublimation_pressure(T: float) -> float:
    if T < T_JOIN:
        return sublimation_pressure(T_JOIN) * math.exp(sum(a * (T**-i - T_JOIN**-i) for i, a in enumerate(_COLD, 1)))
    d = 1 - T / T_TRIPLE
    return P_TRIPLE * math.exp(T_TRIPLE / T * (-14.740846 * d + 2.4327015 * d**1.9 - 5.3061778 * d**2.9))


def _slope(T: float) -> float:
    """d ln p_sub / dT."""
    if T < T_JOIN:
        return -sum(i * a * T ** (-i - 1) for i, a in enumerate(_COLD, 1))
    d = 1 - T / T_TRIPLE
    inner = -14.740846 * d + 2.4327015 * d**1.9 - 5.3061778 * d**2.9
    return -T_TRIPLE / T**2 * inner - (-14.740846 + 1.9 * 2.4327015 * d**0.9 - 2.9 * 5.3061778 * d**1.9) / T


class Fluid:
    """The fluid phases of `n` moles, and pure phases for the solids."""

    def __init__(self, th: Any, doc: dict[str, Any] | None = None) -> None:
        self.th, self.pure = th, {}
        self.names = [_name(doc or {}, cid) for cid in th.ids]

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
    solids: dict[int, float]  # mol
    gas: Part | None  # amounts in mol
    liquids: list[Part]  # the lighter one first
    enthalpy: float  # J

    @property
    def fluids(self) -> list[Part]:
        return [*([self.gas] if self.gas else []), *self.liquids]


def _equilibrium(fluid: Fluid, n: list[float], solids: list[int], T: float, P: float) -> tuple[list[Part], dict[int, float], dict[int, float]]:
    total, flasher = sum(n), fluid.th.flasher
    limits = {i: math.log(fluid.solid(i, T, P)[0] / P) for i in solids if n[i] > 0 and T < fluid.melts_at(i)}
    try:
        return with_solids(flasher.gas, flasher.liquids[0], [x / total for x in n], T, P, limits)
    except (NotSettled, ArithmeticError, ValueError) as exc:
        raise Problem("diagram_no_equilibrium") from exc


def _excess(fluid: Fluid, n: list[float], index: int, T: float, P: float) -> float:
    """ln of the fugacity in the fluid over that of the solid; positive if some of it freezes."""
    return _equilibrium(fluid, n, [], T, P)[2][index] - math.log(fluid.solid(index, T, P)[0] / P)


def flash(fluid: Fluid, n: list[float], solids: list[int], T: float, P: float) -> Result:
    """Amounts n (mol) at T and P."""
    whole = sum(n)
    parts, frozen, _ = _equilibrium(fluid, n, solids, T, P)
    for part in parts:
        part.amount *= whole
    return _result(fluid, T, P, {i: s * whole for i, s in frozen.items()}, parts)


def _result(fluid: Fluid, T: float, P: float, frozen: dict[int, float], parts: list[Part]) -> Result:
    H = sum(p.amount * float(p.phase.H()) for p in parts) + sum(s * fluid.solid(i, T, P)[1] for i, s in frozen.items())
    masses = [float(w) for w in fluid.th.constants.MWs]
    liquids = sorted((p for p in parts if not p.gas), key=lambda p: sum(x * w for x, w in zip(p.xs, masses)) / float(p.phase.V()))
    return Result(T, P, frozen, next((p for p in parts if p.gas), None), liquids, H)


def _between(fluid: Fluid, low: Result, high: Result, share: float) -> Result:
    """The mixture of two states at (nearly) one temperature; phases of one kind that are alike are joined."""
    joined: list[Part] = []
    for state, weight in ((low, 1 - share), (high, share)):
        for p in state.fluids:
            alike = next((k for k, o in enumerate(joined) if o.gas == p.gas and max(abs(x - y) for x, y in zip(o.xs, p.xs)) < 1e-3), None)
            if alike is None:
                joined.append(Part(p.gas, weight * p.amount, p.xs, p.phase))
            else:
                other = joined[alike]
                total = other.amount + weight * p.amount
                xs = [(other.amount * x + weight * p.amount * y) / total for x, y in zip(other.xs, p.xs)]
                joined[alike] = Part(p.gas, total, xs, p.phase.to(T=high.T, P=high.P, zs=xs))
    frozen = {i: (1 - share) * low.solids.get(i, 0.0) + share * high.solids.get(i, 0.0) for i in {*low.solids, *high.solids}}
    return _result(fluid, high.T, high.P, frozen, [p for p in joined if p.amount > 0])


def heated(fluid: Fluid, n: list[float], solids: list[int], enthalpy: float, P: float, least: float, start: float) -> Result:
    """The state with the enthalpy (J) asked for."""
    from scipy.optimize import brentq

    ends = [flash(fluid, n, solids, least, P), flash(fluid, n, solids, start, P)]
    if ends[0].enthalpy > enthalpy:
        raise Problem("solid_too_cold", low=round(least, 1))
    while ends[1].enthalpy < enthalpy:
        ends = [ends[1], flash(fluid, n, solids, ends[1].T + 100.0, P)]
        if ends[1].T > 1500:
            raise Problem("calculation_failed", detail="heat balance")

    def miss(T: float) -> float:
        state = next((e for e in ends if e.T == T), None) or flash(fluid, n, solids, T, P)
        off = state.enthalpy - enthalpy
        if off <= 0 and T >= ends[0].T:
            ends[0] = state
        if off >= 0 and T <= ends[1].T:
            ends[1] = state
        return off

    if ends[0].enthalpy < enthalpy < ends[1].enthalpy:
        brentq(miss, ends[0].T, ends[1].T, xtol=1e-9, rtol=1e-14)
    low, high = ends
    gap = high.enthalpy - low.enthalpy
    return low if gap <= 0 else _between(fluid, low, high, (enthalpy - low.enthalpy) / gap)


def freezing_point(fluid: Fluid, n: list[float], index: int, P: float, low: float, within: float = 1e-7) -> float | None:
    """Highest temperature at which the solid is in equilibrium with the whole mixture; None if it does not freeze above `low`.
    Dry ice above the pressure of the triple point melts up to 0.2 K/MPa later than its curve here ends: the end counts."""
    from scipy.optimize import brentq

    if n[index] <= 0:
        return None
    high = fluid.melts_at(index)
    if _excess(fluid, n, index, high, P) > 0:
        return high
    step = 5.0
    T = high
    while T > low:
        lower = max(T - step, low)
        if _excess(fluid, n, index, lower, P) > 0:
            return float(brentq(lambda t: _excess(fluid, n, index, t, P), lower, T, xtol=within))
        T = lower
    return None


def _name(doc: dict[str, Any], cid: str) -> str:
    return next((c.get("name") or cid for c in doc.get("components", []) if c["id"] == cid), cid)


def frozen_components(fluid: Fluid, n: list[float], which: str) -> list[int]:
    """Components that may freeze: "co2" or "all" for which there are data. Problem if the property method has no fugacities for them."""
    from ..adapters.reference import EOS_PACKAGES

    th = fluid.th
    if getattr(th, "package", "") not in ("PR", "SRK", "PRSV", "PSRK", "IDEAL", "NRTL", "WILSON", "UNIQUAC", "UNIFAC") or not hasattr(th.flasher, "liquids") or not th.flasher.liquids:
        raise Problem("solid_package")
    dry_ice = [i for i, c in enumerate(th.cas) if c == CO2 and n[i] > 0]
    if which == "co2":
        solids = dry_ice
        if not solids:
            raise Problem("solid_no_co2")
    else:
        solids = [i for i, x in enumerate(n) if x > 0 and (th.cas[i] == CO2 or (th.constants.Tms[i] and th.constants.Hfus_Tms[i]))]
    if dry_ice and th.package not in EOS_PACKAGES:
        raise Problem("solid_package")
    return solids


def coldest(fluid: Fluid, solids: list[int]) -> float:
    """Temperature down to which the data of the solids are used."""
    return max([T_LOW if fluid.th.cas[i] == CO2 else 0.5 * fluid.melts_at(i) for i in solids] + [60.0])


def solid_flash(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    known(request, ("stream", "solids", "given", "temperature", "duty", "pressure"))
    state = ((doc.get("results") or {}).get("streams") or {}).get(request.get("stream"))
    if not state or not state.get("mole_fractions"):
        raise Problem("solve_first")
    th = thermo_of(doc)
    fluid = Fluid(th, doc)
    flow = float(state["molar_flow"]["value"])
    n = [z * flow for z in mole_fractions(th, state)]
    solids = frozen_components(fluid, n, choice(request, "solids", ("co2", "all"), "co2"))
    P = number(request, "pressure", float(state["pressure"]["value"]))
    T_in, P_in = (float(state[k]["value"]) for k in ("temperature", "pressure"))
    least = coldest(fluid, solids)
    H_in = flash(fluid, n, solids, T_in, P_in).enthalpy if T_in >= least else None
    if choice(request, "given", ("temperature", "duty"), "temperature") == "temperature":
        T = number(request, "temperature", low=least, high=2000.0, closed=True)
        found = flash(fluid, n, solids, T, P)
    else:
        if H_in is None:
            raise Problem("out_of_range", spec="temperature", min=least, max=None)
        found = heated(fluid, n, solids, H_in + number(request, "duty", low=-math.inf), P, least, max(T_in, 300.0))
    issues = []
    starts = {i: freezing_point(fluid, n, i, P, least) for i in solids}
    first = max((t for t in starts.values() if t is not None), default=None)
    first_liquid, second_liquid = (found.liquids[k] if len(found.liquids) > k else None for k in (0, 1))
    amounts = {"solid_flow": sum(found.solids.values()), "gas_flow": found.gas.amount if found.gas else 0.0, "liquid_flow": sum(p.amount for p in found.liquids), "second_liquid_flow": second_liquid.amount if second_liquid else 0.0}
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
    if any(th.cas[i] != CO2 for i in found.solids):
        issues.append(note("solid_fusion_data"))
    if second_liquid:
        issues.append(note("solid_two_liquids"))

    def held(part: Part | None) -> list[float]:
        return [part.amount * x for x in part.xs] if part else [0.0] * len(n)

    gas, light, heavy = held(found.gas), held(first_liquid), held(second_liquid)
    rows = [[_name(doc, cid), n[i], gas[i], light[i], *([heavy[i]] if second_liquid else []), found.solids.get(i, 0.0), starts.get(i)] for i, cid in enumerate(th.ids)]
    # Freezing line of the first solid over the pressure.
    lead = max((i for i, t in starts.items() if t is not None), key=lambda i: starts[i], default=None)
    columns = None
    if lead is not None:
        grid = [P * 10 ** (-1 + 1.5 * k / 12) for k in range(13)]
        line: list[float | None] = []
        for p in grid:
            try:
                line.append(freezing_point(fluid, n, lead, p, least, 1e-2))
            except (Problem, ArithmeticError, ValueError):
                line.append(None)
        columns = {"line_pressure": {"unit": "Pa", "values": grid}, "freezing_line": {"unit": "K", "values": line}}
    return answer(values, issues, columns=columns, tables={"phases": {"columns": [{"key": "component", "unit": "name"}, {"key": "feed", "unit": "mol/s"}, {"key": "in_gas", "unit": "mol/s"},
                  {"key": "in_liquid", "unit": "mol/s"}, *([{"key": "in_second_liquid", "unit": "mol/s"}] if second_liquid else []), {"key": "in_solid", "unit": "mol/s"}, {"key": "freezes_at", "unit": "K"}], "rows": rows}})
