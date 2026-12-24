"""The recorder of the validation campaign and the reports made from its record (T539, T541)."""

import json
import re
import subprocess
import sys
from pathlib import Path

import campaign
import pytest

ENGINE = Path(__file__).resolve().parents[1]
ROW = {"case_id": "VAL-X-1", "task_id": "T1", "category": "thermo", "planned_case_intent": "", "reference_fixture": "", "execution_status": "not run"}


def run(*arguments):
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *arguments], cwd=ENGINE, capture_output=True, text=True, timeout=120)


def test_a_run_records_tests_functions_and_units(tmp_path):
    pytest.importorskip("thermo")
    if not hasattr(sys, "monitoring"):
        pytest.skip("recording needs Python 3.12")
    names = ["tests/test_reference_adapter.py::test_ideal_flash_matches_raoult_hand_calculation", "tests/test_water.py"]
    answer = run(*names, "--campaign-record", str(tmp_path))
    assert answer.returncode == 0, answer.stdout
    record = campaign.read_record(tmp_path)
    first = f"engine/{names[0]}"
    assert record["tests"][first]["outcome"] == "passed" and record["tests"][first]["seconds"] > 0
    # Each function belongs to the tests that entered it, and only to those.
    assert first in record["calls"]["adapters.reference:ReferenceAdapter.simulate"]
    water = {t for name, tests in record["calls"].items() if name.startswith("water:") for t in tests}
    assert water and all(t.startswith("engine/tests/test_water.py") for t in water)
    assert any(kind == "flash" and package == "IDEAL" and "temperature" in specs and first in tests for (kind, package, specs), tests in record["solved"].items())
    assert first in record["outputs"]["flash.duty"]


def test_selection_by_suite_and_kind_of_check():
    one = next(r for r in campaign.read_plan() if r["reference_fixture"].startswith("engine/tests/test_val_properties.py::") and "[" not in r["reference_fixture"])

    def listed(*options):
        return set(re.findall(r"^tests/\S+", run("tests/test_val_properties.py", "--collect-only", *options).stdout, re.M))

    chosen = listed("--suite", one["case_id"])
    assert chosen and {t.partition("[")[0] for t in chosen} == {one["reference_fixture"].removeprefix("engine/")}
    suite, negative = listed("--suite", one["task_id"]), listed("--suite", one["task_id"], "--check", "negative")
    assert chosen <= suite and negative < suite
    refused = run("tests/test_water.py", "--collect-only", "--suite", "T0")
    assert refused.returncode == 4 and "not in the campaign plan: T0" in refused.stderr + refused.stdout


def test_kind_of_check_follows_the_intent():
    kinds = {text: campaign.check_of({**ROW, "planned_case_intent": text}) for text in (
        "Invalid range or temperature cross", "Mass/element/energy balance", "Second independent scenario or regression fixture", "Second operating or feed condition — additional distinct reference set 2")}
    assert list(kinds.values()) == ["negative", "balance", "reference", "variation"]


def test_names_of_tests_are_those_of_the_plan():
    assert campaign.full_id("tests/a.py::t[heater \\u2192 valve \\xe9]") == "engine/tests/a.py::t[heater → valve é]"


def test_status_of_planned_cases():
    record = {"tests": {"engine/tests/a.py::test_a[1]": {"outcome": "passed", "seconds": 1.0}, "engine/tests/a.py::test_a[2]": {"outcome": "failed", "seconds": 2.0},
                        "engine/tests/a.py::test_ab": {"outcome": "skipped", "seconds": 0.0}, f"{campaign.CASE_TEST}[water]": {"outcome": "passed", "seconds": 0.5}}}
    links = ["engine/tests/a.py::test_a[1]", "engine/tests/a.py::test_a", "engine/tests/a.py::test_ab", "engine/tests/a.py::test_gone",
             "validation/water.case.json", "web/src/a.test.ts::adds", ""]
    rows = [{**ROW, "reference_fixture": link} for link in links] + [{**ROW, "execution_status": "blocked: no data"}]
    cases = campaign.case_status(record, rows)
    # One failed parameter set fails the case that rests on the whole test.
    assert [c["status"] for c in cases] == ["passed", "failed", "skipped", "absent", "passed", "web", "not run", "blocked"]
    assert cases[1]["seconds"] == 3.0 and cases[7]["reason"] == "blocked: no data"
    text = campaign.cases_markdown(cases, record)
    assert "| All | 8 | 2 | 1 | 1 | 1 | 1 | 1 | 1 | 6 |" in text and "VAL-X-1 (T1): failed" in text


def test_inventory_names_what_no_test_enters():
    pytest.importorskip("thermo")
    functions = campaign.public_functions()
    assert "water:water_targets" in functions and not any("_json" in f and ":_" in f for f in functions)
    record = {"tests": {}, "imported": {"unit_models:share"}, "calls": {f: {"t"} for f in functions if f not in ("water:water_targets", "runtime:simulate", "unit_models:share")}, "outputs": {"flash.duty": {"t"}},
              "solved": {("flash", "PR", ("temperature",)): {"t"}}}
    found = campaign.inventory(record, {"runtime:simulate": "why", "gone:function": "old", "runtime:validate": "tested"})
    assert found["untested"] == ["runtime:simulate", "water:water_targets"] and found["unexplained"] == ["water:water_targets"]
    assert found["stale"] == ["gone:function", "runtime:validate"]
    assert found["units"]["flash"] == {"tests": 1, "packages": ["PR"], "spec_sets": 1, "specs_never_solved": [], "outputs": ["duty"]}
    assert "stage_column" in campaign.inventory_markdown(found)


def test_every_exception_has_a_reason():
    explained = json.loads(campaign.UNTESTED.read_text(encoding="utf-8"))
    assert all(len(reason) > 15 for reason in explained.values()) and set(explained) <= set(campaign.public_functions())
