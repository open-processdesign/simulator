"""Activity models of the thermodynamics course: Margules, van Laar and regular solutions (T334–T337).

Margules with two constants and van Laar hold for one pair of components; each constant is the
logarithm of an activity coefficient at infinite dilution, A_12 = ln γ1∞ and A_21 = ln γ2∞:

    Margules:  G/RT = x1 x2 (A_21 x1 + A_12 x2)
    van Laar:  G/RT = A_12 A_21 x1 x2 / (A_12 x1 + A_21 x2)

(Smith, Van Ness, Abbott & Swihart, Introduction to Chemical Engineering Thermodynamics, ch. 13;
van Laar, Z. Phys. Chem. 72 (1910) 723.) The constants are taken as independent of temperature,
so the heat of mixing is zero.

Scatchard–Hildebrand regular solutions need no binary data. They use the liquid volume V and the
solubility parameter δ = sqrt((ΔHvap − RT) / V) of each component at 25 °C, for any number of
components: RT ln γ_i = V_i (δ_i − δ̄)², with δ̄ the average by volume fraction (Hildebrand, Prausnitz
& Scott, Regular and Related Solutions, 1970). The model itself is `thermo.RegularSolution`. The heat of
mixing equals the excess Gibbs energy.

Flory–Huggins (T336) adds the entropy of mixing molecules of different size to it, ln(V_i/V̄) + 1 − V_i/V̄ in
ln γ_i (Flory, J. Chem. Phys. 10 (1942) 51; Huggins, J. Phys. Chem. 46 (1942) 151); the model is
`thermo.FloryHuggins`. Polymer solutions, given by a chain length and χ, are in `opd_engine.polymer`.
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Any

import numpy as np
from thermo.activity import GibbsExcess
from thermo.regular_solution import FloryHuggins, RegularSolution

from . import activity_estimates

R = 8.31446261815324
BINARY = {"MARGULES": "margules_a", "VANLAAR": "vanlaar_a"}
SOLUBILITY = {"REGULAR": RegularSolution, "FLORY": FloryHuggins}
PACKAGES = frozenset({*BINARY, *SOLUBILITY})
_REFERENCE_T = 298.15
_LARGEST = 10.0  # |ln γ∞| of an estimate; larger values belong to pairs that hardly mix


class _BinaryModel(GibbsExcess):
    """G/RT = g(x1, x2) with constants that do not depend on temperature."""

    _model_attributes = ("a12", "a21")
    vectorized = False

    def __init__(self, T: float, xs: list[float], a12: float, a21: float) -> None:
        self.T, self.xs, self.N = T, [float(x) for x in xs], 2
        self.a12, self.a21 = float(a12), float(a21)

    def to_T_xs(self, T: float, xs: list[float]) -> _BinaryModel:
        return type(self)(T, xs, self.a12, self.a21)

    def _g(self) -> tuple[float, tuple[float, float], tuple[float, float, float]]:
        """g, its gradient, and its second derivatives 11, 12, 22, with x1 and x2 independent."""
        raise NotImplementedError

    def GE(self) -> float:
        return R * self.T * self._g()[0]

    def dGE_dxs(self) -> list[float]:
        return [R * self.T * d for d in self._g()[1]]

    def d2GE_dxixjs(self) -> list[list[float]]:
        a, b, c = (R * self.T * d for d in self._g()[2])
        return [[a, b], [b, c]]

    def dGE_dT(self) -> float:
        return R * self._g()[0]

    def d2GE_dTdxs(self) -> list[float]:
        return [R * d for d in self._g()[1]]

    def d2GE_dT2(self) -> float:
        return 0.0

    def d3GE_dT3(self) -> float:
        return 0.0


class Margules(_BinaryModel):
    model_id = 900  # thermo's own models end below

    def _g(self) -> tuple[float, tuple[float, float], tuple[float, float, float]]:
        (x1, x2), a, b = self.xs, self.a12, self.a21
        return (x1 * x2 * (b * x1 + a * x2),
                (2 * b * x1 * x2 + a * x2 * x2, b * x1 * x1 + 2 * a * x1 * x2),
                (2 * b * x2, 2 * b * x1 + 2 * a * x2, 2 * a * x1))


class VanLaar(_BinaryModel):
    model_id = 910

    def __init__(self, T: float, xs: list[float], a12: float, a21: float) -> None:
        super().__init__(T, xs, a12, a21)
        if self.a12 * self.a21 <= 0 and (self.a12 or self.a21):
            raise ValueError("Both van Laar constants must have the same sign")

    def _g(self) -> tuple[float, tuple[float, float], tuple[float, float, float]]:
        (x1, x2), a, b = self.xs, self.a12, self.a21
        if not a:
            return 0.0, (0.0, 0.0), (0.0, 0.0, 0.0)
        s = a * x1 + b * x2
        p = a * b
        return (p * x1 * x2 / s, (p * b * x2 * x2 / s**2, p * a * x1 * x1 / s**2),
                (-2 * p * p * x2 * x2 / s**3, 2 * p * p * x1 * x2 / s**3, -2 * p * p * x1 * x1 / s**3))


_MODELS = {"MARGULES": Margules, "VANLAAR": VanLaar}


def _shapes(package: str, a12: float, a21: float) -> Any:
    """ln γ of both components at the compositions of `activity_estimates`."""
    x1, x2 = activity_estimates._X, 1 - activity_estimates._X
    if package == "MARGULES":
        return np.concatenate((x2**2 * (a12 + 2 * (a21 - a12) * x1), x1**2 * (a21 + 2 * (a12 - a21) * x2)))
    s = a12 * x1 + a21 * x2
    return np.concatenate((a12 * (a21 * x2 / s) ** 2, a21 * (a12 * x1 / s) ** 2))


@lru_cache(maxsize=1024)
def estimate(package: str, cas_i: str, cas_j: str,
             size: tuple[tuple[float, float], tuple[float, float]] | None = None) -> tuple[float, float, str] | None:
    """A_ij, A_ji and their origin: fitted to ln γ of another table of the pair, else to UNIFAC."""
    from chemicals import Tb
    from scipy.optimize import least_squares

    boiling = [Tb(c) for c in (cas_i, cas_j)]
    if None in boiling:
        return None
    T = min(max(sum(boiling) / 2, _REFERENCE_T), 423.15)
    found = activity_estimates._target(package, (cas_i, cas_j), size, T)
    if found is None or not np.all(np.isfinite(found[0])):
        return None
    wanted, reference = found
    if package == "MARGULES":  # linear in both constants
        basis = np.column_stack([_shapes(package, 1.0, 0.0), _shapes(package, 0.0, 1.0)])
        best = np.linalg.lstsq(basis, wanted, rcond=None)[0]
    else:
        # The constants share the sign of the mean deviation from ideality; their logarithms are free.
        sign = 1.0 if wanted.mean() >= 0 else -1.0
        fit = least_squares(lambda p: _shapes(package, *(sign * np.exp(p))) - wanted, [-1.0, -1.0],
                            bounds=(-14.0, math.log(_LARGEST)))
        best = sign * np.exp(fit.x)
    error = math.sqrt(np.mean((_shapes(package, *best) - wanted) ** 2))
    if error > activity_estimates._WORST_WILSON or np.max(np.abs(best)) >= 0.999 * _LARGEST:
        return None
    return float(f"{best[0]:.4g}"), float(f"{best[1]:.4g}"), reference


def rows(fs: Any, size_of: Any) -> list[dict[str, Any]]:
    """A_ij and A_ji per pair: document → estimate → 0 ("missing")."""
    name = BINARY[fs.thermo.package]
    given = {(p.i, p.j): (p.value, p.source) for p in fs.thermo.binary_parameters if p.name.lower() == name}
    out = []
    comps = fs.components
    for m in range(len(comps)):
        for n in range(m + 1, len(comps)):
            ci, cj = comps[m], comps[n]
            guess = None
            # One entered constant does not fit an estimated partner.
            if (ci.id, cj.id) not in given and (cj.id, ci.id) not in given and ci.cas and cj.cas:
                sizes = [size_of(c.cas) for c in (ci, cj)]
                guess = estimate(fs.thermo.package, ci.cas, cj.cas, None if None in sizes else tuple(zip(*sizes)))
            for i, j, k in ((ci.id, cj.id, 0), (cj.id, ci.id, 1)):
                value, source = given.get((i, j), (guess[k], "estimated") if guess else (0.0, "missing"))
                row = {"i": i, "j": j, "name": name, "value": value, "source": source}
                if source == "estimated" and guess:
                    row["reference"] = guess[2]
                out.append(row)
    return out


def binary_model(package: str, table: list[dict[str, Any]]) -> GibbsExcess:
    return _MODELS[package](_REFERENCE_T, [0.5, 0.5], table[0]["value"], table[1]["value"])


def regular_model(ids: list[str], props: Any, package: str = "REGULAR") -> RegularSolution | FloryHuggins:
    """Volumes and solubility parameters at 25 °C, where every component must be a liquid with known data."""
    volumes, deltas = [], []
    for cid, volume, heat in zip(ids, props.VolumeLiquids, props.EnthalpyVaporizations):
        V, H = volume.T_dependent_property(_REFERENCE_T), heat.T_dependent_property(_REFERENCE_T)
        if not V or not H or H <= R * _REFERENCE_T:
            raise ValueError(f"regular solutions need the liquid volume and the heat of vaporisation at 25 °C of {cid}")
        volumes.append(float(V))
        deltas.append(math.sqrt((H - R * _REFERENCE_T) / V))
    n = len(ids)
    return SOLUBILITY[package](T=_REFERENCE_T, xs=[1.0 / n] * n, Vs=volumes, SPs=deltas)
