import json

import pytest

from opd_engine.hazop import example_risk_matrix, hazop, hazop_template


def _node(kind, node_id):
    return {"kind": kind, "id": node_id}


def _row(row_id, node_id, status="reviewed", **fields):
    return {
        "id": row_id, "node": _node("unit", node_id), "guide_word": "no", "parameter": "flow",
        "causes": "Entered cause", "consequences": "Entered consequence", "safeguards": "Entered safeguard",
        "status": status, "reviewer": "A. Reviewer", "review_date": "2026-12-20", "actions": [],
        **fields,
    }


def _action(action_id, due, status="open", **fields):
    return {"id": action_id, "text": "Verify the record", "responsible": "A. Owner",
            "due_date": due, "status": status, **fields}


def test_template_for_stream_vessel_and_reactor():
    doc = {"streams": [{"id": "A", "from": {"unit": "A", "port": "liquid"},
                        "to": {"unit": "B", "port": "in"}}],
           "units": [{"id": "A", "type": "flash"}, {"id": "B", "type": "pfr"}]}
    result = hazop_template(doc, {})
    assert result["ok"] and result["issues"] == []
    rows = result["rows"]
    # Stream: 4 flow + 2 temperature + 2 pressure + 5 composition = 13.
    # Flash adds 3 level prompts; PFR adds 7 reaction prompts, for 49 total.
    assert len({row["id"] for row in rows}) == len(rows) == 49
    assert [len([row for row in rows if row["node"] == node])
            for node in (_node("stream", "A"), _node("unit", "A"), _node("unit", "B"))] == [13, 16, 20]
    assert {(row["node"]["id"], row["node"]["kind"], row["guide_word"]) for row in rows
            if row["parameter"] == "level"} == {("A", "unit", "no"), ("A", "unit", "more"), ("A", "unit", "less")}
    assert {(row["node"]["id"], row["guide_word"]) for row in rows if row["parameter"] == "reaction"} == {
        ("B", guide) for guide in ("no", "more", "less", "reverse", "as well as", "part of", "other than")}
    assert {row["parameter"] for row in rows if row["guide_word"] == "reverse"} == {"flow", "reaction"}
    assert all(row["status"] == "open" and row["actions"] == [] and row["risk_rating"] is None for row in rows)
    assert all(row["causes"] == row["consequences"] == row["safeguards"] == "" for row in rows)
    chosen = hazop_template(doc, {"nodes": [_node("unit", "B"), _node("stream", "A")]})
    assert chosen["rows"] == rows[29:] + rows[:13]
    checked = hazop(doc, {"rows": rows, "as_of": "2026-12-23"})
    assert checked["ok"] and checked["findings"] == []
    assert checked["summary"]["rows_by_node"] == {"stream:A": 13, "unit:A": 16, "unit:B": 20}
    assert not checked["summary"]["review_complete"]
    json.dumps([result, chosen, checked], allow_nan=False)


def test_summary_boundary_and_completeness():
    doc = {"units": [{"id": "A", "type": "heater"}, {"id": "B", "type": "pipe"},
                     {"id": "C", "type": "pipe"}]}
    rows = [_row("R1", "A", actions=[
        _action("yesterday", "2026-12-22"), _action("today", "2026-12-23"),
        _action("tomorrow", "2026-12-24"),
    ]), _row("R2", "B", "closed", actions=[
        _action("finished", "2026-12-21", "done", completion_date="2026-12-22"),
    ]), _row("R3", "A", "open", reviewer="", review_date=None)]
    summary = hazop(doc, {"rows": rows, "as_of": "2026-12-23"})["summary"]
    # Three rows: two at A, one at B. Of three open actions, only yesterday is late.
    assert summary["rows_by_status"] == {"open": 1, "reviewed": 1, "closed": 1}
    assert summary["rows_by_node"] == {"unit:A": 2, "unit:B": 1, "unit:C": 0}
    assert summary["nodes_without_rows"] == [_node("unit", "C")]
    assert [action["action_id"] for action in summary["open_actions"]] == ["yesterday", "today", "tomorrow"]
    assert [action["action_id"] for action in summary["overdue_actions"]] == ["yesterday"]
    assert not summary["review_complete"]
    rows[2] = _row("R3", "A")
    assert not hazop(doc, {"rows": rows, "as_of": "2026-12-23"})["summary"]["review_complete"]
    rows.append(_row("R4", "C", "open"))
    assert not hazop(doc, {"rows": rows, "as_of": "2026-12-23"})["summary"]["review_complete"]
    rows[3]["status"] = "reviewed"
    assert hazop(doc, {"rows": rows, "as_of": "2026-12-23"})["summary"]["review_complete"]
    assert not hazop({}, {"rows": [], "as_of": "2026-12-23"})["summary"]["review_complete"]


