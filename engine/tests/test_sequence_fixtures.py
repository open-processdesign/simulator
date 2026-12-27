"""Whole comparisons with their reports for the tests of the screen (T1376), from the invented cases of `sequence_cases.py`.

    python engine/tests/test_sequence_fixtures.py    writes them again after a change of the contract, the report or the cases

They are marked `origin: fixture`, and the app refuses to show such data (web/src/synthesis/session.ts).
"""

import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine import runtime
from opd_engine.synthesis.contract import Comparison
from sequence_cases import CASES

SOURCES = Path(__file__).resolve().parents[2] / "web" / "src"
FOLDER = SOURCES / "synthesis" / "fixtures"
NAMES = ("costlier", "indistinguishable", "not_converged", "infeasible", "eliminated", "halted", "stopped", "generated", "four_components")


def answer(name):
    return json.loads(runtime.sequence_report_json(json.dumps(CASES[name]())))


@pytest.mark.parametrize("name", NAMES)
def test_fixture_is_what_the_engine_answers(name):
    written = json.loads((FOLDER / f"{name}.json").read_text(encoding="utf-8"))
    assert written["comparison"]["origin"] == written["report"]["origin"] == "fixture"
    assert Comparison.model_validate(written["comparison"]).to_dict() == written["comparison"]
    assert answer(name) == written, "run this file to write the fixtures again"


def test_fixtures_stay_out_of_the_app():
    """Only tests may read them."""
    users = [p.name for p in SOURCES.rglob("*.ts*") if any(f in p.read_text(encoding="utf-8") for f in ("synthesis/fixtures", "./fixtures/"))]
    assert users and all(".test." in name for name in users), users


if __name__ == "__main__":
    FOLDER.mkdir(exist_ok=True)
    for name in NAMES:
        (FOLDER / f"{name}.json").write_text(json.dumps(answer(name), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
