"""Build `opd_engine/data/electrolytes.py`: Pitzer parameters, reactions and salts in water (T187).

Sources:
- `pitzer.dat` and `phreeqc.dat` of PHREEQC 3 (USGS, public domain;
  https://github.com/usgs-coupled/phreeqc3): the system H–Na–K–Mg–Ca–Cl–SO4–CO3 after Harvie,
  Møller & Weare (1984) with later temperature functions of Appelo (2015), and more ions.
- `data0.ypf.R0`, the Pitzer database of the Yucca Mountain Project (US Department of Energy, ANL-EBS-MD-000045),
  distributed with EQ3/6: nitrates, ammonium, iodides, fluorides, caesium, chromates.
- ammonia with other species: Clegg and Brimblecombe (1989), see `AMMONIA`.
- the tables of the `chemicals` package (MIT): standard properties of ions (CRC Handbook), limiting conductivities
  (Marcus 1997, CRC Handbook) and the coefficients of Laliberté (J. Chem. Eng. Data 54 (2009) 1725) for density,
  viscosity and heat capacity of solutions.
The first source is used where both have a value; the sets are not averaged.

Temperature functions:
    parameter(T) = p0 + p1 (1/T − 1/T0) + p2 ln(T/T0) + p3 (T − T0) + p4 (T² − T0²) + p5 (1/T² − 1/T0²)
    log10 K(T)   = k0 + k1 T + k2/T + k3 log10 T + k4/T² + k5 T²

Run from the repository root:
    python engine/scripts/build_electrolytes.py pitzer.dat phreeqc.dat data0.ypf.R0
"""

from __future__ import annotations

import csv
import math
import re
import sys
from collections import OrderedDict
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parents[1] / "opd_engine" / "data" / "electrolytes.py"
MASTERS = ("H+", "Li+", "Na+", "K+", "Cs+", "NH4+", "Mg+2", "Ca+2", "Sr+2", "Ba+2", "Mn+2", "Fe+2",
           "Cl-", "Br-", "I-", "F-", "NO3-", "SO4-2", "CO3-2", "CrO4-2")