@pytest.mark.parametrize(("rows", "check"), [
    ([_row("R", "A"), _row("S", "missing")], "unknown_node"),
    ([_row("R", "A"), _row("R", "A")], "duplicate_row_id"),
    ([_row("R", "A", actions=[_action("X", "2026-12-23")]),
      _row("S", "A", actions=[_action("X", "2026-12-23")])], "duplicate_action_id"),
    ([_row("R", "A", reviewer="  ")], "missing_review"),
    ([_row("R", "A", review_date=None)], "missing_review"),
    ([_row("R", "A", "closed", review_date=None)], "missing_review"),
    ([_row("R", "A", "closed", actions=[_action("X", "2026-12-24")])], "closed_with_open_action"),
    ([_row("R", "A", actions=[_action("X", "2026-12-23", "done")])], "missing_completion_date"),
])
def test_worksheet_findings(rows, check):
    result = hazop({"units": [{"id": "A", "type": "heater"}]}, {"rows": rows, "as_of": "2026-12-23"})
    assert result["ok"] and result["issues"] == []
    assert [finding["check"] for finding in result["findings"]] == [check]
    assert not result["summary"]["review_complete"]
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize(("payload", "path"), [
    (None, "request"),
    ({"rows": []}, "as_of"),
    ({"rows": [], "as_of": "20261223"}, "as_of"),
    ({"rows": {}, "as_of": "2026-12-23"}, "rows"),
    ({"rows": [None], "as_of": "2026-12-23"}, "rows[0]"),
    ({"rows": [_row("R", "A", review_date="2026-02-29")], "as_of": "2026-12-23"}, "rows[0].review_date"),
    ({"rows": [_row("R", "A", guide_word={})], "as_of": "2026-12-23"}, "rows[0].guide_word"),
    ({"rows": [_row("R", "A", "done")], "as_of": "2026-12-23"}, "rows[0].status"),
    ({"rows": [_row("R", "A", causes=float("nan"))], "as_of": "2026-12-23"}, "rows[0].causes"),
    ({"rows": [_row("R", "A", actions=[_action("X", "bad")])], "as_of": "2026-12-23"}, "rows[0].actions[0].due_date"),
    ({"rows": [_row("R", "A", actions=[_action("X", "2026-12-23", "reviewed")])],
      "as_of": "2026-12-23"}, "rows[0].actions[0].status"),
    ({"rows": [_row("R", "A", actions=[_action("X", "2026-12-23", "done", completion_date="2026-13-01")])],
      "as_of": "2026-12-23"}, "rows[0].actions[0].completion_date"),
])
def test_malformed_worksheet(payload, path):
    result = hazop({}, payload)
    assert not result["ok"]
    assert result["issues"][0]["code"] == "invalid_option"
    assert result["issues"][0]["params"] == {"target": "HAZOP", "option": path}
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize(("doc", "payload"), [
    (None, {}), ({"units": None}, {}), ({"streams": [{"id": []}]}, {}),
    ({"streams": [{"id": "A"}, {"id": "A"}]}, {}), ({}, {"nodes": {}}),
    ({}, {"nodes": [_node("stream", "missing")]}),
    ({"streams": [{"id": "A"}]}, {"nodes": [_node("stream", "A"), _node("stream", "A")]}),
])
def test_malformed_template(doc, payload):
    result = hazop_template(doc, payload)
    assert not result["ok"] and result["issues"][0]["code"] == "invalid_option"
    json.dumps(result, allow_nan=False)


@pytest.fixture
def risk_matrix():
    return {
        "severity": [{"id": "minor", "label": "Minor"}, {"id": "major", "label": "Major"},
                     {"id": "severe", "label": "Severe"}],
        "likelihood": [{"id": "rare", "label": "Rare"}, {"id": "likely", "label": "Likely"}],
        "classes": [{"id": "green", "label": "Green"}, {"id": "amber", "label": "Amber"},
                    {"id": "red", "label": "Red"}],
        "cells": [["green", "green"], ["green", "amber"], ["amber", "red"]],
    }


