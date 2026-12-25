"""Double salts on flowsheets of salt solutions (T1341).

Measurements: the system Na-K-Mg-Cl-SO4-H2O at 25 °C, F. H. Stewart, *Marine Evaporites*, U.S. Geological Survey Professional Paper 440-Y (1963), table 13.
"""

import math

import pytest

from opd_engine.adapters.pitzer import MW_WATER, equilibrate, solid_in_masters
from opd_engine.adapters.reference import ReferenceAdapter
from opd_engine.adapters.salt_components import COMPONENTS, crystal_enthalpy, masters
from test_ph_flowsheets import BY, KG, at, cid, closes, crystals, plant, product, solve

DOUBLE = ["NaK3(SO4)2", "Na2Mg(SO4)2:4H2O", "K2Mg(SO4)2:6H2O", "K2Mg(SO4)2:4H2O", "KMgCl3:6H2O", "KMgClSO4:3H2O", "K2Ca(SO4)2:H2O", "Na2Ca(SO4)2", "Na3H(CO3)2:2H2O"]

# Solutions with NaCl and three more salts: mol of K2, Mg and SO4 (together 100), Na2, H2O; vapour pressure in mm of mercury.
SEA = {
    "M": (22.3, 55.7, 22.0, 36.1, 1571, 15.9, "Sylvite Glaserite Schoenite"), "N": (20.2, 58.6, 21.2, 28.3, 1461, 15.7, "Sylvite Schoenite Leonite"),
    "P": (10.9, 72.2, 16.9, 11.4, 1178, 13.4, "Sylvite Leonite Kainite"), "Q": (7.5, 86.4, 6.1, 4.0, 1178, 12.4, "Sylvite Carnallite Kainite"),
    "T": (17.0, 53.2, 29.8, 44.3, 1612, 16.1, "Glaserite Bloedite Schoenite"), "U": (15.2, 56.9, 27.9, 32.4, 1400, 15.7, "Bloedite Schoenite Leonite"),
    "V": (8.4, 69.1, 22.5, 10.8, 1100, 14.5, "Bloedite Leonite Epsomite"), "X": (7.6, 70.8, 21.6, 9.8, 1100, 13.4, "Leonite Epsomite Kainite")}


@pytest.mark.parametrize("point", SEA)
def test_four_salts_are_saturated_where_they_were_found_together(point):
    """Each has a saturation ratio of 1; 0.2 in its logarithm is some 4 % of the amount of a double salt with five or more ions and waters... of a solution."""
    K, Mg, S, Na, water, mm, solids = SEA[point]
    kg = water * MW_WATER
    s = equilibrate({"K+": 2 * K / kg, "Mg+2": Mg / kg, "SO4-2": S / kg, "Na+": 2 * Na / kg, "Cl-": 2 * (K + Mg + Na - S) / kg}, 1.0, 298.15, precipitate=False)
    for name in ("Halite", *solids.split()):
        assert abs(s.saturation[name]) < 0.2, name
    assert 23.76 * math.exp(s.ln_water) == pytest.approx(mm, rel=0.09)


def test_syngenite_needs_potassium():
    """Gypsum turns into syngenite above some 4 % K2SO4 at 40 °C (US patent 4554139)."""
    names = ["H2O", "K2SO4", "CaSO4:2H2O", "K2Ca(SO4)2:H2O", "CaSO4"]
    for percent, there in ((3.3, False), (4.7, True)):
        salt = percent / (100 - percent) / BY["K2SO4"].mw
        doc = plant(names, [(313.15, {"H2O": 100 * KG, "K2SO4": 100 * salt})], at(40))
        doc["streams"][0]["state"]["solids"] = {cid("CaSO4:2H2O"): {"mass_flow": 0.5}}
        out = solve(doc).document["results"]["streams"]["B"]
        assert (crystals(out, "K2Ca(SO4)2:H2O") > 0) is there