SPECIES = ("OH-", "HCO3-", "CO2", "HSO4-", "MgOH+", "MgCO3", "NH3", "HF")
KNOWN = {*MASTERS, *SPECIES}
T0, R_LN10 = 298.15, 8.314462618 * math.log(10)
# Minerals that do not form in process times; their saturation is still reported.
SLOW = {"Dolomite", "Magnesite", "Huntite", "Artinite", "Goergeyite", "Polyhalite"}
NAMES = {"Labile S": "Labile salt", "Soda Niter": "Nitratine", "NH4Cl": "Sal ammoniac", "(NH4)2SO4": "Mascagnite"}
SKIP = {"Boric_acid,s"}
# Left out: water-free salts and lower hydrates that are not the solid that forms (their hydrates have no data here).
UNREAL = {"CaBr2", "CaI2", "MgBr2", "MgI2", "SrBr2", "SrI2", "Mg(NO3)2", "Ca(NO3)2", "Ca(NO3)2:2H2O", "Ca(NO3)2:3H2O", "KF", "Na2CrO4"}
# Measured solubility, g of water-free salt in 100 g of water at °C: standard handbook values (CRC Handbook,
# Seidell), as tabulated by Sigma-Aldrich and in the open "Solubility table" of Wikipedia. The constants of
# the second source for these salts come from heats of formation, not from solutions, and miss the solubility by up
# to a factor of two; the constant is therefore fitted to the solubility with the activity coefficients of this model.
# The first source has the bicarbonates at 25 °C only (log K −10.742 and −9.94; these fits give −10.84 and −9.92).
SOLUBILITY: dict[str, tuple[str, dict[str, float], float, dict[float, float]]] = {
    "KBr": ("KBr", {"K+": 1, "Br-": 1}, 119.002, {0: 54, 20: 65.85, 40: 76.1, 60: 85.9, 80: 95.3, 100: 104.9}),
    "KI": ("KI", {"K+": 1, "I-": 1}, 166.003, {0: 127.8, 20: 144.51, 40: 161, 60: 176.2, 80: 191.5, 100: 208}),
    "Niter": ("KNO3", {"K+": 1, "NO3-": 1}, 101.103, {0: 13.3, 10: 20.9, 20: 31.6, 30: 45.8, 40: 63.9, 50: 85.5, 60: 110}),
    "NaBr:2H2O": ("NaBr:2H2O", {"Na+": 1, "Br-": 1, "H2O": 2}, 102.894, {0: 80.2, 10: 85.2, 20: 90.8, 30: 98.4, 40: 107}),
    "NaBr": ("NaBr", {"Na+": 1, "Br-": 1}, 102.894, {60: 118, 80: 118.3, 100: 121.2}),
    "NaI:2H2O": ("NaI:2H2O", {"Na+": 1, "I-": 1, "H2O": 2}, 149.894, {0: 159, 10: 167, 20: 178, 30: 191, 40: 205}),
    "Villiaumite": ("NaF", {"Na+": 1, "F-": 1}, 41.988, {0: 3.66, 20: 4.06, 40: 4.40, 60: 4.68, 80: 4.89, 100: 5.08}),
    "Sal ammoniac": ("NH4Cl", {"NH4+": 1, "Cl-": 1}, 53.491, {0: 29.4, 20: 37.2, 40: 45.8, 60: 55.3, 80: 65.6, 100: 77.3}),
    "NH4I": ("NH4I", {"NH4+": 1, "I-": 1}, 144.943, {0: 155, 20: 172, 40: 191, 60: 209, 80: 229, 100: 250}),
    "Mascagnite": ("(NH4)2SO4", {"NH4+": 2, "SO4-2": 1}, 132.14, {0: 70.6, 20: 75.4, 40: 81.2, 60: 87.4, 80: 94.1, 100: 103}),
    "Tarapacaite": ("K2CrO4", {"K+": 2, "CrO4-2": 1}, 194.19, {0: 59, 20: 63.68, 40: 67, 60: 70.9, 80: 75.1, 100: 79.2}),
    "Arcanite": ("K2SO4", {"K+": 2, "SO4-2": 1}, 174.26, {0: 7.33, 20: 11.11, 40: 14.79, 60: 18.2, 80: 21.29, 100: 24.1}),
    "Natron": ("Na2CO3:10H2O", {"Na+": 2, "CO3-2": 1, "H2O": 10}, 105.988, {0: 7.1, 10: 12.5, 20: 21.4, 30: 39.7}),
    "Thermonatrite": ("Na2CO3:H2O", {"Na+": 2, "CO3-2": 1, "H2O": 1}, 105.988, {40: 48.5, 60: 46.5, 80: 45.8, 100: 45.5}),
    "Antarcticite": ("CaCl2:6H2O", {"Ca+2": 1, "Cl-": 2, "H2O": 6}, 110.98, {0: 59.5, 10: 64.7, 20: 74.5, 30: 100}),
    "Sinjarite": ("CaCl2:2H2O", {"Ca+2": 1, "Cl-": 2, "H2O": 2}, 110.98, {40: 128, 60: 137, 80: 147, 100: 159}),
    "Nahcolite": ("NaHCO3", {"Na+": 1, "H+": 1, "CO3-2": 1}, 84.007, {0: 7.0, 10: 8.1, 20: 9.6, 30: 11.1, 40: 12.7, 60: 16.0}),
    "Kalicinite": ("KHCO3", {"K+": 1, "H+": 1, "CO3-2": 1}, 100.115, {0: 22.5, 10: 27.4, 20: 33.7, 30: 39.9, 40: 47.5, 60: 65.6}),
    "Ca(NO3)2:4H2O": ("Ca(NO3)2:4H2O", {"Ca+2": 1, "NO3-": 2, "H2O": 4}, 164.088, {0: 102, 20: 129, 40: 191}),
}
# Constant at 25 °C from the first source, over temperature with the heat of the reaction in J/mol: enthalpies of formation of the CRC Handbook
# (−17.6 kJ/mol for lime; −31.0 kcal/mol with two H+ in PHREEQC's wateq4f.dat is −18.0 kJ/mol). The handbook's solubility of lime is not used:
# at 25 °C it is 10 % above that of the pH standard made of it (0.0203 mol/kg).
HEATS = {"Portlandite": (-17600.0, (-10, 110))}
# Constants not taken from the first source. Syngenite: pitzer.dat has log K -6.43 at 25 °C and gypsum with syngenite at 0.67 mol/kg K2SO4, next to
# saturation with K2SO4 itself. ColdChem.dat of the same package (Toner and Catling) has -7.47, Thermoddem -7.44, Cemdata07 -7.20. With ColdChem's
# function both are together at 4.1 % K2SO4 at 40 °C; US patent 4554139 says "more than about 4 %".
OTHERS = {"Syngenite": [254.391866, -0.129225053, -26013.7019, -63.2157717, 1278096.3, 6.71236125e-05]}
# Ammonia with ions and with itself, λ at 25 °C (the latter from 0 to 40 °C): S. L. Clegg and P. Brimblecombe, J. Phys. Chem. 93 (1989) 7237, as listed
# by G. M. Marion et al., Icarus 220 (2012) 932, table 3 and equation 11. PHREEQC and the Yucca Mountain Project have none.
AMMONIA = {"Na+": 0.031, "K+": 0.0454, "NH4+": 0.0, "Mg+2": 0.21, "Ca+2": 0.081, "Sr+2": 0.041, "Cl-": 0.0, "F-": 0.091, "Br-": 0.022, "NO3-": 0.01, "OH-": 0.103,
           "CO3-2": 0.18, "SO4-2": 0.14}
