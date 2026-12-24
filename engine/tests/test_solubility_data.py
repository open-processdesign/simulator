import pytest
import json
from opd_engine.runtime import solubility_data_json
from opd_engine.solubility_data import solubility_data


def test_evaluation_against_heric_posey():
    r = solubility_data(solvent="71-43-2", temperature=298)[0]
    assert r["kind"] == "regression"
    assert r["points"][0]["mole_fraction"] == pytest.approx(.2946, rel=.02)


def test_measurements():
    assert len(json.loads(solubility_data_json("{}"))) == 4
    r = solubility_data(solvent="64-17-5", temperature=299)[0]
    assert r["points"][0]["mole_fraction"] == .0422
    assert r["kind"] == "measured"
    assert not solubility_data(solvent="64-17-5", temperature=300)


def test_no_extrapolation():
    assert not solubility_data(temperature=500)
    assert not solubility_data(solute="unknown")
    with pytest.raises(ValueError):
        solubility_data(temperature=float("nan"))
