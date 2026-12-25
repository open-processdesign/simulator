"""Carbon dioxide, ammonia and steam that leave salt solutions, and pH targets with every stream as an unknown (T1340, T1342).

Measurements: NIST ThermoML archive (doi 10.18434/mds2-2422), by the article each point is from. None of them is data of the model.
"""

import math
import random

import pytest
from chemicals import heat_capacity

from opd_engine.adapters.pitzer import MW_WATER, equilibrate, partial_pressures
from opd_engine.adapters.reference import ReferenceAdapter
from opd_engine.adapters.salt_gas import Dry, flash, gas_enthalpy, rising_root, total_pressure, warm
from opd_engine.simultaneous import simultaneous
from test_ph_flowsheets import BY, KG, cid, closes, components, glauber, plant, solve, stream
from test_simultaneous_solids import document, link, ref
from test_units_t09 import q


def vessel(names, feeds, kind="flash", **specs):
    """Feeds into a mixer, then a unit; gas "G" and liquid "B"."""
    doc = plant(names, feeds)
    doc["units"].insert(0, {"id": "U", "type": kind, "specs": specs})
    doc["streams"][-1].update(id="X", to={"unit": "U", "port": "in"})
    if kind in ("flash", "evaporator"):
        doc["units"].append({"id": "V", "type": "product"})
        doc["streams"] += [link("G", "U", "vapor", "V", "in"), link("B", "U", "liquid" if kind == "flash" else "out", "P", "in")]
    else:
        doc["streams"].append(link("B", "U", "out", "P", "in"))
    return doc


def flows(state):
    return {f: state["mole_fractions"][cid(f)] * state["molar_flow"]["value"] for f in BY if cid(f) in state.get("mole_fractions", {})}


# ------------------------------------------------------------------ pressures against measurements

CARBON_DIOXIDE = [  # K, kPa, mole fraction in the liquid
    (291.49, 101.325, 7.36e-4), (295.15, 101.325, 6.66e-4), (299.37, 101.325, 5.89e-4), (302.93, 101.325, 5.35e-4),  # J. Chem. Thermodyn. 2007, 10.1016/j.jct.2007.05.013
    (288.0, 195.56, 1.59e-3), (298.0, 367.51, 2.20e-3), (308.0, 276.82, 1.32e-3), (308.0, 473.39, 2.26e-3), (323.0, 303.57, 1.03e-3)]  # Fluid Phase Equilib. 2006, 10.1016/j.fluid.2006.04.017


@pytest.mark.parametrize("T, kPa, x", CARBON_DIOXIDE)
def test_carbon_dioxide_stays_dissolved_as_measured(T, kPa, x):
    """A drum with more carbon dioxide than the water can hold."""
    results = solve(vessel(["H2O", "CO2"], [(T, {"H2O": KG}), (T, {"CO2": 1.0})], temperature=q(T, "K"), pressure=q(kPa * 1000, "Pa"))).document["results"]
    closes(results)
    assert results["streams"]["B"]["mole_fractions"][cid("CO2")] == pytest.approx(x, rel=0.05)


# K, kPa, mol/kg of ammonia in water: J. Chem. Eng. Data 2004, 10.1021/je049708+; every solution below 30 mol/kg at 293, 303, ... 353 K
AMMONIA = [(293.15, 30.7, 14.70), (293.15, 71.8, 25.19), (303.15, 19.8, 6.52), (303.15, 50.5, 14.69), (303.15, 112.9, 25.17), (313.15, 31.9, 6.52), (313.15, 76.6, 14.67),
           (313.15, 161.4, 25.15), (323.15, 48.3, 6.52), (323.15, 112.2, 14.65), (323.15, 226.0, 25.13), (333.15, 72.6, 6.52), (333.15, 160.2, 14.63), (333.15, 312.0, 25.10),
           (343.15, 101.6, 6.51), (343.15, 223.7, 14.61), (343.15, 423.1, 25.08), (353.15, 144.2, 6.51), (353.15, 309.0, 14.56)]


def test_pressure_over_ammonia_water():
    off = [total_pressure(equilibrate({"NH3": m}, 1.0, T), ("NH3",)) / 1000 / kPa - 1 for T, kPa, m in AMMONIA]
    assert max(map(abs, off)) < 0.10 and abs(sum(off)) / len(off) < 0.03


BICARBONATE = [(313, 310, 0.1, 0.0725), (313, 357, 0.05, 0.0806), (313, 371, 0.5, 0.0725), (313, 376, 1.0, 0.0793), (323, 346, 1.0, 0.0667), (323, 362, 0.1, 0.0655),
               (323, 399, 0.5, 0.0769), (333, 342, 1.0, 0.0418), (333, 369, 0.05, 0.0565), (333, 378, 0.1, 0.0471), (333, 404, 0.5, 0.0516)]


