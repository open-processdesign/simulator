"""Hydrate of gas mixtures (T355, T1302). Measurements: methane as in `methane_hydrate.py`; carbon dioxide, Kimura et al., Molecules 26 (2021), PMC8306263, table 2;
carbon dioxide with methane, Energies 11 (2018) 1984, table 3 (feed gas; the vessel holds excess water).
Beside ice and for more mixtures, the sources stand at the tests. No constant was changed for any of them."""

import math

import pytest

pytest.importorskip("thermo")

from opd_engine.calc import run  # noqa: E402
from opd_engine.calc.gas_hydrate import Hydrate, dry_gas, ln_ice_activity  # noqa: E402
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
    assert m.excess(g.T0, 0.0)["I"] == pytest.approx(-1264.0 / (g.R * g.T0), abs=1e-4) and math.isfinite(slope)
    # Beside ice the heat of fusion is added: the lattice then differs from ice by about 1.15 (I) and 0.81 kJ/mol (II).
    for name, heat in (("I", 1149.0), ("II", 806.0)):
        cold = (m.excess(g.T0 - 0.05, 0.0)[name] - m.excess(g.T0 - 0.15, 0.0)[name]) / 0.1
        assert cold * g.R * (g.T0 - 0.1) ** 2 == pytest.approx(heat, abs=2)


def test_activity_of_water_beside_ice():
    """IAPWS: ice melts at 273.153 K and 0.1 MPa, at 270 K and 41.7 MPa and at 271.15 K and 26.7 MPa (equation 1 of R14-08); supercooled water at 253.15 K and 1 atm has 1.2154 times the vapour pressure of ice
    (Murphy and Koop, Q. J. R. Meteorol. Soc. 131 (2005) 1539, equations 7 and 10)."""
    def melting(T):  # MPa, R14-08 equation 1
        return 611.657e-6 * (1 + sum(a * (1 - (T / 273.16) ** b) for a, b in ((0.119539337e7, 3.0), (0.808183159e5, 25.75), (0.333826860e4, 103.75))))

    for T in (272.65, 271.15, 270.15):
        assert ln_ice_activity(T, 1e6 * melting(T)) == pytest.approx(0, abs=2.2e-3)  # 0.2 K at 270.15 K and 39 MPa
    for T in (263.15, 253.15, 243.15):
        ice = math.exp(9.550426 - 5723.265 / T + 3.53068 * math.log(T) - 0.00728332 * T)
        liquid = math.exp(54.842763 - 6763.22 / T - 4.210 * math.log(T) + 0.000367 * T + math.tanh(0.0415 * (T - 218.8)) * (53.878 - 1331.22 / T - 9.44523 * math.log(T) + 0.014025 * T))
        assert math.exp(ln_ice_activity(T, 101325.0)) == pytest.approx(ice / liquid, rel=0.005)


# K and MPa. Methane: Circone, Kirby and Stern, J. Phys. Chem. B 109 (2005) 9468 (U.S. Geological Survey), table 1, from the published data, and the quadruple point.
# At 0.1 MPa: Melnikov, Nesterov and Reshetnikov, Proc. 8th Int. Conf. on Permafrost (2003), -82, -34 and -14 °C.
@pytest.mark.parametrize("gas, T, P, limit", [("methane", 263.09, 1.9, 0.05), ("methane", 268.15, 2.1, 0.05), ("methane", 272.85, 2.55, 0.05), ("methane", 191.15, 0.1, 0.07), ("ethane", 239.15, 0.1, 0.05), ("propane", 259.15, 0.1, 0.13)])
def test_beside_ice(gas, T, P, limit):
    assert model(**{gas: 1.0}).pressure(T) == pytest.approx(P * 1e6, rel=limit)


# Chen et al., Ind. Eng. Chem. Res. (2015), doi 10.1021/acs.iecr.5b00350 (accepted manuscript at the National Research Council Canada): CO2 with H2S, gas analysed; the four points with 0.05 to 0.09 % SO2 count as carbon dioxide.
@pytest.mark.parametrize("h2s, T, P", [(0, 263.15, 0.73), (0, 266.15, 0.81), (0, 269.15, 0.91), (0, 272.15, 1.08), (0.0020, 263.15, 0.73), (0.0049, 268.15, 0.87), (0.0067, 273.15, 1.16), (0.0117, 278.15, 2.06), (0.0185, 283.15, 3.59),
                                       (0.0267, 278.15, 1.82), (0.0376, 281.15, 2.21), (0.0763, 284.15, 2.29)])
def test_carbon_dioxide_with_hydrogen_sulfide(h2s, T, P):
    found = model(co2=1 - h2s, h2s=h2s) if h2s else model(co2=1.0)
    assert found.pressure(T) == pytest.approx(P * 1e6, rel=0.09) and found.temperature(P * 1e6) == pytest.approx(T, abs=1)


