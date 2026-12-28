"""NETL Case 1 D969 replay and numerical closure."""

import csv
import json
from pathlib import Path

import pytest

from opd_engine.runtime import benchmark, simulate

ROOT = Path(__file__).resolve().parents[2]
ATOMS = {
    "C": {"ch4": 1, "co": 1, "co2": 1},
    "H": {"ch4": 4, "h2": 2, "h2o": 2},
    "O": {"co": 1, "co2": 2, "h2o": 1},
    "N": {"n2": 2},
}


@pytest.mark.parametrize(
    "slug,package,inlet,outlets",
    [
        ("netl-case1-reformer", "IDEAL", "S7", ("S8",)),
        ("netl-case1-knockout", "PR", "WET", ("S10", "COND")),
    ],
)
def test_netl_unit_boundary(slug, package, inlet, outlets):
    project = json.loads((ROOT / f"examples/templates/{slug}.opd.json").read_text(encoding="utf-8"))
    case = json.loads((ROOT / f"validation/{slug}.case.json").read_text(encoding="utf-8"))
    assert project == case["document"]
    assert project["thermo"]["package"] == package

    result = benchmark(project, case)
    assert result["ok"], result["error"]
    with (ROOT / "validation/templates/hydrogen.csv").open(encoding="utf-8", newline="") as record:
        expected = [row for row in csv.DictReader(record) if row["case"] == slug]
    for row, saved in zip(result["rows"], expected, strict=True):
        assert row["label"]["en"] == saved["measurement"]
        for key in ("path", "unit", "status"):
            assert row[key] == saved[key]
        for key in ("reference", "tolerance"):
            assert row[key] == float(saved[key])
        assert row["value"] == pytest.approx(float(saved["value"]), rel=1e-6, abs=0)
        assert str(row["absolute"]) == saved["absolute"]
        assert row["status"] in {"pass", "gap"}

    solution = simulate(project)
    assert solution["converged"], solution["issues"]
    streams = solution["document"]["results"]["streams"]
    incoming = streams[inlet]
    outgoing = [streams[name] for name in outlets]
    mass = incoming["mass_flow"]["value"]
    assert abs(sum(s["mass_flow"]["value"] for s in outgoing) - mass) <= 1e-7 * mass

    weights = ATOMS.values() if inlet == "S7" else ({c: 1} for c in incoming["mole_fractions"])
    for weight in weights:
        def rate(stream):
            return stream["molar_flow"]["value"] * sum(
                stream["mole_fractions"][c] * count for c, count in weight.items()
            )

        feed_rate = rate(incoming)
        assert abs(sum(rate(s) for s in outgoing) - feed_rate) <= 1e-7 * feed_rate
