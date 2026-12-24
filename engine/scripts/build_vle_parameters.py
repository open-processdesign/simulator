"""Build `opd_engine/data/vle_parameters.py`: binary parameters fitted to measurements (T360–T364, T367).

The measured points come from the NIST ThermoML archive (see `thermoml.py`). Per pair of components
of the app:

- NRTL, Wilson and UNIQUAC with the vapour pressures of the engine and an ideal vapour, which is how
  the engine uses them: points up to 5 bar and 0.9 T_c, spread over at least 40 % of the composition.
- k_ij of Peng–Robinson and SRK: bubble points of any pressure.
- k_ij of PC-SAFT and CPA, for pairs without a published one: about 16 bubble points per pair.

The sum of a soft-L1 loss of ln(P/P_exp) and y − y_exp is minimised. An article whose own pure
points miss the vapour pressure of the engine by more than 5 % is not used. A fit is kept only if it
follows the data (limits below). NRTL and UNIQUAC parameters that split the liquid are kept only if
the archive has a liquid–liquid equilibrium of the pair. `--check` predicts each article from the
others and compares with what the engine used before.

Run from the repository root:  python engine/scripts/build_vle_parameters.py DIR [--check]
"""

from __future__ import annotations

import math
import sys
import warnings
from collections import Counter, defaultdict
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np
from chemicals import Pc, Tc, omega
from fluids.constants import R
from scipy.optimize import least_squares

import thermoml
from opd_engine.adapters import activity_estimates as models
from opd_engine.adapters import cubic_kij, saft
from opd_engine.adapters.association_eos import HelmholtzPhase
from opd_engine.adapters.reference import _liquid_volumes, _Thermo, _uniquac_size
from opd_engine.models import load
from thermo.interaction_parameters import IPDB

warnings.filterwarnings("ignore")
OUT = Path(__file__).resolve().parents[1] / "opd_engine" / "data" / "vle_parameters.py"
SCALE_P, SCALE_Y = 0.02, 0.01
MAX_P, MAX_TR, MAX_PURE = 5e5, 0.9, 0.05
LIMITS = {"activity": (0.04, 0.02), "cubic": (0.08, 0.03)}  # mean |P/P_exp − 1| and |y − y_exp|
REPLACE = 0.05, 3.0  # a ChemSep entry gives way if its pressures are off by this much, and this many times the fit
HEADER = '''"""Binary parameters fitted to measurements of the NIST ThermoML archive (T360–T364, T367).

Written by `engine/scripts/build_vle_parameters.py`; do not edit. Measurements: ThermoML archive,
National Institute of Standards and Technology, doi 10.18434/mds2-2422; the parameters are ours.

ROWS: CAS i, CAS j, model | b_ij, b_ji (K) and α (NRTL), a_ij = −a_ji (Wilson) or 0 (UNIQUAC); or
k_ij (PR, SRK, PC-SAFT, CPA); then number of points, lowest and highest temperature (K), mean deviation of the
bubble pressure (%) and of the vapour mole fraction (0.01) | articles, as lines of ARTICLES.
"""
'''
SAFT = ("PCSAFT", "CPA")
MODELS = ("NRTL", "Wilson", "UNIQUAC", "PR", "SRK", *SAFT)
STARTS = [(0.0, 0.0), (300.0, 300.0), (600.0, -100.0), (-100.0, 600.0), (-200.0, 100.0), (900.0, 600.0)]


@lru_cache(maxsize=4000)
def vapor_pressure(cas: str) -> Any:
    doc = {"format": "opd-flowsheet", "version": "0.1", "name": "x", "components": [{"id": "a", "name": "a", "cas": cas}],
           "thermo": {"package": "IDEAL"}, "units": [], "streams": []}
    return _Thermo(load(doc)).props.VaporPressures[0]


def _saturation(cas: str, T: np.ndarray) -> np.ndarray:
    curve = vapor_pressure(cas)
    known = {t: curve.T_dependent_property(float(t)) for t in set(T.tolist())}
    return np.array([known[t] if known[t] else math.nan for t in T.tolist()])


