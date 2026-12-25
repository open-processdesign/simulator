"""The gas above a salt solution: steam, carbon dioxide and ammonia (T1340).

Gas forms where the partial pressures of the solution add up to more than the pressure of the stream. Then solution, crystals and gas are in equilibrium:
every volatile species has the partial pressure y P that the solution asks for. Partial pressures come from Pitzer's activities, Henry's constants
(`pitzer.HENRY`) and the vapour pressure of water. The gas is ideal; at 25 °C a pure carbon dioxide is 0.5 % per bar away from that (second virial
coefficient −123 cm³/mol: Dymond and Smith, *The Virial Coefficients of Pure Gases and Mixtures*, 1980).

At a fixed gas volume the equilibrium is always unique and the pressure falls as the volume grows (the Helmholtz energy is convex), so the volume that gives the
pressure of the stream is found by a search between two bounds.

Enthalpy, on the scale of `brine.py`: enthalpies of formation at 298.15 K from the CRC Handbook (tables of `chemicals`, MIT), like those of the crystals, then the heat
capacity of the ideal gas, also from there. The slope of Henry's constants gives the same heats of dissolution within 2 kJ/mol.
"""

from __future__ import annotations

import math
from collections.abc import Callable

from .pitzer import HENRY, MW_WATER, ElectrolyteError, Solution, Space, equilibrate, henry, in_masters, partial_pressures
from ..data.electrolytes import IONS

T0 = 298.15
MASTER = {"CO2": "CO3-2", "NH3": "NH4+"}  # the ion that holds the amount of a gas
_FORMATION = {"CO2": -393500.0, "NH3": -45900.0, "H2O": -285830.0}  # J/mol, gases and liquid water
_CP = {"CO2": 37.1, "NH3": 35.1}  # J/(mol K)
_SAME = 1e-9  # relative; a liquid at its boiling point stays a liquid
HIGH_PRESSURE = 5e5  # Pa; above it the ideal gas is more than some 3 % off


class Dry(ValueError):
    """All water would evaporate and leave the salts."""


def gas_enthalpy(name: str) -> float:
    """J/mol of CO2 or NH3 as a gas at 298.15 K, from liquid water and the ions at infinite dilution."""
    return _FORMATION[name] - sum(n * (_FORMATION["H2O"] if ion == "H2O" else IONS[ion][0]) for ion, n in in_masters(name).items())


def warm(name: str, T: float) -> float:
    return gas_enthalpy(name) + _CP[name] * (T - T0)


def total_pressure(solution: Solution, species: tuple[str, ...]) -> float:
    found = partial_pressures(solution)
    return found["H2O"] + sum(found.get(n, 0.0) for n in species)


def _all_gas(amounts: dict[str, float], water: float, T: float, P: float, species: tuple[str, ...]) -> dict[str, float] | None:
    """The stream as a gas, mol, if nothing holds a liquid: no salts, and too little water for a first drop."""
    from chemicals.iapws import Psat_IAPWS

    total: dict[str, float] = {"H2O": water / MW_WATER}
    for name, n in amounts.items():
        for master, k in in_masters(name).items():
            total[master] = total.get(master, 0.0) + n * k
    volatile = {MASTER[n]: n for n in species}
    if any(n > 0 and m not in ("H2O", "H+") and m not in volatile for m, n in total.items()):
        return None
    gas = {name: total.get(master, 0.0) for master, name in volatile.items()}
    gas["H2O"] = total["H2O"] + gas.get("CO2", 0.0)
    whole = sum(gas.values())
    # The drop: gases by Henry's law, and the activity of water of an ideal solution on the molal scale.
    drop = math.exp(-MW_WATER * sum(henry(n, T) * gas[n] / whole * P for n in species if n in gas))
    return gas if gas["H2O"] / whole * P <= drop * Psat_IAPWS(T) * (1 - _SAME) else None


def flash(amounts: dict[str, float], water: float, T: float, P: float, *, precipitate: bool, species: tuple[str, ...]) -> Solution | dict[str, float]:
    """Solution with crystals and gas at T and P; the amounts of the gas alone where no liquid is left. Raises `Dry`."""
    gas = _all_gas(amounts, water, T, P, species)
    if gas:
        return gas
    still = None
    try:
        still = equilibrate(amounts, water, T, precipitate=precipitate)
        if total_pressure(still, species) <= P * (1 + _SAME):
            return still
    except (ElectrolyteError, ArithmeticError):
        if not any(amounts.get(k, 0.0) > 0 for n in species for k in (n, MASTER[n], "HCO3-")):
            raise
    guess = still

    def off(size: float) -> float:
        nonlocal guess
        guess = equilibrate(amounts, water, T, precipitate=precipitate, guess=guess, space=Space(size, species=species))
        return P / total_pressure(guess, species) - 1  # a straight line over the size for a gas that is hardly soluble

    steam = partial_pressures(still)["H2O"] if still else 0.0
    gases = sum(n * in_masters(name).get(MASTER[s], 0.0) for name, n in amounts.items() for s in species)
    # The space that all gases need at the pressure that the water leaves them is an upper bound, unless the water boils by itself.
    first = gases / (P - steam) if gases > 0 and steam < 0.98 * P else 0.02 * water / MW_WATER / P
    rising_root(off, first, 1e-12, (0.0, P / total_pressure(still, species) - 1) if still else None)
    return guess


def rising_root(f: Callable[[float], float], x: float, tolerance: float, below: tuple[float, float] | None = None,
                above: tuple[float, float] | None = None) -> float:
    """Root x > 0 of a rising function: secants, kept between the bounds that are known. Where f cannot be calculated x counts as too large, and if the root
    does not lie before that, `Dry` is raised. The last call of f is the one at the root."""
    low, high, blocked = below[0] if below else 0.0, above[0] if above else math.inf, False
    points = [p for p in (below, above) if p]
    for count in range(120):
        try:
            y = f(x)
        except (ElectrolyteError, ArithmeticError):
            high, blocked = x, True
            x = 0.5 * (low + high)
        else:
            if abs(y) <= tolerance:
                return x
            if y < 0:
                low = x
            else:
                high, blocked = x, False
            points = [*sorted(points, key=lambda p: abs(p[1]))[:1], (x, y)]
            new = x * (0.8 if y > 0 else 1.25)
            if len(points) == 2 and points[0][1] != y:
                (a, ya), (b, yb) = points
                new = b - yb * (b - a) / (yb - ya)
            if high < math.inf and (not low < new < high or count > 8 and count % 2):  # a jump leaves only halving
                new = 0.5 * (low + high)
            elif high == math.inf:
                new = min(new, 10 * x) if new > low else 4 * x
            x = new
        if high < math.inf and high - low <= 1e-14 * high:
            if blocked:
                raise Dry
            f(x)
            return x
    raise Dry


__all__ = ["Dry", "HIGH_PRESSURE", "MASTER", "HENRY", "flash", "gas_enthalpy", "rising_root", "total_pressure", "warm"]
