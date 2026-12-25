"""Neutralisation, precipitation and pH in flowsheets of salt solutions, with recycles (T359, T666).

References that are not data of the model: CODATA key values, the OIML and NIST pH standards, a thermometric fixed point, handbook solubilities to which nothing
was fitted, and PHREEQC as another program.
"""

import math
import random
import re

import jsonschema
import pytest

from opd_engine.adapters.brine import Salts
from opd_engine.adapters.pitzer import MW_WATER
from opd_engine.adapters.reference import ReferenceAdapter
from opd_engine.adapters.salt_components import COMPONENTS, WATER, Reactions, crystal_enthalpy, masters
from opd_engine.models import load
from opd_engine.simultaneous import simultaneous
from test_flowsheet_solids import SCHEMA
from test_simultaneous_solids import document, link, ref
from test_units_t09 import q, st

BY = {part.formula: part for part in COMPONENTS.values()}
KG = 1 / MW_WATER  # mol of water in 1 kg


def cid(formula):
    return "c" + re.sub(r"\W", "_", formula)


def components(names):
    return [{"id": cid(f), "name": BY[f].name, "cas": BY[f].cas} for f in names]


def stream(T, names, amounts, P=1e5):
    """Amounts in mol/s."""
    total = sum(amounts.values())
    return st(T, P, total, {cid(f): amounts.get(f, 0.0) / total for f in names})


def plant(names, feeds, then=None):
    """Feeds (K, amounts) into a mixer, then perhaps a unit (type, specs). The product is stream "B"."""
    units, streams = [("M", "mixer", {}), ("P", "product", {})], []
    for i, (T, amounts) in enumerate(feeds):
        units.append((f"F{i}", "feed", {}))
        streams.append(link(f"A{i}", f"F{i}", "out", "M", f"in{i + 1}", stream(T, names, amounts)))
    if then:
        units.append(("U", then[0], {"specs": then[1]}))
        streams += [link("X", "M", "out", "U", "in"), link("B", "U", "out", "P", "in")]
    else:
        streams.append(link("B", "M", "out", "P", "in"))
    return document(components(names), units, streams, "PITZER")


def at(celsius):
    return "crystallizer", {"temperature": q(celsius + 273.15, "K")}


def solve(doc):
    result = ReferenceAdapter().simulate(doc)
    assert result.converged, result.issues
    return result


def product(names, feeds, then=None):
    return solve(plant(names, feeds, then)).document["results"]["streams"]["B"]


def crystals(state, formula):
    return state.get("solids", {}).get(cid(formula), {"mass_flow": 0.0})["mass_flow"] / BY[formula].mw


def closes(results, limit=1e-9):
    balance = results["balance"]
    for entry in (balance["overall"], *balance["units"].values()):
        assert abs(entry["mass_error"]["value"]) < limit and abs(entry["energy_error"]["value"]) < limit
    flow = sum(entry["in"]["value"] for entry in balance["components"].values())
    assert all(abs(entry["error"]["value"]) < limit * flow for entry in balance["components"].values())


# ------------------------------------------------------------------ pH

BUFFER = {0: 10.317, 10: 10.179, 25: 10.012, 40: 9.889, 50: 9.828}  # OIML R 54 (1981); NIST SRM 191d from 10 to 35 °C


@pytest.mark.parametrize("celsius, pH", BUFFER.items())
def test_a_buffer_made_in_a_mixer(celsius, pH):
    """Bicarbonate, half neutralised with caustic soda: 0.025 mol/kg each of NaHCO3 and Na2CO3."""
    names = ["H2O", "NaHCO3", "NaOH", "Na2CO3"]
    out = product(names, [(298.15, {"H2O": KG / 2, "NaHCO3": 0.05}), (298.15, {"H2O": KG / 2 - 0.025, "NaOH": 0.025})], at(celsius))
    assert out["ph"]["value"] == pytest.approx(pH, abs=0.025)
    flows = {f: out["mole_fractions"][cid(f)] * out["molar_flow"]["value"] for f in names}
    assert flows["NaHCO3"] == pytest.approx(0.025) and flows["Na2CO3"] == pytest.approx(0.025) and flows["NaOH"] == pytest.approx(0, abs=1e-12)
    assert flows["H2O"] == pytest.approx(KG)


