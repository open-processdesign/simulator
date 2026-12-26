"""Binary NRTL, Wilson and UNIQUAC parameters for pairs that the model's own table lacks (T181).

The activity coefficients of the pair come from the first of these that knows it:

1. ChemSep's table of another of the three models, which was fitted to measurements;
2. PC-SAFT with the k_ij that Rehner et al. fitted to measurements of the pair, without water (`pcsaft_pairs`, D811);
3. modified UNIFAC (Dortmund), then original UNIFAC, then the same two with the completed
   interactions of UNIFAC 2.0 (see `group_models`).

The model is fitted to ln γ of both components over the whole composition range at one
temperature, the mean of the two boiling points within 25 to 150 °C. This is what commercial
simulators do with "estimate missing parameters by UNIFAC".
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Any, Callable, NamedTuple

import numpy as np
from thermo.interaction_parameters import IPDB

from . import pcsaft_pairs
from .group_models import binary_model

_X = pcsaft_pairs.X
_ALPHAS = (0.3, 0.2)
_LIMIT = 5000.0  # K, the bound of the regression too
_STARTS = ((0.0, 0.0), (400.0, 400.0), (800.0, -100.0), (-100.0, 800.0))
# Largest rms error of the fit in ln γ. Wilson cannot follow a mixture that splits into two liquids.
_WORST_FIT = 0.5
_WORST_WILSON = 0.15
# A table that differs more than this from PC-SAFT or UNIFAC (rms of ln γ) is taken as wrong, e.g. UNIQUAC for
# acetaldehyde and water; 9 of 10 pairs of the NRTL table differ by less than 0.4.
_LARGEST_DIFFERENCE = 1.0


class Estimate(NamedTuple):
    b: tuple[float, float]  # b_ij, b_ji in K
    a: tuple[float, float]  # Wilson a_ij, a_ji
    alpha: float
    reference: str


def _nrtl(b12: float, b21: float, alpha: float, T: Any, x: Any = _X, a: tuple[float, float] = (0.0, 0.0)) -> Any:
    """ln γ of the first, then of the second component, τ = a + b/T; `T` may be an array beside `x`."""
    t12, t21 = a[0] + b12 / T, a[1] + b21 / T
    g12, g21 = np.exp(-alpha * t12), np.exp(-alpha * t21)
    x1, x2 = x, 1 - x
    first, second = x1 + x2 * g21, x2 + x1 * g12
    return np.concatenate((x2**2 * (t21 * (g21 / first) ** 2 + t12 * g12 / second**2),
                           x1**2 * (t12 * (g12 / second) ** 2 + t21 * g21 / first**2)))


def _wilson(b12: float, b21: float, a: tuple[float, float], T: Any, x: Any = _X) -> Any:
    l12, l21 = np.exp(a[0] + b12 / T), np.exp(a[1] + b21 / T)
    x1, x2 = x, 1 - x
    first, second = x1 + l12 * x2, x2 + l21 * x1
    bracket = l12 / first - l21 / second
    return np.concatenate((-np.log(first) + x2 * bracket, -np.log(second) - x1 * bracket))


def _uniquac(b12: float, b21: float, size: tuple[tuple[float, float], tuple[float, float]], T: Any, x: Any = _X) -> Any:
    (r1, r2), (q1, q2) = size
    t12, t21 = np.exp(b12 / T), np.exp(b21 / T)
    x1, x2 = x, 1 - x
    out = []
    for xa, xb, ra, rb, qa, qb, tab, tba in ((x1, x2, r1, r2, q1, q2, t12, t21), (x2, x1, r2, r1, q2, q1, t21, t12)):
        r, q = xa * ra + xb * rb, xa * qa + xb * qb
        theta_a, theta_b = xa * qa / q, xb * qb / q
        ratio = (ra / r) / (qa / q)
        combinatorial = 1 - ra / r + np.log(ra / r) - 5 * qa * (1 - ratio + np.log(ratio))
        own, other = theta_a + theta_b * tba, theta_b + theta_a * tab
        out.append(combinatorial + qa * (1 - np.log(own) - theta_a / own - theta_b * tab / other))
    return np.concatenate(out)


def _table(model: str, cas: tuple[str, str], key: str) -> tuple[float, float] | None:
    name = f"ChemSep {model}"
    if not IPDB.has_ip_specific(name, list(cas), key):
        return None
    matrix = IPDB.get_ip_asymmetric_matrix(name, list(cas), key)
    return float(matrix[0][1]), float(matrix[1][0])


def _measured(model: str, cas: tuple[str, str], size: Any, T: float) -> tuple[Any, str] | None:
    if model != "NRTL" and (b := _table("NRTL", cas, "bij")):
        alpha = _table("NRTL", cas, "alphaij")
        return _nrtl(*b, alpha[0], T), "ChemSep NRTL"
    if model != "Wilson" and (b := _table("Wilson", cas, "bij")):
        return _wilson(*b, _table("Wilson", cas, "aij"), T), "ChemSep Wilson"
    if model != "UNIQUAC" and size and (b := _table("UNIQUAC", cas, "bij")):
        return _uniquac(*b, size, T), "ChemSep UNIQUAC"
    return None


def _target(model: str, cas: tuple[str, str], size: Any, T: float) -> tuple[Any, str] | None:
    """ln γ of i, then of j, at the compositions _X, and where they come from."""
    measured = _measured(model, cas, size, T)
    predicted = _predicted(cas, T)
    if predicted and (measured is None or math.sqrt(np.mean((measured[0] - predicted[0]) ** 2)) > _LARGEST_DIFFERENCE):
        return predicted
    return measured


def _predicted(cas: tuple[str, str], T: float) -> tuple[Any, str] | None:
    """The same from PC-SAFT, else from groups."""
    if (liquid := pcsaft_pairs.ln_gammas(*cas, T)) is not None:
        return np.array(liquid), pcsaft_pairs.REFERENCE
    found = [(m, name) for dortmund, name in ((True, "Dortmund UNIFAC"), (False, "UNIFAC"))
             if (m := binary_model(*cas, dortmund, T)) is not None]
    if not found:
        return None
    (groups, completed), name = min(found, key=lambda f: f[0][1])  # published interactions first
    gammas = [groups.to_T_xs(T, [float(x), float(1 - x)]).gammas() for x in _X]
    return np.log(np.array(gammas).T.reshape(-1)), name.replace("UNIFAC", "UNIFAC 2.0") if completed else name


@lru_cache(maxsize=4096)
def estimate(model: str, cas_i: str, cas_j: str, size: tuple[tuple[float, float], tuple[float, float]] | None = None,
             volumes: tuple[float, float] | None = None) -> Estimate | None:
    """Parameters of `model` ("NRTL", "Wilson", "UNIQUAC") for a pair, or None.

    `size` holds r and q of both components, `volumes` their liquid molar volumes (Wilson)."""
    from scipy.optimize import least_squares

    T = pcsaft_pairs.temperature(cas_i, cas_j)
    if T is None or (model == "UNIQUAC" and size is None):
        return None
    found = _target(model, (cas_i, cas_j), size, T)
    if found is None or not np.all(np.isfinite(found[0])):
        return None
    wanted, reference = found
    a = (math.log(volumes[1] / volumes[0]), math.log(volumes[0] / volumes[1])) if volumes else (0.0, 0.0)
    functions: list[tuple[float, Callable[..., Any]]]
    if model == "NRTL":
        functions = [(alpha, lambda b, alpha=alpha: _nrtl(*b, alpha, T)) for alpha in _ALPHAS]
    elif model == "Wilson":
        functions = [(0.0, lambda b: _wilson(*b, a, T))]
    else:
        functions = [(0.0, lambda b: _uniquac(*b, size, T))]
    sign = 1.0 if model == "NRTL" else -1.0
    best = None
    for alpha, function in functions:
        for start in _STARTS:
            fit = least_squares(lambda b: function(b) - wanted, [sign * s for s in start], bounds=(-_LIMIT, _LIMIT), x_scale=300.0)
            if best is None or fit.cost < 0.98 * best[0]:
                best = (fit.cost, fit.x, alpha)
            if best[0] < 1e-3:  # rms 0.01: no better start is needed
                break
        if best[0] < 1e-3:
            break
    error = math.sqrt(2 * best[0] / len(wanted))
    if error > (_WORST_WILSON if model == "Wilson" else _WORST_FIT):
        return None
    return Estimate((round(float(best[1][0]), 2), round(float(best[1][1]), 2)), a, best[2], reference)
