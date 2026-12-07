"""T91 shadow comparison: solve the same OPD documents on DWSIM and on `reference` and print
the differences (D036). Needs a running DWSIM MCP server:

    export DWSIM_MCP_URL=http://<host>:5901 DWSIM_MCP_TOKEN=<token>
    python engine/scripts/dwsim_shadow.py

Exit code 1 if either engine does not solve a case; differences are reported, not judged here
(acceptance limits per quantity belong in docs/VALIDATION.md).
"""

from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

from opd_engine.adapters.dwsim import DwsimAdapter, _enthalpy_flow, molar_mass  # noqa: E402
from opd_engine.adapters.dwsim_mcp_client import (  # noqa: E402
    DwsimMcpClient, DwsimMcpError, mole_to_mass_fractions,
)
from opd_engine.adapters.reference import ReferenceAdapter  # noqa: E402
from opd_engine.models import load  # noqa: E402

FLASH = json.loads((ROOT / "examples" / "flash-drum.opd.json").read_text(encoding="utf-8"))


def q(v: float, u: str) -> dict:
    return {"value": v, "unit": u}


def s(sid: str, a: str, ap: str, b: str, bp: str, state: dict | None = None) -> dict:
    out = {"id": sid, "from": {"unit": a, "port": ap}, "to": {"unit": b, "port": bp}}
    if state:
        out["state"] = state
    return out


def case(name: str, units: list[dict], streams: list[dict]) -> dict:
    return {"format": "opd-flowsheet", "version": "0.1", "name": name,
            "components": FLASH["components"], "thermo": {"package": "PR"},
            "units": units, "streams": streams}


LIQ = {"temperature": q(300.0, "K"), "pressure": q(3e5, "Pa"), "molar_flow": q(50.0, "mol/s"),
       "mole_fractions": {"benzene": 0.4, "toluene": 0.6}}
LIQ2 = {"temperature": q(320.0, "K"), "pressure": q(2e5, "Pa"), "molar_flow": q(30.0, "mol/s"),
        "mole_fractions": {"benzene": 0.7, "toluene": 0.3}}

CASES = {
    "flash drum (example)": FLASH,
    "specified-duty heat exchanger": case(
        "specified-duty-heat-exchanger",
        [{"id": "H", "type": "feed"}, {"id": "C", "type": "feed"},
         {"id": "HX", "type": "heat_exchanger", "specs": {
             "duty": q(3000.0, "W"), "hot_pressure_drop": q(1e4, "Pa"),
             "cold_pressure_drop": q(5e3, "Pa")}},
         {"id": "HP", "type": "product"}, {"id": "CP", "type": "product"}],
        [s("H1", "H", "out", "HX", "hot_in", {**LIQ, "temperature": q(335.0, "K")}),
         s("C1", "C", "out", "HX", "cold_in", LIQ2 | {"temperature": q(290.0, "K")}),
         s("H2", "HX", "hot_out", "HP", "in"), s("C2", "HX", "cold_out", "CP", "in")]),
    "mixer–splitter recycle": case(
        "mixer-splitter-recycle",
        [{"id": "FEED", "type": "feed"}, {"id": "M", "type": "mixer"},
         {"id": "S", "type": "splitter", "specs": {"split_out1": q(0.25, "1")}},
         {"id": "PROD", "type": "product"}],
        [s("F1", "FEED", "out", "M", "in1", LIQ),
         s("S1", "M", "out", "S", "in"),
         s("R1", "S", "out1", "M", "in2"),
         s("P1", "S", "out2", "PROD", "in")]),
    "gas compressor": case(
        "gas-compressor",
        [{"id": "FEED", "type": "feed"},
         {"id": "C-1", "type": "compressor", "specs": {"pressure": q(3e5, "Pa"),
                                                        "efficiency": q(0.8, "1")}},
         {"id": "PROD", "type": "product"}],
        [s("S1", "FEED", "out", "C-1", "in",
           {**LIQ, "temperature": q(460.0, "K"), "pressure": q(1e5, "Pa")}),
         s("S2", "C-1", "out", "PROD", "in")]),
    "heater → valve → flash": case(
        "heater-valve-flash",
        [{"id": "FEED", "type": "feed"},
         {"id": "E-1", "type": "heater", "specs": {"temperature": q(390.0, "K"),
                                                    "pressure_drop": q(2e4, "Pa")}},
         {"id": "V-1", "type": "valve", "specs": {"pressure": q(1.2e5, "Pa")}},
         {"id": "F-1", "type": "flash", "specs": {"temperature": q(375.0, "K"), "pressure": q(1.2e5, "Pa")}},
         {"id": "VAP", "type": "product"}, {"id": "LIQ", "type": "product"}],
        [s("S1", "FEED", "out", "E-1", "in", LIQ), s("S2", "E-1", "out", "V-1", "in"),
         s("S3", "V-1", "out", "F-1", "in"), s("S4", "F-1", "vapor", "VAP", "in"),
         s("S5", "F-1", "liquid", "LIQ", "in")]),
    "mixer → pump → splitter": case(
        "mixer-pump-splitter",
        [{"id": "F1", "type": "feed"}, {"id": "F2", "type": "feed"},
         {"id": "M-1", "type": "mixer"},
         {"id": "P-1", "type": "pump", "specs": {"pressure": q(8e5, "Pa"),
                                                  "efficiency": q(0.7, "1")}},
         {"id": "T-1", "type": "splitter", "specs": {"split_out1": q(0.25, "1")}},
         {"id": "A", "type": "product"}, {"id": "B", "type": "product"}],
        [s("S1", "F1", "out", "M-1", "in1", LIQ), s("S2", "F2", "out", "M-1", "in2", LIQ2),
         s("S3", "M-1", "out", "P-1", "in"), s("S4", "P-1", "out", "T-1", "in"),
         s("S5", "T-1", "out1", "A", "in"), s("S6", "T-1", "out2", "B", "in")]),
}