def test_pure_water_is_neutral():
    """IAPWS R11-07 (2007): pKw 13.995 at 25 °C and 13.03 at 60 °C. The salt is absent from the stream."""
    for celsius, pkw in ((25, 13.995), (60, 13.02)):
        assert product(["H2O", "NaCl"], [(298.15, {"H2O": 1.0})], at(celsius))["ph"]["value"] == pytest.approx(pkw / 2, abs=0.02)


def test_the_equivalence_point_of_a_titration():
    """The pH jumps where acid and base are equal, not before."""
    names = ["H2O", "HCl", "NaOH", "NaCl"]
    pH = [product(names, [(298.15, {"H2O": KG, "HCl": 0.1}), (298.15, {"H2O": 1.0, "NaOH": n})], at(25))["ph"]["value"] for n in (0.05, 0.099, 0.1, 0.101, 0.15)]
    assert pH == sorted(pH)
    assert pH[1] < 3.2 and pH[2] == pytest.approx(7, abs=0.1) and pH[3] > 10.8


# ------------------------------------------------------------------ heat

CODATA = {"H2O": -285.830, "OH-": -230.015, "HCO3-": -689.93, "CO3-2": -675.23, "CO2": -413.26, "Na+": -240.34, "SO4-2": -909.34, "Ca+2": -543.0, "Mg+2": -467.0,
          "Cl-": -167.080, "K+": -252.14, "NH4+": -133.26, "NO3-": -206.85}  # kJ/mol; Cox, Wagman, Medvedev (1989)


@pytest.mark.parametrize("names, acid, whole", [
    (["H2O", "HCl", "NaOH", "NaCl"], "HCl", -55.8), (["H2O", "NaHCO3", "NaOH", "Na2CO3"], "NaHCO3", -41.1), (["H2O", "CO2", "NaOH", "NaHCO3", "Na2CO3"], "CO2", -46.7)])
def test_heat_of_neutralisation(names, acid, whole):
    """Dilute solutions at 25 °C: the duty that keeps them there is the heat of formation of the species that appear, less that of those that vanish."""
    n, oxygen = 0.005, {"OH-": 1, "HCO3-": 3, "CO3-2": 3, "CO2": 2}
    results = solve(plant(names, [(298.15, {"H2O": KG, acid: n}), (298.15, {"H2O": KG, "NaOH": n})], at(25))).document["results"]
    heat = 0.0
    for sid, sign, water in (("A0", -1, 1.0), ("A1", -1, 1.0), ("B", 1, 2.0)):
        for ion, m in results["streams"][sid]["species"].items():
            if ion not in ("H+", "Na+", "Cl-"):
                heat += sign * water * m["value"] * (CODATA[ion] - oxygen[ion] * CODATA["H2O"])  # its oxygen comes from water or goes there
    assert results["units"]["U"]["duty"]["value"] / 1000 == pytest.approx(heat, rel=0.025)
    assert 1.001 * whole <= heat / n < 0.6 * whole  # part of the carbonate takes H+ from water again


def test_strong_acid_and_base_warm_the_mixture():
    """1 mol/kg each: 55.8 kJ and more for 2 kg of water, whose heat capacity is some 8 kJ/K."""
    out = product(["H2O", "HCl", "NaOH", "NaCl"], [(298.15, {"H2O": KG, "HCl": 1.0}), (298.15, {"H2O": KG, "NaOH": 1.0})])
    assert out["temperature"]["value"] - 298.15 == pytest.approx(55.8 / 8.0, rel=0.03)


