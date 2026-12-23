"""Derived stream properties (T140)."""

import json
from pathlib import Path

import jsonschema
import pytest

pytest.importorskip("thermo")

from opd_engine.models import load
from opd_engine.runtime import simulate

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = json.loads((ROOT / "schema" / "flowsheet.schema.json").read_text(encoding="utf-8"))
CAS = {"water": "7732-18-5", "benzene": "71-43-2", "toluene": "108-88-3", "nitrogen": "7727-37-9",
       "methane": "74-82-8"}


def q(value, unit):
    return {"value": value, "unit": unit}


def feed(package, fractions, P, F=10.0, **thermal):
    """Solved feed stream; `thermal` is T (K) or VF."""
    state = {"pressure": q(P, "Pa"), "molar_flow": q(F, "mol/s"), "mole_fractions": fractions}
    if "T" in thermal:
        state["temperature"] = q(thermal["T"], "K")
    else:
        state["vapor_fraction"] = q(thermal["VF"], "1")
    result = simulate({
        "format": "opd-flowsheet", "version": "0.1", "name": "feed",
        "components": [{"id": c, "name": c, "cas": CAS[c]} for c in fractions],
        "thermo": {"package": package},
        "units": [{"id": "F", "type": "feed"}, {"id": "P", "type": "product"}],
        "streams": [{"id": "S1", "from": {"unit": "F", "port": "out"}, "to": {"unit": "P", "port": "in"},
                     "state": state}]})
    assert result["converged"], result["issues"]
    return result["document"]["results"]["streams"]["S1"]


def val(stream, name):
    return stream[name]["value"]


def test_water_matches_the_if97_verification_table():
    # IAPWS R7-97(2012), Table 5: T = 300 K, P = 3 MPa.
    s = feed("IAPWS97", {"water": 1.0}, 3e6, T=300.0)
    M = val(s, "molar_mass")
    assert 1 / val(s, "density") == pytest.approx(0.100215168e-2, rel=1e-6)
    assert val(s, "molar_enthalpy") / M == pytest.approx(0.115331273e6, rel=1e-4)
    assert val(s, "molar_entropy") / M == pytest.approx(0.392294792e3, rel=1e-4)
    assert val(s, "molar_heat_capacity") / M == pytest.approx(0.417301218e4, rel=1e-4)


@pytest.mark.parametrize("package", ["IDEAL", "PR", "SRK", "NRTL"])
def test_liquid_density_is_physical_with_every_method(package):
    # Benzene at 20 °C: 0.8765 g/cm³ (CRC Handbook of Chemistry and Physics).
    s = feed(package, {"benzene": 1.0}, 101325.0, T=293.15)
    assert val(s, "density") == pytest.approx(876.5, rel=0.01)


def test_ideal_gas_density_and_flows():
    s = feed("IDEAL", {"nitrogen": 0.5, "methane": 0.5}, 101325.0, F=2.0, T=300.0)
    M = (28.0134 + 16.04246) / 2000
    assert val(s, "density") == pytest.approx(101325 * M / (8.314462618 * 300), rel=1e-5)
    assert val(s, "volumetric_flow") == pytest.approx(2 * 8.314462618 * 300 / 101325, rel=1e-6)
    assert val(s, "mass_flow") == pytest.approx(2 * M, rel=1e-5)
    assert s["mass_fractions"]["nitrogen"] == pytest.approx(28.0134 / (28.0134 + 16.04246), rel=1e-5)


def test_two_phase_stream_has_bulk_density_but_no_single_viscosity():
    s = feed("PR", {"benzene": 0.5, "toluene": 0.5}, 101325.0, VF=0.4)
    assert "viscosity" not in s and "molar_heat_capacity" not in s
    assert 3 < val(s, "density") < 100
    assert val(s, "density") * val(s, "volumetric_flow") == pytest.approx(val(s, "mass_flow"))


@pytest.mark.parametrize("VF,low,high", [(0.0, 900, 1000), (1.0, 0.5, 0.7)])
def test_pure_stream_on_its_saturation_curve_keeps_its_phase(VF, low, high):
    s = feed("PR", {"water": 1.0}, 101325.0, VF=VF)
    assert low < val(s, "density") < high
    assert "viscosity" in s


def test_enthalpy_flows_reproduce_the_flash_duty_and_the_result_validates():
    doc = json.loads((ROOT / "examples" / "flash-drum.opd.json").read_text(encoding="utf-8"))
    out = simulate(doc)["document"]
    jsonschema.validate(out, SCHEMA)
    load(out)
    streams = out["results"]["streams"]
    H = {k: val(v, "enthalpy_flow") for k, v in streams.items()}
    duty = out["results"]["units"]["F-101"]["duty"]["value"]
    assert H["S2"] + H["S3"] - H["S1"] == pytest.approx(duty, rel=1e-6)
    m = {k: val(v, "mass_flow") for k, v in streams.items()}
    assert m["S2"] + m["S3"] == pytest.approx(m["S1"], rel=1e-9)


def test_hda_saturated_products_have_liquid_properties():
    doc = json.loads((ROOT / "examples" / "hda-benzene-plant-template.opd.json").read_text(encoding="utf-8"))
    out = simulate(doc)["document"]
    jsonschema.validate(out, SCHEMA)
    for s in out["results"]["streams"].values():
        assert {"mass_flow", "density", "enthalpy_flow", "molar_entropy"} <= s.keys()
    assert "viscosity" in out["results"]["streams"]["S11"]  # column bottoms, bubble point


def test_study_can_observe_a_derived_property():
    doc = json.loads((ROOT / "examples" / "flash-drum.opd.json").read_text(encoding="utf-8"))
    doc["study"] = {"sensitivity": {"variable": {"kind": "stream", "id": "S1", "field": "molar_flow"},
                                    "values": [50.0], "observe": [{"kind": "stream", "id": "S1", "field": "mass_flow"}]}}
    rows = simulate(doc)["document"]["results"]["study"]["sensitivity"]["rows"]
    assert rows[0]["outputs"][0]["unit"] == "kg/s"
