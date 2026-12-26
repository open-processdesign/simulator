"""CoolProp and today's engine against the same published measurements (T1326).

    pip install -e "engine[reference]" CoolProp==8.1.0
    python trials/coolprop/accuracy.py            # tables in Markdown
    python trials/coolprop/accuracy.py --points   # every point as CSV

The engine is asked for what a stream shows: density and heat capacity of `stream_properties`. "heat (duty)" is the slope of the enthalpy, from
which heaters, coolers and compressors take their duty. The group follows from T/Tc alone: dense gas above Tc, near-critical liquid from 0.9 Tc.
"""

import argparse
import contextlib
import io
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engine"), str(Path(__file__).parent)]

import CoolProp.CoolProp as CP  # noqa: E402
import thermo.coolprop  # noqa: E402

# `thermo` offers CoolProp's values by itself as soon as the package is installed. The engine must be measured as the site has it.
thermo.coolprop._has_CoolProp = False

from points import BOILING_DENSITY, BOILING_PRESSURE, DENSITY, HEAT_CAPACITY, SOURCES  # noqa: E402

from opd_engine.adapters.reference import _State, _Thermo, stream_properties  # noqa: E402
from opd_engine.models import load  # noqa: E402

CAS = {"CO2": "124-38-9", "R134a": "811-97-2", "R32": "75-10-5", "propane": "74-98-6", "ammonia": "7664-41-7", "R143a": "420-46-2",
       "R125": "354-33-6", "R22": "75-45-6"}
METHODS = ["PR", "SRK", "PRSV", "TCPR", "BWRS", "LKP", "PCSAFT", "CPA", "PSRK", "GERG2008"]
_cache = {}


def thermo(method, fluid):
    key = method, fluid
    if key not in _cache:
        doc = {"format": "opd-flowsheet", "version": "0.1", "name": "trial", "units": [], "streams": [], "thermo": {"package": method},
               "components": [{"id": "a", "name": fluid, "cas": CAS[fluid]}]}
        flowsheet = load(doc)
        try:
            _cache[key] = _Thermo(flowsheet)
        except ValueError as error:  # the method has no parameters for this fluid
            print(f"{method} does not cover {fluid}: {error}", file=sys.stderr)
            _cache[key] = None
    return _cache[key]


def stream(th, T, P, vf=None):
    r = th.flash_raw([1.0], T=T, P=P) if vf is None else th.flash_raw([1.0], T=T, VF=vf)
    liquid = r.gas is None
    return stream_properties(th, _State(T=T, P=r.P, F=1.0, zs=[1.0], H=r.H(), VF=0.0 if liquid or vf == 0 else 1.0)), r


def engine(method, fluid, kind, T, P):
    th = thermo(method, fluid)
    if th is None:
        return None
    if kind == "boiling pressure":
        return th.flash_raw([1.0], T=T, VF=0.0).P
    if kind == "boiling density":
        return stream(th, T, None, 0.0)[0]["density"]["value"]
    if kind == "density":
        return stream(th, T, P)[0]["density"]["value"]
    if kind == "heat capacity":
        return stream(th, T, P)[0]["molar_heat_capacity"]["value"]
    return (th.flash_raw([1.0], T=T + .05, P=P).H() - th.flash_raw([1.0], T=T - .05, P=P).H()) / .1


def coolprop(fluid, kind, T, P):
    if kind == "boiling pressure":
        return CP.PropsSI("P", "T", T, "Q", 0, fluid)
    if kind == "boiling density":
        return CP.PropsSI("D", "T", T, "Q", 0, fluid)
    return CP.PropsSI("D" if kind == "density" else "CPMOLAR", "T", T, "P", P, fluid)


def cases():
    for source, rows in BOILING_PRESSURE.items():
        yield from ((source, "boiling pressure", T, None, P * 1000) for T, P in rows)
    for source, rows in BOILING_DENSITY.items():
        yield from ((source, "boiling density", T, None, d) for T, d in rows)
    for source, rows in DENSITY.items():
        yield from ((source, "density", T, P * 1000, d) for T, P, d in rows)
    for source, rows in HEAT_CAPACITY.items():
        for T, P, c in rows:
            yield source, "heat capacity", T, P * 1000, c
            yield source, "heat (duty)", T, P * 1000, c


def group(fluid, T):
    reduced = T / CP.PropsSI("Tcrit", fluid)
    return "dense gas (T > Tc)" if reduced > 1 else "near-critical liquid (0.9 to 1 Tc)" if reduced >= .9 else "liquid below 0.9 Tc"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--points", action="store_true")
    args = parser.parse_args()
    found, failed = defaultdict(lambda: defaultdict(list)), defaultdict(int)
    if args.points:
        print("source,fluid,quantity,T_K,P_Pa,measured,method,calculated,deviation_percent")
    for source, kind, T, P, measured in cases():
        fluid = SOURCES[source][0]
        where = group(fluid, T)
        for method in ["CoolProp", *METHODS]:
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    value = coolprop(fluid, kind, T, P) if method == "CoolProp" else engine(method, fluid, kind, T, P)
            except Exception as error:  # noqa: BLE001 — a method without an answer is counted, not hidden
                failed[(method, fluid, kind, str(error)[:70])] += 1
                continue
            if value is None:
                continue
            deviation = 100 * (value / measured - 1)
            found[(where, fluid, kind)][method].append(deviation)
            if args.points:
                print(f"{source},{fluid},{kind},{T},{P or ''},{measured},{method},{value:.7g},{deviation:.3f}")
    if args.points:
        return
    print("Mean and largest deviation from the measurement, %\n")
    print("| Region | Fluid | Quantity | Points | " + " | ".join(["CoolProp", *METHODS]) + " |")
    print("|---" * (len(METHODS) + 5) + "|")
    for (where, fluid, kind), methods in sorted(found.items()):
        cells = []
        for m in ["CoolProp", *METHODS]:
            d = [abs(v) for v in methods.get(m, [])]
            cells.append(f"{statistics.mean(d):.2f} / {max(d):.2f}" if d else "–")
        print(f"| {where} | {fluid} | {kind} | {len(methods['CoolProp'])} | " + " | ".join(cells) + " |")
    for key, count in failed.items():
        print("no answer:", *key, count)


if __name__ == "__main__":
    main()
