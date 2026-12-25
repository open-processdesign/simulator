"""Interaction parameters and Henry's constants against data that no fit in this repository used (T608–T616).

IUPAC: critical evaluations of the Solubility Data Series, volumes 5/6 (hydrogen), 7 (oxygen), 10 (nitrogen), 24 (propane, butanes)
and 27/28 (methane), https://srdata.nist.gov/solubility: mole fraction of the gas at a partial pressure of 101.325 kPa.
Activity coefficients: `data/activity_coefficients.csv`, from articles of the NIST ThermoML archive (doi 10.18434/mds2-2422) that
measured them directly, nearly all at infinite dilution. The parameters come from boiling points and vapour compositions in other articles.
feos: version 0.12.0 (MIT or Apache-2.0), run outside this repository on 25 December 2026 with the parameters of `data/saft.py`.

Limits: 10 % for gas solubilities (the laboratories that IUPAC compares differ by 1 to 10 %), a factor of 1.5 for activity coefficients
at infinite dilution, where a model fitted to whole curves has to extrapolate. What lies outside is listed with its size.
"""

import csv
import math
import re
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from chemicals import Tc
from test_vle_data import document
from thermo import VaporPressure

from opd_engine.adapters import cubic_kij, saft, vle_data
from opd_engine.adapters.henry import henry
from opd_engine.adapters.reference import _Thermo, binary_parameter_table
from opd_engine.data import henry_solvents, nrtl_temperature

ATM = 101325.0
CAS = {"hydrogen": "1333-74-0", "nitrogen": "7727-37-9", "oxygen": "7782-44-7", "methane": "74-82-8", "propane": "74-98-6", "butane": "106-97-8",
       "isobutane": "75-28-5", "benzene": "71-43-2", "toluene": "108-88-3", "m-xylene": "108-38-3", "ethylbenzene": "100-41-4", "cyclohexane": "110-82-7",
       "hexane": "110-54-3", "heptane": "142-82-5", "decane": "124-18-5", "methanol": "67-56-1", "ethanol": "64-17-5", "water": "7732-18-5",
       "acetone": "67-64-1", "limonene": "5989-27-5", "acrylonitrile": "107-13-1", "formaldehyde": "50-00-0", "ethylene glycol": "107-21-1"}

