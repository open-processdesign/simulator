"""UNIFAC group assignments and interactions (tables shipped with `thermo`)."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from thermo import unifac as unifac_data
from thermo.unifac import UNIFAC, UNIFAC_group_assignment_DDBST


@lru_cache(maxsize=4096)
def _groups(cas: str, dortmund: bool) -> tuple[tuple[int, int], ...]:
    found = UNIFAC_group_assignment_DDBST(cas, "MODIFIED_UNIFAC" if dortmund else "UNIFAC")
    return tuple(sorted(found.items()))


def groups(cas: str | None, dortmund: bool) -> dict[int, int]:
    """Subgroup counts of a component, empty if it has no assignment."""
    return dict(_groups(cas, dortmund)) if cas else {}


def subgroups(dortmund: bool) -> dict[int, Any]:
    return unifac_data.DOUFSG if dortmund else unifac_data.UFSG


def binary_model(cas_i: str, cas_j: str, dortmund: bool, T: float) -> UNIFAC | None:
    """The method for one pair, or None without groups or with an unpublished interaction."""
    assigned = [groups(cas_i, dortmund), groups(cas_j, dortmund)]
    if not all(assigned):
        return None
    table = subgroups(dortmund)
    interactions = unifac_data.DOUFIP2016 if dortmund else unifac_data.UFIP
    mains = {table[k].main_group_id for counts in assigned for k in counts}
    if any(a != b and b not in interactions.get(a, {}) for a in mains for b in mains):
        return None
    return UNIFAC.from_subgroups(T=T, xs=[0.5, 0.5], chemgroups=assigned, subgroups=table,
                                 interaction_data=interactions, version=int(dortmund))
