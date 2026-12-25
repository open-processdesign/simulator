"""Two other programs and the engine against measurements (T537).

Agreement between simulators says nothing about who is right. Where measurements exist at the conditions of a recorded result, all of them are
held against the measurement here: the gases that CHEMCAD dissolves in the separators of the HDA plant, and the vapour–liquid equilibria
behind the drums of DWSIM.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine import runtime
from opd_engine.adapters.henry import henry
from opd_engine.adapters.reference import _Thermo
from opd_engine.compare_table import compare, read_table
from opd_engine.models import load

ROOT = Path(__file__).resolve().parents[2]
CAS = {"hydrogen": "1333-74-0", "methane": "74-82-8", "benzene": "71-43-2", "toluene": "108-88-3", "biphenyl": "92-52-4",
       "methanol": "67-56-1", "water": "7732-18-5"}
MOLAR_MASS = {"hydrogen": 2.01588e-3, "methane": 16.0425e-3, "benzene": 78.1118e-3, "toluene": 92.1384e-3, "biphenyl": 154.2078e-3}  # kg/mol
TABLE = read_table((ROOT / "validation" / "programs" / "hda-chemcad.csv").read_text(encoding="utf-8"))
STREAMS = TABLE["streams"]


def thermo(package, ids, parameters=()):
    return _Thermo(load({"format": "opd-flowsheet", "version": "0.1", "name": "t", "units": [], "streams": [],
                         "components": [{"id": c, "name": c, "cas": CAS[c]} for c in ids],
                         "thermo": {"package": package, "binary_parameters": [
                             {"i": i, "j": j, "name": name, "value": value, "source": "user"} for i, j, name, value in parameters]}}))


def test_chemcad_table_with_the_kij_of_hydrogen():
    """With the engine's k_ij of hydrogen with benzene (measured) and toluene (E-PPR78) the table is met; with zero for them too, hydrogen in S25 was 72 % too high."""
    solved = runtime.simulate(json.loads((ROOT / "examples" / "hda-chemcad-validation.opd.json").read_text(encoding="utf-8")))["document"]
    found = compare(solved, TABLE)
    assert found["same_problem"]
    flows = [r for r in found["rows"] if r["quantity"].startswith("mass_flow.") and not r["input"]]
    outside = {(r["stream"], r["quantity"]) for r in flows if r["status"] != "pass"}
    assert len(flows) == 110 and len(outside) <= 6
    assert not outside & {(f"S{k}", f"mass_flow.{c}") for k in (6, 9, 10, 11, 12, 18, 19) for c in ("methane", "benzene", "toluene", "biphenyl")}


def moles(stream):
    n = {c: STREAMS[stream][f"mass_flow.{c}"] / m for c, m in MOLAR_MASS.items()}
    return {c: v / sum(n.values()) for c, v in n.items()}, sum(n.values())


# Vapour and liquid of the drums at 31.8 and 2 bar; what CHEMCAD and the engine give for the dissolved gas, divided by the measured solubility,
# minus 1. The effect of 31.8 bar on the fugacity of the liquid, a few per cent, is left out. Hydrogen at 2 bar is printed with two digits only.
@pytest.mark.parametrize("vapor, liquid, gas, chemcad, engine", [
    ("S12", "S11", "hydrogen", 0.07, 0.10), ("S12", "S11", "methane", 0.35, -0.06), ("S17", "S19", "methane", 0.39, -0.03), ("S25", "S20", "methane", 0.35, -0.04)])
def test_gases_dissolved_in_the_hda_separators(vapor, liquid, gas, chemcad, engine):
    ids = list(MOLAR_MASS)
    (y, up), (x, down) = moles(vapor), moles(liquid)
    T, P = STREAMS[liquid]["temperature"], STREAMS[liquid]["pressure"]
    state = thermo("SRK", ids).flash_raw([(y[c] * up + x[c] * down) / (up + down) for c in ids], T=T, P=P)
    k = ids.index(gas)
    # Henry's constant in a mixture of two similar solvents: ln H is the mean of the logarithms (ideal mixture of the solvents).
    share = x["benzene"] / (x["benzene"] + x["toluene"])
    log_h = [a + b / T + c * math.log(T) + d * T for a, b, c, d in (henry(CAS[gas], CAS[s]).coefficients for s in ("benzene", "toluene"))]
    h = math.exp(share * log_h[0] + (1 - share) * log_h[1])
    assert x[gas] / (y[gas] * P * state.gas.phis()[k] / h) - 1 == pytest.approx(chemcad, abs=0.03)
    assert state.liquid0.zs[k] / (state.gas.zs[k] * P * state.gas.phis()[k] / h) - 1 == pytest.approx(engine, abs=0.03)


# x, T in K and y of the first component at 101.33 kPa. Methanol and water: Gmehling and Onken, DECHEMA vol. 1, p. 60; toluene and benzene:
# J. Chem. Eng. Data, doi 10.1021/acs.jced.6b00733. The parameters are those that DWSIM 10.3.0 takes from ChemSep; with them the engine
# gives what DWSIM printed (test_val_plants.py).
DWSIM = {"NRTL": [("methanol", "water", "nrtl_b", -95.13), ("water", "methanol", "nrtl_b", 398.95), ("methanol", "water", "nrtl_alpha", 0.2999)],
         "PR": [("toluene", "benzene", "kij", 0.0)]}


@pytest.mark.parametrize("program", ["DWSIM", "engine"])
@pytest.mark.parametrize("package, pair, x, T, y", [
    ("NRTL", ("methanol", "water"), 0.129, 358.55, 0.488), ("NRTL", ("methanol", "water"), 0.268, 352.25, 0.648),
    ("NRTL", ("methanol", "water"), 0.502, 346.35, 0.785), ("NRTL", ("methanol", "water"), 0.790, 341.25, 0.910),
    ("PR", ("toluene", "benzene"), 0.196, 357.37, 0.090), ("PR", ("toluene", "benzene"), 0.457, 364.05, 0.253),
    ("PR", ("toluene", "benzene"), 0.707, 372.00, 0.503), ("PR", ("toluene", "benzene"), 0.866, 377.99, 0.735)])
def test_equilibria_behind_the_drums_of_dwsim(program, package, pair, x, T, y):
    state = thermo(package, pair, DWSIM[package] if program == "DWSIM" else ()).flash_raw([x, 1 - x], P=101330.0, VF=0.0)
    assert state.T == pytest.approx(T, abs=0.6) and state.gas.zs[0] == pytest.approx(y, abs=0.015)
