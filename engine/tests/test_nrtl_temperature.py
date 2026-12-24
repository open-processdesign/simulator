"""NRTL with τ_ij = a_ij + b_ij/T, fitted to boiling points and heats of mixing (T366).

The expected numbers are measurements typed from the articles' ThermoML records. The fits used them;
what the fits give for articles they did not see is in docs/VALIDATION.md.
"""

import math

import pytest

from opd_engine.adapters import vle_data
from opd_engine.adapters.reference import _Thermo, binary_parameter_table
from opd_engine.data import nrtl_temperature

from test_vle_data import ETHANOL, ETHYLENE_GLYCOL, TOLUENE, WATER, bubble, document

METHANOL, HEPTANE, ETHYL_ACETATE = "67-56-1", "142-82-5", "141-78-6"


def heat_of_mixing(cas, T, x, parameters=()):
    liquid = _Thermo(document("NRTL", *cas, parameters=parameters)).flasher.liquid
    H, first, second = (liquid.to(T=T, P=101325.0, zs=z).H() for z in ([x, 1 - x], [1.0, 0.0], [0.0, 1.0]))
    return H - x * first - (1 - x) * second


# K, mole fraction of the first, J/mol
@pytest.mark.parametrize(("cas", "T", "x", "measured", "within"), [
    ((METHANOL, WATER), 298.15, 0.30, -850.0, 90),  # 10.1016/j.tca.2006.02.028
    ((METHANOL, WATER), 298.15, 0.70, -583.0, 90),
    ((ETHYLENE_GLYCOL, ETHANOL), 298.15, 0.4611, 402.66, 50),  # 10.1021/je030207i
    ((ETHYLENE_GLYCOL, ETHANOL), 323.15, 0.4611, 463.86, 50),
    ((ETHYL_ACETATE, ETHANOL), 298.15, 0.45, 1189.0, 90),  # 10.1021/je200595b
    ((ETHYL_ACETATE, ETHANOL), 413.15, 0.3745, 1725.0, 90),  # 10.1016/j.fluid.2014.05.031
    ((TOLUENE, HEPTANE), 298.15, 0.45479, 541.0, 10),  # 10.1021/je400184t
])
def test_heat_of_mixing(cas, T, x, measured, within):
    assert heat_of_mixing(cas, T, x) == pytest.approx(measured, abs=within)


# K, x, y of methanol, kPa: 1 atm data of Gmehling and Onken (DECHEMA vol. 1, p. 60), which the fit did not use
@pytest.mark.parametrize(("T", "x", "y"), [(358.55, 0.129, 0.488), (352.25, 0.268, 0.648), (346.35, 0.502, 0.785), (341.25, 0.790, 0.910)])
def test_methanol_water_against_data_outside_the_fit(T, x, y):
    P, vapor = bubble("NRTL", (METHANOL, WATER), T, (x, 1 - x))
    assert P == pytest.approx(101325, rel=0.02) and vapor[0] == pytest.approx(y, abs=0.012)


def test_ethanol_and_water_keep_b_over_t():
    """The heat of mixing changes its sign twice along the composition. A fit that follows it as far as NRTL can moves the azeotrope the wrong
    way under pressure, so the pair is left out (D434)."""
    assert vle_data.activity("NRTL", ETHANOL, WATER) is None


def test_heat_of_mixing_belongs_to_the_activity_coefficients():
    """Gibbs–Helmholtz: H^E = −R T² Σ x ∂ln γ/∂T, here by differences."""
    cas, T, x = (METHANOL, WATER), 330.0, [0.4, 0.6]
    liquid = _Thermo(document("NRTL", *cas)).flasher.liquid
    up, down = ([math.log(g) for g in liquid.to(T=T + d, P=101325.0, zs=x).gammas()] for d in (0.05, -0.05))
    slope = sum(z * (a - b) / 0.1 for z, a, b in zip(x, up, down))
    assert heat_of_mixing(cas, T, x[0]) == pytest.approx(-8.31446 * T**2 * slope, rel=1e-3)


