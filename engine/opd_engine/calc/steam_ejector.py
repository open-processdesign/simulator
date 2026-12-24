"""Steam-jet ejector from measured correlations (T465), SI.

    {"suction_pressure", "suction_flow", "discharge_pressure"}

Chen and Sun, "Experimental study of the performance characteristics of a steam-ejector refrigeration system", Experimental Thermal
and Fluid Science 15 (1997) 384–394 (doi 10.1016/S0894-1777(97)00006-X; copy of the National Taiwan University repository), measured
three ejectors with one mixing throat of 17.8 mm and nozzles for Mach 2.70, 4.35 and 5.00. For the
critical point, the highest discharge pressure at which the suction flow is still full, they give, with x = P_discharge/P_suction,

    P_motive/P_suction = a x − b        ω = m_suction/m_motive = c₀ − c₁ x + c₂ x² − c₃ x³

with standard deviations of 6.3 to 8.5 % within the ranges of P_motive/P_suction below. Saturated steam only; suction 7.5 to 17.6 Torr. We take
the size from the motive flow: choked nozzle, isentropic exponent 1.3, saturated steam of IAPWS-95; and all other
dimensions in proportion to the tested ejector. This scale-up is ours, not the authors'.
"""

from __future__ import annotations

import math
from typing import Any

from .core import Problem, answer, known, number, q, warning

TORR = 101325 / 760
NOZZLES = {  # Mach number: (a, b), range of P_motive/P_suction, (c0, c1, c2, c3), nozzle throat in m
    2.70: ((8.652, 3.671), (5, 25), (0.755, 0.271, 0.029, 0.001), 0.0058),
    4.35: ((60.13, 23.09), (50, 250), (3.018, 2.206, 0.640, 0.066), 0.0020),
    5.00: ((125.5, 26.80), (150, 500), (4.806, 3.858, 1.150, 0.117), 0.0014),
}
THROAT = 0.0178
_K = 1.3


def nozzle_flux(P: float) -> float:
    """Choked flow of saturated steam, kg/(m² s)."""
    from chemicals.iapws import iapws95_rhog_sat, iapws95_Tsat

    return math.sqrt(_K * P * iapws95_rhog_sat(iapws95_Tsat(P)) * (2 / (_K + 1)) ** ((_K + 1) / (_K - 1)))


def steam_ejector(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    known(request, ("suction_pressure", "suction_flow", "discharge_pressure"))
    P, m, back = number(request, "suction_pressure"), number(request, "suction_flow"), number(request, "discharge_pressure")
    x = back / P
    if x <= 1:
        raise Problem("ejector_pressures")
    rows = []
    for mach, ((a, b), (low, high), c, throat) in NOZZLES.items():
        ratio, entrained = a * x - b, c[0] - c[1] * x + c[2] * x * x - c[3] * x**3
        if not low <= ratio <= high or entrained <= 0:
            continue
        motive = ratio * P
        steam = m / entrained
        d = math.sqrt(4 * steam / math.pi / nozzle_flux(motive))
        rows.append([mach, motive, entrained, steam, d, d * THROAT / throat])
    if not rows:
        ends = [(limit + b) / a for (a, b), limits, _, _ in NOZZLES.values() for limit in limits]
        least, most = min(ends), max(ends)
        raise Problem("ejector_ratio", ratio=round(x, 2), low=round(least, 2), high=round(most, 2))
    best = min(rows, key=lambda r: r[3])
    issues = [] if 7.5 * TORR * 0.99 <= P <= 17.6 * TORR * 1.01 else [warning("ejector_suction_range", low=1.0, high=2.35)]
    return answer(
        {"compression_ratio": q(x, "1"), "mach": q(best[0], "1"), "motive_pressure": q(best[1], "Pa"), "entrainment_ratio": q(best[2], "1"), "motive_flow": q(best[3], "kg/s"), "nozzle_throat": q(best[4], "m"), "mixing_throat": q(best[5], "m")},
        issues, None, {"ejectors": {"columns": [{"key": "mach", "unit": "1"}, {"key": "motive_pressure", "unit": "Pa"}, {"key": "entrainment_ratio", "unit": "1"}, {"key": "motive_flow", "unit": "kg/s"}, {"key": "nozzle_throat", "unit": "m"},
                                                {"key": "mixing_throat", "unit": "m"}], "rows": rows}})
