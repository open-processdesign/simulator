"""Validation Center (T315): every case in `validation/` is solved and held to its limits."""

import copy
import json
from pathlib import Path

import campaign
import jsonschema
import pytest

pytest.importorskip("thermo")

from opd_engine.__main__ import main
from opd_engine.runtime import benchmark, benchmark_json

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = json.loads((ROOT / "schema" / "validation-case.schema.json").read_text(encoding="utf-8"))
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
    assert case["id"] == name
    # The branch of the kind first: "is not valid under any of the given schemas" does not help anybody.
    branch = next(b for b in SCHEMA["oneOf"] if b["properties"]["kind"]["const"] == case["kind"])
    jsonschema.validate(case, {**branch, "$defs": SCHEMA["$defs"]})
    jsonschema.validate(case, SCHEMA)
    if case["kind"] == "bubble":
        assert all(sum(p["x"].values()) == pytest.approx(1) for p in case["points"])


def test_units_exist_and_nothing_is_compared_twice():
    assert campaign.case_problems(list(CASES.values())) == []


def test_a_copied_case_is_noticed_whatever_its_name():
    first = CASES["electrolyte-nacl"]
    copied = {**copy.deepcopy(first), "id": "other", "title": {"en": "Other", "tr": "Başka"}}
    assert campaign.scenarios([first, copied]) == {k: [*v, "other"] for k, v in campaign.scenarios([first]).items()}
    assert len(campaign.case_problems([first, copied])) == sum(len(r["checks"]) for r in first["runs"])
    # Another condition is another scenario.
    copied["runs"][0]["request"]["substances"][0]["molality"] *= 1.5
    assert len(campaign.scenarios([first, copied])) == len(first["runs"]) + 1
    bubble = CASES["ethanol-water-1atm"]
    turned = {**copy.deepcopy(bubble), "id": "turned", "components": bubble["components"][::-1], "points": bubble["points"][::-1]}
    assert len(campaign.scenarios([bubble, turned])) == 1
    copied["runs"][0]["checks"][0]["unit"] = "furlong"
    assert "other: unknown unit 'furlong'" in campaign.case_problems([copied])


@pytest.mark.parametrize("change", [
    lambda c: c["source"].pop("text"), lambda c: c["runs"][0]["checks"][0].pop("tolerance"), lambda c: c["title"].pop("tr"),
    lambda c: c["runs"][0]["checks"][0].update(tolerance=0), lambda c: c.update(checks=c["runs"][0]["checks"]), lambda c: c.update(expected=1),
    lambda c: c["source"].update(rights="copied")])
def test_an_incomplete_case_is_refused(change):
    case = copy.deepcopy(CASES["electrolyte-nacl"])
    jsonschema.validate(case, SCHEMA)
    change(case)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(case, SCHEMA)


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
