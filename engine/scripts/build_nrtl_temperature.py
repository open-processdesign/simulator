"""NRTL parameters with τ_ij = a_ij + b_ij/T from equilibria and heats of mixing of NIST ThermoML (T366).

    python engine/scripts/build_nrtl_temperature.py DIR [--check]

DIR is the unpacked archive (see `thermoml.py`). Writes `engine/opd_engine/data/nrtl_temperature.py`.
τ = b/T alone fixes how γ depends on temperature, and with it the heat of mixing. A pair gets a_ij
where measurements over 30 K or more, or heats of mixing, show that b/T is not enough.
`--check` leaves out one article at a time.
"""

from __future__ import annotations

import sys
import warnings
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np
from chemicals import Tc
from fluids.constants import R
from scipy.optimize import least_squares

import build_vle_parameters as base
import thermoml
from opd_engine.adapters import vle_data

warnings.filterwarnings("ignore")
OUT = Path(__file__).resolve().parents[1] / "opd_engine" / "data" / "nrtl_temperature.py"
HEAT = "Excess molar enthalpy (molar enthalpy of mixing), kJ/mol"
MAX_HEAT = 0.08  # above it the curve of the heats has a shape NRTL cannot follow, and the fit pays with its equilibria
SCALE_A = 3.0  # keeps a_ij small where the measurements say little about it
STARTS = [(0.0, 0.0, 0.0, 0.0), (300.0, 300.0, 0.0, 0.0), (600.0, -100.0, 0.0, 0.0), (-100.0, 600.0, 0.0, 0.0), (900.0, 600.0, 0.0, 0.0),
          (600.0, 600.0, -1.0, -1.0), (-300.0, -300.0, 1.5, 1.5)]
Heat = tuple[float, float, float, str]  # T, mole fraction of the first, J/mol, article


def heats(sets: list[dict[str, Any]]) -> dict[tuple[str, str], list[Heat]]:
    out: dict[tuple[str, str], list[Heat]] = defaultdict(list)
    for s in sets:
        if len(s["cas"]) != 2 or None in s["cas"] or s["cas"][0] == s["cas"][1]:
            continue
        ordered = s["cas"][0] < s["cas"][1]
        for n, value, _, at in s["rows"]:
            if tuple(s["properties"][n][:2]) != (HEAT, "Liquid"):
                continue
            state = thermoml._state([*s["fixed"], *((*s["variables"][k], v) for k, v in at.items())])
            if state and "T" in state and 0 < state.get("x", 0) < 1 and state.get("P", 0) < 2e6:
                out[tuple(sorted(s["cas"]))].append((state["T"], state["x"] if ordered else 1 - state["x"], 1000 * value, s["doi"]))
    return out


def gammas(v: Any, alpha: float, T: Any, x: Any) -> Any:
    return np.split(base.models._nrtl(v[0], v[1], alpha, T, x, (v[2], v[3])), 2)


def bubble(v: Any, alpha: float, data: Any, saturation: Any) -> tuple[np.ndarray, np.ndarray]:
    T, P, x, y = data
    l1, l2 = gammas(v, alpha, T, x)
    p1, p2 = x * np.exp(l1) * saturation[0], (1 - x) * np.exp(l2) * saturation[1]
    return np.log((p1 + p2) / P), p1 / (p1 + p2) - y


def heat_of_mixing(v: Any, alpha: float, T: Any, x: Any) -> np.ndarray:
    def g(t: Any) -> Any:
        l1, l2 = gammas(v, alpha, t, x)
        return x * l1 + (1 - x) * l2
    return -R * T * T * (g(T + 0.05) - g(T - 0.05)) / 0.1


def scale_of(heat: np.ndarray) -> float:
    """5 % of the largest heat of mixing, and at least 15 J/mol."""
    return max(15.0, 0.05 * float(np.max(np.abs(heat)))) if len(heat) else 1.0


