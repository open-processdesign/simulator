"""UNIFAC group assignments and interactions (T181, T185, T365).

Groups: DDBST's published assignments, else the split by structure in `data/unifac_groups.py`.

Interactions: the published tables of original UNIFAC and modified UNIFAC (Dortmund). They have
gaps, and `thermo` computes a gap as "no interaction" without saying so. A mixture with a gap
therefore takes all its interactions from UNIFAC 2.0 (Hayer et al., Chem. Eng. J. 504 (2025)
158667) or modified UNIFAC 2.0 (Hayer, Hasse & Jirasek, Ind. Eng. Chem. Res. 64 (2025) 10304),
which complete the tables by matrix completion. The two sets are not mixed: a completed value fits
the others of its own set. The same goes for a mixture with an interaction that is published but
misses measured equilibria (`data/unifac_contradicted.py`, D435).
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from thermo import unifac as unifac_data
from thermo.unifac import UNIFAC, UNIFAC_group_assignment_DDBST

from ..data import unifac_contradicted, unifac_groups

#: (Dortmund, main group, main group) by name, in alphabetical order
CONTRADICTED = {(dortmund, *pair) for dortmund, table in ((False, unifac_contradicted.UNIFAC), (True, unifac_contradicted.DORTMUND)) for pair in table}


@lru_cache(maxsize=4096)
def _groups(cas: str, dortmund: bool) -> tuple[tuple[int, int], ...]:
    found = UNIFAC_group_assignment_DDBST(cas, "MODIFIED_UNIFAC" if dortmund else "UNIFAC")
    if not found:
        found = (unifac_groups.DORTMUND if dortmund else unifac_groups.UNIFAC).get(cas, {})
    return tuple(sorted(found.items()))


def groups(cas: str | None, dortmund: bool) -> dict[int, int]:
    """Subgroup counts of a component, empty if it has no assignment."""
    return dict(_groups(cas, dortmund)) if cas else {}


def subgroups(dortmund: bool) -> dict[int, Any]:
    return unifac_data.DOUFSG if dortmund else unifac_data.UFSG


def gaps(assigned: list[dict[int, int]], dortmund: bool) -> list[tuple[str, str]]:
    """Pairs of main groups of the mixture without a published interaction, by name."""
    table = subgroups(dortmund)
    published = unifac_data.DOUFIP2016 if dortmund else unifac_data.UFIP
    mains = {table[k].main_group_id: table[k].main_group for counts in assigned for k in counts}
    order = sorted(mains)
    return [(mains[a], mains[b]) for k, a in enumerate(order) for b in order[k + 1:]
            if b not in published.get(a, {}) or a not in published.get(b, {})]


def contradicted(assigned: list[dict[int, int]], dortmund: bool) -> list[tuple[str, str]]:
    """Pairs of main groups that meet between two components and whose published interaction misses the measurements."""
    table = subgroups(dortmund)
    names = [{table[k].main_group for k in counts} for counts in assigned]
    pairs = {(min(a, b), max(a, b)) for i, one in enumerate(names) for other in names[i + 1:] for a in one for b in other
             if not ({a, b} <= one and {a, b} <= other)}
    return sorted(p for p in pairs if (dortmund, *p) in CONTRADICTED)


def model(assigned: list[dict[int, int]], dortmund: bool, T: float, completed: bool) -> UNIFAC:
    """The method for a mixture, with the published or the completed interactions."""
    if completed:
        interactions = unifac_data.DOUF2IP if dortmund else unifac_data.UF2IP
    else:
        interactions = unifac_data.DOUFIP2016 if dortmund else unifac_data.UFIP
    n = len(assigned)
    return UNIFAC.from_subgroups(T=T, xs=[1.0 / n] * n, chemgroups=assigned, subgroups=subgroups(dortmund),
                                 interaction_data=interactions, version=int(dortmund))


def binary_model(cas_i: str, cas_j: str, dortmund: bool, T: float) -> tuple[UNIFAC, bool] | None:
    """The method for one pair and whether it needed the completed interactions; None without groups."""
    assigned = [groups(cas_i, dortmund), groups(cas_j, dortmund)]
    if not all(assigned):
        return None
    completed = bool(gaps(assigned, dortmund) or contradicted(assigned, dortmund))
    return model(assigned, dortmund, T, completed), completed
