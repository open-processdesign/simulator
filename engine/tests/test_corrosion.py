import json

import pytest

from opd_engine.runtime import corrosion_json

#: Typed again from the table of the source: grade -> class at 5 % (20, 60, 85 °C) and 10 % (20, 50, 60, 80 °C).
TABLE = {"Alleima 2RK65": "0010001", "Sanicro 28": "0000000", "SAF 2304": "0000002"}
SERVICES = [(.05, 20), (.05, 60), (.05, 85), (.1, 20), (.1, 50), (.1, 60), (.1, 80)]


def ask(**request):
    return json.loads(corrosion_json(json.dumps(request)))


def test_every_record_is_that_of_the_source():
    found = {(r["grade"], r["mass_fraction"], round(r["temperature"] - 273.15)): r["class"] for r in ask()["records"]}
    assert found == {(g, *s): int(c) for g, row in TABLE.items() for s, c in zip(SERVICES, row, strict=True)}


def test_a_class_is_a_range_of_rates():
    rates = {r["grade"]: r["rate_mm_per_year"] for r in ask(mass_fraction=.1, temperature=353.15)["records"]}
    assert rates == {"Alleima 2RK65": [.1, 1.0], "Sanicro 28": [0.0, .1], "SAF 2304": [1.0, None]}


@pytest.mark.parametrize("service", [{"temperature": 350}, {"mass_fraction": .09}])
def test_nothing_between_the_measured_services(service):
    assert ask(**service) == {"ok": True, "records": [], "issues": []}


@pytest.mark.parametrize("request_", [{"grade": "316"}, {"solute": "HCl"}, {"temperature": "hot"}])
def test_what_the_table_does_not_have_is_named(request_):
    answer = ask(**request_)
    assert not answer["ok"] and answer["issues"][0]["code"] == "invalid_option"