def values(document):
    return {(r["name"], r["i"], r["j"]): r["value"] for r in binary_parameter_table(document)}


def test_the_table_shows_both_terms_in_either_order():
    one, other = values(document("NRTL", METHANOL, WATER)), values(document("NRTL", WATER, METHANOL))
    for name in ("nrtl_a", "nrtl_b"):
        assert one[name, "c0", "c1"] == other[name, "c1", "c0"] != 0 and one[name, "c1", "c0"] == other[name, "c0", "c1"]


def test_a_document_with_b_only_means_b_over_t():
    """Files saved before a_ij existed, and values of a book, keep their meaning; the value that is not typed belongs to b/T too."""
    own = [{"i": "c0", "j": "c1", "name": "nrtl_b", "value": -95.13, "source": "user"}]
    rows, plain = values(document("NRTL", METHANOL, WATER, parameters=own)), vle_data.activity("NRTL", METHANOL, WATER, wide=False)
    assert rows["nrtl_a", "c0", "c1"] == rows["nrtl_a", "c1", "c0"] == 0 and rows["nrtl_b", "c0", "c1"] == -95.13
    assert plain is None and rows["nrtl_b", "c1", "c0"] == pytest.approx(398.95, abs=0.1)  # ChemSep
    both = values(document("NRTL", METHANOL, WATER, parameters=[*own, {"i": "c0", "j": "c1", "name": "nrtl_a", "value": 0.5, "source": "user"}]))
    fitted = vle_data.activity("NRTL", METHANOL, WATER)
    assert both["nrtl_a", "c0", "c1"] == 0.5 and both["nrtl_a", "c1", "c0"] == fitted.a[1] and both["nrtl_b", "c1", "c0"] == fitted.b[1]


def test_typed_parameters_reach_the_liquid():
    """τ12 = 0.5 + 100/T, τ21 = −0.2 + 200/T, α = 0.3 at 350 K: ln γ by the equations of Renon and Prausnitz."""
    T, x, alpha = 350.0, (0.3, 0.7), 0.3
    given = {("nrtl_a", 0, 1): 0.5, ("nrtl_b", 0, 1): 100.0, ("nrtl_a", 1, 0): -0.2, ("nrtl_b", 1, 0): 200.0, ("nrtl_alpha", 0, 1): alpha}
    parameters = [{"i": f"c{i}", "j": f"c{j}", "name": n, "value": v, "source": "user"} for (n, i, j), v in given.items()]
    t12, t21 = 0.5 + 100 / T, -0.2 + 200 / T
    G12, G21 = math.exp(-alpha * t12), math.exp(-alpha * t21)
    first = x[1]**2 * (t21 * (G21 / (x[0] + x[1] * G21))**2 + t12 * G12 / (x[1] + x[0] * G12)**2)
    second = x[0]**2 * (t12 * (G12 / (x[1] + x[0] * G12))**2 + t21 * G21 / (x[0] + x[1] * G21)**2)
    liquid = _Thermo(document("NRTL", METHANOL, WATER, parameters=parameters)).flasher.liquid.to(T=T, P=1e5, zs=list(x))
    assert [math.log(g) for g in liquid.gammas()] == pytest.approx([first, second], rel=1e-9)


def test_every_row_can_be_read():
    count = len(nrtl_temperature.ARTICLES.splitlines())
    for line in nrtl_temperature.ROWS.splitlines():
        head, numbers, articles = line.split("|")
        i, j = head.split()
        b12, b21, alpha, a12, a21, points, low, high, deviation, _ = map(float, numbers.split())
        assert i < j and alpha in (0.2, 0.3, 0.47) and max(map(abs, (b12, b21))) < 5000 and max(map(abs, (a12, a21))) < 13
        assert points >= 5 and 100 < low <= high < 600 and 0 <= deviation < 12
        assert all(0 <= int(k) < count for k in articles.split())
        for T in (low, high):  # neither term may run away inside the range
            assert max(abs(a12 + b12 / T), abs(a21 + b21 / T)) < 12
