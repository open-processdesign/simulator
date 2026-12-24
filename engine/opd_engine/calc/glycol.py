"""Drying of gas with triethylene glycol (T354), SI units.

`glycol_drying` follows a glycol absorber as equilibrium stages at one temperature and gives the water left in the gas, its dew point, the lean glycol
that a wanted dew point needs, and the temperature at which the reboiler has to work.

Water and glycol: the equation of Peng and Robinson (Ind. Eng. Chem. Fundam. 15 (1976) 59) with the constants and the interaction parameter that
F. Gironi and co-workers fitted to measured activity coefficients of water at 298 to 378 K (paper 112 of ICheaP-8, 2007,
https://skoge.folk.ntnu.no/prost/proceedings/icheap8-pres07/icheap8webpapers/112%20Gironi.pdf, table 1 and equation 5). The authors compare it with other
models up to 204 °C, the temperature of a reboiler.

Gas: fugacity of water at infinite dilution in methane from GERG-2008. The gas counts as methane; it does not dissolve in the glycol and carries no glycol
away. Dew points below 0 °C are those over supercooled water, as glycol charts give them; the frost point over ice lies higher and is given beside it.
Vapour pressures of supercooled water and ice: D. M. Murphy and T. Koop, Q. J. R. Meteorol. Soc. 131 (2005) 1539, as printed in
https://cires1.colorado.edu/~voemel/vp.html, equations 11 and 20.
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Any

import numpy as np
from scipy.optimize import brentq

from .core import Problem, answer, choice, known, note, number, q, warning

R = 8.314462618
MW_WATER, MW_TEG = 0.01801528, 0.15017
WATER, TEG = (647.3, 22.12e6, 0.344), (806.3, 3.958e6, 0.563)
T_CONTACT = (283.15, 338.15)  # K; the validated range of the dew points
_ROOT2 = math.sqrt(2)


def _kij(T: float) -> float:
    return 0.000482 * T - 0.3935


def ln_phi(T: float, P: float, x: float, liquid: bool) -> tuple[float, float]:
    """ln φ of water and glycol at the mole fraction x of water, by the equation of Peng and Robinson."""
    a, b = [], []
    for Tc, Pc, w in (WATER, TEG):
        m = 0.37464 + 1.54226 * w - 0.26992 * w * w
        a.append(0.45724 * (R * Tc) ** 2 / Pc * (1 + m * (1 - math.sqrt(T / Tc))) ** 2)
        b.append(0.0778 * R * Tc / Pc)
    cross = (1 - _kij(T)) * math.sqrt(a[0] * a[1])
    rows = (x * a[0] + (1 - x) * cross, x * cross + (1 - x) * a[1])
    am, bm = x * rows[0] + (1 - x) * rows[1], x * b[0] + (1 - x) * b[1]
    A, B = am * P / (R * T) ** 2, bm * P / (R * T)
    roots = [z.real for z in np.roots([1, B - 1, A - 3 * B * B - 2 * B, B**3 + B * B - A * B]) if abs(z.imag) < 1e-9 and z.real > B]
    Z = min(roots) if liquid else max(roots)
    log = math.log((Z + (1 + _ROOT2) * B) / (Z + (1 - _ROOT2) * B))
    return tuple(b[i] / bm * (Z - 1) - math.log(Z - B) - A / (2 * _ROOT2 * B) * (2 * rows[i] / am - b[i] / bm) * log for i in (0, 1))


@lru_cache(maxsize=512)
def _boiling_pressure(T: float) -> float:
    """Vapour pressure of pure water by the same equation."""
    ln_p = math.log(vapour_pressure(T))
    for _ in range(200):
        P = math.exp(ln_p)
        step = ln_phi(T, P, 1.0, True)[0] - ln_phi(T, P, 1.0, False)[0]
        ln_p += step
        if abs(step) < 1e-13:
            return math.exp(ln_p)
    raise Problem("calculation_failed", detail="vapour pressure of water")


def water_activity(T: float, x: float) -> float:
    """Activity of water in the glycol at the mole fraction x, against pure water at the same temperature."""
    P = _boiling_pressure(T)
    return x * math.exp(ln_phi(T, P, x, True)[0] - ln_phi(T, P, 1.0, True)[0])


def reboiler_temperature(x: float, P: float) -> float:
    """Temperature at which glycol with the mole fraction x of water boils."""

    def excess(T: float) -> float:
        liquid = ln_phi(T, P, x, True)
        y = 0.99
        for _ in range(500):
            vapour = ln_phi(T, P, y, False)
            water, glycol = x * math.exp(liquid[0] - vapour[0]), (1 - x) * math.exp(liquid[1] - vapour[1])
            new = water / (water + glycol)
            if abs(new - y) < 1e-13:
                break
            y = new
        return water + glycol - 1

    # Upwards from the cold side: far above the boiling point the equation has one root only and the balance is empty.
    T = 270.0
    while excess(T + 10.0) < 0:
        T += 10.0
        if T > 600.0:
            raise Problem("calculation_failed", detail="boiling point of glycol")
    return float(brentq(excess, T, T + 10.0, xtol=1e-8))


def vapour_pressure(T: float) -> float:
    """Of liquid water, supercooled below 0 °C (Pa)."""
    from chemicals.iapws import Psat_IAPWS

    if T >= 273.15:
        return Psat_IAPWS(T)
    ln = math.log(T)
    return math.exp(54.842763 - 6763.22 / T - 4.21 * ln + 0.000367 * T + math.tanh(0.0415 * (T - 218.8)) * (53.878 - 1331.22 / T - 9.44523 * ln + 0.014025 * T))


def ice_pressure(T: float) -> float:
    return math.exp(9.550426 - 5723.265 / T + 3.53068 * math.log(T) - 0.00728332 * T)


@lru_cache(maxsize=512)
def _water_in_methane(T: float, P: float) -> float:
    """Fugacity coefficient of a trace of water in methane, GERG-2008."""
    from ..adapters.association_eos import HelmholtzPhase
    from ..adapters.gerg_mixture import Gerg

    phase = HelmholtzPhase(Gerg(["74-82-8", "7732-18-5"]), [None, None], liquid=False, T=T, P=P, zs=[1 - 1e-9, 1e-9])
    return math.exp(phase.lnphis()[1])


def _fugacity(T: float, P: float, ice: bool = False) -> float:
    """Of pure condensed water at P; its volume is taken as 18.07 (liquid) and 19.65 cm³/mol (ice at 0 °C)."""
    p = ice_pressure(T) if ice else vapour_pressure(T)
    return p * math.exp((19.65e-6 if ice else 18.07e-6) * (P - p) / (R * T))


def saturation(T: float, P: float, activity: float = 1.0) -> float:
    """Mole fraction of water in methane in equilibrium with water of the given activity."""
    return activity * _fugacity(T, P) / (_water_in_methane(T, P) * P)


def dew_point(y: float, P: float, ice: bool = False) -> float:
    low, high = 180.0, 273.15 if ice else 400.0

    def excess(T: float) -> float:
        return math.log(_fugacity(T, P, ice) / (_water_in_methane(T, P) * P) / y)

    if excess(low) > 0 or excess(high) < 0:
        raise Problem("glycol_dew_point")
    return float(brentq(excess, low, high, xtol=1e-7))


def _mole(w: float) -> float:
    """Mole fraction of water for a mass fraction of glycol."""
    n = (1 - w) / MW_WATER
    return n / (n + w / MW_TEG)


def glycol_drying(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    known(request, ("task", "gas_flow", "pressure", "temperature", "wet_gas", "water_fraction", "lean_glycol", "wanted_dew_point", "glycol_ratio", "stages", "reboiler_pressure"))
    gas = number(request, "gas_flow")
    P = number(request, "pressure", low=1e5, high=2e7, closed=True)
    T = number(request, "temperature", low=T_CONTACT[0], high=T_CONTACT[1], closed=True)
    full = saturation(T, P)
    y_in = full if choice(request, "wet_gas", ("saturated", "given"), "saturated") == "saturated" else number(request, "water_fraction", high=full, closed=True)
    ratio = number(request, "glycol_ratio", high=1000.0)  # kg of lean glycol solution per kg of water taken up
    stages = number(request, "stages", 1.5, low=0.0, high=20.0)
    P_boil = number(request, "reboiler_pressure", 101325.0, low=5e3, high=3e5, closed=True)
    dry_gas = gas * (1 - y_in)
    Y_in = y_in / (1 - y_in)

    def contact(w: float) -> tuple[float, float, float]:
        """Water ratio of the dried gas, lean solution (kg/s) and mass fraction of the rich glycol, from Kremser's equation with the mean slope."""
        X_lean = (1 - w) / w * MW_TEG / MW_WATER  # mol of water per mol of glycol
        least = saturation(T, P, water_activity(T, X_lean / (1 + X_lean)))
        Y_least = least / (1 - least)
        if Y_least >= Y_in:
            raise Problem("glycol_too_wet")

        def left(Y_out: float) -> tuple[float, float, float]:
            taken = dry_gas * (Y_in - Y_out)
            solution = ratio * taken * MW_WATER
            glycol = solution * w / MW_TEG
            X_rich = X_lean + taken / glycol
            y_rich = saturation(T, P, water_activity(T, X_rich / (1 + X_rich)))
            slope = (y_rich / (1 - y_rich) - Y_least) / (X_rich - X_lean)
            A = glycol / (slope * dry_gas)  # absorption factor
            passed = 1 / (stages + 1) if abs(A - 1) < 1e-9 else (A - 1) / (A ** (stages + 1) - 1)
            return Y_least + (Y_in - Y_least) * passed, solution, w * solution / (solution + taken * MW_WATER)

        Y_out = float(brentq(lambda Y: left(Y)[0] - Y, Y_least, Y_in * (1 - 1e-9), xtol=1e-16, rtol=1e-13))
        return Y_out, *left(Y_out)[1:]

    if choice(request, "task", ("rate", "find"), "rate") == "rate":
        w = number(request, "lean_glycol", low=0.8, high=0.99999)
    else:
        wanted = number(request, "wanted_dew_point", low=200.0, high=T)
        y = saturation(wanted, P)
        aim = y / (1 - y)

        def miss(logarithm: float) -> float:
            try:
                return contact(1 - math.exp(logarithm))[0] - aim
            except Problem:
                return 1.0

        low, high = math.log(1e-5), math.log(0.2)
        if miss(low) > 0:
            raise Problem("glycol_out_of_reach")
        if miss(high) < 0:
            raise Problem("glycol_no_need")
        w = 1 - math.exp(float(brentq(miss, low, high, xtol=1e-10)))
    Y_out, solution, rich = contact(w)
    y_out = Y_out / (1 + Y_out)
    dew = dew_point(y_out, P)
    best = dew_point(saturation(T, P, water_activity(T, _mole(w))), P)
    boiler = reboiler_temperature(_mole(w), P_boil)
    issues = [note("glycol_gas_is_methane")]
    if boiler > 477.15:
        issues.append(warning("glycol_decomposes", value=round(boiler - 273.15), least=round(_purity(477.15, P_boil) * 100, 2)))
    if dew < 273.15:
        issues.append(note("glycol_supercooled"))
    values = {"lean_glycol": q(w, "1"), "rich_glycol": q(rich, "1"), "dew_point": q(dew, "K"), "best_dew_point": q(best, "K"), "water_in": q(y_in, "1"), "water_out": q(y_out, "1"),
              "removed_water": q(dry_gas * (Y_in - Y_out) * MW_WATER, "kg/s"), "circulation": q(solution, "kg/s"), "water_activity": q(water_activity(T, _mole(w)), "1"),
              "reboiler_temperature": q(boiler, "K"), "dew_depression": q(T - dew, "K")}
    if dew < 273.15:
        values["frost_point"] = q(dew_point(y_out, P, ice=True), "K")
    grid = [0.95 + 0.0498 * (i / 24) ** 0.5 for i in range(25)]
    columns = {"glycol": {"unit": "1", "values": grid}, "equilibrium_dew_point": {"unit": "K", "values": [dew_point(saturation(T, P, water_activity(T, _mole(g))), P) for g in grid]},
               "boiling": {"unit": "K", "values": [reboiler_temperature(_mole(g), P_boil) for g in grid]}}
    return answer(values, issues, columns=columns)


def _purity(T: float, P: float) -> float:
    """Mass fraction of glycol that boils at T."""
    return 1 - math.exp(float(brentq(lambda s: reboiler_temperature(_mole(1 - math.exp(s)), P) - T, math.log(1e-4), math.log(0.2), xtol=1e-9)))