def _arrays(points: list[thermoml.Point]) -> tuple[np.ndarray, ...]:
    T, P, x = (np.array([p[k] for p in points], dtype=float) for k in range(3))
    return T, P, x, np.array([math.nan if p.y is None else p.y for p in points])


class Activity:
    """Modified Raoult's law with one of the three models."""

    def __init__(self, model: str, cas: tuple[str, str]) -> None:
        self.model, self.cas = model, cas
        self.size = self.a = None
        if model == "UNIQUAC":
            rq = [_uniquac_size(c) for c in cas]
            self.size = None if None in rq else tuple(zip(*rq))
        if model == "Wilson" and (v := _liquid_volumes(*cas)):
            self.a = (math.log(v[1] / v[0]), math.log(v[0] / v[1]))
        self.usable = model == "NRTL" or bool(self.size or self.a)

    def gammas(self, b: Any, alpha: float, T: Any, x: Any) -> tuple[np.ndarray, np.ndarray]:
        if self.model == "NRTL":
            out = models._nrtl(*b, alpha, T, x)
        elif self.model == "Wilson":
            out = models._wilson(*b, self.a, T, x)
        else:
            out = models._uniquac(*b, self.size, T, x)
        return np.split(out, 2)

    def deviations(self, values: Any, data: Any, saturation: Any) -> tuple[np.ndarray, np.ndarray]:
        """ln(P/P_exp) and y − y_exp."""
        T, P, x, y = data
        z = np.clip(x, 1e-9, 1 - 1e-9)
        l1, l2 = self.gammas(values[:2], values[2], T, z)
        p1, p2 = z * np.exp(l1) * saturation[0], (1 - z) * np.exp(l2) * saturation[1]
        return np.log((p1 + p2) / P), p1 / (p1 + p2) - y

    def splits(self, values: Any, T: float) -> bool:
        x = np.linspace(0.005, 0.995, 199)
        l1, l2 = self.gammas(values[:2], values[2], T, x)
        return bool(np.min(np.diff(np.log(x / (1 - x)) + l1 - l2)) < 0)

    def fit(self, data: Any, saturation: Any, may_split: bool) -> tuple[float, float, float] | None:
        found = []
        sign = 1.0 if self.model == "NRTL" else -1.0
        for alpha in (0.3, 0.2, 0.47) if self.model == "NRTL" else (0.0,):
            def residuals(b: Any) -> np.ndarray:
                p, y = self.deviations((*b, alpha), data, saturation)
                out = np.concatenate((p / SCALE_P, y[np.isfinite(y)] / SCALE_Y))
                return np.clip(np.nan_to_num(out, nan=1e3, posinf=1e3, neginf=-1e3), -1e3, 1e3)
            best = min((least_squares(residuals, [sign * s for s in start], bounds=(-5000, 5000), x_scale=300.0, loss="soft_l1", max_nfev=60)
                        for start in STARTS), key=lambda f: f.cost)
            values = (float(best.x[0]), float(best.x[1]), alpha)
            if max(map(abs, best.x)) < 4900 and (may_split or not self.splits(values, float(np.min(data[0])))):
                found.append((best.cost * (1.0 if alpha in (0.3, 0.0) else 1.15), values))
        return min(found)[1] if found else None


