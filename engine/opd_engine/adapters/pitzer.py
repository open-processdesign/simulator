"""Aqueous electrolytes: Pitzer's ion-interaction model with reactions and precipitation (T187).

Activity coefficients follow Pitzer's equations in the form of Harvie, Møller & Weare (Geochim.
Cosmochim. Acta 48 (1984) 723), on the molality scale, with the unsymmetrical mixing terms of
Pitzer (J. Solution Chem. 4 (1975) 249). The Debye–Hückel slope comes from the density of water
and its dielectric constant (IAPWS). Parameters and equilibrium constants: `data/electrolytes.py`.

`equilibrate` finds the species, pH and precipitated salts of given amounts of ions in water:
amounts of every ion, of water and of hydrogen balance, every reaction and every salt present is in
equilibrium, and no other salt is supersaturated. With a gas space above the solution (T1340) water,
carbon dioxide and ammonia are also in equilibrium with an ideal gas in it.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np
from chemicals.iapws import Psat_IAPWS, iapws95_rhol_sat
from chemicals.permittivity import permittivity_IAPWS

from ..data.electrolytes import LAMBDA, MASTERS, PAIRS, PSI, SOLIDS, SPECIES, THETA, ZETA

T0 = 298.15
MW_WATER = 0.01801528  # kg/mol
WATER = 1 / MW_WATER  # mol in 1 kg
ATM = 101325.0
# Volatile species: log10 of molality / partial pressure in atm, coefficients of `log_k`. CO2(g) of pitzer.dat and NH3(g) of phreeqc.dat, PHREEQC 3 (USGS,
# public domain; https://github.com/usgs-coupled/phreeqc3). Water follows its vapour pressure (IAPWS).
HENRY = {"CO2": (11.74, -2.7311e-2, -4091.3, 0.0, 5.875e5, 2.307e-5), "NH3": (-18.758, 3.367e-4, 2.5113e3, 4.8619, 39.192, 0.0)}
_B = 1.2
_E, _K, _NA, _EPS0 = 1.602176634e-19, 1.380649e-23, 6.02214076e23, 8.8541878128e-12


def charge(name: str) -> int:
    for k in range(len(name) - 1, 0, -1):
        if name[k] in "+-":
            return int(name[k] + (name[k + 1:] or "1"))
        if not name[k].isdigit():
            break
    return 0


def _parameter(p: tuple[float, ...], T: float) -> float:
    return (p[0] + p[1] * (1 / T - 1 / T0) + p[2] * math.log(T / T0) + p[3] * (T - T0) + p[4] * (T * T - T0 * T0)
            + p[5] * (1 / (T * T) - 1 / (T0 * T0)))


def log_k(k: tuple[float, ...], T: float) -> float:
    return k[0] + k[1] * T + k[2] / T + k[3] * math.log10(T) + k[4] / (T * T) + k[5] * T * T


@lru_cache(maxsize=256)
def debye_huckel_slope(T: float) -> float:
    """A_φ in (kg/mol)^½ at the saturation pressure (0.3915 at 25 °C)."""
    rho = iapws95_rhol_sat(max(T, 273.16))
    eps = permittivity_IAPWS(T, rho)
    return math.sqrt(2 * math.pi * _NA * rho) * (_E * _E / (4 * math.pi * _EPS0 * eps * _K * T)) ** 1.5 / 3


def _j(x: float) -> tuple[float, float]:
    """Pitzer's J₀(x) and its derivative, in his closed approximation."""
    if x < 1e-12:
        return 0.0, 0.0
    c1, c2, c3, c4 = 4.581, 0.7237, 0.0120, 0.528
    e = math.exp(-c3 * x**c4)
    d = 4 + c1 * x**-c2 * e
    slope = c1 * e * (-c2 * x ** (-c2 - 1) - x**-c2 * c3 * c4 * x ** (c4 - 1))
    return x / d, 1 / d - x * slope / (d * d)


def _g(x: float) -> float:
    return 2 * (1 - (1 + x) * math.exp(-x)) / (x * x)


