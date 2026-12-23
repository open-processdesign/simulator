import json

import pytest

from opd_engine.alarms import alarms


def alarm(value, **data):
    return {"value": value, "operator_action": "Check the controller", **data}


def row(variable="temperature", unit="K", kind="stream", **limits):
    return {"node": {"kind": kind, "id": "shared"}, "variable": variable, "unit": unit, "limits": limits}


def document(temperature=325, **stream):
    return {"streams": [{"id": "shared"}], "units": [{"id": "shared", "type": "heater"}],
            "results": {"converged": True,
                        "streams": {"shared": {"temperature": {"value": temperature, "unit": "K"}, **stream}},
                        "units": {"shared": {"duty": {"value": 500, "unit": "W"}}}}}


@pytest.mark.parametrize(("temperature", "state"), [
    (279, "outside_design"), (280, "LL"), (290, "LL"), (300, "L"), (305, "outside_normal"),
    (310, "normal"), (330, "normal"), (335, "outside_normal"), (340, "H"), (350, "HH"),
    (360, "HH"), (361, "outside_design"),
])
def test_states_and_signed_margins(temperature, state):
    request = {"rows": [row(design_min=280, low_low=alarm(290), low=alarm(300),
                            normal_low=310, normal_high=330, high=alarm(340),
                            high_high=alarm(350), design_max=360)]}
    result = alarms(document(temperature), request)
    assert result["ok"] and not result["findings"]
    checked = result["rows"][0]
    assert (checked["value"], checked["state"]) == (temperature, state)
    if temperature == 340:
        # 340 - 280 = 60 K to the lower design limit, 330 - 340 = -10 K to normal upper.
        assert checked["margins"] == {"design_min": 60, "low_low": 50, "low": 40, "normal_low": 30,
                                      "normal_high": -10, "high": 0, "high_high": 10, "design_max": 20}
    json.dumps(result, allow_nan=False)


def test_partial_order_and_design_equality():
    request = {"rows": [row(design_min=300, low=alarm(300), high_high=alarm(300), design_max=300)]}
    result = alarms(document(), request)
    assert result["findings"] == [{
        "row_index": 0, "node": {"kind": "stream", "id": "shared"}, "variable": "temperature",
        "check": "order", "lower": "low", "upper": "high_high", "strict": True,
    }]
    assert result["rows"][0]["state"] == "invalid"
    assert not alarms(document(), {"rows": [row(normal_low=325, normal_high=325)]})["findings"]


def test_reset_points_and_action_findings():
    result = alarms(document(), {"rows": [row(
        normal_low=310, normal_high=330, low=alarm(300, deadband=10),
        high={"value": 340, "deadband": 11, "operator_action": " ", "response_time": 5, "setpoint_tag": "TAH"},
        high_high=alarm(350, deadband=19),
    )]})
    # 300 + 10 = 310 and 340 - 11 = 329 reach normal. 350 - 19 = 331 stays above it.
    assert {(f["check"], f["field"]) for f in result["findings"]} == {
        ("deadband_overlaps_normal", "low"), ("deadband_overlaps_normal", "high"),
        ("missing_operator_action", "high"),
    }
    assert result["rows"][0]["state"] == "normal"
    assert result["rows"][0]["limits"]["high"]["response_time"] == 5


def test_units_and_counts_for_nodes_with_the_same_id():
    doc = document(mass_flow={"value": 2, "unit": "kg/s"})
    variable_rows = [
        row("flow", "kg/s", high=alarm(3, priority="urgent")),
        row("duty", "W", "unit", high=alarm(450, priority="urgent"), high_high=alarm(550)),
        row("level", "m", "unit", high=alarm(2, priority="advisory")),
    ]
    result = alarms(doc, {"rows": variable_rows})
    assert [(r["value"], r["state"]) for r in result["rows"]] == [(2, "normal"), (500, "H"), (None, "missing")]
    # One urgent alarm per node and one unassigned alarm on the unit.
    assert result["priority_counts"] == {
        "total": {"by_priority": {"urgent": 2, "advisory": 1}, "unassigned": 1},
        "by_node": [
            {"node": {"kind": "stream", "id": "shared"}, "by_priority": {"urgent": 1}, "unassigned": 0},
            {"node": {"kind": "unit", "id": "shared"}, "by_priority": {"urgent": 1, "advisory": 1}, "unassigned": 1},
        ],
    }


def test_unit_findings_for_entries_and_results():
    result = alarms(document(pressure={"value": 2, "unit": "bar"}), {"rows": [
        row("pressure", "Pa", high=alarm(300_000, unit="bar")),
        row("duty", "kW", "unit", design_max=600),
    ]})
    assert [(f["field"], f["unit"]) for f in result["findings"]] == [
        ("high", "bar"), ("result", "bar"), ("unit", "kW"), ("result", "W"),
    ]
    assert [r["state"] for r in result["rows"]] == ["invalid", "invalid"]


def test_unknown_nodes_duplicates_and_unsolved_values():
    doc = document()
    doc["results"]["converged"] = False
    known = row(design_max=400)
    unknown = {**known, "node": {"kind": "stream", "id": "typo"}}
    result = alarms(doc, {"rows": [known, unknown, known]})
    assert [f["check"] for f in result["findings"]] == ["unknown_node", "duplicate_variable"]
    assert [r["state"] for r in result["rows"]] == ["missing", "missing", "invalid"]
    assert all(r["value"] is None and not r["margins"] for r in result["rows"])


@pytest.mark.parametrize("request_data", [
    None, {"rows": {}}, {"rows": [row(design_max=True)]}, {"rows": [row(design_max=float("nan"))]},
    {"rows": [row(low={"value": 300, "priority": []})]}, {"rows": [row(low=alarm(300, deadband=-1))]},
    {"rows": [row(low=alarm(300, response_time=float("inf")))]}, {"rows": [row(highest=340)]},
])
def test_bad_input_is_json(request_data):
    result = alarms(document(), request_data)
    assert not result["ok"] and result["issues"]
    for issue in result["issues"]:
        assert issue["code"] in {"invalid_option", "out_of_range"}
        assert set(issue["params"]) == ({"target", "spec", "min", "max"} if issue["code"] == "out_of_range"
                                        else {"target", "option"})
    json.dumps(result, allow_nan=False)
