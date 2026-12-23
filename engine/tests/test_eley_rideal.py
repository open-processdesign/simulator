import json
import math

import pytest

from opd_engine.adapters.kinetics import eley_rideal, parse_rate_laws, rates


LAW = {"stoichiometry": {"A": -1, "B": -1, "C": 1}, "k0": 2,
       "eley_rideal": {"adsorbed": "A", "fluid": "B", "K0": 0.5,
                       "inhibitors": [{"component": "I", "K0": 0.25}, {"component": "J", "K0": 0.1}]}}
VALUES = {"A": 2, "B": 3, "C": 0, "I": 4, "J": 10}


def test_concentration_with_two_inhibitors():
    reaction = {**LAW, "k0_unit": "m3/(mol*s)"}
    result = eley_rideal({"temperature": 400, "basis_values": VALUES, "reaction": reaction})
    # Numerator 2*2*3 = 12; vacant-site denominator 1 + 1 + 1 + 1 = 4.
    assert result == {"ok": True, "rate": 3, "unit": "mol/(m3*s)", "issues": []}
    json.dumps(result, allow_nan=False)


def test_pressure_basis_temperature_and_catalyst_mass():
    # At 400 K these energies give Arrhenius multipliers 1/2 (Ea) and 2 (negative dH).
    energy = 8.314462618 * 400 * math.log(2)
    law = {**LAW, "Ea": energy, "basis": "partial_pressure", "per": "catalyst_mass",
           "k0_unit": "mol/(kg*s*Pa^2)",
           "eley_rideal": {"adsorbed": "A", "fluid": "B", "K0": 0.5, "K0_unit": "1/Pa", "dH": -energy}}
    # p_A = 2 Pa and p_B = 3 Pa. Rate = (1*2*3)/(1 + 1*2) = 2 mol/(kg*s).
    # The engine multiplies by a bed catalyst loading of 5 kg/m³ to give 10 mol/(m³*s).
    parsed = parse_rate_laws([law], ["A", "B", "C"])
    assert rates(parsed, 400, 10, [0.2, 0.3, 0.5], 0.1, density=5) == pytest.approx([10])


def test_zero_adsorption_is_the_same_power_law():
    power = {"stoichiometry": LAW["stoichiometry"], "k0": 2, "orders": {"A": 1, "B": 1}}
    er = {**LAW, "eley_rideal": {"adsorbed": "A", "fluid": "B", "K0": 0}}
    laws = parse_rate_laws([power, er], ["A", "B", "C"])
    assert rates(laws, 400, 1e5, [0.2, 0.3, 0.5], 0.1) == pytest.approx([12, 12])
    assert rates(laws, 400, 1e5, [0.2, 0, 0.8], 0.1) == [0.0, 0.0]


def test_cstr_uses_eley_rideal_law():
    pytest.importorskip("thermo")
    from test_kinetic_reactors import q, reactor_doc, solve

    comps = [{"id": "A", "name": "ethylene", "cas": "74-85-1"},
             {"id": "B", "name": "hydrogen", "cas": "1333-74-0"},
             {"id": "C", "name": "ethane", "cas": "74-84-0"}]
    law = {"stoichiometry": LAW["stoichiometry"], "k0": 1e-10, "basis": "partial_pressure",
           "eley_rideal": {"adsorbed": "A", "fluid": "B", "K0": 1e-5}}
    # For 1 mol/s each of A and B and 50% conversion, p_A = p_B = P/3.
    # At P=300 kPa, r = (1e-10*1e10)/(1 + 1e-5*1e5) = 0.5 mol/(m³*s),
    # so one cubic metre consumes 0.5 mol/s of A.
    doc = reactor_doc("cstr", {"temperature": q(400, "K"), "volume": q(1, "m3")}, [law],
                      comps=comps, z={"A": 0.5, "B": 0.5, "C": 0}, P=300000, F=2)
    assert solve(doc)["units"]["R-1"]["extent_1"]["value"] == pytest.approx(0.5)


def test_flowsheet_check_names_the_bad_option():
    pytest.importorskip("thermo")
    from opd_engine.adapters.reference import _check_kinetics
    from opd_engine.models import Unit

    def codes(law):
        unit = Unit(id="R-1", type="cstr", options={"reactions": [law]})
        return [(i.code, i.params["option"]) for i in _check_kinetics(unit, ["A", "B", "C", "I", "J"])]

    assert codes(LAW) == []
    bad = {**LAW, "eley_rideal": {"adsorbed": "A", "fluid": "A", "K0": 1}}
    assert codes(bad) == [("invalid_option", "eley_rideal reactants 1")]


@pytest.mark.parametrize("changes", [
    {"k0": -1}, {"Ea": -1}, {"k0_unit": "1/s"}, {"orders": {"A": 1}},
    {"reverse": {"k0": 2}}, {"eley_rideal": {"adsorbed": "B", "fluid": "B", "K0": 1}},
    {"eley_rideal": {"adsorbed": "A", "fluid": "B", "K0": -1}},
    {"eley_rideal": {"adsorbed": "A", "fluid": "B", "K0": 1, "K0_unit": "1/Pa"}},
    {"eley_rideal": {"adsorbed": "A", "fluid": "B", "K0": 1,
                    "inhibitors": [{"component": "unknown", "K0": 1}]}},
])
def test_invalid_reaction(changes):
    result = eley_rideal({"temperature": 400, "basis_values": VALUES, "reaction": {**LAW, **changes}})
    assert not result["ok"]
    assert result["issues"][0]["code"] == "invalid_option"
    json.dumps(result, allow_nan=False)
