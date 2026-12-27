"""Sizes, utilities and annual cost per property method (T1420)."""

import copy
import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine import runtime

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
BASIS = {"operating_hours": 8000, "capital_charge": 0.2}


@pytest.fixture(scope="module")
def solutions():
    doc = json.loads((EXAMPLES / "benzene-toluene-rigorous-column.opd.json").read_text(encoding="utf-8"))
    out = {}
    for row in runtime.method_variants(doc, {"methods": ["PR", "SRK"]})["methods"]:
        result = runtime.simulate({**doc, "thermo": row["thermo"]})
        assert result["converged"]
        out[row["method"]] = result["document"]
    return out


def test_the_sums_are_those_of_the_cost_utility_and_hydraulics_tools(solutions):
    doc = solutions["PR"]
    before = copy.deepcopy(doc)
    found = runtime.method_cost(doc, BASIS)
    assert found["ok"] and found["complete"] and doc == before
    sized = copy.deepcopy(doc)  # the column of the example has no diameter in its results; the hydraulics tool gives it
    size = runtime.hydraulics(doc, {"unit": "T-1"})["values"]
    sized["results"]["units"]["T-1"] |= {"column_diameter": size["diameter"], "column_active_height": size["height"], "column_actual_trays": size["actual_trays"]}
    equipment, plan = runtime.costing(sized, {}), runtime.utilities(doc, {"operating_time": 8000 * 3600})
    assert found["totals"]["capital"] == equipment["totals"]["total_module_cost"]
    assert found["totals"]["utilities"]["value"] == plan["totals"]["annual_cost"]["value"]
    assert found["totals"]["annual"]["value"] == pytest.approx(.2 * found["totals"]["capital"]["value"] + found["totals"]["utilities"]["value"])


def test_one_basis_for_all_methods(solutions):
    found = {m: runtime.method_cost(doc, BASIS) for m, doc in solutions.items()}
    assert found["PR"]["basis"] == found["SRK"]["basis"]
    assert found["PR"]["totals"] != found["SRK"]["totals"]
    assert {(e["unit"], e["equipment"]) for e in found["PR"]["equipment"]} == {(e["unit"], e["equipment"]) for e in found["SRK"]["equipment"]}


def test_hours_and_charge_change_only_their_part(solutions):
    base = runtime.method_cost(solutions["PR"], BASIS)["totals"]
    half = runtime.method_cost(solutions["PR"], {**BASIS, "operating_hours": 4000})["totals"]
    assert half["utilities"]["value"] == pytest.approx(base["utilities"]["value"] / 2) and half["capital"] == base["capital"]
    dear = runtime.method_cost(solutions["PR"], {**BASIS, "cepci": 794})["totals"]
    assert dear["capital"]["value"] == pytest.approx(2 * base["capital"]["value"]) and dear["utilities"] == base["utilities"]


def test_a_unit_without_a_size_gives_no_annual_cost():
    doc = json.loads((EXAMPLES / "butanol-water-decanter.opd.json").read_text(encoding="utf-8"))
    solved = runtime.simulate(doc)["document"]
    found = runtime.method_cost(solved, BASIS)
    assert found["ok"] and not found["complete"] and "D-1" in found["missing"] and "annual" not in found["totals"]


def test_bad_input_is_refused(solutions):
    for request in ({}, {**BASIS, "operating_hours": 9000}, {**BASIS, "capital_charge": -1}):
        assert not runtime.method_cost(solutions["PR"], request)["ok"]
    assert not runtime.method_cost({**solutions["PR"], "results": None}, BASIS)["ok"]
    assert json.loads(runtime.method_cost_json(json.dumps(solutions["PR"]), json.dumps(BASIS)))["ok"]