class Cubic:
    """Bubble points of Peng–Robinson or SRK, for many k_ij at once."""

    def __init__(self, model: str, cas: tuple[str, str]) -> None:
        self.model, self.cas = model, cas
        critical = [(Tc(c), Pc(c), omega(c)) for c in cas]
        self.usable = all(v is not None for c in critical for v in c)
        self.critical = critical

    def _pure(self, T: np.ndarray) -> tuple[list[np.ndarray], list[float]]:
        a, b = [], []
        for tc, pc, w in self.critical:
            m = 0.37464 + 1.54226 * w - 0.26992 * w * w if self.model == "PR" else 0.480 + 1.574 * w - 0.176 * w * w
            a.append(cubic_kij._OMEGA_A[self.model] * (R * tc) ** 2 / pc * (1 + m * (1 - np.sqrt(T / tc))) ** 2)
            b.append(cubic_kij._OMEGA_B[self.model] * R * tc / pc)
        return a, b

    def _phi(self, a: Any, a12: Any, b: Any, z: Any, T: Any, P: Any, liquid: bool) -> tuple[np.ndarray, np.ndarray]:
        z1, z2 = z, 1 - z
        mix = z1 * z1 * a[0] + 2 * z1 * z2 * a12 + z2 * z2 * a[1]
        size = z1 * b[0] + z2 * b[1]
        A, B = mix * P / (R * T) ** 2, size * P / (R * T)
        u, w = (2.0, -1.0) if self.model == "PR" else (1.0, 0.0)
        c2, c1, c0 = (u - 1) * B - 1, A + w * B * B - u * B - u * B * B, -(A * B + w * B * B + w * B**3)
        # Roots of Z³ + c2 Z² + c1 Z + c0 in closed form.
        q, r = (3 * c1 - c2 * c2) / 9, (9 * c2 * c1 - 27 * c0 - 2 * c2**3) / 54
        d = q**3 + r * r
        s = np.sqrt(np.maximum(d, 0))
        one = np.cbrt(r + s) + np.cbrt(r - s) - c2 / 3
        root = np.sqrt(np.maximum(-q, 1e-300))
        angle = np.arccos(np.clip(r / root**3, -1, 1))
        large = 2 * root * np.cos(angle / 3) - c2 / 3
        small = 2 * root * np.cos((angle + 2 * np.pi) / 3) - c2 / 3
        Z = np.where(d >= 0, one, np.where(small > B, small, large) if liquid else large)
        root = math.sqrt(u * u - 4 * w)
        term = A / (B * root) * np.log((2 * Z + B * (u + root)) / (2 * Z + B * (u - root)))
        out = []
        for k, cross in enumerate((z1 * a[0] + z2 * a12, z1 * a12 + z2 * a[1])):
            out.append(b[k] / size * (Z - 1) - np.log(Z - B) - term * (2 * cross / mix - b[k] / size))
        return out[0], out[1]

    def deviations(self, kij: Any, data: Any, steps: int = 80) -> tuple[np.ndarray, np.ndarray]:
        T, P_exp, x, y_exp = data
        k = np.atleast_1d(kij)[:, None]
        a, b = self._pure(T)
        a12 = np.sqrt(a[0] * a[1]) * (1 - k)
        P = np.broadcast_to(P_exp, a12.shape).copy()
        wilson = [pc * np.exp(5.373 * (1 + w) * (1 - tc / T)) for tc, pc, w in self.critical]
        raoult = x * wilson[0] / (x * wilson[0] + (1 - x) * wilson[1])
        y = np.broadcast_to(np.where(np.isfinite(y_exp), y_exp, raoult), a12.shape).copy()
        for _ in range(steps):
            l1, l2 = self._phi(a, a12, b, x, T, P, True)
            v1, v2 = self._phi(a, a12, b, y, T, P, False)
            p1, p2 = x * np.exp(l1 - v1), (1 - x) * np.exp(l2 - v2)
            total = p1 + p2
            y = np.clip(p1 / total, 0, 1)
            change = np.clip(total, 0.7, 1.4)
            P = P * change
        lost = (np.abs(total - 1) > 1e-4) | ((np.abs(l1 - v1) < 1e-4) & (np.abs(l2 - v2) < 1e-4)) | ~np.isfinite(total)
        return np.where(lost, math.nan, np.log(P / P_exp)), np.where(lost, math.nan, y - y_exp)

    def fit(self, data: Any) -> float | None:
        def cost(grid: np.ndarray) -> np.ndarray:
            p, y = self.deviations(grid, data)
            p = np.where(np.isfinite(p), p, 1.0) / SCALE_P
            y = np.where(np.isfinite(y), y, np.where(np.isfinite(data[3]), 1.0, 0.0)) / SCALE_Y
            return np.sum(np.sqrt(1 + p * p) - 1 + np.sqrt(1 + y * y) - 1, axis=1)
        grid = np.arange(-0.4, 0.701, 0.02)
        k = int(np.argmin(cost(grid)))
        if k in (0, len(grid) - 1):
            return None
        fine = grid[k] + np.arange(-0.02, 0.0201, 0.001)
        return round(float(fine[int(np.argmin(cost(fine)))]), 3)


