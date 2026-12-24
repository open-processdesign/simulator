"""Measured properties of pure liquids from the NIST ThermoML archive (T371-T376).

    python engine/scripts/build_property_fits.py DIR [--check]

DIR is the unpacked archive (see `thermoml.py`). Writes `engine/opd_engine/data/property_fits.py`:

- `RATIOS`: for a property whose method is an estimate, or a correlation that several articles
  contradict, ln(measured / method) as a polynomial in T. The method keeps its shape outside the
  measured temperatures, where the ratio stays at its last value;
- `VAPOR_PRESSURES`: a DIPPR 101 equation through the measured vapour pressures, the normal boiling
  point and the critical point.

`--check` leaves out one article at a time and prints how well the others predict it.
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

warnings.filterwarnings("ignore")
OUT = Path(__file__).resolve().parents[1] / "opd_engine" / "data" / "property_fits.py"
ATM = 101325.0
# ThermoML property: (attribute of the correlations package, factor to its SI unit)
VAPOR = thermoml.VAPOR_PRESSURE
READ = {
    VAPOR: ("VaporPressures", 1e3), thermoml.BOILING: ("VaporPressures", 1.0),
    "Molar heat capacity at constant pressure, J/K/mol": ("HeatCapacityLiquids", 1.0), "Mass density, kg/m3": ("VolumeLiquids", 1.0),
    "Viscosity, Pa*s": ("ViscosityLiquids", 1.0), "Thermal conductivity, W/m/K": ("ThermalConductivityLiquids", 1.0),
    "Surface tension liquid-gas, N/m": ("SurfaceTensions", 1.0),
    "Molar enthalpy of vaporization or sublimation, kJ/mol": ("EnthalpyVaporizations", 1e3),
}
# property: (scatter that a fit may leave, deviation at which a correlation of data counts as wrong,
#            deviation of an estimate that one article alone cannot show)
LIMITS = {
    "VolumeLiquids": (0.004, 0.01, 0.10), "HeatCapacityLiquids": (0.02, 0.04, 0.25), "ViscosityLiquids": (0.05, 0.10, 2.0),
    "ThermalConductivityLiquids": (0.03, 0.05, 0.4), "SurfaceTensions": (0.03, 0.05, 0.4), "EnthalpyVaporizations": (0.03, 0.05, 0.25),
    "VaporPressures": (0.04, 0.08, 0.7),
}
ESTIMATES = {"AMBROSE_WALTON_TB", "AMBROSE_WALTON", "LETSOU_STIEL", "MMSNM0", "ROWLINSON_POLING", "ROWLINSON_BONDI", "DADGOSTAR_SHAW",
             "RIEDEL", "MIQUEU", "GHARAGHEIZI_L", "GHARAGHEIZI", "MORGAN_KOBAYASHI", "YAMADA_GUNN", "HTCOSTALD", "BROCK_BIRD", "LEE_KESLER_PSAT",
             "SATO_RIEDEL", "PRZEDZIECKI_SRIDHAR", "LASTOVKA_SHAW", "SANJARI", "EDALAT", "BOILING_CRITICAL", "TB_TC_LINE", "SASTRI_RAO", "VELASCO"}
Row = tuple[float, float, str]


#: 2-methylheptane, heat capacity 5 % below that of Osborne and Ginnings (NBS, 1947)
FAULTY = {("HeatCapacityLiquids", "10.1016/j.jct.2011.08.012")}


def collect(folder: str) -> dict[str, dict[str, list[Row]]]:
    """CAS number → property → (T, value in SI units, article), liquids up to 1.1 MPa."""
    out: dict[str, dict[str, list[Row]]] = defaultdict(lambda: defaultdict(list))
    for s in thermoml.datasets(folder):
        if None in s["cas"] or len(s["cas"]) > 2:
            continue
        for n, v, _, at in s["rows"]:
            name, phase, _, presentation = s["properties"][n]
            if name not in READ or presentation != "Direct value, X" or phase != "Liquid":
                continue
            attribute, factor = READ[name]
            T, P, cas = None, 0.0, s["cas"][0] if len(s["cas"]) == 1 else None
            for (kind, _, member), w in [((k, p, m), w) for k, p, m, w in s["fixed"]] + [(s["variables"][k], w) for k, w in at.items()]:
                if kind == thermoml.T:
                    T = w
                elif kind == thermoml.P:
                    P = w
                elif kind == thermoml.X and member in (0, 1) and w in (0, 1) and name not in (VAPOR, thermoml.BOILING):
                    cas = s["cas"][member if w == 1 else 1 - member]  # the ends of a binary series are the pure liquids
                else:
                    P = math.inf
            if name == thermoml.BOILING:
                T, v, P = v, P * 1e3, 0.0
            if cas and T is not None and v > 0 and P <= 1100:
                if (attribute, s["doi"]) not in FAULTY:
                    out[cas][attribute].append((T, v * factor, s["doi"]))
    return out


def robust(columns: np.ndarray, y: np.ndarray, weights: np.ndarray, scale: float) -> np.ndarray:
    a = np.zeros(columns.shape[1])
    w = weights
    for _ in range(40):
        a = np.linalg.lstsq(columns * w[:, None], y * w, rcond=None)[0]
        w = weights / (1 + ((columns @ a - y) / scale) ** 2) ** 0.5
    return a


def per_article(rows: list[Any]) -> np.ndarray:
    """Every article counts as at most four points."""
    count: dict[str, int] = defaultdict(int)
    for r in rows:
        count[r[2]] += 1
    return np.array([min(1.0, 4 / count[r[2]]) ** 0.5 for r in rows])


def ratio(rows: list[Row], scale: float) -> tuple[float, ...]:
    """T_min, T_max and the coefficients of ln(measured / method) = a + b x + c x², x = (T - T_min) / 100."""
    T, y = np.array([r[0] for r in rows]), np.array([r[1] for r in rows])
    low, high, points = T.min(), T.max(), len(set(np.round(T)))
    degree = 2 if high - low > 25 and points >= 6 else 1 if high - low > 15 and points >= 3 else 0
    x = (T - low) / 100
    return (float(low), float(high), *robust(np.vander(x, degree + 1, increasing=True), y, per_article(rows), scale))


def at(fit: tuple[float, ...], T: float) -> float:
    x = (min(max(T, fit[0]), fit[1]) - fit[0]) / 100
    return sum(a * x**k for k, a in enumerate(fit[2:]))


def pressure(rows: list[Row], Tb: float | None, Tc: float, Pc: float, scale: float) -> tuple[float, ...] | None:
    """(T_min, T_max, A, B, C, D) of ln P = A + B/T + C ln T + D T⁶."""
    near = any(abs(math.log(P / ATM)) < 0.5 for _, P, _ in rows)
    extra = [(Tc, Pc, 2.0)] + ([] if near or not Tb else [(Tb, ATM, 3.0)])
    T = np.array([*(r[0] for r in rows), *(e[0] for e in extra)])
    y = np.log([*(r[1] for r in rows), *(e[1] for e in extra)])
    w = np.array([*per_article(rows), *(e[2] for e in extra)])
    low = min(r[0] for r in rows)
    # Few or narrow data cannot carry four coefficients: keep C at the value of a constant drop in heat capacity.
    span = math.log(max(r[1] for r in rows) / min(r[1] for r in rows))
    wide = span > 2.5 and len(rows) >= 8 and max(r[1] for r in rows) > 2e4
    basis = [np.ones_like(T), Tc / T, np.log(T / Tc), (T / Tc) ** 6]
    if wide:
        a = robust(np.column_stack(basis), y, w, scale)
    else:
        drop = -8.0
        b = robust(np.column_stack([basis[0], basis[1], basis[3]]), y - drop * basis[2], w, scale)
        a = np.array([b[0], b[1], drop, b[2]])
    line = np.linspace(low, Tc, 80)
    values = a[0] + a[1] * Tc / line + a[2] * np.log(line / Tc) + a[3] * (line / Tc) ** 6
    # The pressure must rise, and its slope against 1/T (the heat of vaporisation over ΔZ) must stay sane.
    slope = -np.diff(values) / np.diff(1 / line)
    if np.any(slope <= 0) or slope.max() / slope.min() > 3.5 or abs(values[-1] - math.log(Pc)) > 0.15:
        return None
    return (low, Tc, a[0] - a[2] * math.log(Tc), a[1] * Tc, a[2], a[3] / Tc**6)


def ln_pressure(fit: tuple[float, ...], T: float) -> float:
    return fit[2] + fit[3] / T + fit[4] * math.log(T) + fit[5] * T**6


def wrong(rows: list[Row], method: str, name: str) -> bool:
    """Whether the measurements, ln(measured / method), speak against the method."""
    scatter, wrong_data, surprising = LIMITS[name]
    articles: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        articles[r[2]].append(r[1])
    centre = {doi: float(np.median(v)) for doi, v in articles.items()}
    size = float(np.median([abs(r[1]) for r in rows]))
    if any(method.startswith(e) for e in ESTIMATES) and not method.endswith("FIT"):
        return size > scatter / 4 and (size < surprising or len(articles) > 1)
    above, below = (sum(sign * c > wrong_data for c in centre.values()) for sign in (1, -1))
    return max(above, below) >= max(2, 0.7 * len(centre))


def component(job: tuple[str, dict[str, list[Row]]]) -> list[tuple[Any, ...]]:
    from opd_engine.adapters import correlations
    from opd_engine.models import Component

    cas, data = job
    try:
        constants, props = correlations.property_data([Component(id="a", name="a", cas=cas)], measured=False)
    except Exception:  # noqa: BLE001  a component that thermo cannot build has no method to correct
        return []
    MW, Tb, Tc, Pc = constants.MWs[0], constants.Tbs[0], constants.Tcs[0], constants.Pcs[0]
    out = []
    for name, measured in data.items():
        target = getattr(props, name)[0]
        scatter = LIMITS[name][0]
        rows, raw = [], []
        for T, v, doi in measured:
            if not Tc or T > 0.97 * Tc or target.method is None or (name == "VaporPressures" and v < 300):
                continue
            v = MW / 1000 / v if name == "VolumeLiquids" else v
            try:
                old = target.T_dependent_property(T)
            except Exception:  # noqa: BLE001
                continue
            if old and old > 0:
                rows.append((T, math.log(v / old), doi))
                raw.append((T, v, doi))
        if len(rows) < 2 or not wrong(rows, target.method, name):
            continue

        def fit(keep: list[int]) -> Any:
            if name == "VaporPressures":
                return pressure([raw[k] for k in keep], Tb, Tc, Pc, scatter)
            return ratio([rows[k] for k in keep], scatter)

        def error(f: Any, k: int) -> float:
            if name == "VaporPressures":
                return abs(ln_pressure(f, rows[k][0]) - math.log(raw[k][1]))
            return abs(at(f, rows[k][0]) - rows[k][1])

        every = list(range(len(rows)))
        f = fit(every)
        before = float(np.median([abs(r[1]) for r in rows]))
        if f is None:
            out.append((cas, name, target.method, None, before, None, [], len(rows)))
            continue
        after = float(np.median([error(f, k) for k in every]))
        articles = sorted({r[2] for r in rows})
        left = []
        for doi in articles if len(articles) > 1 else []:
            g = fit([k for k in every if rows[k][2] != doi]) if sum(r[2] != doi for r in rows) >= 2 else None
            if g is not None:
                out_of = [k for k in every if rows[k][2] == doi]
                left.append((float(np.median([error(g, k) for k in out_of])), float(np.median([abs(rows[k][1]) for k in out_of]))))
        good = after <= scatter and after < 0.7 * before or after <= 2.5 * scatter and after < 0.2 * before
        out.append((cas, name, target.method, f if good else None, before, after, left, len(rows), articles))
    return out


def write(results: list[tuple[Any, ...]], names: dict[str, str]) -> None:
    dois = sorted({d for r in results if r[3] for d in r[8]})
    number = {d: k for k, d in enumerate(dois)}
    lines = ['"""Measured properties of pure liquids, generated by `engine/scripts/build_property_fits.py`; do not edit.',
             "", "Data: NIST ThermoML archive, https://doi.org/10.18434/mds2-2422.", '"""', "", "# Articles, as DOI.", "ARTICLES: tuple[str, ...] = ("]
    lines += [f'    "{d}",' for d in dois]
    lines += [")", "", "# ln(measured / method) = a + b x + c x², x = (T - T_min) / 100, T kept between T_min and T_max.",
              "# property: CAS number: ((T_min, T_max, a, b, c), articles)", "RATIOS: dict[str, dict[str, tuple[tuple[float, ...], tuple[int, ...]]]] = {"]
    end = lambda r: f'({", ".join(str(number[d]) for d in r[8])},)),  # {names[r[0]]}, was {r[2]}: {100 * r[4]:.3g} % → {100 * r[5]:.2g} %'  # noqa: E731
    for name in sorted({r[1] for r in results if r[3]} - {"VaporPressures"}):
        lines.append(f'    "{name}": {{')
        for r in sorted(r for r in results if r[1] == name and r[3]):
            f = (round(r[3][0], 2), round(r[3][1], 2), *(round(float(a), 5) for a in r[3][2:]))
            lines.append(f'        "{r[0]}": ({f}, {end(r)}')
        lines.append("    },")
    lines += ["}", "", "# ln(P/Pa) = A + B/T + C ln T + D T^6: CAS number: ((T_min, T_max, A, B, C, D), articles)",
              "VAPOR_PRESSURES: dict[str, tuple[tuple[float, ...], tuple[int, ...]]] = {"]
    for r in sorted(r for r in results if r[1] == "VaporPressures" and r[3]):
        f = (round(r[3][0], 2), round(r[3][1], 2), *(float(f"{a:.9g}") for a in r[3][2:]))
        lines.append(f'    "{r[0]}": ({f}, {end(r)}')
    OUT.write_text("\n".join([*lines, "}"]) + "\n", encoding="utf-8")


def report(results: list[tuple[Any, ...]]) -> None:
    for name in LIMITS:
        mine = [r for r in results if r[1] == name]
        kept = [r for r in mine if r[3]]
        if not kept:
            continue
        left = [e for r in kept for e in r[6]]
        print(f"{name}: {len(kept)} fitted, {len(mine) - len(kept)} refused; median deviation {np.median([r[4] for r in kept]):.4f} → "
              f"{np.median([r[5] for r in kept]):.4f}; articles left out ({len(left)}): " +
              (f"{np.median([e[1] for e in left]):.4f} → {np.median([e[0] for e in left]):.4f}, 90 % below "
               f"{np.percentile([e[1] for e in left], 90):.3f} → {np.percentile([e[0] for e in left], 90):.3f}" if left else "none"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    known = thermoml.index()
    jobs = [(cas, dict(d)) for cas, d in collect(options.folder).items() if cas in known]
    with Pool() as pool:
        results = [r for rows in pool.imap(component, jobs, chunksize=4) for r in rows]
    if not options.check:
        write(results, known)
    report(results)
    print("refused:", ", ".join(f"{known[r[0]]} {r[1]} {r[4]:.2f} → {r[5]}" for r in results if not r[3]))


if __name__ == "__main__":
    main()
