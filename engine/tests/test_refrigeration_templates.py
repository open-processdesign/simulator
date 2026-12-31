"""T1531. Replay the published comparisons and check the cut-loop balances under D967."""
import csv
import json
from pathlib import Path

import pytest

from opd_engine.runtime import benchmark, simulate

ROOT = Path(__file__).resolve().parents[2]
CASES = ("r134a-purdue", "r134a-biomass-loop")


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


@pytest.mark.parametrize("slug", CASES)
def test_refrigeration_replay(slug):
    case = read(f"validation/{slug}.case.json")
    project = read(f"examples/templates/{slug}.opd.json")
    assert case["document"] == project
    assert project["thermo"]["package"] == "PRSV"
    result = benchmark(project, case)
    assert result["ok"], result["error"]
    with (ROOT / "validation/templates/refrigeration.csv").open(encoding="utf-8", newline="") as record:
        expected = [row for row in csv.DictReader(record) if row["case"] == slug]
    for row, saved in zip(result["rows"], expected, strict=True):
        assert row["label"]["en"] == saved["measurement"]
        for key in ("path", "unit", "status"):
            assert row[key] == saved[key]
        for key in ("reference", "tolerance"):
            assert row[key] == float(saved[key])
        assert str(row["absolute"]) == saved["absolute"]
        assert row["value"] == pytest.approx(float(saved["value"]), rel=1e-6, abs=1e-6)
        assert row["status"] in {"pass", "gap"}


@pytest.mark.parametrize("slug", (*CASES, "r134a-cold-room"))
def test_refrigeration_loop_closure(slug):
    if slug == "r134a-cold-room":
        project = read(f"validation/{slug}.case.json")["document"]
    else:
        project = read(f"examples/templates/{slug}.opd.json")
    result = simulate(project)
    assert result["converged"], result["issues"]
    results = result["document"]["results"]
    streams, units = results["streams"], results["units"]
    inlet, returned = streams["S1"], streams["RETURN"]
    assert abs(returned["temperature"]["value"] - inlet["temperature"]["value"]) <= .01
    for key in ("pressure", "molar_flow"):
        assert returned[key]["value"] == pytest.approx(inlet[key]["value"], rel=1e-5, abs=0)
    assert returned["mole_fractions"] == inlet["mole_fractions"] == {"r134a": 1}
    assert returned["vapor_fraction"]["value"] == inlet["vapor_fraction"]["value"] == 1

    cooling = units["EVAP"]["duty"]["value"]
    rejected = units["COND"]["duty"]["value"]
    work = units["COMP"]["power"]["value"]
    assert cooling > 0 and work > 0 and rejected < 0
    assert abs(cooling + rejected + work) <= 1e-5 * cooling
    throttle_residual = streams["S4"]["enthalpy_flow"]["value"] - streams["S3"]["enthalpy_flow"]["value"]
    assert abs(throttle_residual) <= 1e-5 * cooling