AMMONIA_ITSELF = (0.033161, -21.12816, 4665.1461)  # a + b/T + c/T²
WIDE, NEAR_25 = (-10, 150), (10, 40)  # °C where a constant is used: with, and without, a function of temperature


def charge(name: str) -> int:
    m = re.search(r"([+-])(\d*)$", name)
    return 0 if not m else int(m[1] + (m[2] or "1"))


def ypf_name(name: str) -> str:
    name = name.replace("(aq)", "")
    m = re.search(r"([+-]+)$", name)
    return name if not m else name[:m.start()] + m[1][0] + (str(len(m[1])) if len(m[1]) > 1 else "")


def side(text: str) -> dict[str, float]:
    out: dict[str, float] = {}
    sign, number = 1.0, 1.0
    for token in text.split():
        if token in "+-":
            sign = -1.0 if token == "-" else 1.0
        elif re.fullmatch(r"[\d.]+", token):
            number = float(token)
        else:
            m = re.match(r"(\d+)(?=[A-Z(])(.*)", token)
            if m:
                number, token = float(m[1]), m[2]
            out[token] = out.get(token, 0) + sign * number
            sign = number = 1.0
    return out


def k_of(lines: list[str]) -> list[float] | None:
    """log K coefficients from the lines below a PHREEQC reaction; the last analytic one wins."""
    text = "\n".join(line.split("#")[0] for line in lines)
    m = re.search(r"-?(?:analytic\w*)\s+([-+\d.eE \t]+)", text)
    if m:
        k = [float(v) for v in m[1].split()]
        return k + [0.0] * (6 - len(k))
    m = re.search(r"-?log_k\s+([-+\d.eE]+)", text, re.I)
    if not m:
        return None
    k0, h = float(m[1]), 0.0
    m = re.search(r"-?delta_h\s+([-+\d.eE]+)\s*(\w*)", text, re.I)
    if m:
        h = float(m[1]) * (4184 if m[2].lower().startswith("kcal") else 1000)
    return [k0 + h / (R_LN10 * T0), 0.0, -h / R_LN10, 0.0, 0.0, 0.0]


