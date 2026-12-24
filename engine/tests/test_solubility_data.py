import json

import pytest

from opd_engine.runtime import solubility_data_json


def ask(**request):
    return json.loads(solubility_data_json(json.dumps(request)))


def test_every_value_is_that_of_the_source():
    """Regressions evaluated separately with the coefficients on the pages of the database; ethanol as tabulated."""
    found = {r["solvent"]["name"]: {p["temperature"]: p["mole_fraction"] for p in r["points"]} for r in ask()["records"]}
    assert set(found) == {"hexane", "cyclohexane", "benzene", "ethanol"}
    assert (found["hexane"][298], found["hexane"][313]) == (pytest.approx(0.1189, abs=1e-4), pytest.approx(0.2209, abs=1e-4))
    assert (found["cyclohexane"][298], found["cyclohexane"][313]) == (pytest.approx(0.1478, abs=1e-4), pytest.approx(0.2774, abs=1e-4))
    assert (found["benzene"][298], found["benzene"][313]) == (pytest.approx(0.2959, abs=1e-4), pytest.approx(0.4284, abs=1e-4))
    assert found["ethanol"] == {288.9: .0292, 299.0: .0422, 308.4: .0595, 316.3: .0829, 320.2: .1}


def test_regression_agrees_with_a_measurement_it_did_not_state():
    x = ask(solvent="71-43-2", temperature=298)["records"][0]["points"][0]["mole_fraction"]
    assert x == pytest.approx(.2946, rel=.02)  # Heric and Posey, quoted on the same page


def test_measured_points_are_not_interpolated():
    assert ask(solvent="64-17-5", temperature=299)["records"][0]["points"][0]["mole_fraction"] == .0422
    between = ask(solvent="64-17-5", temperature=300)
    assert between["ok"] and not between["records"] and between["issues"][0]["code"] == "out_of_range"


def test_no_extrapolation():
    answer = ask(temperature=500)
    assert answer["ok"] and not answer["records"] and answer["issues"][0]["severity"] == "warning"


@pytest.mark.parametrize("request_", [{"solute": "x"}, {"solvent": "x"}, {"temperature": -1}, {"temperature": "warm"}, {"other": 1}])
def test_bad_requests_get_an_answer(request_):
    answer = ask(**request_)
    assert not answer["ok"] and answer["issues"][0]["severity"] == "error"