def fit(points: list[Any], hot: list[Heat], cas: tuple[str, str], four: bool, may_split: bool) -> tuple[Any, float] | None:
    data = base._arrays(points)
    saturation = [base._saturation(c, data[0]) for c in cas]
    T, x, H = (np.array([h[k] for h in hot], dtype=float) for k in range(3))
    unit, weight = scale_of(H), min(1.0, (len(points) / max(len(hot), 1)) ** 0.5)
    found = []
    for alpha in (0.3, 0.2, 0.47):
        def residuals(v: Any) -> np.ndarray:
            v = v if four else (*v, 0.0, 0.0)
            p, y = bubble(v, alpha, data, saturation)
            out = [p / base.SCALE_P, y[np.isfinite(y)] / base.SCALE_Y]
            if four:
                out.append(np.array(v[2:]) / SCALE_A)
                if len(H):
                    out.append(weight * (heat_of_mixing(v, alpha, T, x) - H) / unit)
            return np.clip(np.nan_to_num(np.concatenate(out), nan=1e3, posinf=1e3, neginf=-1e3), -1e3, 1e3)
        n = 4 if four else 2
        limits = ([-5000, -5000, -12, -12][:n], [5000, 5000, 12, 12][:n])
        best = min((least_squares(residuals, s[:n], bounds=limits, x_scale=[300.0, 300.0, 1.0, 1.0][:n], loss="soft_l1", max_nfev=80)
                    for s in STARTS[: None if four else 5]), key=lambda f: f.cost)
        v = (*map(float, best.x), *(() if four else (0.0, 0.0)))
        grid = np.linspace(0.005, 0.995, 199)
        l1, l2 = gammas(v, alpha, float(np.min(data[0])) - (20 if four else 0), grid)
        if (may_split or np.min(np.diff(np.log(grid / (1 - grid)) + l1 - l2)) >= 0) and max(abs(v[0]), abs(v[1])) < 4900 and max(abs(v[2]), abs(v[3])) < 11.9:
            found.append((best.cost * (1.0 if alpha == 0.3 else 1.1), v, alpha))
    return min(found)[1:] if found else None


def errors(found: Any, points: list[Any], cas: tuple[str, str]) -> tuple[float, float]:
    data = base._arrays(points)
    return base._mean(*bubble(*found, data, [base._saturation(c, data[0]) for c in cas]))


def heat_error(found: Any, hot: list[Heat]) -> float:
    """Median deviation as a share of the largest measured heat of mixing."""
    T, x, H = (np.array([h[k] for h in hot], dtype=float) for k in range(3))
    return float(np.median(np.abs(heat_of_mixing(*found, T, x) - H)) / max(np.max(np.abs(H)), 50.0))


