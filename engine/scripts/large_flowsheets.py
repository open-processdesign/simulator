"""Large flowsheets whose exact answer is known, and the time to solve them (T513, T518, T535, T1024).

`plant(sections)` draws a row of plant sections of ten units each:

    feed -> mixer -> heater -> reactor -> component splitter -> gas:    splitter -> back to the mixer,
                                                                                    back to the section before, vent
                                                             -> liquid: splitter -> next section, product

Every section has its own gas recycle, and neighbours exchange gas and liquid in opposite directions, so
the whole row is one strongly connected loop. At fixed temperatures and with a conversion of the limiting
component every unit is linear in the component flows. `exact(...)` solves these linear balances on their
own, without the engine: the answer against which every recycle method is compared.

`inner` (gas returned to its own mixer) and `back` (gas returned to the section before) make the case
stiff: the slowest error of plain substitution shrinks by a factor close to `inner + back` per pass.

`loops(count)` is a row of hydrodealkylation loops with flashes and compressors, without an exact answer.

    python engine/scripts/large_flowsheets.py [--markdown] [--sections 5 10 20] [--methods wegstein broyden]
"""

from __future__ import annotations

import argparse
import json
import time

import numpy as np
from scipy import sparse

from opd_engine.adapters.recycle import METHODS
from opd_engine.adapters.reference import ReferenceAdapter

COMPONENTS = [("toluene", "Toluene", "108-88-3"), ("hydrogen", "Hydrogen", "1333-74-0"),
              ("benzene", "Benzene", "71-43-2"), ("methane", "Methane", "74-82-8")]
IDS = [c[0] for c in COMPONENTS]
STOICHIOMETRY = {"toluene": -1, "hydrogen": -1, "benzene": 1, "methane": 1}
FEED = {"toluene": 20.0, "hydrogen": 60.0, "benzene": 0.0, "methane": 2.0}  # mol/s to every section
CONVERSION = 0.3
TO_GAS = {"toluene": 0.02, "hydrogen": 0.99, "benzene": 0.05, "methane": 0.95}
P = 2.5e6

# What a section makes of the component flows out of its mixer: a matrix for its gas and one for its liquid.
_REACTED = np.eye(len(IDS))
_REACTED[:, 0] += [CONVERSION * STOICHIOMETRY[c] for c in IDS]  # everything follows toluene, the first one
_TOP = np.diag([TO_GAS[c] for c in IDS])
GAS, LIQUID = _TOP @ _REACTED, (np.eye(len(IDS)) - _TOP) @ _REACTED


def _q(value: float, unit: str) -> dict:
    return {"value": value, "unit": unit}