@pytest.mark.parametrize("formula, limit", [("CaSO4:2H2O", 1.0), ("MgSO4:7H2O", 1.5), ("Na2SO4:10H2O", 7), ("NaCl", 1), ("KCl", 2), ("NaNO3", 1.5), ("K2SO4", 1), ("NH4Cl", 1), ("Ca(OH)2", 2.5)])
def test_heat_of_solution_from_calorimetry_and_from_solubility(formula, limit):
    """Two measurements of one property: enthalpies of formation, which the flowsheets use, and the change of the solubility constant with temperature."""
    from opd_engine.calc.electrolyte_flash import _solid_ln_k

    part = BY[formula]
    slope = 8.314462618e-3 * 298.15**2 * (_solid_ln_k(part.crystals[0], 299.15) - _solid_ln_k(part.crystals[0], 297.15)) / 2
    assert -crystal_enthalpy(part.cas) / 1000 == pytest.approx(slope, abs=limit)


def test_heats_of_formation_of_the_ions_agree_with_codata():
    """The table of crystals counts from the CRC's ions; CODATA's are a second source."""
    for formula in ("NaCl", "KCl", "NaNO3", "KNO3", "Na2SO4", "K2SO4", "NH4Cl", "CaSO4:2H2O", "MgSO4:7H2O"):
        from opd_engine.adapters.salt_components import _TABLE

        part = BY[formula]
        dissolved = sum(n * CODATA[ion] for ion, n in part.ions.items())
        assert -crystal_enthalpy(part.cas) / 1000 == pytest.approx(dissolved - _TABLE[part.cas][2] / 1000, abs=1.5), formula


# ------------------------------------------------------------------ precipitation

GLAUBER = ["H2O", "Na2SO4", "Na2SO4:10H2O"]


def test_glaubers_salt_loses_its_water_at_the_fixed_point():
    """32.374 °C, a fixed point of thermometry: Magin et al., J. Res. Natl. Bur. Stand. 86 (1981) 181."""
    low, high = 25.0, 40.0
    while high - low > 0.01:
        middle = (low + high) / 2
        dry = crystals(product(GLAUBER, [(310.0, {"H2O": KG, "Na2SO4": 4.0})], at(middle)), "Na2SO4") > 0
        low, high = (low, middle) if dry else (middle, high)
    assert low == pytest.approx(32.374, abs=1.0)


def test_glaubers_salt_loses_its_water_earlier_in_brine():
    """17.9 °C beside sodium chloride crystals: Shuttleworth (1963), quoted by Dort and Dort, "Low temperature origin of sodium sulfate deposits"."""
    low, high = 10.0, 28.0
    while high - low > 0.01:
        middle = (low + high) / 2
        out = product([*GLAUBER, "NaCl"], [(310.0, {"H2O": KG, "Na2SO4": 2.5, "NaCl": 7.0})], at(middle))
        dry = crystals(out, "Na2SO4") > 0
        low, high = (low, middle) if dry else (middle, high)
    assert crystals(out, "NaCl") > 0
    assert low == pytest.approx(17.9, abs=1.0)


@pytest.mark.parametrize("salt, solid, celsius, grams", [
    ("Na2SO4", "Na2SO4:10H2O", 10, 9.1), ("Na2SO4", "Na2SO4:10H2O", 20, 19.5), ("Na2SO4", "Na2SO4", 40, 48.8), ("Na2SO4", "Na2SO4", 80, 43.7), ("K2SO4", "K2SO4", 20, 11.1),
    ("K2SO4", "K2SO4", 80, 21.4), ("MgSO4", "MgSO4:7H2O", 20, 35.1), ("MgSO4", "MgSO4:7H2O", 40, 44.7), ("KNO3", "KNO3", 20, 31.6), ("KNO3", "KNO3", 60, 110.0)])
def test_the_mother_liquor_is_saturated(salt, solid, celsius, grams):
    """g of the salt without its water per 100 g of water, https://en.wikipedia.org/wiki/Solubility_table. No constant of these salts was fitted to it."""
    names = list(dict.fromkeys(["H2O", salt, solid]))
    amount = 1.6 * grams / 100 / BY[salt].mw
    out = product(names, [(min(celsius + 293.15, 365.0), {"H2O": KG * 1.5, salt: amount})], at(celsius))
    assert crystals(out, solid) > 0
    flows = {f: out["mole_fractions"][cid(f)] for f in names}
    water = flows["H2O"] + sum(flows[f] * BY[f].ions.get("H2O", 0) for f in names[1:])
    assert sum(flows[f] for f in names[1:]) * BY[salt].mw / (water * MW_WATER) * 100 == pytest.approx(grams, rel=0.05)


