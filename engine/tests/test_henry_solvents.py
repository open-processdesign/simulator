"""Measured Henry's law constants outside water (T368); nitrogen against an evaluation is in test_henry.py."""

import math

from opd_engine.adapters import henry

CO2, O2, N2, H2, CH4 = "124-38-9", "7782-44-7", "7727-37-9", "1333-74-0", "74-82-8"
METHANOL, WATER = "67-56-1", "7732-18-5"


def constant(solute, solvent, T):
    return math.exp(henry._ln(henry.henry(solute, solvent).coefficients, T)) / 1e5  # bar


def test_the_reference_names_the_range():
    assert henry.henry(CH4, METHANOL).reference.startswith("NIST ThermoML, 273–295 K, doi 10.")


def test_water_keeps_its_evaluated_constants():
    for gas in (CO2, O2, N2, H2, CH4):
        assert "ThermoML" not in henry.henry(gas, WATER).reference


def test_every_row_gives_a_sensible_constant():
    for pair, rest in henry._measured_rows().items():
        low, high = map(float, rest.split("|")[0].split()[4:6])
        for T in (low, high):
            assert 1e-9 < constant(*pair.split(), T) < 1e5
        assert float(rest.split("|")[0].split()[6]) <= 10.0


def test_measured_constants_agree_with_peng_robinson_fitted_to_other_data():
    """Where the k_ij comes from the archive as well, half of the constants meet the equation within 10 %."""
    ratios = []
    for pair in henry._measured_rows():
        solute, solvent = pair.split()
        other = henry._by_equation_of_state(solute, solvent) if solvent != WATER else None
        if other and "ThermoML" in other.reference:
            low, high = map(float, henry._measured_rows()[pair].split("|")[0].split()[4:6])
            T = (low + high) / 2
            ratios.append(abs(henry._ln(other.coefficients, T) - henry._ln(henry._measured(solute, solvent).coefficients, T)))
    assert len(ratios) > 80 and sorted(ratios)[len(ratios) // 2] < 0.10