def phreeqc_reactions(text: str, start: str, stop: str) -> list[tuple[str, dict, dict, list[str]]]:
    body = text[text.index("\n" + start) + len(start) + 1:]
    body = body[:body.index("\n" + stop)]
    rows, name = [], ""
    for line in body.splitlines():
        line = line.split("#")[0].rstrip()
        if not line.strip():
            continue
        if " = " in line and not re.match(r"\s*-?(log_k|analytic)", line):
            left, right = line.split(" = ")
            rows.append((name, side(left), side(right), []))
        elif rows and re.match(r"\s", line):
            rows[-1][3].append(line)
        else:
            name = line.strip()
    return rows


def pitzer_tables(text: str) -> dict[str, dict[tuple[str, ...], list[float]]]:
    body = text[text.index("\nPITZER") + 8:text.index("\nGAS_BINARY") if "\nGAS_BINARY" in text else text.index("\nEXCHANGE")]
    tables: dict[str, dict] = {}
    current = None
    for line in body.splitlines():
        line = line.split("#")[0]
        if line.startswith("-"):
            current = tables.setdefault(line.strip("- \t").upper(), {})
        elif line.strip() and current is not None:
            words = line.split()
            size = next(k for k, w in enumerate(words) if re.fullmatch(r"[-+]?[\d.]+(?:[eE][-+]?\d+)?", w))
            values = [float(w) for w in words[size:]]
            if set(words[:size]) <= KNOWN:
                current[tuple(sorted(words[:size], key=order))] = values + [0.0] * (6 - len(values))
    return tables


def order(name: str) -> tuple[int, str]:
    """Neutral species, then cations, then anions."""
    z = charge(name)
    return (0 if z == 0 else 1 if z > 0 else 2, name)


def ypf(text: str) -> tuple[dict[str, dict], list[tuple[str, dict[str, float], list[float]]]]:
    lines = text.splitlines()
    tables: dict[str, dict] = {"PAIR": {}, "THETA": {}, "PSI": {}, "LAMBDA": {}, "ZETA": {}}
    at = {key: next(k for k, line in enumerate(lines) if line.startswith(key)) for key in
          ("ca combinations", "cc' and", "nc and", "nn comb", "cc'a and", "nca comb", "nnn' comb", "solids", "liquids")}
    for first, last, table in (("ca combinations", "cc' and", "PAIR"), ("cc' and", "nc and", "THETA"), ("nc and", "nn comb", "LAMBDA"),
                               ("cc'a and", "nca comb", "PSI"), ("nca comb", "nnn' comb", "ZETA")):
        for block in "\n".join(lines[at[first] + 1:at[last]]).split("+---"):
            rows = [line for line in block.splitlines()[1:] if line and not line.startswith("*")]
            heads = [line for line in rows if not line.startswith(" ")]
            if not heads:
                continue
            key = tuple(sorted((ypf_name(n) for n in heads[-1].split()), key=order))
            if not set(key) <= KNOWN:
                continue
            values: dict[str, list[float]] = {}
            name = ""
            for line in rows:
                if m := re.match(r"\s+(alpha\(\d\)) = ([\d.]+)", line):
                    values[m[1]] = [float(m[2])]
                elif m := re.match(r"\s+(\S+):$", line):
                    name = m[1]
                elif m := re.match(r"\s+a\d = (\S+)", line):
                    values.setdefault(name, []).append(float(m[1]))
            tables[table][key] = values if table == "PAIR" else next(v for n, v in values.items() if not n.startswith("alpha")) + [0.0, 0.0]
    solids = []
    grid = np.array([273.15, 298.15, 333.15, 373.15, 423.15, 473.15])
    for block in "\n".join(lines[at["solids"] + 1:at["liquids"]]).split("+---"):
        rows = block.splitlines()[1:]
        if "species in solid dissolution" not in block:
            continue
        # "Name                    Formula": the first column is 24 characters wide
        name, formula = rows[0][:24].strip(), rows[0][24:].strip()
        start = next(k for k, r in enumerate(rows) if "species in solid dissolution" in r)
        stop = next(k for k in range(start, len(rows)) if rows[k].startswith("*"))
        reaction: dict[str, float] = {}
        for row in rows[start + 1:stop]:
            for number, species in re.findall(r"(-?[\d.]+)\s\s(\S+(?: \S+)*)", row):
                reaction[ypf_name(species.strip())] = float(number)
        reaction = {n: v for n, v in reaction.items() if n not in (name, ypf_name(name))}
        if not set(reaction) <= KNOWN | {"H2O"}:
            continue
        head = next(k for k, r in enumerate(rows) if "logK grid" in r)
        values = [None if v == "No_Data" else float(v) for v in " ".join(rows[head + 1:head + 3]).split()][:6]
        have = [k for k, v in enumerate(values) if v is not None and v != 500]
        if not have:
            continue
        T, y = grid[have], np.array([values[k] for k in have])
        terms = {1: 1, 2: 2, 3: 2, 4: 3, 5: 3, 6: 4}[len(have)]
        columns = np.column_stack([np.ones_like(T), 1 / T, np.log10(T), T])[:, :terms]
        a = [*np.linalg.lstsq(columns, y, rcond=None)[0], 0, 0, 0][:4]
        solids.append((name, formula, reaction, [a[0], a[3], a[1], a[2], 0.0, 0.0]))
    return tables, solids