# PHREEQC 3 (USGS) with the pitzer.dat that phreeqpython installs, an earlier edition of the data used here: 1 kg of water with the salts, crystals allowed to
# settle. pH without the MacInnes convention, crystals and one dissolved ion in mol. Another program, not another measurement.
PHREEQC = [
    (["H2O", "H2SO4", "Ca(OH)2", "CaSO4:2H2O", "CaSO4"], {"H2SO4": 0.3, "Ca(OH)2": 0.29}, 25, 1.98258, ("CaSO4:2H2O", 0.275308), ("Ca+2", 0.0146841)),
    (["H2O", "H2SO4", "Ca(OH)2", "CaSO4:2H2O", "CaSO4"], {"H2SO4": 0.3, "Ca(OH)2": 0.29}, 50, 2.08062, ("CaSO4:2H2O", 0.273876), ("Ca+2", 0.0161151)),
    (["H2O", "MgSO4", "NaOH", "Mg(OH)2", "Na2SO4"], {"MgSO4": 0.3, "NaOH": 0.5}, 25, 9.6868, ("Mg(OH)2", 0.249911), ("Mg+2", 0.0500034)),
    (["H2O", "MgSO4", "NaOH", "Mg(OH)2", "Na2SO4"], {"MgSO4": 0.3, "NaOH": 0.5}, 50, 9.12349, ("Mg(OH)2", 0.249853), ("Mg+2", 0.0499914)),
    (["H2O", "CaCl2", "Na2CO3", "NaCl", "CaCO3", "NaHCO3", "HCl", "NaOH"], {"CaCl2": 0.2, "Na2CO3": 0.21}, 25, 10.7364, ("CaCO3", 0.199991), ("CO3-2", 0.00918265)),
    (["H2O", "CO2", "NaOH", "Na2CO3", "NaHCO3"], {"NaOH": 1.0, "CO2": 0.7}, 25, 9.41492, ("NaHCO3", 0.0), ("HCO3-", 0.397627)),
    (["H2O", "NaCl", "Na2SO4", "Na2SO4:10H2O"], {"NaCl": 2.0, "Na2SO4": 3.0}, 25, 7.29336, ("Na2SO4:10H2O", 2.08586), ("SO4-2", 1.46447)),
    (["H2O", "NaCl", "Na2SO4", "Na2SO4:10H2O"], {"NaCl": 2.0, "Na2SO4": 3.0}, 50, 7.2144, ("Na2SO4", 1.12494), ("SO4-2", 1.87505))]


@pytest.mark.parametrize("names, amounts, celsius, pH, solid, ion", PHREEQC)
def test_against_phreeqc(names, amounts, celsius, pH, solid, ion):
    out = product(names, [(298.15, {"H2O": 1000 / 18.01528, **amounts})], at(celsius))
    assert out["ph"]["value"] == pytest.approx(pH, abs=0.1)
    assert crystals(out, solid[0]) == pytest.approx(solid[1], rel=0.01)
    assert out["species"][ion[0]]["value"] == pytest.approx(ion[1], rel=0.02)


def test_precipitation_shows_in_the_component_balance():
    """CaCl2 + Na2CO3 → CaCO3 + 2 NaCl."""
    names = ["H2O", "CaCl2", "Na2CO3", "NaCl", "CaCO3"]
    results = solve(plant(names, [(298.15, {"H2O": KG, "CaCl2": 0.2}), (298.15, {"H2O": KG, "Na2CO3": 0.2})])).document["results"]
    made = {f: results["balance"]["components"][cid(f)]["generated"]["value"] for f in names}
    assert [made[f] for f in names] == pytest.approx([0, -0.2, -0.2, 0.4, 0.2], abs=1e-3)
    closes(results)