# gas, solvent, K, mole fraction at a partial pressure of 1 atm (IUPAC)
SOLUBILITY = [
    ("hydrogen", "benzene", 298.15, 2.591e-4), ("hydrogen", "benzene", 323.15, 3.200e-4), ("hydrogen", "toluene", 258.15, 2.31e-4),
    ("hydrogen", "toluene", 298.15, 3.15e-4), ("hydrogen", "cyclohexane", 293.15, 4.00e-4), ("hydrogen", "cyclohexane", 308.15, 4.43e-4),
    ("hydrogen", "hexane", 298.15, 6.63e-4), ("hydrogen", "methanol", 253.15, 1.26e-4), ("hydrogen", "methanol", 298.15, 1.61e-4),
    ("oxygen", "benzene", 283.15, 7.88e-4), ("oxygen", "benzene", 298.15, 8.10e-4), ("oxygen", "benzene", 343.15, 9.05e-4),
    ("nitrogen", "benzene", 283.15, 4.08e-4), ("nitrogen", "benzene", 298.15, 4.45e-4), ("nitrogen", "benzene", 333.15, 5.30e-4),
    ("nitrogen", "toluene", 298.15, 5.41e-4), ("nitrogen", "heptane", 298.15, 1.35e-3), ("nitrogen", "decane", 298.15, 1.213e-3),
    ("methane", "benzene", 298.15, 2.087e-3), ("methane", "benzene", 323.15, 2.008e-3), ("methane", "methanol", 283.15, 9.39e-4),
    ("methane", "methanol", 298.15, 8.68e-4), ("propane", "benzene", 298.15, 0.0573), ("propane", "toluene", 298.15, 0.065),
    ("propane", "m-xylene", 298.15, 0.0731), ("propane", "ethylbenzene", 298.15, 0.0724), ("propane", "cyclohexane", 298.15, 0.0910),
    ("propane", "methanol", 298.15, 0.0123), ("butane", "methanol", 298.15, 0.0413), ("isobutane", "methanol", 298.15, 0.0263),
]
GAS_LIMIT = 0.10
# Outside the limit, calculated/measured − 1. Henry's constants: hydrogen in toluene below the 293 K of its data; hydrogen and methane in
# methanol, where the articles of the archive and the older laboratories that IUPAC prefers disagree.
HENRY_OUTSIDE = {
    ("hydrogen", "toluene", 258.15): -0.198, ("hydrogen", "methanol", 253.15): -0.142, ("nitrogen", "decane", 298.15): 0.109,
    ("methane", "methanol", 283.15): 0.149, ("methane", "methanol", 298.15): 0.252,
}
# Equations of state: ChemSep's k_ij of nitrogen with heptane and decane and of propane with benzene, estimates from groups (E-PPR78) for
# hydrogen in hexane and nitrogen in toluene, and PC-SAFT's published k_ij of methane and propane with benzene. The cubic equations know no
# hydrogen bonds: one k_ij cannot serve a trace of alkane in methanol and the whole range (zero would give -34 to +15 % here, but is worse in general).
SOLUBILITY_OUTSIDE = {
    ("PR", "hydrogen", "hexane", 298.15): 0.261, ("PR", "nitrogen", "toluene", 298.15): 0.194, ("PR", "nitrogen", "decane", 298.15): 0.354,
    ("PR", "propane", "benzene", 298.15): 0.214,
    ("SRK", "hydrogen", "toluene", 298.15): 0.117, ("SRK", "hydrogen", "hexane", 298.15): 0.319, ("SRK", "nitrogen", "toluene", 298.15): 0.216,
    ("SRK", "nitrogen", "heptane", 298.15): 0.110, ("SRK", "nitrogen", "decane", 298.15): 0.373, ("SRK", "propane", "benzene", 298.15): 0.188,
    ("SRK", "propane", "ethylbenzene", 298.15): -0.112,
    ("PR", "propane", "methanol", 298.15): -0.47, ("PR", "butane", "methanol", 298.15): -0.71, ("PR", "isobutane", "methanol", 298.15): -0.59,
    ("SRK", "propane", "methanol", 298.15): -0.48, ("SRK", "butane", "methanol", 298.15): -0.71, ("SRK", "isobutane", "methanol", 298.15): -0.59,
    ("PCSAFT", "methane", "benzene", 298.15): 0.158, ("PCSAFT", "methane", "benzene", 323.15): 0.143, ("PCSAFT", "propane", "benzene", 298.15): 0.104,
    ("PCSAFT", "butane", "methanol", 298.15): -0.191, ("CPA", "propane", "methanol", 298.15): -0.384,
}


def interaction(package, gas, solvent):
    """(k_ij, source, reference) or None."""
    pair = CAS[gas], CAS[solvent]
    return saft.interaction(package, *pair) if package in saft.PACKAGES else cubic_kij.kij(package, *pair)


def solubility(package, gas, solvent, T):
    """x of the gas at a partial pressure of 1 atm, from a flash slightly above that pressure."""
    P = ATM + VaporPressure(CASRN=CAS[solvent])(T)
    state = _Thermo(document(package, CAS[gas], CAS[solvent])).flash_raw([0.5, 0.5], T=T, P=P)
    return state.liquid0.zs[0] * ATM / (state.gas.zs[0] * P)


# CPA is SRK for pairs that do not bond, so only its methanol is new.
GASES = [(package, *row) for package in ("PR", "SRK", "PCSAFT", "CPA") for row in SOLUBILITY
         if (package != "CPA" or row[1] == "methanol") and interaction(package, *row[:2])]


@pytest.mark.parametrize("package, gas, solvent, T, x", GASES, ids=lambda v: str(v) if isinstance(v, str) else f"{v:g}")
def test_gas_solubility(package, gas, solvent, T, x):
    deviation = solubility(package, gas, solvent, T) / x - 1
    known = SOLUBILITY_OUTSIDE.get((package, gas, solvent, T))
    assert abs(deviation) <= GAS_LIMIT if known is None else deviation == pytest.approx(known, abs=0.01)


