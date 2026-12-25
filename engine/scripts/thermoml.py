"""Reader of the NIST ThermoML archive, for the build scripts of measured data (T360–T378).

The archive (Riccardi et al., J. Comput. Chem. 43 (2022) 879; doi 10.18434/mds2-2422, NIST open
licence: use, change and redistribute with acknowledgement) holds the measurements of five journals
from 2003 to 2019. Download and unpack its JSON files:

    curl -L -O https://data.nist.gov/od/ds/mds2-2422/ThermoML.v2020-09-30.tgz
    tar xzf ThermoML.v2020-09-30.tgz -C DIR --wildcards '*.json'

`datasets(DIR)` gives every data set with one to three components; a pickle in DIR keeps the result
for the next script. `vle(sets, cas)` joins the measurements of one article to points (T, P, x, y).
"""

from __future__ import annotations

import glob
import json
import pickle
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path
from typing import Any, NamedTuple

T, P, X = "Temperature, K", "Pressure, kPa", "Mole fraction"
VAPOR_PRESSURE, BOILING = "Vapor or sublimation pressure, kPa", "Boiling temperature at pressure P, K"
# Articles whose records are wrong: this one calls its chloroform chloromethane (compare the abstract).
FAULTY = {"10.1021/je800200j"}
# Boiling points and pressures that activity coefficients at infinite dilution of other laboratories contradict by a
# factor of 3 to 20 (`check_activity.py`, D790), or that contradict themselves. The two articles on N-methylformamide print the same table.
CONTRADICTED = {
    ("106-42-3", "123-39-7"): {"10.1016/j.fluid.2009.12.002", "10.1021/je100517z"},  # p-xylene, N-methylformamide
    ("108-38-3", "123-39-7"): {"10.1016/j.fluid.2009.12.002", "10.1021/je100517z"},  # m-xylene, N-methylformamide
    ("123-39-7", "95-47-6"): {"10.1016/j.fluid.2009.12.002", "10.1021/je100517z"},  # N-methylformamide, o-xylene
    ("67-68-5", "78-93-3"): {"10.1016/j.jct.2007.04.004"},  # dimethyl sulfoxide, 2-butanone
    ("67-63-0", "872-50-4"): {"10.1016/j.jct.2008.09.021"},  # isopropanol, N-methylpyrrolidone
    # Cyclohexane, benzene: boils 1.6 K above pure benzene at x = 0.032, though the azeotrope of the same article boils below both (D811).
    ("110-82-7", "71-43-2"): {"10.1016/j.jct.2005.12.003"},
}
COMPONENTS = Path(__file__).resolve().parents[2] / "web" / "src" / "data" / "components.json"


class Point(NamedTuple):
    T: float  # K
    P: float  # Pa
    x: float  # liquid mole fraction of the first component
    y: float | None
    doi: str


def _list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else [] if value is None else [value]


def _text(entry: dict[str, Any] | None) -> str | None:
    return next((v for k, v in (entry or {}).items() if k != "tml_elements" and isinstance(v, str)), None)


def _component(entry: dict[str, Any]) -> int | None:
    return (entry.get("RegNum") or {}).get("nOrgNum")


def _article(path: str) -> list[dict[str, Any]]:
    record = json.loads(Path(path).read_text(encoding="utf-8"))
    keys = {_component(c): c.get("sStandardInChIKey") for c in _list(record.get("Compound"))}
    doi = record["Citation"].get("sDOI")
    out = []
    for item in _list(record.get("PureOrMixtureData")):
        members = [_component(c) for c in _list(item.get("Component"))]
        if len(members) > 3:
            continue
        place = {n: k for k, n in enumerate(members)}
        fixed = [(_text(c["ConstraintID"]["ConstraintType"]), _text(c.get("ConstraintPhaseID")),
                  place.get(_component(c["ConstraintID"])), c["nConstraintValue"]) for c in _list(item.get("Constraint"))]
        variables = {v["nVarNumber"]: (_text(v["VariableID"]["VariableType"]), _text(v.get("VarPhaseID")),
                                       place.get(_component(v["VariableID"]))) for v in _list(item.get("Variable"))}
        properties = {}
        for p in _list(item.get("Property")):
            method = p["Property-MethodID"]
            group = next(v for k, v in method["PropertyGroup"].items() if k != "tml_elements")
            phases = _list(p.get("PropPhaseID"))
            properties[p["nPropNumber"]] = (group["ePropName"], _text(phases[0]) if phases else None,
                                            place.get(_component(method)), p.get("ePresentation"))
        rows = []
        for n in _list(item.get("NumValues")):
            at = {v["nVarNumber"]: v["nVarValue"] for v in _list(n.get("VariableValue"))}
            for p in _list(n.get("PropertyValue")):
                errors = [u.get("nCombExpandUncertValue") for u in _list(p.get("CombinedUncertainty"))]
                if p.get("nPropValue") is not None:
                    rows.append((p["nPropNumber"], p["nPropValue"], next((e for e in errors if e), None), at))
        out.append({"doi": doi, "keys": [keys[m] for m in members], "phases": [_text(x) for x in _list(item.get("PhaseID"))],
                    "fixed": fixed, "variables": variables, "properties": properties, "rows": rows})
    return out


