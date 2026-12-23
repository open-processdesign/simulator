import json
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("chemicals")

from opd_engine import runtime
from opd_engine.assay import Assay, characterize
from opd_engine.adapters.reference import ReferenceAdapter


def _flash_document(package):
    assay = characterize(Assay(basis="TBP", curve=[(0, 350), (0.5, 425), (1, 510)],
                               cut_boundaries=[0, 0.5, 1], specific_gravity=[0.70, 0.80]))
    return {
        "format": "opd-flowsheet", "version": "0.1", "name": "assay flash",
        "components": assay["components"], "thermo": {"package": package},
        "units": [{"id": "F", "type": "feed"},
                  {"id": "X", "type": "flash", "specs": {
                      "temperature": {"value": 425, "unit": "K"}, "pressure": {"value": 101325, "unit": "Pa"}}},
                  {"id": "V", "type": "product"}, {"id": "L", "type": "product"}],
        "streams": [{"id": "S", "from": {"unit": "F", "port": "out"}, "to": {"unit": "X", "port": "in"},
                     "state": {"temperature": {"value": 400, "unit": "K"}, "pressure": {"value": 120000, "unit": "Pa"},
                               "molar_flow": {"value": 1, "unit": "mol/s"}, "mole_fractions": assay["mole_fractions"]}},
                    {"id": "vap", "from": {"unit": "X", "port": "vapor"}, "to": {"unit": "V", "port": "in"}},
                    {"id": "liq", "from": {"unit": "X", "port": "liquid"}, "to": {"unit": "L", "port": "in"}}],
    }


def test_tbp_cut_mean_integrates_inside_the_boundaries_and_preserves_volume():
    result = characterize(Assay(basis="TBP", curve=[(0, 395), (0.5, 425), (1, 485)],
                                cut_boundaries=[0.25, 0.75, 1], specific_gravity=[0.74, 0.80]))
    low, high = result["cuts"]
    assert low["mean_boiling_point_K"] == pytest.approx(428.75)
    assert high["mean_boiling_point_K"] == pytest.approx(470)
    assert result["covered_volume_fraction"] == pytest.approx(0.75)
    assert sum(c["volume_fraction"] for c in result["cuts"]) == pytest.approx(0.75)
    assert sum(c["mole_fraction_within_cuts"] for c in result["cuts"]) == pytest.approx(1)
    assert high["molar_mass_kg_mol"] > low["molar_mass_kg_mol"]


def test_astm_conversion_reproduces_the_published_kerosene_example():
    fractions = (0, 0.1, 0.3, 0.5, 0.7, 0.9)
    astm = (165.6, 176.7, 193.3, 206.7, 222.8, 242.8)
    result = characterize(Assay(basis="ASTM_D86", curve=list(zip(fractions, [t + 273.15 for t in astm])),
                                cut_boundaries=[0.1, 0.5, 0.9], specific_gravity=0.80))
    # Riazi (2005), Table 3.8, Daubert prediction column.
    assert [t - 273.15 for _, t in result["tbp_curve"]] == pytest.approx(
        [133.1, 158.1, 189.2, 210.6, 232.9, 258.1], abs=0.3)
    assert result["gravity_basis"] == "bulk_constant"


def test_extrapolation_beyond_assay_data_is_reported():
    model = Assay(basis="TBP", curve=[(0.1, 395), (0.9, 475)],
                  cut_boundaries=[0, 0.5, 1], specific_gravity=0.75)
    with pytest.raises(ValueError, match="covered"):
        characterize(model)


def test_assay_cli_outputs_si_cut_data(tmp_path):
    assay = tmp_path / "assay.json"
    assay.write_text(json.dumps({"basis": "TBP", "curve": [[0, 446], [1, 448.6]],
                                 "cut_boundaries": [0, 1], "specific_gravity": 0.734}), encoding="utf-8")
    proc = subprocess.run([sys.executable, "-m", "opd_engine.assay", str(assay)],
                          capture_output=True, text=True, check=True)
    cut, = json.loads(proc.stdout)["cuts"]
    # A narrow n-decane-like cut recovers the expected critical and molecular scales.
    assert cut["critical_temperature_K"] == pytest.approx(617.7, rel=0.02)
    assert cut["molar_mass_kg_mol"] == pytest.approx(0.142286, rel=0.08)
    assert cut["critical_pressure_Pa"] == pytest.approx(2.11e6, rel=0.08)


