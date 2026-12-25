"""Where hydrate forms from a gas of several components and liquid water or ice (T355, T1302), SI units.

Van der Waals and Platteeuw: hydrate is stable where the water in its cages has a lower chemical potential than water outside,

    Σ_c ν_c ln(1 + Σ_i C_ci f_i)  >  Δμ_w(T, P)/RT − ln a_w

- Langmuir constants C = (A/T) exp(B/T) and the differences between the empty lattice and liquid water (structures I and II): read from NeqSim (`COMP.csv`,
  `ComponentHydratePVTsim.java`; Apache-2.0, (c) Equinor and contributors). They are usually credited to Munck, Skjold-Jørgensen and Rasmussen (1988), a paper
  that was not opened here; the tests compare the result with measurements.
- Fugacities f of the dry gas: Soave–Redlich–Kwong with the k_ij of the engine, with which the constants meet the measurements better than with Peng–Robinson.
- Activity of the water: the gas dissolved in it (Henry's constants of the engine) and, if given, that of water with salt, alcohol or glycol.
- Ice: where the activity of the water would be higher than that of ice, the water freezes, and a_w is that of ice. ln a_ice follows from the heat of
  fusion, the heat capacities and the volumes of water and ice at 273.15 K (IAPWS R6-95 and R10-06). Nothing was fitted to measurements beside ice.

There is always enough water, and the composition of the gas is that beside the hydrate. In a closed vessel the hydrate and the water take up carbon
dioxide and hydrogen sulfide first; the gas that is left then differs from the feed. Range: 190.15 to 298.15 K, up to 40 MPa. No structure H, no
kinetics: below the ice point hydrate can take days to form, and decomposing hydrate can last because ice covers it. Components that enter no cage count as inert gas. n-Butane enters cages only beside a smaller former.
"""

from __future__ import annotations

import math
from typing import Any

from scipy.optimize import brentq

from ..adapters import henry
from .core import Problem, answer, known, note, number, optional, q, warning
from .solved import mole_fractions, thermo_of

R = 8.31446261815324
WATER = "7732-18-5"
T0 = 273.15
T_RANGE, P_RANGE = (190.15, 298.15), (1e4, 40e6)
_LINE_START = 233.15  # K, of the diagram

#: A (K/bar) and B (K) for the small and the large cage of structure I, then of structure II.
LANGMUIR = {
    "74-82-8": (0.04792, 1594.0, 0.01244, 2952.0, 0.002317, 2777.0, 1.076, 1323.0),
    "74-84-0": (0.0, 0.0, 0.002999, 3861.0, 0.0, 0.0, 0.007362, 4000.0),
    "74-98-6": (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.008264, 4521.0),
    "75-28-5": (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.08189, 4013.0),
    "106-97-8": (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.001262, 4580.0),
    "7727-37-9": (0.0528, 932.3, 0.03415, 2240.0, 0.007507, 2004.0, 0.09477, 1596.0),
    "124-38-9": (4.856e-11, 7470.0, 0.09862, 2617.0, 6.082e-05, 3691.0, 0.1683, 2591.0),
    "7783-06-4": (0.009928, 2999.0, 0.01613, 3737.0, 0.0002684, 4242.0, 0.8553, 2325.0),
}
#: Δμ (J/mol) and Δh (J/mol) at 273.15 K, Δv (m³/mol), and small and large cages per molecule of water.
STRUCTURES = {"I": (1264.0, -4858.0, 4.6e-6, 1 / 23, 3 / 23), "II": (883.0, -5201.0, 5.0e-6, 2 / 17, 1 / 17)}
DELTA_CP = -39.16  # J/(mol K)
_V_GAS_IN_WATER = 3.5e-5  # m³/mol, partial volume of a dissolved gas
#: Water less ice at 273.15 K and 1 atm: heat of fusion (J/mol), heat capacity (J/(mol K)); volume of ice less water (m³/mol).
FUSION, CP_FUSION, V_ICE_LESS_WATER = 6007.0, 38.24, 1.634e-6


def ln_ice_activity(T: float, P: float) -> float:
    """ln of the activity of water in a solution beside ice; positive where pure water does not freeze."""
    return (-(FUSION - CP_FUSION * T0) / R * (1 / T - 1 / T0) - CP_FUSION / R * math.log(T0 / T)) + V_ICE_LESS_WATER * (P - 101325.0) / (R * T)


