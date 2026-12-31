"""The Gil base case uses the ethanol mass rate and the base-case references."""

import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine.runtime import simulate

ROOT = Path(__file__).resolve().parents[2]


def test_gil_base_case_duty_on_ethanol_basis():
    case = json.loads((ROOT / "validation/extractive-ethanol-two-solvents-20.case.json")
                      .read_text(encoding="utf-8"))
    # A total-stream mass denominator cannot express Table 4. Table 5 uses
    # preheated feed and supplies no independent references for this point.
    assert [row["path"] for row in case["checks"]] == ["streams.OUT0.mole_fractions.et"]
    result = simulate(case["document"])
    assert result["converged"], result["issues"]
    data = result["document"]["results"]
    distillate = data["streams"]["OUT0"]
    ethanol_rate = distillate["mass_flow"]["value"] * distillate["mass_fractions"]["et"]
    duty = data["units"]["U"]["reboiler_duty"]["value"]
    assert duty / ethanol_rate / 1000 == pytest.approx(1797, rel=0.04)
