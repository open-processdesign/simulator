"""Replay the fixed D971 Rossetti flash and unscored equilibrium diagnostics."""

import csv
from pathlib import Path
import sys

from chemicals.identifiers import MW

from nieminen import document, quantity, solve
from opd_engine.runtime import binary_parameters


CAS = {
    "h2": "1333-74-0", "n2": "7727-37-9", "ch4": "74-82-8",
    "h2o": "7732-18-5", "nh3": "7664-41-7",
}
AUDIT = Path(__file__).resolve().parents[1] / "T1530.md"


def table4():
    text = AUDIT.read_text(encoding="utf-8")
    table = text.split("### Table 4 transcription", 1)[1].split("```csv\n", 1)[1].split("```", 1)[0]
    return {row["stream"]: row for row in csv.DictReader(table.splitlines())}


def unit_document(feed, unit_type, temperature, pressure, outlets, options=None):
    weights = {key: float(feed[key.upper()]) for key in CAS}
    feed_mass = float(feed["kg_h"])
    mass = {key: weight * feed_mass / sum(weights.values()) for key, weight in weights.items()}
    unit = {
        "id": "unit", "type": unit_type,
        "specs": {"temperature": quantity(temperature + 273.15, "K"), "pressure": quantity(pressure * 1e5, "Pa")},
    }
    if options:
        unit["options"] = options
    return document(
        f"Rossetti {feed['stream']} {unit_type} (SRK)", "SRK", unit, feed["stream"],
        mass, float(feed["T_C"]) + 273.15, float(feed["P_bar"]) * 1e5, outlets, cas=CAS,
    )


def phase_mass(state):
    return state["mass_flow"]["value"] * 3600


def conserved(state):
    mass = phase_mass(state)
    kg_h = {key: mass * state["mass_fractions"][key] for key in CAS}
    n = {key: kg_h[key] / MW(cas) for key, cas in CAS.items()}
    return {
        "mass": mass, "N": 2 * n["n2"] + n["nh3"],
        "H": 2 * n["h2"] + 4 * n["ch4"] + 2 * n["h2o"] + 3 * n["nh3"],
        "CH4": kg_h["ch4"], "H2O": kg_h["h2o"],
    }


def flash(table):
    doc = unit_document(table["R6-out"], "flash", 0, 199.91, {"L": "liquid", "V": "vapor"})
    results = solve(doc)
    streams = results["streams"]
    liquid = streams["L"]
    unit = results["units"]["unit"]
    liquid_total = float(table["L"]["kg_h"])
    vapour_total = sum(float(table[key]["kg_h"]) for key in ("RC", "PG"))
    liquid_moles = float(table["L"]["kmol_h"])
    vapour_moles = sum(float(table[key]["kmol_h"]) for key in ("RC", "PG"))
    vapour_fraction = vapour_moles / (vapour_moles + liquid_moles)
    rounding = (liquid_moles * 0.010 + vapour_moles * 0.005) / (
        (vapour_moles + liquid_moles) * (vapour_moles + liquid_moles - 0.005)
    )
    checks = [
        ("Liquid total, kg/h", liquid_total, phase_mass(liquid), 0.02 * liquid_total + 0.005, True),
        ("Vapour total, kg/h", vapour_total, phase_mass(streams["V"]), 0.02 * vapour_total + 0.010, False),
        ("Liquid NH3, wt fraction", float(table["L"]["NH3"]), liquid["mass_fractions"]["nh3"], 0.00505, True),
    ]
    for key in ("h2", "n2", "ch4", "h2o"):
        fraction = float(table["L"][key.upper()])
        half_digit = 0.00000005 if key == "h2o" else 0.00005
        ref = liquid_total * fraction
        allowance = liquid_total * half_digit + 0.005 * (fraction + half_digit)
        got = phase_mass(liquid) * liquid["mass_fractions"][key]
        checks.append((f"Liquid {key.upper()}, kg/h", ref, got, 0.05 * ref + allowance, key != "h2o"))
    checks.extend((
        ("Molar vapour fraction", vapour_fraction, unit["vapor_fraction"]["value"], 0.02 + rounding, False),
        ("Separation duty, Gcal/h", -0.585, unit["duty"]["value"] * 3600 / 4.184e9, 0.04 * 0.585 + 0.0005, True),
    ))
    inlet = conserved(streams["R6-out"])
    l_balance, v_balance = conserved(liquid), conserved(streams["V"])
    balance = {key: (l_balance[key] + v_balance[key] - value, max(1e-9, value * 1e-6))
               for key, value in inlet.items()}
    return checks, balance, binary_parameters(doc)


def beds(table):
    for number in range(1, 7):
        inlet, outlet = table[f"R{number}-in"], table[f"R{number}-out"]
        doc = unit_document(
            inlet, "equilibrium_reactor", float(outlet["T_C"]), float(outlet["P_bar"]), {"out": "out"},
            {"phase": "gas", "reactions": [{"stoichiometry": {"n2": -1, "h2": -3, "nh3": 2}}]},
        )
        result = solve(doc)["units"]["unit"]
        extent_ref = (float(inlet["kmol_h"]) - float(outlet["kmol_h"])) / 2
        yield number, extent_ref, result["extent_1"]["value"] * 3.6, result["vapor_fraction"]["value"]


if __name__ == "__main__":
    table = table4()
    checks, balance, parameters = flash(table)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("Check", "Reference", "SRK", "Absolute limit", "Independent", "Verdict"))
    for label, reference, value, limit, independent in checks:
        writer.writerow((label, reference, value, limit, independent, "pass" if abs(value - reference) <= limit else "gap"))
    print("Balance residuals and limits:", balance)
    for row in parameters:
        print(row)
    writer.writerow(("Bed", "Reference extent, kmol/h", "Equilibrium extent, kmol/h", "Molar vapour fraction"))
    writer.writerows(beds(table))
