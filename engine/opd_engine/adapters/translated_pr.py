"""Translated-consistent Peng–Robinson (T338): tc-PR of Le Guennec, Privat & Jaubert,
Fluid Phase Equilib. 429 (2016) 301, doi:10.1016/j.fluid.2016.09.003.

Peng–Robinson with the Twu alpha function, whose constants follow from the acentric factor, and with a
volume translation c per component: v = v_PR − c. As in the paper, c gives the measured volume of the saturated
liquid at Tr = 0.8; here that volume and the pressure come from the data bank. Without them the paper's
estimate c = (0.0198 ω − 0.0065) R Tc / Pc is used. A translation linear in composition leaves the phase
equilibrium as it is and changes each enthalpy by −c P, which `thermo` takes into account.

The estimated constant L turns negative for hydrogen and helium, and α would then grow without limit above the
critical temperature. The consistency rules of the paper exclude this, so L is not allowed below zero.
"""

from __future__ import annotations

from typing import Any

from thermo.eos import PRTranslatedConsistent
from thermo.eos_mix import PRMIXTranslatedConsistent

R = 8.31446261815324
_REDUCED = 0.8


def alpha_constants(omega: float) -> tuple[float, float, float]:
    L = 0.1290 * omega**2 + 0.6039 * omega + 0.0877
    return max(L, 0.0), 0.1760 * omega**2 - 0.2600 * omega + 0.8884, 2.0


def translation(Tc: float, Pc: float, omega: float, volume: float | None, pressure: float | None) -> float:
    """c in m³/mol from the volume of the saturated liquid at Tr = 0.8, else from the acentric factor."""
    if volume and pressure and 0 < pressure < Pc:
        plain = PRTranslatedConsistent(Tc=Tc, Pc=Pc, omega=omega, T=_REDUCED * Tc, P=pressure, c=0.0,
                                       alpha_coeffs=alpha_constants(omega))
        liquid = getattr(plain, "V_l", None)
        # A volume far from the equation's own is a fault of the data, not a translation.
        if liquid and 0.5 < volume / liquid < 1.5:
            return float(liquid - volume)
    return R * Tc / Pc * (0.0198 * omega - 0.0065)


def options(constants: Any, props: Any) -> dict[str, list[Any]]:
    """The keyword arguments `cs` and `alpha_coeffs` of `PRMIXTranslatedConsistent`."""
    cs = []
    for Tc, Pc, omega, liquid, vapor in zip(constants.Tcs, constants.Pcs, constants.omegas, props.VolumeLiquids, props.VaporPressures):
        T = _REDUCED * Tc
        cs.append(translation(Tc, Pc, omega, liquid.T_dependent_property(T), vapor.T_dependent_property(T)))
    return {"cs": cs, "alpha_coeffs": [alpha_constants(w) for w in constants.omegas]}


__all__ = ["PRMIXTranslatedConsistent", "alpha_constants", "options", "translation"]
