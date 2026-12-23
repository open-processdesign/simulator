"""Degrees of freedom and recycle diagnostics (T291, T296)."""

import copy
import json
from pathlib import Path

import pytest

from opd_engine.diagnostics import _growing, _rate
from opd_engine.runtime import diagnose, diagnose_json

EXAMPLES = Path(__file__).parents[2] / "examples"


def example(name):
    return json.loads((EXAMPLES / f"{name}.opd.json").read_text(encoding="utf-8"))


def unit(doc, uid):
    return next(u for u in doc["units"] if u["id"] == uid)


def row(answer, uid):
    return next(r for r in answer["units"] if r["id"] == uid)


@pytest.fixture(scope="module")
def loop():
    return example("hda-recycle-loop")


def test_solved_flowsheet_closes_every_unit():
    answer = diagnose(example("flash-drum"), {})
    assert answer["ok"] and answer["converged"] and answer["loops"] == []
    assert {r["status"] for r in answer["units"]} == {"ok"}
    assert all(r["degrees"] == 0 for r in answer["units"])
    flash = next(r for r in answer["units"] if r["type"] == "flash")
    assert abs(flash["mass_error"]) < 1e-9 and abs(flash["energy_error"]) < 1e-6


def test_missing_and_surplus_inputs_are_counted(loop):
    doc = copy.deepcopy(loop)
    del unit(doc, "H-1")["specs"]["temperature"]                       # one missing
    unit(doc, "H-2")["specs"]["duty"] = {"value": 1.0, "unit": "W"}    # one too many
    unit(doc, "SP-1")["specs"]["split_out2"] = {"value": 0.8, "unit": "1"}
    del next(s for s in doc["streams"] if s["id"] == "S1")["state"]["molar_flow"]
    answer = diagnose(doc, {})
    assert answer["ok"] and not answer["converged"] and answer["loops"] == []
    assert (row(answer, "H-1")["degrees"], row(answer, "H-1")["status"]) == (1, "under")
    assert (row(answer, "H-2")["degrees"], row(answer, "H-2")["status"]) == (-1, "over")
    assert (row(answer, "SP-1")["degrees"], row(answer, "SP-1")["status"]) == (-1, "over")
    assert row(answer, "FEED-1")["missing"] == ["molar_flow"]
    assert "molar_flow" not in row(answer, "FEED-1")["given"]
    assert row(answer, "R-1")["status"] == "ok"


def test_missing_and_surplus_do_not_cancel(loop):
    doc = copy.deepcopy(loop)
    drum = unit(doc, "F-1")["specs"]
    drum.pop("pressure", None), drum.pop("pressure_drop", None)
    drum["temperature"], drum["duty"] = {"value": 311.0, "unit": "K"}, {"value": 0.0, "unit": "W"}
    drum.pop("vapor_fraction", None)
    found = row(diagnose(doc, {}), "F-1")
    assert (found["degrees"], found["status"]) == (0, "inconsistent")


def test_three_choices_given_is_two_too_many(loop):
    doc = copy.deepcopy(loop)
    unit(doc, "H-1")["specs"].update(temperature={"value": 900.0, "unit": "K"}, duty={"value": 0.0, "unit": "W"},
                                     vapor_fraction={"value": 1.0, "unit": "1"})
    assert row(diagnose(doc, {}), "H-1")["degrees"] == -2


def test_open_splits_and_ports(loop):
    doc = copy.deepcopy(loop)
    unit(doc, "SP-1")["specs"].clear()
    doc["streams"] = [s for s in doc["streams"] if s["id"] != "S10"]
    answer = diagnose(doc, {})
    assert row(answer, "SP-1")["missing"] == ["split_out1"]
    assert row(answer, "F-1")["open_ports"] == ["liquid"] and row(answer, "F-1")["status"] == "open"


def test_recycle_history(loop):
    answer = diagnose({**loop, "study": {"anything": 1}}, {})
    [found] = answer["loops"]
    assert answer["converged"] and found["converged"] and found["advice"] == "none"
    assert found["tears"] == ["S11"] and found["passes"] == len(found["history"])
    assert found["residual"] <= 1e-8 < found["history"][-2]["residual"]
    assert set(found["unit_changes"]) == set(found["units"])
    assert 0.5 < found["history"][0]["residual"] <= 1  # empty start value: the share of the largest component


def test_the_passes_left_are_predicted(loop):
    [short] = diagnose(loop, {"method": "direct", "max_iterations": 40})["loops"]
    assert not short["converged"] and short["advice"] == "more_passes"
    [full] = diagnose(loop, {"method": "direct"})["loops"]
    assert full["converged"]
    assert 40 + short["passes_left"] == pytest.approx(full["passes"], abs=3)


def test_component_without_a_way_out(loop):
    doc = copy.deepcopy(loop)
    unit(doc, "SP-1")["specs"]["split_out1"]["value"] = 0.0  # purge closed: methane stays in the gas loop
    answer = diagnose(doc, {"max_iterations": 30})
    [found] = answer["loops"]
    assert not answer["converged"] and found["advice"] == "build_up" and "methane" in found["growing"]
    assert "toluene" not in found["growing"]


def test_rate_and_growth_by_hand():
    assert _rate([1.0, 0.5, 0.25, 0.125]) == pytest.approx(0.5)
    assert _rate([1.0, 0.5]) is None
    steady = [{"a": 10.0 + k, "b": 5.0} for k in range(8)]
    settling = [{"a": 10.0 - 0.5**k, "b": 5.0} for k in range(8)]
    assert _growing(steady) == ["a"] and _growing(settling) == []


def test_failing_unit_is_named(loop, monkeypatch):
    from opd_engine.adapters import reference

    def broken(*_):
        raise RuntimeError("no solution")

    monkeypatch.setitem(reference._SOLVERS, "conversion_reactor", broken)
    answer = diagnose(loop, {})
    assert answer["failed_unit"] == "R-1" and not answer["converged"]


@pytest.mark.parametrize("request_", [{"method": "magic"}, {"max_iterations": 0}, {"max_iterations": 2.5},
                                      {"tolerance": 1.0}, {"tolerance": True}])
def test_bad_request(loop, request_):
    answer = diagnose(loop, request_)
    assert not answer["ok"] and answer["issues"][0]["severity"] == "error"


def test_invalid_document():
    answer = json.loads(diagnose_json('{"units": 5}', "{}"))
    assert not answer["ok"] and answer["issues"][0]["code"] == "invalid_document"
