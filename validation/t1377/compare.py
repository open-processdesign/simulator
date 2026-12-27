"""Formal D851 replay of Patil and Jadhav, System 1. Run from the repository root.

PYTHONPATH=engine python validation/t1377/compare.py
The CSV is the evidence, including out-of-limit results. No Emtir run.
"""
import csv
import json
import math
from pathlib import Path

from opd_engine.adapters.reference import binary_parameter_table
from opd_engine.models import load
from opd_engine.runtime import simulate

HERE = Path(__file__).resolve().parent
# Table 1, p. 1626. Feed mole fractions and required product mole fractions.
FEED = {"benzene": 0.33, "toluene": 0.33, "p-xylene": 0.34}
MINIMUM = {"benzene": 0.995, "toluene": 0.91, "p-xylene": 0.92}
# Table 3, p. 1629. N, feed stage, R, D (kmol/h), then sequence totals (kW).
SETTINGS = {
    "direct": [(31, 15, 5.1, 32.38), (40, 20, 3.929, 32.99)],
    "indirect": [(31, 11, 2.194, 65.99), (40, 22, 3.99, 32.99)],
}
TOTAL = {"direct": "2564.54", "indirect": "2708.9"}


def duty_limit(printed):
    return 0.02 * abs(float(printed)) + 0.5 * 10 ** -len(printed.split(".")[1])


def compare(sequence):
    case = json.loads((HERE.parent / f"patil-{sequence}.case.json").read_text())
    doc = case["document"]
    answer = simulate(doc)
    if not answer["converged"]:
        raise RuntimeError(answer["issues"])
    result = answer["document"]["results"]
    streams = result["streams"]
    units = {u["id"]: u for u in doc["units"]}
    references = {check["path"]: check["reference"] for check in case["checks"]}
    rows = []

    def record(item, quantity, unit, actual, reference=None, limit=None, minimum=False):
        delta = None if reference is None else actual - reference
        if reference is None:
            status = "reported"
        elif minimum:
            status = "met" if actual >= reference else "below"
        else:
            inside = abs(delta) <= limit
            if unit == "kW":
                inside = inside and actual * reference > 0
            status = "within" if inside else "outside"
        rows.append((sequence, item, quantity, unit, reference, actual, delta, limit, status))

    # Only floating-point round trips are allowed for fixed rates and reflux.
    def fixed(item, name, unit, actual, printed):
        record(item, name, unit, actual, printed, 8 * math.ulp(printed))

    inlet = {s["to"]["unit"]: s["id"] for s in doc["streams"]}
    outlet = {(s["from"]["unit"], s["from"]["port"]): s["id"] for s in doc["streams"]}
    first = streams[inlet["T-1"]]
    if doc["thermo"]["package"] != "PR" or first["mole_fractions"] != FEED:
        raise ValueError("Table 1 feed or package changed")
    fixed("feed", "rate", "kmol/h", first["molar_flow"]["value"] * 3.6, 100.0)
    record("feed", "pressure", "Pa", first["pressure"]["value"], 1013250, 0)
    total = 0
    for j, (n, tray, reflux, distillate) in enumerate(SETTINGS[sequence], 1):
        uid, label = f"T-{j}", f"B{j}"
        column = units[uid]
        specs, values = column["specs"], result["units"][uid]
        if column["options"] != {"condenser": "total", "reboiler": "kettle"}:
            raise ValueError("Column end conditions changed")
        record(label, "stages", "1", len(result["profiles"][uid]["axis"]["values"]), n, 0)
        record(label, "feed_stage", "1", specs["feed_stage"]["value"], tray, 0)
        record(label, "reflux_input", "1", specs["reflux_ratio"]["value"], reflux, 0)
        fixed(label, "reflux_result", "1", values["reflux_ratio"]["value"], reflux)
        record(label, "pressure", "Pa", values["pressure"]["value"], 1013250, 0)
        record(label, "pressure_drop", "Pa", values["column_pressure_drop"]["value"], 0, 0)
        feed = streams[inlet[uid]]
        record(label, "feed_vapour_fraction", "1", feed["vapor_fraction"]["value"], 0, 0)
        top, bottom = (outlet[uid, port] for port in ("top", "bottom"))
        d, b = (streams[s]["molar_flow"]["value"] * 3.6 for s in (top, bottom))
        fixed(label, "distillate", "kmol/h", d, distillate)
        record(label, "bottoms", "kmol/h", b, references[f"streams.{bottom}.molar_flow"], 0.005)
        record(label, "closure", "kmol/h", feed["molar_flow"]["value"] * 3.6 - d - b, 0, 1e-5)
        for duty in ("condenser_duty", "reboiler_duty"):
            ref = references[f"units.{uid}.{duty}"]
            digits = 4 if sequence == "direct" and j == 1 and duty == "condenser_duty" else 2
            record(label, duty, "kW", values[duty]["value"] / 1000, ref, duty_limit(f"{ref:.{digits}f}"))
        total += values["reboiler_duty"]["value"] / 1000
    record("sequence", "reboiler_total", "kW", total, float(TOTAL[sequence]), duty_limit(TOTAL[sequence]))
    for j, (component, target) in enumerate(MINIMUM.items(), 1):
        product = streams[inlet[f"PROD-{j}"]]
        x = product["mole_fractions"][component]
        record(component, "purity", "1", x, target, minimum=True)
        record(component, "recovery", "1", x * product["molar_flow"]["value"] * 3.6 / (100 * FEED[component]))
    return rows, binary_parameter_table(load(doc))


if __name__ == "__main__":
    import sys

    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow("sequence item quantity unit reference calculated delta absolute_limit status".split())
    for name in SETTINGS:
        records, pairs = compare(name)
        writer.writerows(records)
        for pair in pairs:
            print(name, pair, file=sys.stderr)