# Exercise the same inlet conditions and pressure drops in all three exchanger modes.
hx_case = CASES["specified-duty heat exchanger"]
for side, temperature in (("hot", 330.0), ("cold", 295.0)):
    title = f"specified-{side}-outlet heat exchanger"
    units = [
        {**unit, "specs": {**{key: value for key, value in unit["specs"].items()
                             if key != "duty"},
                           f"{side}_outlet_temperature": q(temperature, "K")}}
        if unit["id"] == "HX" else unit
        for unit in hx_case["units"]
    ]
    CASES[title] = {**hx_case, "name": title, "units": units}


title = "specified-UA heat exchanger"
units = [
    {**unit, "specs": {**{key: value for key, value in unit["specs"].items() if key != "duty"},
                       "ua": q(250.0, "W/K")}}
    if unit["id"] == "HX" else unit
    for unit in hx_case["units"]
]
CASES[title] = {**hx_case, "name": title, "units": units}


title = "specified-U-and-area heat exchanger"
units = [
    {**unit, "specs": {**{key: value for key, value in unit["specs"].items() if key != "duty"},
                       "u_overall": q(125.0, "W/m2/K"), "area": q(2.0, "m2")}}
    if unit["id"] == "HX" else unit
    for unit in hx_case["units"]
]
CASES[title] = {**hx_case, "name": title, "units": units}


for mode, thermal, pressure, feed_temperature in (
    ("heating", {"duty": q(1.5e6, "W")}, {"pressure_drop": q(48675.0, "Pa")}, 350.0),
    ("cooling", {"duty": q(-1.4e6, "W")}, {"pressure_drop": q(48675.0, "Pa")}, 390.0),
    ("molar vapour fraction", {"vapor_fraction": q(0.4, "1")}, {"pressure": q(101325.0, "Pa")}, 350.0),
    ("temperature with pressure drop", {"temperature": q(368.15, "K")},
     {"pressure_drop": q(48675.0, "Pa")}, 350.0),
):
    title = f"flash drum ({mode})"
    CASES[title] = {
        **FLASH, "name": title,
        "units": [{**u, "specs": {**thermal, **pressure}} if u["id"] == "F-101" else u for u in FLASH["units"]],
        "streams": [
            {**v, "state": {**v["state"], "temperature": q(feed_temperature, "K"), "pressure": q(150000.0, "Pa")}}
            if v["id"] == "S1" else v for v in FLASH["streams"]
        ],
    }


