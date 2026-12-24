import json
import pytest

from opd_engine.runtime import corrosion_json

SERVICE = dict(grade="SAF 2304", solute="H2SO4", solvent="H2O", aeration="near_air_saturation",
               mass_fraction=.1, temperature_K=353.15)


def test_grade_specific():
    assert len(json.loads(corrosion_json("{}"))["records"]) == 21
    for grade, code in [("SAF 2304", 2), ("Sanicro 28", 0), ("Alleima 2RK65", 1)]:
        r = json.loads(corrosion_json(json.dumps({**SERVICE, "grade": grade})))
        assert r["status"] == "matched"
        assert r["records"][0]["class"] == code


@pytest.mark.parametrize("change", [{"aeration": "unknown"}, {"temperature_K": 350},
                                    {"grade": "316"}, {"mass_fraction": .09}, {"solute": "HCl"}])
def test_unknown_service(change):
    r = json.loads(corrosion_json(json.dumps({**SERVICE, **change})))
    assert r["status"] == "no_data"
    assert r["records"] == []
