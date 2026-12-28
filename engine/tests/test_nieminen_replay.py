"""D965 unit screens with documented alternate property methods and known gaps."""

import csv
from pathlib import Path
import runpy

import pytest

pytest.importorskip("thermo")

REPLAY = Path(__file__).resolve().parents[2] / "validation" / "templates"


def test_nieminen_replay_keeps_d965_limits_and_known_gaps():
    case = runpy.run_path(str(REPLAY / "nieminen.py"))
    rows = list(case["rows"]())
    with (REPLAY / "nieminen.csv").open(encoding="utf-8", newline="") as file:
        saved = list(csv.DictReader(file))

    assert len(rows) == len(saved) == 22
    assert {row["path"] for _, row in rows if row["status"] == "gap"} == {
        "streams.S13.temperature",
        "streams.S32.mass_flow",
        "streams.S32.mass_flow.co2",
        "streams.S32.mass_fractions.methanol",
        "streams.S33.mass_flow",
        "streams.S33.mass_flow.co2",
    }
    other_limits = {"degC": 1.05, "1": 0.07, "%": 0.55}
    for (name, row), recorded in zip(rows, saved, strict=True):
        assert (name, row["path"], row["unit"]) == (recorded["case"], recorded["path"], recorded["unit"])
        assert row["reference"] == float(recorded["reference"])
        assert row["status"] == recorded["status"]
        assert row["value"] == pytest.approx(float(recorded["value"]), rel=1e-6, abs=1e-8)
        assert row["absolute"]
        expected_limit = 0.5 + 0.02 * abs(row["reference"]) if row["unit"] == "kg/h" else other_limits[row["unit"]]
        assert row["tolerance"] == pytest.approx(expected_limit)