class Association:
    """Bubble points of PC-SAFT or CPA, point by point, with the phases of the engine."""

    def __init__(self, model: str, cas: tuple[str, str]) -> None:
        self.model, self.cas = model, cas
        self.constants = saft._Constants([f(c) for c in cas] for f in (Tc, Pc, omega))
        associating = set(saft.data.CPA) & set(cas)
        self.usable = (all(saft.pcsaft_component(c) for c in cas) if model == "PCSAFT"
                       else bool(associating) and None not in (*self.constants.Tcs, *self.constants.Pcs, *self.constants.omegas))
        self.start: dict[tuple[float, ...], tuple[float, float]] = {}

    def deviations(self, kij: float, data: Any) -> tuple[np.ndarray, np.ndarray]:
        equation = saft.model(self.model, list(self.cas), self.constants, [[0.0, kij], [kij, 0.0]])
        gas, liquid = (HelmholtzPhase(equation, [None, None], liquid=k) for k in (False, True))
        out = []
        for T, P_exp, x, y_exp in zip(*(d.tolist() for d in data)):
            key = (T, P_exp, x)
            wilson = [z * pc * math.exp(5.373 * (1 + w) * (1 - tc / T)) for z, tc, pc, w in
                      zip((x, 1 - x), self.constants.Tcs, self.constants.Pcs, self.constants.omegas)]
            guess = y_exp if math.isfinite(y_exp) else wilson[0] / sum(wilson)
            P, y = self.start.get(key, (P_exp, guess))
            restarts = 0
            result = (math.nan, math.nan)
            try:
                for _ in range(60):
                    l = liquid.to(T=T, P=P, zs=[x, 1 - x]).lnphis()
                    v = gas.to(T=T, P=P, zs=[y, 1 - y]).lnphis()
                    p1, p2 = x * math.exp(l[0] - v[0]), (1 - x) * math.exp(l[1] - v[1])
                    total, new = p1 + p2, p1 / (p1 + p2)
                    if not 0.02 < P / P_exp < 50:
                        break
                    if max(abs(l[0] - v[0]), abs(l[1] - v[1])) < 1e-3:  # the same phase twice: no gas at this pressure
                        if restarts == 4:
                            break
                        restarts += 1
                        P, y = P_exp * 0.5**restarts, guess
                        continue
                    done = abs(total - 1) < 1e-4 and abs(new - y) < 1e-4
                    P, y = P * min(max(total, 0.6), 1.6), new
                    if done:
                        result = (math.log(P / P_exp), y - y_exp)
                        self.start[key] = (P, y)
                        break
            except (ValueError, ArithmeticError):
                pass
            out.append(result)
        return tuple(np.array(column) for column in zip(*out))

    def fit(self, data: Any) -> float | None:
        def cost(k: float) -> float:
            p, y = self.deviations(k, data)
            p = np.where(np.isfinite(p), p, 1.0) / SCALE_P
            y = np.where(np.isfinite(y), y, np.where(np.isfinite(data[3]), 1.0, 0.0)) / SCALE_Y
            return float(np.sum(np.sqrt(1 + p * p) - 1 + np.sqrt(1 + y * y) - 1))
        found = {k: cost(k) for k in (-0.1, 0.0, 0.1)}
        for _ in range(12):  # golden rule with a growing bracket
            best = min(found, key=found.get)
            below, above = [k for k in found if k < best], [k for k in found if k > best]
            if not below or not above:
                k = best + (0.1 if below else -0.1)
                if abs(k) > 0.6:
                    return None
            else:
                low, high = max(below), min(above)
                if high - low < 0.004:
                    break
                k = best + 0.4 * ((high - best) if high - best > best - low else (low - best))
            found[k] = cost(k)
        return round(min(found, key=found.get), 4)