@pytest.mark.parametrize("gas, solvent, T, x", SOLUBILITY, ids=lambda v: str(v) if isinstance(v, str) else f"{v:g}")
def test_henrys_constant(gas, solvent, T, x):
    """Pairs whose reference names IUPAC rest on these values; there the test checks the way from x at 1 atm to H in Pa."""
    a, b, c, d = henry(CAS[gas], CAS[solvent]).coefficients
    deviation = ATM / math.exp(a + b / T + c * math.log(T) + d * T) / x - 1
    limit = 0.05 if "IUPAC" in henry(CAS[gas], CAS[solvent]).reference else GAS_LIMIT
    known = HENRY_OUTSIDE.get((gas, solvent, T))
    assert abs(deviation) <= limit if known is None else deviation == pytest.approx(known, abs=0.01)


# ------------------------------------------------------------------ PC-SAFT and CPA against feos
# components, mole fraction of the first, K, Pa, phase, k_ij: molar volume (m³/mol), ln φ of both
FEOS = {
    "PCSAFT": [
        ("methane", "benzene", 0.1, 320.0, 5e6, "liquid", 0.0243, 8.7906982e-05, 2.1619930, -4.8860332),
        ("methanol", "hexane", 0.4, 350.0, 1e6, "liquid", 0.0601, 1.0400632e-04, -1.1045728, -1.6518255),
        ("methanol", "hexane", 0.4, 450.0, 1e6, "gas", 0.0601, 3.3284979e-03, -0.0384748, -0.1517505),
        ("ethanol", "water", 0.3, 340.0, 1e6, "liquid", 0.0, 3.0283516e-05, -2.3926475, -3.4328376),
        ("acetone", "benzene", 0.5, 330.0, 1e6, "liquid", -0.01, 8.5746784e-05, -2.2119430, -2.9166896),
        ("acetone", "benzene", 0.5, 450.0, 5e5, "gas", -0.01, 7.0320684e-03, -0.0519462, -0.0660543),
        ("acetone", "water", 0.3, 340.0, 1e6, "liquid", 0.0, 3.4896088e-05, -1.2499156, -3.3994528),
    ],
    "CPA": [
        ("methanol", "hexane", 0.4, 350.0, 1e6, "liquid", 0.0278, 1.1556314e-04, -1.0754818, -1.6426776),
        ("methanol", "propane", 0.4, 450.0, 1e6, "gas", 0.0601, 3.5646719e-03, -0.0794736, -0.0253550),
        ("ethanol", "water", 0.3, 340.0, 1e6, "liquid", -0.0542, 3.1626505e-05, -2.3182549, -3.4326443),
        ("acetone", "water", 0.3, 340.0, 1e6, "liquid", -0.2202, 4.2466905e-05, -1.0363776, -3.3781079),
    ],
}


@pytest.mark.parametrize("package, state", [(p, s) for p, states in FEOS.items() for s in states], ids=lambda v: v if isinstance(v, str) else f"{v[0]} {v[1]} {v[5]}")
def test_association_models_give_what_feos_gives(package, state):
    """Bonds of a component with itself, between two components and with one that only accepts them; dipoles; the published cross parameters."""
    first, second, x, T, P, phase, kij, volume, *lnphis = state
    own = [{"i": "c0", "j": "c1", "name": "kij", "value": kij, "source": "literature"}]
    found = getattr(_Thermo(document(package, CAS[first], CAS[second], parameters=own)).flasher, phase).to(T=T, P=P, zs=[x, 1 - x])
    assert found.V() == pytest.approx(volume, rel=1e-6)
    assert found.lnphis() == pytest.approx(lnphis, abs=1e-6)


# ------------------------------------------------------------------ activity coefficients at infinite dilution
FACTOR = 1.5
MODELS = {"NRTL": "NRTL", "WILSON": "Wilson", "UNIQUAC": "UNIQUAC", "UNIFAC": None, "UNIFAC_DORTMUND": None}
with (Path(__file__).parent / "data" / "activity_coefficients.csv").open(encoding="utf-8") as file:
    ACTIVITY = list(csv.DictReader(file))


def deviation(package, row):
    """ln(calculated/measured)."""
    x = max(float(row["solute_mole_fraction"]), 1e-7)
    liquid = _Thermo(document(package, row["solute_cas"], row["solvent_cas"])).flasher.liquid.to(T=float(row["temperature_K"]), P=1e5, zs=[x, 1 - x])
    return math.log(liquid.gammas()[0] / float(row["activity_coefficient"]))