# ------------------------------------------------------------------ components and reactions


def test_one_way_to_write_a_solution():
    """Whatever the feed was called, the same ions give the same components, and settling twice changes nothing."""
    rnd, names = random.Random(0), ["H2O", "HCl", "NaOH", "NaCl", "Na2CO3", "NaHCO3", "CO2", "CaCl2", "CaCO3"]
    parts = [BY[f] for f in names]
    reactions = Reactions(parts)
    assert reactions.free == 9 - 5  # Na, Cl, Ca, carbon and the charge
    for _ in range(50):
        flows = [55.0] + [rnd.choice([0.0, 10 ** rnd.uniform(-4, 0)]) for _ in names[1:]]
        once = reactions.settle(flows)
        assert min(once) >= 0 and reactions.settle(once) == pytest.approx(once, abs=1e-12)
        assert reactions.matrix @ once == pytest.approx(reactions.matrix @ flows, abs=1e-12)
        moved = [n + 0.01 * d for n, d in zip(flows, reactions.reactions[0])]
        assert reactions.settle(moved) == pytest.approx(once, abs=1e-12)
        reacted, error = reactions.split([a - b for a, b in zip(once, flows)])
        assert max(map(abs, error)) < 1e-12 and reacted == pytest.approx([a - b for a, b in zip(once, flows)], abs=1e-12)
        assert not (once[1] > 1e-9 and once[2] > 1e-9)  # acid and base never stand side by side


@pytest.mark.parametrize("formula", [f for f in BY if f != "H2O"])
def test_every_component(formula):
    """Mass and charge of the ions are those of the component; it can be used alone with water."""
    from chemicals.elements import molecular_weight, nested_formula_parser

    part = BY[formula]
    salt, _, water = formula.partition(":")
    mass = molecular_weight(nested_formula_parser(salt)) + (float(water.removesuffix("H2O") or 1) * 18.01528 if water else 0)
    assert part.mw * 1000 == pytest.approx(mass, rel=2e-5)
    charge = sum(n * (int(i.partition("+")[2] or 1) if "+" in i else -int(i.partition("-")[2] or 1) if "-" in i else 0) for i, n in part.ions.items())
    assert charge == 0 and masters(part.ions)
    names = ["H2O", formula]
    result = ReferenceAdapter().simulate(plant(names, [(313.15, {"H2O": KG, formula: 1e-6})]))
    if result.converged:
        closes(result.document["results"])
        assert 5 < result.document["results"]["streams"]["B"]["ph"]["value"] < 9
    else:
        assert result.issues[-1].code == "brine_incomplete"  # carbon dioxide takes OH− from carbonates: more components are needed
        assert "CO3" in formula


SETS = [["H2O", "HCl", "NaOH", "NaCl"], ["H2O", "CaCl2", "Na2CO3", "NaCl", "CaCO3", "NaHCO3", "CO2", "HCl", "NaOH"], ["H2O", "Na2SO4", "Na2SO4:10H2O", "NaCl"],
        ["H2O", "KNO3", "NaCl", "KCl", "NaNO3"], ["H2O", "H2SO4", "Ca(OH)2", "CaSO4:2H2O", "CaSO4", "Na2SO4", "NaOH"], ["H2O", "NH3", "H2SO4", "(NH4)2SO4"],
        ["H2O", "MgSO4", "NaOH", "Mg(OH)2", "Na2SO4", "MgSO4:7H2O"], ["H2O", "Na2CO3", "NaHCO3", "CO2", "Na2CO3:10H2O", "Na2CO3:H2O", "NaOH"]]
NAMED = {"brine_missing_crystal", "brine_double_salt", "brine_incomplete", "brine_heat_jump", "brine_range"}