def _risk_review(rows, **options):
    return hazop({"units": [{"id": "A", "type": "heater"}]},
                 {"as_of": "2026-12-23", "rows": rows, **options})


def test_risk_classes_counts_and_inclusive_tolerance(risk_matrix):
    minor_rare = {"severity": "minor", "likelihood": "rare"}
    severe_rare = {"severity": "severe", "likelihood": "rare"}
    severe_likely = {"severity": "severe", "likelihood": "likely"}
    rows = [
        _row("R1", "A", risk_rating={"before": severe_likely, "after": severe_rare}),
        _row("R2", "A", risk_rating={"before": minor_rare, "after": severe_likely}),
        _row("R3", "A", risk_rating={"after": severe_likely}),
        _row("R4", "A", risk_rating={"before": severe_likely}),
        _row("R5", "A", risk_rating=None),
    ]
    result = _risk_review(rows, risk_matrix=risk_matrix, highest_tolerable_class="amber")
    assert result["ok"] and result["issues"] == []
    risk = result["risk"]
    # Severe/likely is red, severe/rare amber, and minor/rare green.
    # Before: red, green, missing, red, missing. After: amber, red, red, missing, missing.
    assert [(r["row_id"], r["before"] and r["before"]["class"],
             r["after"] and r["after"]["class"]) for r in risk["ratings"]] == [
        ("R1", "red", "amber"), ("R2", "green", "red"), ("R3", None, "red"),
        ("R4", "red", None), ("R5", None, None),
    ]
    assert risk["counts_by_class"] == {
        "before": {"green": 1, "amber": 0, "red": 2},
        "after": {"green": 0, "amber": 1, "red": 2},
    }
    assert risk["counts_by_cell"] == {
        "before": {"minor": {"rare": 1, "likely": 0}, "major": {"rare": 0, "likely": 0},
                   "severe": {"rare": 0, "likely": 2}},
        "after": {"minor": {"rare": 0, "likely": 0}, "major": {"rare": 0, "likely": 0},
                  "severe": {"rare": 1, "likely": 2}},
    }
    for stage, missing in (("before", ["R3", "R5"]), ("after", ["R4", "R5"])):
        assert [r["row_id"] for r in risk["unrated_rows"][stage]] == missing
        assert sum(risk["counts_by_class"][stage].values()) + len(missing) == len(rows)
    assert [r["row_id"] for r in risk["above_tolerance"]] == ["R2", "R3"]
    assert [(f["check"], f["row_id"]) for f in result["findings"]] == [("risk_worsened", "R2")]
    assert not result["summary"]["review_complete"]
    json.dumps(result, allow_nan=False)


def test_worse_rating_within_class_and_optional_tolerance(risk_matrix):
    minor_rare = {"severity": "minor", "likelihood": "rare"}
    minor_likely = {"severity": "minor", "likelihood": "likely"}
    major_rare = {"severity": "major", "likelihood": "rare"}
    result = _risk_review([
        _row("R1", "A", risk_rating={"before": minor_rare, "after": minor_likely}),
        _row("R2", "A", risk_rating={"before": minor_likely, "after": major_rare}),
        _row("R3", "A", risk_rating={"before": minor_rare, "after": minor_rare}),
    ], risk_matrix=risk_matrix)
    # All cells are green. Only R1 increases a coordinate without decreasing the other.
    assert [(f["check"], f["row_id"]) for f in result["findings"]] == [("risk_worsened", "R1")]
    assert result["risk"]["highest_tolerable_class"] is None
    assert result["risk"]["above_tolerance"] == []


def test_non_monotonic_matrix_reports_both_axes(risk_matrix):
    risk_matrix["cells"][-1][-1] = "green"
    result = _risk_review([], risk_matrix=risk_matrix)
    assert not result["ok"] and result["issues"][0]["code"] == "invalid_option"
    # Severe/likely is now green, below both of its amber neighbours.
    lower = {"severity": "severe", "likelihood": "likely", "class": "green"}
    assert result["findings"] == [
        {"check": "non_monotonic_matrix", "axis": "severity",
         "lower": {"severity": "major", "likelihood": "likely", "class": "amber"}, "higher": lower},
        {"check": "non_monotonic_matrix", "axis": "likelihood",
         "lower": {"severity": "severe", "likelihood": "rare", "class": "amber"}, "higher": lower},
    ]
    json.dumps(result, allow_nan=False)