@pytest.mark.parametrize("package", ["PR", "SRK"])
def test_generated_pseudo_components_flash_and_preserve_each_cut(package):
    from jsonschema import Draft202012Validator

    doc = _flash_document(package)
    schema = Path(__file__).resolve().parents[2] / "schema" / "flowsheet.schema.json"
    Draft202012Validator(json.loads(schema.read_text(encoding="utf-8"))).validate(doc)
    result = ReferenceAdapter().simulate(doc)
    assert result.converged, result.issues
    streams = result.document["results"]["streams"]
    vap, liq = streams["vap"], streams["liq"]
    assert vap["mole_fractions"]["cut-1"] > liq["mole_fractions"]["cut-1"]
    for component, expected in doc["streams"][0]["state"]["mole_fractions"].items():
        moles = sum(stream["molar_flow"]["value"] * stream["mole_fractions"][component] for stream in (vap, liq))
        assert moles == pytest.approx(expected, abs=1e-7)


def test_assay_cut_requires_a_supported_property_method():
    doc = _flash_document("NRTL")
    assert any(issue.code == "petroleum_package" for issue in ReferenceAdapter().validate(doc))


def test_a_real_compound_and_assay_cuts_can_share_one_cubic_package():
    doc = _flash_document("PR")
    doc["components"].insert(1, {"id": "hexane", "name": "n-hexane", "cas": "110-54-3"})
    fractions = doc["streams"][0]["state"]["mole_fractions"]
    fractions.update({k: 0.95 * v for k, v in fractions.items()})
    fractions["hexane"] = 0.05
    result = ReferenceAdapter().simulate(doc)
    assert result.converged, result.issues
    streams = result.document["results"]["streams"]
    assert sum(streams[name]["molar_flow"]["value"] * streams[name]["mole_fractions"]["hexane"]
               for name in ("vap", "liq")) == pytest.approx(0.05)


def _request(**changes):
    return {"basis": "ASTM_D86", "curve": [[0, 438.75], [0.1, 449.85], [0.3, 466.45], [0.5, 479.85], [0.7, 495.95],
                                           [0.9, 515.95]], "cut_count": 3, "specific_gravity": 0.8, **changes}


def test_app_request_makes_equal_cuts_over_the_covered_range():
    result = runtime.assay(_request())
    assert result["ok"], result["issues"]
    columns = result["columns"]
    assert columns["from_volume"]["values"] == pytest.approx([0, 0.3, 0.6])
    assert columns["to_volume"]["values"] == pytest.approx([0.3, 0.6, 0.9])
    assert result["values"]["covered_volume"]["value"] == pytest.approx(0.9)
    assert columns["boiling_point"]["values"][0] < result["values"]["boiling_point"]["value"] < columns["boiling_point"]["values"][-1]
    assert sum(result["mole_fractions"].values()) == pytest.approx(1)
    assert [c["id"] for c in result["components"]] == list(result["mole_fractions"])
    json.loads(runtime.assay_json(json.dumps(_request())))


@pytest.mark.parametrize("changes, code", [
    ({"curve": [[0, 450], [0.5, 440]]}, "assay_curve"),
    ({"curve": [[0, 450]]}, "assay_curve"),
    ({"curve": [[0, 450], [0.4, 470]]}, "assay_d86_points"),
    ({"curve": [[0.3, 300], [0.5, 480]]}, "assay_d86_range"),
    ({"basis": "TBP", "curve": [[0, 300], [1, 1000]]}, "assay_boiling_range"),
    ({"specific_gravity": 0}, "assay_gravity"),
    ({"cut_count": 0}, "assay_cuts"),
])
def test_app_request_names_what_is_wrong(changes, code):
    result = runtime.assay(_request(**changes))
    assert not result["ok"]
    assert [i["code"] for i in result["issues"]] == [code]