def test_random_mixtures_close():
    """Mass, every ion and heat, for mixing, cooling and a given duty; what cannot be calculated has a reason of its own."""
    rnd, solved = random.Random(359), 0
    for _ in range(80):
        names = rnd.choice(SETS)
        feeds = [(rnd.uniform(275, 370), {"H2O": 55.5 * rnd.uniform(0.3, 2), **{f: 10 ** rnd.uniform(-3, 0.3) for f in rnd.sample(names[1:], 2)}}) for _ in range(2)]
        then = rnd.choice([None, at(rnd.uniform(2, 97)), ("heater", {"duty": q(rnd.uniform(-1e5, 1e5), "W")})])
        result = ReferenceAdapter().simulate(plant(names, feeds, then))
        if result.converged:
            solved += 1
            closes(result.document["results"])
            for state in result.document["results"]["streams"].values():
                ions = sum(s["value"] * (int(n.partition("+")[2] or 1) if "+" in n else -int(n.partition("-")[2] or 1) if "-" in n else 0) for n, s in state["species"].items())
                assert abs(ions) < 1e-8 * max(1, state["ionic_strength"]["value"])
        else:
            assert result.issues[-1].code in NAMED, (result.issues[-1], names, feeds, then)
    assert solved > 50


# ------------------------------------------------------------------ recycles

ACID = ["H2O", "H2SO4", "NaOH", "Na2SO4", "Na2SO4:10H2O"]


def glauber(caustic=8.0, back=0.8, cold=283.15):
    """Sulfuric acid and caustic soda give Glauber's salt; most of the mother liquor goes back to the neutraliser."""
    return document(components(ACID), [("A", "feed", {}), ("N", "feed", {}), ("M", "mixer", {}), ("C", "crystallizer", {"specs": {"temperature": q(cold, "K")}}),
                                       ("X", "filter", {"specs": {"solids_recovery": q(0.99, "1"), "cake_liquid_fraction": q(0.03, "1")}}),
                                       ("S", "splitter", {"specs": {"split_out1": q(back, "1")}}), ("K", "product", {}), ("L", "product", {})],
                    [link("a", "A", "out", "M", "in1", stream(298.15, ACID, {"H2O": 40.0, "H2SO4": 4.0})), link("n", "N", "out", "M", "in2", stream(298.15, ACID, {"H2O": 40.0, "NaOH": caustic})),
                     link("m", "M", "out", "C", "in"), link("c", "C", "out", "X", "in"), link("k", "X", "cake", "K", "in"), link("f", "X", "filtrate", "S", "in"),
                     link("r", "S", "out1", "M", "in3"), link("p", "S", "out2", "L", "in")], "PITZER")


def test_neutralisation_with_a_recycle():
    doc = glauber()
    known = solve(doc).document
    load(known)
    jsonschema.validate(known, SCHEMA)
    results = known["results"]
    closes(results, 1e-8)
    parts = results["balance"]["components"]
    sulfate = sum(parts[cid(f)]["out"]["value"] for f in ("H2SO4", "Na2SO4", "Na2SO4:10H2O"))
    assert sulfate == pytest.approx(4, rel=1e-8) and parts[cid("H2SO4")]["out"]["value"] == pytest.approx(0, abs=1e-6)
    assert crystals(results["streams"]["k"], "Na2SO4:10H2O") > 0.8 * 4
    assert results["streams"]["m"]["temperature"]["value"] > 303  # 8 mol/s of water made in some 1.6 kg/s
    assert solve(glauber(back=0.3)).document["results"]["streams"]["k"]["solids"][cid("Na2SO4:10H2O")]["mass_flow"] < results["streams"]["k"]["solids"][cid("Na2SO4:10H2O")]["mass_flow"]
    for unknowns in ("tears", "streams"):
        answer = simultaneous(doc, {"unknowns": unknowns, "method": "newton"})
        assert answer["ok"], answer["issues"]
        for sid, state in results["streams"].items():
            found = answer["document"]["results"]["streams"][sid]
            assert found["temperature"]["value"] == pytest.approx(state["temperature"]["value"], abs=1e-5)
            assert found["mass_flow"]["value"] == pytest.approx(state["mass_flow"]["value"], rel=1e-6)
            assert found["ph"]["value"] == pytest.approx(state["ph"]["value"], abs=0.02)