def test_carnallite_gives_potassium_chloride():
    """Cold decomposition: water takes the magnesium chloride and leaves potassium chloride."""
    names = ["H2O", "KCl", "MgCl2", "KMgCl3:6H2O", "MgCl2:6H2O"]
    left = []
    for water in (10.0, 25.0):
        doc = plant(names, [(298.15, {"H2O": water})], at(25))
        doc["streams"][0]["state"]["solids"] = {cid("KMgCl3:6H2O"): {"mass_flow": 3 * BY["KMgCl3:6H2O"].mw}}
        results = solve(doc).document["results"]
        closes(results)
        out = results["streams"]["B"]
        left.append(crystals(out, "KMgCl3:6H2O"))
        assert crystals(out, "KCl") > 1.0
        dissolved = out["mole_fractions"][cid("KCl")] * out["molar_flow"]["value"]
        assert dissolved + crystals(out, "KCl") + left[-1] == pytest.approx(3.0)
    assert left[0] > 0 and left[1] == 0


@pytest.mark.parametrize("names, feed, celsius, salt", [
    (["H2O", "NaCl", "KCl", "Na2SO4", "K2SO4", "NaK3(SO4)2", "Na2SO4:10H2O"], {"Na2SO4": 2.0, "KCl": 3.0}, 25, "NaK3(SO4)2"),
    (["H2O", "Na2SO4", "MgSO4", "Na2SO4:10H2O", "MgSO4:7H2O", "Na2Mg(SO4)2:4H2O"], {"Na2SO4": 2.5, "MgSO4": 2.5}, 30, "Na2Mg(SO4)2:4H2O"),
    (["H2O", "KCl", "MgCl2", "KMgCl3:6H2O"], {"KCl": 0.8, "MgCl2": 5.0}, 20, "KMgCl3:6H2O"),
    (["H2O", "K2SO4", "MgSO4", "K2Mg(SO4)2:6H2O", "MgSO4:7H2O"], {"K2SO4": 0.8, "MgSO4": 2.0}, 15, "K2Mg(SO4)2:6H2O"),
    (["H2O", "Na2CO3", "NaHCO3", "Na3H(CO3)2:2H2O", "Na2CO3:10H2O", "CO2"], {"Na2CO3": 3.0, "NaHCO3": 1.0}, 28, "Na3H(CO3)2:2H2O")])
def test_a_double_salt_crystallises(names, feed, celsius, salt):
    results = solve(plant(names, [(330.0, {"H2O": KG, **feed})], at(celsius))).document["results"]
    closes(results)
    out = results["streams"]["B"]
    assert crystals(out, salt) > 0.1
    assert out["mole_fractions"][cid(salt)] == 0  # in water it is counted as the salts it is made of


def test_a_missing_double_salt_is_named():
    doc = plant(["H2O", "KCl", "MgCl2"], [(330.0, {"H2O": KG, "KCl": 0.8, "MgCl2": 5.0})], at(20))
    result = ReferenceAdapter().simulate(doc)
    assert not result.converged and result.issues[-1].code == "brine_missing_crystal" and "KMgCl3:6H2O" in result.issues[-1].params["component"]


@pytest.mark.parametrize("formula", DOUBLE)
def test_ions_of_a_double_salt(formula):
    """What the component gives to the water is what its crystal takes from it, and it dissolves alone."""
    part = BY[formula]
    assert masters(part.ions) == pytest.approx(solid_in_masters(part.crystals[0]))
    assert not part.estimated
    out = product(["H2O", formula, *(["CaSO4:2H2O", "NaHCO3", "Na2CO3"][:1] if "Ca" in formula else [])], [(298.15, {"H2O": 100 * KG, formula: 0.01})])
    assert out["mole_fractions"][cid(formula)] * out["molar_flow"]["value"] == pytest.approx(0.01)


def test_heats_of_solution_from_a_second_source():
    """kJ/mol; schoenite and leonite in Thermoddem V1.10, where the table has enthalpies of formation of other authors; glauberite and carnallite from the slopes of
    PHREEQC's solubility constants, where the table has Thermoddem."""
    cas = {part.formula: c for c, part in COMPONENTS.items()}
    for formula, heat, limit in (("K2Mg(SO4)2:6H2O", 33.49, 3), ("K2Mg(SO4)2:4H2O", 15.29, 8), ("Na2Ca(SO4)2", -14.94, 3), ("KMgCl3:6H2O", 6.23, 4)):
        assert -crystal_enthalpy(cas[formula]) / 1000 == pytest.approx(heat, abs=limit)