class Pitzer:
    """The model for one set of species at one temperature."""

    def __init__(self, names: list[str], T: float) -> None:
        self.names, self.T = names, T
        self.z = np.array([charge(n) for n in names], dtype=float)
        self.A = debye_huckel_slope(T)
        self.cations = [k for k, z in enumerate(self.z) if z > 0]
        self.anions = [k for k, z in enumerate(self.z) if z < 0]
        self.neutrals = [k for k, z in enumerate(self.z) if z == 0]
        self.pairs, self.missing, self.only_25 = [], [], []
        for c in self.cations:
            for a in self.anions:
                row = PAIRS.get((names[c], names[a]))
                if row is None:
                    self.missing.append((names[c], names[a]))
                    continue
                if all(v == 0 for p in row[1:5] for v in p[1:]):
                    self.only_25.append((names[c], names[a]))
                b0, b1, b2, c_phi = (_parameter(p, T) for p in row[1:5])
                self.pairs.append((c, a, *row[0], b0, b1, b2, c_phi / (2 * math.sqrt(abs(self.z[c] * self.z[a])))))
        self.like = []
        for group in (self.cations, self.anions):
            for n, i in enumerate(group):
                for j in group[n + 1:]:
                    theta = THETA.get(tuple(sorted((names[i], names[j]))))
                    self.like.append((i, j, _parameter(theta, T) if theta else 0.0))
        find = {n: k for k, n in enumerate(names)}
        def terms(table):
            return [(*(find[n] for n in key), _parameter(p, T)) for key, p in table.items() if all(n in find for n in key)]
        self.psi, self.lam, self.zeta = terms(PSI), terms(LAMBDA), terms(ZETA)

    def ln_gamma(self, m: np.ndarray) -> tuple[np.ndarray, float]:
        """Natural logarithms of the molal activity coefficients and of the activity of water."""
        z, A = self.z, self.A
        I = 0.5 * float(m @ (z * z))
        root = math.sqrt(I)
        total = float(m.sum())
        if I < 1e-14:
            return np.zeros(len(m)), -total * MW_WATER
        Z = float(m @ abs(z))
        # Plain numbers from here on: reading single elements of an array takes several times as long (T1314).
        charges, arrays, m, out = z.tolist(), z, m.tolist(), [0.0] * len(m)
        F = -A * (root / (1 + _B * root) + 2 / _B * math.log(1 + _B * root))
        osmotic = -A * I * root / (1 + _B * root)
        sum_c = 0.0
        for c, a, a1, a2, b0, b1, b2, C in self.pairs:
            x1, x2 = a1 * root, a2 * root
            e1, e2 = math.exp(-x1), math.exp(-x2)
            g1, g2 = _g(x1), _g(x2)
            mm = m[c] * m[a]
            B = b0 + b1 * g1 + b2 * g2
            F += mm * (b1 * (e1 - g1) + b2 * (e2 - g2)) / I  # B' = [β1 g'(x1) + β2 g'(x2)] / I, g' = −g + e^−x
            osmotic += mm * (b0 + b1 * e1 + b2 * e2 + Z * C)
            out[c] += m[a] * (2 * B + Z * C)
            out[a] += m[c] * (2 * B + Z * C)
            sum_c += mm * C
        for i, j, theta in self.like:
            e_theta = e_prime = 0.0
            if charges[i] != charges[j]:
                f = 6 * A * root
                xij, xii, xjj = f * charges[i] * charges[j], f * charges[i] * charges[i], f * charges[j] * charges[j]
                (jij, dij), (jii, dii), (jjj, djj) = _j(xij), _j(xii), _j(xjj)
                zz = charges[i] * charges[j]
                e_theta = zz / (4 * I) * (jij - 0.5 * jii - 0.5 * jjj)
                e_prime = -e_theta / I + zz / (8 * I * I) * (xij * dij - 0.5 * xii * dii - 0.5 * xjj * djj)
            mm = m[i] * m[j]
            F += mm * e_prime
            osmotic += mm * (theta + e_theta + I * e_prime)
            out[i] += 2 * m[j] * (theta + e_theta)
            out[j] += 2 * m[i] * (theta + e_theta)
        for table in (self.psi, self.zeta):
            for i, j, k, p in table:
                osmotic += m[i] * m[j] * m[k] * p
                out[i] += m[j] * m[k] * p
                out[j] += m[i] * m[k] * p
                out[k] += m[i] * m[j] * p
        for i, j, p in self.lam:
            same = 0.5 if i == j else 1.0
            osmotic += same * m[i] * m[j] * p
            out[i] += 2 * same * m[j] * p
            out[j] += 2 * same * m[i] * p
        return np.array(out) + (arrays * arrays * F + abs(arrays) * sum_c), -MW_WATER * (total + 2 * osmotic)

    def ln_activity(self, m: np.ndarray) -> tuple[np.ndarray, float]:
        g, water = self.ln_gamma(m)
        return g + np.log(np.maximum(m, 1e-300)), water