def name(row):
    return f"{row['solute']} in {row['solvent']} {row['temperature_K']}"


# ln(calculated/measured) of what lies outside the factor. Water: the models of ChemSep and UNIFAC exaggerate dilute alcohols and dioxane by
# up to 2.3 (UNIFAC with dioxane 3.6). Dimethyl sulfoxide with tetrachloroethylene: the fit rests on boiling points at 394 to 445 K, the measurement on 298 K.
# Isopropanol in 1-methyl-2-pyrrolidinone and glycerol with ethanol are estimates. Hexane in N-methylformamide splits into two liquids,
# which Wilson cannot describe; its parameters are missing, with a warning.
ACTIVITY_OUTSIDE = {
    "NRTL": {
        "ethylbenzene in 1-hexanol 323.15": -0.88, "methylcyclohexane in 2-methoxyethanol 298": -0.69, "diethylamine in methanol 298.15": -0.51,
        "cyclohexane in 2-methoxyethanol 298": 0.56, "1-hexanol in ethylbenzene 409.15": -0.46, "1,4-dioxane in water 288.15": 0.42,
        "tetrachloroethylene in dimethyl sulfoxide 298": -1.25, "2-chloro-2-methylpropane in heptane 298.15": 0.43, "ethanol in glycerol 333.15": -0.45,
        "ethanol in water 303.15": 0.54, "ethanol in water 298.15": 0.67, "isopropanol in 1-methyl-2-pyrrolidinone 363.2": -1.52,
        "1-propanol in water 298.1": 0.56, "1-butanol in heptane 313.15": -0.57, "benzene in 4-formylmorpholine 363.2": -0.43,
        "1-methyl-2-pyrrolidinone in water 343.15": -0.98, "o-xylene in n-methylformamide 298.15": 0.46,
    },
    "WILSON": {
        "ethylbenzene in 1-hexanol 323.15": -0.85, "methylcyclohexane in 2-methoxyethanol 298": -0.72, "toluene in amyl acetate 298.15": -0.42,
        "hexane in n-methylformamide 298.15": -3.65, "1-hexanol in ethylbenzene 409.15": -0.45, "tetrachloroethylene in dimethyl sulfoxide 298": -1.35,
        "ethyl acetate in dimethyl sulfoxide 298.15": -0.87, "2-chloro-2-methylpropane in heptane 298.15": 0.43,
        "ethanol in water 298.15": 0.46, "methanol in water 313.15": 0.47,
        "isopropanol in 1-methyl-2-pyrrolidinone 363.2": -1.65, "1-propanol in water 303.15": 0.54, "1-propanol in water 298.1": 0.71,
        "1-butanol in heptane 313.15": -0.51, "tert-butanol in water 353.15": 0.43, "1-methyl-2-pyrrolidinone in water 343.15": -0.88,
    },
    "UNIQUAC": {
        "ethylbenzene in 1-hexanol 323.15": -1.07, "methylcyclohexane in 2-methoxyethanol 298": -0.86,
        "cyclohexene in 2-methoxyethanol 298": -0.41, "1-hexanol in ethylbenzene 409.15": -0.42, "tetrachloroethylene in dimethyl sulfoxide 298": -1.44,
        "ethyl acetate in dimethyl sulfoxide 298.15": -0.99, "2-chloro-2-methylpropane in heptane 298.15": 0.43,
        "ethanol in water 298.15": 0.45, "isopropanol in 1-methyl-2-pyrrolidinone 363.2": -1.61, "1-propanol in water 298.1": 0.46,
        "1-butanol in heptane 313.15": -0.89,
    },
    "UNIFAC": {
        "butane in 1-propanol 320.05": -0.44, "butane in 1-butanol 330": -0.47, "methylcyclohexane in 2-methoxyethanol 298": -0.65,
        "hexane in n-methylformamide 298.15": 1.17, "cyclohexane in 2-methoxyethanol 298": -0.64, "1-hexanol in ethylbenzene 409.15": 0.41,
        "1,4-dioxane in water 288.15": 1.28, "ethanol in glycerol 333.15": -1.31, "ethanol in water 303.15": 0.60, "ethanol in water 298.15": 0.70,
        "ethanol in water 303.25": 0.41, "isopropanol in 1-methyl-2-pyrrolidinone 363.2": -0.66, "1-butanol in ethylbenzene 398.15": 0.51,
        "1-butanol in heptane 313.15": -0.48, "propane in 1-propanol 320.03": -0.66, "isobutane in isopropanol 330": -0.41,
        "isobutane in 1-propanol 320": -0.49, "isobutane in 2-butanol 330": -0.45, "tert-butanol in water 353.15": 0.44,
        "1-methyl-2-pyrrolidinone in water 343.15": 0.47,
    },
    "UNIFAC_DORTMUND": {
        "ethylbenzene in 2-methoxyethanol 298": 0.46, "ethylbenzene in 4-formylmorpholine 363.2": 0.46, "diethylamine in methanol 298.15": -1.43,
        "tetrachloroethylene in dimethyl sulfoxide 298": -1.54, "ethanol in glycerol 333.15": -0.84, "methanol in diethylamine 298.15": -0.53,
        "methanol in tert-butylamine 298.15": 0.57, "isopropanol in 1-methyl-2-pyrrolidinone 363.2": -0.51, "tert-butylamine in methanol 298.15": 0.68,
        "ethylene carbonate in methanol 343.15": 0.56,
    },
}
NO_GROUPS = {("UNIQUAC", "methanol in tert-butylamine 298.15"), ("UNIQUAC", "tert-butylamine in methanol 298.15"),
             ("UNIFAC", "methanol in tert-butylamine 298.15"), ("UNIFAC", "tert-butylamine in methanol 298.15")}
