"""Phase equilibrium and enthalpy from different models (T343), K-values given by the user (T339–T341) and the
Grayson–Streed correlation (T332).

`SplitPhase` is one phase whose fugacities come from one model and whose enthalpy, entropy, heat capacity and
volume come from another. Both count from the same zero, the ideal gas of each component at 25 °C and 1 atm, so
streams keep their energy balance whatever pair is chosen. Such a pair does not satisfy ΔH = −R T² ∂ln K/∂T
exactly; that is the price of the choice and the reason why each method uses its own enthalpy unless asked.

Given K-values are functions of temperature at one pressure P0. At another pressure K = K0 P0 / P, as in Raoult's
law, so the data should come from pressures near those of the process.
"""

from __future__ import annotations

import math
from typing import Any, Callable

from thermo.phases import IdealGas
from thermo.phases.phase import IdealGasDeparturePhase

R = 8.31446261815324
LogFugacity = Callable[[float, float, list[float]], list[float]]  # T, P, x → ln φ_i


class SplitPhase(IdealGasDeparturePhase):
    ideal_gas_basis = True
    pure_references = ("HeatCapacityGases",)
    model_attributes = ("Hfs", "Gfs", "Sfs", "equilibrium", "liquid") + pure_references

    def __init__(self, equilibrium: LogFugacity, caloric: Any, HeatCapacityGases: list[Any], *, liquid: bool, one_equation: bool, T: float = 298.15,
                 P: float = 101325.0, zs: list[float] | None = None) -> None:
        self.equilibrium, self.caloric, self.HeatCapacityGases, self.liquid = equilibrium, caloric, HeatCapacityGases, liquid
        self.ideal = IdealGas(HeatCapacityGases=HeatCapacityGases)
        # With one equation of state for both phases a single phase is named by the density or derivatives of the caloric one; otherwise the model names it.
        self.one_equation = one_equation
        self.twins: Callable[[float, float, list[float]], Any] | None = None  # see `single_root`
        self.N = len(HeatCapacityGases)
        self.vectorized = False
        self.Hfs = self.Gfs = self.Sfs = None
        self._set(T, P, zs or [1.0 / self.N] * self.N)

    def _set(self, T: float, P: float, zs: list[float]) -> None:
        self.T, self.P, self.zs = T, P, zs
        self._lnphis: list[float] | None = None
        self._state: Any = None

    def to_TP_zs(self, T: float, P: float, zs: list[float]) -> "SplitPhase":
        new = self.__class__.__new__(self.__class__)
        for name in ("equilibrium", "caloric", "HeatCapacityGases", "liquid", "ideal", "one_equation", "twins", "N", "vectorized", "Hfs", "Gfs", "Sfs"):
            setattr(new, name, getattr(self, name))
        new._set(T, P, zs)
        return new

    def to(self, zs: list[float], T: float | None = None, P: float | None = None, V: float | None = None) -> "SplitPhase":
        if T is None or P is None:
            found = self.caloric.to(zs=zs, **{k: v for k, v in (("T", T), ("P", P), ("V", V)) if v is not None})
            T, P = found.T, found.P
        return self.to_TP_zs(T, P, zs)

    @property
    def force_phase(self) -> str | None:
        if not self.one_equation:
            return "l" if self.liquid else "g"
        found = self.twins(self.T, self.P, self.zs) if self.twins else None
        return found[0] if found else getattr(self._at(), "force_phase", None)

    # --- equilibrium
    def lnphis(self) -> list[float]:
        if self._lnphis is None:
            self._lnphis = list(self.equilibrium(self.T, self.P, self.zs))
        return self._lnphis

    lnphis_G_min = lnphis

    def lnphi(self) -> float:
        return sum(z * v for z, v in zip(self.zs, self.lnphis()))

    def lnphis_at_zs(self, zs: list[float], most_stable: bool = False) -> list[float]:
        return list(self.equilibrium(self.T, self.P, zs))

    def _slope(self, name: str, h: float) -> list[float]:
        points = {k: getattr(self, k) for k in ("T", "P")}
        high, low = (self.equilibrium(**{**points, name: points[name] + s * h}, zs=self.zs) for s in (1, -1))
        return [(a - b) / (2 * h) for a, b in zip(high, low)]

    def dlnphis_dT(self) -> list[float]:
        return self._slope("T", 1e-4 * self.T)

    def dlnphis_dP(self) -> list[float]:
        return self._slope("P", 1e-4 * self.P)

    def G(self) -> float:
        """Decides which of two phases is stable, so it belongs to the equilibrium model."""
        return self.ideal.to(T=self.T, P=self.P, zs=self.zs).G() + R * self.T * self.lnphi()

    def G_dep(self) -> float:
        return R * self.T * self.lnphi()

    # --- everything else
    def _at(self) -> Any:
        if self._state is None:
            found = self.twins(self.T, self.P, self.zs) if self.twins else None
            self._state = (found[1] if found else self.caloric).to(T=self.T, P=self.P, zs=self.zs)
        return self._state

    def H(self) -> float:
        return self._at().H()

    def S(self) -> float:
        return self._at().S()

    def Cp(self) -> float:
        return self._at().Cp()

    dH_dT = dH_dT_P = Cp

    def dS_dT(self) -> float:
        return self.Cp() / self.T

    dS_dT_P = dS_dT

    def V(self) -> float:
        return self._at().V()

    def dP_dV(self) -> float:
        return self._at().dP_dV()

    def dP_dT(self) -> float:
        return self._at().dP_dT()

    def d2P_dV2(self) -> float:
        return self._at().d2P_dV2()

    def d2P_dTdV(self) -> float:
        return self._at().d2P_dTdV()

    def d2P_dT2(self) -> float:
        return self._at().d2P_dT2()

    def H_dep(self) -> float:
        return self.H() - self.ideal.to(T=self.T, P=self.P, zs=self.zs).H()

    def S_dep(self) -> float:
        return self.S() - self.ideal.to(T=self.T, P=self.P, zs=self.zs).S()


