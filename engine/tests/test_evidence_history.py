"""Errors of the cases from release to release, and what no case covers (T1406, D906)."""

import copy
import importlib.util
import json
import re

import pytest

pytest.importorskip("thermo")

from test_evidence_ranges import CASES, ROOT

from opd_engine import __version__
from opd_engine.__main__ import changes_markdown
from opd_engine.evidence.gaps import collect
from opd_engine.evidence.history import changes, snapshot
from opd_engine.runtime import benchmark, evidence_changes, evidence_changes_json

RELEASES = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (ROOT / "validation" / "releases").glob("*.json")}


@pytest.fixture(scope="module")
def solved():
    return [{"case": CASES[n], "answer": benchmark(None, CASES[n])} for n in ("propane-butane-273k", "hydrate-co2-h2s", "carbonate-ph")]


def test_a_change_shows_both_values(solved):
    before = snapshot(solved, "1", "2026-01-01")
    later = copy.deepcopy(solved)
    rows = [r for r in later[0]["answer"]["rows"] if r["quantity"] == "pressure" and r["model"] == "PR"]
    for r in rows:
        r["value"] = r["reference"] * 1.25
    found = changes(before, snapshot(later, "2", "2026-02-01"))
    line, = found["lines"]
    assert (line["case"], line["quantity"], line["method"], line["change"]) == ("propane-butane-273k", "bubble_pressure", "PR", "larger")
    errors = [abs(r["value"] / r["reference"] - 1) for r in solved[0]["answer"]["rows"] if r["quantity"] == "pressure" and r["model"] == "PR"]
    assert line["before"]["mean_absolute"] == pytest.approx(sum(errors) / len(errors), rel=1e-3)
    assert line["after"]["mean_absolute"] == pytest.approx(0.25)
    assert found["counts"]["larger"] == 1 and found["counts"]["same"] == sum(len(c["lines"]) for c in before["cases"].values()) - 1
    answer = evidence_changes({"older": before, "newer": snapshot(later, "2", "2026-02-01")})
    assert answer["ok"] and answer["lines"] == found["lines"]
    assert json.loads(evidence_changes_json(json.dumps({"older": before, "newer": before})))["lines"] == []


def test_edited_missing_and_new_cases_are_not_called_a_change_of_the_engine(solved):
    before = snapshot(solved, "1", "2026-01-01")
    edited = copy.deepcopy(solved)
    edited[0]["answer"]["rows"][0]["reference"] *= 1.1
    found = changes(before, snapshot(edited, "2", "2026-02-01"))
    assert {x["change"] for x in found["lines"]} == {"reference"} and {x["case"] for x in found["lines"]} == {"propane-butane-273k"}
    # A case that fails has no error; it is lost and not perfect.
    broken = [*solved[1:], {"case": solved[0]["case"], "answer": {"rows": []}}]
    lost = changes(before, snapshot(broken, "2", "2026-02-01"))
    assert {x["change"] for x in lost["lines"]} == {"lost"} and all(x["after"] is None for x in lost["lines"])
    assert {x["change"] for x in changes(snapshot(broken, "1", ""), before)["lines"]} == {"new"}


def test_every_release_is_kept():
    """A new version needs its file: `python engine/scripts/evidence_history.py save <version>`."""
    released = re.findall(r"^## \[(\d+\.\d+\.\d+)\]", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)
    assert __version__ in released and set(released) <= set(RELEASES)
    for label, kept in RELEASES.items():
        assert kept["label"] == label and set(kept["cases"]) and re.fullmatch(r"\d{4}-\d\d-\d\d", kept["date"])
    # Between 0.1.3 and the state of 27 December the parameters of ThermoML came in.
    found = {(x["case"], x["quantity"], x["method"]): x for x in changes(RELEASES["0.1.3"], RELEASES["2026-12-27"])["lines"]}
    assert "smaller" in {x["change"] for x in found.values()} and "new" in {x["change"] for x in found.values()}


def test_the_command_names_the_last_release(tmp_path, solved):
    (tmp_path / "releases").mkdir()
    assert changes_markdown(str(tmp_path / "empty"), []) == ""
    (tmp_path / "releases" / "9.json").write_text(json.dumps(snapshot(solved, "9.9.9", "2030-01-01")), encoding="utf-8")
    worse = copy.deepcopy(solved)
    for r in worse[1]["answer"]["rows"]:
        r["value"] += 3.0
    text = changes_markdown(str(tmp_path), [(x["case"], x["answer"]) for x in worse])
    assert "Errors against 9.9.9" in text and re.search(r"\| [\d.]+ K \| [\d.]+ K \| (larger|smaller) \|", text)


def test_the_gap_list_is_that_of_the_examples(tmp_path):
    spec = importlib.util.spec_from_file_location("evidence_history", ROOT / "engine" / "scripts" / "evidence_history.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    script.write_gaps(tmp_path / "gaps.md")
    assert (tmp_path / "gaps.md").read_text(encoding="utf-8") == (ROOT / "docs" / "EVIDENCE_GAPS.md").read_text(encoding="utf-8"), \
        "run: python engine/scripts/evidence_history.py gaps"


def test_equal_gaps_are_joined():
    row = {"subject": "equilibrium", "type": "flash", "phases": ["vapour-liquid"], "method": "PR", "components": {"a": "A", "b": "B"}, "verdict": "none", "without_case": [], "other_methods": ["SRK"], "pairs": []}
    unit = {**row, "subject": "unit", "method": "SRK"}
    found = collect({"one": [row, unit], "two": [row, {**unit, "method": "PR"}], "three": [{**row, "verdict": "partly"}]})
    assert [(g["subject"], g["examples"]) for g in found] == [("equilibrium", ["one", "two"]), ("unit", ["one", "two"])]
