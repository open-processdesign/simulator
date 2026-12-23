"""Builds engine/opd_engine/data/saft.py: parameters of PC-SAFT and CPA (T188).

    git clone --depth 1 https://github.com/feos-org/feos
    git clone --depth 1 https://github.com/ClapeyronThermo/Clapeyron.jl
    python engine/scripts/build_saft_parameters.py feos Clapeyron.jl

PC-SAFT (feos, MIT or Apache-2.0): pure components of Esper, Bauer, Rehner & Gross (Ind. Eng. Chem. Res. 62
(2023) 15300) with the interaction and cross-association parameters of Rehner, Bardow & Gross (Int. J.
Thermophys. 44 (2023) 179), which belong to that set alone. Every set is tested on the normal boiling point.
Where the vapour pressure is off by more than 5 % and an older set of the same group does better, that one is
taken; a component whose best set is off by more than 20 % is left out. Hydrogen comes from the
table `eller2022` of feos, without its quantum corrections, so it is meant for hydrogen far above its critical point.

CPA (Clapeyron.jl, MIT): the associating substances of Kontogeorgis, Folas and co-workers. Everything
else is Soave–Redlich–Kwong with critical constants, which is what CPA is without association.
"""

from __future__ import annotations

import csv
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
from chemicals import CAS_from_any, Tb, Tc
from thermo import VaporPressure

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
from opd_engine.adapters.association_eos import Cpa, HelmholtzPhase, PcSaft  # noqa: E402

SETS = {"esper2023": "Esper et al. 2023", "gross2001": "Gross & Sadowski 2001", "gross2002": "Gross & Sadowski 2002",
        "gross2006": "Gross & Vrabec 2006", "rehner2020": "Rehner & Gross 2020", "loetgeringlin2018": "Loetgering-Lin et al. 2018",
        "eller2022": "Eller et al. 2022"}
KEYS = ("m", "sigma", "epsilon", "mu", "donors", "acceptors", "kappa", "energy")
CPA_KEYS = ("a0", "b", "c1", "Tc", "donors", "acceptors", "dimers", "beta", "energy")
# No liquid at 101325 Pa: tested at 0.85 Tc instead.
SUBLIMING = {"124-38-9", "2551-62-4", "7783-61-1", "74-86-2"}
# The parameters of this substance were fitted with the critical temperature of the DIPPR tables of the
# time; with today's 676 K the vapour pressure at the boiling point is 21 % low, with 626 K 1 %.
CPA_TC = {"57-55-6": 626.0}


def error(model: PcSaft | Cpa, T: float, P0: float = 101325.0) -> float | None:
    """Relative error of the vapour pressure at the normal boiling point, or where it is `P0`."""
    P = P0
    for _ in range(40):
        try:
            liquid, gas = (HelmholtzPhase(model, [None], liquid=x, T=T, P=P, zs=[1.0]) for x in (True, False))
        except ValueError:
            return None
        if abs(liquid.V() / gas.V() - 1) < 1e-3:
            return None
        ratio = math.exp(liquid.lnphis()[0] - gas.lnphis()[0])
        P *= ratio
        if abs(ratio - 1) < 1e-7:
            return P / P0 - 1
    return None


def short(value: float) -> str:
    return f"{value:.5g}"


def pcsaft(folder: Path, cas: list[str]) -> tuple[dict[str, str], list[str]]:
    tables = {name: {r["identifier"].get("cas"): r for r in json.loads((folder / f"{name}.json").read_text())} for name in SETS}
    chosen: dict[str, str] = {}
    for c in cas:
        candidates = []
        for k, (name, table) in enumerate(tables.items()):
            if c not in table:
                continue
            r = table[c]
            site = (r.get("association_sites") or [{}])[0]
            p = {"m": r["m"], "sigma": r["sigma"], "epsilon": r["epsilon_k"], "mu": r.get("mu", 0), "donors": site.get("na", 0),
                 "acceptors": site.get("nb", 0), "kappa": site.get("kappa_ab", 0), "energy": site.get("epsilon_k_ab", 0)}
            T, P, critical = Tb(c), 101325.0, Tc(c)
            if c in SUBLIMING:
                T = 0.85 * critical
                P = VaporPressure(CASRN=c)(T)
            tested = T and (critical is None or T < 0.95 * critical) and c != "1333-74-0"
            off = error(PcSaft([p], np.zeros((1, 1)), {}), T, P) if tested else 0.0
            candidates.append((math.inf if off is None else abs(off), k, p))
            if candidates[0][0] < 0.05:
                break
        if not candidates or min(candidates, key=lambda x: x[0])[0] > 0.2:
            if candidates:
                print("left out", c, tables[list(SETS)[candidates[0][1]]][c]["identifier"]["name"], [round(x[0], 2) for x in candidates])
            continue
        off, k, p = min(candidates, key=lambda x: x[0])
        chosen[c] = f"{k} " + " ".join(short(p[key]) for key in KEYS)
    order = {c: i for i, c in enumerate(chosen)}
    pairs = []
    for r in json.loads((folder / "rehner2023_binary.json").read_text()):
        i, j = order.get(r["id1"]["cas"]), order.get(r["id2"]["cas"])
        if i is None or j is None or any(chosen[r[x]["cas"]][0] != "0" for x in ("id1", "id2")):
            continue
        site = (r.get("association_sites") or [None])[0]
        tail = f" {short(site['kappa_ab'])} {short(site['epsilon_k_ab'])}" if site else ""
        pairs.append(f"{min(i, j)} {max(i, j)} {round(r.get('k_ij', 0.0), 4):g}{tail}")
    return chosen, sorted(pairs, key=lambda s: [int(x) for x in s.split()[:2]])


