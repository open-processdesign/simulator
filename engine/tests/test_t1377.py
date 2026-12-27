"""D851. Exercise the full-precision checks not expressible as single benchmark paths."""
import json
import runpy
from pathlib import Path

import pytest

pytest.importorskip("thermo")

VALIDATION = Path(__file__).resolve().parents[2] / "validation"
REPLAY = runpy.run_path(str(VALIDATION / "t1377" / "compare.py"))


@pytest.mark.parametrize("sequence", ["direct", "indirect"])
def test_patil_fixed_settings_and_independent_observations(sequence):
    records, pairs = REPLAY["compare"](sequence)
    assert len(pairs) == 3 and all(p["source"] in {"database", "estimated"} for p in pairs)
    duties = [r for r in records if r[3] == "kW"]
    assert len(duties) == 5
    assert all(row[-1] == "within" for row in duties)
    assert duties[-1][5] == pytest.approx(sum(r[5] for r in duties if r[2] == "reboiler_duty"))
    gaps = {(r[1], r[2]) for r in records if r[-1] == "outside"}
    assert gaps == (set() if sequence == "direct" else {("B1", "bottoms"), ("B2", "bottoms")})
    # Preserve the known misses as gaps. An improvement needs a report update.
    assert [r[1] for r in records if r[-1] == "below"] == ["benzene"]
    assert len([r for r in records if r[2] == "recovery" and 0 < r[5] <= 1]) == 3
    case = json.loads((VALIDATION / f"patil-{sequence}.case.json").read_text())
    for check in case["checks"]:
        reference = abs(check["reference"])
        rounding = 0.00005 if check["reference"] == -1337.1176 else 0.005
        expected = rounding + (0.02 * reference if check["unit"] == "kW" else 0)
        assert check["tolerance"] * reference == pytest.approx(expected, abs=1e-12)


def test_printed_precision_including_trailing_zeroes():
    limit = REPLAY["duty_limit"]
    assert limit("-1119.00") == pytest.approx(22.385)
    assert limit("2708.9") == pytest.approx(54.228)
    assert limit("-1337.1176") == pytest.approx(26.742402)
