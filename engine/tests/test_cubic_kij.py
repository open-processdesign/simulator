"""k_ij of PR and SRK (T180): database, E-PPR78 estimates and the conversion from PR to SRK."""

import json
import math
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from thermo import PRMIX, SRKMIX, ChemicalConstantsPackage  # noqa: E402

from opd_engine import runtime  # noqa: E402
from opd_engine.adapters import cubic_kij  # noqa: E402
from opd_engine.data.eppr78_groups import GROUPS  # noqa: E402

N2, CO2, H2, CH4, WATER = "7727-37-9", "124-38-9", "1333-74-0", "74-82-8", "7732-18-5"
HEXANE, HEPTANE, OCTANE, BENZENE, TOLUENE = "110-54-3", "142-82-5", "111-65-9", "71-43-2", "108-88-3"
ETHANOL = "64-17-5"
EOS = {"PR": PRMIX, "SRK": SRKMIX}


def dissolved(package, gas, solvent, k, T=298.15):
    """Mole fraction of a gas at 1 atm partial pressure from its fugacity at infinite dilution."""
    c, _ = ChemicalConstantsPackage.from_IDs([gas, solvent])
    eos = EOS[package](T=T, P=101325.0, Tcs=c.Tcs, Pcs=c.Pcs, omegas=c.omegas, kijs=[[0, k], [k, 0]], zs=[1e-9, 1 - 1e-9])
    return 1 / eos.phis_l[0]


@pytest.mark.parametrize("package", ["PR", "SRK"])
@pytest.mark.parametrize(("solvent", "measured"), [
    # Battino, Rettich & Tominaga, J. Phys. Chem. Ref. Data 13 (1984) 563: tables 19, 26 and 27,
    # and equations 29 and 30 with τ = T / 100 K for n-heptane and n-octane.
    (HEXANE, 1.39e-3), (HEPTANE, 1.35e-3), (OCTANE, 1.31e-3), (BENZENE, 4.45e-4), (TOLUENE, 5.41e-4)])
def test_nitrogen_solubility_is_closer_than_with_zero(package, solvent, measured):
    found = cubic_kij.kij(package, N2, solvent)
    x = dissolved(package, N2, solvent, found.value)
    assert x == pytest.approx(measured, rel=0.35)
    assert abs(math.log(x / measured)) < abs(math.log(dissolved(package, N2, solvent, 0.0) / measured))


def test_wrong_database_entry_is_replaced():
    # ChemSep lists −0.40 for nitrogen and n-octane, which makes the gas four times too soluble.
    found = cubic_kij.kij("PR", N2, OCTANE)
    assert found.source == "estimated" and found.reference == "E-PPR78"
    assert dissolved("PR", N2, OCTANE, -0.40) > 3 * 1.31e-3


def test_database_comes_before_the_estimate():
    assert cubic_kij.kij("PR", CH4, CO2)[1:] == ("database", "ChemSep")
    assert cubic_kij.kij("SRK", CH4, CO2)[1:] == ("database", "ChemSep, PR → SRK")
    assert cubic_kij.kij("PR", BENZENE, TOLUENE).reference.startswith("NIST ThermoML, 333–391 K")
    assert cubic_kij.kij("PR", BENZENE, "106-97-8").source == "estimated"
    assert cubic_kij.kij("PR", TOLUENE, BENZENE) == cubic_kij.kij("PR", BENZENE, TOLUENE)


def test_conversion_factor_of_jaubert_and_privat():
    assert cubic_kij._XI == pytest.approx(0.807341, abs=1e-6)


@pytest.mark.parametrize(("light", "heavy", "T"), [(CO2, HEXANE, 298.15), (CH4, TOLUENE, 298.15), (CO2, BENZENE, 313.15)])
def test_srk_gives_the_mixture_of_peng_robinson(light, heavy, T):
    c, _ = ChemicalConstantsPackage.from_IDs([light, heavy])

    def activity(package):
        k = cubic_kij.kij(package, light, heavy).value
        args = dict(T=T, P=5e6, Tcs=c.Tcs, Pcs=c.Pcs, omegas=c.omegas)
        mixture = EOS[package](kijs=[[0, k], [k, 0]], zs=[0.1, 0.9], **args)
        heavy_pure = EOS[package](kijs=[[0, k], [k, 0]], zs=[1e-9, 1 - 1e-9], **args)
        return mixture.lnphis_l[1] - heavy_pure.lnphis_l[1]

    assert activity("SRK") == pytest.approx(activity("PR"), abs=0.01)


def test_no_estimate_without_published_groups():
    assert cubic_kij.eppr78(ETHANOL, HEXANE) is None  # no alcohol group
    assert "74-93-1" in GROUPS and cubic_kij.eppr78("74-93-1", CO2) is None  # SH–CO2 not in the parameter table
    assert cubic_kij.kij("SRK", ETHANOL, HEXANE).reference == "PC-SAFT, Rehner et al. 2023"
    assert cubic_kij.kij("SRK", "56-81-5", HEXANE) is None  # glycerol: no published k_ij of PC-SAFT either


def test_thermo_keeps_the_eppr78_value_of_its_own_table():
    import thermo

    table = json.loads((Path(thermo.__file__).parent / "Interaction Parameters/eppr78_common.json").read_text())["data"]
    for pair in ("74-84-0 106-97-8", "7727-37-9 7783-06-4", "124-38-9 7732-18-5"):
        assert cubic_kij.eppr78(*pair.split()) == pytest.approx(table[pair]["kij"], abs=2e-3)


def test_rows_tell_the_source():
    doc = {"components": [{"id": "h2", "name": "hydrogen", "cas": H2}, {"id": "tol", "name": "toluene", "cas": TOLUENE},
                          {"id": "etoh", "name": "ethanol", "cas": ETHANOL}],
           "thermo": {"package": "SRK", "binary_parameters": [
               {"i": "tol", "j": "etoh", "name": "kij", "value": 0.02, "source": "literature", "reference": "paper"}]}}
    rows = {(r["i"], r["j"]): r for r in runtime.binary_parameters(doc)}
    assert rows[("h2", "tol")]["source"] == "estimated" and rows[("h2", "tol")]["reference"] == "E-PPR78, PR → SRK"
    assert rows[("tol", "etoh")]["reference"] == "paper"
    assert rows[("h2", "etoh")] == {"i": "h2", "j": "etoh", "name": "kij", "value": 0.0, "source": "missing"}
