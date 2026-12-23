"""Own unit operation for examples/flash-drum.opd.json (run it from the repository's folder):

    opd solve examples/flash-drum.opd.json --units examples/own_units.py

F-101 is calculated here as a membrane: a fixed share of each component passes to the outlet
`vapor`, at a lower pressure. See engine/opd_engine/own_units.py for what a function gets and returns.
"""

from opd_engine.own_units import Stream

PASSED = {"benzene": 0.6, "toluene": 0.1}  # share of each component
LOW_PRESSURE = 20e3  # Pa


def membrane(inlets, inputs):
    feed = inlets["in"]
    through = {c: n * PASSED[c] for c, n in feed.flows.items()}
    kept = {c: n - through[c] for c, n in feed.flows.items()}
    outlets = {
        "vapor": Stream(through, pressure=LOW_PRESSURE, temperature=inputs["temperature"]),
        "liquid": Stream(kept, pressure=feed.pressure, temperature=feed.temperature),
    }
    return outlets, {"stage_cut": (sum(through.values()) / feed.molar_flow, "1")}


UNITS = {"F-101": membrane}
