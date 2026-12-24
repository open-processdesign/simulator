"""Build `opd_engine/data/formation.py`: corrected and estimated formation data (T184).

`chemicals` (MIT) holds ideal-gas formation enthalpies and entropies from ATcT, CRC, API TDB,
WebBook, TRC, JANAF and Yaws, and takes the first source in that order. That goes wrong when an
entry is a misprint (+491.6 instead of −491.6 kJ/mol for CCl2F2 in API TDB), and always for TRC,
whose enthalpies are at 0 K and not at 298.15 K (methane −66.6 instead of −74.5 kJ/mol, eicosane
−349 instead of −456). This script compares the sources and writes only the components for which
the choice of `chemicals` is not used, or for which it has no value:

- enthalpy: the source that most others confirm within 10 kJ/mol; in a tie the order above. TRC
  never counts. ATcT is left only if it is more than 30 kJ/mol away from the value the others
  agree on. No source: the Joback method.
- entropy: likewise, within 8 J/(mol K). A single value is refused if it is more than 80 J/(mol K)
  away from a correlation of all entropies with the structure. No source: the Joback method for
  chains and aromatic rings without fluorine, else the correlation. Compounds without carbon get
  no estimate.
- before an estimate: measured values of the liquid (T369, T370). ΔHf(g) = ΔHf(l) + ΔHvap and
  S°(g) = S°(l) + ΔHvap/T + R ln(Psat/1 bar) at 298.15 K, if the sources of the liquid agree within
  10 kJ/mol or 8 J/(mol K) and the result is within 80 kJ/mol of Joback (one value of the WebBook,
  for methyl palmitate, is not) or 50 J/(mol K) of the structure.

Needs rdkit. Run from the repository root:  python engine/scripts/build_formation.py
"""

from __future__ import annotations

import json
import warnings
from pathlib import Path

import numpy as np
from chemicals import reaction
from chemicals.elements import homonuclear_elements, periodic_table, simple_formula_parser
from chemicals.identifiers import search_chemical
from rdkit import Chem, RDLogger
from rdkit.Chem.rdMolDescriptors import CalcNumRotatableBonds
from thermo import Joback

from opd_engine.adapters.correlations import property_data
from opd_engine.models import Component

warnings.filterwarnings("ignore")
RDLogger.DisableLog("rdApp.*")
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "engine" / "opd_engine" / "data" / "formation.py"
T0 = 298.15
NAMES = {"ATCT_G": "ATcT", "CRC": "CRC Handbook", "API_TDB_G": "API TDB", "WEBBOOK": "NIST WebBook",
         "JANAF": "JANAF", "YAWS": "Yaws"}
H_LIMIT, H_ATCT = 10e3, 30e3  # J/mol
# Yaws often equals Joback, so Joback settles a tie only against values it can exclude: it is
# better for chains than for rings and nitrogen compounds.
H_JOBACK_CHAIN, H_JOBACK = 30e3, 50e3
S_LIMIT, S_STRUCTURE, S_LIQUID = 8.0, 80.0, 50.0  # J/(mol K)
LIQUID_NAMES = {"ATCT_L": "ATcT, liquid", "CRC": "CRC Handbook, liquid", "WEBBOOK": "NIST WebBook, liquid", "JANAF": "JANAF, liquid"}


def element_entropy(formula: str) -> float | None:
    """Σ S° of the elements in their standard states, as `thermo` computes it, J/(mol K)."""
    total = 0.0
    for symbol, n in simple_formula_parser(formula).items():
        if symbol in ("D", "T") or (element := periodic_table[symbol]).S0 is None:
            return None
        total += n * element.S0 * (0.5 if element.number in homonuclear_elements else 1.0)
    return total


def features(mol: Chem.Mol, formula: str) -> list[float]:
    atoms = simple_formula_parser(formula)
    heavy = mol.GetNumHeavyAtoms()
    return [1, heavy, min(heavy, 2), mol.GetRingInfo().NumRings(), CalcNumRotatableBonds(mol), atoms.get("H", 0),
            atoms.get("Cl", 0) + 2 * atoms.get("Br", 0) + 2.5 * atoms.get("I", 0)]