DILUTE = [(package, row) for package in MODELS for row in ACTIVITY if (package, name(row)) not in NO_GROUPS]


@pytest.mark.parametrize("package, row", DILUTE, ids=lambda v: v if isinstance(v, str) else name(v))
def test_activity_coefficient_at_infinite_dilution(package, row):
    found, known = deviation(package, row), ACTIVITY_OUTSIDE[package].get(name(row))
    assert abs(found) <= math.log(FACTOR) if known is None else found == pytest.approx(known, abs=0.03)


def test_no_article_of_the_comparison_took_part_in_a_fit():
    articles, wide = vle_data._articles(), nrtl_temperature.ARTICLES.splitlines()
    for row in ACTIVITY:
        pair = tuple(sorted((row["solute_cas"], row["solvent_cas"])))
        used = {articles[int(k)] for key, rest in vle_data._rows().items() if key[:2] == pair for k in rest.split("|")[1].split()}
        used |= {wide[int(k)] for line in nrtl_temperature.ROWS.splitlines() if line.startswith(" ".join(pair) + "|") for k in line.split("|")[2].split()}
        assert row["doi"] not in used


# ------------------------------------------------------------------ sources, ranges and equations of the tables
KIJ_SOURCES = {  # measured, estimated and missing pairs
    "PR": [("nitrogen", "benzene", "database", "NIST ThermoML, 293–313 K"), ("propane", "toluene", "estimated", "E-PPR78"), ("formaldehyde", "water", "missing", None)],
    "SRK": [("nitrogen", "benzene", "database", "NIST ThermoML, 293–313 K"), ("propane", "toluene", "estimated", "E-PPR78"), ("formaldehyde", "water", "missing", None)],
    "PCSAFT": [("methane", "benzene", "database", "Rehner et al. 2023"), ("acetone", "water", "database", "Rehner et al. 2023"), ("hydrogen", "hexane", "missing", None)],
    "CPA": [("methanol", "hexane", "database", "Kontogeorgis et al."), ("acetone", "water", "estimated", "Henry 25 °C"), ("methane", "methanol", "missing", None)],
}


@pytest.mark.parametrize("package", KIJ_SOURCES)
def test_kij_names_its_source(package):
    for first, second, source, reference in KIJ_SOURCES[package]:
        for pair in ((first, second), (second, first)):
            (row,) = binary_parameter_table(document(package, *(CAS[n] for n in pair)))
            assert row["source"] == source and (row["value"] == 0.0) == (source == "missing" or package == "PCSAFT" and "acetone" in pair)
            assert row.get("reference", "").startswith(reference) if reference else "reference" not in row
        own = [{"i": "c1", "j": "c0", "name": "kij", "value": v, "source": "user"} for v in (0.5, 0.07)]  # typed twice: the last one counts
        assert binary_parameter_table(document(package, CAS[first], CAS[second], parameters=own)) == [
            {"i": "c0", "j": "c1", "name": "kij", "value": 0.07, "source": "user"}]


