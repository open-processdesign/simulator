"""Steps of the iterative solvers (T1408): what the run did, for runs that converge and runs that do not."""

import copy
import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine.adapters.reference import ReferenceAdapter
from opd_engine.runtime import selected_json, simulate, simulate_json

EXAMPLES = Path(__file__).parents[2] / "examples"


def example(name):
    return json.loads((EXAMPLES / f"{name}.opd.json").read_text("utf-8"))


def steps(trace):
    return {s["key"]: s for s in trace["steps"]}


def values(step):
    return {k: v["value"] for k, v in step.get("values", {}).items()}


def rows(step):
    return [r["values"] for r in step["table"]["rows"]]


@pytest.mark.parametrize("method", ["wegstein", "direct", "broyden", "newton"])
def test_recycle_that_converges(method):
    result = ReferenceAdapter(recycle_method=method).simulate(example("hda-recycle-loop"))
    assert result.converged and all(k.startswith("stream/") for k in result.traces)
    s = steps(result.document["results"]["traces"]["recycle/S11"])
    said = next(i.params for i in result.issues if i.code == "recycle_converged")
    stop, passes = values(s["recycle.stop_converged"]), rows(s[f"recycle.{method}"])
    assert stop["iterations"] == len(passes) == said["iterations"]
    assert values(s[f"recycle.{method}"])["passes"] == said["passes"]
    assert stop["recycle_change"] == passes[-1][0] <= stop["tolerance"] == 1e-8 < passes[-2][0]
    assert rows(s["recycle.start"])[0][2] == 0  # the stream has no starting value


def test_recycle_that_starts_from_given_values():
    doc = example("hda-recycle-loop")
    solved = simulate(doc)["document"]["results"]["streams"]["S11"]
    stream = next(s for s in doc["streams"] if s["id"] == "S11")
    stream["state"] = {k: solved[k] for k in ("temperature", "pressure", "molar_flow", "mole_fractions")}
    s = steps(simulate(doc)["document"]["results"]["traces"]["recycle/S11"])
    assert rows(s["recycle.start"])[0] == pytest.approx([solved[k]["value"] for k in ("temperature", "pressure", "molar_flow")])


def test_recycle_that_does_not_converge():
    result = ReferenceAdapter(max_iterations=4).simulate(example("hda-recycle-loop"))
    assert not result.converged and "results" not in result.document
    s = steps(result.traces["recycle/S11"])
    stop = values(s["recycle.stop_limit"])
    assert stop["iterations"] == stop["iteration_limit"] == 4 and stop["recycle_change"] > stop["tolerance"]
    said = next(i.params for i in result.issues if i.code == "recycle_not_converged")
    assert said["residual"] == pytest.approx(stop["recycle_change"], rel=0.01)


def test_main_solve_reports_actual_order_and_recycle_history(monkeypatch):
    from opd_engine.adapters import reference

    entered = []
    calculate = reference.calculate_unit

    def record(unit, *args, **kwargs):
        entered.append(unit.id)
        return calculate(unit, *args, **kwargs)

    monkeypatch.setattr(reference, "calculate_unit", record)
    doc = example("hda-recycle-loop")
    response = json.loads(simulate_json(json.dumps(doc)))
    order = response["diagnostics"]["order"]
    assert set(order) == {unit["id"] for unit in doc["units"]}
    assert order == list(dict.fromkeys(entered))
    loop, = response["diagnostics"]["loops"]
    saved = steps(response["document"]["results"]["traces"]["recycle/S11"])
    assert loop["tears"] == ["S11"]
    assert [row["residual"] for row in loop["history"]] == [row[0] for row in rows(saved["recycle.wegstein"])]
    assert loop["reason"] == "converged"


@pytest.mark.parametrize("scope", [None, {"unit_ids": ["P-1", "H-1", "T-1"]}])
def test_cancel_stops_entering_units_and_leaves_engine_ready(scope):
    doc = json.dumps(example("benzene-toluene-rigorous-column"))
    polls = 0

    def stop():
        nonlocal polls
        polls += 1
        return polls >= 3

    def run(callback=None):
        if scope:
            return json.loads(selected_json(doc, json.dumps(scope), callback))
        return json.loads(simulate_json(doc, stop=callback))

    cancelled = run(stop)
    assert cancelled["cancelled"] and not cancelled["converged"]
    assert cancelled["document"] == {}
    assert len(cancelled["diagnostics"]["order"]) == 1
    restarted = run()
    assert restarted["converged"]
    if scope:
        assert restarted["diagnostics"]["order"] == restarted["executed"] == scope["unit_ids"]


def test_bubble_point_column():
    doc = example("benzene-toluene-rigorous-column")
    results = simulate(doc)["document"]["results"]
    s = steps(results["traces"]["T-1"])
    stop, passes = values(s["column.stop_converged"]), rows(s["column.bubble_point_iterations"])
    assert len(passes) == stop["iterations"] == results["units"]["T-1"]["iterations"]["value"]
    assert [stop["temperature_change"], stop["relative_flow_change"]] == passes[-1]
    assert passes[-1][0] < stop["temperature_tolerance"] < passes[0][0]
    start = values(s["column.bubble_point_start"])
    assert start["start_top_temperature"] < start["start_bottom_temperature"]


