"""Diffusion coefficients at the ends of temperature and pressure, at the limits and in other units (T575 to T578).

The equations are written out again here with the volumes and potential parameters that the tool reports or takes from its sources.
"""

import math

import pytest

pytest.importorskip("thermo")

from chemicals import MW, Vc
from chemicals.lennard_jones import collision_integral_Neufeld_Janzen_Aziz as omega
from test_diffusion import DOC, ok

from opd_engine.diffusion import lennard_jones

CAS = {c["id"]: c["cas"] for c in DOC["components"]}
GASES = [("n2", "co2"), ("n2", "water"), ("co2", "ethanol")]


def value(result, name):
    return result["values"][name]["value"]


def fuller(result, a, b, T, P):
    """Fuller, Schettler and Giddings: D = 0.00143 T^1.75 / (P √M (Σv_a^⅓ + Σv_b^⅓)²) in cm²/s with P in bar."""
    va, vb = result["diffusion"]["fuller_volumes"]
    M = 2 / (1 / MW(CAS[a]) + 1 / MW(CAS[b]))
    return 1e-4 * 0.00143 * T**1.75 / (P / 1e5 * math.sqrt(M) * (va ** (1 / 3) + vb ** (1 / 3)) ** 2)


@pytest.mark.parametrize("a, b", GASES)
@pytest.mark.parametrize("T, P", [(200.0, 101325.0), (1500.0, 101325.0), (400.0, 100.0), (400.0, 1e6)])
def test_fuller_over_temperature_and_pressure(a, b, T, P):
    r = ok(a=a, b=b, temperature=T, pressure=P)
    assert value(r, "gas_fuller") == pytest.approx(fuller(r, a, b, T, P), rel=2e-3)


@pytest.mark.parametrize("T, P", [(200.0, 101325.0), (1500.0, 101325.0), (400.0, 100.0), (400.0, 1e6)])
def test_chapman_enskog_over_temperature_and_pressure(T, P):
    r = ok(a="n2", b="co2", temperature=T, pressure=P)
    (e1, s1, _), (e2, s2, _) = (lennard_jones(CAS[i], 300.0, 5e6) for i in ("n2", "co2"))
    M, sigma = 2 / (1 / MW(CAS["n2"]) + 1 / MW(CAS["co2"])), (s1 + s2) / 2
    expected = 1e-4 * 0.00266 * T**1.5 / (P / 1e5 * math.sqrt(M) * sigma**2 * omega(T / math.sqrt(e1 * e2), 1, 1))
    assert value(r, "gas_chapman_enskog") == pytest.approx(expected, rel=1e-3)


@pytest.mark.parametrize("name, low, high", [("gas_fuller", 1.75, 1.75), ("gas_chapman_enskog", 1.5, 2.0)])
def test_gas_diffusion_powers_of_temperature_and_pressure(name, low, high):
    def D(T=500.0, P=101325.0):
        return value(ok(a="n2", b="co2", temperature=T, pressure=P), name)

    power = math.log(D(T=505.0) / D(T=495.0)) / math.log(505 / 495)
    assert low - 1e-6 <= power <= high + 1e-6
    assert D(P=202650.0) == pytest.approx(D() / 2, rel=1e-9)


@pytest.mark.parametrize("name", ["gas_fuller", "gas_chapman_enskog"])
def test_gas_diffusion_does_not_depend_on_the_order_or_the_composition(name):
    first = ok(a="n2", b="co2", temperature=350.0, fraction_a=0.1)
    second = ok(a="co2", b="n2", temperature=350.0, fraction_a=0.7)
    assert value(first, name) == pytest.approx(value(second, name), rel=1e-12)


def test_two_gas_equations_agree_for_nonpolar_gases():
    for T in (300.0, 600.0, 1000.0):
        r = ok(a="n2", b="co2", temperature=T)
        assert value(r, "gas_fuller") == pytest.approx(value(r, "gas_chapman_enskog"), rel=0.12)


@pytest.mark.parametrize("T", [275.0, 350.0])
def test_wilke_chang_over_temperature(T):
    """Wilke and Chang: D = 7.4e-8 √(φ M) T / (μ V^0.6) in cm²/s with μ in mPa·s; φ = 2.6 for water and 1.5 for ethanol."""
    r = ok(a="ethanol", b="water", temperature=T)
    for name, solute, solvent, phi, mu in (("liquid_a_in_b", "ethanol", "water", 2.6, "viscosity_b"), ("liquid_b_in_a", "water", "ethanol", 1.5, "viscosity_a")):
        volume = 0.285 * (Vc(CAS[solute]) * 1e6) ** 1.048  # Tyn and Calus, cm³/mol
        expected = 1e-4 * 7.4e-8 * math.sqrt(phi * MW(CAS[solvent])) * T / (value(r, mu) * 1e3 * volume**0.6)
        assert value(r, name) == pytest.approx(expected, rel=0.02)


def test_dilute_liquid_diffusion_grows_with_temperature_and_not_with_pressure():
    values = [value(ok(a="ethanol", b="water", temperature=T), "liquid_a_in_b") for T in (280.0, 310.0, 340.0)]
    assert values == sorted(values)
    pressed = value(ok(a="ethanol", b="water", temperature=310.0, pressure=9e5), "liquid_a_in_b")
    assert pressed == pytest.approx(values[1], rel=0.01)


@pytest.mark.parametrize("fraction", [0.0, 1.0])
def test_vignes_ends_at_the_dilute_values(fraction):
    r = ok(a="ethanol", b="water", temperature=310.0, fraction_a=fraction)
    assert value(r, "liquid_vignes") == pytest.approx(value(r, "liquid_b_in_a" if fraction else "liquid_a_in_b"), rel=1e-12)


@pytest.mark.parametrize("T", [275.0, 350.0])
def test_vignes_is_a_line_in_the_logarithm(T):
    ln = [math.log(value(ok(a="ethanol", b="water", temperature=T, fraction_a=x), "liquid_vignes")) for x in (.2, .4, .6)]
    assert ln[1] - ln[0] == pytest.approx(ln[2] - ln[1], abs=1e-12)


def test_vignes_of_the_exchanged_pair_is_the_same():
    one = ok(a="ethanol", b="water", temperature=310.0, fraction_a=0.2)
    other = ok(a="water", b="ethanol", temperature=310.0, fraction_a=0.8)
    assert value(one, "liquid_vignes") == pytest.approx(value(other, "liquid_vignes"), rel=1e-12)


def test_liquids_near_boiling_and_above_critical_temperature_say_so():
    hot = ok(a="ethanol", b="water", temperature=365.0)
    assert "diffusion_liquid_range" in {i["code"] for i in hot["issues"]}
    gas = ok(a="ethanol", b="water", temperature=600.0)
    assert "liquid_vignes" not in gas["values"] and "diffusion_no_liquid" in {i["code"] for i in gas["issues"]}