for package in ("IDEAL", "NRTL"):  # UNIQUAC: not mapped until T92I
    title = f"methanol–water flash ({package})"
    flash = case(
        title,
        [{"id": "FEED", "type": "feed"},
         {"id": "F", "type": "flash", "specs": {"temperature": q(356.0, "K"),
                                                     "pressure": q(101325.0, "Pa")}},
         {"id": "VAP", "type": "product"}, {"id": "LIQ", "type": "product"}],
        [s("F1", "FEED", "out", "F", "in",
           {"temperature": q(350.0, "K"), "pressure": q(101325.0, "Pa"),
            "molar_flow": q(10.0, "mol/s"), "mole_fractions": {"methanol": 0.5, "water": 0.5}}),
         s("V1", "F", "vapor", "VAP", "in"), s("L1", "F", "liquid", "LIQ", "in")],
    )
    flash["components"] = [
        {"id": "methanol", "name": "Methanol", "cas": "67-56-1", "formula": "CH4O"},
        {"id": "water", "name": "Water", "cas": "7732-18-5", "formula": "H2O"},
    ]
    flash["thermo"] = {"package": package}
    CASES[title] = flash


def rel(a: float, b: float) -> float:
    return abs(a - b) / max(abs(b), 1e-12)


conversion = case(
    "adiabatic conversion reactor",
    [{"id": "FEED", "type": "feed"},
     {"id": "R", "type": "conversion_reactor", "specs": {"duty": q(0, "W"), "pressure_drop": q(10000, "Pa")},
      "options": {"reactions": [
          {"stoichiometry": {"co": -1.0, "o2": -0.5, "co2": 1.0}, "key": "co", "conversion": fraction}
          for fraction in (0.05, 0.10)
      ]}}, {"id": "PROD", "type": "product"}],
    [s("S1", "FEED", "out", "R", "in", {"temperature": q(450, "K"), "pressure": q(200000, "Pa"),
        "molar_flow": q(10, "mol/s"), "mole_fractions": {"co": 0.2, "o2": 0.2, "co2": 0.6}}),
     s("S2", "R", "out", "PROD", "in")],
)
conversion["components"] = [
    {"id": "co", "name": "Carbon monoxide", "cas": "630-08-0", "formula": "CO"},
    {"id": "o2", "name": "Oxygen", "cas": "7782-44-7", "formula": "O2"},
    {"id": "co2", "name": "Carbon dioxide", "cas": "124-38-9", "formula": "CO2"},
]
CASES[conversion["name"]] = conversion
title = "specified-temperature conversion reactor"
CASES[title] = {**conversion, "name": title, "units": [
    {**u, "specs": {"temperature": q(475, "K"), "pressure_drop": q(10000, "Pa")}}
    if u["id"] == "R" else u for u in conversion["units"]
]}
for name, duty in (("heated conversion reactor", 15000.0), ("cooled conversion reactor", -15000.0)):
    CASES[name] = {**conversion, "name": name, "units": [
        {**u, "specs": {**u["specs"], "duty": q(duty, "W")}} if u["id"] == "R" else u
        for u in conversion["units"]
    ]}

WATER_GAS_SHIFT = "specified-temperature water-gas shift"
shift = json.loads((ROOT / "examples" / "water-gas-shift-equilibrium.opd.json").read_text(encoding="utf-8"))
shift_thermal_specs = {
    WATER_GAS_SHIFT: {"temperature": q(623.15, "K")},
    "adiabatic water-gas shift": {"duty": q(0, "W")},
    "heated water-gas shift": {"duty": q(75000, "W")},
    "cooled water-gas shift": {"duty": q(-75000, "W")},
}
for name, thermal in shift_thermal_specs.items():
    shift_reactor = {**shift["units"][1], "specs": {**thermal, "pressure_drop": q(1e5, "Pa")}}
    CASES[name] = {
        "format": shift["format"], "version": shift["version"], "name": name,
        "components": shift["components"], "thermo": shift["thermo"],
        "units": [shift["units"][0], shift_reactor, {"id": "PROD-1", "type": "product"}],
        "streams": [shift["streams"][0], s("S2", "R-1", "out", "PROD-1", "in")],
    }

CORRELATED_GAS_EQUILIBRIUM = "gas equilibrium with a user correlation"
GIBBS_WATER_GAS_SHIFT = "ideal Gibbs reactor (water-gas shift)"
gibbs_case = CASES[WATER_GAS_SHIFT]
CASES[GIBBS_WATER_GAS_SHIFT] = {
    **gibbs_case, "name": GIBBS_WATER_GAS_SHIFT, "thermo": {"package": "IDEAL"},
    "units": [gibbs_case["units"][0], {"id": "R-1", "type": "gibbs_reactor",
              "specs": gibbs_case["units"][1]["specs"]}, gibbs_case["units"][2]],
}

