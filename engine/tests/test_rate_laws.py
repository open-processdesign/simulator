"""Reversible, Langmuir–Hinshelwood and per-catalyst-mass rate laws (T148), against closed forms."""

from __future__ import annotations

import math

import pytest

pytest.importorskip("thermo")

from test_kinetic_reactors import C4, ENGINE, ISOM, R, conversion, q, reactor_doc, solve  # noqa: E402

T, P = 400.0, 2e5
V0 = R * T / P  # m³/s for 1 mol/s of ideal gas
REVERSIBLE = {**ISOM, "reverse": {"k0": 0.2, "orders": {"ibutane": 1}}}


def run(kind, reaction, specs=None, **kwargs):
    specs = specs or {"volume": q(0.05, "m3")}
    return solve(reactor_doc(kind, {"temperature": q(T, "K"), **specs}, [reaction], **kwargs))


def test_first_order_reversible_reaction():
    tau, k = 0.05 / V0, 0.7
    assert conversion(run("pfr", REVERSIBLE)) == pytest.approx(0.5 / k * (1 - math.exp(-k * tau)), rel=1e-6)
    assert conversion(run("cstr", REVERSIBLE)) == pytest.approx(0.5 * tau / (1 + k * tau), rel=1e-6)


@pytest.mark.parametrize("basis,k0", [("concentration", 0.5), ("partial_pressure", 1e-4)])
@pytest.mark.parametrize("kind", ["cstr", "pfr"])
def test_a_large_reactor_reaches_thermodynamic_equilibrium(kind, basis, k0):
    reaction = {**ISOM, "k0": k0, "basis": basis, "equilibrium": {}}
    volume = 5e4 if kind == "cstr" else 5.0
    got = conversion(run(kind, reaction, {"volume": q(volume, "m3")}))
    expected = conversion(run("equilibrium_reactor", {"stoichiometry": ISOM["stoichiometry"]}, {"temperature": q(T, "K")}))
    assert got == pytest.approx(expected, rel=1e-4)


def test_equilibrium_with_a_change_in_moles():
    # Ethane → ethylene + hydrogen at 1100 K: K must be applied on the 1 bar standard state.
    comps = [{"id": n, "name": n, "cas": c} for n, c in (("ethane", "74-84-0"), ("ethylene", "74-85-1"), ("hydrogen", "1333-74-0"))]
    nu = {"ethane": -1, "ethylene": 1, "hydrogen": 1}
    z = {"ethane": 1.0, "ethylene": 0.0, "hydrogen": 0.0}

    def flow(kind, reaction, specs):
        doc = reactor_doc(kind, {"temperature": q(1100.0, "K"), **specs}, [reaction], comps=comps, z=z, T=1100.0)
        return solve(doc)["streams"]["S2"]["molar_flow"]["value"]

    expected = flow("equilibrium_reactor", {"stoichiometry": nu}, {})
    for extra in ({"k0": 5.0}, {"k0": 1e-3, "basis": "partial_pressure"}):
        law = {"stoichiometry": nu, "orders": {"ethane": 1}, "equilibrium": {}, **extra}
        assert flow("pfr", law, {"volume": q(20.0, "m3")}) == pytest.approx(expected, rel=1e-4)


def test_langmuir_hinshelwood_rate_in_a_packed_bed():
    # r' = k p_A / (1 + K_A p_A): W/F = [−ln(1−X)/P + K_A X] / k for A → B at constant T and P.
    k, K_A, X = 2e-6, 1.5e-5, 0.6
    W = (-math.log(1 - X) / P + K_A * X) / k
    reaction = {**ISOM, "k0": k, "basis": "partial_pressure", "per": "catalyst_mass",
                "adsorption": {"terms": [{"K0": K_A, "orders": {"nbutane": 1}}]}}
    results = run("pfr", reaction, {"catalyst_mass": q(W, "kg")})
    assert conversion(results) == pytest.approx(X, rel=1e-6)
    assert results["profiles"]["R-1"]["axis"]["name"] == "catalyst_mass"
    assert "space_time" not in results["units"]["R-1"]
    # The CSTR balance is X F = W r'(X).
    W_cstr = X * (1 + K_A * P * (1 - X)) / (k * P * (1 - X))
    assert conversion(run("cstr", reaction, {"catalyst_mass": q(W_cstr, "kg")})) == pytest.approx(X, rel=1e-6)


def test_catalyst_mass_with_a_volume_equals_a_rate_per_volume():
    per_mass = {**ISOM, "k0": 0.5 / 800, "per": "catalyst_mass"}
    results = run("pfr", per_mass, {"volume": q(0.05, "m3"), "catalyst_mass": q(40.0, "kg")})
    assert conversion(results) == pytest.approx(conversion(run("pfr", ISOM)), rel=1e-8)
    assert "space_time" in results["units"]["R-1"]


def test_adsorption_temperature_dependence_and_exponent():
    strong = {"terms": [{"K0": 1e-3, "dH": -2e4, "orders": {"ibutane": 1}}], "exponent": 2}
    X = conversion(run("cstr", {**ISOM, "adsorption": strong}))
    c = P / (R * T)
    K = 1e-3 * math.exp(2e4 / (R * T))
    assert X == pytest.approx(0.05 / V0 * 0.5 * (1 - X) / (1 + K * c * X) ** 2, rel=1e-6)


@pytest.mark.parametrize("change,specs,phase,code", [
    ({"per": "catalyst_mass"}, {"volume": q(0.05, "m3")}, "gas", "missing_spec"),
    ({"basis": "mass"}, None, "gas", "invalid_option"),
    ({"basis": "partial_pressure"}, None, "liquid", "invalid_option"),
    ({"equilibrium": {}}, None, "liquid", "invalid_option"),
    ({"equilibrium": {}, "orders": {}}, None, "gas", "equilibrium_orders"),
    ({"reverse": {"k0": -1}}, None, "gas", "invalid_option"),
    ({"adsorption": {"terms": [{"K0": 1, "orders": {"water": 1}}]}}, None, "gas", "invalid_option"),
])
def test_invalid_rate_laws(change, specs, phase, code):
    specs = {"temperature": q(T, "K"), **(specs or {"volume": q(0.05, "m3")})}
    result = ENGINE.simulate(reactor_doc("pfr", specs, [{**ISOM, **change}], comps=C4, phase=phase))
    assert not result.converged
    assert code in {i.code for i in result.issues}
