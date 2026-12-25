"""Wilson activity coefficients and Henry's law for dissolved gases (T147A)."""

import json
from pathlib import Path

import jsonschema
import pytest

pytest.importorskip("thermo")

from opd_engine.adapters.reference import _Thermo, binary_parameter_table
from opd_engine.models import Flowsheet
from opd_engine.runtime import simulate

SCHEMA = json.loads((Path(__file__).resolve().parents[2] / "schema" / "flowsheet.schema.json").read_text(encoding="utf-8"))
CAS = {"water": "7732-18-5", "ethanol": "64-17-5", "acetone": "67-64-1", "chloroform": "67-66-3",
       "oxygen": "7782-44-7", "nitrogen": "7727-37-9", "co2": "124-38-9", "hydrogen": "1333-74-0"}
GASES = ["oxygen", "nitrogen", "co2"]
ATM = 101325.0


def document(package, names, henry=(), params=(), units=(), streams=()):
    return {"format": "opd-flowsheet", "version": "0.1", "name": "t",
            "components": [{"id": n, "name": n, "cas": CAS[n]} for n in names],
            "thermo": {"package": package, "henry_components": list(henry), "binary_parameters": list(params)},
            "units": list(units), "streams": list(streams)}


def flasher(*args, **kwargs):
    return _Thermo(Flowsheet.model_validate(document(*args, **kwargs)))


def test_wilson_reproduces_the_ethanol_water_azeotrope():
    # Experiment at 1 atm: x = 0.894, 78.2 °C (Gmehling et al., Azeotropic Data).
    th = flasher("WILSON", ["ethanol", "water"])
    r = th.flash_raw([0.894, 0.106], P=ATM, VF=0)
    assert r.gas.zs[0] == pytest.approx(0.894, abs=0.01)
    assert r.T == pytest.approx(351.3, abs=0.3)
    assert th.flash_raw([0.1, 0.9], P=ATM, VF=0).gas.zs[0] == pytest.approx(0.44, abs=0.015)


def test_wilson_describes_a_maximum_boiling_azeotrope():
    # Acetone–chloroform, 1 atm: x(acetone) about 0.34–0.36, 64.4 °C, above both pure boiling points.
    r = flasher("WILSON", ["acetone", "chloroform"]).flash_raw([0.35, 0.65], P=ATM, VF=0)
    assert r.gas.zs[0] == pytest.approx(0.35, abs=0.02)
    assert r.T == pytest.approx(337.6, abs=0.8)


# T (K), P (Pa), x and y of ethanol: doi:10.1016/j.fluid.2011.06.009 (NIST ThermoML)
@pytest.mark.parametrize("T, P, x, y", [(310.70, 13150, .241, .567), (307.70, 13150, .771, .812), (318.05, 19710, .260, .592), (315.29, 19710, .799, .826),
                                        (330.96, 32860, .150, .494), (325.67, 32860, .760, .792)])
def test_wilson_for_ethanol_and_water_at_low_pressure(T, P, x, y):
    r = flasher("WILSON", ["water", "ethanol"]).flash_raw([1 - x, x], P=P, VF=0)
    assert r.T == pytest.approx(T, abs=0.6) and r.gas.zs[1] == pytest.approx(y, abs=0.02)


def test_own_values_of_a_pair_keep_the_table_they_were_entered_against():
    given = {"i": "ethanol", "j": "water", "name": "wilson_b", "value": -200.0, "source": "user"}
    rows = binary_parameter_table(Flowsheet.model_validate(document("WILSON", ["ethanol", "water"], params=[given])))
    assert [r["value"] for r in rows if r["name"] == "wilson_a"] == pytest.approx([-1.1769, 1.1769], abs=1e-3)


def test_wilson_parameters_report_their_source():
    given = {"i": "ethanol", "j": "water", "name": "wilson_b", "value": -200.0, "source": "user"}
    rows = binary_parameter_table(Flowsheet.model_validate(document("WILSON", ["ethanol", "water"], params=[given])))
    assert [(r["name"], r["i"], r["source"]) for r in rows] == [
        ("wilson_a", "ethanol", "database"), ("wilson_a", "water", "database"),
        ("wilson_b", "ethanol", "user"), ("wilson_b", "water", "database")]
    th = flasher("WILSON", ["oxygen", "chloroform"])
    assert [i.code for i in th.issues] == ["missing_binary_parameter"]