def test_a_missing_kij_is_a_warning():
    for package in KIJ_SOURCES:
        codes = {source: {i.code for i in _Thermo(document(package, CAS[a], CAS[b])).issues} for a, b, source, _ in KIJ_SOURCES[package]}
        assert "missing_binary_parameter" in codes["missing"] and "missing_binary_parameter" not in codes["database"]


@pytest.mark.parametrize("package, name", [("NRTL", "nrtl_b"), ("WILSON", "wilson_b"), ("UNIQUAC", "uniquac_b")])
def test_activity_parameters_name_their_source(package, name):
    def rows(first, second, own=()):
        return {(r["i"], r["j"]): r for r in binary_parameter_table(document(package, CAS[first], CAS[second], parameters=own)) if r["name"] == name}

    measured, estimated = rows("ethylene glycol", "ethanol"), rows("limonene", "acrylonitrile")
    assert {r["source"] for r in measured.values()} == {"database"} and all(re.match(r"NIST ThermoML, \d+–\d+ K, doi 10\.", r["reference"]) for r in measured.values())
    assert {(r["source"], r["reference"]) for r in estimated.values()} <= {("estimated", "UNIFAC"), ("estimated", "Dortmund UNIFAC 2.0"), ("estimated", "UNIFAC 2.0")}
    own = [{"i": "c0", "j": "c1", "name": name, "value": v, "source": "user"} for v in (999.0, 123.0)]
    mixed = rows("ethylene glycol", "ethanol", own)
    # The other direction stays measured; NRTL takes its value from the fit without a_ij, because the typed one means b/T alone.
    other = vle_data.activity({"NRTL": "NRTL", "WILSON": "Wilson", "UNIQUAC": "UNIQUAC"}[package], CAS["ethylene glycol"], CAS["ethanol"], wide=False).b[1]
    assert (mixed["c0", "c1"]["value"], mixed["c0", "c1"]["source"]) == (123.0, "user")
    assert (mixed["c1", "c0"]["value"], mixed["c1", "c0"]["source"]) == (other, "database")
    unknown = document(package, "7439-97-6", CAS["water"])  # mercury has neither groups nor measurements
    if package == "UNIQUAC":
        with pytest.raises(ValueError, match="no UNIQUAC r/q"):
            _Thermo(unknown)
    else:
        assert "missing_binary_parameter" in {i.code for i in _Thermo(unknown).issues}


# Smallest number of pairs in the table: the archive gave these many on 24 December 2026.
@pytest.mark.parametrize("model, pairs", [("PR", 1300), ("SRK", 1300), ("NRTL", 1100), ("Wilson", 1100), ("UNIQUAC", 1100), ("PCSAFT", 100), ("CPA", 250)])
def test_every_fitted_value_can_be_traced(model, pairs):
    """Range and articles of each row; none rests on an article that other laboratories contradict (D790)."""
    rows = {pair[:2]: row.split("|") for pair, row in ((k, v) for k, v in vle_data._rows().items() if k[2] == model)}
    articles = vle_data._articles()
    assert len(rows) >= pairs and len(set(articles)) == len(articles)
    for pair, (numbers, used) in rows.items():
        points, low, high, dP, dy = map(float, numbers.split()[-5:])
        assert points >= 3 and 60 < low <= high < 1000 and 0 <= dP <= 15 and 0 <= dy <= 15, pair
        assert used and all(re.fullmatch(r"10\.\d{4,5}/\S+", articles[int(k)]) for k in used.split())
    contradicted = [("106-42-3", "123-39-7"), ("108-38-3", "123-39-7"), ("123-39-7", "95-47-6"), ("67-68-5", "78-93-3"), ("67-63-0", "872-50-4")]
    assert not rows.keys() & set(contradicted)
    assert not any(" ".join(pair) in nrtl_temperature.ROWS for pair in contradicted)


