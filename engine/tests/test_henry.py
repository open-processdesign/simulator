"""Henry's law constants (T183)."""

import math

import pytest

pytest.importorskip("thermo")

from opd_engine import runtime  # noqa: E402
from opd_engine.adapters.henry import _by_equation_of_state, _ln, henry  # noqa: E402
from opd_engine.data.henry_water import HENRY  # noqa: E402

WATER, N2 = "7732-18-5", "7727-37-9"
ATM = 101325.0


def solubility(gas, solvent, T=298.15, constants=henry):
    """Mole fraction at a partial pressure of 1 atm."""
    return ATM / math.exp(_ln(constants(gas, solvent).coefficients, T))


@pytest.mark.parametrize(("gas", "constant"), [
    # H^cp in mol/(m³ Pa) that Sander (2023) lists first, from literature reviews.
    ("7782-44-7", 1.3e-5), (N2, 6.4e-6), ("124-38-9", 3.4e-4), ("1333-74-0", 7.8e-6), ("7664-41-7", 5.9e-1),
    ("71-43-2", 1.8e-3), ("67-66-3", 2.5e-3)])
def test_solubility_in_water(gas, constant):
    # Dilute: x = c / c_water with c_water = 55345 mol/m³.
    assert solubility(gas, WATER) == pytest.approx(constant * ATM / 55345, rel=0.06)


@pytest.mark.parametrize(("solvent", "measured"), [
    # Battino, Rettich & Tominaga, J. Phys. Chem. Ref. Data 13 (1984) 563, as in test_cubic_kij.py.
    ("110-54-3", 1.39e-3), ("142-82-5", 1.35e-3), ("111-65-9", 1.31e-3), ("71-43-2", 4.45e-4), ("108-88-3", 5.41e-4)])
def test_nitrogen_in_organic_solvents_is_estimated(solvent, measured):
    found = _by_equation_of_state(N2, solvent)
    assert found.source == "estimated" and found.reference.startswith("Peng–Robinson")
    assert solubility(N2, solvent, constants=_by_equation_of_state) == pytest.approx(measured, rel=0.35)
    # Constants from the NIST archive (T368) rest on other measurements than this evaluation; those of octane and toluene are IUPAC's.
    if henry(N2, solvent).source == "database":
        assert solubility(N2, solvent) == pytest.approx(measured, rel=0.15)


def test_the_estimate_is_the_infinite_dilution_limit_of_the_equation_of_state():
    # At 1e-6 of CO2 in toluene, p/x of a Peng–Robinson flash with the same k_ij.
    from opd_engine.adapters.reference import _Thermo
    from opd_engine.models import Flowsheet

    th = _Thermo(Flowsheet.model_validate({
        "format": "opd-flowsheet", "version": "0.1", "name": "t", "units": [], "streams": [], "thermo": {"package": "PR"},
        "components": [{"id": "co2", "name": "co2", "cas": "124-38-9"}, {"id": "toluene", "name": "toluene", "cas": "108-88-3"}]}))
    r = th.flash_raw([1e-6, 1 - 1e-6], T=298.15, VF=0.0)
    assert r.P * r.gas.zs[0] / 1e-6 == pytest.approx(ATM / solubility("124-38-9", "108-88-3", constants=_by_equation_of_state), rel=0.02)


def test_wrong_chemsep_entries_are_not_used():
    assert henry("78-79-5", WATER).reference == "Sander 2023"
    assert henry("7664-41-7", WATER).reference == "ChemSep"


def test_gases_with_an_equation_of_iapws_use_it():
    """T1346: the two constants of Sander's list turn nitrogen in hot water 77 % too insoluble at 100 °C."""
    assert {henry(cas, WATER).reference for cas in (N2, "7782-44-7", "124-38-9", "74-82-8")} == {"IAPWS G7-04"}


def test_predictions_of_the_compilation_are_marked():
    predicted = next(cas for cas, (_, _, kind) in HENRY.items() if kind == "Q")
    assert henry(predicted, WATER).source == "estimated"


def test_strong_acids_have_no_constant():
    assert henry("7647-01-0", WATER) is None


def test_rows_name_their_source():
    document = {"components": [{"id": n, "name": n, "cas": c} for n, c in (("water", WATER), ("toluene", "108-88-3"), ("ethylbenzene", "100-41-4"), ("nitrogen", N2))],
                "thermo": {"package": "NRTL", "henry_components": ["nitrogen"]}}
    rows = [r for r in runtime.binary_parameters(document) if r["i"] == "nitrogen"]
    assert {(r["j"], r["source"], r["reference"]) for r in rows} == {
        ("water", "database", "IAPWS G7-04"), ("toluene", "database", "IUPAC Solubility Data Series 10, 283–313 K"),
        ("ethylbenzene", "estimated", "Peng–Robinson, k_ij E-PPR78")}