def from_solubility() -> dict[str, tuple[str, dict[str, float], list[float], tuple[int, int]]]:
    """Constants of the salts in SOLUBILITY, with the activity coefficients of the parameters just written."""
    from opd_engine.adapters.pitzer import equilibrate

    out = {}
    for name, (formula, reaction, mass, table) in SOLUBILITY.items():
        T, y = np.array([t + 273.15 for t in table]), []
        for t, grams in zip(T, table.values()):
            m = grams * 10 / mass
            s = equilibrate({ion: n * m for ion, n in reaction.items() if ion != "H2O"}, 1.0, t, precipitate=False)
            ln_a = {n: math.log(x) + g for n, x, g in zip(s.names, s.molality, s.ln_gamma)} | {"H2O": s.ln_water}
            y.append(sum(n * ln_a[ion] for ion, n in reaction.items()) / math.log(10))
        columns = np.column_stack([np.ones_like(T), 1 / T, np.log10(T), T])[:, :4 if len(T) > 6 else 3 if len(T) > 3 else 2]
        a = [*np.linalg.lstsq(columns, np.array(y), rcond=None)[0], 0.0, 0.0][:4]
        out[name] = (formula, reaction, [a[0], a[3], a[1], a[2], 0.0, 0.0], (int(min(table)) - 10, int(max(table)) + 10))
    return out


def with_heat(log_k25: float, heat: float) -> list[float]:
    """Van 't Hoff's equation with a constant heat."""
    slope = -heat / R_LN10
    return [log_k25 - slope / T0, 0.0, slope, 0.0, 0.0, 0.0]


def number(text: str) -> float | None:
    return float(text) if text.strip() else None


def package_rows(name: str) -> list[list[str]]:
    import chemicals

    with open(Path(chemicals.__file__).parent / "Electrolytes" / name, encoding="utf-8") as f:
        return list(csv.reader(f, delimiter="\t"))


def package_table(name: str) -> list[dict[str, str]]:
    head, *rows = package_rows(name)
    return [dict(zip(head, row)) for row in rows]


def ion_rows() -> list[str]:
    """Formation enthalpy and Gibbs energy (J/mol), entropy and heat capacity (J/(mol·K)), limiting molar conductivity (S·m²/mol)."""
    alias = {"SO4-2": "SO4(2-)", "CO3-2": "CO3(2-)", "CrO4-2": "CrO4(2-)"}
    crc = {r["Formula"]: r for r in package_table("CRC Thermodynamic Properties of Aqueous Ions.tsv")}
    marcus = {r["CASRN"]: float(r["Conductivity, cm^2 S^-1 mol^-1"]) / 1e4 for r in package_table("Marcus Ion Conductivities.tsv")}
    rows = []
    for name in [*MASTERS, *(s for s in SPECIES if charge(s))]:
        z = charge(name)
        options = (name, alias.get(name, ""), re.sub(r"([+-])(\d)$", r"(\2\1)", name), re.sub(r"([+-])(\d)$", r"\2\1", name), re.sub(r"[+-]\d?$", "", name) + ("+" if z > 0 else "-") * abs(z))
        r = next((crc[o] for o in options if o in crc), None)
        if r is None:
            print("no ion data:", name)
            continue
        rows.append(f"    {name!r}: ({', '.join(repr(number(r[k])) for k in ('Hf(aq)', 'Gf(aq)', 'S(aq)', 'Cp(aq)'))}, {None if r['CAS'] not in marcus else round(marcus[r['CAS']], 7)!r}),")
    return rows


