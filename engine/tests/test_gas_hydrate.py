"""Hydrate of gas mixtures (T355). Measurements: methane as in `methane_hydrate.py`; carbon dioxide, Kimura et al., Molecules 26 (2021), PMC8306263, table 2;
carbon dioxide with methane, Energies 11 (2018) 1984, table 3 (feed gas; the vessel holds excess water)."""

import math

import pytest

pytest.importorskip("thermo")

from opd_engine.calc import run  # noqa: E402
from opd_engine.calc.gas_hydrate import Hydrate, dry_gas  # noqa: E402
from opd_engine.calc.methane_hydrate import POINTS  # noqa: E402

NAMES = {"methane": "74-82-8", "ethane": "74-84-0", "propane": "74-98-6", "co2": "124-38-9", "nitrogen": "7727-37-9", "h2s": "7783-06-4", "water": "7732-18-5", "hydrogen": "1333-74-0",
         "butane": "106-97-8"}


def document(T=280.0, P=5e6, package="PR", **z):
    return {"components": [{"id": n, "name": n, "cas": NAMES[n]} for n in z], "thermo": {"package": package},
            "results": {"streams": {"S": {"temperature": {"value": T, "unit": "K"}, "pressure": {"value": P, "unit": "Pa"}, "molar_flow": {"value": 1.0, "unit": "mol/s"},
                                          "mole_fractions": z}}}}


def model(activity=1.0, **z):
    doc = document(**z)
    return Hydrate(*dry_gas(doc, doc["results"]["streams"]["S"]), activity)


@pytest.mark.parametrize("T, P", POINTS)
def test_methane(T, P):
    assert model(methane=1.0).pressure(T) == pytest.approx(P, rel=0.04)
    assert model(methane=1.0).structure(T, P) == "I"


@pytest.mark.parametrize("T, P", [(275.07, 1.534e6), (278.05, 2.196e6)])
def test_carbon_dioxide(T, P):
    assert model(co2=1.0).pressure(T) == pytest.approx(P, rel=0.04) and model(co2=1.0).temperature(P) == pytest.approx(T, abs=0.3)


@pytest.mark.parametrize("T, P", [(280.92, 3.41e6), (282.61, 4.291e6)])
def test_carbon_dioxide_with_methane(T, P):
    found = model(co2=0.8996, methane=0.1004)
    assert found.pressure(T) == pytest.approx(P, rel=0.07) and found.temperature(P) == pytest.approx(T, abs=0.6)


def test_a_little_propane_changes_the_structure_and_lowers_the_pressure():
    lean, rich = model(methane=1.0), model(methane=0.95, propane=0.05)
    assert rich.pressure(280.0) < 0.45 * lean.pressure(280.0)
    assert (lean.structure(280.0, 5e6), rich.structure(280.0, 1.5e6)) == ("I", "II")
    assert model(propane=1.0).structure(275.0, 3e5) == "II"


def test_line_temperature_and_pressure_belong_together():
    for m in (model(methane=0.9, ethane=0.06, propane=0.02, nitrogen=0.02), model(h2s=0.1, methane=0.9)):
        T = m.temperature(3e6)
        assert m.pressure(T) == pytest.approx(3e6, rel=1e-5)
        assert m.best(T - 1, 3e6) > 0 > m.best(T + 1, 3e6)


def test_inert_gas_dilutes_and_a_solute_in_the_water_protects():
    base = model(methane=1.0).temperature(8e6)
    assert model(methane=0.8, hydrogen=0.2).temperature(8e6) < base
    # depression with constant heat of dissociation: ΔT ≈ −(n R T²/Δh) ln a, with n Δh⁻¹ from the slope of the line and a solute that only lowers a_w
    assert 1.5 < base - model(activity=0.95, methane=1.0).temperature(8e6) < 5
    assert model(activity=0.90, methane=1.0).temperature(8e6) < model(activity=0.95, methane=1.0).temperature(8e6)


def test_derivative_with_temperature_is_that_of_the_enthalpy():
    """At constant fugacity the lattice term follows Gibbs and Helmholtz: d(Δμ/RT)/dT = −Δh/RT²."""
    from opd_engine.calc import gas_hydrate as g
    m = model(methane=1.0)
    m.fugacities = lambda T, P: [0.0]  # empty lattice
    h, T = 1e-3, 285.0
    slope = (m.excess(T + h, 0.0)["I"] - m.excess(T - h, 0.0)["I"]) / (2 * h)
    assert slope == pytest.approx((g.STRUCTURES["I"][1] + g.DELTA_CP * (T - g.T0)) / (g.R * T**2), rel=1e-6)
    assert m.excess(g.T0, 0.0)["I"] == pytest.approx(-1264.0 / (g.R * g.T0)) and math.isfinite(slope)


def test_the_tool():
    r = run("gas_hydrate", document(278.0, 6e6, methane=0.9, propane=0.05, hydrogen=0.03, water=0.02), {"stream": "S"})
    assert r["ok"] and {i["code"] if isinstance(i, dict) else i.code for i in r["issues"]} == {"hydrate_stable", "hydrate_inert"}
    assert r["values"]["margin"]["value"] < 0 and r["values"]["structure"]["value"] == 2
    assert r["columns"]["boundary"]["values"] == sorted(r["columns"]["boundary"]["values"])


@pytest.mark.parametrize("z, request_, code", [({"hydrogen": 0.9, "water": 0.1}, {}, "hydrate_no_former"), ({"methane": 1.0}, {"temperature": 260.0}, "out_of_range"),
                                               ({"methane": 1.0}, {"stream": "no"}, "solve_first")])
def test_refuses(z, request_, code):
    r = run("gas_hydrate", document(**z), {"stream": "S", **request_})
    assert not r["ok"] and [i["code"] if isinstance(i, dict) else i.code for i in r["issues"]] == [code]
