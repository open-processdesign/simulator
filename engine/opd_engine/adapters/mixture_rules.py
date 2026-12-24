"""Viscosity, thermal conductivity and surface tension of liquid mixtures with measured pairs (T374-T376).

    ln(property / rule) = Σ w_i w_j (a + b d + c d² + t τ),  d = w_i - w_j,  τ = (T - 298.15 K) / 100

over the pairs i < j of CAS numbers, w in mole or in mass fractions, as stated for the pair. The rule is logarithmic mixing in mole
fractions for the viscosity (so that the sum is an extended Grunberg-Nissan term), and the method
that `thermo` chooses for the two others. A pair without measurements adds nothing. T is kept in
the measured range of the pair. The parameters are in `data/mixture_fits.py`.
"""

from __future__ import annotations

import math
from typing import Any

from ..data.mixture_fits import PAIRS

WATER = "7732-18-5"
RULES = ("ViscosityLiquid", "ThermalConductivityLiquid", "SurfaceTension")


def correlations_of(props: Any, name: str) -> list[Any]:
    return getattr(props, {"ViscosityLiquid": "ViscosityLiquids", "ThermalConductivityLiquid": "ThermalConductivityLiquids",
                           "SurfaceTension": "SurfaceTensions"}[name])


def logarithmic(correlations: list[Any], T: float, P: float, zs: list[float]) -> float | None:
    total = 0.0
    for z, correlation in zip(zs, correlations):
        if z > 0:
            value = correlation(T, P)
            if not value or value <= 0:
                return None
            total += z * math.log(value)
    return math.exp(total)


def rule(name: str, original: Any, correlations: list[Any], T: float, P: float, zs: list[float], ws: list[float]) -> float | None:
    if name == "ViscosityLiquid":
        return logarithmic(correlations, T, P, zs)
    return original.mixture_property(T, P, zs, ws)


class MeasuredMixture:
    """Stands in for a mixture object of `thermo`; everything but the value comes from the original."""

    def __init__(self, name: str, original: Any, correlations: list[Any], pairs: list[tuple[int, int, tuple[float, ...]]]) -> None:
        self.name, self.original, self.correlations, self.pairs = name, original, correlations, pairs

    def __getattr__(self, attribute: str) -> Any:
        if attribute.startswith("__") or attribute == "original":
            raise AttributeError(attribute)
        return getattr(self.original, attribute)

    def mixture_property(self, T: float, P: float, zs: list[float], ws: list[float]) -> float | None:
        total = 0.0
        for i, j, (T_min, T_max, a, b, c, t, basis) in self.pairs:
            w = ws if basis else zs
            d = w[i] - w[j]
            total += w[i] * w[j] * (a + b * d + c * d * d + t * (min(max(T, T_min), T_max) - 298.15) / 100)
        value = rule(self.name, self.original, self.correlations, T, P, zs, ws) if total else None
        return value * math.exp(total) if value else self.original.mixture_property(T, P, zs, ws)


def install(props: Any, cas: list[str | None]) -> None:
    for name in RULES:
        fits = PAIRS.get(name, {})
        pairs = []
        for i, first in enumerate(cas):
            for j, second in enumerate(cas):
                if first and second and first < second and (first, second) in fits:
                    pairs.append((i, j, fits[first, second][0]))
        original = getattr(props, name + "Mixture")
        if not pairs or (original.method or "").upper().startswith("LALIBERTE") and WATER in cas and sum(
                cas.index(WATER) in p[:2] for p in pairs) < len(cas) - 1:
            continue  # aqueous salts and gases keep the correlation of Laliberté
        setattr(props, name + "Mixture", MeasuredMixture(name, original, correlations_of(props, name), pairs))
