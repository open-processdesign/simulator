"""Build `opd_engine/data/henry_solvents.py`: measured Henry's law constants in other solvents than water (T368).

Source: the constants printed in the articles of the NIST ThermoML archive (see `thermoml.py`), on the
scales of mole fraction, p/x, and molality, p/m = p/x · M_solvent; and gas solubilities up to 20 bar and
x = 0.03 of gases with T_c < T + 40 K: H = φ (P − (1 − x) P_solvent) / x, with φ of the pure gas from
Peng–Robinson. Water as a solvent is included only
for solutes without a measured constant in Sander's compilation. Points above 0.85 T_c of the solvent are
left out: near its critical point H bends so strongly that the fit fails at room temperature (D791).

EVALUATED adds critical evaluations of the IUPAC Solubility Data Series where the archive has nothing for the pair or nothing
near room temperature. Pairs that the archive covers keep its data, so that IUPAC's values stay an independent check of them
(`tests/test_val_parameters.py`).

ln H = a + b/T is fitted per pair, with a term c ln T from six temperatures over 60 K (five over 100 K) on where it helps
(H has a maximum). A pair needs three temperatures over 15 K, or it takes the slope of the
Peng–Robinson estimate. Pairs whose data scatter by more than 10 % (rms) are left out.

Run from the repository root:  python engine/scripts/build_henry_solvents.py DIR
"""

from __future__ import annotations

import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from chemicals import MW, Pc, Tc, omega
from thermo import PR

import thermoml
from build_vle_parameters import vapor_pressure
from opd_engine.adapters import henry

OUT = Path(__file__).resolve().parents[1] / "opd_engine" / "data" / "henry_solvents.py"
SCALES = {"Henry's Law constant (mole fraction scale), kPa": False, "Henry's Law constant (molality scale), kPa*kg/mol": True}
WATER = "7732-18-5"
LARGEST_SCATTER = 0.10
ATM = 101325.0
# Solute, solvent: volume of the series and either ln x = A + 100 B/T between two temperatures or x at 298.15 K, for a partial
# pressure of 1 atm. https://srdata.nist.gov/solubility, pages 119, 159, 187 (5/6), 120, 121, 162 (10), 220, 332 (24), 493, 585 (27/28).
EVALUATED: dict[tuple[str, str], tuple[str, tuple[float, ...]]] = {
    ("1333-74-0", "110-54-3"): ("5/6", (-5.8952, -4.2455, 213.15, 298.15)),  # hydrogen, hexane
    ("1333-74-0", "71-43-2"): ("5/6", (-5.5284, -8.1390, 283.15, 338.15)),  # hydrogen, benzene
    ("1333-74-0", "64-17-5"): ("5/6", (-7.0155, -4.3918, 213.15, 333.15)),  # hydrogen, ethanol
    ("1333-74-0", "71-23-8"): ("5/6", (-6.9745, -4.1646, 213.15, 298.15)),  # hydrogen, 1-propanol
    ("7727-37-9", "111-65-9"): ("10", (-5.98284, -1.94827, 298.15, 308.15)),  # nitrogen, octane
    ("7727-37-9", "108-88-3"): ("10", (-6.27576, -3.71675, 283.15, 313.15)),  # nitrogen, toluene
    ("74-82-8", "71-43-2"): ("27/28", (-6.66791, 1.47786, 286.25, 333.15)),  # methane, benzene
    ("74-82-8", "64-17-5"): ("27/28", (-8.11131, 4.31444, 283.15, 308.15)),  # methane, ethanol
    ("74-98-6", "110-82-7"): ("24", (0.0910,)),  # propane, cyclohexane
    ("74-98-6", "100-41-4"): ("24", (0.0724,)),  # propane, ethylbenzene
    ("74-98-6", "67-56-1"): ("24", (0.01230,)),  # propane, methanol
    ("106-97-8", "67-56-1"): ("24", (0.04131,)),  # butane, methanol
    ("75-28-5", "67-56-1"): ("24", (0.02625,)),  # isobutane, methanol
}
HIGHEST = 0.85  # reduced temperature of the solvent, the limit of the estimates in `henry` too
HEADER = '''"""Measured Henry's law constants in organic solvents, and a few in water (T368).

Written by `engine/scripts/build_henry_solvents.py`; do not edit. Measurements: ThermoML archive,
National Institute of Standards and Technology, doi 10.18434/mds2-2422; the coefficients are ours. For a few pairs that it lacks:
critical evaluations of the IUPAC Solubility Data Series, `IUPAC-` and the volume in place of a DOI (D792).

ROWS: CAS of the solute, CAS of the solvent | a, b, c of ln(H / Pa) = a + b/T + c ln T, number of
constants, lowest and highest temperature (K), rms scatter (%) | DOIs. A `*` marks a slope b taken from
Peng–Robinson, because the measurements cover less than 15 K.
"""
'''