def test_pressure_over_bicarbonate():
    """K, kPa, mol/kg NaHCO3, mol/kg CO2: J. Chem. Eng. Data 2011, 10.1021/je1011168. The points scatter by some 10 %."""
    off = [total_pressure(equilibrate({"Na+": s, "HCO3-": s, "CO2": g}, 1.0, float(T)), ("CO2",)) / 1000 / kPa - 1 for T, kPa, s, g in BICARBONATE]
    assert abs(sum(off)) / len(off) < 0.05 and max(map(abs, off)) < 0.30


def test_heats_of_dissolution():
    """Slopes of Henry's constants in R. Sander's compilation (Atmos. Chem. Phys. 23 (2023) 10901): 2400 K for CO2 and 4200 K for NH3."""
    R = 8.314462618e-3
    for gas, slope, other in (("CO2", 2400, {}), ("NH3", 4200, {})):
        doc = vessel(["H2O", gas], [(298.15, {"H2O": 10 * KG}), (298.15, {gas: 0.05})], "heater", temperature=q(298.15, "K"), pressure=q(1 * 1e5, "Pa"))
        results = solve(doc).document["results"]
        # The mixer has no duty, so the heater after it takes all the heat. The enthalpy of the carbonate ion differs by 1.9 kJ/mol between the CRC table and CODATA.
        assert results["units"]["U"]["duty"]["value"] / 0.05 / 1000 == pytest.approx(-slope * R, abs=2.0)


def test_enthalpies_of_the_gases():
    """CODATA key values (Cox, Wagman, Medvedev, 1989) in kJ/mol: CO2 -393.51, CO3-2 -675.23, NH3 -45.94, NH4+ -133.26, H2O -285.83; heat capacities of the NIST-JANAF tables."""
    assert gas_enthalpy("CO2") / 1000 == pytest.approx(-393.51 + 675.23 + -285.83, abs=2.5)
    assert gas_enthalpy("NH3") / 1000 == pytest.approx(-45.94 + 133.26, abs=1.0)
    for gas, rise in (("CO2", 4.003), ("NH3", 3.819)):  # kJ/mol from 298.15 to 400 K
        assert (warm(gas, 400.0) - warm(gas, 298.15)) / 1000 == pytest.approx(rise, rel=0.07)
    for gas, cas in (("CO2", "124-38-9"), ("NH3", "7664-41-7")):
        row = heat_capacity.TRC_gas_data.loc[cas]  # another table than the one the engine uses
        assert warm(gas, 299.15) - warm(gas, 298.15) == pytest.approx(heat_capacity.TRCCp(298.65, *(row[f"a{k}"] for k in range(8))), rel=0.02)
        assert warm(gas, 298.15) == gas_enthalpy(gas)


# ------------------------------------------------------------------ equilibrium between the outlets

SODA = ["H2O", "NaHCO3", "HCl", "NaCl", "CO2"]
AMMONIUM = ["H2O", "NH3", "NaOH", "NH4Cl", "NaCl"]


def in_equilibrium(results, gases):
    """y P of the gas is the partial pressure that the liquid beside it has."""
    gas, liquid = results["streams"]["G"], results["streams"]["B"]
    ions = {}
    for f, n in flows(liquid).items():
        for ion, k in BY[f].ions.items():
            ions[ion] = ions.get(ion, 0.0) + n * k
    water = ions.pop("H2O") * MW_WATER
    found = partial_pressures(equilibrate(ions, water, liquid["temperature"]["value"]))
    P = gas["pressure"]["value"]
    assert gas["temperature"]["value"] == pytest.approx(liquid["temperature"]["value"])
    for f in ("H2O", *gases):
        assert gas["mole_fractions"][cid(f)] * P == pytest.approx(found[f], rel=1e-6)


def test_a_drum_after_acid_on_bicarbonate():
    feeds = [(298.15, {"H2O": KG, "NaHCO3": 0.5}), (298.15, {"H2O": KG, "HCl": 0.5})]
    results = solve(vessel(SODA, feeds, duty=q(0, "W"))).document["results"]
    closes(results, 1e-8)
    in_equilibrium(results, ["CO2"])
    assert results["streams"]["G"]["pressure"]["value"] == results["streams"]["B"]["pressure"]["value"] == 1e5
    out = flows(results["streams"]["G"])
    assert 0.4 < out["CO2"] < 0.5 and out["NaCl"] == 0
    # Without the drum the same gas is in the stream.
    one = solve(plant(SODA, feeds)).document["results"]["streams"]["B"]
    assert one["vapor_fraction"]["value"] * one["molar_flow"]["value"] == pytest.approx(sum(out.values()), rel=1e-6)


