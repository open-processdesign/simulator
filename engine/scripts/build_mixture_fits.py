"""Binary terms of liquid viscosity, thermal conductivity and surface tension from NIST ThermoML (T374-T376).

    python engine/scripts/build_mixture_fits.py DIR [--check]

DIR is the unpacked archive (see `thermoml.py`). Writes `engine/opd_engine/data/mixture_fits.py`: the
terms of `adapters/mixture_rules.py` for the pairs whose mixing rule misses the measurements, in mole
or in mass fractions, whichever fits better. Run it
after `build_property_fits.py`, which sets the pure components. The report also gives the density,
where ideal mixing needs no term. `--check` writes nothing.
"""

from __future__ import annotations

import argparse
import math
import sys
import warnings
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import thermoml  # noqa: E402
from build_property_fits import per_article, robust  # noqa: E402

warnings.filterwarnings("ignore")
OUT = Path(__file__).resolve().parents[1] / "opd_engine" / "data" / "mixture_fits.py"
# ThermoML property: (mixture object, deviation of the rule from which a pair gets terms, scatter that terms may leave)
READ = {
    "Viscosity, Pa*s": ("ViscosityLiquid", 0.02, 0.05), "Thermal conductivity, W/m/K": ("ThermalConductivityLiquid", 0.02, 0.03),
    "Surface tension liquid-gas, N/m": ("SurfaceTension", 0.01, 0.03), "Mass density, kg/m3": ("VolumeLiquid", 9.0, 0.0),
}
LIMITS = {name: (start, scatter) for name, start, scatter in READ.values()}
Pair = tuple[str, str]
Row = tuple[float, float, str, float]  # T, fraction of the first, article, ln(measured / rule)


def collect(folder: str) -> dict[Pair, dict[str, list[tuple[float, float, float, str]]]]:
    """Pair in alphabetical order → property → (T, mole fraction of the first, value, article), up to 1.1 MPa."""
    out: dict[Pair, dict[str, list[tuple[float, float, float, str]]]] = defaultdict(lambda: defaultdict(list))
    for s in thermoml.datasets(folder):
        if len(s["cas"]) != 2 or None in s["cas"] or s["cas"][0] == s["cas"][1]:
            continue
        ordered = s["cas"][0] < s["cas"][1]
        for n, value, _, at in s["rows"]:
            name, phase, _, presentation = s["properties"][n]
            if name not in READ or phase != "Liquid" or presentation != "Direct value, X" or value <= 0:
                continue
            T = x = None
            P = 0.0
            for (kind, _, member), v in [((k, p, m), v) for k, p, m, v in s["fixed"]] + [(s["variables"][k], v) for k, v in at.items()]:
                if kind == thermoml.T:
                    T = v
                elif kind == thermoml.P:
                    P = v
                elif kind == thermoml.X and member in (0, 1):
                    x = v if (member == 0) == ordered else 1 - v
                else:
                    P = math.inf
            if T is not None and x is not None and 0.002 < x < 0.998 and P <= 1100:
                out[tuple(sorted(s["cas"]))][READ[name][0]].append((T, x, value, s["doi"]))
    return out


def columns(rows: list[Row]) -> np.ndarray:
    T, w = np.array([r[0] for r in rows]), np.array([r[1] for r in rows])
    d = 2 * w - 1
    return np.column_stack([np.ones_like(T), d, d * d, (T - 298.15) / 100]) * (w * (1 - w))[:, None]


def terms(rows: list[Row], scale: float) -> np.ndarray | None:
    """(a, b, c, t); terms that the measurements cannot carry stay zero."""
    w, T = [r[1] for r in rows], [r[0] for r in rows]
    use = [0]
    if min(w) < 0.3 and max(w) > 0.7:
        points = len({round(x, 2) for x in w})
        use += [1] * (points >= 4) + [2] * (points >= 7)
    elif max(x * (1 - x) for x in w) < 0.15:
        return None
    if max(T) - min(T) >= 9:
        use.append(3)
    if len(rows) < len(use) + 1:
        return None
    out = np.zeros(4)
    A, y = columns(rows)[:, use], np.array([r[3] for r in rows])
    out[use] = robust(A, y, per_article(rows), scale)
    return out