def laliberte_rows() -> list[str]:
    ions = {re.sub(r"[+-]\d?$", "", n): n for n in (*MASTERS, *SPECIES) if charge(n)}
    rows = []
    for r in package_rows("Laliberte2009.tsv")[1:]:
        formula = r[2]
        pair = next(((c, a) for ck, c in ions.items() if charge(c) > 0 for ak, a in ions.items() if charge(a) < 0
                     if formula == salt_formula(ck, charge(c), ak, -charge(a))), None)
        if pair is None:
            continue
        parts = [[number(v) or 0.0 for v in r[i:j]] if any(v.strip() for v in r[i:j]) else None for i, j in ((4, 9), (13, 19), (23, 29))]
        limit = max((float(r[k]) for k in (11, 21, 31) if r[k].strip()), default=0)
        rows.append(f"    {pair!r}: ({', '.join('None' if p is None else short(p) for p in parts)}, {limit:.3g}),")
    return rows


def salt_formula(cation: str, zc: int, anion: str, za: int) -> str:
    g = math.gcd(zc, za)
    nc, na = za // g, zc // g
    c = f"({cation}){nc}" if nc > 1 and sum(ch.isupper() for ch in cation) > 1 else cation + (str(nc) if nc > 1 else "")
    a = f"({anion}){na}" if na > 1 and sum(ch.isupper() for ch in anion) > 1 else anion + (str(na) if na > 1 else "")
    return c + a


def ammonia() -> dict[tuple[str, str], list[float]]:
    a, b, c = AMMONIA_ITSELF
    itself = [a + b / T0 + c / T0**2, b, 0.0, 0.0, 0.0, c]
    return {("NH3", "NH3"): itself, **{("NH3", ion): [v, 0.0, 0.0, 0.0, 0.0, 0.0] for ion, v in AMMONIA.items() if v}}


def short(values: list[float]) -> str:
    return "(" + ", ".join(f"{v + 0.0:.8g}" for v in values) + ")"