CORRELATED_IDEAL_EQUILIBRIUM = "ideal gas equilibrium with a user correlation"
# CO + 1/2 O2 ⇌ CO2 changes the total gas moles. Use deliberately artificial coefficients to exercise all terms.
correlated_reactor = {
    "id": "R", "type": "equilibrium_reactor",
    "specs": {"temperature": q(475, "K"), "pressure_drop": q(10000, "Pa")},
    "options": {"reactions": [{"stoichiometry": {"co": -1.0, "o2": -0.5, "co2": 1.0},
                               "ln_k": {"a": 0.1, "b": 1800.0, "c": -0.27}}]},
}
CASES[CORRELATED_GAS_EQUILIBRIUM] = {
    **conversion, "name": CORRELATED_GAS_EQUILIBRIUM,
    "units": [conversion["units"][0], correlated_reactor, conversion["units"][2]],
}
CASES[CORRELATED_IDEAL_EQUILIBRIUM] = {**CASES[CORRELATED_GAS_EQUILIBRIUM],
                                    "name": CORRELATED_IDEAL_EQUILIBRIUM, "thermo": {"package": "IDEAL"}}

IDEAL_LIQUID_EQUILIBRIUM = "ideal liquid esterification equilibrium"
esterification = case(IDEAL_LIQUID_EQUILIBRIUM, [
    {"id": "FEED", "type": "feed"},
    {"id": "R", "type": "equilibrium_reactor", "specs": {"temperature": q(330, "K")},
     "options": {"phase": "liquid", "reactions": [{
         "stoichiometry": {"ethanol": -1, "acid": -1, "ester": 1, "water": 1},
         "ln_k": {"a": math.log(4)},
     }]}},
    {"id": "PROD", "type": "product"},
], [s("S1", "FEED", "out", "R", "in", {"temperature": q(330, "K"), "pressure": q(2e5, "Pa"),
    "molar_flow": q(10, "mol/s"), "mole_fractions": {"ethanol": 0.45, "acid": 0.45, "ester": 0.05, "water": 0.05}}),
    s("S2", "R", "out", "PROD", "in")])
esterification["components"] = [
    {"id": "ethanol", "name": "Ethanol", "cas": "64-17-5", "formula": "C2H6O"},
    {"id": "acid", "name": "Acetic acid", "cas": "64-19-7", "formula": "C2H4O2"},
    {"id": "ester", "name": "Ethyl acetate", "cas": "141-78-6", "formula": "C4H8O2"},
    {"id": "water", "name": "Water", "cas": "7732-18-5", "formula": "H2O"},
]
esterification["thermo"] = {"package": "IDEAL"}
CASES[IDEAL_LIQUID_EQUILIBRIUM] = esterification


