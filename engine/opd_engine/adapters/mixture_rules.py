"""Viscosity, thermal conductivity and surface tension of liquid mixtures with measured pairs (T374-T376, T1272; D432).

    ln(property / rule) = Σ w_i w_j (a + b d + c d² + t τ),  d = w_i - w_j,  τ = (T - 298.15 K) / 100

over the pairs i < j of CAS numbers, w in mole or in mass fractions, as stated for the pair. The rule is
the one of `transport.py`; for the viscosity, logarithmic mixing in mole fractions, the sum is an
extended Grunberg-Nissan term. A pair without measurements adds nothing. T is kept in the measured
range of the pair. The parameters are in `data/mixture_fits.py`.
"""

from __future__ import annotations

import math
from typing import Any

from ..data.mixture_fits import PAIRS

RULES = ("ViscosityLiquid", "ThermalConductivityLiquid", "SurfaceTension")


class MeasuredMixture:
    """A mixture model times the factor of its measured pairs; the rest comes from the original."""

    def __init__(self, original: Any, pairs: list[tuple[int, int, tuple[float, ...]]]) -> None:
        self.original, self.pairs = original, pairs

    def __getattr__(self, attribute: str) -> Any:
        if attribute.startswith("__") or attribute in ("original", "pairs"):  # copies ask before the fields exist
            raise AttributeError(attribute)
        return getattr(self.original, attribute)

    def __call__(self, T: float, P: float, zs: list[float] | None = None, ws: list[float] | None = None) -> Any:
        return self.mixture_property(T, P, zs, ws)

    def mixture_property(self, T: float, P: float, zs: list[float] | None = None, ws: list[float] | None = None) -> Any:
        value = self.original.mixture_property(T, P, zs, ws)
        if not value or zs is None or ws is None:
            return value
        total = 0.0
        for i, j, (T_min, T_max, a, b, c, t, basis) in self.pairs:
            w = ws if basis else zs
            d = w[i] - w[j]
            total += w[i] * w[j] * (a + b * d + c * d * d + t * (min(max(T, T_min), T_max) - 298.15) / 100)
        return value * math.exp(total)


def install(props: Any, cas: list[str | None]) -> None:
    """After `transport.install`."""
    for name in RULES:
        fits = PAIRS.get(name, {})
        pairs = [(i, j, fits[first, second][0]) for i, first in enumerate(cas) for j, second in enumerate(cas)
                 if first and second and (first, second) in fits]
        if pairs:
            setattr(props, name + "Mixture", MeasuredMixture(getattr(props, name + "Mixture"), pairs))