def datasets(folder: str | Path) -> list[dict[str, Any]]:
    """Data sets with `cas` (None for a substance `chemicals` does not know)."""
    from chemicals import search_chemical

    cache = Path(folder) / "datasets.pickle"
    if cache.exists():
        return [s for s in pickle.loads(cache.read_bytes()) if s["doi"] not in FAULTY]
    files = sorted(glob.glob(f"{folder}/**/*.json", recursive=True))
    with Pool() as pool:
        sets = [s for article in pool.map(_article, files, chunksize=50) for s in article]
    cas = {}
    for key in {k for s in sets for k in s["keys"] if k}:
        try:
            cas[key] = search_chemical(f"InChIKey={key}").CASs
        except ValueError:
            pass
    for s in sets:
        s["cas"] = [cas.get(k) for k in s["keys"]]
    cache.write_bytes(pickle.dumps(sets))
    return [s for s in sets if s["doi"] not in FAULTY]


def index() -> dict[str, str]:
    """CAS → name of the components of the app."""
    return {c["cas"]: c["name"] for c in json.loads(COMPONENTS.read_text(encoding="utf-8"))["components"]}


def _state(entries: list[tuple[str | None, str | None, int | None, float]]) -> dict[str, float] | None:
    """T, P (Pa) and the mole fractions x and y of the first component; None with any other variable."""
    out: dict[str, float] = {}
    for name, phase, member, value in entries:
        if name == T or name == BOILING:
            out["T"] = value
        elif name in (P, VAPOR_PRESSURE):
            out["P"] = 1000 * value
        elif name == X and member is not None:
            out["y" if phase == "Gas" else "x"] = value if member == 0 else 1 - value
        else:
            return None
    return out


def vle(sets: list[dict[str, Any]], known: Any) -> dict[tuple[str, str], list[Point]]:
    """Points of binary vapour–liquid equilibrium, by pair of CAS numbers in alphabetical order.

    An article lists its pressures (or temperatures) and its vapour compositions as separate data
    sets; they are joined at equal x and equal T or P."""
    found: dict[tuple[str, str], list[Point]] = defaultdict(list)
    states: dict[tuple[str, str, str], list[dict[str, float]]] = defaultdict(list)
    for s in sets:
        if len(s["cas"]) != 2 or not all(c in known for c in s["cas"]) or s["cas"][0] == s["cas"][1]:
            continue
        if set(s["phases"]) != {"Gas", "Liquid"}:
            continue
        i, j = sorted(s["cas"])
        if s["doi"] in CONTRADICTED.get((i, j), ()):
            continue
        for number, value, _, at in s["rows"]:
            name, phase, member, how = s["properties"][number]
            if how != "Direct value, X" or name not in (X, VAPOR_PRESSURE, BOILING):
                continue
            state = _state([*s["fixed"], *((*s["variables"][n], v) for n, v in at.items()), (name, phase, member, value)])
            if state is None:
                continue
            if s["cas"][0] != i:
                state = {k: 1 - v if k in "xy" else v for k, v in state.items()}
            states[(i, j, s["doi"])].append(state)
    for (i, j, doi), rows in states.items():
        merged: dict[tuple[float, ...], dict[str, float]] = {}
        for first in ("P", "T"):  # join on (x, T), then on (x, P)
            other = "T" if first == "P" else "P"
            for row in rows:
                if "x" in row and other in row:
                    entry = merged.setdefault((round(row["x"], 5), row[other], 0.0 if first == "P" else 1.0), {})
                    for k, v in row.items():
                        entry.setdefault(k, v)
        seen = set()
        for row in merged.values():
            if {"T", "P", "x"} <= set(row) and row["P"] > 0:
                seen.add((row["T"], row["P"], row["x"], row.get("y")))
        with_y = {(a, b, c) for a, b, c, y in seen if y is not None}
        found[(i, j)] += [Point(a, b, c, y, doi) for a, b, c, y in sorted(seen, key=str) if y is not None or (a, b, c) not in with_y]
    return dict(found)
