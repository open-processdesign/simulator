"""Mass transfer in a random packing, for the packed height from rates (T159J).

- Gas diffusion coefficient: Fuller, Schettler and Giddings (Ind. Eng. Chem. 58(5) (1966) 18; J. Phys.
  Chem. 73 (1969) 3679), with the atomic diffusion volumes in Poling, Prausnitz and O'Connell, table 11-1.
- Liquid at infinite dilution: Wilke and Chang (AIChE J. 1 (1955) 264), molar volume at the boiling
  point of Tyn and Calus, 0.285 V_c^1.048; between both ends of a pair, Vignes' logarithmic mean.
- Film coefficients and wetted area: Onda, Takeuchi and Okumoto (J. Chem. Eng. Jpn. 1 (1968) 56).
- Two films: H_OG = H_G + λ H_L with λ = m V/L, and HETP = H_OG ln λ/(λ − 1) for each ideal stage.
"""

from __future__ import annotations

import math
import re
from typing import Any

_R, _G = 8.314462618, 9.80665
_ATOMS = {"C": 15.9, "H": 2.31, "O": 6.11, "N": 4.54, "F": 14.7, "Cl": 21.0, "Br": 21.9, "I": 29.8, "S": 22.9}
_RING = -18.3  # aromatic and heterocyclic rings
_MOLECULES = {"1333-74-0": 6.12, "7440-59-7": 2.67, "7440-01-9": 5.98, "7440-37-1": 16.2, "7439-90-9": 24.5, "7440-63-3": 32.7,
              "7727-37-9": 18.5, "7782-44-7": 16.3, "630-08-0": 18.0, "124-38-9": 26.9, "10024-97-2": 35.9, "7664-41-7": 20.7,
              "7732-18-5": 13.1, "2551-62-4": 71.3, "7782-50-5": 38.4, "7726-95-6": 69.0, "7446-09-5": 41.8}
_ASSOCIATION = {"7732-18-5": 2.6, "67-56-1": 1.9, "64-17-5": 1.5}


_TOKEN = re.compile(r"\[[^\]]*\]|Br|Cl|[A-Za-z]|%\d\d|\d|[=#()./\\:-]")


def flat_rings(smiles: str) -> int:
    """Number of aromatic and heterocyclic rings in a SMILES string."""
    atoms: list[str] = []
    bonds: dict[int, dict[int, bool]] = {}  # neighbour: is it a double bond
    closures: list[tuple[int, int]] = []
    branches: list[int | None] = []
    open_rings: dict[str, tuple[int, bool]] = {}
    last: int | None = None
    double = False

    def join(a: int, b: int, kind: bool) -> None:
        bonds[a][b] = bonds[b][a] = kind

    for token in _TOKEN.findall(smiles):
        if token == "(":
            branches.append(last)
        elif token == ")":
            last = branches.pop()
        elif token == ".":
            last = None
        elif token in "=#:-/\\":
            double = token == "="
        elif token[0] == "%" or token.isdigit():
            assert last is not None
            if token in open_rings:
                other, kind = open_rings.pop(token)
                join(last, other, double or kind)
                closures.append((other, last))
            else:
                open_rings[token] = (last, double)
            double = False
        else:
            atoms.append(re.sub(r"^\[\d*|[@H+\-\d\]].*$", "", token) if token[0] == "[" else token)
            bonds[len(atoms) - 1] = {}
            if last is not None:
                join(last, len(atoms) - 1, double)
            last, double = len(atoms) - 1, False

    count = 0
    for start, end in closures:
        # Shortest way round without the closing bond.
        previous: dict[int, int] = {start: start}
        queue = [start]
        for atom in queue:
            for other in bonds[atom]:
                if other not in previous and (atom, other) != (start, end):
                    previous[other] = atom
                    queue.append(other)
        ring, atom = [end], end
        while atom != start:
            atom = previous[atom]
            ring.append(atom)
        hetero = any(atoms[i] not in ("C", "c") for i in ring)
        count += hetero or all(atoms[i].islower() or any(bonds[i].values()) for i in ring)
    return count


