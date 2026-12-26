"""Viscosity, thermal conductivity and compressed-liquid density of pure fluids and mixtures (T374, T375; D662).

`install` puts these mixture models in place of those of `thermo` in a `PropertyCorrelationsPackage`, so that every unit
reads the same values. The pure values stay those of the correlations in use; what changes is mixing and pressure:

Gas viscosity
    Low pressure: Brokaw, NASA TN D-4496 (1968); one component alone keeps its own value. `thermo` hands that equation the
    molecular diameters in place of the polar parameters δ = 1940 μ²/(Vb Tb) (debye, cm³/mol, K), which made mixtures of
    nitrogen and carbon dioxide 4 % too viscous and of hydrogen and carbon dioxide 12 % (T1324). Under pressure the
    residual viscosity of Jossi, Stiel and Thodos, AIChE J. 8 (1962) 59, is added:
    [(μ − μ°) ξ + 1]^(1/4) = 1.0230 + 0.23364 ρr + 0.58533 ρr² − 0.40758 ρr³ + 0.093324 ρr⁴, μ in 1e-7 Pa s,
    ξ = Tc^(1/6) M^(−1/2) Pc^(−2/3) with K, g/mol and atm. For 0.1 < ρr < 3, non-polar gases; below, in
    proportion to ρr.
Gas conductivity
    Low pressure: Wassiljewa's equation with the factors of Lindsay and Bromley, Ind. Eng. Chem. 42 (1950) 1508. Under
    pressure the residual conductivity of Stiel and Thodos, AIChE J. 10 (1964) 26 (`chemicals`), ρr < 2.8.
Dense gas
    ρr = Vc/V with V from the Peng–Robinson equation (k_ij = 0). Mixtures: Tc, Vc and Zc averaged over the mole
    fractions, Pc = Zc R Tc/Vc (Prausnitz and Gunn, AIChE J. 4 (1958) 430).
Liquid conductivity
    One component alone keeps its own value. Two components: Filippov's equation. More:
    k^(−2) = Σ w_i k_i^(−2), by mass (Vredeveld). Pressure on the pure values by DIPPR 9G
    (`chemicals`), as a ratio to the saturated liquid; used directly it takes 2 % off at low pressure.
Liquid viscosity
    ln μ by mole fractions, pressure by Lucas' equation, both of `thermo`. Water keeps its value at low pressure: up to 500 bar
    pressure changes it by 0.1 % at 27 °C, where Lucas' equation adds 9 %.
Surface tension
    The rule of Winterfeld, Scriven and Davis of `thermo`, except for water with alcohols, carboxylic acids or ketones, whose
    molecules gather at the surface: there the equation of Tamura, Kurata and Odani, J. Phys. Chem. 59 (1955) 1180, as given
    by Topping et al., Atmos. Chem. Phys. 7 (2007) 2371, eqs. 3 to 5, and Kleinheins et al., Phys. Chem. Chem. Phys. 25
    (2023) 11055, eqs. 14 and 15. σ^¼ = ψ σw^¼ + (1 − ψ) σo^¼ and
    log10(ψ^q/(1 − ψ)) = log10[(xw Vw)^q/(xo Vo) (xw Vw + xo Vo)^(1−q)] + 0.441 (q/T) (σo Vo^⅔/q − σw Vw^⅔)
    with mN/m and cm³/mol (44.1 with m³/kmol); q is the number of carbon atoms, one less for ketones. Several such
    components count as one, averaged over their mole fractions.
Liquid density under pressure
    COSTALD for compressed liquids (Thomson, Brobst and Hankinson, AIChE J. 28 (1982) 671; `chemicals`) from 10 bar on.
    Below, the effect is under 0.2 % for liquids well below their critical temperature and is left out.
    From 0.95 Tc up, where that equation ends, corresponding states after Lee and Kesler; see `compression`.
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Any

from chemicals.thermal_conductivity import DIPPR9G, Filippov, Lindsay_Bromley, Stiel_Thodos_dense
from chemicals.viscosity import Brokaw
from chemicals.volume import COSTALD_compressed

from .group_models import groups
from .lkp import liquid_volume

R = 8.31446261815324
WATER = "7732-18-5"
P_COMPRESSED = 1e6  # Pa
COSTALD_END = 0.95  # of the critical temperature


def jossi(rho_r: float, M: float, Tc: float, Pc: float) -> float:
    """Residual viscosity μ − μ° of a dense non-polar gas, Pa s; M in g/mol."""
    xi = Tc ** (1 / 6) * M**-0.5 * (Pc / 101325.0) ** (-2 / 3)
    if rho_r < 0.1:  # below its range the equation ends at 1.0230⁴ − 1 for an empty space: a line to zero instead
        return 10 * rho_r * jossi(0.1, M, Tc, Pc)
    root = 1.0230 + rho_r * (0.23364 + rho_r * (0.58533 + rho_r * (-0.40758 + rho_r * 0.093324)))
    return (root**4 - 1) / xi * 1e-7


def gas_volume(T: float, P: float, Tcs: list[float], Pcs: list[float], omegas: list[float], zs: list[float]) -> float:
    """Molar volume of the gas with the Peng–Robinson equation (1976), k_ij = 0."""
    root_a = b = 0.0
    for z, Tc, Pc, w in zip(zs, Tcs, Pcs, omegas):
        if z > 0:
            m = 0.37464 + w * (1.54226 - 0.26992 * w)
            root_a += z * math.sqrt(0.45723553 / Pc) * R * Tc * abs(1 + m * (1 - math.sqrt(T / Tc)))
            b += z * 0.07779607 * R * Tc / Pc
    A, B = root_a**2 * P / (R * T) ** 2, b * P / (R * T)
    c2, c1, c0 = B - 1, A - 3 * B * B - 2 * B, -(A * B - B * B - B**3)
    Z = 1.0 + B
    for _ in range(100):  # from above the largest root: Newton's method falls towards it without crossing
        f, slope = c0 + Z * (c1 + Z * (c2 + Z)), c1 + Z * (2 * c2 + 3 * Z)
        if slope == 0:
            break
        step = f / slope
        Z -= step
        if abs(step) < 1e-10 * Z:
            break
    return max(Z, 1.05 * B) * R * T / P


class _Model:
    def __init__(self, base: Any, constants: Any, props: Any) -> None:
        self.base, self.c, self.props = base, constants, props
        self.polarity: dict[int, tuple[float, float]] = {}

    def __getattr__(self, name: str) -> Any:
        if name.startswith("__") or name in ("base", "c", "props", "polarity"):  # copies ask before the fields exist
            raise AttributeError(name)
        return getattr(self.base, name)

    def __call__(self, T: float, P: float, zs: list[float] | None = None, ws: list[float] | None = None) -> float:
        return self.mixture_property(T, P, zs, ws)

    def mixture_property(self, T: float, P: float, zs: list[float] | None = None, ws: list[float] | None = None) -> Any:
        if zs is None or ws is None:
            return self.base.mixture_property(T, P, zs, ws)
        present = [i for i, z in enumerate(zs) if z > 0]
        return self.value(T, P, zs, ws, present)

    def value(self, T: float, P: float, zs: list[float], ws: list[float], present: list[int]) -> Any:
        raise NotImplementedError

    def _dense(self, T: float, P: float, zs: list[float]) -> tuple[float, float, float, float, float, float]:
        """ρr, M, Tc, Pc, Vc, Zc of the gas."""
        c = self.c
        Tc, Vc, Zc, M = (sum(z * v for z, v in zip(zs, row) if z > 0) for row in (c.Tcs, c.Vcs, c.Zcs, c.MWs))
        return Vc / gas_volume(T, P, c.Tcs, c.Pcs, c.omegas, zs), M, Tc, Zc * R * Tc / Vc, Vc, Zc


class GasViscosity(_Model):
    def value(self, T: float, P: float, zs: list[float], ws: list[float], present: list[int]) -> Any:
        mus = [self.props.ViscosityGases[i].T_dependent_property(T) for i in present]
        if len(present) == 1:
            low = mus[0]
        elif all(mus):
            deltas, energies = zip(*(self._polarity(i) for i in present))
            low = float(Brokaw(T, [zs[i] for i in present], mus, [self.c.MWs[i] for i in present], list(deltas), list(energies)))
        else:
            low = self.base.mixture_property(T, 101325.0, zs, ws)
        rho_r, M, Tc, Pc, *_ = self._dense(T, P, zs)
        return low + jossi(min(rho_r, 3.0), M, Tc, Pc) if low else low

    def _polarity(self, i: int) -> tuple[float, float]:
        """δ and ε/k = 1.15 (1 + 0.85 δ²) Tb of Brokaw; the energy matters only beside a polar component (δ > 0.1)."""
        if i not in self.polarity:
            Tb, dipole = self.c.Tbs[i] or 0.7 * self.c.Tcs[i], self.c.dipoles[i] or 0.0
            volume = self.props.VolumeLiquids[i].T_dependent_property(Tb) if dipole else None
            delta = 1940.0 * dipole**2 / (volume * 1e6 * Tb) if volume else 0.0
            self.polarity[i] = delta, 1.15 * (1 + 0.85 * delta**2) * Tb
        return self.polarity[i]


class GasConductivity(_Model):
    def value(self, T: float, P: float, zs: list[float], ws: list[float], present: list[int]) -> Any:
        ks = [self.props.ThermalConductivityGases[i].T_dependent_property(T) for i in present]
        low = ks[0]
        if len(present) > 1:
            mus = [self.props.ViscosityGases[i].T_dependent_property(T) for i in present]
            low = Lindsay_Bromley(T, [zs[i] for i in present], ks, mus, [self.c.Tbs[i] for i in present], [self.c.MWs[i] for i in present])
        rho_r, M, Tc, Pc, Vc, Zc = self._dense(T, P, zs)
        return float(Stiel_Thodos_dense(T, M, Tc, Pc, Vc, Zc, Vc / min(rho_r, 2.8), low))


class LiquidConductivity(_Model):
    def value(self, T: float, P: float, zs: list[float], ws: list[float], present: list[int]) -> Any:
        ks = [self.props.ThermalConductivityLiquids[i].T_dependent_property(T) * self._pressure(i, T, P) for i in present]
        if len(present) == 1:
            return ks[0]
        if len(present) == 2:
            return float(Filippov([ws[i] for i in present], ks))
        return sum(ws[i] / k**2 for i, k in zip(present, ks)) ** -0.5


    def _pressure(self, i: int, T: float, P: float) -> float:
        """DIPPR 9G as a ratio to the saturated liquid: at low pressure its factor is 0.98, not 1."""
        Tc, Pc = self.c.Tcs[i], self.c.Pcs[i]
        if T >= Tc:
            return 1.0
        start = self.props.VaporPressures[i].T_dependent_property(T) or 0.0
        return DIPPR9G(T, P, Tc, Pc, 1.0) / DIPPR9G(T, start, Tc, Pc, 1.0) if P > start else 1.0


class LiquidViscosity(_Model):
    def value(self, T: float, P: float, zs: list[float], ws: list[float], present: list[int]) -> Any:
        total = 0.0
        for i in present:
            pure = self.props.ViscosityLiquids[i]
            total += zs[i] * math.log(pure.T_dependent_property(T) if self.c.CASs[i] == WATER else pure.TP_dependent_property(T, P))
        return math.exp(total)


def tamura(T: float, xw: float, sw: float, so: float, Vw: float, Vo: float, q: float) -> float:
    """Surface tension of water (mole fraction xw) and an organic component, N/m; volumes in m³/mol."""
    if not 0 < xw < 1:
        return sw if xw >= 1 else so
    w, o = xw * Vw * 1e6, (1 - xw) * Vo * 1e6
    right = (q * math.log10(w) - math.log10(o) + (1 - q) * math.log10(w + o)
             + 441.0 * q / T * (so * (Vo * 1e6) ** (2 / 3) / q - sw * (Vw * 1e6) ** (2 / 3)))
    low, high = -700.0, 40.0  # of u = ln(ψ/(1 − ψ)); the left side rises with it
    for _ in range(70):
        u = 0.5 * (low + high)
        ln_psi, ln_rest = (-math.log1p(math.exp(-u)), -u - math.log1p(math.exp(-u))) if u > 0 else (u - math.log1p(math.exp(u)), -math.log1p(math.exp(u)))
        low, high = (u, high) if (q * ln_psi - ln_rest) / math.log(10) < right else (low, u)
    psi = math.exp(ln_psi)
    return (psi * sw**0.25 + (1 - psi) * so**0.25) ** 4


# UNIFAC groups (number: carbon atoms) of open-chain alcohols, acids and ketones; one polar group per molecule
_ALKYL = {1: 1, 2: 1, 3: 1, 4: 1}
_POLAR = {14: 0, 15: 1, 18: 2, 19: 2, 42: 1, 43: 1}  # OH, CH3OH, CH3CO, CH2CO, COOH, HCOOH
_KETONE = (18, 19)


@lru_cache(maxsize=1024)
def segments(cas: str | None) -> int | None:
    """q of Tamura's equation, or None for a molecule of another kind."""
    found = groups(cas, False) if cas else None
    if not found or set(found) - set(_ALKYL) - set(_POLAR) or sum(n for g, n in found.items() if g in _POLAR) != 1:
        return None
    carbons = sum(n * (_ALKYL | _POLAR)[g] for g, n in found.items())
    return carbons - 1 if any(g in found for g in _KETONE) else carbons