def main() -> None:
    pitzer, phreeqc, other = (Path(p).read_text(encoding="utf-8", errors="replace") for p in sys.argv[1:4])
    first, (second, more_solids) = pitzer_tables(pitzer), ypf(other)
    pairs: dict[tuple[str, str], tuple] = {}
    for key in sorted({k for t in ("B0", "B1", "B2", "C0") for k in first[t]}, key=lambda k: [order(n) for n in k]):
        z = [abs(charge(n)) for n in key]
        alphas = (1.4, 12.0) if min(z) > 1 else (2.0, 50.0)
        pairs[key] = (alphas, *(first[t].get(key, [0.0] * 6) for t in ("B0", "B1", "B2", "C0")), 1)
    for key, v in second["PAIR"].items():
        if key not in pairs:
            pairs[key] = ((v["alpha(1)"][0], v["alpha(2)"][0]), *([*v[t], 0.0, 0.0] for t in ("beta(0)", "beta(1)", "beta(2)", "Cphi")), 2)

    species: dict[str, tuple[dict[str, float], list[float]]] = OrderedDict()
    for text in (pitzer, phreeqc):
        for _, left, right, lines in phreeqc_reactions(text, "SOLUTION_SPECIES", "PHASES"):
            new = [n for n in right if n in SPECIES and n not in species]
            everything = {**left, **right}
            if len(new) != 1 or not set(everything) <= KNOWN | {"H2O"} or left == right:
                continue
            if text is phreeqc and new[0] not in ("NH3", "HF"):
                continue
            made = {n: v for n, v in left.items()}
            for n, v in right.items():
                if n != new[0]:
                    made[n] = made.get(n, 0) - v
            species[new[0]] = (made, k_of(lines))
    assert set(species) == set(SPECIES), set(SPECIES) - set(species)

    solids: dict[str, tuple[str, dict[str, float], list[float]]] = OrderedDict()
    for name, left, right, lines in phreeqc_reactions(pitzer, "PHASES", "PITZER"):
        formula = next(iter(left))
        reaction = {n: v for n, v in right.items()} | {n: -v for n, v in left.items() if n != formula}
        if name in SKIP or name.endswith("(g)") or not set(reaction) <= KNOWN | {"H2O"} or formula in KNOWN:
            continue
        solids[formula if name.startswith("MgCl2_") else NAMES.get(name.replace("_", " "), name.replace("_", " "))] = (formula, reaction, [0.0 if v == 0 else v for v in k_of(lines)])
    formulas = {f.replace(".", ":") for f, _, _ in solids.values()}
    new_ions = {"I-", "F-", "NO3-", "NH4+", "Cs+", "CrO4-2", "Br-", "Li+"}
    for name, formula, reaction, k in more_solids:
        if formula not in formulas and formula not in UNREAL and set(reaction) & new_ions:
            solids[NAMES.get(name, name)] = (formula, reaction, k)

    lines = ['"""Pitzer parameters, reactions and salts in water, generated by `engine/scripts/build_electrolytes.py`; do not edit."""', "",
             "# Ions that hold the amounts, and species made from them.", f"MASTERS = {MASTERS!r}", "",
             "# (cation, anion): (α1, α2), β0, β1, β2, Cφ, source (1: PHREEQC, 2: Yucca Mountain Project)", "PAIRS = {"]
    lines += [f"    {k!r}: ({v[0]!r}, {', '.join(short(x) for x in v[1:5])}, {v[5]})," for k, v in pairs.items()]
    lines += ["}", ""]
    for table, comment in (("THETA", "like-charged ions: θ"), ("PSI", "three ions: ψ"), ("LAMBDA", "neutral and ion: λ"), ("ZETA", "neutral, cation, anion: ζ")):
        merged = {**second[table], **first[table], **(ammonia() if table == "LAMBDA" else {})}
        lines += [f"# {comment}", f"{table} = {{", *(f"    {k!r}: {short(v)}," for k, v in sorted(merged.items())), "}", ""]
    lines += ["# species: ({ion: number that makes it}, log K of formation)", "SPECIES = {"]
    lines += [f"    {n!r}: ({r!r}, {short(k)})," for n, (r, k) in species.items()]
    lines += ["}", "", "# ion: Hf, Gf (J/mol), S, Cp (J/(mol·K)) in water at 25 °C on the scale of H+ = 0, limiting molar conductivity (S·m²/mol)", "IONS = {", *ion_rows()]
    lines += ["}", "", "# (cation, anion): Laliberté's coefficients for density, viscosity, heat capacity; largest mass fraction fitted", "LALIBERTE = {", *laliberte_rows()]
    lines += ["}", "", "# name: (formula, {species: number that it gives on dissolving}, log K, forms in process times, °C where the constant holds)", "SOLIDS = {"]
    ready = {n: (f, r, k, WIDE if any(k[1:]) else NEAR_25) for n, (f, r, k) in solids.items()}
    ready |= {n: (*solids[n][:2], k, WIDE) for n, k in OTHERS.items()}
    ready |= {n: (*solids[n][:2], with_heat(solids[n][2][0], heat), span) for n, (heat, span) in HEATS.items()}

    def write() -> None:
        rows = [f"    {n!r}: ({f!r}, {r!r}, {short(k)}, {n not in SLOW}, {span})," for n, (f, r, k, span) in ready.items()]
        OUT.write_text("\n".join([*lines, *rows, "}"]) + "\n", encoding="utf-8")

    write()
    sys.path.insert(0, str(OUT.parents[2]))
    ready.update(from_solubility())
    write()
    print(len(pairs), "pairs,", len(species), "species,", len(solids), "solids")


if __name__ == "__main__":
    main()