def check_conversion_reactor(client: DwsimMcpClient) -> bool:
    """Verify sequential native conversion and phase recombination before mapping the OPD unit."""
    print("\n## Native DWSIM conversion reactor probe")
    handle = client.call("dwsim_flowsheet_create", name="conversion-reactor-check")["flowsheet_id"]

    def call(tool: str, **args):
        return client.call(tool, flowsheet_id=handle, **args)

    try:
        formula = {"Carbon monoxide": "CO", "Oxygen": "O2", "Carbon dioxide": "CO2"}
        call("dwsim_thermo_add_compounds", names=list(formula))
        call("dwsim_thermo_set_property_package", name="Peng-Robinson (PR)")
        feed = {"Carbon monoxide": 0.2, "Oxygen": 0.2, "Carbon dioxide": 0.6}
        mass = mole_to_mass_fractions(feed, {name: molar_mass(f) for name, f in formula.items()})
        call("dwsim_stream_add_material", name="feed", temperature_K=450.0, pressure_Pa=200000.0,
             molar_flow_mol_s=10.0, composition=mass)
        for name in ("vapour", "liquid", "product"):
            call("dwsim_stream_add_material", name=name)
        call("dwsim_stream_add_energy", name="heat")
        call("dwsim_reactionset_create", name="reactor-set")
        coefficients = {"Carbon monoxide": -1.0, "Oxygen": -0.5, "Carbon dioxide": 1.0}
        for rank in (0, 1):
            call("dwsim_reaction_add_conversion", name=f"oxidation-{rank}", stoichiometry=coefficients,
                 base_compound="Carbon monoxide", conversion="50", phase="Mixture",
                 reaction_set="reactor-set", rank=rank)
        call("dwsim_unitop_add", type="ConversionReactor", name="reactor")
        call("dwsim_unitop_connect", unitop="reactor", feed_stream="feed", feed_port=0,
             product_stream="vapour", product_port=0)
        call("dwsim_unitop_connect", unitop="reactor", product_stream="liquid", product_port=1,
             energy_feed="heat")
        call("dwsim_unitop_set", name="reactor", properties={"ReactionSetID": "reactor-set",
             "ReactorOperationMode": "OutletTemperature", "OutletTemperature": 475.0, "DeltaP": 10000.0})
        call("dwsim_unitop_add", type="Mixer", name="recombine")
        call("dwsim_unitop_connect", unitop="recombine", feed_stream="vapour", feed_port=0,
             product_stream="product", product_port=0)
        call("dwsim_unitop_connect", unitop="recombine", feed_stream="liquid", feed_port=1)
        solve = call("dwsim_solve_run")
        if not solve.get("ok", True) or solve.get("error_count", 0):
            print("DWSIM conversion failed:", solve.get("errors"))
            return False
        product = call("dwsim_stream_get_results", name="product")
        total = product["molar_flow_mol_s"]
        temperature = product["temperature_K"]
        pressure = product["pressure_Pa"]
        print(f"DWSIM product: {total:.6f} mol/s, {temperature:.4f} K, {pressure:.1f} Pa")
        # 2 mol/s CO undergoes 50% conversion twice. The 1.5 mol/s of reacted CO consumes 0.75 mol/s O2.
        return (math.isclose(total, 9.25, rel_tol=1e-3)
                and math.isclose(temperature, 475.0, rel_tol=0.0, abs_tol=0.05)
                and math.isclose(pressure, 190000.0, rel_tol=0.0, abs_tol=1.0))
    except DwsimMcpError as exc:
        print("DWSIM conversion failed:", exc)
        return False
    finally:
        call("dwsim_flowsheet_close")