def entropy_correlation(rows: list[tuple[list[float], float]]) -> np.ndarray:
    """Least absolute deviations by reweighting, so that wrong entries do not steer the fit."""
    X, y = np.array([r[0] for r in rows], float), np.array([r[1] for r in rows])
    weights = np.ones(len(y))
    for _ in range(60):
        w = np.linalg.lstsq(X * weights[:, None], y * weights, rcond=None)[0]
        weights = 1 / np.sqrt(np.maximum(abs(y - X @ w), 2))
    deviation = np.sort(abs(y - X @ w))
    print(f"entropy correlation: {len(y)} compounds, median {np.median(deviation):.1f}, 90 % {deviation[int(.9 * len(y))]:.1f} J/(mol K)")
    return w


def confirmed(values: dict[str, float], limit: float, estimate: float | None = None, estimate_limit: float = 0.0) -> str:
    """The source that most others confirm; an estimate counts as half a vote."""
    def votes(name: str) -> float:
        return sum(abs(values[name] - v) <= limit for k, v in values.items() if k != name) + (
            0.5 if estimate is not None and abs(values[name] - estimate) <= estimate_limit else 0.0)

    best = max(values, key=votes)  # the first of equals
    if "ATCT_G" in values and abs(values["ATCT_G"] - values[best]) <= H_ATCT:
        return "ATCT_G"
    return best


def from_liquid(cas: str) -> tuple[tuple[float, str] | None, tuple[float, str] | None]:
    """(enthalpy, source) and (entropy, source) of the ideal gas from measured values of the liquid."""
    h = {m: reaction.Hfl(cas, m) for m in reaction.Hfl_methods(cas) if m in LIQUID_NAMES}
    s = {m: reaction.S0l(cas, m) for m in reaction.S0l_methods(cas) if m in LIQUID_NAMES}
    if not h and not s:
        return None, None
    constants, props = property_data([Component(id="a", name="a", cas=cas)])
    vaporization, pressure = props.EnthalpyVaporizations[0](T0), props.VaporPressures[0](T0)
    if not vaporization or not pressure or constants.Tcs[0] < T0:
        return None, None
    H = S = None
    if h and max(h.values()) - min(h.values()) <= H_LIMIT:
        source = next(iter(h))
        H = h[source] + vaporization, LIQUID_NAMES[source]
    if s and max(s.values()) - min(s.values()) <= S_LIMIT:
        source = next(iter(s))
        S = s[source] + vaporization / T0 + 8.314462618 * float(np.log(pressure / 1e5)), LIQUID_NAMES[source]
    return H, S