@dataclass
class Solution:
    T: float
    names: list[str]
    molality: np.ndarray
    ln_gamma: np.ndarray
    ln_water: float  # activity of water
    water: float  # kg of liquid water left
    solids: dict[str, float]  # mol
    saturation: dict[str, float]  # log10 of the saturation ratio of every salt
    model: Pitzer = field(repr=False, default=None)  # type: ignore[assignment]
    gas: dict[str, float] = field(default_factory=dict)  # mol of H2O, CO2 and NH3 in the gas above it

    @property
    def pH(self) -> float | None:
        if "H+" not in self.names:
            return None
        k = self.names.index("H+")
        return -(math.log(self.molality[k]) + self.ln_gamma[k]) / math.log(10) if self.molality[k] > 0 else None

    @property
    def ionic_strength(self) -> float:
        return 0.5 * float(self.molality @ self.model.z**2)


class ElectrolyteError(ValueError):
    pass


class UnbalancedCharge(ElectrolyteError):
    pass


def in_masters(name: str) -> dict[str, float]:
    """A species as masters and water."""
    if name in SPECIES:
        return dict(SPECIES[name][0])
    if name in MASTERS or name == "H2O":
        return {name: 1.0}
    raise ElectrolyteError(f"unknown ion {name}")


def solid_in_masters(name: str) -> dict[str, float]:
    return dict(_solid_in_masters(name))


@lru_cache(maxsize=256)
def _solid_in_masters(name: str) -> dict[str, float]:
    out: dict[str, float] = {}
    for species, n in SOLIDS[name][1].items():
        for master, k in in_masters(species).items():
            out[master] = out.get(master, 0.0) + n * k
    return {k: v for k, v in out.items() if abs(v) > 1e-12}


@dataclass(frozen=True)
class Space:
    """The gas above a solution: its volume as V/(RT) in mol/Pa, or the water vapour that it holds in mol. Species that are not in `species` stay dissolved."""

    size: float = 0.0
    steam: float | None = None
    species: tuple[str, ...] = tuple(HENRY)


def henry(name: str, T: float) -> float:
    """Molality over partial pressure at infinite dilution, mol/(kg Pa)."""
    return 10 ** log_k(HENRY[name], T) / ATM


def equilibrate(amounts: dict[str, float], water: float, T: float, *, precipitate: bool = True,
                guess: Solution | None = None, space: Space | None = None) -> Solution:
    """Equilibrium of `amounts` (mol of ions and species) in `water` kg at T, with the gas in `space` if there is one.

    Far above saturation the model has no solution to start from; then water is taken away step by step.
    """
    try:
        return _equilibrate(amounts, water, T, precipitate, guess, space)
    except UnbalancedCharge:
        raise
    except (ElectrolyteError, OverflowError):
        if not precipitate:
            raise
    state = None
    for share in (16, 8, 5, 3.5, 2.5, 2, 1.7, 1.4, 1.2, 1.1, 1):
        try:
            state = _equilibrate(amounts, water * share, T, True, state, space)
        except (ElectrolyteError, OverflowError):
            if share == 1:
                raise ElectrolyteError("no equilibrium found: the solution is more concentrated than the model can describe") from None
    return state


