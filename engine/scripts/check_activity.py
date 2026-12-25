"""Fitted activity models against measured activity coefficients that no fit used (T610–T614).

    python engine/scripts/check_activity.py DIR

DIR is the unpacked ThermoML archive (see `thermoml.py`). The parameters of `data/vle_parameters.py` come from boiling points and
vapour compositions. The archive also holds activity coefficients, nearly all at infinite dilution (gas–liquid chromatography, dilutor),
from other articles. The script prints ln(calculated/measured) by model and names every pair that is

    min over NRTL, Wilson, UNIQUAC of |ln(γ/γ_exp)| − 25 kJ/mol / R · |1/T − 1/T_fit|  >  ln 2,

T_fit being the nearest temperature of the fit: a heat of solution of 25 kJ/mol may explain that much, measurement errors do not. Such a
pair contradicts the boiling points it was fitted to; look at the articles and list the wrong one in `thermoml.CONTRADICTED` (D790).
"""

from __future__ import annotations

import math
import sys
import warnings
from collections import defaultdict
from typing import NamedTuple

import numpy as np

import thermoml
from opd_engine.adapters import vle_data
from opd_engine.adapters.reference import _Thermo
from opd_engine.models import load

warnings.filterwarnings("ignore")
FITTED = {"NRTL": "NRTL", "WILSON": "Wilson", "UNIQUAC": "UNIQUAC"}  # package: name in the table
HEAT = 25000 / 8.314  # K
LIMIT = math.log(2)


class Measured(NamedTuple):
    T: float  # K
    x: float  # mole fraction of the first component
    gamma: float


def measured(sets: list[dict], known: dict[str, str]) -> dict[tuple[str, str, str], list[Measured]]:
    """Activity coefficients of the first component in the second, by article."""
    out: dict[tuple[str, str, str], list[Measured]] = defaultdict(list)
    for s in sets:
        if len(s["cas"]) != 2 or not all(c in known for c in s["cas"]):
            continue
        for number, value, _, at in s["rows"]:
            name, _, member, how = s["properties"][number]
            if name != "Activity coefficient" or how != "Direct value, X" or member is None:
                continue
            state = [*s["fixed"], *((*s["variables"][n], v) for n, v in at.items())]
            T = [v for kind, _, _, v in state if kind == thermoml.T]
            x = [v if m == member else 1 - v for kind, _, m, v in state if kind == thermoml.X and m is not None]
            if len(T) == 1:
                out[s["cas"][member], s["cas"][1 - member], s["doi"]].append(Measured(T[0], x[0] if x else 0.0, value))
    return out


def deviations(package: str, solute: str, solvent: str, points: list[Measured]) -> list[float]:
    """ln(γ/γ_exp) of the solute."""
    document = load({"format": "opd-flowsheet", "version": "0.1", "name": "check", "units": [], "streams": [],
                     "components": [{"id": k, "name": k, "cas": c} for k, c in (("solute", solute), ("solvent", solvent))],
                     "thermo": {"package": package}})
    liquid = _Thermo(document).flasher.liquid
    return [math.log(liquid.to(T=p.T, P=1e5, zs=[max(p.x, 1e-7), 1 - max(p.x, 1e-7)]).gammas()[0] / p.gamma) for p in points]


def excess(points: list[Measured], found: list[list[float]], low: float, high: float) -> float:
    """Largest deviation left when the best model counts and the way from the temperatures of the fit is allowed for."""
    return max(min(abs(d[n]) for d in found) - HEAT * abs(1 / p.T - 1 / min(max(p.T, low), high)) for n, p in enumerate(points))


def main() -> None:
    known, rows, articles = thermoml.index(), vle_data._rows(), vle_data._articles()
    used: dict[tuple[str, str], set[str]] = defaultdict(set)
    for (i, j, _), row in rows.items():
        used[i, j] |= {articles[int(k)] for k in row.split("|")[1].split()}
    wide, articles = vle_data._wide()
    for pair, row in wide.items():
        used[pair] |= {articles[int(k)] for k in row.split("|")[1].split()}
    by_model, suspects = defaultdict(list), []
    for (solute, solvent, doi), points in sorted(measured(thermoml.datasets(sys.argv[1]), known).items()):
        i, j = sorted((solute, solvent))
        if (i, j) not in used or doi in used[i, j]:
            continue
        found = {}
        for package in (*FITTED, "UNIFAC", "UNIFAC_DORTMUND"):
            if package in FITTED and (i, j, FITTED[package]) not in rows:
                continue
            try:
                found[package] = deviations(package, solute, solvent, points)
            except ValueError:  # groups missing
                continue
            by_model[package].append(float(np.median(np.abs(found[package]))))
        fits = [d for package, d in found.items() if package in FITTED]
        if fits:
            low, high = (float(v) for v in next(rows[i, j, m] for m in FITTED.values() if (i, j, m) in rows).split("|")[0].split()[4:6])
            suspects.append((excess(points, fits, low, high), f"{known[solute]} in {known[solvent]}", doi))
    for package, values in by_model.items():
        print(f"{package}: {len(values)} series, |ln(γ/γ_exp)| median {np.median(values):.2f}, 75 % {np.percentile(values, 75):.2f}, 90 % {np.percentile(values, 90):.2f}")
    for value, name, doi in sorted(suspects, reverse=True)[:12]:
        print(f"{'CONTRADICTED' if value > LIMIT else 'accepted':<13}{value:5.2f}  {name}, {doi}")


if __name__ == "__main__":
    main()