def main() -> None:
    index = json.loads((ROOT / "web/src/data/components.json").read_text(encoding="utf-8"))["components"]
    data, fit = {}, []
    for c in index:
        cas = c["cas"]
        mol = Chem.MolFromSmiles(search_chemical(cas).smiles or "")
        h = {m: reaction.Hfg(cas, m) for m in reaction.Hfg_methods(cas) if m in NAMES}
        s = {m: reaction.S0g(cas, m) for m in reaction.S0g_methods(cas) if m in NAMES}
        organic = mol is not None and any(a.GetSymbol() == "C" for a in mol.GetAtoms())
        joback = None
        if organic:
            found = Joback(search_chemical(cas).smiles)
            if found.success and sum(found.counts.values()) > 1:
                estimate = found.estimate()
                joback = (estimate["Hf"], estimate["Gf"])
            if s:
                fit.append((features(mol, c["formula"]), float(np.median(list(s.values())))))
        data[cas] = (c, mol if organic else None, h, s, joback)
    w = entropy_correlation(fit)

    lines, count = [], {"H replaced": 0, "H estimated": 0, "S replaced": 0, "S estimated": 0, "none": 0}
    check: tuple[list[float], list[float]] = ([], [])
    for cas, (c, mol, h, s, joback) in sorted(data.items()):
        elements = element_entropy(c["formula"])
        liquid_H, liquid_S = from_liquid(cas)
        if liquid_H and h.get("ATCT_G"):
            check[0].append(liquid_H[0] - h["ATCT_G"])
        if liquid_S and len(s) > 1 and max(s.values()) - min(s.values()) < 2:
            check[1].append(liquid_S[0] - float(np.median(list(s.values()))))
        # Enthalpy
        if h:
            chain = mol is not None and not mol.GetRingInfo().NumRings() and "N" not in simple_formula_parser(c["formula"])
            source = confirmed(h, H_LIMIT, joback[0] if joback else None, H_JOBACK_CHAIN if chain else H_JOBACK)
            H, H_source = h[source], NAMES[source]
        elif liquid_H and joback and joback[0] is not None and abs(liquid_H[0] - joback[0]) <= 80e3:
            H, H_source = liquid_H
        elif joback and joback[0] is not None:
            H, H_source = joback[0], "Joback"
        else:
            H, H_source = None, None
        # Entropy
        S, S_source = None, None
        predicted = None if mol is None else float(np.dot(w, features(mol, c["formula"])))
        candidates = {k: v for k, v in s.items() if predicted is None or abs(v - predicted) <= S_STRUCTURE} if len(s) == 1 else s
        if candidates:
            source = confirmed(candidates, S_LIMIT, predicted, 60.0)
            S, S_source = candidates[source], NAMES[source]
        elif liquid_S and predicted is not None and elements is not None and abs(liquid_S[0] - predicted) <= S_LIQUID:
            S, S_source = liquid_S
        elif predicted is not None and elements is not None:
            rings = mol.GetRingInfo().AtomRings()
            simple = all(mol.GetAtomWithIdx(a).GetIsAromatic() for r in rings for a in r) and "F" not in simple_formula_parser(c["formula"])
            if simple and joback and None not in joback:
                S, S_source = (joback[0] - joback[1]) / T0 + elements, "Joback"
            else:
                S, S_source = predicted, "structure"
        default = reaction.Hfg(cas), reaction.S0g(cas)
        same = [a == b or (a is not None and b is not None and abs(a - b) < limit)
                for a, b, limit in ((H, default[0], 100), (S, default[1], 0.1))]
        # A Joback value that `chemicals` holds is the same number, but its source has to be shown.
        if all(same) and H_source != "Joback":
            continue
        G = None if H is None or S is None or elements is None else H - T0 * (S - elements)
        if h and not same[0]:
            count["H replaced"] += 1
            print(f"H {c['name']}: {default[0] / 1e3:.1f} → {H / 1e3:.1f} ({H_source})", {k: round(v / 1e3, 1) for k, v in h.items()}, None if not joback else round(joback[0] / 1e3))
        count["H estimated"] += H_source == "Joback"
        if s and not same[1]:
            count["S replaced"] += 1
            print(f"S {c['name']}: {default[1]:.1f} → {S:.1f} ({S_source})", s)
        count["S estimated"] += S_source in ("Joback", "structure")
        if H is None:
            count["none"] += 1
            continue
        lines.append(f'    "{cas}": ({round(H)}, {None if G is None else round(G)}, "{H_source}", {json.dumps(S_source) if G is not None else None}),  # {c["name"]}')
    print(count, len(lines))
    for name, values, unit in zip(("enthalpy", "entropy"), check, ("J/mol", "J/(mol K)")):
        size = np.sort(np.abs(values))
        print(f"from the liquid against gas data, {name}: {len(size)} compounds, median {np.median(size):.4g}, 90 % {size[int(.9 * len(size))]:.4g} {unit}")
    head = '''"""Ideal-gas formation data, generated by `engine/scripts/build_formation.py`; do not edit.

Only components for which the first choice of `chemicals` is wrong, an estimate or missing.
CAS number: (ΔHf, ΔGf in J/mol at 298.15 K and 1 bar, source of ΔHf, source of the entropy).
"Joback" and "structure" are estimates; "liquid" stands for a measured value of the liquid and the heat of vaporization.
"""

FORMATION: dict[str, tuple[int, int | None, str, str | None]] = {'''
    OUT.write_text("\n".join([head, *lines, "}"]) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