def test_methane_with_nitrogen_and_carbon_dioxide():
    """Sadeq et al., J. Nat. Gas Sci. Eng. 38 (2017) 59, tables 4 to 6 (feed gas, excess water): 47 points from 5 to 25 MPa. The mixtures with 31 and 36 % nitrogen lie 1 K apart, more than any
    model gives for 5 %, so single points are no better than that."""
    P = (5, 7.5, 10, 15, 20, 25)
    rows = [({"methane": 1.0}, (279.45, 283.25, 285.75, 289.05, 291.18, 292.95))]
    rows += [({"methane": 1 - y, "nitrogen": y}, t) for y, t in ((0.10, (278.65, 282.8, 285.15, 288.85, 290.85, 292.75)), (0.20, (None, 282.15, 284.85, 288.25, 290.35, 291.5)), (0.31, (277.8, 281.6, 284.25, 287.85, 289.85, 291.25)),
                                                                (0.36, (276.75, 280.35, 282.95, 286.3, 288.8, 290.15)))]
    rows += [({"methane": 1 - y, "co2": y}, t) for y, t in ((0.10, (280.55, 283.95, 286.75, 289.65, 291.8, 293.35)), (0.16, (281.45, 284.95, 287.35, 290.55, 292.25, 293.5)), (0.20, (282.05, 285.55, 287.95, 290.85, 292.75, 293.95)))]
    misses = [model(**z).temperature(p * 1e6) - t for z, found in rows for p, t in zip(P, found) if t]
    assert len(misses) == 47 and max(map(abs, misses)) < 1.4 and abs(sum(misses) / 47) < 0.4


def test_carbon_dioxide_in_much_nitrogen():
    """The same article, table 6: 36 and 26 % carbon dioxide in nitrogen. The model lies 0.1 to 1.5 K low, most at 5 MPa, as for methane with
    much nitrogen. Carbon dioxide that the water takes out of the gas would act the other way, so the constants of nitrogen are the likely cause."""
    for y, found in ((0.36, (277.8, 280.1, 281.6, 283.3, 284.45)), (0.26, (275.75, 278.65, 280.6, 282.75, 283.9))):
        misses = [model(co2=y, nitrogen=1 - y).temperature(p * 1e6) - t for p, t in zip((5, 7.5, 10, 15, 20), found)]
        assert max(map(abs, misses)) < 1.5


# Holder and Hand, AIChE J. 28 (1982) 440, table 9: mole fractions of methane, ethane and propane in the gas, K, kPa.
NATURAL = [((0.364, 0.541, 0.095), ((281.4, 1720), (282.5, 2010), (283.8, 2340), (285.0, 2760))), ((0.454, 0.457, 0.089), ((275.8, 920), (280.8, 1680), (282.1, 1880), (285.2, 2760))),
           ((0.174, 0.705, 0.121), ((279.8, 1250), (280.5, 1390), (281.4, 1590), (282.2, 1780), (284.0, 2170)))]


def test_methane_ethane_and_propane():
    misses = [[model(methane=a, ethane=b, propane=c).pressure(T) / (1e3 * P) - 1 for T, P in points] for (a, b, c), points in NATURAL]
    assert max(map(abs, misses[0])) < 0.05 and max(map(abs, misses[1])) < 0.20
    # Known difference: with 70 % ethane, close to where structures I and II change places, the pressure is 20 to 27 % too high (1.4 to 1.7 K).
    assert 0.15 < min(misses[2]) and max(misses[2]) < 0.30


def test_water_per_molecule_of_gas():
    """Circone, Kirby and Stern: 5.99 ± 0.07 (5.83 to 6.10) for methane at equilibrium from 263 to 285 K. The constants fill the small cage too little: 2 to 9 % too much water. A full lattice has 5.75."""
    m = model(methane=1.0)
    for T in (273.15, 277.15, 281.15, 285.15):
        found = m.hydration_number(T, m.pressure(T), "I")
        assert 5.75 < found and found == pytest.approx(5.99, rel=0.09)
    assert model(propane=1.0).hydration_number(275.0, 3e5, "II") == pytest.approx(17, rel=0.02)  # only the large cages


def test_a_solute_still_protects_below_the_ice_point_until_water_freezes():
    """At 263 K ice has the activity 0.907: weaker solutions freeze and hydrate forms as beside ice, stronger ones protect."""
    ice, weak, strong = (model(a, methane=1.0).pressure(263.15) for a in (1.0, 0.95, 0.85))
    assert ice == pytest.approx(weak, rel=1e-9) and strong > 1.3 * ice


def test_the_tool():
    r = run("gas_hydrate", document(278.0, 6e6, methane=0.9, propane=0.05, hydrogen=0.03, water=0.02), {"stream": "S"})
    assert r["ok"] and {i["code"] if isinstance(i, dict) else i.code for i in r["issues"]} == {"hydrate_stable", "hydrate_inert"}
    assert r["values"]["margin"]["value"] < 0 and r["values"]["structure"]["value"] == 2
    cold = run("gas_hydrate", document(255.0, 6e6, methane=1.0), {"stream": "S"})
    assert "hydrate_ice" in {i["code"] if isinstance(i, dict) else i.code for i in cold["issues"]}
    assert r["columns"]["boundary"]["values"] == sorted(r["columns"]["boundary"]["values"])


@pytest.mark.parametrize("z, request_, code", [({"hydrogen": 0.9, "water": 0.1}, {}, "hydrate_no_former"), ({"methane": 1.0}, {"temperature": 185.0}, "out_of_range"),
                                               ({"methane": 1.0}, {"stream": "no"}, "solve_first")])
def test_refuses(z, request_, code):
    r = run("gas_hydrate", document(**z), {"stream": "S", **request_})
    assert not r["ok"] and [i["code"] if isinstance(i, dict) else i.code for i in r["issues"]] == [code]