def test_ammonia_is_set_free_and_boiled_off():
    feeds = [(298.15, {"H2O": KG, "NH4Cl": 2.0}), (298.15, {"H2O": KG / 2, "NaOH": 2.1})]
    left = []
    for celsius in (91, 93, 95):
        results = solve(vessel(AMMONIUM, feeds, temperature=q(celsius + 273.15, "K"), pressure=q(0.8 * 1e5, "Pa"))).document["results"]
        closes(results, 1e-8)
        in_equilibrium(results, ["NH3"])
        left.append(flows(results["streams"]["B"])["NH3"])
    assert left == sorted(left, reverse=True) and left[-1] < 0.5
    results = solve(vessel(AMMONIUM, feeds, "evaporator", temperature=q(363.15, "K"), water_fraction=q(0.2, "1"))).document["results"]
    closes(results, 1e-8)
    in_equilibrium(results, ["NH3"])  # the vapour leaves at the pressure at which the solution boils; a pump brings the solution to that of the feed
    assert results["streams"]["G"]["pressure"]["value"] < results["streams"]["B"]["pressure"]["value"] == 1e5


def test_flash_of_hot_water():
    """Steam from saturated enthalpies of IAPWS-95, printed in the steam tables: at 0.2 bar h' = 251.4 and h'' = 2609 kJ/kg; water at 86.85 °C and 1 bar has 363.8 kJ/kg."""
    out = solve(vessel(["H2O", "NaCl"], [(360.0, {"H2O": KG})], duty=q(0, "W"), pressure=q(0.2 * 1e5, "Pa"))).document["results"]["streams"]
    assert out["G"]["mass_flow"]["value"] == pytest.approx((363.8 - 251.4) / (2609 - 251.4), rel=0.01)
    assert out["G"]["temperature"]["value"] == pytest.approx(333.2, abs=0.1)
    salty = solve(vessel(["H2O", "NaCl"], [(360.0, {"H2O": KG, "NaCl": 5.0})], duty=q(0, "W"), pressure=q(0.2 * 1e5, "Pa"))).document["results"]
    closes(salty, 1e-8)
    # Brine boils higher, by R T²/ΔH ln(1/a): 4.9 K with 42.4 kJ/mol and the activity of water 0.80 at 5.2 mol/kg (Robinson and Stokes).
    assert salty["streams"]["B"]["temperature"]["value"] - 333.2 == pytest.approx(8.3145 * 333.2**2 / 42400 * math.log(1 / 0.80), abs=0.5)
    assert salty["streams"]["G"]["mass_flow"]["value"] < out["G"]["mass_flow"]["value"]


def test_a_valve_lets_the_gas_out():
    """Under 4 bar the water is still; at 1 bar three quarters of the gas leaves (Henry's law)."""
    names, held = ["H2O", "CO2"], 0.12
    still = solve(vessel(names, [(288.15, {"H2O": KG, "CO2": held})], "heater", temperature=q(288.15, "K"), pressure=q(4 * 1e5, "Pa"))).document["results"]["streams"]["B"]
    assert still["vapor_fraction"]["value"] == 0
    doc = plant(names, [(288.15, {"H2O": KG, "CO2": held})], ("valve", {"pressure": q(1 * 1e5, "Pa")}))
    doc["streams"][0]["state"]["pressure"] = q(4 * 1e5, "Pa")
    results = solve(doc).document["results"]
    closes(results, 1e-8)
    out = results["streams"]["B"]
    assert out["vapor_fraction"]["value"] * out["molar_flow"]["value"] == pytest.approx(held - 0.045, abs=0.006)
    drop = plant(names, [(288.15, {"H2O": KG, "CO2": held})], ("valve", {"pressure_drop": q(3 * 1e5, "Pa")}))
    drop["streams"][0]["state"]["pressure"] = q(4 * 1e5, "Pa")
    assert solve(drop).document["results"]["streams"]["B"]["vapor_fraction"]["value"] == pytest.approx(out["vapor_fraction"]["value"], rel=1e-9)


