"""Flory–Huggins theory of a polymer in a solvent (T336), all quantities in SI.

    {"molar_mass": kg/mol, "polymer_density": kg/m³, "solvent_volume": m³/mol, "chi": 0.45,
     "temperature": K, "volume_fraction": 0.1}

One chain takes the room of r solvent molecules, r = M / (ρ V1). With φ the volume fraction of the polymer:

    ln a1 = ln(1 − φ) + (1 − 1/r) φ + χ φ²                  solvent activity (its vapour pressure over that of the pure solvent)
    ln a2 = ln φ + (1 − r)(1 − φ) + χ r (1 − φ)²            polymer
    Π = −R T ln a1 / V1                                      osmotic pressure
    1/(r φ) + 1/(1 − φ) = 2 χ                                spinodal
    φc = 1/(1 + √r),  χc = (1 + 1/√r)²/2                     critical point

Above χc two liquids form when φ lies between the two ends of the binodal, where both activities are the same in both
liquids. Flory, J. Chem. Phys. 10 (1942) 51; Huggins, J. Phys. Chem. 46 (1942) 151; Flory, Principles of
Polymer Chemistry (1953), ch. 12 and 13.

One chain length and one χ that does not depend on the composition. In very dilute solution the coils are apart from
each other and the theory, which spreads the segments evenly, overestimates the osmotic pressure.
"""

from __future__ import annotations

import math
from typing import Any

from .core import answer, known, number, q, warning

R = 8.31446261815324
_POINTS = 60
_KEYS = ("molar_mass", "polymer_density", "solvent_volume", "chi", "temperature", "volume_fraction")


def solvent(phi: float, r: float, chi: float) -> float:
    """ln a1."""
    if phi < 1e-3:  # ln(1 − φ) + φ loses its digits here
        logs = -phi * phi * (1 / 2 + phi * (1 / 3 + phi * (1 / 4 + phi * (1 / 5 + phi / 6))))
        return logs - phi / r + chi * phi * phi
    return math.log1p(-phi) + (1 - 1 / r) * phi + chi * phi * phi


def polymer(phi: float, r: float, chi: float) -> float:
    """ln a2."""
    return math.log(phi) + (1 - r) * (1 - phi) + chi * r * (1 - phi) ** 2


def critical(r: float) -> tuple[float, float]:
    return 1 / (1 + math.sqrt(r)), (1 + 1 / math.sqrt(r)) ** 2 / 2


def spinodal(r: float, chi: float) -> tuple[float, float] | None:
    """Both compositions, from 2χr φ² + (r − 1 − 2χr) φ + 1 = 0."""
    a, b = 2 * chi * r, r - 1 - 2 * chi * r
    root = b * b - 4 * a
    if chi <= critical(r)[1] or root <= 0:
        return None
    high = (-b + math.sqrt(root)) / (2 * a)
    return 1 / (a * high), high


def binodal(r: float, chi: float) -> tuple[float, float] | None:
    """The two liquids in equilibrium: the dilute one is searched on its logarithm, since it may hold hardly any polymer."""
    from scipy.optimize import brentq

    inner = spinodal(r, chi)
    if inner is None:
        return None
    low, high = inner

    def partner(dilute: float) -> float:
        level = solvent(dilute, r, chi)
        if solvent(high, r, chi) <= level:
            return high
        return brentq(lambda v: solvent(v, r, chi) - level, high, 1 - 1e-15, xtol=1e-15, rtol=1e-14)

    def gap(log_dilute: float) -> float:
        dilute = math.exp(log_dilute)
        return polymer(dilute, r, chi) - polymer(partner(dilute), r, chi)

    start = math.log(low)
    end = start
    while gap(end) > 0:
        end -= 1.0
        if end < -700:  # less than one chain in any real amount: the dilute liquid is pure solvent
            return 0.0, partner(0.0)
    if end == start:  # so near the critical point that both spinodal compositions coincide
        return None
    dilute = math.exp(brentq(gap, end, start, xtol=1e-12))
    return dilute, partner(dilute)


def polymer_solution(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    known(request, _KEYS)
    M = number(request, "molar_mass", high=1e5)
    density = number(request, "polymer_density", high=5e3)
    volume = number(request, "solvent_volume", high=1e-2)
    chi = number(request, "chi", low=-5.0, high=5.0)
    T = number(request, "temperature", high=2000.0)
    phi = number(request, "volume_fraction", high=0.9999)
    r = M / (density * volume)
    issues = []
    if r < 1:
        issues.append(warning("polymer_short_chain", chain_length=float(f"{r:.3g}")))
    phi_c, chi_c = critical(r)
    ln_a = solvent(phi, r, chi)
    values = {"chain_length": q(r, "1"), "solvent_activity": q(math.exp(ln_a), "1"), "osmotic_pressure": q(-R * T * ln_a / volume, "Pa"),
              "critical_chi": q(chi_c, "1"), "critical_fraction": q(phi_c, "1")}
    split, unstable = binodal(r, chi), spinodal(r, chi)
    if split:
        values |= {"dilute_fraction": q(split[0], "1"), "concentrated_fraction": q(split[1], "1"),
                   "spinodal_low": q(unstable[0], "1"), "spinodal_high": q(unstable[1], "1")}
        if split[0] < phi < split[1]:
            values["concentrated_share"] = q((phi - split[0]) / (split[1] - split[0]), "1")
            issues.append(warning("polymer_two_liquids"))
    grid = [k / _POINTS for k in range(_POINTS)]
    columns = {"fraction": {"unit": "1", "values": grid},
               "solvent_activity": {"unit": "1", "values": [math.exp(solvent(v, r, chi)) for v in grid]},
               "ideal_activity": {"unit": "1", "values": [(1 - v) / (1 - v + v / r) for v in grid]},
               "spinodal_chi": {"unit": "1", "values": [None if v == 0 else (1 / (r * v) + 1 / (1 - v)) / 2 for v in grid]}}
    return answer(values, issues, columns)