@pytest.mark.parametrize("package", ["NRTL", "WILSON"])
@pytest.mark.parametrize("gas,henry", [("oxygen", 4.4e9), ("nitrogen", 8.6e9), ("co2", 1.65e8), ("hydrogen", 7.1e9)])
def test_gas_solubility_in_water_at_25_C(package, gas, henry):
    # H = p/x at 298.15 K from kH° = 1.3e-3, 6.4e-4, 3.4e-2 and 7.8e-4 mol/(kg bar) (Sander, 2015).
    # ChemSep's N2 and H2 entries are off by factors of 11 and 6 and must not be used.
    r = flasher(package, ["water", gas], [gas]).flash_raw([0.5, 0.5], T=298.15, P=ATM)
    assert r.gas.zs[1] * ATM / r.liquid0.zs[1] == pytest.approx(henry, rel=0.05)


def test_heat_of_solution_follows_the_temperature_dependence():
    # CO2 in water at 25 °C: about -19.4 to -20.3 kJ/mol.
    th = flasher("NRTL", ["water", "co2"], ["co2"])
    x = 1e-4
    mix, water, gas = (th.flash_raw(z, T=298.15, P=P).H() for z, P in (([1 - x, x], 2e6), ([1, 0], 2e6), ([0, 1], 1e4)))
    assert (mix - (1 - x) * water - x * gas) / x == pytest.approx(-19.8e3, rel=0.05)


def test_a_gas_stream_without_solvent_is_an_ideal_gas():
    th = flasher("NRTL", ["water", *GASES], GASES)
    r = th.flash([0, 0.21, 0.79, 0], T=298.15, P=ATM)
    assert r.VF == 1.0 and r.H == pytest.approx(0, abs=1e-6)


def test_user_henry_constant_replaces_the_database_correlation():
    given = {"i": "co2", "j": "water", "name": "henry_a", "value": 20.0, "source": "user"}
    rows = binary_parameter_table(Flowsheet.model_validate(document("NRTL", ["water", "co2"], ["co2"], [given])))
    assert {r["name"]: r["value"] for r in rows} == {"henry_a": 20.0, "henry_b": 0, "henry_c": 0, "henry_d": 0}
    assert {r["source"] for r in rows} == {"user"}


def absorber_feed(package="NRTL", names=("water", *GASES), henry=GASES):
    q = lambda v, u: {"value": v, "unit": u}
    x = {n: 0.0 for n in names}
    x.update({"water": 0.5, names[1]: 0.5})
    return document(package, names, henry, units=[
        {"id": "F", "type": "feed"},
        {"id": "V", "type": "flash", "specs": {"temperature": q(298.15, "K"), "pressure": q(1e6, "Pa")}},
        {"id": "G", "type": "product"}, {"id": "L", "type": "product"}], streams=[
        {"id": "S1", "from": {"unit": "F", "port": "out"}, "to": {"unit": "V", "port": "in"},
         "state": {"temperature": q(300.0, "K"), "pressure": q(1e6, "Pa"), "molar_flow": q(1.0, "mol/s"), "mole_fractions": x}},
        {"id": "S2", "from": {"unit": "V", "port": "vapor"}, "to": {"unit": "G", "port": "in"}},
        {"id": "S3", "from": {"unit": "V", "port": "liquid"}, "to": {"unit": "L", "port": "in"}}])


def test_flowsheet_with_dissolved_oxygen():
    out = simulate(absorber_feed())
    assert out["converged"], out["issues"]
    jsonschema.validate(out["document"], SCHEMA)
    results = out["document"]["results"]
    p_oxygen = results["streams"]["S2"]["mole_fractions"]["oxygen"] * 1e6
    assert results["streams"]["S3"]["mole_fractions"]["oxygen"] == pytest.approx(p_oxygen / 4.42e9, rel=0.03)
    assert abs(results["balance"]["overall"]["energy_error"]["value"]) < 1e-6


def test_a_solute_without_any_constant_is_an_error_and_other_packages_ignore_the_list():
    out = simulate(absorber_feed(names=("water", "chloroform", "acetone"), henry=["water"]))
    assert not out["converged"]
    assert "no_henry_constant" in {i["code"] for i in out["issues"]}
    assert simulate(absorber_feed("PR"))["converged"]


def test_unknown_henry_component():
    out = simulate(absorber_feed(henry=["argon"]))
    assert "unknown_component" in {i["code"] for i in out["issues"]}
