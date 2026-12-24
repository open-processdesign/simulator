"""Flory–Huggins polymer solutions (T336). The checks are exact limits of the theory; the open measured table that
was found (Kamide et al., Polym. J. 1980) does not state the solvent and polymer volumes it was reduced with."""

import math

import pytest

from opd_engine.calc import run
from opd_engine.calc.polymer import R, binodal, critical, polymer, solvent, spinodal

BASE = {"molar_mass": 100.0, "polymer_density": 1050.0, "solvent_volume": 1.069e-4, "chi": 0.45, "temperature": 298.15, "volume_fraction": 0.1}


def value(answer, name):
    return answer["values"][name]["value"]


def test_dilute_solution_follows_van_t_hoff():
    """Π → c R T / M, with c = φ ρ."""
    phi = 1e-7
    answer = run("polymer_solution", None, {**BASE, "volume_fraction": phi})
    assert value(answer, "osmotic_pressure") == pytest.approx(phi * 1050.0 * R * 298.15 / 100.0, rel=1e-3)


def test_theta_solvent_has_no_second_virial_coefficient():
    """At χ = 1/2 the φ² term is gone: ln a1 + φ/r = −φ³/3 − …"""
    r = 1000.0
    for phi in (5e-4, 9.99e-4, 1.01e-3, 5e-3):
        assert solvent(phi, r, 0.5) + phi / r == pytest.approx(-phi**3 / 3 - phi**4 / 4 - phi**5 / 5, rel=1e-6)


@pytest.mark.parametrize("r, chi", [(1.0, 1.5), (50.0, 0.9), (891.0, 0.6)])
def test_gibbs_duhem(r, chi):
    """(1 − φ) d ln a1 + (φ/r) d ln a2 = 0, by moles of a unit of volume."""
    for phi in (0.05, 0.4, 0.9):
        h = 1e-6
        d1, d2 = ((f(phi + h, r, chi) - f(phi - h, r, chi)) / (2 * h) for f in (solvent, polymer))
        assert (1 - phi) * d1 + phi / r * d2 == pytest.approx(0, abs=1e-7 * abs(d1) + 1e-9)


def test_equal_sizes_have_the_exact_binodal():
    """For r = 1, χ = ln((1 − φ)/φ) / (1 − 2φ)."""
    for phi in (0.02, 0.1, 0.3):
        chi = math.log((1 - phi) / phi) / (1 - 2 * phi)
        assert binodal(1.0, chi) == pytest.approx((phi, 1 - phi), rel=1e-7)


@pytest.mark.parametrize("r, chi", [(100.0, 0.7), (891.0, 0.6), (1e4, 0.54)])
def test_both_liquids_are_in_equilibrium(r, chi):
    dilute, dense = binodal(r, chi)
    low, high = spinodal(r, chi)
    assert 0 < dilute < low < critical(r)[0] < high < dense < 1
    assert solvent(dilute, r, chi) == pytest.approx(solvent(dense, r, chi), rel=1e-6)
    assert polymer(dilute, r, chi) == pytest.approx(polymer(dense, r, chi), abs=1e-6 * r)
    for phi in (low, high):
        assert 1 / (r * phi) + 1 / (1 - phi) == pytest.approx(2 * chi, rel=1e-9)


def test_a_very_poor_solvent_holds_no_polymer():
    dilute, dense = binodal(1e4, 1.0)
    assert dilute == 0.0 and solvent(dense, 1e4, 1.0) == pytest.approx(0, abs=1e-12)


def test_binodal_closes_at_the_critical_point():
    r = 400.0
    phi_c, chi_c = critical(r)
    assert (phi_c, chi_c) == pytest.approx((1 / 21, 0.55125))
    assert binodal(r, 0.999 * chi_c) is None
    near = binodal(r, 1.0005 * chi_c)
    assert near[0] < phi_c < near[1] and near[1] - near[0] < 0.06


def test_answer_names_the_two_liquids():
    good, poor = (run("polymer_solution", None, {**BASE, "chi": chi}) for chi in (0.45, 0.6))
    assert good["ok"] and "dilute_fraction" not in good["values"] and not good["issues"]
    assert value(poor, "chain_length") == pytest.approx(100.0 / (1050.0 * 1.069e-4))
    share = value(poor, "concentrated_share")
    assert share * value(poor, "concentrated_fraction") + (1 - share) * value(poor, "dilute_fraction") == pytest.approx(0.1)
    assert [i.code for i in poor["issues"]] == ["polymer_two_liquids"]
    assert value(good, "solvent_activity") == pytest.approx(math.exp(-value(good, "osmotic_pressure") * 1.069e-4 / (R * 298.15)))


def test_input_limits():
    assert {i.code for i in run("polymer_solution", None, {**BASE, "volume_fraction": 1.0})["issues"]} == {"out_of_range"}
    assert {i.code for i in run("polymer_solution", None, {**BASE, "molar_mass": 0.05})["issues"]} == {"polymer_short_chain"}
    assert {i.code for i in run("polymer_solution", None, {**BASE, "extra": 1})["issues"]} == {"invalid_option"}
