"""Ideal-gas formation data of database components (T184).

`thermo` fills ΔHf and ΔGf from `chemicals`. `data/formation.py` replaces entries that other sources
contradict, fills gaps with estimates, and names the source.
"""

from __future__ import annotations

from typing import Any

from chemicals.reaction import Hfg_methods

from ..data.formation import FORMATION

T_REF = 298.15
_ESTIMATES = frozenset({"Joback", "structure"})


def correct(constants: Any, cas_numbers: list[str | None]) -> None:
    """Write the values of the table into a `ChemicalConstantsPackage`."""
    for k, cas in enumerate(cas_numbers):
        found = FORMATION.get(cas) if cas else None
        if found is None:
            continue
        H, G = found[:2]
        constants.Hfgs[k], constants.Gfgs[k] = float(H), None if G is None else float(G)
        constants.Sfgs[k] = None if G is None else (H - G) / T_REF


def estimated(cas: str | None) -> bool:
    """Whether the formation data of a database component rest on an estimate."""
    if not cas:
        return False
    if cas in FORMATION:
        return not _ESTIMATES.isdisjoint(FORMATION[cas][2:])
    return Hfg_methods(cas)[:1] == ["JOBACK"]
