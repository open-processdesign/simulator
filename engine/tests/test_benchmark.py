"""Validation Center (T315): every case in `validation/` is solved and held to its limits."""

import copy
import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine.__main__ import main
from opd_engine.benchmark import _UNITS
from opd_engine.runtime import benchmark, benchmark_json

ROOT = Path(__file__).resolve().parents[2]
CASES = {p.name.removesuffix(".case.json"): json.loads(p.read_text(encoding="utf-8")) for p in (ROOT / "validation").glob("*.case.json")}


def example(case):
    return json.loads((ROOT / "examples" / case["example"]).read_text(encoding="utf-8")) if "example" in case else None


@pytest.mark.parametrize("name", sorted(CASES))
def test_case_is_within_its_limits(name):
    case = CASES[name]
    answer = benchmark(example(case), case)
    bad = [r for r in answer["rows"] if r["status"] == "fail"]
    assert answer["status"] != "fail", answer["error"] or bad
    # A known gap that is gone: good news, but its note in the case file is now wrong. Remove it.
    assert answer["status"] != "closed", [r for r in answer["rows"] if r["status"] == "closed"]


@pytest.mark.parametrize("name", sorted(CASES))
def test_case_file_is_complete(name):
    case = CASES[name]
    checks = [c for part in case.get("runs", [case]) for c in part.get("checks", [])]
    assert case["id"] == name
    assert case["group"] in {"vle", "properties", "reaction", "process", "units"}
    assert case["source"]["kind"] in {"experiment", "simulator", "textbook", "standard"} and case["source"]["text"]
    texts = [case["title"], *(c["label"] for c in checks), *([case["note"]] if "note" in case else []),
             *(c["gap"] for c in checks if "gap" in c), *(g["note"] for g in case.get("gaps", []))]
    assert all(t["en"] and t["tr"] for t in texts)
    assert all(c["unit"] in _UNITS and c["tolerance"] > 0 for c in checks)
    if case["kind"] == "bubble":
        assert all(sum(p["x"].values()) == pytest.approx(1) for p in case["points"])


def test_orders_are_unique():
    assert len({c["order"] for c in CASES.values()}) == len(CASES)


def test_deviations_by_hand():
    case = CASES["evaporator-single"]
    row = benchmark(None, case)["rows"][0]
    assert row["deviation"] == pytest.approx((row["value"] - 149.3) / 149.3) and row["absolute"] is False
    case = CASES["dme-reactor"]
    row = benchmark(example(case), case)["rows"][0]
    assert row["unit"] == "degC" and row["absolute"] and row["deviation"] == pytest.approx(row["value"] - 365.65)


def test_mean_and_largest_deviation_of_a_series():
    answer = benchmark(None, CASES["ethanol-water-1atm"])
    rows = [abs(r["deviation"]) for r in answer["rows"] if r["model"] == "NRTL" and r["quantity"] == "temperature"]
    summary = next(s for s in answer["summary"] if s["model"] == "NRTL" and s["quantity"] == "temperature")
    assert summary["points"] == len(rows) == 5
    assert summary["mean"] == pytest.approx(sum(rows) / 5) and summary["largest"] == pytest.approx(max(rows))


def test_outside_the_limit_fails_unless_the_gap_is_explained():
    case = copy.deepcopy(CASES["evaporator-single"])
    case["checks"][0]["reference"] = 100.0
    assert benchmark(None, case)["status"] == "fail"
    case["checks"][0]["gap"] = {"en": "why", "tr": "neden"}
    assert benchmark(None, case)["status"] == "gap"
    case["checks"][0]["reference"] = 149.3
    assert benchmark(None, case)["status"] == "closed"


def test_gap_of_a_series():
    case = copy.deepcopy(CASES["ethanol-water-1atm"])
    case.update(models=["IDEAL"], gaps=[{"model": "IDEAL", "quantity": "y", "note": {"en": "a", "tr": "b"}}])
    status = {q: {r["status"] for r in benchmark(None, case)["rows"] if r["quantity"] == q} for q in ("temperature", "y")}
    assert "gap" in status["y"] and "fail" not in status["y"] and "fail" in status["temperature"]
    case["models"], case["gaps"][0]["model"] = ["NRTL"], "NRTL"
    assert benchmark(None, case)["status"] == "closed"


def test_a_case_that_cannot_be_solved_fails_with_the_reason():
    case = copy.deepcopy(CASES["evaporator-single"])
    case["checks"][0]["path"] = "values.nothing"
    answer = json.loads(benchmark_json("null", json.dumps(case)))
    assert answer["status"] == "fail" and "values.nothing" in answer["error"]
    case["request"]["steam_pressure"] = 1.0
    assert benchmark(None, case)["status"] == "fail"
    assert benchmark(None, {**case, "calculation": "simulate"})["error"] == "unknown calculation 'simulate'"
    assert benchmark(None, {"id": "x"})["status"] == "fail"


def test_command_line(tmp_path, capsys):
    good = CASES["evaporator-single"]
    (tmp_path / "a.case.json").write_text(json.dumps(good), encoding="utf-8")
    assert main(["benchmark", str(tmp_path)]) == 0
    assert "| Single-effect evaporator | textbook | 2 of 2 |" in capsys.readouterr().out
    bad = copy.deepcopy(good)
    bad["checks"][0]["reference"] = 100.0
    (tmp_path / "a.case.json").write_text(json.dumps(bad), encoding="utf-8")
    assert main(["benchmark", str(tmp_path)]) == 1
    assert "instead of 100 m2" in capsys.readouterr().out
    assert main(["benchmark", str(tmp_path / "none")]) == 2


def test_runs_join_the_rows_of_one_calculation_at_several_conditions():
    case = copy.deepcopy(CASES["electrolyte-nacl"])
    whole = benchmark(None, case)["rows"]
    assert len(whole) == sum(len(r["checks"]) for r in case["runs"])
    case["runs"] = case["runs"][1:]
    assert benchmark(None, case)["rows"] == whole[2:]
    case["runs"][0]["request"]["substances"][0]["molality"] = -1.0
    assert benchmark(None, case)["status"] == "fail"
