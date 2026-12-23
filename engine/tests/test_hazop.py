import json

import pytest

from opd_engine.hazop import hazop, hazop_template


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
