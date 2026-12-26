"""Correlations that several calculations share, each written once (T1330). SI units, standard library only.

A caller keeps what is its own choice: the range in which it uses the equation, what it takes outside of it, and
the friction factor. `tests/test_flow_correlations.py` holds the results of the callers.
"""

from __future__ import annotations

import math


def petukhov_friction(re: float) -> float:
    """Darcy friction factor of turbulent flow in a smooth tube, (0.79 ln Re − 1.64)⁻².

    B. S. Petukhov, Advances in Heat Transfer 6 (1970), 503–564.
    """
    return (0.79 * math.log(re) - 1.64) ** -2


def gnielinski(re: float, pr: float, friction: float) -> float:
    """Nusselt number of turbulent flow in a tube with the Darcy friction factor `friction`.

    Nu = (f/8)(Re − 1000) Pr / (1 + 12.7 √(f/8) (Pr^⅔ − 1)). V. Gnielinski, International Chemical Engineering 16
    (1976), 359–368; for 2300 ≤ Re ≤ 5·10⁶ and 0.5 < Pr ≤ 2000 (range as given in the MIT-licensed `ht`, from Rohsenow, Hartnett and Cho). It was made for smooth walls.
    """
    return friction / 8 * (re - 1000) * pr / (1 + 12.7 * math.sqrt(friction / 8) * (pr ** (2 / 3) - 1))


def ergun(particle: float, voidage: float) -> tuple[float, float]:
    """(a, b) of the pressure gradient −dP/dx = a μ u + b ρ u² in a bed of spheres, u on the empty cross-section.

    a = 150 (1 − ε)²/(d² ε³), 1/m², and b = 1.75 (1 − ε)/(d ε³), 1/m.
    S. Ergun, Chemical Engineering Progress 48 (1952), 89–94.
    """
    solid = 1 - voidage
    return 150 * solid**2 / (particle**2 * voidage**3), 1.75 * solid / (particle * voidage**3)
