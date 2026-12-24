"""Binary parameters fitted to measurements (T360–T364, T366).

The expected numbers are measurements typed from the articles' ThermoML records, not output of the
engine. The fits used them, so these tests guard the table and the way it is read; the check against
measurements outside the fit is the ternary mixture below and the table in docs/VALIDATION.md.
"""

import math

import pytest

from opd_engine.adapters import cubic_kij, vle_data
from opd_engine.adapters.reference import _Thermo, binary_parameter_table
from opd_engine.models import load

BENZENE, TOLUENE, WATER, ETHANOL = "71-43-2", "108-88-3", "7732-18-5", "64-17-5"
ETHYLENE_GLYCOL, HYDROGEN, FURAN = "107-21-1", "1333-74-0", "110-00-9"


def document(package, *cas, parameters=()):
    return load({"format": "opd-flowsheet", "version": "0.1", "name": "t", "units": [], "streams": [],
                 "components": [{"id": f"c{k}", "name": c, "cas": c} for k, c in enumerate(cas)],
                 "thermo": {"package": package, "binary_parameters": list(parameters)}})


def bubble(package, cas, T, x):
    th = _Thermo(document(package, *cas))
    if package in ("PR", "SRK"):
        result = th.flash_raw(list(x), T=T, VF=0.0)
        return result.P, result.gas.zs
    liquid = th.flasher.liquid.to(T=T, P=1e5, zs=list(x))
    partial = [a * g * p for a, g, p in zip(x, liquid.gammas(), liquid.Psats())]
    return sum(partial), [p / sum(partial) for p in partial]


# T / K, x and y of toluene at 101.33 kPa; J. Chem. Eng. Data, doi 10.1021/acs.jced.6b00733.
@pytest.mark.parametrize("package", ["PR", "SRK", "UNIQUAC"])
@pytest.mark.parametrize(("T", "x", "y"), [(357.37, 0.196, 0.090), (364.05, 0.457, 0.253), (372.00, 0.707, 0.503), (377.99, 0.866, 0.735)])
def test_benzene_toluene(package, T, x, y):
    P, vapor = bubble(package, (TOLUENE, BENZENE), T, (x, 1 - x))
    assert P == pytest.approx(101330, rel=0.02)
    assert vapor[0] == pytest.approx(y, abs=0.01)


def test_the_order_of_the_pair_does_not_matter():
    for model in ("NRTL", "Wilson", "UNIQUAC"):
        one, other = vle_data.activity(model, ETHANOL, ETHYLENE_GLYCOL), vle_data.activity(model, ETHYLENE_GLYCOL, ETHANOL)
        assert one.b == other.b[::-1] and one.a == other.a[::-1] and one.reference == other.reference
    assert vle_data.kij("PR", FURAN, HYDROGEN) == vle_data.kij("PR", HYDROGEN, FURAN)


def test_every_row_can_be_read():
    for i, j, model in vle_data._rows():
        assert i < j
        if model in ("PR", "SRK"):
            value, reference = vle_data.kij(model, i, j)
            assert -0.4 < value < 0.7
        else:
            found = vle_data.activity(model, i, j)
            reference = found.reference
            assert max(map(abs, found.b)) < 5000 and (found.alpha in (0.2, 0.3, 0.47)) == (model == "NRTL")
            assert (found.a != (0.0, 0.0)) <= (model != "UNIQUAC")
        assert reference.startswith("NIST ThermoML, ") and "doi 10." in reference


def test_precedence():
    # ChemSep describes ethanol and benzene, so its entry stays; it misses ethylene glycol and ethanol by 20 %.
    rows = binary_parameter_table(document("UNIQUAC", ETHANOL, WATER))
    assert {r["source"] for r in rows} == {"database"} and not any("reference" in r for r in rows)
    rows = binary_parameter_table(document("NRTL", ETHYLENE_GLYCOL, ETHANOL))
    assert {r["source"] for r in rows} == {"database"} and all(r["reference"].startswith("NIST ThermoML") for r in rows)
    own = {"i": "c0", "j": "c1", "name": "nrtl_b", "value": 12.0, "source": "user"}
    rows = binary_parameter_table(document("NRTL", ETHYLENE_GLYCOL, ETHANOL, parameters=[own]))
    assert rows[0]["value"] == 12.0 and rows[0]["source"] == "user" and "reference" not in rows[0]
    # A Peng–Robinson entry of ChemSep that the measurements contradict: nitrogen in benzene.
    assert cubic_kij.kij("PR", "7727-37-9", BENZENE).reference.startswith("NIST ThermoML")


def test_nothing_for_a_component_without_a_cas_number():
    assert vle_data.activity("NRTL", None, WATER) is None and vle_data.kij("PR", WATER, WATER) is None
