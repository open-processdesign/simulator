import json
from collections import Counter

import pytest

from opd_engine.material_schedule import material_schedule


def stream(stream_id, source, destination):
    return {"id": stream_id, "from": {"unit": source}, "to": {"unit": destination}}


def state(temperature, pressure, vf, fractions):
    return {"temperature": {"value": temperature, "unit": "K"},
            "pressure": {"value": pressure, "unit": "Pa"},
            "vapor_fraction": {"value": vf, "unit": "1"}, "mole_fractions": fractions}


@pytest.fixture
def doc():
    return {
        "units": [{"id": "F", "type": "feed"}, {"id": "V", "type": "valve"}, {"id": "P", "type": "product"}],
        "streams": [stream("V", "F", "V"), stream("out", "V", "P"), stream("other", "F", "P")],
        "results": {"converged": True, "streams": {
            "V": state(330, 200000, 0, {"a": 1, "c": 0}),
            "out": state(300, 100000, 0.5, {"a": 0.5, "b": 0.5}),
            "other": state(500, 400000, 1, {"c": 1}),
        }},
    }


def row(**changes):
    return {"node": {"kind": "unit", "id": "V"}, "part": "shell", "material": "Example alloy",
            "grade": "Example grade", "corrosion_allowance": 0.002, "lining_or_coating": "Example lining",
            "design_temperature": 330, "design_pressure": 200000, "status": "checked",
            "name": "Example reviewer", "date": "2026-12-24",
            "reference": {"document": "Example specification", "edition": "1", "page": "7"}, **changes}


def test_service_join_and_json(doc):
    result = material_schedule(doc, {"rows": [row(), row(node={"kind": "stream", "id": "V"}, part="piping")]})
    assert result["ok"] and result["solved"] and result["open_points"] == []
    # Valve extrema are min/max(330, 300) K and max(200000, 100000) Pa.
    # The valve sees a and b; c is zero in its inlet and positive elsewhere.
    unit, line = result["rows"]
    assert unit["service"] == {"temperature_min": 300, "temperature_max": 330, "pressure_max": 200000,
                               "components": ["a", "b"], "phases": ["liquid", "two_phase"]}
    assert line["service"] == {"temperature_min": 330, "temperature_max": 330, "pressure_max": 200000,
                               "components": ["a"], "phases": ["liquid"]}
    assert all(unit[key] == value for key, value in row().items() if key != "reference")
    assert unit["reference"]["page"] == "7"
    assert json.loads(json.dumps(result, allow_nan=False)) == result


def test_each_open_point(doc):
    doc["units"].append({"id": "H", "type": "heater"})
    result = material_schedule(doc, {"rows": [
        row(status="proposed", reference={}, design_temperature=329, design_pressure=199999),
        row(status="approved", date=None),
        row(node={"kind": "unit", "id": "unknown"}),
    ]})
    assert result["ok"]
    assert result["summary"]["rows_by_status"] == {"proposed": 1, "checked": 1, "approved": 1}
    assert Counter(point["check"] for point in result["open_points"]) == {
        "unknown_node": 1, "unit_without_row": 1, "missing_reference": 1, "missing_approval": 1,
        "design_temperature_below_service": 1, "design_pressure_below_service": 1, "duplicate_row": 1,
    }


def test_empty_and_unsolved(doc):
    empty = material_schedule(doc, {})
    assert empty["ok"] and empty["rows"] == []
    assert empty["open_points"] == [{"check": "unit_without_row", "node": {"kind": "unit", "id": "V"}}]
    doc["results"]["converged"] = False
    result = material_schedule(doc, {"rows": [row(design_temperature=300)]})
    assert result["ok"] and not result["solved"]
    assert result["rows"][0]["service"] is None and result["open_points"] == []


@pytest.mark.parametrize("changes", [
    {"node": []}, {"part": {}}, {"status": []}, {"date": "2026-02-30"}, {"reference": []},
    {"corrosion_allowance": -1}, {"design_temperature": float("nan")}, {"design_pressure": True},
])
def test_invalid_row(doc, changes):
    result = material_schedule(doc, {"rows": [row(**changes)]})
    assert not result["ok"]
    assert result["issues"][0]["code"] == "invalid_option"
    json.dumps(result, allow_nan=False)


def test_invalid_document_and_request(doc):
    assert not material_schedule([], {})["ok"]
    assert not material_schedule(doc, {"rows": {}})["ok"]
    doc["results"]["streams"]["V"]["pressure"]["value"] = float("inf")
    assert not material_schedule(doc, {"rows": [row()]})["ok"]