def _equilibrate(amounts: dict[str, float], water: float, T: float, precipitate: bool, guess: Solution | None,
                 space: Space | None = None) -> Solution:
    total: dict[str, float] = {}
    for name, n in amounts.items():
        for master, k in in_masters(name).items():
            total[master] = total.get(master, 0.0) + n * k
    if abs(sum(charge(n) * v for n, v in amounts.items())) > 1e-6 * max(1e-9, sum(abs(charge(n)) * v for n, v in amounts.items())):
        raise UnbalancedCharge("the charges of the ions do not balance")
    n_water = water * WATER + total.pop("H2O", 0.0)
    n_h = total.pop("H+", 0.0)
    masters = [m for m in MASTERS if m != "H+" and total.get(m, 0.0) > 0]
    present = {*masters, "H+", "H2O"}
    names = ["H+", *masters, *(s for s, (made, _) in SPECIES.items() if set(made) <= present)]
    model = Pitzer(names, T)
    basis = ["H+", *masters]
    made = np.zeros((len(names), len(basis)))  # species j holds made[j, i] of master i
    hydration = np.zeros(len(names))
    ln_formation = np.zeros(len(names))
    for j, name in enumerate(names):
        for master, k in in_masters(name).items():
            if master == "H2O":
                hydration[j] = k
            else:
                made[j, basis.index(master)] = k
        if name in SPECIES:
            ln_formation[j] = log_k(SPECIES[name][1], T) * math.log(10)
    b = np.array([n_h, *(total[m] for m in masters)])
    scale = np.maximum(abs(b), 0.0)
    scale[0] = max(abs(n_h), 1e-7 * water)
    salts = {n: s for n, s in ((n, solid_in_masters(n)) for n, row in SOLIDS.items()
                                if row[4][0] <= T - 273.15 <= row[4][1]) if set(s) <= present}
    salt_k = {n: log_k(SOLIDS[n][2], T) * math.log(10) for n in salts}
    vector = {n: np.array([s.get(k, 0.0) for k in basis]) for n, s in salts.items()}
    # Reaction of the salt written in masters: add the formation constants of its species.
    for n in salts:
        salt_k[n] -= sum(k * log_k(SPECIES[s][1], T) * math.log(10) for s, k in SOLIDS[n][1].items() if s in SPECIES)

    def species(x: np.ndarray, ln_a: np.ndarray, gamma: np.ndarray, water_part: np.ndarray) -> np.ndarray:
        """Molalities from ln m and ln a of the masters; mass action gives the others. `water_part` is hydration · ln a of water."""
        return np.exp(np.minimum(np.maximum(made @ ln_a + water_part + ln_formation - gamma, -300), 50)) if len(names) > len(basis) else np.exp(x)

    active: list[str] = [n for n in (guess.solids if guess else {}) if n in salts]
    x = _start(b, water, names, made, ln_formation, basis)
    kg = water
    if guess is not None and guess.names == names:
        x = np.log(np.maximum(guess.molality[:len(basis)], 1e-30))
        kg = guess.water
    amount = np.array([guess.solids[n] for n in active] if guess else [])
    tried: set[tuple[str, ...]] = set()
    for _ in range(40):
        x, kg, amount, m, gamma, ln_w, gas = _solve(x, kg, amount, active, b, scale, n_water, model, species, made, hydration, vector, salts, salt_k, space)
        ln_master = x + gamma[:len(basis)]
        index = {n: float(vector[n] @ ln_master + salts[n].get("H2O", 0.0) * ln_w - salt_k[n]) for n in salts}
        if len(amount) and amount.min() < -1e-12 * max(1.0, n_water):
            k = int(np.argmin(amount))
            tried.add(tuple(sorted(active)))
            active.pop(k)
            amount = np.delete(amount, k)
            continue
        over = {n: v for n, v in index.items() if n not in active and v > 1e-6 and SOLIDS[n][3]
                and tuple(sorted([*active, n])) not in tried}
        if not precipitate or not over:
            break
        # Phase rule: with as many salts as ions, the new one takes the place of another.
        new = max(over, key=lambda n: over[n] / sum(abs(v) for v in vector[n]))
        if np.linalg.matrix_rank(np.array([vector[n] for n in [*active, new]])) <= len(active):
            share = np.linalg.lstsq(np.array([vector[n] for n in active]).T, vector[new], rcond=None)[0]
            k = min((k for k in range(len(active)) if share[k] > 1e-9), key=lambda k: amount[k] / share[k])
            tried.add(tuple(sorted(active)))
            active.pop(k)
            amount = np.delete(amount, k)
        active.append(new)
        amount = np.append(amount, 0.0)
    return Solution(T, names, m, gamma, ln_w, kg, dict(zip(active, (max(float(a), 0.0) for a in amount))),
                    {n: v / math.log(10) for n, v in index.items()}, model, gas)