def pair(job: tuple[tuple[str, str], list[Any], list[Heat], bool]) -> dict[str, Any] | None:
    cas, points, hot, may_split = job
    lowest = min(Tc(c) or 0 for c in cas)
    points = [p for p in base._good_articles(cas, points) if 0 < p.x < 1 and p.P <= base.MAX_P and p.T <= base.MAX_TR * lowest]
    if len(points) < 10 or not base._spread(points, 0.4, 5):
        return None
    hot = [h for h in hot if h[0] <= base.MAX_TR * lowest]
    hot = hot[:: max(1, len(hot) // 60)] if len(hot) >= 5 else []
    span = max(p.T for p in points) - min(p.T for p in points)
    if span < 30 and not hot:
        return None
    before = base._before("NRTL", cas)
    if before and before[1] == "database":  # ChemSep
        old = ((*before[0][:2], 0.0, 0.0), before[0][2])
    elif m := vle_data.activity("NRTL", *cas, wide=False):
        old = ((*m.b, *m.a), m.alpha)
    else:
        old = None
    two, four = fit(points, hot, cas, False, may_split), fit(points, hot, cas, True, may_split)
    if two is None or four is None:
        return None
    out = {"cas": cas, "four": four, "n": len(points), "heats": len(hot), "T": (min(p.T for p in points), max(p.T for p in points)),
           "two": errors(two, points, cas), "new": errors(four, points, cas), "old": errors(old, points, cas) if old else None,
           "heat_two": heat_error(two, hot) if hot else None, "heat": heat_error(four, hot) if hot else None,
           "heat_old": heat_error(old, hot) if hot and old else None, "source": before and before[1],
           "articles": sorted({p.doi for p in points}), "heat_articles": sorted({h[3] for h in hot}), "left": [], "left_heat": []}
    for doi in out["articles"] if len(out["articles"]) > 1 else []:
        train, test = [p for p in points if p.doi != doi], [p for p in points if p.doi == doi]
        if len(train) >= 10 and base._spread(train, 0.4, 5):
            a, b = fit(train, hot, cas, False, may_split), fit(train, hot, cas, True, may_split)
            if a and b:
                out["left"].append((errors(a, test, cas)[0], errors(b, test, cas)[0]))
    for doi in out["heat_articles"] if len(out["heat_articles"]) > 1 else []:
        train, test = [h for h in hot if h[3] != doi], [h for h in hot if h[3] == doi]
        if len(train) >= 5 and test and (b := fit(points, train, cas, True, may_split)):
            out["left_heat"].append((heat_error(two, test), heat_error(b, test)))
    return out


def useful(r: dict[str, Any]) -> bool:
    if r["new"][0] > base.LIMITS["activity"][0] or r["new"][1] > base.LIMITS["activity"][1]:
        return False
    reference = r["old"] or r["two"]
    if r["new"][0] > 1.15 * reference[0] + 0.002:
        return False  # the heat of mixing is not worth a worse equilibrium
    if r["left"] and np.median([b for _, b in r["left"]]) > 1.1 * np.median([a for a, _ in r["left"]]) + 0.002:
        return False
    if r["heat"] is not None:
        old = r["heat_old"] if r["heat_old"] is not None else r["heat_two"]
        return r["heat"] < MAX_HEAT and r["heat"] < 0.6 * old
    return r["new"][0] < 0.7 * reference[0] and reference[0] - r["new"][0] > 0.003


def main() -> None:
    sets = thermoml.datasets(sys.argv[1])
    points, hot = thermoml.vle(sets, thermoml.index()), heats(sets)
    split = {tuple(sorted(s["cas"])) for s in sets if len(s["cas"]) == 2 and None not in s["cas"]
             and any((p or "").startswith("Liquid mixture") for p in s["phases"])}
    with Pool() as pool:
        results = [r for r in pool.imap(pair, [(c, p, hot.get(c, []), c in split) for c, p in sorted(points.items())], chunksize=4) if r]
    kept = [r for r in results if useful(r)]
    show = lambda v: f"{np.median(v):.4f} ({np.percentile(v, 90):.3f})" if len(v) else "-"  # noqa: E731
    print(len(results), "pairs,", len(kept), "kept,", sum(r["heat"] is not None for r in kept), "with heats of mixing;",
          sum(r["source"] == "database" for r in kept), "replace ChemSep")
    print("P: b/T", show([r["two"][0] for r in kept]), "a + b/T", show([r["new"][0] for r in kept]))
    warm = [r for r in kept if r["heat"] is not None]
    print("heat: before", show([r["heat_old"] if r["heat_old"] is not None else r["heat_two"] for r in warm]), "after", show([r["heat"] for r in warm]))
    allhot = [r for r in results if r["heat"] is not None]
    print("heat, all pairs: before", show([r["heat_old"] if r["heat_old"] is not None else r["heat_two"] for r in allhot]), len(allhot))
    left = [e for r in kept for e in r["left"]]
    print("articles left out", len(left), show([e[0] for e in left]), show([e[1] for e in left]))
    left = [e for r in kept for e in r["left_heat"]]
    print("heat articles left out", len(left), show([e[0] for e in left]), show([e[1] for e in left]))
    if "--check" not in sys.argv:
        write(kept)


def write(kept: list[dict[str, Any]]) -> None:
    dois: dict[str, int] = {}
    lines = []
    for r in kept:
        v, alpha = r["four"]
        numbers = f"{v[0]:.1f} {v[1]:.1f} {alpha:g} {v[2]:.4f} {v[3]:.4f} {r['n']} {r['T'][0]:.0f} {r['T'][1]:.0f} {100 * r['new'][0]:.1f} {r['heats']}"
        lines.append(f"{r['cas'][0]} {r['cas'][1]}|{numbers}|{' '.join(str(dois.setdefault(d, len(dois))) for d in dict.fromkeys(r['articles'] + r['heat_articles']))}")
    head = '''"""NRTL parameters τ_ij = a_ij + b_ij/T fitted to measurements of the NIST ThermoML archive (T366).

Written by `engine/scripts/build_nrtl_temperature.py`; do not edit. Measurements: ThermoML archive,
National Institute of Standards and Technology, doi 10.18434/mds2-2422; the parameters are ours.

ROWS: CAS i, CAS j | b_ij, b_ji (K), α, a_ij, a_ji; number of points, lowest and highest temperature (K), mean
deviation of the bubble pressure (%), number of heats of mixing | articles, as lines of ARTICLES.
"""
'''
    text = head + '\nROWS = """\\\n' + "\n".join(lines) + '\n"""\n\nARTICLES = """\\\n' + "\n".join(dois) + '\n"""\n'
    OUT.write_text(text, encoding="utf-8")
    print(len(lines), "rows,", len(dois), "articles,", len(text), "bytes")


if __name__ == "__main__":
    main()
