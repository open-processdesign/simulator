"""Pure-water IF97 states from the correlations in chemicals, in OPD molar SI units.

IAPWS R7-97(2012), Sections 5–9 and the numerical verification tables.
https://iapws.org/technical-guidance/release/IF97-Rev
"""

from dataclasses import dataclass
from math import isclose

from chemicals import iapws as eq

_MW = 0.01801528  # kg/mol
_TC, _PC = 647.096, 22.064e6
_T_MIN, _T_REGION5 = 273.15, 1073.15
_P_MIN_SAT = eq.Psat_IAPWS(_T_MIN)


@dataclass(frozen=True)
class _Phase:
    density: float
    enthalpy_mass: float
    entropy_mass: float
    heat_capacity_mass: float
    zs = (1.0,)

    def H(self) -> float:
        return self.enthalpy_mass * _MW

    def S(self) -> float:
        return self.entropy_mass * _MW

    def V(self) -> float:
        return _MW / self.density

    def rho_mass(self) -> float:
        return self.density

    def Cp_mass(self) -> float:
        return self.heat_capacity_mass


@dataclass(frozen=True)
class _State:
    T: float
    P: float
    VF: float
    liquid0: _Phase | None
    gas: _Phase | None

    def H(self) -> float:
        return ((1 - self.VF) * self.liquid0.H() if self.liquid0 else 0.0) + (self.VF * self.gas.H() if self.gas else 0.0)

    def S(self) -> float:
        return ((1 - self.VF) * self.liquid0.S() if self.liquid0 else 0.0) + (self.VF * self.gas.S() if self.gas else 0.0)


def _phase(T: float, P: float, region: int, density: float | None = None) -> _Phase:
    if region == 3:
        rho = density if density is not None else eq.iapws97_region3_rho(T, P)
        tau, delta = _TC / T, rho / 322.0
        a = eq.iapws97_A_region3(tau, delta)
        at = eq.iapws97_dA_dtau_region3(tau, delta)
        d_ad = delta * eq.iapws97_dA_ddelta_region3(tau, delta)
        h = tau * at + d_ad
        s = tau * at - a
        numerator = d_ad - delta * tau * eq.iapws97_d2A_ddeltadtau_region3(tau, delta)
        denominator = 2 * d_ad + delta**2 * eq.iapws97_d2A_ddelta2_region3(tau, delta)
        cp = -tau**2 * eq.iapws97_d2A_dtau2_region3(tau, delta) + numerator**2 / denominator
    elif region == 1:
        tau, pi = 1386.0 / T, P / 16.53e6
        rho = eq.iapws97_region1_rho(T, P)
        h = tau * eq.iapws97_dG_dtau_region1(tau, pi)
        s = h - eq.iapws97_G_region1(tau, pi)
        cp = -tau**2 * eq.iapws97_d2G_dtau2_region1(tau, pi)
    else:
        pi = P / 1e6
        if region == 2:
            tau = 540.0 / T
            rho = eq.iapws97_region2_rho(T, P)
            g = eq.iapws97_G0_region2(tau, pi) + eq.iapws97_Gr_region2(tau, pi)
            gt = eq.iapws97_dG0_dtau_region2(tau, pi) + eq.iapws97_dGr_dtau_region2(tau, pi)
            gtt = eq.iapws97_d2G0_dtau2_region2(tau, pi) + eq.iapws97_d2Gr_dtau2_region2(tau, pi)
        else:
            tau = 1000.0 / T
            rho = eq.iapws97_region5_rho(T, P)
            g = eq.iapws97_G0_region5(tau, pi) + eq.iapws97_Gr_region5(tau, pi)
            gt = eq.iapws97_dG0_dtau_region5(tau, pi) + eq.iapws97_dGr_dtau_region5(tau, pi)
            gtt = eq.iapws97_d2G0_dtau2_region5(tau, pi) + eq.iapws97_d2Gr_dtau2_region5(tau, pi)
        h, s, cp = tau * gt, tau * gt - g, -tau**2 * gtt
    return _Phase(rho, h * eq.iapws97_R * T, s * eq.iapws97_R, cp * eq.iapws97_R)