def _start(b, water, names, made, ln_formation, basis) -> np.ndarray:
    """First guess: pH by bisection for an ideal solution, where each ion shares out linearly."""
    shares = [[(float(made[j, 0]), float(ln_formation[j])) for j in range(len(names))
               if made[j, i] and not any(made[j, k] for k in range(1, len(basis)) if k != i)] for i in range(1, len(basis))]
    held = [math.log(max(float(n), 1e-30)) - math.log(water) for n in b[1:]]
    ln_hydroxide = float(ln_formation[names.index("OH-")])
    acid = float(b[0]) / water

    def at(pH: float) -> tuple[list[float], float]:
        ln_h = -pH * math.log(10)
        x, used = [ln_h], math.exp(ln_h)
        for rows, amount in zip(shares, held):
            factor = [math.exp(min(h * ln_h + k, 200)) for h, k in rows]
            x.append(amount - math.log(sum(factor)))
            used += sum(h * f for (h, _), f in zip(rows, factor)) * math.exp(x[-1])
        return x, used - math.exp(min(-ln_h + ln_hydroxide, 200)) - acid

    low, high = -3.0, 17.0
    for _ in range(60):
        middle = 0.5 * (low + high)
        if at(middle)[1] > 0:
            low = middle
        else:
            high = middle
    return np.array(at(0.5 * (low + high))[0])


