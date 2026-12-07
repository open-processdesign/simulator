import copy

import pytest

from test_reference_adapter import ENGINE, heater_doc, q


def ref(kind, id_, field):
    return {"kind": kind, "id": id_, "field": field}


def test_set_and_bounded_adjust_match_an_outlet_temperature():
    doc = heater_doc({"duty": q(1000, "W"), "pressure": q(101325, "Pa")})
    doc["study"] = {
        "sets": [{"source": ref("stream", "S1", "pressure"),
                  "destination": ref("unit", "H-1", "pressure"), "offset": -1325}],
        "adjust": [{"variable": ref("unit", "H-1", "duty"),
                    "observe": ref("stream", "S2", "temperature"), "target": q(325, "K"),
                    "lower": 0, "upper": 1e6}],
        "sensitivity": {"variable": ref("stream", "S1", "temperature"), "values": [290, 310],
                        "observe": [ref("unit", "H-1", "duty"), ref("stream", "S2", "pressure")]},
    }
    original = copy.deepcopy(doc)
    solved = ENGINE.simulate(doc)
    assert solved.converged, solved.issues
    assert doc == original
    assert solved.document["units"] == original["units"]
    results = solved.document["results"]
    assert results["streams"]["S2"]["temperature"]["value"] == pytest.approx(325, abs=1e-5)
    assert results["streams"]["S2"]["pressure"]["value"] == pytest.approx(100000)
    adjustment = results["study"]["adjustments"][0]
    assert adjustment["value"]["value"] > 1000
    rows = results["study"]["sensitivity"]["rows"]
    assert rows[0]["outputs"][0]["value"] > rows[1]["outputs"][0]["value"]
    assert rows[0]["outputs"][1]["value"] == pytest.approx(100000)


def test_an_unreachable_target_is_reported():
    doc = heater_doc({"duty": q(5, "W")})
    doc["study"] = {"adjust": [{"variable": ref("unit", "H-1", "duty"),
                              "observe": ref("stream", "S2", "temperature"),
                              "target": q(325, "K"), "lower": 0, "upper": 10}]}
    result = ENGINE.simulate(doc)
    assert not result.converged
    assert any(issue.code == "invalid_study" and "not bracketed" in issue.params["detail"]
               for issue in result.issues)


def test_two_design_targets_are_satisfied_in_the_same_solution():
    doc = heater_doc({"duty": q(1000, "W"), "pressure": q(100000, "Pa")})
    doc["study"] = {"adjust": [
        {"variable": ref("unit", "H-1", "duty"), "observe": ref("stream", "S2", "temperature"),
         "target": q(325, "K"), "lower": 0, "upper": 1e6},
        {"variable": ref("unit", "H-1", "pressure"), "observe": ref("stream", "S2", "pressure"),
         "target": q(90000, "Pa"), "lower": 80000, "upper": 120000},
    ]}
    result = ENGINE.simulate(doc)
    assert result.converged, result.issues
    stream = result.document["results"]["streams"]["S2"]
    assert stream["temperature"]["value"] == pytest.approx(325, abs=1e-5)
    assert stream["pressure"]["value"] == pytest.approx(90000, abs=0.01)


def test_a_failed_sensitivity_case_keeps_other_rows():
    doc = heater_doc({"temperature": q(325, "K")})
    doc["study"] = {"sensitivity": {"variable": ref("stream", "S1", "pressure"),
                                   "values": [101325, -100, 120000],
                                   "observe": [ref("unit", "H-1", "duty")]}}
    result = ENGINE.simulate(doc)
    assert result.converged, result.issues
    rows = result.document["results"]["study"]["sensitivity"]["rows"]
    assert [row["input"]["value"] for row in rows] == [101325, -100, 120000]
    assert "outputs" in rows[0] and "outputs" in rows[2]
    assert "error" in rows[1]


def test_cycles_in_set_are_rejected_before_solving():
    doc = heater_doc({"temperature": q(325, "K")})
    inlet = ref("stream", "S1", "temperature")
    outlet = ref("unit", "H-1", "temperature")
    doc["study"] = {"sets": [{"source": inlet, "destination": outlet},
                            {"source": outlet, "destination": inlet}]}
    assert any(issue.code == "invalid_study" and "cycle" in issue.params["detail"]
               for issue in ENGINE.validate(doc))