def test_random_drums_close():
    rnd = random.Random(1340)
    solved = 0
    for _ in range(25):
        names, gas = rnd.choice([(SODA, "CO2"), (AMMONIUM, "NH3"), (["H2O", "NaHCO3", "Na2CO3", "CO2", "NaOH"], "CO2")])
        feeds = [(rnd.uniform(285, 340), {"H2O": KG * rnd.uniform(0.3, 1.5), **{f: 10 ** rnd.uniform(-2, 0.3) for f in rnd.sample(names[1:], 2)}}) for _ in range(2)]
        spec = rnd.choice([{"temperature": q(rnd.uniform(300, 365), "K")}, {"duty": q(rnd.uniform(-5e4, 3e5), "W")}])
        result = ReferenceAdapter().simulate(vessel(names, feeds, pressure=q(rnd.uniform(3e4, 1e5), "Pa"), **spec))
        if not result.converged:  # sodium carbonate with water settles and is not in these lists
            assert result.issues[-1].code in {"brine_missing_crystal", "brine_incomplete", "brine_boils_dry"}, (result.issues[-1], names, feeds, spec)
            continue
        solved += 1
        results = result.document["results"]
        closes(results, 1e-8)
        if results["streams"]["G"]["molar_flow"]["value"] > 0:
            in_equilibrium(results, [gas])
    assert solved >= 18


# ------------------------------------------------------------------ recycles


def bicarbonate(carbon_dioxide=3.0, back=0.8):
    """Baking soda from soda ash and carbon dioxide; the rest of the gas is vented and most of the mother liquor goes back."""
    n = ["H2O", "NaHCO3", "Na2CO3", "CO2", "Na2CO3:H2O", "Na2CO3:10H2O", "Na3H(CO3)2:2H2O"]
    units = [("A", "feed", {}), ("G", "feed", {}), ("M", "mixer", {}), ("D", "flash", {"specs": {"temperature": q(308.15, "K")}}), ("C", "crystallizer", {"specs": {"temperature": q(298.15, "K")}}),
             ("X", "filter", {"specs": {"solids_recovery": q(0.99, "1"), "cake_liquid_fraction": q(0.03, "1")}}), ("S", "splitter", {"specs": {"split_out1": q(back, "1")}}),
             ("K", "product", {}), ("L", "product", {}), ("V", "product", {})]
    streams = [link("a", "A", "out", "M", "in1", stream(323.15, n, {"H2O": 60.0, "Na2CO3": 2.5})), link("g", "G", "out", "M", "in2", stream(298.15, n, {"CO2": carbon_dioxide})),
               link("m", "M", "out", "D", "in"), link("v", "D", "vapor", "V", "in"), link("d", "D", "liquid", "C", "in"), link("c", "C", "out", "X", "in"), link("k", "X", "cake", "K", "in"),
               link("f", "X", "filtrate", "S", "in"), link("r", "S", "out1", "M", "in3"), link("p", "S", "out2", "L", "in")]
    return document(components(n), units, streams, "PITZER")


def warm_loop():
    """The recycle itself carries gas."""
    n = ["H2O", "NaHCO3", "Na2CO3", "CO2"]
    return document(components(n), [("A", "feed", {}), ("M", "mixer", {}), ("H", "heater", {"specs": {"temperature": q(360, "K")}}), ("S", "splitter", {"specs": {"split_out1": q(0.5, "1")}}),
                                    ("L", "product", {})],
                    [link("a", "A", "out", "M", "in1", stream(323.15, n, {"H2O": 60.0, "NaHCO3": 1.2})), link("m", "M", "out", "H", "in"), link("h", "H", "out", "S", "in"),
                     link("r", "S", "out1", "M", "in2"), link("p", "S", "out2", "L", "in")], "PITZER")


@pytest.mark.parametrize("make", [bicarbonate, warm_loop])
def test_a_recycle_with_gas(make):
    doc = make()
    known = solve(doc).document["results"]
    closes(known, 1e-7)
    if make is bicarbonate:
        cake = known["streams"]["k"]["solids"][cid("NaHCO3")]["mass_flow"] / BY["NaHCO3"].mw
        assert 3.0 < cake < 5.0 and flows(known["streams"]["v"])["CO2"] == pytest.approx(0.5, abs=0.25)  # 2.5 mol Na2CO3 take up to 2.5 mol CO2
    else:
        assert known["streams"]["r"]["vapor_fraction"]["value"] > 1e-4
    for unknowns in ("tears", "streams"):
        answer = simultaneous(doc, {"unknowns": unknowns, "method": "newton"})
        assert answer["ok"], answer["issues"]
        for sid, state in known["streams"].items():
            found = answer["document"]["results"]["streams"][sid]
            assert found["temperature"]["value"] == pytest.approx(state["temperature"]["value"], abs=1e-4)
            assert found["mass_flow"]["value"] == pytest.approx(state["mass_flow"]["value"], rel=1e-5)


# ------------------------------------------------------------------ pH targets with every stream as an unknown (T1342)


