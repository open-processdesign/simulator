import json

import pytest

from opd_engine.safety_report import safety_report


def case():
    node = {"kind": "stream", "id": "S1"}
    temperature = {"value": 300, "unit": "K"}
    doc = {"streams": [{"id": "S1"}],
           "results": {"converged": True, "streams": {"S1": {"temperature": temperature}}}}
    def levels(*ids):
        return [{"id": i, "label": i} for i in ids]

    matrix = {"severity": levels("minor", "major"), "likelihood": levels("rare"),
              "classes": levels("low", "high"), "cells": [["low"], ["high"]]}
    rating = {"severity": "minor", "likelihood": "rare"}
    row = {"id": "R1", "node": node, "parameter": "temperature", "guide_word": "more",
           "status": "reviewed", "reviewer": "Reviewer", "review_date": "2026-12-22",
           "risk_rating": {"before": rating.copy(), "after": rating.copy()}}
    request = {
        "hazop": {"rows": [row], "as_of": "2026-12-23", "risk_matrix": matrix, "highest_tolerable_class": "low"},
        "alarms": {"rows": [{"node": node, "variable": "temperature", "unit": "K",
                             "limits": {"normal_low": 290, "normal_high": 310}}]},
        "approver": {"name": "Approver", "date": "2026-12-23"},
        "assumptions": ["Steady state"], "documents": [{"id": "PFD-1"}], "reviewers": ["Reviewer"],
    }
    return doc, request


def test_complete_record_with_omitted_sizing():
    doc, request = case()
    result = safety_report(doc, request)
    assert result["ok"] and result["status"] == "complete"
    assert {name: section["status"] for name, section in result["sections"].items()} == {
        "hazop": "complete", "risk_matrix": "complete", "alarms": "complete", "safety": "not_supplied",
    }
    assert result["items"] == [] and result["statement"] == "entered_data_not_safety_assessment"
    for key in ("assumptions", "documents", "reviewers", "approver"):
        assert result[key] == request[key]
    json.dumps(result, allow_nan=False)


def test_complete_record_with_real_tank_calculation():
    pytest.importorskip("thermo")
    doc, request = case()
    doc["components"] = [{"id": "water", "name": "Water", "cas": "7732-18-5"}]
    doc["thermo"] = {"package": "IDEAL"}
    doc["results"]["streams"]["S1"].update({
        "mole_fractions": {"water": 1.0}, "mass_flow": {"value": 2, "unit": "kg/s"},
        "vapor_fraction": {"value": 0, "unit": "1"}, "density": {"value": 1000, "unit": "kg/m3"},
        "volumetric_flow": {"value": 0.002, "unit": "m3/s"},
    })
    request["safety"] = [{"type": "tank", "stream": "S1", "time": 900, "fill_fraction": 0.9}]
    result = safety_report(doc, request)
    section = result["sections"]["safety"]
    assert result["ok"] and result["status"] == section["status"] == "complete"
    # 0.002 m3/s x 900 s / 0.9 = 2 m3 total volume.
    assert section["result"][0]["values"]["volume"]["value"] == pytest.approx(2)
    json.dumps(result, allow_nan=False)


def test_open_action_and_limit_excursion_are_each_counted_once():
    doc, request = case()
    row = request["hazop"]["rows"][0]
    row["actions"] = [
        {"id": tag, "text": "Check cooling", "responsible": "Operator", "due_date": due, "status": "open"}
        for tag, due in (("A1", "2026-12-22"), ("A2", "2026-12-23"))
    ]
    row["risk_rating"]["after"]["severity"] = "major"
    request["alarms"]["rows"][0]["limits"].update(
        high={"value": 320, "operator_action": "Restore cooling"}, design_max=330)
    doc["results"]["streams"]["S1"]["temperature"]["value"] = 335
    result = safety_report(doc, request)
    assert result["status"] == "incomplete"
    assert result["sections"]["hazop"]["status"] == "complete"
    assert result["sections"]["risk_matrix"]["reasons"] == ["risk_worsened", "above_tolerance"]
    assert result["sections"]["alarms"]["reasons"] == ["outside_limits"]
    first, second, risk, excursion = result["items"]
    actions = (first, second)
    assert [(item["action_id"], item["overdue"]) for item in actions] == [("A1", True), ("A2", False)]
    assert risk["source"] == "risk_matrix" and risk["row_id"] == "R1" and risk["class"] == "high"
    assert excursion["source"] == "alarms" and excursion["state"] == "outside_design"