def diffusion_volume(cas: str, atoms: dict[str, float] | None, smiles: str | None) -> float | None:
    """Fuller's volume, cm³/mol; None when an atom has no increment."""
    if cas in _MOLECULES:
        return _MOLECULES[cas]
    if not atoms or any(a not in _ATOMS for a in atoms):
        return None
    return sum(_ATOMS[a] * n for a, n in atoms.items()) + _RING * flat_rings(smiles or "")


def gas_diffusion(T: float, P: float, m1: float, m2: float, v1: float, v2: float) -> float:
    """m²/s; molar masses in kg/mol, volumes in cm³/mol."""
    mass = 2 / (1 / (1000 * m1) + 1 / (1000 * m2))
    return 1e-4 * 0.00143 * T**1.75 / (P / 1e5 * math.sqrt(mass) * (v1 ** (1 / 3) + v2 ** (1 / 3)) ** 2)


def liquid_diffusion(T: float, viscosity: float, solvent_mass: float, association: float, critical_volume: float) -> float:
    """m²/s of a solute (critical volume in m³/mol) in a solvent (molar mass in kg/mol, viscosity in Pa·s)."""
    boiling = 0.285 * (1e6 * critical_volume) ** 1.048
    return 1e-4 * 7.4e-8 * math.sqrt(association * 1000 * solvent_mass) * T / (1000 * viscosity * boiling**0.6)


def onda(liquid: float, vapor: float, rho_l: float, mu_l: float, sigma: float, d_l: float, rho_v: float, mu_v: float, d_v: float,
         area: float, size: float, critical: float) -> tuple[float, float, float]:
    """(wetted area in m²/m³, k_L in m/s, k_G R T in m/s) for mass fluxes in kg/(m²·s)."""
    wetted = area * (1 - math.exp(-1.45 * (critical / sigma) ** 0.75 * (liquid / (area * mu_l)) ** 0.1
                                  * (liquid**2 * area / (rho_l**2 * _G)) ** -0.05 * (liquid**2 / (rho_l * sigma * area)) ** 0.2))
    k_l = 0.0051 * (mu_l * _G / rho_l) ** (1 / 3) * (liquid / (wetted * mu_l)) ** (2 / 3) \
        * (mu_l / (rho_l * d_l)) ** -0.5 * (area * size) ** 0.4
    k_v = (2.0 if size < 0.015 else 5.23) * area * d_v * (vapor / (area * mu_v)) ** 0.7 \
        * (mu_v / (rho_v * d_v)) ** (1 / 3) * (area * size) ** -2
    return wetted, k_l, k_v


def stage_height(row: dict[str, Any], pair: tuple[dict[str, Any], dict[str, Any]], section: float, area: float, size: float,
                 critical: float) -> dict[str, float]:
    """Heights of transfer units and of one ideal stage. `row`: a stage of the column; `pair`: light and
    heavy component with x, y, mass, volume (Fuller), critical_volume and association."""
    a, b = pair
    share = a["x"] / (a["x"] + b["x"])
    alpha = a["y"] / a["x"] / (b["y"] / b["x"])
    slope = alpha / (1 + (alpha - 1) * share) ** 2
    d_v = gas_diffusion(row["T"], row["P"], a["mass"], b["mass"], a["volume"], b["volume"])
    in_b = liquid_diffusion(row["T"], row["mu_l"], b["mass"], b["association"], a["critical_volume"])
    in_a = liquid_diffusion(row["T"], row["mu_l"], a["mass"], a["association"], b["critical_volume"])
    d_l = in_b ** (1 - share) * in_a**share
    L, V = row["liquid"] / section, row["vapor"] / section
    wetted, k_l, k_v = onda(L, V, row["rho_l"], row["mu_l"], row["sigma"], d_l, row["rho_v"], row["mu_v"], d_v, area, size, critical)
    h_g, h_l = V / row["rho_v"] / (k_v * wetted), L / row["rho_l"] / (k_l * wetted)
    stripping = slope * (row["vapor"] / row["mass_v"]) / (row["liquid"] / row["mass_l"])
    overall = h_g + stripping * h_l
    ratio = math.log(stripping) / (stripping - 1) if abs(stripping - 1) > 1e-9 else 1.0
    return {"wetted_share": wetted / area, "gas_height": h_g, "liquid_height": h_l, "stripping_factor": stripping,
            "overall_height": overall, "hetp": overall * ratio}