def main() -> None:
    known = thermoml.index()
    data: dict[tuple[str, str], list[tuple[float, float, str]]] = defaultdict(list)
    for s in thermoml.datasets(sys.argv[1]):
        if len(s["cas"]) != 2 or not all(c in known for c in s["cas"]):
            continue
        for number, value, _, at in s["rows"]:
            name, _, solute, how = s["properties"][number]
            if name not in SCALES or how != "Direct value, X" or solute is None or value <= 0:
                continue
            state = [*s["fixed"], *((*s["variables"][n], v) for n, v in at.items())]
            T = [v for kind, _, _, v in state if kind == thermoml.T]
            if len(T) != 1 or any(kind == thermoml.X and v > 0.001 and member == solute for kind, _, member, v in state):
                continue
            solvent = s["cas"][1 - solute]
            H = 1000 * value / (MW(solvent) / 1000 if SCALES[name] else 1)
            data[(s["cas"][solute], solvent)].append((T[0], H, s["doi"]))
    for pair, points in thermoml.vle(thermoml.datasets(sys.argv[1]), known).items():
        for solute, solvent in (pair, pair[::-1]):
            tc = Tc(solute)
            for p in points if tc else []:
                x = p.x if solute == pair[0] else 1 - p.x
                if not 0 < x <= 0.03 or p.P > 2e6 or tc > p.T + 40:
                    continue
                own = vapor_pressure(solvent).T_dependent_property(p.T)
                if own is None or own > 0.2 * p.P:
                    continue
                gas = PR(T=p.T, P=p.P, Tc=tc, Pc=Pc(solute), omega=omega(solute))
                phi = math.exp(getattr(gas, "lnphi_g", None) or gas.lnphi_l)
                data[(solute, solvent)].append((p.T, phi * (p.P - (1 - x) * own) / x, p.doi))
    for pair, (volume, numbers) in EVALUATED.items():
        if len(numbers) == 1:
            data[pair].append((298.15, ATM / numbers[0], f"IUPAC-{volume}"))
        else:  # the archive has nothing usable: the scatter of its few points is over the limit
            A, B, low, high = numbers
            data[pair] = [(float(T), ATM / math.exp(A + 100 * B / T), f"IUPAC-{volume}") for T in np.linspace(low, high, 5)]
    lines, skipped = [], 0
    for (solute, solvent), rows in sorted(data.items()):
        limit = Tc(solvent)
        rows = [r for r in rows if limit is None or r[0] <= HIGHEST * limit]
        if not rows:
            continue
        if solvent == WATER and (old := henry.henry(solute, WATER)) and old.source == "database":
            continue
        T, H = np.array([r[0] for r in rows]), np.log([r[1] for r in rows])
        many, span, mark = len(set(T.round(1))), np.ptp(T), ""
        if many >= 3 and span >= 15:
            basis = [np.ones_like(T), 1 / T]
            fit = np.linalg.lstsq(np.column_stack(basis), H, rcond=None)[0]
            rms = float(np.std(np.column_stack(basis) @ fit - H))
            coefficients = [*fit, 0.0]
            if (many >= 6 and span >= 60) or (many == 5 and span >= 100):
                basis.append(np.log(T))
                curved = np.linalg.lstsq(np.column_stack(basis), H, rcond=None)[0]
                better = float(np.std(np.column_stack(basis) @ curved - H))
                if better < 0.5 * rms:
                    coefficients, rms = list(curved), better
        elif estimate := henry._by_equation_of_state(solute, solvent):
            b, mark = estimate.coefficients[1], "*"
            coefficients = [float(np.mean(H - b / T)), b, 0.0]
            rms = float(np.std(H - b / T))
        else:
            skipped += 1
            continue
        if rms > LARGEST_SCATTER:
            skipped += 1
            continue
        a, b, c = coefficients
        lines.append(f"{solute} {solvent}|{a:.5f} {b:.2f}{mark} {c:.5f} {len(rows)} {T.min():.0f} {T.max():.0f} {100 * rms:.1f}|"
                     + " ".join(sorted({r[2] for r in rows})))
    OUT.write_text(HEADER + '\nROWS = """\\\n' + "\n".join(lines) + '\n"""\n', encoding="utf-8")
    print(len(lines), "pairs,", skipped, "left out")


if __name__ == "__main__":
    main()