@pytest.mark.parametrize(("section", "reason", "change"), [
    ("hazop", "no_rows", lambda d, r: r["hazop"].update(rows=[])),
    ("hazop", "uncovered_nodes", lambda d, r: d["streams"].append({"id": "S2"})),
    ("hazop", "rows_open", lambda d, r: r["hazop"]["rows"][0].update(status="open")),
    ("hazop", "worksheet_findings", lambda d, r: r["hazop"]["rows"][0].update(reviewer="")),
    ("risk_matrix", "no_ratings", lambda d, r: r["hazop"].update(rows=[])),
    ("risk_matrix", "missing_ratings", lambda d, r: r["hazop"]["rows"][0]["risk_rating"].pop("before")),
    ("risk_matrix", "missing_tolerance", lambda d, r: r["hazop"].pop("highest_tolerable_class")),
    ("risk_matrix", "missing_matrix", lambda d, r: r["hazop"].pop("risk_matrix")),
    ("alarms", "no_limits", lambda d, r: r["alarms"]["rows"][0].update(limits={})),
    ("alarms", "alarm_findings", lambda d, r: r["alarms"]["rows"][0]["limits"].update(high={"value": 330})),
    ("alarms", "missing_results", lambda d, r: d.pop("results")),
    ("safety", "no_sizing_requests", lambda d, r: r.update(safety=[])),
    ("safety", "sizing_failed", lambda d, r: r.update(safety=[{"type": "relief", "stream": "S1"}])),
])
def test_reasons_for_incomplete_sections(section, reason, change):
    doc, request = case()
    change(doc, request)
    result = safety_report(doc, request)
    assert result["status"] == result["sections"][section]["status"] == "incomplete"
    assert reason in result["sections"][section]["reasons"]
    json.dumps(result, allow_nan=False)


def test_sizing_warning_is_retained_as_a_plain_issue(monkeypatch):
    from opd_engine import safety
    from opd_engine.adapter import Issue, Severity

    monkeypatch.setattr(safety, "safety", lambda d, r: {
        "ok": True, "type": "tank", "values": {},
        "issues": [Issue(Severity.WARNING, "tank_diameter", "issues.tank_diameter")],
    })
    doc, request = case()
    request["safety"] = [{"type": "tank", "stream": "S1"}]
    result = safety_report(doc, request)
    assert result["ok"] and result["status"] == "incomplete"
    assert result["sections"]["safety"]["reasons"] == ["sizing_findings"]
    assert result["issues"][0]["code"] == "tank_diameter"
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("approval", [{}, {"name": "Approver"}, {"date": "2026-12-23"}])
def test_approval_requires_name_and_date(approval):
    doc, request = case()
    result = safety_report(doc, {**request, "approver": approval})
    assert result["ok"] and result["reasons"] == ["missing_approval"]


def test_blank_report_with_approver_is_incomplete():
    result = safety_report({}, {"approver": {"name": "Approver", "date": "2026-12-23"}})
    assert result["ok"] and result["status"] == "incomplete" and result["reasons"] == ["no_sections"]


def test_module_issues_survive_in_report():
    doc, request = case()
    request["hazop"]["risk_matrix"]["cells"] = [["high"], ["low"]]
    request["alarms"]["rows"][0]["limits"]["high"] = {"value": 340, "deadband": -2}
    request["safety"] = [{"type": "relief", "stream": "S1"}, [], {"type": "tank", "stream": []}]
    result = safety_report(doc, request)
    assert not result["ok"] and result["status"] == "incomplete"
    assert [issue["code"] for issue in result["issues"]] == [
        "invalid_option", "out_of_range", "safety_need_results", "invalid_option", "invalid_option",
    ]
    assert result["sections"]["hazop"]["result"]["findings"][0]["check"] == "non_monotonic_matrix"
    assert result["sections"]["risk_matrix"]["reasons"] == ["invalid_input"]
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("bad", [
    [], {"assumptions": [float("nan")]}, {"reviewers": {}}, {"safety": {}},
    {"approver": {"name": "Approver", "date": "2026-02-30"}},
])
def test_bad_report_input(bad):
    result = safety_report({}, bad)
    assert not result["ok"] and result["issues"][0]["code"] == "invalid_option"
    json.dumps(result, allow_nan=False)


def test_the_app_reaches_the_safety_modules_and_the_file_format_keeps_the_record():
    import json
    from pathlib import Path

    from jsonschema import Draft202012Validator
    from opd_engine import runtime
    from opd_engine.models import load

    root = Path(__file__).resolve().parents[2]
    doc = json.loads((root / "examples" / "flash-drum.opd.json").read_text(encoding="utf-8"))
    text = json.dumps(doc)
    rows = json.loads(runtime.hazop_template_json(text, "{}"))["rows"]
    alarm = {"node": {"kind": "stream", "id": doc["streams"][0]["id"]}, "variable": "temperature", "unit": "K", "limits": {"design_max": 500.0}}
    worksheet = {"rows": rows, "as_of": "2026-12-23"}
    assert json.loads(runtime.hazop_json(text, json.dumps(worksheet)))["ok"]
    assert json.loads(runtime.alarms_json(text, json.dumps({"rows": [alarm]})))["rows"][0]["state"] == "missing"
    report = json.loads(runtime.safety_report_json(text, json.dumps({"hazop": worksheet, "alarms": {"rows": [alarm]}, "approver": {"name": "", "date": None}})))
    assert report["ok"] and report["status"] == "incomplete"

    doc["safety"] = {"hazop": {"rows": rows}, "alarms": {"rows": [alarm]}, "assumptions": ["Fire case"], "approver": {"name": "Ada", "date": "2026-12-23"}}
    schema = json.loads((root / "schema" / "flowsheet.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(doc)
    assert load(doc).to_dict()["safety"] == doc["safety"]