def _saturation(P: float) -> tuple[float, _Phase, _Phase]:
    if not _P_MIN_SAT <= P < _PC:
        raise ValueError("IF97 vapour quality requires a pressure on the subcritical saturation curve")
    T = eq.Tsat_IAPWS(P)
    if T <= 623.15:
        return T, _phase(T, P, 1), _phase(T, P, 2)
    # The Region 3 backward density function chooses the appropriate branch on either side of saturation.
    epsilon = min(0.02, 0.25 * (_PC - P))
    rho_l = eq.iapws97_region3_rho(T, P + epsilon)
    rho_v = eq.iapws97_region3_rho(T, P - epsilon)
    return T, _phase(T, P, 3, rho_l), _phase(T, P, 3, rho_v)


def _at_tp(T: float, P: float) -> _State:
    top = 2273.15 if P <= 50e6 else _T_REGION5
    if not _T_MIN <= T <= top:
        raise ValueError("temperature is outside the IF97 range at the given pressure")
    if _P_MIN_SAT <= P < _PC and isclose(T, eq.Tsat_IAPWS(P), rel_tol=0, abs_tol=1e-8):
        sat, liquid, _ = _saturation(P)
        return _State(sat, P, 0.0, liquid, None)
    region = eq.iapws97_identify_region_TP(T, P)
    if region not in (1, 2, 3, 5):
        raise ValueError("temperature and pressure are outside the IF97 regions")
    phase = _phase(T, P, region)
    vapor = region in (2, 5) or (region == 3 and (T >= _TC or P < eq.Psat_IAPWS(T)))
    return _State(T, P, 1.0, None, phase) if vapor else _State(T, P, 0.0, phase, None)


class SteamFlasher:
    """IF97 T–P, T–vapour quality, P–vapour quality, P–enthalpy and P–entropy flashes."""

    def flash(self, *, P: float | None = None, T: float | None = None, VF: float | None = None,
              H: float | None = None, S: float | None = None) -> _State:
        if P is None:
            if T is None or VF is None or not _T_MIN <= T < _TC:
                raise ValueError("IF97 needs a pressure, or a temperature on the saturation curve with a vapour quality")
            P, T = max(eq.Psat_IAPWS(T), _P_MIN_SAT), None
        if not 0 < P <= 100e6:
            raise ValueError("IF97 pressure must be positive and at most 100 MPa")
        if T is not None:
            return _at_tp(T, P)
        if VF is not None:
            if not 0 <= VF <= 1:
                raise ValueError("IF97 vapour quality must be between zero and one")
            ts, liquid, gas = _saturation(P)
            return _State(ts, P, VF, liquid if VF < 1 else None, gas if VF > 0 else None)
        if H is None and S is None:
            raise ValueError("IF97 needs temperature, vapour quality, enthalpy or entropy")
        return self._invert(P, H if H is not None else S, "H" if H is not None else "S")

    @staticmethod
    def _invert(P: float, target: float, prop: str) -> _State:
        from scipy.optimize import brentq

        low = _at_tp(_T_MIN, P)
        high = _at_tp(2273.15 if P <= 50e6 else _T_REGION5, P)
        if _P_MIN_SAT <= P < _PC:
            ts, liquid, gas = _saturation(P)
            bubble, dew = getattr(liquid, prop)(), getattr(gas, prop)()
            if bubble <= target <= dew:
                quality = (target - bubble) / (dew - bubble)
                return _State(ts, P, quality, liquid if quality < 1 else None, gas if quality > 0 else None)
            if target < bubble:
                high = _State(ts, P, 0.0, liquid, None)
            else:
                low = _State(ts, P, 1.0, None, gas)

        def residual(T: float) -> float:
            state = low if T == low.T else high if T == high.T else _at_tp(T, P)
            return getattr(state, prop)() - target

        if not residual(low.T) <= 0 <= residual(high.T):
            raise ValueError(f"{prop} is outside the IF97 range at the given pressure")
        temperature = brentq(residual, low.T, high.T, xtol=1e-8)
        return _at_tp(temperature, P)