def sheet_wetted_share(velocity: float, rho_l: float, sigma: float, area: float, plastic: bool = False) -> float:
    """Effective share of the area of corrugated sheets, 1.16 η [(ρ_L/σ) g^½ u_L a^(−3/2)]^0.138 with η = 1 for steel and 0.62 for plastic,
    below the loading point and for `velocity` of 6 to 73 m³/(m²·h): Song, Seibert and Rochelle, Ind. Eng. Chem. Res. 57 (2018) 718, as
    printed by Zeng et al. in https://www.osti.gov/pages/servlets/purl/1886821, eq. 12. It can pass 1 where drops and ripples add area."""
    return 1.16 * (0.62 if plastic else 1.0) * (rho_l / sigma * math.sqrt(_G) * velocity * area**-1.5) ** 0.138


def structured(liquid: float, vapor: float, rho_l: float, mu_l: float, d_l: float, rho_v: float, mu_v: float, d_v: float,
               height: float, base: float, angle: float, voidage: float, area: float, wetted: float | None = None) -> tuple[float, float, float]:
    """(wetted area in m²/m³, k_L and k_V in m/s) of a corrugated packing, for mass fluxes in kg/(m²·s): Bravo, Rocha and Fair,
    Hydrocarb. Process. 64(1) (1985) 91, as printed in Chem. Engineering 5(3) (2021) 43 (open access).

    Corrugations of `height` and `base` (m) at `angle` (rad) to the horizontal. `wetted` is the wetted share of `area`; without it, the
    equation of Rocha, Bravo and Fair for gauze, 1 − 1.203 Fr^0.111."""
    side = math.hypot(base / 2, height)
    equivalent = base * height * (1 / (base + 2 * side) + 1 / (2 * side))
    flow = liquid * base * height / (4 * side + base)  # kg/s per metre of wetted perimeter
    film = 1.5 * flow / rho_l * (rho_l**2 * _G / (3 * mu_l * flow)) ** (1 / 3)
    gas = vapor / (rho_v * voidage * math.sin(angle))
    share = 1 - 1.203 * ((liquid / rho_l) ** 2 / (side * _G)) ** 0.111 if wetted is None else wetted
    k_v = 0.0338 * d_v / equivalent * (equivalent * rho_v * (gas + film) / mu_v) ** 0.8 * (mu_v / (rho_v * d_v)) ** (1 / 3)
    return max(share, 0.0) * area, 2 * math.sqrt(d_l * film / (math.pi * side)), k_v


def sieve_tray(velocity: float, liquid: float, width: float, length: float, weir: float, rho_v: float, mu_v: float, d_v: float, d_l: float) -> tuple[float, float]:
    """Transfer units (N_G, N_L) of a sieve tray: AIChE Bubble-Tray Design Manual (1958) in the SI form of Treybal, *Mass-Transfer
    Operations*, 3rd ed. (1980), eqs. 6.38 and 6.61 to 6.64.

    `velocity`: vapour over the active area, m/s; `liquid`: m³/s over a tray of the average `width` and the path `length`."""
    load, rate = velocity * math.sqrt(rho_v), liquid / width
    held = 6.10e-3 + 0.725 * weir - 0.238 * weir * load + 1.225 * rate
    gas = (0.776 + 4.57 * weir - 0.238 * load + 104.6 * rate) / math.sqrt(mu_v / (rho_v * d_v))
    return gas, 40000 * math.sqrt(d_l) * (0.213 * load + 0.15) * held * length / rate