class Hydrate:
    """Formers of a dry gas `zs` whose components are those of `th` (SRK)."""

    def __init__(self, th: Any, zs: list[float], water_activity: float = 1.0) -> None:
        self.th, self.zs, self.activity = th, zs, water_activity
        self.henry = [found.coefficients if (found := henry.henry(c, WATER) if c else None) else None for c in th.cas]

    def fugacities(self, T: float, P: float) -> list[float]:
        try:
            state = self.th.flash_raw(self.zs, T=T, P=P)
        except Exception as exc:  # noqa: BLE001 — the property library raises many kinds
            raise Problem("diagram_no_equilibrium") from exc
        phase = state.gas or state.liquid0
        return [float(f) for f in phase.fugacities()] if len(self.zs) > 1 else [float(phase.fugacity())]

    def excess(self, T: float, P: float) -> dict[str, float]:
        """ln of the driving force for each structure; positive where hydrate is stable."""
        f = self.fugacities(T, P)
        dissolved = sum(v / math.exp(c[0] + c[1] / T + c[2] * math.log(T) + c[3] * T + _V_GAS_IN_WATER * P / (R * T)) for v, c in zip(f, self.henry) if c)
        ln_a = min(math.log(self.activity) + math.log(max(1 - dissolved, 0.5)), ln_ice_activity(T, P))
        out, cages = {}, self._cages(f, T)
        for k, (name, (mu, h, v, small, large)) in enumerate(STRUCTURES.items()):
            delta = (mu / (R * T0) + (h - DELTA_CP * T0) / R * (1 / T - 1 / T0) - DELTA_CP / R * math.log(T / T0) + v * P / (R * T))
            out[name] = small * math.log1p(cages[k][0]) + large * math.log1p(cages[k][1]) - delta + ln_a
        return out

    def ice(self, T: float, P: float) -> bool:
        """Whether the water beside the gas is ice (gas in the water neglected)."""
        return ln_ice_activity(T, P) < math.log(self.activity)

    def hydration_number(self, T: float, P: float, structure: str) -> float:
        """Molecules of water per molecule of gas in the hydrate."""
        k = list(STRUCTURES).index(structure)
        filled = 0.0
        for share, cage in zip(STRUCTURES[structure][3:], self._cages(self.fugacities(T, P), T)[k]):
            filled += share * cage / (1 + cage)
        return 1 / filled

    def _cages(self, f: list[float], T: float) -> list[tuple[float, float]]:
        """Σ C f of the small and the large cage, for each structure."""
        def filling(j: int) -> float:
            return sum(LANGMUIR[c][j] / T * math.exp(LANGMUIR[c][j + 1] / T) * x / 1e5 for c, x in zip(self.th.cas, f) if c in LANGMUIR)
        return [(filling(0), filling(2)), (filling(4), filling(6))]

    def best(self, T: float, P: float) -> float:
        return max(self.excess(T, P).values())

    def structure(self, T: float, P: float) -> str:
        found = self.excess(T, P)
        return max(found, key=lambda name: found[name])

    def pressure(self, T: float) -> float | None:
        """Lowest pressure at which hydrate is stable; None if there is none in the range."""
        low, top = math.log(P_RANGE[0]), math.log(P_RANGE[1])
        if self.best(T, P_RANGE[0]) > 0:
            return None
        while low < top:
            high = min(low + 0.25, top)
            if self.best(T, math.exp(high)) > 0:
                return math.exp(brentq(lambda p: self.best(T, math.exp(p)), low, high, xtol=1e-10))
            low = high
        return None

    def temperature(self, P: float) -> float | None:
        """Highest temperature at which hydrate is stable at P; None outside the range."""
        high = T_RANGE[1]
        while high > T_RANGE[0]:
            low = max(high - 2.5, T_RANGE[0])
            if self.best(high, P) > 0:
                return None
            if self.best(low, P) > 0:
                return float(brentq(lambda T: self.best(T, P), low, high, xtol=1e-8))
            high = low
        return None


def dry_gas(doc: dict[str, Any], state: dict[str, Any]) -> tuple[Any, list[float]]:
    """SRK for the components of the stream without water."""
    kept = [c for c in doc.get("components", []) if c.get("cas") != WATER and (state["mole_fractions"].get(c["id"]) or 0) > 1e-9]
    if not any(c.get("cas") in LANGMUIR for c in kept):
        raise Problem("hydrate_no_former")
    th = thermo_of({"components": kept, "thermo": {"package": "SRK"}})
    return th, mole_fractions(th, state)


def gas_hydrate(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    known(request, ("stream", "temperature", "pressure", "water_activity"))
    state = ((doc.get("results") or {}).get("streams") or {}).get(request.get("stream"))
    if not state or not state.get("mole_fractions"):
        raise Problem("solve_first")
    model = Hydrate(*dry_gas(doc, state), number(request, "water_activity", 1.0, low=0.5, high=1.0))
    T = optional(request, "temperature", low=T_RANGE[0], high=T_RANGE[1], closed=True)
    P = number(request, "pressure", float(state["pressure"]["value"]), low=P_RANGE[0], high=P_RANGE[1], closed=True)
    T_in = float(state["temperature"]["value"]) if T is None else T
    values: dict[str, Any] = {}
    issues = []
    limit = model.temperature(P)
    if T_RANGE[0] <= T_in <= T_RANGE[1]:
        if (p := model.pressure(T_in)) is not None:
            values["hydrate_pressure"] = q(p, "Pa")
        issues.append(warning("hydrate_stable") if model.best(T_in, P) > 0 else note("hydrate_free"))
    elif T_in > T_RANGE[1] and limit is not None:
        issues.append(note("hydrate_free"))
    if limit is not None:
        values["hydrate_temperature"] = q(limit, "K")
        values["margin"] = q(T_in - limit, "K")
        kind = model.structure(limit, P)
        values["structure"] = q(1 if kind == "I" else 2, "1")
        values["hydration_number"] = q(model.hydration_number(limit, P, kind), "1")
    else:
        issues.append(note("hydrate_outside"))
    if T_in >= T_RANGE[0] and model.ice(T_in, P):
        issues.append(note("hydrate_ice"))
    inert = [c for c in model.th.cas if c not in LANGMUIR]
    if inert:
        names = {c.get("cas"): c.get("name") or c["id"] for c in doc.get("components", [])}
        issues.append(note("hydrate_inert", components=", ".join(names.get(c, str(c)) for c in inert)))
    line = [(t, p) for k in range(27) if (p := model.pressure(t := _LINE_START + (T_RANGE[1] - _LINE_START) * k / 26)) is not None]
    columns = {"line_temperature": {"unit": "K", "values": [t for t, _ in line]}, "boundary": {"unit": "Pa", "values": [p for _, p in line]}} if len(line) > 1 else None
    return answer(values, issues, columns=columns)