def test_example_is_a_valid_five_by_five_matrix():
    matrix = example_risk_matrix()
    assert matrix["example"] is True
    assert len(matrix["severity"]) == len(matrix["likelihood"]) == len(matrix["cells"]) == 5
    # The first column spans sums 2–6; the last spans sums 6–10.
    assert [line[0] for line in matrix["cells"]] == ["C1", "C1", "C1", "C2", "C2"]
    assert [line[-1] for line in matrix["cells"]] == ["C2", "C2", "C3", "C3", "C3"]
    assert _risk_review([], risk_matrix=matrix)["ok"]
    json.dumps(matrix, allow_nan=False)


def test_without_matrix_preserves_legacy_result():
    assert _risk_review([_row("R", "A", risk_rating={"after": {"severity": ["unrecognised"]}})]) == {
        "ok": True, "findings": [], "issues": [],
        "summary": {
            "as_of": "2026-12-23", "rows_by_status": {"open": 0, "reviewed": 1, "closed": 0},
            "rows_by_node": {"unit:A": 1}, "open_actions": [], "overdue_actions": [],
            "nodes_without_rows": [], "review_complete": True,
        },
    }


@pytest.mark.parametrize(("changes", "path"), [
    ({"severity": []}, "risk_matrix.severity"),
    ({"classes": [{"id": "red", "label": "R"}, {"id": "red", "label": "Other"}]}, "risk_matrix.classes[1].id"),
    ({"likelihood": [{"id": "rare", "label": " "}]}, "risk_matrix.likelihood[0].label"),
    ({"cells": [["green", "green"]]}, "risk_matrix.cells"),
    ({"cells": [["green"], ["green", "amber"], ["amber", "red"]]}, "risk_matrix.cells[0]"),
    ({"cells": [["green", "green", "green"], ["green", "amber"], ["amber", "red"]]}, "risk_matrix.cells[0]"),
    ({"cells": [[None, "green"], ["green", "amber"], ["amber", "red"]]}, "risk_matrix.cells[0][0]"),
    ({"cells": [["unknown", "green"], ["green", "amber"], ["amber", "red"]]}, "risk_matrix.cells[0][0]"),
])
def test_malformed_risk_matrix(risk_matrix, changes, path):
    result = _risk_review([], risk_matrix={**risk_matrix, **changes})
    assert not result["ok"] and result["issues"][0]["code"] == "invalid_option"
    assert result["issues"][0]["params"] == {"target": "HAZOP", "option": path}
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize(("rating", "path"), [
    ([], "risk_rating"),
    ({"before": "minor"}, "risk_rating.before"),
    ({"before": {"severity": "unknown", "likelihood": "rare"}}, "risk_rating.before.severity"),
    ({"after": {"severity": "minor", "likelihood": []}}, "risk_rating.after.likelihood"),
    ({"after": {"severity": "minor", "likelihood": "unknown"}}, "risk_rating.after.likelihood"),
    ({"after": {"severity": "minor"}}, "risk_rating.after.likelihood"),
])
def test_malformed_risk_rating(risk_matrix, rating, path):
    result = _risk_review([_row("R", "A", risk_rating=rating)], risk_matrix=risk_matrix)
    assert not result["ok"] and result["issues"][0]["code"] == "invalid_option"
    assert result["issues"][0]["params"]["option"] == f"rows[0].{path}"
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize(("options", "path"), [
    ({"risk_matrix": None}, "risk_matrix"),
    ({"highest_tolerable_class": "unknown"}, "highest_tolerable_class"),
    ({"highest_tolerable_class": None}, "highest_tolerable_class"),
])
def test_malformed_risk_options(risk_matrix, options, path):
    result = _risk_review([], **({"risk_matrix": risk_matrix} | options))
    assert not result["ok"] and result["issues"][0]["code"] == "invalid_option"
    assert result["issues"][0]["params"]["option"] == path
    json.dumps(result, allow_nan=False)
