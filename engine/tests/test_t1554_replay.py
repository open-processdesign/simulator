"""Replay the published T1554 operating points through the public reference path."""

import json
from pathlib import Path

import pytest

from opd_engine.runtime import benchmark, validate

CASES = sorted((Path(__file__).resolve().parents[2] / "validation").glob("t1554-*.case.json"))


@pytest.mark.parametrize("path", CASES, ids=[path.stem for path in CASES])
def test_published_input_modes(path):
    case = json.loads(path.read_text(encoding="utf-8"))
    issues = validate(case["document"], engine="reference")
    assert not [issue for issue in issues if issue["severity"] == "error"], issues

    result = benchmark(None, case)
    assert result["ok"], result["error"]
    assert [row["status"] for row in result["rows"]] == [
        "gap" if "gap" in check else "pass" for check in case["checks"]
    ], result["rows"]
