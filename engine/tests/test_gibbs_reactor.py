"""Element-constrained equilibrium without a user-supplied reaction list."""

import pytest

from test_equilibrium_reactor import ENGINE, WGS, WGS_RXN, doc, q, solve


def gibbs_doc(components, z, T, P=1e5, package="IDEAL"):
    case = doc(components, [], z, {"temperature": q(T, "K")}, T=T, P=P, package=package)
    case["units"][1]["type"] = "gibbs_reactor"
    case["units"][1].pop("options")
    return case


def test_gibbs_reactor_matches_a_single_reaction_and_its_heat_duty():
    z = {"co": 0.4, "h2o": 0.6}
    expected = solve(doc(WGS, [WGS_RXN], z, {"temperature": q(700, "K")}, T=700))
    out = solve(gibbs_doc(WGS, z, 700))
    assert out["streams"]["S2"]["mole_fractions"] == pytest.approx(expected["streams"]["S2"]["mole_fractions"], abs=1e-6)
    assert out["units"]["R-1"]["duty"]["value"] == pytest.approx(expected["units"]["R-1"]["duty"]["value"], rel=1e-5)


def test_gibbs_reactor_matches_two_simultaneous_equilibria():
    components = WGS + [{"id": "ch4", "name": "methane", "cas": "74-82-8"}]
    reforming = {"stoichiometry": {"ch4": -1, "h2o": -1, "co": 1, "h2": 3}}
    z = {"ch4": 0.25, "h2o": 0.75}
    expected = solve(doc(components, [reforming, WGS_RXN], z, {"temperature": q(1000, "K")}, T=1000, P=2e5))
    out = solve(gibbs_doc(components, z, 1000, P=2e5))
    assert out["streams"]["S2"]["mole_fractions"] == pytest.approx(expected["streams"]["S2"]["mole_fractions"], abs=1e-6)
    assert out["streams"]["S2"]["molar_flow"]["value"] == pytest.approx(expected["streams"]["S2"]["molar_flow"]["value"])


def test_gibbs_reactor_cannot_create_elements_absent_from_feed():
    comps = WGS + [{"id": "nitrogen", "name": "nitrogen", "cas": "7727-37-9"}]
    result = solve(gibbs_doc(comps, {"co": 0.4, "h2o": 0.6}, 700))
    assert result["streams"]["S2"]["mole_fractions"]["nitrogen"] == 0


def test_gibbs_reactor_rejects_a_non_ideal_property_method():
    issues = ENGINE.validate(gibbs_doc(WGS, {"co": 0.4, "h2o": 0.6}, 700, package="PR"))
    assert any(issue.code == "gibbs_requires_ideal" for issue in issues)
