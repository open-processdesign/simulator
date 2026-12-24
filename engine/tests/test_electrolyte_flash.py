"""Evaporation, crystallisation and heat of salt solutions (T350, T351)."""

import json
import math
import random
from dataclasses import asdict

import pytest

from opd_engine.calc import run
from opd_engine.calc.electrolyte_flash import Brine, R, _ln_k, _solid_ln_k, heat_of_change, molar_mass, vaporisation
from opd_engine.data.electrolytes import IONS, SOLIDS, SPECIES
from opd_engine.electrolytes import SUBSTANCES, _amounts


def flash(salts, ok=True, **more):
    a = run("electrolyte_flash", None, {"substances": [{"formula": f, "molality": m} for f, m in salts], "water_flow": 1.0, "feed_temperature": 298.15, **more})
    json.dumps(a, allow_nan=False, default=asdict)
    assert a["ok"] is ok, a["issues"]
    return a


def value(a, name):
    return a["values"][name]["value"]


@pytest.mark.parametrize("pressure,low,high", [(98200, 107.4, 107.9), (98950, 107.4, 107.9)])
def test_boiling_temperature_of_saturated_brine(pressure, low, high):
    """J. A. Rard, UCRL-TR-217415 (2005), table 1: 107.4 to 107.9 °C at 0.982 to 0.9895 bar, with 0.5 °C uncertainty."""
    a = flash([("NaCl", 6)], given="evaporated", evaporated=0.3, pressure=pressure)
    assert a["tables"]["crystals"]["rows"]
    assert low - 0.5 < value(a, "end_temperature") - 273.15 < high + 0.5


@pytest.mark.parametrize("molality,pressure", [(0.5, 0.996e5), (1.0, 0.979e5)])
def test_vapour_pressure_of_brine_at_100_celsius(molality, pressure):
    """J. L. Haas, U.S. Geological Survey Bulletin 1421-A (1976), tables 2 and 4."""
    assert value(flash([("NaCl", molality)], temperature=373.15, pressure=2e5), "vapour_pressure") == pytest.approx(pressure, rel=0.002)


@pytest.mark.parametrize("mineral,measured,within", [("Halite", 3853, 0.04), ("Sylvite", 4115 * 4.184, 0.07)])
def test_heat_of_solution_from_the_solubility(mineral, measured, within):
    """At infinite dilution and 25 °C. NaCl: D. G. Archer, J. Phys. Chem. Ref. Data 21 (1992) 793. KCl: V. B. Parker, NSRDS-NBS 2 (1965)."""
    T, d = 298.15, 0.05
    assert R * T * T * (_solid_ln_k(mineral, T + d) - _solid_ln_k(mineral, T - d)) / (2 * d) == pytest.approx(measured, rel=within)


def test_heat_of_vaporisation_is_that_of_the_steam_tables():
    assert vaporisation(373.124) == pytest.approx(2256.5e3, rel=1e-3)  # IAPWS-95


def test_water_alone():
    """Hardly any salt: sensible heat plus latent heat, and water's boiling point."""
    a = flash([("NaCl", 1e-3)], given="evaporated", evaporated=0.5)
    assert value(a, "end_temperature") == pytest.approx(373.124, abs=0.02)
    assert value(a, "heat") == pytest.approx((419.06 - 104.92 + 0.5 * 2256.5) * 1e3, rel=2e-3)  # enthalpies of saturated water, IAPWS


@pytest.mark.parametrize("salts,more", [([("NaCl", 4)], {"given": "evaporated", "evaporated": 0.6}), ([("KCl", 6)], {"feed_temperature": 353.15, "temperature": 293.15}),
                                        ([("NaCl", 1), ("KCl", 1)], {"given": "evaporated", "evaporated": 0.3, "pressure": 3e4})])
def test_the_heat_leads_back_to_the_state(salts, more):
    a = flash(salts, **more)
    b = flash(salts, **{**more, "given": "duty", "duty": value(a, "heat")})
    for name in ("end_temperature", "vapour_flow", "crystal_flow"):
        assert value(b, name) == pytest.approx(value(a, name), rel=1e-6, abs=1e-8)