def main() -> int:
    dw, ref = DwsimAdapter(), ReferenceAdapter()
    print("engines:", dw.version(), "|", ref.version())
    failed = False
    direct_ua_duties: dict[str, float] = {}
    for title, d in CASES.items():
        t0 = time.perf_counter()
        a = dw.simulate(d)
        t_dw = time.perf_counter() - t0
        b = ref.simulate(d)
        print(f"\n## {title}  (DWSIM {t_dw:.2f} s)")
        if not a.converged:
            failed = True
            print("DWSIM failed:", [(i.code, i.params) for i in a.issues])
            continue
        if not b.converged:
            failed = True
            print("reference failed:", [(i.code, i.params) for i in b.issues])
            continue
        A, B = a.document["results"], b.document["results"]
        if title == IDEAL_LIQUID_EQUILIBRIUM:
            for label, result in (("DWSIM", A), ("reference", B)):
                outlet = result["streams"]["S2"]
                x = outlet["mole_fractions"]
                quotient = x["ester"] * x["water"] / (x["ethanol"] * x["acid"])
                if not (math.isclose(quotient, 4, rel_tol=1e-3)
                        and math.isclose(outlet["molar_flow"]["value"], 10, rel_tol=1e-3)
                        and math.isclose(outlet["temperature"]["value"], 330, abs_tol=0.05, rel_tol=0)
                        and outlet["vapor_fraction"]["value"] <= 0.01):
                    failed = True
                    print(f"{label} liquid equilibrium case failed: Q={quotient}; outlet={outlet}")
            native, reference = (result["units"]["R"]["duty"]["value"] for result in (A, B))
            if not math.isclose(native, reference, rel_tol=0.05):
                failed = True
                print(f"Liquid equilibrium duty differs by more than 5%: {native:.1f} W vs {reference:.1f} W")
                try:
                    raw, _ = dw._run(load(d))
                    delta_h = _enthalpy_flow(raw["S2"]) - _enthalpy_flow(raw["S1"])
                    print(f"DWSIM liquid equilibrium: stream enthalpy change {delta_h:.1f} W, "
                          f"reaction contribution {native - delta_h:.1f} W")
                except (DwsimMcpError, OSError) as exc:
                    print(f"DWSIM liquid equilibrium enthalpy diagnosis failed: {exc}")
        if title == GIBBS_WATER_GAS_SHIFT:
            inlet, outlet = (A["streams"][key] for key in ("S1", "S2"))
            for element in ("C", "H", "O"):
                rates = [stream["molar_flow"]["value"] * sum(
                    fraction * {"co": {"C": 1, "O": 1}, "h2o": {"H": 2, "O": 1},
                                "co2": {"C": 1, "O": 2}, "h2": {"H": 2}}[key].get(element, 0)
                    for key, fraction in stream["mole_fractions"].items()
                ) for stream in (inlet, outlet)]
                if not math.isclose(*rates, rel_tol=1e-3):
                    failed = True
                    print(f"Gibbs reactor did not conserve {element}: {rates}")
            for key, reference in B["streams"]["S2"]["mole_fractions"].items():
                if not math.isclose(outlet["mole_fractions"].get(key, 0), reference, abs_tol=0.01):
                    failed = True
                    print(f"Gibbs reactor outlet fraction for {key} differs from the reference")
            if not math.isclose(A["units"]["R-1"]["duty"]["value"], B["units"]["R-1"]["duty"]["value"], rel_tol=0.05):
                failed = True
                print("Gibbs reactor duty differs from the reference by more than 5%")
        if title in (CORRELATED_GAS_EQUILIBRIUM, CORRELATED_IDEAL_EQUILIBRIUM):
            for key, tolerance in (("extent_1", 0.02), ("equilibrium_constant_1", 1e-6)):
                actual, reference = (result["units"]["R"][key]["value"] for result in (A, B))
                if not math.isclose(actual, reference, rel_tol=tolerance):
                    failed = True
                    print(f"user gas correlation {key} differs from reference: {actual} vs {reference}")
            for label, results in (("DWSIM", A), ("reference", B)):
                outlet = results["streams"]["S2"]
                extent = results["units"]["R"]["extent_1"]["value"]
                if not (math.isclose(outlet["temperature"]["value"], 475, rel_tol=0, abs_tol=0.05)
                        and math.isclose(outlet["pressure"]["value"], 190000, rel_tol=0, abs_tol=1)
                        and math.isclose(outlet["molar_flow"]["value"], 10 - 0.5 * extent, rel_tol=1e-3)
                        and 0 < extent < 2):
                    failed = True
                    print(f"{label} custom equilibrium case failed its outlet specification or molar balance")
                if title == CORRELATED_IDEAL_EQUILIBRIUM:
                    co, o2, co2 = (outlet["mole_fractions"][key] for key in ("co", "o2", "co2"))
                    quotient = co2 / (co * math.sqrt(o2 * outlet["pressure"]["value"] / 100000.0))
                    k = results["units"]["R"]["equilibrium_constant_1"]["value"]
                    if not math.isclose(quotient, k, rel_tol=1e-3):
                        failed = True
                        print(f"{label} ideal gas equilibrium quotient {quotient} differs from K {k}")
        if title in shift_thermal_specs:
            duty = shift_thermal_specs[title].get("duty")
            for label, results in (("DWSIM", A), ("reference", B)):
                outlet = results["streams"]["S2"]
                thermal_ok = (math.isclose(results["units"]["R-1"]["duty"]["value"], duty["value"],
                                           rel_tol=1e-3, abs_tol=1e-4) if duty is not None
                              else math.isclose(outlet["temperature"]["value"], 623.15, rel_tol=0, abs_tol=0.05))
                if not (thermal_ok
                        and math.isclose(outlet["pressure"]["value"], 2.4e6, rel_tol=0, abs_tol=1)
                        and math.isclose(outlet["molar_flow"]["value"], 100, rel_tol=1e-3)
                        and outlet["vapor_fraction"]["value"] >= 0.99):
                    failed = True
                    print(f"{label} water-gas shift failed the outlet specification or overall molar balance")
            for key in ("extent_1",) if duty is not None else ("extent_1", "duty"):
                actual, reference = (result["units"]["R-1"][key]["value"] for result in (A, B))
                if not math.isclose(actual, reference, rel_tol=0.05):
                    failed = True
                    print(f"water-gas shift {key} differs by more than 5%: {actual} vs {reference}")
            if duty is not None and not math.isclose(A["streams"]["S2"]["temperature"]["value"],
                                                     B["streams"]["S2"]["temperature"]["value"], rel_tol=0, abs_tol=3.0):
                failed = True
                print(f"{title} outlet temperatures differ by more than 3 K")
        if title.endswith("conversion reactor"):
            specs = next(u["specs"] for u in d["units"] if u["id"] == "R")
            for label, results in (("DWSIM", A), ("reference", B)):
                outlet = results["streams"]["S2"]
                reactor = results["units"]["R"]
                matches_thermal_spec = (
                    math.isclose(reactor["duty"]["value"], specs["duty"]["value"], rel_tol=1e-3, abs_tol=0.01)
                    if "duty" in specs else math.isclose(outlet["temperature"]["value"],
                                                        specs["temperature"]["value"], rel_tol=0, abs_tol=0.05)
                )
                if not (math.isclose(outlet["molar_flow"]["value"], 9.855, rel_tol=1e-3)
                        and math.isclose(outlet["pressure"]["value"], 190000, rel_tol=0, abs_tol=1)
                        and math.isclose(reactor["extent_1"]["value"], 0.1, rel_tol=1e-3)
                        and math.isclose(reactor["extent_2"]["value"], 0.19, rel_tol=1e-3)
                        and matches_thermal_spec):
                    failed = True
                    print(f"{label} {title} failed its specifications or molar balance")
            if title.startswith("specified-temperature") and not math.isclose(
                A["units"]["R"]["duty"]["value"], B["units"]["R"]["duty"]["value"], rel_tol=0.02
            ):
                failed = True
                print("Specified-temperature reactor duties differ by more than 2%")
            if title.startswith(("heated", "cooled")) and not math.isclose(
                A["streams"]["S2"]["temperature"]["value"], B["streams"]["S2"]["temperature"]["value"],
                rel_tol=0, abs_tol=1.0,
            ):
                failed = True
                print(f"{title} outlet temperatures differ by more than 1 K")
        if title.startswith("flash drum (") and title != "flash drum (example)":
            specs = next(u["specs"] for u in d["units"] if u["id"] == "F-101")
            for label, results in (("DWSIM", A), ("reference", B)):
                streams = results["streams"]
                flash = results["units"]["F-101"]
                feed, vapour, liquid = (streams[s]["molar_flow"]["value"] for s in ("S1", "S2", "S3"))
                if not math.isclose(feed, vapour + liquid, rel_tol=1e-3):
                    failed = True
                    print(f"{label} flash balance failed: {feed}, {vapour}, {liquid}")
                pressure = streams["S2"]["pressure"]["value"]
                if "pressure_drop" in specs:
                    pressure = streams["S1"]["pressure"]["value"] - pressure
                pressure_key = "pressure_drop" if "pressure_drop" in specs else "pressure"
                if not math.isclose(pressure, specs[pressure_key]["value"], rel_tol=0.0, abs_tol=1.0):
                    failed = True
                    print(f"{label} flash {pressure_key} mismatch: {pressure}")
                for key, tolerance in (("temperature", 0.05), ("duty", 1500.0), ("vapor_fraction", 0.002)):
                    if key in specs and not math.isclose(flash[key]["value"], specs[key]["value"],
                                                         rel_tol=0.0, abs_tol=tolerance):
                        failed = True
                        print(f"{label} flash {key} mismatch: {flash[key]['value']} vs {specs[key]['value']}")
        if title.endswith("heat exchanger"):
            specs = next(u["specs"] for u in d["units"] if u["id"] == "HX")
            for label, results in (("DWSIM", A), ("reference", B)):
                hx = results["units"]["HX"]
                streams = results["streams"]
                for key in ("duty", "hot_outlet_temperature", "cold_outlet_temperature"):
                    if key not in specs:
                        continue
                    observed = hx[key]["value"]
                    requested = specs[key]["value"]
                    tolerance = {"rel_tol": 1e-3} if key == "duty" else {"rel_tol": 0.0, "abs_tol": 0.05}
                    if not math.isclose(observed, requested, **tolerance):
                        failed = True
                        print(f"{label} heat exchanger {key} mismatch: {observed} vs {requested}")
                for side, inlet, outlet in (("hot", "H1", "H2"), ("cold", "C1", "C2")):
                    drop = streams[inlet]["pressure"]["value"] - streams[outlet]["pressure"]["value"]
                    if not math.isclose(drop, specs[f"{side}_pressure_drop"]["value"], abs_tol=1.0):
                        failed = True
                        print(f"{label} heat exchanger {side} pressure drop mismatch: {drop}")
                requested_ua = specs["ua"]["value"] if "ua" in specs else None
                if "u_overall" in specs:
                    requested_ua = specs["u_overall"]["value"] * specs["area"]["value"]
                    prior_duty = direct_ua_duties.get(label)
                    if prior_duty is None or not math.isclose(hx["duty"]["value"], prior_duty, rel_tol=1e-3):
                        failed = True
                        print(f"{label} U-and-area duty differs from the equivalent direct-UA case")
                if "ua" in specs:
                    direct_ua_duties[label] = hx["duty"]["value"]
                if requested_ua is not None:
                    hot_in, hot_out = (streams[s]["temperature"]["value"] for s in ("H1", "H2"))
                    cold_in, cold_out = (streams[s]["temperature"]["value"] for s in ("C1", "C2"))
                    first, second = hot_in - cold_out, hot_out - cold_in
                    if min(first, second) <= 0:
                        failed = True
                        print(f"{label} heat exchanger crossed temperatures")
                    else:
                        lmtd = (first if math.isclose(first, second)
                                else (first - second) / math.log(first / second))
                        actual_ua = hx["duty"]["value"] / lmtd
                        if not math.isclose(actual_ua, requested_ua, rel_tol=0.01):
                            failed = True
                            print(f"{label} liquid exchanger UA mismatch: {actual_ua}")
        if title.startswith("methanol–water flash"):
            for label, results in (("DWSIM", A), ("reference", B)):
                flows = results["streams"]
                feed, vapour, liquid = (flows[s]["molar_flow"]["value"] for s in ("F1", "V1", "L1"))
                if min(vapour, liquid) <= 0 or not math.isclose(feed, vapour + liquid, rel_tol=1e-3):
                    failed = True
                    print(f"{label} two-phase flash balance failed: {feed}, {vapour}, {liquid}")
        if title == "mixer–splitter recycle":
            for label, results in (("DWSIM", A), ("reference", B)):
                feed = results["streams"]["F1"]["molar_flow"]["value"]
                recycle = results["streams"]["R1"]["molar_flow"]["value"]
                product = results["streams"]["P1"]["molar_flow"]["value"]
                # For a split fraction of 1/4, R = (F + R)/4 and P = F.
                if not (math.isclose(recycle, feed / 3, rel_tol=1e-3)
                        and math.isclose(product, feed, rel_tol=1e-3)):
                    failed = True
                    print(f"{label} recycle mass balance failed: feed={feed}, "
                          f"recycle={recycle}, product={product}")
        print(f"{'stream':<8}{'quantity':<16}{'DWSIM':>14}{'reference':>14}{'rel. diff':>11}")
        worst = 0.0
        for sid, sa in A["streams"].items():
            sb = B["streams"][sid]
            rows = [(k, sa[k]["value"], sb[k]["value"])
                    for k in ("temperature", "pressure", "molar_flow", "vapor_fraction")
                    if k in sa and k in sb]
            rows += [(f"x {c}", sa["mole_fractions"][c], sb["mole_fractions"][c])
                     for c in sa.get("mole_fractions", {}) if c in sb.get("mole_fractions", {})]
            for k, va, vb in rows:
                r = rel(va, vb) if k not in ("vapor_fraction",) else abs(va - vb)
                worst = max(worst, r if k != "vapor_fraction" else 0.0)
                print(f"{sid:<8}{k:<16}{va:>14.5g}{vb:>14.5g}{r:>11.2e}")
        for uid, ua in A["units"].items():
            for k, qa in ua.items():
                qb = B["units"].get(uid, {}).get(k)
                if qb is None or k in ("temperature", "pressure"):
                    continue
                print(f"{uid:<8}{k:<16}{qa['value']:>14.5g}{qb['value']:>14.5g}"
                      f"{rel(qa['value'], qb['value']):>11.2e}")
        print(f"largest relative stream difference (T, P, F, x): {worst:.2e}")
    if dw.client is not None:
        failed = not check_conversion_reactor(dw.client) or failed
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