class SurfaceTension(_Model):
    def value(self, T: float, P: float, zs: list[float], ws: list[float], present: list[int]) -> Any:
        water = next((i for i in present if self.c.CASs[i] == WATER), None)
        active = {i: q for i in present if (q := segments(self.c.CASs[i]))}
        rest = 1 - (zs[water] if water is not None else 0.0)
        share = sum(zs[i] for i in active)
        if water is None or not active or share < 0.99 * rest or T >= min(self.c.Tcs[i] for i in active):
            return self.base.mixture_property(T, P, zs, ws)
        sigma, volume = ([row[i].T_dependent_property(T) if i == water or i in active else None for i in range(len(zs))]
                         for row in (self.props.SurfaceTensions, self.props.VolumeLiquids))
        so, Vo, q = (sum(zs[i] * v[i] for i in active) / share for v in (sigma, volume, active))
        return tamura(T, zs[water], sigma[water], so, volume[water], Vo, q)


def install(constants: Any, props: Any) -> None:
    for name, model in (("ViscosityGasMixture", GasViscosity), ("ThermalConductivityGasMixture", GasConductivity),
                        ("ThermalConductivityLiquidMixture", LiquidConductivity), ("ViscosityLiquidMixture", LiquidViscosity),
                        ("SurfaceTensionMixture", SurfaceTension)):
        base = getattr(props, name)
        if not isinstance(base, _Model):
            setattr(props, name, model(base, constants, props))