def acceptors(pure: dict[str, str], index: list[dict]) -> list[str]:
    """Substances with oxygen or nitrogen beside carbon that accept hydrogen bonds but give none."""
    found = []
    for c in index:
        values = pure.get(c["cas"], "").split()
        elements = set(re.findall("[A-Z][a-z]?", c["formula"]))
        if values and float(values[5]) == 0 and float(values[6]) > 0 and "C" in elements and elements & {"O", "N"}:
            found.append(c["cas"])
    return sorted(found)


def rows(path: Path) -> list[list[str]]:
    return list(csv.reader(path.read_text().splitlines()))[3:]


def number(names: str) -> str:
    """CAS number of a name; the tables separate synonyms by ~|~."""
    for name in names.split("~|~"):
        try:
            return CAS_from_any(name.strip())
        except ValueError:
            continue
    raise ValueError(names)


def cpa(folder: Path) -> tuple[dict[str, str], list[str]]:
    chosen: dict[str, str] = {}
    pairs: dict[tuple[str, str], str] = {}
    for prefix in ("sCPA/sCPA", "CPA"):
        bonds, column = {}, 4 if prefix[0] == "s" else 6
        for r in rows(folder / f"{prefix}_assoc.csv"):
            other = r[2] if prefix[0] == "s" else r[3]
            if r[0].startswith("carbon dioxide"):
                cross = (float(r[column + 1]), float(r[column]))
            else:
                bonds[number(r[0])] = (float(r[column + 1]), float(r[column]))
                assert number(r[0]) == number(other) or "2-propanol" in r[0], r
        for r in rows(folder / f"{prefix}_like.csv"):
            donors, acceptors = float(r[4]), float(r[5])
            if not donors and not acceptors:
                continue
            c = number(r[0])
            if c in chosen:
                continue
            beta, energy = bonds.get(c, (0.0, 0.0))
            acid = not donors and beta > 0
            p = {"b": float(r[1]), "a0": float(r[2]), "c1": float(r[3]), "Tc": CPA_TC.get(c, Tc(c)), "donors": donors,
                 "acceptors": 0.0 if acid else acceptors, "dimers": float(acid), "beta": beta, "energy": energy}
            off = error(Cpa([p], np.zeros((1, 1)), {}), Tb(c)) if c != "124-38-9" else 0.0
            print(prefix, r[0].split("~")[0], c, None if off is None else round(off, 3))
            if off is None or abs(off) > 0.1:
                continue
            chosen[c] = " ".join(short(p[key]) for key in CPA_KEYS)
        for r in rows(folder / f"{prefix}_unlike.csv"):
            try:
                pairs.setdefault(tuple(sorted((number(r[0]), number(r[1])))), short(float(r[2])))
            except ValueError as exc:
                print("no CAS number:", exc)
    pairs["124-38-9", "7732-18-5"] += f" {short(cross[0])} {short(cross[1])}"
    return chosen, [f"{i} {j} {v}" for (i, j), v in sorted(pairs.items())]


def main() -> None:
    feos, clapeyron = Path(sys.argv[1]), Path(sys.argv[2])
    index = json.loads((ROOT / "web/src/data/components.json").read_text())["components"]
    pure, pairs = pcsaft(feos / "parameters/pcsaft", sorted(c["cas"] for c in index))
    bonded, bonded_pairs = cpa(clapeyron / "database/SAFT/CPA")
    accepting = [c for c in acceptors(pure, index) if c not in bonded]
    lines = ['"""Parameters of PC-SAFT and CPA. Generated by engine/scripts/build_saft_parameters.py; do not edit.', "",
             "PC-SAFT: feos (MIT or Apache-2.0), (c) feos-org and contributors. CPA: Clapeyron.jl (MIT), (c) Hon Wa Yew and",
             'Pierre Walker. The papers are named in the script."""', "",
             f"SOURCES = {list(SETS.values())!r}", "",
             f"# CAS number: index in SOURCES, {', '.join(KEYS)}.", "PCSAFT = {", *(f'    "{c}": "{v}",' for c, v in pure.items()), "}", "",
             "# Positions of two components in PCSAFT, k_ij and, where given, kappa and energy of their cross-association.",
             'PCSAFT_PAIRS = """', *pairs, '"""', "",
             f"# CAS number: {', '.join(CPA_KEYS)}.", "CPA = {", *(f'    "{c}": "{v}",' for c, v in bonded.items()), "}", "",
             "# CAS numbers, k_ij and, where given, beta and energy of the cross-association.",
             'CPA_PAIRS = """', *bonded_pairs, '"""', "",
             "# CAS numbers of the other substances that accept hydrogen bonds of water.",
             'ACCEPTORS = frozenset("""', *accepting, '""".split())', ""]
    (ROOT / "engine/opd_engine/data/saft.py").write_text("\n".join(lines))
    print(len(pure), "components,", len(pairs), "pairs;", len(bonded), "CPA components,", len(bonded_pairs), "pairs,", len(accepting), "acceptors")


if __name__ == "__main__":
    main()