def of_phase(phase: Any) -> LogFugacity:
    def logs(T: float, P: float, zs: list[float]) -> list[float]:
        return phase.to(T=T, P=P, zs=zs).lnphis()
    logs.phase = phase  # type: ignore[attr-defined]
    return logs


def single_root(gas: LogFugacity, liquid: LogFugacity, calorics: tuple[Any, Any], Tcs: list[float], Vcs: list[float]) -> Any:
    """For one equation of state in both phases: (name, model of the enthalpy) where the equation has only one density.

    There "gas" and "liquid" are the same state with the same fugacities, and the flash may return either. The enthalpy
    must then come from the phase that it is, not from the one that was asked for. It is a liquid below the critical
    temperature and volume (mole-fraction averages)."""
    phases = [getattr(f, "phase", None) for f in (gas, liquid)]
    if None in phases:
        return None

    def find(T: float, P: float, zs: list[float]) -> tuple[str, Any] | None:
        V, dense = (p.to(T=T, P=P, zs=zs).V() for p in phases)
        if abs(V / dense - 1) > 1e-6:
            return None
        cold = T < sum(z * c for z, c in zip(zs, Tcs)) and V < sum(z * c for z, c in zip(zs, Vcs))
        return ("l", calorics[1]) if cold else ("g", calorics[0])
    return find


# ---------------------------------------------------------------------- K-values given by the user

COEFFICIENTS = ("a", "b", "c", "d", "e")


class KCurve:
    """ln K of one component at the pressure P0, from coefficients or from a table."""

    def __init__(self, row: Any) -> None:
        self.P0 = row.pressure
        points = sorted((p.temperature, p.k) for p in row.points or [])
        if points:
            self.T_min, self.T_max = points[0][0], points[-1][0]
            self._nodes = [(1 / T, math.log(K)) for T, K in points]
        else:
            self.T_min, self.T_max = row.t_min or 0.0, row.t_max or math.inf
            self._nodes = None
            self._terms = row.coefficients or [0.0]

    def ln_k(self, T: float) -> float:
        """Table: straight lines of ln K over 1/T, the two outer ones continued. Equation: A + B/T + C ln T + D T + E T²."""
        if self._nodes is None:
            return sum(c * f for c, f in zip(self._terms, (1.0, 1 / T, math.log(T), T, T * T)))
        nodes, x = self._nodes, 1 / T
        k = next((k for k in range(1, len(nodes) - 1) if x >= nodes[k][0]), len(nodes) - 1)  # 1/T falls along the table
        (x1, y1), (x2, y2) = nodes[k - 1], nodes[k]
        return y1 + (y2 - y1) * (x - x1) / (x2 - x1)

    def covers(self, T: float) -> bool:
        return self.T_min - 1e-6 <= T <= self.T_max + 1e-6