def _mean(p: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """Mean |P/P_exp − 1|, a lost point counting as 100 %, and mean |Δy|."""
    known = np.isfinite(y)
    return (float(np.mean(np.where(np.isfinite(p), np.abs(np.expm1(np.clip(p, -5, 3))), 1.0))),
            float(np.mean(np.abs(y[known]))) if known.any() else 0.0)


def _good_articles(cas: tuple[str, str], points: list[thermoml.Point]) -> list[thermoml.Point]:
    bad = set()
    for k, end in enumerate((1.0, 0.0)):
        pure = [p for p in points if p.x == end]
        if pure:
            T, P, _, _ = _arrays(pure)
            off = np.abs(P / _saturation(cas[k], T) - 1)
            by_article: dict[str, list[float]] = defaultdict(list)
            for p, o in zip(pure, off):
                if np.isfinite(o):
                    by_article[p.doi].append(o)
            bad |= {doi for doi, values in by_article.items() if np.median(values) > MAX_PURE}
    return [p for p in points if p.doi not in bad]


def _spread(points: list[thermoml.Point], least: float, number: int) -> bool:
    inside = [p.x for p in points if 0.02 <= p.x <= 0.98]
    return len(inside) >= number and max(inside) - min(inside) >= least


def _before(model: str, cas: tuple[str, str]) -> tuple[Any, str] | None:
    """What the engine used without this table, and whether that was measured."""
    if model in SAFT:
        found = saft._without_measurements(model, *cas)
        return found[:2] if found else None
    if model in ("PR", "SRK"):
        found = cubic_kij._without_measurements(model, *cas)
        return (found.value, found.source) if found else None
    table = f"ChemSep {model}"
    if IPDB.has_ip_specific(table, list(cas), "bij"):
        b = IPDB.get_ip_asymmetric_matrix(table, list(cas), "bij")
        alpha = IPDB.get_ip_specific(table, list(cas), "alphaij") if model == "NRTL" else 0.0
        a = IPDB.get_ip_asymmetric_matrix(table, list(cas), "aij") if model == "Wilson" else None
        return (float(b[0][1]), float(b[1][0]), alpha, a and (a[0][1], a[1][0])), "database"
    size = tuple(zip(*rq)) if model == "UNIQUAC" and None not in (rq := [_uniquac_size(c) for c in cas]) else None
    guess = models.estimate(model, *cas, size, _liquid_volumes(*cas) if model == "Wilson" else None)
    return ((*guess.b, guess.alpha, None), "estimated") if guess else None


def pair(job: tuple[tuple[str, str], list[thermoml.Point], bool, bool]) -> tuple[Any, ...]:
    cas, points, has_split, check = job
    out: dict[str, Any] = {}
    tests = []
    points = _good_articles(cas, points)
    inside = [p for p in points if 0 < p.x < 1]
    lowest = min(Tc(c) or 0 for c in cas)
    low = [p for p in inside if p.P <= MAX_P and p.T <= MAX_TR * lowest]
    for name in MODELS:
        cubic = name in ("PR", "SRK", *SAFT)
        chosen = inside if cubic else low
        model: Any = (Association if name in SAFT else Cubic if cubic else Activity)(name, cas)
        if not model.usable or (name == "Wilson" and has_split):
            continue
        if len(chosen) < 4 if cubic else not _spread(chosen, 0.4, 5):
            continue
        if name in SAFT:
            if (known := _before(name, cas)) and known[1] == "database":
                continue  # fitted by the authors of the equation, or taken from the fit for SRK
            chosen = chosen[:: max(1, len(chosen) // 16)]

        def run(train: list[thermoml.Point]) -> Any:
            data = _arrays(train)
            if cubic:
                return model.fit(data)
            return model.fit(data, [_saturation(c, data[0]) for c in cas], has_split)

        def errors(values: Any, test: list[thermoml.Point]) -> tuple[float, float]:
            data = _arrays(test)
            if cubic:
                return _mean(*(np.ravel(d) for d in model.deviations(values, data)))
            if len(values) > 3 and values[3]:
                own, model.a = model.a, values[3]
                try:
                    return _mean(*model.deviations(values, data, [_saturation(c, data[0]) for c in cas]))
                finally:
                    model.a = own
            return _mean(*model.deviations(values, data, [_saturation(c, data[0]) for c in cas]))

        values = run(chosen)
        before = _before(name, cas)
        if values is None:
            out[name] = ("none",)
            continue
        dP, dy = errors(values, chosen)
        old = errors(before[0], chosen) if before else None
        worst = LIMITS["cubic" if cubic else "activity"]
        state = "ok" if dP <= worst[0] and dy <= worst[1] else "poor"
        out[name] = (state, values, len(chosen), min(p.T for p in chosen), max(p.T for p in chosen), dP, dy,
                     old, before and before[1], sorted({p.doi for p in chosen}))
        articles = sorted({p.doi for p in chosen})
        if check and state == "ok" and len(articles) > 1:
            for doi in articles:
                train, test = [p for p in chosen if p.doi != doi], [p for p in chosen if p.doi == doi]
                if (len(train) >= 4 if cubic else _spread(train, 0.4, 5)) and (fitted := run(train)) is not None:
                    tests.append((name, doi, len(test), errors(fitted, test), errors(before[0], test) if before else None, before and before[1]))
    return cas, out, tests


def main() -> None:
    folder, check = sys.argv[1], "--check" in sys.argv
    sets = thermoml.datasets(folder)
    points = thermoml.vle(sets, thermoml.index())
    split = {tuple(sorted(s["cas"])) for s in sets if len(s["cas"]) == 2 and None not in s["cas"]
             and any((p or "").startswith("Liquid mixture") for p in s["phases"])}
    jobs = [(cas, rows, cas in split, check) for cas, rows in sorted(points.items())]
    with Pool() as pool:
        results = pool.map(pair, jobs, chunksize=8)
    count = Counter((name, r[0]) for _, out, _ in results for name, r in out.items())
    print(sorted(count.items()))
    write(results)
    if check:
        report([t for _, _, tests in results for t in tests])


def write(results: list[Any]) -> None:
    dois: dict[str, int] = {}
    lines = []
    for cas, out, _ in results:
        for name, (state, *r) in sorted(out.items()):
            if state != "ok":
                continue
            values, n, low, high, dP, dy, old, source, articles = r
            if source == "database" and not (old[0] > REPLACE[0] and old[0] > REPLACE[1] * dP):
                continue  # ChemSep's entry describes the measurements
            if name in ("PR", "SRK", *SAFT):
                numbers = f"{values:g}"
            else:
                third = {"NRTL": values[2], "UNIQUAC": 0.0, "Wilson": Activity("Wilson", cas).a}[name]
                numbers = f"{values[0]:.1f} {values[1]:.1f} {round(third[0], 4) if name == 'Wilson' else third:g}"
            numbers += f" {n} {low:.0f} {high:.0f} {100 * dP:.1f} {100 * dy:.1f}"
            lines.append(f"{cas[0]} {cas[1]} {name}|{numbers}|{' '.join(str(dois.setdefault(d, len(dois))) for d in articles)}")
    text = HEADER + '\nROWS = """\\\n' + "\n".join(lines) + '\n"""\n\nARTICLES = """\\\n' + "\n".join(dois) + '\n"""\n'
    OUT.write_text(text, encoding="utf-8")
    print(len(lines), "rows,", len(dois), "articles,", len(text), "bytes")


def report(tests: list[Any]) -> None:
    """Median and 90th percentile of the mean pressure error of articles that took no part in the fit."""
    for key in sorted({(t[0], str(t[5])) for t in tests}):
        rows = [t for t in tests if (t[0], str(t[5])) == key]
        new = [t[3][0] for t in rows]
        old = [t[4][0] for t in rows if t[4]]
        print(*key, len(rows), "fit", np.percentile(new, [50, 90]).round(4), "before", np.percentile(old, [50, 90]).round(4) if old else "-")


if __name__ == "__main__":
    main()