def _solve(x, kg, amount, active, b, scale, n_water, model, species, made, hydration, vector, salts, salt_k, space):
    """Newton's method on ln m of the masters, ln kg of water and mol of the active salts.

    A volatile species j holds size · p_j mol in the gas, with p_j = m_j γ_j / H_j: it enters the balances like one more dissolved species."""
    size, n_active = len(x), len(active)
    gamma, ln_w = model.ln_gamma(np.exp(np.clip(x, -300, 5)) @ np.eye(size, len(model.names)))
    formula = np.array([vector[n] for n in active]).reshape(n_active, size)
    bound = np.array([salts[n].get("H2O", 0.0) for n in active])
    constant = np.array([salt_k[n] for n in active])
    volatile = [model.names.index(n) for n in space.species if n in model.names] if space else []
    solubility = np.array([henry(model.names[j], model.T) for j in volatile])
    up, up_water = made[volatile], hydration[volatile]
    p_pure = Psat_IAPWS(model.T) if space else 0.0
    size_gas, steam, held = 0.0, 0.0, np.zeros(len(volatile))
    previous = math.inf
    # Balances with a few terms are added up as plain numbers: an operation on a short array takes longer than all of them (T1314).
    n = size + 1 + n_active
    made_T, formula_T, up_T, per_kg = made.T, formula.T, up.T, scale[:, None]
    wanted, scales, nothing = b.tolist(), scale.tolist(), [0.0] * size
    J = np.zeros((n, n))
    if n_active:  # these parts of the matrix stay
        J[:size, size + 1:] = formula_T / per_kg
        J[size, size + 1:] = bound / n_water
        J[size + 1:, :size] = formula
    head, water_part = gamma[:size], hydration * ln_w
    for round_ in range(200):
        m = species(x, x + head, gamma, water_part)
        new_gamma, new_ln_w = model.ln_gamma(m)
        shift = float(abs(new_gamma - gamma).max()) if len(gamma) else 0.0
        # Damped substitution of the activity coefficients outside, Newton inside.
        weight = 1.0 if shift < 0.3 else 0.3 / shift
        if round_ > 40:
            weight *= 0.5
        gamma = gamma + weight * (new_gamma - gamma)
        ln_w = ln_w + weight * (new_ln_w - ln_w)
        head, water_part = gamma[:size], hydration * ln_w
        before = x
        for _ in range(60):
            ln_a = x + head
            m = species(x, ln_a, gamma, water_part)
            if space:
                steam = space.steam if space.steam is not None else space.size * p_pure * math.exp(ln_w)
                size_gas = steam / (p_pure * math.exp(ln_w))
                held = size_gas * m[volatile] * np.exp(gamma[volatile]) / solubility
            dissolved, bound_water = (made_T @ m).tolist(), float(hydration @ m)
            crystals = (formula_T @ amount).tolist() if n_active else nothing
            above = (up_T @ held).tolist() if volatile else nothing
            rest = [-((kg * d + c + g - w) / s) for d, c, g, w, s in zip(dissolved, crystals, above, wanted, scales)]
            rest.append(-((kg * WATER + kg * bound_water + float(bound @ amount) + float(up_water @ held) + steam - n_water) / n_water))
            if n_active:
                rest += (-(formula @ ln_a + bound * ln_w - constant)).tolist()
            slope, slope_water = kg * (made_T * m) @ made, kg * (hydration * m) @ made
            if volatile:
                slope, slope_water = slope + (up_T * held) @ up, slope_water + (up_water * held) @ up
            J[:size, :size] = slope / per_kg
            J[:size, size] = [kg * d / s for d, s in zip(dissolved, scales)]
            J[size, :size] = slope_water / n_water
            J[size, size] = kg * (WATER + bound_water) / n_water
            try:
                step = np.linalg.solve(J, rest)
            except np.linalg.LinAlgError:
                step = np.linalg.lstsq(J, rest, rcond=None)[0]
            changes = step.tolist()
            largest = max(map(abs, changes[:size + 1]))
            limit = min(1.0, 1.5 / max(1e-30, largest))
            x = x + limit * step[:size]
            kg *= math.exp(limit * changes[size])
            if n_active:
                amount = amount + limit * step[size + 1:]
            if limit == 1.0 and largest < 1e-11:
                break
        if not (np.all(np.isfinite(x)) and 0 < kg):
            break
        if shift < 1e-9 and abs(new_ln_w - ln_w) < 1e-11 and float(np.max(abs(x - before))) < 1e-8:
            m = species(x, x + head, gamma, water_part)
            gas = {"H2O": steam, **{model.names[j]: float(size_gas * m[j] * math.exp(gamma[j]) / h) for j, h in zip(volatile, solubility)}} if space else {}
            return x, kg, amount, m, gamma, ln_w, gas
        previous = shift
    raise ElectrolyteError(f"no equilibrium found (the activity coefficients still change by {previous:.1g})")


def vapour_pressure(solution: Solution) -> float:
    return math.exp(solution.ln_water) * Psat_IAPWS(solution.T)


def partial_pressures(solution: Solution) -> dict[str, float]:
    """Pa of water, carbon dioxide and ammonia over the solution."""
    out = {"H2O": vapour_pressure(solution)}
    for name in HENRY:
        if name in solution.names:
            k = solution.names.index(name)
            out[name] = float(solution.molality[k]) * math.exp(solution.ln_gamma[k]) / henry(name, solution.T)
    return out