def test_henrys_constants_can_be_traced():
    for line in henry_solvents.ROWS.splitlines():
        pair, numbers, sources = line.split("|")
        solvent = pair.split()[1]
        low, high = map(float, numbers.split()[4:6])
        assert low <= high <= 0.85 * Tc(solvent) + 1 and all(re.fullmatch(r"10\.\d{4,5}/\S+|IUPAC-[\d/]+", s) for s in sources.split())
    reference = henry(CAS["butane"], CAS["methanol"]).reference
    assert reference == "IUPAC Solubility Data Series 24 and NIST ThermoML, 298–432 K, doi 10.1016/j.fluid.2005.12.001"
    assert henry(CAS["hydrogen"], CAS["hexane"]).reference == "IUPAC Solubility Data Series 5/6, 213–298 K"
    assert henry(CAS["nitrogen"], CAS["acrylonitrile"]) is None  # neither data nor k_ij


def test_wilson_convention():
    """Λ_ij = exp(a_ij + b_ij/T); ln γ_1 of Wilson (J. Am. Chem. Soc. 86 (1964) 127) written out."""
    T, (x1, x2) = 340.0, (0.35, 0.65)
    given = {("wilson_a", 0, 1): 0.2, ("wilson_b", 0, 1): -150.0, ("wilson_a", 1, 0): -0.3, ("wilson_b", 1, 0): -80.0}
    own = [{"i": f"c{i}", "j": f"c{j}", "name": n, "value": v, "source": "user"} for (n, i, j), v in given.items()]
    L12, L21 = math.exp(0.2 - 150 / T), math.exp(-0.3 - 80 / T)
    s1, s2 = x1 + L12 * x2, x2 + L21 * x1
    bracket = L12 / s1 - L21 / s2
    gammas = _Thermo(document("WILSON", CAS["ethanol"], CAS["water"], parameters=own)).flasher.liquid.to(T=T, P=1e5, zs=[x1, x2]).gammas()
    assert [math.log(g) for g in gammas] == pytest.approx([-math.log(s1) + x2 * bracket, -math.log(s2) - x1 * bracket], rel=1e-9)


def test_uniquac_convention():
    """τ_ij = exp(b_ij/T), z = 10 and r, q from the group contributions of Bondi (acetone 2.5735, 2.336; benzene 3.1878, 2.400), written out
    after Abrams and Prausnitz (AIChE J. 21 (1975) 116)."""
    T, x = 330.0, (0.35, 0.65)
    r, q, b = (2.5735, 3.1878), (2.336, 2.400), {(0, 1): -120.0, (1, 0): 40.0}
    own = [{"i": f"c{i}", "j": f"c{j}", "name": "uniquac_b", "value": v, "source": "user"} for (i, j), v in b.items()]
    tau = [[1.0 if i == j else math.exp(b[i, j] / T) for j in (0, 1)] for i in (0, 1)]
    phi, theta = ([v * z / sum(a * c for a, c in zip(size, x)) for v, z in zip(size, x)] for size in (r, q))
    l = [5 * (a - c) - (a - 1) for a, c in zip(r, q)]  # noqa: E741
    expected = []
    for i in (0, 1):
        combinatorial = math.log(phi[i] / x[i]) + 5 * q[i] * math.log(theta[i] / phi[i]) + l[i] - phi[i] / x[i] * sum(z * v for z, v in zip(x, l))
        inner = [sum(theta[k] * tau[k][j] for k in (0, 1)) for j in (0, 1)]
        residual = q[i] * (1 - math.log(inner[i]) - sum(theta[j] * tau[i][j] / inner[j] for j in (0, 1)))
        expected.append(combinatorial + residual)
    gammas = _Thermo(document("UNIQUAC", CAS["acetone"], CAS["benzene"], parameters=own)).flasher.liquid.to(T=T, P=1e5, zs=list(x)).gammas()
    assert [math.log(g) for g in gammas] == pytest.approx(expected, abs=2e-4)


def test_henrys_constants_in_water_are_mole_fraction_constants():
    """Sander's H^cp of nitrogen (6.4e-6) and hydrogen (7.8e-6 mol/(m³ Pa)) with 55.345 mol/L of water at 25 °C."""
    for gas, solubility_constant in (("nitrogen", 6.4e-6), ("hydrogen", 7.8e-6)):
        a, b, c, d = henry(CAS[gas], CAS["water"]).coefficients
        assert math.exp(a + b / 298.15 + c * math.log(298.15) + d * 298.15) == pytest.approx(55345 / solubility_constant, rel=0.015)