@pytest.mark.parametrize("start, target, back", [(7.9, 3.0, 0.3), (7.9, 7.0, 0.8), (6.5, 7.0, 0.3), (8.3, 7.0, 0.8), (7.9, 12.0, 0.8)])
def test_a_ph_target_with_all_streams(start, target, back):
    doc = glauber(caustic=start, back=back)
    doc["study"] = {"adjust": [{"variable": ref("stream", "n", "molar_flow"), "observe": ref("stream", "m", "ph"), "target": q(target, "1"), "lower": 30.0, "upper": 80.0}]}
    answer = simultaneous(doc, {"unknowns": "streams"})
    assert answer["ok"], answer["issues"]
    streams = answer["document"]["results"]["streams"]
    assert streams["m"]["ph"]["value"] == pytest.approx(target, abs=1e-3)
    caustic = streams["n"]["molar_flow"]["value"] * start / (40 + start)
    assert caustic < 8 - 1e-4 if target < 6 else caustic > 8 + 1e-4 if target > 8 else caustic == pytest.approx(8, rel=1e-3)  # the acid is 4 mol/s of H2SO4


# ------------------------------------------------------------------ what is said


@pytest.mark.parametrize("doc, code, params", [
    (vessel(["H2O", "NaHCO3", "Na2CO3", "NaOH"], [(298.15, {"H2O": KG, "NaHCO3": 1.0})], "heater", temperature=q(365, "K")), "brine_gas_escapes", {"component"}),
    (vessel(["H2O", "CO2"], [(298.15, {"H2O": KG}), (298.15, {"CO2": 1.0})], temperature=q(298.15, "K"), pressure=q(10 * 1e5, "Pa")), "brine_gas_ideal", {"pressure"}),
    (vessel(["H2O", "CO2", "NH3"], [(298.15, {"H2O": KG, "NH3": 2.0, "CO2": 1.0})], temperature=q(350, "K")), "brine_carbamate", set())])
def test_limits_of_the_gas_are_said(doc, code, params):
    issue = next(issue for issue in solve(doc).issues if issue.code == code)
    assert params <= set(issue.params)


@pytest.mark.parametrize("bar, said", [(4.9, False), (5.1, True)])
def test_the_ideal_gas_is_doubted_above_5_bar(bar, said):
    doc = vessel(["H2O", "CO2"], [(298.15, {"H2O": KG}), (298.15, {"CO2": 1.0})], temperature=q(298.15, "K"), pressure=q(bar * 1e5, "Pa"))
    assert any(issue.code == "brine_gas_ideal" for issue in solve(doc).issues) is said


def test_a_filter_does_not_take_gas():
    doc = vessel(SODA, [(298.15, {"H2O": KG, "NaHCO3": 0.5}), (298.15, {"H2O": KG, "HCl": 0.5})], "filter", solids_recovery=q(0.9, "1"), cake_liquid_fraction=q(0.1, "1"))
    doc["streams"][-1]["from"]["port"] = "filtrate"
    doc["units"].append({"id": "K", "type": "product"})
    doc["streams"].append(link("k", "U", "cake", "K", "in"))
    result = ReferenceAdapter().simulate(doc)
    assert not result.converged and result.issues[-1].code == "brine_gas_filter"


@pytest.mark.parametrize("kind", ["flash", "heater", "evaporator"])
def test_a_vapour_fraction_is_refused(kind):
    result = ReferenceAdapter().simulate(vessel(["H2O", "NaCl"], [(360, {"H2O": KG, "NaCl": 1})], kind, vapor_fraction=q(0.2, "1")))
    assert not result.converged and result.issues[-1].code == "brine_vapor_fraction"


def test_boiling_dry_is_refused():
    result = ReferenceAdapter().simulate(vessel(["H2O", "NaCl"], [(360, {"H2O": KG, "NaCl": 1})], duty=q(2.6e6, "W"), pressure=q(0.2 * 1e5, "Pa")))
    assert not result.converged and result.issues[-1].code == "brine_boils_dry"


def test_search_and_flash_at_their_ends():
    assert rising_root(lambda x: math.log(x), 100.0, 1e-13) == pytest.approx(1.0)
    with pytest.raises(Dry):
        rising_root(lambda x: x - 5 if x < 3 else (_ for _ in ()).throw(ArithmeticError()), 1.0, 1e-12)
    assert isinstance(flash({"CO2": 1.0}, 0.0, 298.15, 1e5, precipitate=True, species=("CO2",)), dict)  # gas without a drop
    still = flash({"Na+": 1.0, "Cl-": 1.0}, 1.0, 298.15, 1e5, precipitate=True, species=())
    assert not still.gas