def test_an_excess_of_acid_stays_in_the_loop():
    """The recycle carries the acid that nothing neutralises: the pH of the loop falls as more liquor goes back."""
    pH = [solve(glauber(caustic=7.5, back=share)).document["results"]["streams"]["m"]["ph"]["value"] for share in (0.0, 0.5, 0.8)]
    assert pH == sorted(pH, reverse=True) and pH[0] < 2.5


def test_a_ph_target():
    """The caustic soda is found that brings the loop to pH 7: as many moles as the acid needs."""
    doc = glauber(caustic=7.9)
    doc["study"] = {"adjust": [{"variable": ref("stream", "n", "molar_flow"), "observe": ref("stream", "m", "ph"), "target": q(7.0, "1"), "lower": 40.0, "upper": 60.0}]}
    results = solve(doc).document["results"]
    assert results["streams"]["m"]["ph"]["value"] == pytest.approx(7, abs=1e-3)
    assert results["streams"]["n"]["molar_flow"]["value"] * 7.9 / 47.9 == pytest.approx(8.0, rel=1e-3)


# ------------------------------------------------------------------ what is said


@pytest.mark.parametrize("names, feeds, then, code, component", [
    (["H2O", "Na2SO4"], [(310.0, {"H2O": KG, "Na2SO4": 3.0})], at(10), "brine_missing_crystal", "Na2SO4:10H2O"),
    (["H2O", "HCl", "NaOH"], [(298.15, {"H2O": KG, "HCl": 1.0}), (298.15, {"H2O": KG, "NaOH": 1.0})], None, None, None),
    (["H2O", "CaCl2", "Na2CO3", "CaCO3"], [(298.15, {"H2O": KG, "CaCl2": 0.2}), (298.15, {"H2O": KG, "Na2CO3": 0.2})], None, "brine_incomplete", "NaCl"),
    (["H2O", "Na2SO4", "MgSO4", "Na2SO4:10H2O", "MgSO4:7H2O"], [(320.0, {"H2O": KG, "Na2SO4": 2.5, "MgSO4": 2.5})], at(30), "brine_missing_crystal", "Na2Mg(SO4)2:4H2O"),
    (["H2O", "NaNO3", "Na2SO4", "Na2SO4:10H2O"], [(330.0, {"H2O": KG, "NaNO3": 8.0, "Na2SO4": 2.0})], at(25), "brine_double_salt", "Na3SO4NO3.H2O"),
    (["H2O", "NaCl"], [(298.15, {"H2O": KG, "NaCl": 1.0})], ("heater", {"duty": q(1e6, "W")}), "brine_range", None)])
def test_what_is_missing_is_named(names, feeds, then, code, component):
    result = ReferenceAdapter().simulate(plant(names, feeds, then))
    if code is None:  # acid and base without their salt still hold the solution
        assert result.converged
        return
    assert not result.converged and not result.document.get("results")
    issue = result.issues[-1]
    assert issue.code == code and (component is None or component in issue.params["component"])


@pytest.mark.parametrize("names, feeds, then, code", [
    (["H2O", "NaHCO3", "HCl", "NaCl", "Na2CO3", "NaOH"], [(298.15, {"H2O": KG, "NaHCO3": 0.5})], at(80), "brine_gas_escapes"),
    (["H2O", "Mg(NO3)2"], [(298.15, {"H2O": KG, "Mg(NO3)2": 1.0})], None, "brine_no_crystals"),
    (["H2O", "KNO3"], [(298.15, {"H2O": KG, "KNO3": 1.0})], at(90), "brine_crystal_range"),
    (["H2O", "Na2CO3", "Na2CO3:10H2O", "NaHCO3"], [(298.15, {"H2O": KG, "Na2CO3": 2.0})], at(10), "brine_heat_estimated"),
    (["H2O", "NaOH", "NaCl"], [(298.15, {"H2O": KG, "NaOH": 15.0})], None, "electrolyte_concentrated")])
def test_limits_are_said(names, feeds, then, code):
    assert code in [issue.code for issue in solve(plant(names, feeds, then)).issues]