def column(**specs):
    doc = example("benzene-toluene-rigorous-column")
    unit = next(u for u in doc["units"] if u["id"] == "T-1")
    for name, (value, unit_) in specs.items():
        unit["specs"][name] = {"value": value, "unit": unit_}
    return doc, unit


def test_search_for_a_purity():
    doc, unit = column(column_target_fraction=(0.97, "1"), target_reflux_min=(1.0, "1"), target_reflux_max=(4.0, "1"))
    unit["options"] = {**unit.get("options", {}), "column_target_metric": "purity", "column_target_component": "benzene", "column_target_product": "distillate"}
    answer = simulate(doc)
    assert answer["converged"], answer["issues"]
    results = answer["document"]["results"]
    search = steps(results["traces"]["T-1"])["column.target_search"]
    assert values(search)["searched_value"] == results["units"]["T-1"]["reflux_ratio"]["value"]
    assert values(search)["achieved_fraction"] == pytest.approx(0.97, abs=1e-6)
    assert rows(search)[0][0] == 1 and rows(search)[1][0] == 4 and len(rows(search)) > 3


def test_column_that_fails(monkeypatch):
    from opd_engine.adapters import reference

    solve = reference.solve_column
    monkeypatch.setattr(reference, "solve_column", lambda *a, **k: solve(*a, **k, max_iterations=3))
    answer = simulate(example("benzene-toluene-rigorous-column"))
    assert [i["code"] for i in answer["issues"] if i["severity"] == "error"] == ["column_not_converged"]
    s = steps(answer["traces"]["T-1"])
    assert values(s["column.stop_limit"])["iterations"] == 3 == len(rows(s["column.bubble_point_iterations"]))


def test_stage_columns():
    results = simulate(example("acetone-absorber-stripper"))["document"]["results"]
    for uid in ("C-1", "C-2"):
        s = steps(results["traces"][uid])
        runs, last = rows(s["column.newton_runs"]), rows(s["column.newton_iterations"])
        stop = values(s["column.stop_newton"])
        assert sum(r[2] for r in runs) == stop["iterations"] and runs[-1][2] == len(last)
        assert last[-1][0] == stop["scaled_residual"] < stop["tolerance"] == 1e-9


def test_stage_column_without_a_solution(monkeypatch):
    from opd_engine.stage_column import _Stages

    newton = _Stages.newton
    monkeypatch.setattr(_Stages, "newton", lambda self, X, limit=60: newton(self, X, 1))
    answer = simulate(example("acetone-absorber-stripper"))
    assert not answer["converged"]
    found = steps(answer["traces"][answer["issues"][-1]["target"]["id"]])
    assert values(found["column.stop_no_start"])["scaled_residual"] > 1e-9 and len(rows(found["column.newton_runs"])) > 1


def study(**changes):
    doc = example("flash-drum")
    unit = next(u for u in doc["units"] if u["type"] == "flash")
    variable = {"kind": "unit", "id": unit["id"], "field": "temperature"}
    doc["study"] = {"optimize": {"goal": "minimize", "objective": {"kind": "formula", "id": "gap", "field": "value"},
                                 "variables": [{"variable": variable, "lower": 360.0, "upper": 380.0}], **changes},
                    "formulas": [{"id": "gap", "variables": {"x": {"kind": "unit", "id": unit["id"], "field": "vapor_fraction"}},
                                  "expression": "(x - 0.5)**2", "unit": "1"}]}
    return doc, unit


def test_optimiser():
    doc, unit = study()
    answer = simulate(doc)
    assert answer["converged"], answer["issues"]
    results = answer["document"]["results"]
    s = steps(results["traces"]["study/optimiser"])
    optimum = results["study"]["optimum"]
    trials = s["optimiser.trials"]
    assert values(trials) == {"trials": optimum["evaluations"], "failed_trials": optimum["failed"]}
    better = [r[0] for r in rows(trials)]
    assert better == sorted(better, reverse=True) and better[-1] == optimum["objective"]["value"]
    assert rows(s["optimiser.input"])[0] == [360.0, 380.0, unit["specs"]["temperature"]["value"], optimum["variables"][0]["value"]["value"]]
    assert "optimiser.stop_settled" in s


def test_optimiser_without_a_result():
    doc, _ = study(constraints=[{"observe": {"kind": "formula", "id": "gap", "field": "value"}, "lower": 5.0}])
    answer = simulate(doc)
    assert not answer["converged"]
    s = steps(answer["traces"]["study/optimiser"])
    assert "table" not in s["optimiser.trials"] and "optimiser.stop_no_result" in s


def test_the_answer_does_not_depend_on_the_notes():
    doc = example("hda-recycle-loop")
    a, b = simulate(doc), simulate(copy.deepcopy(doc))
    assert a["document"]["results"]["streams"] == b["document"]["results"]["streams"]