def _costald(T: float, P: float, psat: float, start: float, Tc: float, Pc: float, omega: float) -> float:
    return float(COSTALD_compressed(T, P, psat, Tc, Pc, omega, 1.0) / COSTALD_compressed(T, start, psat, Tc, Pc, omega, 1.0))


def compression(T: float, P: float, Tc: float, Pc: float, omega: float, vapor_pressure: Any) -> float:
    """V(P)/V(start) of a liquid, where `start` is 10 bar or the vapour pressure if that is higher; 1 below `start`
    and from the critical temperature up, where there is no boiling liquid to start from.

    COSTALD's equation ends at 0.95 Tc: its term B + Psat vanishes near 0.985 Tc and the volume runs away. Above, the ratio is COSTALD's at
    0.95 Tc and the same distance from `start`, times what the equation of Lee and Kesler adds to it between 0.95 Tc and T (T1326, D745).
    """
    if P <= P_COMPRESSED or T >= Tc:
        return 1.0
    end = COSTALD_END * Tc
    psat, psat_end = vapor_pressure.T_dependent_property(T), vapor_pressure.T_dependent_property(end)
    if T >= end and not (psat and psat_end):
        return 1.0
    start = max(P_COMPRESSED, psat)
    if P <= start:
        return 1.0
    if T < end:
        return _costald(T, P, psat, start, Tc, Pc, omega)
    start_end = max(P_COMPRESSED, psat_end)

    def ratio(t: float, boiling: float, begin: float) -> float:
        first = (begin - boiling) / Pc
        return liquid_volume(t / Tc, first + (P - start) / Pc, omega) / liquid_volume(t / Tc, first, omega)

    return _costald(end, start_end + P - start, psat_end, start_end, Tc, Pc, omega) * ratio(T, psat, start) / ratio(end, psat_end, start_end)
