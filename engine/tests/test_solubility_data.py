import json
import math

import pytest

from opd_engine.data import solubility_measurements as archive
from opd_engine.runtime import solubility_data_json


def ask(**request):
    return json.loads(solubility_data_json(json.dumps(request)))


def test_every_value_is_that_of_the_source():
    """Regressions evaluated separately with the coefficients on the pages of the database; ethanol as tabulated."""
    found = {r["solvent"]["name"]: {p["temperature"]: p["mole_fraction"] for p in r["points"]} for r in ask()["records"] if r["kind"] != "fitted"}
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


NAPHTHALENE, BENZOIC, WATER = "91-20-3", "65-85-0", "7732-18-5"


def test_fits_of_the_archive_against_handbook_values():
    """Benzoic acid in water: 3.4 g/kg at 25 °C and 5.5 g/kg at 40 °C (CRC Handbook, aqueous solubility)."""
    for t, grams in ((298.15, 3.4), (313.15, 5.5)):
        record, = ask(solute=BENZOIC, solvent=WATER, temperature=t)["records"]
        x = record["points"][0]["mole_fraction"]
        assert 1000 * x * 122.12 / ((1 - x) * 18.015) == pytest.approx(grams, rel=0.1)
        assert record["kind"] == "fitted" and record["measurements"] > 100 and record["source"]["url"].startswith("https://doi.org/10.")


def test_the_archive_agrees_with_the_evaluated_regressions():
    """Both sources describe naphthalene in benzene, cyclohexane and ethanol, although only the evaluated one is shown."""
    def fitted(solvent, t):
        a, b, c = next([float(v) for v in line.split("|")[1].split()[:3]] for line in archive.ROWS.splitlines() if line.startswith(f"{NAPHTHALENE} {solvent}|"))
        return math.exp(a + b / t + c * math.log(t))

    for solvent, t in (("71-43-2", 298), ("71-43-2", 313), ("110-82-7", 313)):
        evaluated = ask(solvent=solvent, temperature=t)["records"][0]["points"][0]["mole_fraction"]
        assert fitted(solvent, t) == pytest.approx(evaluated, rel=0.08)
    assert fitted("64-17-5", 308.4) == pytest.approx(.0595, rel=0.12)


def test_every_fit_rises_with_temperature_and_stays_below_one():
    listed = ask()["solutes"]
    assert len(listed) > 80 and {"cas": NAPHTHALENE, "name": "naphthalene"} in listed
    for solute in listed:
        for record in ask(solute=solute["cas"])["records"]:
            x = [p["mole_fraction"] for p in record["points"]]
            assert 0 < x[0] and x[-1] < 1.02 and all(one < other for one, other in zip(x, x[1:]))


def test_a_fit_ends_with_its_measurements():
    record, = ask(solute=BENZOIC, solvent=WATER)["records"]
    assert not ask(solute=BENZOIC, solvent=WATER, temperature=record["temperature_range"][1] + 1)["records"]