def plant(sections: int, inner: float = 0.5, back: float = 0.2, onward: float = 0.6, package: str = "IDEAL",
          single_mixer: bool = False) -> dict:
    """The document. `onward` is the share of the liquid that goes to the next section. With `single_mixer` the
    returning gases go to the feed mixer directly: the same plant, but it is cut at twice as many streams."""
    units, streams, layout = [], [], {}
    total = sum(FEED.values())

    def unit(k: int, tag: str, kind: str, x: int, y: int, **more) -> None:
        units.append({"id": f"{tag}-{k}", "type": kind, **more})
        layout[f"{tag}-{k}"] = {"x": 170.0 * x + 1360.0 * (k % 5), "y": 150.0 * y + 620.0 * (k // 5)}

    def stream(name: str, source: str, out: str, target: str, port: str, state: dict | None = None) -> None:
        streams.append({"id": name, "from": {"unit": source, "port": out}, "to": {"unit": target, "port": port},
                        **({"state": state} if state else {})})

    for k in range(sections):
        first, last = k == 0, k == sections - 1
        unit(k, "F", "feed", 0, 1)
        unit(k, "M", "mixer", 1, 1)
        unit(k, "H", "heater", 2, 1, specs={"temperature": _q(880.0, "K")})
        unit(k, "R", "conversion_reactor", 3, 1, specs={"temperature": _q(900.0 + k % 3, "K")},
             options={"reactions": [{"stoichiometry": STOICHIOMETRY, "key": "toluene", "conversion": CONVERSION}]})
        unit(k, "S", "component_splitter", 4, 1, specs={"temperature": _q(310.0, "K")}, options={"recoveries": TO_GAS})
        gas = {"split_out1": _q(inner, "1"), **({} if first else {"split_out2": _q(back, "1")})}
        merged = not last and not single_mixer
        unit(k, "G", "splitter", 5, 0, specs=gas)
        unit(k, "V", "product", 6, 0)
        if merged:
            unit(k, "J", "mixer", 3, 0)
        if not last:
            unit(k, "L", "splitter", 5, 2, specs={"split_out1": _q(onward, "1")})
        unit(k, "P", "product", 6, 2)

        stream(f"feed{k}", f"F-{k}", "out", f"M-{k}", "in1", {
            "temperature": _q(300.0, "K"), "pressure": _q(P, "Pa"), "molar_flow": _q(total, "mol/s"),
            "mole_fractions": {c: v / total for c, v in FEED.items()}})
        stream(f"mixed{k}", f"M-{k}", "out", f"H-{k}", "in")
        stream(f"hot{k}", f"H-{k}", "out", f"R-{k}", "in")
        stream(f"reacted{k}", f"R-{k}", "out", f"S-{k}", "in")
        stream(f"gas{k}", f"S-{k}", "top", f"G-{k}", "in")
        stream(f"own{k}", f"G-{k}", "out1", *((f"J-{k}", "in1") if merged else (f"M-{k}", "in2")))
        stream(f"vent{k}", f"G-{k}", "out2" if first else "out3", f"V-{k}", "in")
        if not first:
            stream(f"before{k}", f"G-{k}", "out2", *((f"M-{k - 1}", "in4") if single_mixer else (f"J-{k - 1}", "in2")))
        if merged:
            stream(f"back{k}", f"J-{k}", "out", f"M-{k}", "in2")
        if last:
            stream(f"liquid{k}", f"S-{k}", "bottom", f"P-{k}", "in")
        else:
            stream(f"liquid{k}", f"S-{k}", "bottom", f"L-{k}", "in")
            stream(f"next{k}", f"L-{k}", "out1", f"M-{k + 1}", "in3")
            stream(f"product{k}", f"L-{k}", "out2", f"P-{k}", "in")
    return {"format": "opd-flowsheet", "version": "0.1", "name": f"Plant of {sections} coupled sections",
            "components": [dict(zip(("id", "name", "cas"), c)) for c in COMPONENTS],
            "thermo": {"package": package}, "units": units, "streams": streams, "layout": layout}


def loops(count: int, returned: float = 0.3, package: str = "PR", booster: bool = True) -> dict:
    """A row of toluene hydrodealkylation loops (the example `hda-recycle-loop`) with real phase equilibrium,
    adiabatic reactors and recycle compressors. The purge of a loop feeds the next one, and the share
    `returned` of the last purge goes back to the first loop, so that all of them depend on each other.
    Without the `booster` on the way back the pressure falls in every pass, and no steady state exists.
    There is no exact answer; what must hold is that every method finds the same one and closes the balances."""
    units, streams, layout = [], [], {}

    def unit(k: int, tag: str, kind: str, x: int, y: int, **more) -> None:
        units.append({"id": f"{tag}-{k}", "type": kind, **more})
        layout[f"{tag}-{k}"] = {"x": 170.0 * x + 1530.0 * (k % 5), "y": 150.0 * y + 620.0 * (k // 5)}

    def stream(name: str, source: str, target: str, state: dict | None = None) -> None:
        (a, out), (b, port) = source.split("."), target.split(".")
        streams.append({"id": name, "from": {"unit": a, "port": out}, "to": {"unit": b, "port": port}, **({"state": state} if state else {})})

    feed = lambda F, z: {"temperature": _q(303.0, "K"), "pressure": _q(P, "Pa"), "molar_flow": _q(F, "mol/s"), "mole_fractions": z}
    reaction = {"reactions": [{"stoichiometry": STOICHIOMETRY, "key": "toluene", "conversion": 0.75}]}
    for k in range(count):
        for tag, kind, x, y, more in (
            ("T", "feed", 0, 1, {}), ("Y", "feed", 0, 2, {}), ("M", "mixer", 1, 1, {}),
            ("H", "heater", 2, 1, {"specs": {"temperature": _q(895.0, "K")}}),
            ("R", "conversion_reactor", 3, 1, {"specs": {"duty": _q(0.0, "W"), "pressure_drop": _q(5e4, "Pa")}, "options": reaction}),
            ("E", "heater", 4, 1, {"specs": {"temperature": _q(310.0, "K")}}),
            ("D", "flash", 5, 1, {"specs": {"pressure_drop": _q(0.0, "Pa"), "duty": _q(0.0, "W")}}),
            ("G", "splitter", 6, 0, {"specs": {"split_out1": _q(0.3, "1")}}),
            ("C", "compressor", 4, 0, {"specs": {"pressure": _q(P, "Pa"), "efficiency": _q(0.75, "1")}}),
            ("X", "mixer", 2, 0, {}), ("L", "product", 6, 2, {})):
            unit(k, tag, kind, x, y, **more)
        stream(f"toluene{k}", f"T-{k}.out", f"M-{k}.in1", feed(35.0, {"toluene": 1.0}))
        stream(f"hydrogen{k}", f"Y-{k}.out", f"M-{k}.in2", feed(50.0, {"hydrogen": 0.95, "methane": 0.05}))
        for name, source, target in (("mixed", "M.out", "H.in"), ("hot", "H.out", "R.in"), ("reacted", "R.out", "E.in"),
                                     ("cold", "E.out", "D.in"), ("gas", "D.vapor", "G.in"), ("liquid", "D.liquid", "L.in"),
                                     ("back", "G.out2", "C.in"), ("recycle", "C.out", "X.in1"), ("gases", "X.out", "M.in3")):
            stream(f"{name}{k}", source.replace(".", f"-{k}."), target.replace(".", f"-{k}."))
        if k + 1 < count:
            stream(f"purge{k}", f"G-{k}.out1", f"X-{k + 1}.in2")
    unit(count - 1, "W", "splitter", 7, 0, specs={"split_out1": _q(returned, "1")})
    unit(count - 1, "V", "product", 8, 0)
    stream(f"purge{count - 1}", f"G-{count - 1}.out1", f"W-{count - 1}.in")
    if booster:
        unit(count - 1, "B", "compressor", 7, 2, specs={"pressure": _q(P, "Pa"), "efficiency": _q(0.75, "1")})
        stream("low", f"W-{count - 1}.out1", f"B-{count - 1}.in")
    stream("around", f"B-{count - 1}.out" if booster else f"W-{count - 1}.out1", "X-0.in2")
    stream("vent", f"W-{count - 1}.out2", f"V-{count - 1}.in")
    return {"format": "opd-flowsheet", "version": "0.1", "name": f"{count} coupled hydrodealkylation loops",
            "components": [dict(zip(("id", "name", "cas"), c)) for c in COMPONENTS],
            "thermo": {"package": package}, "units": units, "streams": streams, "layout": layout}


def balances(sections: int, inner: float = 0.5, back: float = 0.2, onward: float = 0.6):
    """Sparse matrix A and right side b of the linear balances A m = b.

    Unknown m: flow of each component out of each mixer. After the reactor r = N m with N from the
    stoichiometry, gas = t r and liquid = (1 - t) r, and m = feed + what the three recycles bring."""
    n = len(IDS)
    row = lambda values, at: sparse.diags(values, at, shape=(sections, sections))
    A = (sparse.identity(n * sections) - sparse.kron(row([inner] * sections, 0), GAS)
         - sparse.kron(row([onward] * (sections - 1), -1), LIQUID) - sparse.kron(row([back] * (sections - 1), 1), GAS))
    return A.tocsc(), np.tile([FEED[c] for c in IDS], sections)


def exact(sections: int, inner: float = 0.5, back: float = 0.2, onward: float = 0.6) -> dict[str, dict[str, float]]:
    """Component flows, mol/s, of the mixed, gas and liquid streams, from the linear balances alone.
    Solved by numpy, not by `linear_systems.py`, so that the comparison is independent of the engine."""
    A, b = balances(sections, inner, back, onward)
    m = np.linalg.solve(A.toarray(), b).reshape(sections, len(IDS))
    assert (m[:, 1] > CONVERSION * m[:, 0]).all(), "hydrogen must not run out"
    out = {}
    for k in range(sections):
        for name, flows in (("mixed", m[k]), ("gas", GAS @ m[k]), ("liquid", LIQUID @ m[k])):
            out[f"{name}{k}"] = dict(zip(IDS, map(float, flows)))
    return out


def error(document: dict, known: dict[str, dict[str, float]]) -> float:
    """Largest difference of a component flow, as a share of the flow of its stream."""
    worst = 0.0
    for sid, flows in known.items():
        found = document["results"]["streams"][sid]
        F, total = found["molar_flow"]["value"], sum(flows.values())
        worst = max(worst, *(abs(F * found["mole_fractions"][c] - v) / total for c, v in flows.items()))
    return worst


def measure(sections: int, method: str, single_mixer: bool = False, **shares: float) -> dict:
    doc = plant(sections, single_mixer=single_mixer, **shares)
    start = time.perf_counter()
    result = ReferenceAdapter(recycle_method=method).simulate(doc)
    seconds = time.perf_counter() - start
    loops = [i.params for i in result.issues if i.code == "recycle_converged"]
    return {"sections": sections, "units": len(doc["units"]), "tears": len(loops[0]["streams"]) if loops else None,
            **shares, "method": method, "converged": result.converged,
            "iterations": loops[0]["iterations"] if loops else None, "passes": loops[0]["passes"] if loops else None,
            "seconds": round(seconds, 2), "error": error(result.document, exact(sections, **shares)) if result.converged else None}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--markdown", action="store_true")
    parser.add_argument("--sections", type=int, nargs="+", default=[2, 5, 10, 20])
    parser.add_argument("--methods", nargs="+", default=list(METHODS))
    parser.add_argument("--inner", type=float, nargs="+", default=[0.5, 0.75])
    args = parser.parse_args()
    rows = [measure(n, m, inner=r) for r in args.inner for n in args.sections for m in args.methods]
    if not args.markdown:
        print(json.dumps(rows, indent=2))
        return
    print("| Units | Tear streams | Own recycle | Method | Converged | Iterations | Passes | Time [s] | Largest error |")
    print("|---|---|---|---|---|---|---|---|---|")
    dash = lambda v, f="{}": "–" if v is None else f.format(v)
    for r in rows:
        print(f"| {r['units']} | {dash(r['tears'])} | {r['inner']} | {r['method']} | {'yes' if r['converged'] else 'no'} | "
              f"{dash(r['iterations'])} | {dash(r['passes'])} | {r['seconds']} | {dash(r['error'], '{:.1e}')} |")


if __name__ == "__main__":
    main()
