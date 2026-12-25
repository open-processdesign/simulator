"""Components of the salt solution method (T359): salts, acids and bases, their crystals, and reactions between them.

The components of a stream are what the user put in the list; the ions and molecules in the water follow from them (`adapters/pitzer.py`). Several sets
of components can describe one solution: HCl with NaOH is NaCl with water. `Reactions.settle` always writes a solution in the same way, so that streams
can be added, compared and used as unknowns: of all sets of flows ≥ 0 that hold the same ions it takes the one with the smallest cost. Free acids and
bases cost most, dissolved gases less, salts least, so neutralisation and precipitation show in the flows of the components. This is a linear programme;
its few optimal bases do not depend on the flows and are found once.

Enthalpies of formation of the crystals at 298.15 K: CRC Handbook of Chemistry and Physics, in the tables of `chemicals` (MIT), as for the ions in
`data/electrolytes.py`. Hydrates: Robie and Hemingway, U.S. Geological Survey Bulletin 2131 (1995); CaCl₂ with water: the values listed
at https://en.wikipedia.org/wiki/Calcium_chloride. Where the table has None the heat of solution comes from the slope of the solubility constant and is
less certain (`Component.estimated`). Heat capacities of the crystals: CRC Handbook,
Perry's Handbook (table 2-151); an estimate where a hydrate has none: the anhydrous salt and ice for its water.

Double salts (T1341) are components of their own: a stream may hold their crystals, and in water they count as the salts they are made of. Enthalpies of
formation: schoenite, D. D. Wagman et al., J. Phys. Chem. Ref. Data 11, suppl. 2 (1982), as quoted in Chem. Thermodyn. Therm. Anal. 8 (2022) 100085;
leonite, S. K. Bhattacharia et al., Fluid Phase Equilib. 404 (2015) 141; bloedite, solution calorimetry, RSC Adv. (2021), doi 10.1039/D0RA09501J;
syngenite with its heat capacity, B. Lothenbach and F. Winnefeld (2006) as in Cemdata07. The others are written as heats of solution at 298.15 K, from
Thermoddem V1.10 (BRGM; P. Blanc et al., Appl. Geochem. 27 (2012) 2107), in `_DISSOLUTION`; trona too, whose 9.56 kJ/mol (with H⁺ to two HCO₃⁻) is
in the table as an enthalpy of formation. CAS numbers of bloedite and leonite: no open list to compare
with was found.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import combinations
from typing import Any

import numpy as np

from ..calc.electrolyte_flash import _solid_ln_k, molar_mass
from ..data.electrolytes import IONS, SOLIDS
from ..electrolytes import SUBSTANCES
from .pitzer import in_masters, solid_in_masters

R, T0 = 8.314462618, 298.15
WATER = "7732-18-5"
_H_WATER, _CP_ICE = -285830.0, 37.9  # J/mol (CRC), J/(mol K)

# CAS number: (name, formula, enthalpy of formation of the crystals in J/mol, heat capacity of the crystals in J/(mol K)).
# The order decides between two ways to write one solution: the first salts are taken first.
_TABLE: dict[str, tuple[str, str, float | None, float | None]] = {
    "471-34-1": ("Calcium carbonate", "CaCO3", -1207600.0, 83.5),
    "7727-43-7": ("Barium sulfate", "BaSO4", -1473200.0, 101.8),
    "1305-62-0": ("Calcium hydroxide", "Ca(OH)2", -985200.0, 87.5),
    "1309-42-8": ("Magnesium hydroxide", "Mg(OH)2", -924500.0, 77.0),
    "7778-18-9": ("Calcium sulfate", "CaSO4", -1434500.0, 99.7),
    "7647-14-5": ("Sodium chloride", "NaCl", -411200.0, 50.5),
    "7447-40-7": ("Potassium chloride", "KCl", -436500.0, 51.3),
    "12125-02-9": ("Ammonium chloride", "NH4Cl", -314400.0, 84.1),
    "7631-99-4": ("Sodium nitrate", "NaNO3", -467900.0, 92.9),
    "7757-79-1": ("Potassium nitrate", "KNO3", -494600.0, 96.4),
    "6484-52-2": ("Ammonium nitrate", "NH4NO3", None, 139.3),
    "7757-82-6": ("Sodium sulfate", "Na2SO4", -1387100.0, 128.2),
    "7778-80-5": ("Potassium sulfate", "K2SO4", -1437800.0, 131.5),
    "7783-20-2": ("Ammonium sulfate", "(NH4)2SO4", -1180900.0, 187.5),
    "7487-88-9": ("Magnesium sulfate", "MgSO4", None, 96.5),
    "497-19-8": ("Sodium carbonate", "Na2CO3", None, 112.3),
    "584-08-7": ("Potassium carbonate", "K2CO3", None, 114.4),
    "144-55-8": ("Sodium bicarbonate", "NaHCO3", -950800.0, 87.6),
    "298-14-6": ("Potassium bicarbonate", "KHCO3", -963200.0, None),
    "10043-52-4": ("Calcium chloride", "CaCl2", None, 72.9),
    "7786-30-3": ("Magnesium chloride", "MgCl2", None, 71.4),
    "10361-37-2": ("Barium chloride", "BaCl2", None, 75.1),
    "10124-37-5": ("Calcium nitrate", "Ca(NO3)2", None, 149.4),
    "10377-60-3": ("Magnesium nitrate", "Mg(NO3)2", None, 141.9),
    # Crystals with water.
    "10101-41-4": ("Calcium sulfate dihydrate (gypsum)", "CaSO4:2H2O", -2023000.0, 195.8),
    "7727-73-3": ("Sodium sulfate decahydrate", "Na2SO4:10H2O", -4327300.0, None),
    "5968-11-6": ("Sodium carbonate monohydrate", "Na2CO3:H2O", -1429700.0, None),
    "6132-02-1": ("Sodium carbonate decahydrate", "Na2CO3:10H2O", None, None),
    "14168-73-1": ("Magnesium sulfate monohydrate", "MgSO4:H2O", None, None),
    "17830-18-1": ("Magnesium sulfate hexahydrate", "MgSO4:6H2O", None, None),
    "10034-99-8": ("Magnesium sulfate heptahydrate", "MgSO4:7H2O", -3388700.0, 372.4),
    "10035-04-8": ("Calcium chloride dihydrate", "CaCl2:2H2O", -1403980.0, None),
    "7774-34-7": ("Calcium chloride hexahydrate", "CaCl2:6H2O", -2608010.0, None),
    "7791-18-6": ("Magnesium chloride hexahydrate", "MgCl2:6H2O", None, 322.6),
    "13477-34-4": ("Calcium nitrate tetrahydrate", "Ca(NO3)2:4H2O", None, None),
    # Double salts.
    "16349-83-0": ("Tripotassium sodium sulfate (glaserite)", "NaK3(SO4)2", None, None),
    "15083-77-9": ("Magnesium sodium sulfate tetrahydrate (astrakanite)", "Na2Mg(SO4)2:4H2O", -3896400.0, None),
    "15491-86-8": ("Magnesium potassium sulfate hexahydrate (schoenite)", "K2Mg(SO4)2:6H2O", -4540000.0, None),
    "15226-80-9": ("Magnesium potassium sulfate tetrahydrate (leonite)", "K2Mg(SO4)2:4H2O", -3942550.0, None),
    "1318-27-0": ("Magnesium potassium chloride hexahydrate (carnallite)", "KMgCl3:6H2O", None, None),
    "1318-72-5": ("Magnesium potassium chloride sulfate trihydrate (kainite)", "KMgClSO4:3H2O", None, None),
    "13780-13-7": ("Calcium potassium sulfate monohydrate (syngenite)", "K2Ca(SO4)2:H2O", -3172000.0, 272.8),
    "13767-89-0": ("Calcium sodium sulfate (glauberite)", "Na2Ca(SO4)2", None, None),
    "6106-20-3": ("Sodium sesquicarbonate dihydrate (trona)", "Na3H(CO3)2:2H2O", -2685500.0, None),
    # Gases, acids and bases: always dissolved.
    "124-38-9": ("Carbon dioxide", "CO2", None, None),
    "7664-41-7": ("Ammonia", "NH3", None, None),
    "7647-01-0": ("Hydrochloric acid", "HCl", None, None),
    "7697-37-2": ("Nitric acid", "HNO3", None, None),
    "7664-93-9": ("Sulfuric acid", "H2SO4", None, None),
    "1310-73-2": ("Sodium hydroxide", "NaOH", None, 59.5),
    "1310-58-3": ("Potassium hydroxide", "KOH", None, 68.9),
}
# Double salts as ions, without their crystal water; and J/mol of their solution in much water where no enthalpy of formation is at hand.
_DOUBLE: dict[str, dict[str, float]] = {
    "NaK3(SO4)2": {"Na+": 1.0, "K+": 3.0, "SO4-2": 2.0},
    "Na2Mg(SO4)2": {"Na+": 2.0, "Mg+2": 1.0, "SO4-2": 2.0},
    "K2Mg(SO4)2": {"K+": 2.0, "Mg+2": 1.0, "SO4-2": 2.0},
    "KMgCl3": {"K+": 1.0, "Mg+2": 1.0, "Cl-": 3.0},
    "KMgClSO4": {"K+": 1.0, "Mg+2": 1.0, "Cl-": 1.0, "SO4-2": 1.0},
    "K2Ca(SO4)2": {"K+": 2.0, "Ca+2": 1.0, "SO4-2": 2.0},
    "Na2Ca(SO4)2": {"Na+": 2.0, "Ca+2": 1.0, "SO4-2": 2.0},
    "Na3H(CO3)2": {"Na+": 3.0, "HCO3-": 1.0, "CO3-2": 1.0},
}
# Thermoddem counts glaserite as K6Na2(SO4)4 (78.36 kJ).
_DISSOLUTION = {"NaK3(SO4)2": 39180.0, "KMgCl3:6H2O": 9340.0, "KMgClSO4:3H2O": -12950.0, "Na2Ca(SO4)2": -13160.0}
GASES = {"CO2", "NH3"}
_FREE = {"HCl", "HNO3", "H2SO4", "NaOH", "KOH", "Ca(OH)2", "Mg(OH)2"}


@dataclass(frozen=True)
class Component:
    cas: str
    name: str
    formula: str
    ions: dict[str, float]  # what it gives to the water, as the species of `pitzer.equilibrate`; crystal water as H2O
    mw: float  # kg/mol
    crystals: tuple[str, ...]  # names in `SOLIDS`, the usual one first
    cp: float | None  # of the crystals, J/(mol K)
    estimated: bool  # heat of solution from the slope of the solubility constant


def _component(cas: str) -> Component:
    if cas == WATER:
        return Component(cas, "Water", "H2O", {"H2O": 1.0}, molar_mass("H2O"), (), None, False)
    name, formula, formation, cp = _TABLE[cas]
    salt, _, water = formula.partition(":")
    ions = dict(SUBSTANCES.get(salt) or _DOUBLE.get(salt) or {"Ba(OH)2": {}, "Mg(OH)2": {"Mg+2": 1.0, "OH-": 2.0}, "BaSO4": {"Ba+2": 1.0, "SO4-2": 1.0}}[salt])
    if water:
        ions["H2O"] = float(water.removesuffix("H2O") or 1)
    crystals = tuple(sorted((n for n, row in SOLIDS.items() if row[0] == formula and row[3]), key=lambda n: _solid_ln_k(n, T0)))
    if cp is None and crystals:
        anhydrous = next((row[3] for row in _TABLE.values() if row[1] == salt), None)
        cp = (anhydrous or 1000.0 * molar_mass(salt)) + ions.get("H2O", 0.0) * _CP_ICE
    return Component(cas, name, formula, ions, molar_mass(formula), crystals, cp, bool(crystals) and formation is None and formula not in _DISSOLUTION)


def masters(ions: dict[str, float]) -> dict[str, float]:
    """Ions and molecules as the ions that hold the amounts, with water."""
    out: dict[str, float] = {}
    for name, n in ions.items():
        for master, k in in_masters(name).items():
            out[master] = out.get(master, 0.0) + n * k
    return {k: v for k, v in out.items() if abs(v) > 1e-12}


COMPONENTS: dict[str, Component] = {cas: _component(cas) for cas in (WATER, *_TABLE)}


def crystal_enthalpy(cas: str) -> float:
    """J/mol of the crystals at 298.15 K from liquid water and the ions of the masters at infinite dilution."""
    part, formation = COMPONENTS[cas], _TABLE[cas][2]
    if formation is not None:
        return formation - sum(n * (_H_WATER if ion == "H2O" else IONS[ion][0]) for ion, n in solid_in_masters(part.crystals[0]).items())
    if part.formula in _DISSOLUTION:
        return -_DISSOLUTION[part.formula]
    d = 0.05
    return -R * T0 * T0 * (_solid_ln_k(part.crystals[0], T0 + d) - _solid_ln_k(part.crystals[0], T0 - d)) / (2 * d)


def _cost(part: Component) -> float:
    """Of one mole in the liquid; the small parts make every choice a clear one."""
    if part.formula == "H2O":
        return 0.0
    if part.formula in GASES:
        return 30.0 + (1.0 if part.formula == "NH3" else 0.0)
    charge = sum(n * (int(ion.partition("+")[2] or 1)) for ion, n in part.ions.items() if "+" in ion)
    if part.formula in _FREE:
        return charge * 100.0
    place = list(_TABLE).index(part.cas)
    # A double salt is dearer than the salts it is made of: in water there is no difference between them.
    double = 0.5 if part.formula.partition(":")[0] in _DOUBLE else 0.0
    return charge * (1.0 + 1e-3 * math.sqrt(place + 2)) + 0.05 * part.ions.get("H2O", 0.0) + double


class Incomplete(ValueError):
    """The ions of a solution cannot be written with the components of the list."""


class Reactions:
    """The components of one flowsheet as ions, and one way to write each solution."""

    def __init__(self, parts: list[Component]) -> None:
        self.parts = parts
        rows = [masters(p.ions) for p in parts]
        self.names = [m for m in dict.fromkeys(k for r in rows for k in r) if m != "H+"]  # H+ follows from the charge
        self.matrix = np.array([[r.get(m, 0.0) for r in rows] for m in self.names])
        self.rank = int(np.linalg.matrix_rank(self.matrix))
        self.free = len(parts) - self.rank  # number of independent reactions
        self._bases: list[tuple[list[int], Any]] = []
        if self.free:
            self._find_bases()
        # What balances cannot tell apart: the reactions, as orthogonal directions.
        self.reactions = np.linalg.svd(self.matrix)[2][self.rank:]

    def _find_bases(self) -> None:
        cost = np.array([_cost(p) for p in self.parts])
        for basis in combinations(range(len(self.parts)), self.rank):
            columns = self.matrix[:, basis]
            if np.linalg.matrix_rank(columns) < self.rank:
                continue
            inverse = np.linalg.pinv(columns)
            if np.all(cost - cost[list(basis)] @ inverse @ self.matrix > -1e-9):
                self._bases.append((list(basis), inverse))

    def settle(self, flows: list[float]) -> list[float]:
        """The same ions in the usual way of writing. `flows` may hold negative ones, such as a salt that has settled from others."""
        if not self.free:
            if min(flows) < -1e-12 * max(sum(flows), 1e-300):
                raise Incomplete
            return [max(n, 0.0) for n in flows]
        size = max(sum(abs(n) for n in flows), 1e-300)
        ions = self.matrix @ np.array(flows)
        best, least = None, -math.inf
        for basis, inverse in self._bases:
            found = inverse @ ions
            if (low := float(found.min())) > least:
                best, least = (basis, found), low
        if best is None or least < -1e-12 * size:
            raise Incomplete
        out = [0.0] * len(flows)
        for k, n in zip(*best):
            out[k] = max(float(n), 0.0)
        return out

    def split(self, change: list[float]) -> tuple[list[float], list[float]]:
        """A change of the flows as (reaction, error); the error is what no reaction explains."""
        d = np.array(change)
        reacted = self.reactions.T @ (self.reactions @ d) if self.free else np.zeros(len(d))
        return reacted.tolist(), (d - reacted).tolist()


def missing_component(parts: list[Component], ions: dict[str, float]) -> Component | None:
    """A component that, added to the list, lets it hold these ions; None if one is not enough."""
    listed = {p.cas for p in parts}
    for part in COMPONENTS.values():
        if part.cas in listed or part.formula in _FREE or part.formula in _DOUBLE or ":" in part.formula or not set(part.ions) <= {*ions, "OH-", "HCO3-", "H+", "H2O"}:
            continue
        reactions = Reactions([*parts, part])
        target = np.array([ions.get(m, 0.0) for m in reactions.names])
        for basis, inverse in reactions._bases or [(list(range(len(parts) + 1)), np.linalg.pinv(reactions.matrix))]:
            found = inverse @ target
            if found.min() > -1e-9 * abs(target).max() and np.allclose(reactions.matrix[:, basis] @ found, target, atol=1e-9 * abs(target).max()):
                return part
    return None
