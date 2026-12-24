"""Does a boiling liquid split into two? (T395)

The columns calculate one liquid on every stage. Where the liquid would split, their K-values belong to a metastable liquid and the
profile can be wrong or not converge at all. `splits(liquid, T, P, x)` tells whether a second liquid is stable: the tangent plane
criterion of Michelsen, Fluid Phase Equilib. 9 (1982) 1, with successive substitution

    ln W_i = ln x_i + ln φ_i(x) − ln φ_i(W/ΣW),   unstable when ΣW > 1

from a start near every pure component. φ is that of the liquid of the property package, so for activity models the difference is that of ln γ.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .calc.core import Issue, warning

# Methods with an activity model that can give two liquids; Wilson's equation cannot.
_CAN_SPLIT = frozenset({"NRTL", "UNIQUAC", "UNIFAC", "UNIFAC_DORTMUND", "MARGULES", "VANLAAR", "REGULAR"})

_MARGIN = 1e-6  # ΣW − 1 that counts as a second liquid
_SAME = 1e-3  # largest difference in mole fraction at which a trial liquid is the feed again


def splits(liquid: Any, T: float, P: float, x: Any) -> bool:
    x = np.maximum(np.asarray(x, dtype=float), 1e-15)
    x = x / x.sum()
    known = np.log(x) + np.array(liquid.to(T=T, P=P, zs=[float(a) for a in x]).lnphis())
    for k in range(len(x)):
        if x[k] < 1e-6:
            continue
        w = 0.02 * x
        w[k] += 0.98
        for _ in range(100):
            trial = w / w.sum()
            new = np.exp(known - np.array(liquid.to(T=T, P=P, zs=[float(a) for a in trial]).lnphis()))
            change = float(np.abs(np.log(new / w)).max())
            w = new
            if change < 1e-8 or float(np.abs(w / w.sum() - x).max()) < 1e-5:
                break
        if w.sum() > 1 + _MARGIN and float(np.abs(w / w.sum() - x).max()) > _SAME:
            return True
    return False


def two_liquids(unit: str, th: Any, T: Any, P: Any, x: Any) -> list[Issue]:
    """A warning with the stages of a column whose liquid would split; T, P and x (or component flows) from the top."""
    if th.package not in _CAN_SPLIT:
        return []
    stages = [j + 1 for j in range(len(T)) if splits(th.flasher.liquid, float(T[j]), float(P[j]), x[j])]
    return [warning("column_two_liquids", unit, first=stages[0], last=stages[-1], count=len(stages))] if stages else []


def one_liquid_splits(th: Any, state: Any) -> bool:
    """Would the only liquid of a flash split? Then its temperature and vapour are those of a metastable liquid."""
    liquids = getattr(state, "liquids", None) or []
    return th.package in _CAN_SPLIT and len(liquids) == 1 and len(state.zs) > 1 and splits(th.flasher.liquid, state.T, state.P, liquids[0].zs)