def given_k(curves: list[KCurve | None], vapor_pressures: list[Any]) -> LogFugacity:
    """ln φ of the liquid, so that K = φ_L / φ_V with an ideal gas; Raoult's law for components without an entry."""
    def logs(T: float, P: float, zs: list[float]) -> list[float]:
        return [math.log(vapor.T_dependent_property(T) / P) if curve is None else curve.ln_k(T) + math.log(curve.P0 / P)
                for curve, vapor in zip(curves, vapor_pressures)]
    return logs


# ---------------------------------------------------------------------- Grayson–Streed

HYDROGEN, METHANE = "1333-74-0", "74-82-8"
_SPECIAL = {HYDROGEN: "hydrogen_coeffs", METHANE: "methane_coeffs"}


# δ in (cal/cm³)^½ and V in cm³/mol of Chao and Seader, as printed in J. W. Huggins, Three-phase equilibrium calculations
# using modified Chao-Seader procedures (M.Sc. thesis, Oklahoma State University, 1977), table VI. For the gases these
# are fitted values, which no data bank can replace.
_SOLUBILITY = {HYDROGEN: (3.25, 31.0), METHANE: (5.68, 52.0), "74-84-0": (6.05, 68.0), "74-98-6": (6.40, 84.0), "75-28-5": (6.73, 105.5),
               "106-97-8": (6.73, 101.4), "109-66-0": (7.02, 116.1), "110-54-3": (7.27, 131.6)}
_LIQUID_ABOVE = 350.0  # critical temperature, K, from which the liquid at 25 °C of the data bank serves


def solubility(constants: Any, props: Any) -> list[tuple[float, float]]:
    """V (m³/mol) and δ (Pa^½) per component."""
    out = []
    for name, cas, Tc, volume, heat in zip(constants.names, constants.CASs, constants.Tcs, props.VolumeLiquids, props.EnthalpyVaporizations):
        if cas in _SOLUBILITY:
            delta, V = _SOLUBILITY[cas]
            out.append((V * 1e-6, delta * math.sqrt(4.184e6)))
            continue
        V, H = (volume.T_dependent_property(298.15), heat.T_dependent_property(298.15)) if Tc > _LIQUID_ABOVE else (None, None)
        if not V or not H or H <= R * 298.15:
            raise ValueError(f"Grayson–Streed has no solubility parameter for {name}")
        out.append((float(V), math.sqrt((H - R * 298.15) / V)))
    return out


def grayson_streed(constants: Any, solubility: list[tuple[float, float]]) -> LogFugacity:
    """ln (ν_i γ_i) of the liquid: Grayson & Streed, 6th World Petroleum Congress (1963), VII-7, in the form of Chao &
    Seader, AIChE J. 7 (1961) 598. The constants are those of `thermo.phases.petroleum` (MIT licence); γ comes from
    regular solutions. Above the critical temperature the acentric term is 1, that is log ν(1) = 0, as the function
    itself gives at Tr = 1; `thermo` 0.6.1 sets log ν(1) = 1 there, which makes K jump by a factor of up to 3."""
    from thermo.phases.petroleum import GraysonStreed

    simple = GraysonStreed.simple_coeffs
    sets = [getattr(GraysonStreed, _SPECIAL[c]) if c in _SPECIAL else simple for c in constants.CASs]
    volumes, deltas = zip(*solubility)

    def logs(T: float, P: float, zs: list[float]) -> list[float]:
        total = sum(z * v for z, v in zip(zs, volumes))
        mean = sum(z * v * d for z, v, d in zip(zs, volumes, deltas)) / total
        out = []
        for i, (Tc, Pc, omega, cas) in enumerate(zip(constants.Tcs, constants.Pcs, constants.omegas, constants.CASs)):
            t, p = T / Tc, P / Pc
            A = sets[i]
            value = (A[0] + A[1] / t + A[2] * t + A[3] * t**2 + A[4] * t**3 + (A[5] + A[6] * t + A[7] * t**2) * p
                     + (A[8] + A[9] * t) * p**2 - math.log10(p))
            if cas not in _SPECIAL and t < 1:
                value += omega * (-4.23893 + 8.65808 * t - 1.2206 / t - 3.15224 * t**3 - 0.025 * (p - 0.6))
            out.append(value * math.log(10) + volumes[i] * (deltas[i] - mean) ** 2 / (R * T))
        return out
    return logs