@pytest.mark.parametrize("salt,molality,low,high", [("KCl", 6.0, 10e3, 20e3), ("NaCl", 6.6, 0.5e3, 4e3)])
def test_heat_released_by_crystals_that_settle(salt, molality, low, high):
    """At 20 °C, per mole of salt: positive, and less than the heat of solution at infinite dilution (17.2 and 3.85 kJ/mol) by the heat of dilution."""
    brine = Brine(_amounts([(SUBSTANCES[salt], molality)]), 1.0, 1 + molality * molar_mass(salt))
    end = brine.at(293.15)
    released = -heat_of_change(brine.at(293.15, precipitate=False), end) / sum(end.solids.values())
    assert low < released < high


def test_balances_of_random_solutions():
    rnd = random.Random(7)
    for _ in range(12):
        salts = [(f, rnd.uniform(0.1, 2.5)) for f in rnd.sample(["NaCl", "KCl", "Na2SO4", "MgCl2", "K2SO4"], 2)]
        a = flash(salts, given="evaporated", evaporated=rnd.uniform(0.1, 0.6), pressure=rnd.uniform(1e4, 1e5))
        mass = 1 + sum(n * molar_mass(f) for f, n in salts)
        assert sum(value(a, k) for k in ("vapour_flow", "liquid_flow", "crystal_flow")) == pytest.approx(mass, rel=1e-12)
        assert value(a, "vapour_pressure") == pytest.approx(a_pressure(a), rel=1e-6)
        liquid = {row[0]: row[2] for row in a["tables"]["liquid"]["rows"]}
        solid = {row[0]: row[3] for row in a.get("tables", {}).get("crystals", {"rows": []})["rows"]}
        for ion, formulas in (("Cl-", {"NaCl": 1, "KCl": 1, "MgCl2": 2}), ("K+", {"KCl": 1, "K2SO4": 2})):
            fed = sum(n * formulas.get(f, 0) for f, n in salts)
            assert liquid.get(ion, 0) + sum(n * SOLIDS[name][1].get(ion, 0) for name, n in solid.items()) == pytest.approx(fed, rel=1e-5, abs=1e-7)


def a_pressure(a):
    from chemicals.iapws import Psat_IAPWS
    return value(a, "water_activity") * Psat_IAPWS(value(a, "end_temperature"))


def test_a_solution_that_does_not_boil_only_warms():
    a = flash([("NaCl", 1)], temperature=323.15)
    assert value(a, "vapour_flow") == 0 and "crystals" not in a["tables"] and "boiling_rise" not in a["values"]
    assert value(a, "heat") == pytest.approx(3.8e3 * 25 * 1.0584, rel=0.05)  # about 3.8 kJ/(kg·K) for 5.5 % NaCl


@pytest.mark.parametrize("salts,more,code", [
    ([("NaCl", 4)], {"temperature": 385.0}, "electrolyte_dry"),
    ([("NaCl", 4)], {"feed_temperature": 378.15, "pressure": 5e4, "given": "evaporated", "evaporated": 0.1}, "electrolyte_feed_boils"),
    ([("NaCl", 1)], {"given": "duty", "duty": -1e7}, "electrolyte_too_cold"),
    ([("XYZ", 1)], {"temperature": 300.0}, "unknown_substance"),
    ([], {"temperature": 300.0}, "missing_spec"),
])
def test_refuses(salts, more, code):
    assert [i.code for i in flash(salts, ok=False, **more)["issues"]] == [code]


def test_warns_of_gases_that_would_leave():
    a = flash([("NaCl", 1), ("NH3", 0.5)], given="evaporated", evaporated=0.2)
    assert {"electrolyte_gases_stay", "electrolyte_no_heat_capacity"} <= {i.code for i in a["issues"]}
    assert "heat" not in a["values"]  # the state holds, the heat is left out


def test_molar_masses():
    assert molar_mass("Na2SO4:10H2O") == pytest.approx(0.32220, abs=2e-5) and math.isclose(molar_mass("(NH4)2SO4"), 0.13214, abs_tol=2e-5)


@pytest.mark.parametrize("species,within", [("OH-", 0.01), ("HCO3-", 0.03)])
def test_heats_of_reaction_from_the_constants(species, within):
    """The change of the constants with temperature against the table of enthalpies of formation, 25 °C."""
    T, d = 298.15, 0.05
    heat = R * T * T * (_ln_k(species, T + d) - _ln_k(species, T - d)) / (2 * d)
    formation = {**{name: row[0] for name, row in IONS.items()}, "H2O": -285830.0}
    assert heat == pytest.approx(formation[species] - sum(n * formation[i] for i, n in SPECIES[species][0].items()), rel=within)