def test_a_quiet_flowsheet_says_nothing():
    assert not solve(plant(["H2O", "NaCl", "KCl"], [(298.15, {"H2O": KG, "NaCl": 1.0, "KCl": 1.0})], at(40))).issues


def test_unknown_components_are_named():
    doc = plant(["H2O", "NaCl"], [(298.15, {"H2O": KG, "NaCl": 1.0})])
    doc["components"].append({"id": "e", "name": "ethanol", "cas": "64-17-5"})
    result = ReferenceAdapter().simulate(doc)
    assert not result.converged and result.issues[-1].code == "brine_components" and result.issues[-1].params["components"] == "ethanol"


def test_a_stream_without_water_is_refused():
    result = ReferenceAdapter().simulate(plant(["H2O", "NaCl"], [(298.15, {"H2O": 0.0, "NaCl": 1.0})]))
    assert not result.converged and result.issues[-1].code == "brine_dry"


def test_crystals_of_a_gas_cannot_be_fed():
    doc = plant(["H2O", "NaCl", "HCl"], [(298.15, {"H2O": KG, "NaCl": 1.0})])
    doc["streams"][0]["state"]["solids"] = {cid("HCl"): {"mass_flow": 0.1}}
    result = ReferenceAdapter().simulate(doc)
    assert not result.converged and result.issues[-1].code == "brine_solid_feed" and result.issues[-1].params["component"] == "Hydrochloric acid"


def test_water_alone_and_twice_the_flow():
    """Properties are per mole: twice the feeds give the same temperature, pH and composition."""
    names, feeds = ["H2O", "NH3", "H2SO4", "(NH4)2SO4"], [(298.15, {"H2O": KG, "H2SO4": 3.0}), (298.15, {"H2O": 24.0, "NH3": 6.1})]
    one, two = (product(names, [(T, {f: n * k for f, n in amounts.items()}) for T, amounts in feeds]) for k in (1, 2))
    assert two["temperature"]["value"] == pytest.approx(one["temperature"]["value"], abs=1e-7) and two["ph"]["value"] == pytest.approx(one["ph"]["value"], abs=1e-6)
    assert two["mass_flow"]["value"] == pytest.approx(2 * one["mass_flow"]["value"])
    th = Salts(load(plant(names, feeds)))
    assert th.enthalpy([1.0, 0, 0, 0], 298.15) == 0 and th.enthalpy([1.0, 0, 0, 0], 348.15) == pytest.approx(50 * 75.4, rel=0.01)
    assert math.isclose(COMPONENTS[WATER].mw, MW_WATER, rel_tol=1e-5)


def test_table_of_crystals_against_a_second_one():
    """Without water: the CRC table of the `chemicals` package. With water: what each molecule of water adds is close to ice."""
    from chemicals.heat_capacity import CRC_standard_data
    from chemicals.reaction import Hfs

    from opd_engine.adapters.salt_components import _DOUBLE, _H_WATER, _TABLE

    dry = {formula: (cas, h, cp) for cas, (_, formula, h, cp) in _TABLE.items() if ":" not in formula}
    compared = 0
    for formula, (cas, h, cp) in dry.items():
        if h is not None:
            assert h == pytest.approx(Hfs(cas), abs=1.0), formula
            compared += 1
        if cp is not None:
            assert cp == pytest.approx(float(CRC_standard_data.loc[cas, "Cps"]), abs=0.01), formula
            compared += 1
    assert compared > 30
    for cas, (_, formula, h, cp) in _TABLE.items():
        if ":" not in formula:
            continue
        salt, water = formula.split(":")
        if salt in _DOUBLE:
            continue
        n = int(water.removesuffix("H2O") or 1)
        base, _, base_cp = dry[salt]
        if h is not None:
            assert 0 < (Hfs(base) + n * _H_WATER - h) / n < 25e3, formula  # binding the water gives heat, less than about half of what condensing it gives
        if cp is not None:
            assert 35 < (cp - base_cp) / n < 50, formula  # ice: 37.9 J/(mol K)