def pair(job: tuple[Pair, dict[str, list[tuple[float, float, float, str]]]]) -> list[tuple[Any, ...]]:
    from opd_engine.adapters import correlations, mixture_rules
    from opd_engine.models import Component

    (i, j), data = job
    try:
        constants, props = correlations.property_data([Component(id="a", name="a", cas=i), Component(id="b", name="b", cas=j)])
    except Exception:  # noqa: BLE001  a component that thermo cannot build
        return []
    M, out = constants.MWs, []
    for name, measured in data.items():
        by_mass: list[Row] = []
        by_mole: list[Row] = []
        chosen: list[float] = []  # deviation of the method that thermo chooses, where that is not the rule
        for T, x, value, doi in measured:
            if T > 0.95 * min(constants.Tcs):
                continue
            z = [x, 1 - x]
            mass = x * M[0] + (1 - x) * M[1]
            w = [x * M[0] / mass, (1 - x) * M[1] / mass]
            try:
                if name == "VolumeLiquid":
                    old = mass / 1000 / sum(a * v.T_dependent_property(T) for a, v in zip(z, props.VolumeLiquids))
                else:
                    mixture = getattr(props, name + "Mixture")
                    original = getattr(mixture, "original", mixture)
                    if name == "ViscosityLiquid" and original.method.upper().startswith("LALIBERTE"):
                        chosen.append(abs(math.log(value / original.mixture_property(T, 101325.0, z, w))))
                    old = mixture_rules.rule(name, original, mixture_rules.correlations_of(props, name),
                                             T, 101325.0, z, w)
            except Exception:  # noqa: BLE001
                continue
            if old and old > 0:
                by_mass.append((T, w[0], doi, math.log(value / old)))
                by_mole.append((T, x, doi, math.log(value / old)))
        if len(by_mass) < 3:
            continue
        start, scatter = LIMITS[name]
        y = np.array([r[3] for r in by_mass])
        before, after, basis, rows, fit = float(np.median(abs(y))), math.inf, 1, by_mass, None
        for k, candidate in enumerate((by_mole, by_mass)) if before > start else ():
            f = terms(candidate, scatter)
            if f is not None and (error := float(np.median(abs(columns(candidate) @ f - y)))) < after:
                after, basis, rows, fit = error, k, candidate, f
        articles = sorted({r[2] for r in rows})
        if fit is None:
            out.append((i, j, name, None, before, before, [], articles, len(rows)))
            continue
        left = []
        for doi in articles if len(articles) > 1 else []:
            rest, own = [r for r in rows if r[2] != doi], [r for r in rows if r[2] == doi]
            f = terms(rest, scatter) if len(rest) >= 3 else None
            if f is not None:
                v = np.array([r[3] for r in own])
                left.append((float(np.median(abs(columns(own) @ f - v))), float(np.median(abs(v)))))
        good = after <= scatter and after < 0.6 * before or after <= 3 * scatter and after < 0.25 * before
        good = good and (not chosen or fit is not None and fit[3] != 0 and after < 0.7 * float(np.median(chosen)))
        out.append((i, j, name, (min(r[0] for r in rows), max(r[0] for r in rows), *fit, basis) if good else None, before, after if good else before,
                    left if good else [], articles, len(rows)))
    return out


def write(results: list[tuple[Any, ...]], names: dict[str, str]) -> None:
    dois = sorted({d for r in results if r[3] for d in r[7]})
    number = {d: k for k, d in enumerate(dois)}
    lines = ['"""Binary terms of liquid mixture properties, generated by `engine/scripts/build_mixture_fits.py`; do not edit.', "",
             "Data: NIST ThermoML archive, https://doi.org/10.18434/mds2-2422.", '"""', "", "# Articles, as DOI.", "ARTICLES: tuple[str, ...] = ("]
    lines += [f'    "{d}",' for d in dois]
    lines += [")", "", "# property: pair of CAS numbers: ((T_min, T_max, a, b, c, t, basis), articles); equation in `adapters/mixture_rules.py`",
              "PAIRS: dict[str, dict[tuple[str, str], tuple[tuple[float, float, float, float, float, float, int], tuple[int, ...]]]] = {"]
    for name in list(LIMITS)[:-1]:
        lines.append(f'    "{name}": {{')
        for r in sorted((r for r in results if r[2] == name and r[3]), key=lambda r: r[:2]):
            f = (round(r[3][0], 2), round(r[3][1], 2), *(round(float(v), 4) for v in r[3][2:6]), r[3][6])
            lines.append(f'        ("{r[0]}", "{r[1]}"): ({f}, ({", ".join(str(number[d]) for d in r[7])},)),'
                         f"  # {names[r[0]]} + {names[r[1]]}: {100 * r[4]:.2g} % → {100 * r[5]:.2g} %")
        lines.append("    },")
    OUT.write_text("\n".join([*lines, "}"]) + "\n", encoding="utf-8")


def report(results: list[tuple[Any, ...]]) -> None:
    show = lambda v: f"{np.median(v):.4f} (90 % below {np.percentile(v, 90):.3f})" if len(v) else "none"  # noqa: E731
    for name in LIMITS:
        mine = [r for r in results if r[2] == name]
        left = [e for r in mine for e in r[6]]
        print(f"{name}: {len(mine)} pairs, {sum(r[8] for r in mine)} points, {sum(r[3] is not None for r in mine)} with terms; "
              f"{show([r[4] for r in mine])} → {show([r[5] for r in mine])}; articles left out {len(left)}: "
              f"{show([e[1] for e in left])} → {show([e[0] for e in left])}")
        print("   worst:", "; ".join(f"{r[0]} {r[1]} {r[5]:.2f}" for r in sorted(mine, key=lambda r: -r[5])[:8]))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    known = thermoml.index()
    jobs = [(p, dict(d)) for p, d in collect(options.folder).items() if p[0] in known and p[1] in known]
    with Pool() as pool:
        results = [r for rows in pool.imap(pair, jobs, chunksize=8) for r in rows]
    if not options.check:
        write(results, known)
    report(results)


if __name__ == "__main__":
    main()
