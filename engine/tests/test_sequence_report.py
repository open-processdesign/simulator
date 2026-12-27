"""Verdicts and the report of evidence and reasons (T1375; synthesis/report.py)."""

import copy
import json
import re
from pathlib import Path

import pytest

pytest.importorskip("thermo")

import sequence_cases as cases

from opd_engine import runtime
from opd_engine.synthesis.contract import REASONS, Comparison
from opd_engine.synthesis.report import NOTES, judge, report

TEXTS = json.loads((Path(__file__).resolve().parents[2] / "web" / "locales" / "tools.json").read_text(encoding="utf-8"))["sequence_report"]


def judged(data):
    answer = json.loads(runtime.sequence_report_json(json.dumps(data)))
    assert answer["ok"] and answer["issues"] == []
    # What the app gets back is a valid comparison again, and judging it once more changes nothing.
    assert judge(Comparison.model_validate(answer["comparison"])).to_dict() == answer["comparison"]
    return answer["report"]


def verdicts(data):
    return {c["id"]: (c["status"], [r["code"] for r in c["reasons"]]) for c in judged(data)["candidates"]}


def notes(data):
    return {n["code"]: n["params"] for n in judged(data)["notes"]}


@pytest.mark.parametrize("name, first, second", [
    ("costlier", ("accepted", ["lowest_cost"]), ("rejected", ["costlier"])),
    ("indistinguishable", ("accepted", ["cannot_be_distinguished"]), ("accepted", ["lowest_cost", "cannot_be_distinguished"])),
    ("not_converged", ("accepted", ["lowest_cost"]), ("undecided", ["not_converged"])),
    ("infeasible", ("rejected", ["purity_not_reached"]), ("accepted", ["lowest_cost"])),
    ("eliminated", ("accepted", ["lowest_cost"]), ("rejected", ["clearly_worse"])),
    ("halted", ("undecided", ["azeotrope"]), ("undecided", ["azeotrope"])),
    ("stopped", ("accepted", ["lowest_cost"]), ("undecided", ["stopped_by_user"])),
    ("generated", ("pending", []), ("pending", [])),
])
def test_every_candidate_gets_its_verdict_and_reason(name, first, second):
    assert verdicts(cases.CASES[name]()) == {"SEQ-1": first, "SEQ-2": second}


@pytest.mark.parametrize("name", cases.CASES)
def test_no_candidate_is_missing_or_without_a_reason(name):
    data = cases.CASES[name]()
    found = judged(data)["candidates"]
    assert sorted(c["id"] for c in found) == sorted(c["id"] for c in data["candidates"])
    for candidate in found:
        assert candidate["reasons"] or candidate["status"] == "pending"


def test_a_difference_counts_only_beyond_its_uncertainty():
    # √(30² + 40²) = 50, by hand
    for difference, second in ((49_999, "accepted"), (50_000, "accepted"), (50_001, "rejected")):
        data = cases.costed(500_000, 500_000 + difference)
        assert verdicts(data)["SEQ-2"][0] == second
        reason = judged(data)["candidates"][1]["reasons"][0]
        figures = {f["quantity"]: f["value"] for f in reason["figures"]}
        assert figures["difference"] == difference and figures["uncertainty"] == pytest.approx(50_000)
    assert verdicts(cases.costed(500_000, 500_000, (0, 0)))["SEQ-2"] == ("accepted", ["cannot_be_distinguished"])
    assert verdicts(cases.costed(500_000, 500_001, (0, 0)))["SEQ-2"] == ("rejected", ["costlier"])


def test_accepted_candidates_are_listed_with_the_cheapest_on_top():
    data = cases.CASES["indistinguishable"]()
    assert [c["id"] for c in judged(data)["candidates"]] == ["SEQ-2", "SEQ-1"]
    assert notes(data)["best_shared"] == {"best": "SEQ-2", "others": ["SEQ-1"]}


def test_a_candidate_that_was_not_judged_is_named_beside_the_best_one():
    assert notes(cases.CASES["not_converged"]()) == {"fixture": {}, "best": {"best": "SEQ-1"}, "undecided": {"candidates": ["SEQ-2"]}}
    assert "search_stopped" in notes(cases.CASES["stopped"]())
    budget = cases.costed(5e5, 6e5)
    budget["search"]["stopped"] = "budget"
    assert "search_budget" in notes(budget)


def test_a_result_that_exists_counts_more_than_the_screening():
    data = cases.costed(6e5, 5e5)
    data["candidates"][1]["screening"] = cases.CASES["eliminated"]()["candidates"][1]["screening"]
    assert verdicts(data)["SEQ-2"] == ("accepted", ["lowest_cost"])


def test_without_a_cost_there_is_no_verdict_on_the_cost():
    data = cases.costed(5e5, 6e5)
    data["candidates"][0]["cost"] = {"status": "incomplete", "reasons": [cases.reason("cost_incomplete", unit="T-1")]}
    assert verdicts(data) == {"SEQ-1": ("undecided", ["cost_incomplete"]), "SEQ-2": ("accepted", ["lowest_cost"])}
    data["candidates"][0]["cost"] = {}
    assert verdicts(data)["SEQ-1"] == ("pending", []) and notes(data)["pending"] == {"candidates": ["SEQ-1"]}
    for candidate in data["candidates"]:
        candidate["cost"], candidate["rigorous"] = {}, cases.CASES["infeasible"]()["candidates"][0]["rigorous"]
    assert "none_accepted" in notes(data)


def test_four_components_are_never_accepted_or_called_validated():
    data = cases.generated(4)
    worse = cases.CASES["eliminated"]()["candidates"][1]["screening"]
    data["candidates"][1]["screening"] = worse
    data["candidates"][2].update(screening={"status": "kept", "reasons": [cases.reason("best_of_screening")]},
                                 rigorous={"status": "not_solved", "reasons": [cases.reason("outside_rigorous_scope")]})
    found = judged(data)
    assert found["validation"] == "not_validated" and "not_validated" in notes(data)
    assert {c["id"]: c["status"] for c in found["candidates"]} == {**{f"SEQ-{k}": "undecided" for k in (1, 3, 4, 5)}, "SEQ-2": "rejected"}


def _walk(value, path=()):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _walk(item, (*path, key))
    elif isinstance(value, list):
        for item in value:
            yield from _walk(item, path)
    else:
        yield path, value


@pytest.mark.parametrize("name", cases.CASES)
def test_every_number_leads_to_its_source_and_none_is_a_score(name):
    found = judged(cases.CASES[name]())
    for path, value in _walk(found):
        if isinstance(value, (int, float)):
            # a number is the value of a figure or the number of its source, and nothing else
            assert path[-2] in ("figures", "problem", "basis") and path[-1] in ("value", "source"), path
        assert not {"score", "confidence", "reliability", "rating"} & set(path)
        if path[-1] == "source":
            source = found["sources"][value - 1]
            assert source["kind"] in ("calculation", "input", "literature") and source["ref"]
    used = {value for path, value in _walk(found) if path[-1] == "source"}
    assert used == set(range(1, len(found["sources"]) + 1))


def test_basis_is_shown_and_costs_keep_the_source_they_came_with():
    found = judged(cases.costed(5e5, 6e5))
    assert (found["currency"], found["cost_year"]) == ("USD", "2020")
    assert {f["quantity"] for f in found["basis"]} == {"cost_index", "operating_hours", "capital_charge", "steam_price"}
    given = {(f["quantity"], f.get("component")): f["value"] for f in found["problem"]}
    assert given["purity", "pentane"] == 0.98 and given["recovery", "hexane"] == 0.97 and given["column_pressure", None] == 5e5
    figures = {f["quantity"]: f for f in found["candidates"][1]["reasons"][0]["figures"]}
    assert found["sources"][figures["best_cost"]["source"] - 1]["ref"] == "tests.sequence_cases:figure"
    assert found["sources"][figures["difference"]["source"] - 1]["ref"] == "synthesis.report:judge"


def test_test_data_say_so_first_and_calculated_data_do_not():
    for make in cases.CASES.values():
        assert judged(make())["notes"][0]["code"] == "fixture"
    assert "fixture" not in notes({**cases.generated(), "origin": "calculated"})


def test_a_halted_comparison_says_why_once_for_the_whole():
    found = judged(cases.CASES["halted"]())
    assert [r["code"] for r in found["halted"]] == ["azeotrope"] and "best" not in notes(cases.CASES["halted"]())


def test_the_input_is_not_changed_and_bad_input_is_an_issue():
    data = Comparison.model_validate(cases.CASES["indistinguishable"]())
    before = copy.deepcopy(data)
    report(data)
    assert data == before
    for bad in ({}, {"candidates": 1}, {**cases.generated(), "score": 0.9}, None):
        answer = runtime.sequence_report(bad)
        assert not answer["ok"] and answer["report"] is None and [i["code"] for i in answer["issues"]] == ["invalid_document"]


def test_the_reports_for_the_web_tests_are_up_to_date():
    assert json.loads(cases.DATA.read_text(encoding="utf-8")) == json.loads(json.dumps(cases.reports())), "run python tests/sequence_cases.py"


@pytest.mark.parametrize("group, codes", [
    ("reasons", {code: {*params, *figures} for code, (params, figures) in REASONS.items()}),
    ("notes", {code: set(params) for code, params in NOTES.items()}),
])
def test_every_code_has_a_text_in_both_languages_with_its_names_and_numbers(group, codes):
    assert set(TEXTS[group]) == set(codes)
    for code, names in codes.items():
        for text in TEXTS[group][code]:
            assert set(re.findall(r"{{(\w+)}}", text)) == names, code
    quantities = {q for _, figures in REASONS.values() for q in figures}
    assert quantities <= set(TEXTS["quantities"])


def _screened(feed):
    mixture = [("benzene", "71-43-2"), ("toluene", "108-88-3"), ("p-xylene", "106-42-3")]
    doc = {"thermo": {"package": "PR"}, "components": [{"id": c, "name": c, "cas": cas} for c, cas in mixture]}
    request = {"feed": {"vapor_fraction": {"value": 0, "unit": "1"}, "pressure": {"value": 101325, "unit": "Pa"}, "molar_flow": {"value": 100, "unit": "mol/s"},
                        "mole_fractions": {c: x for (c, _), x in zip(mixture, feed)}},
               "targets": [{"component": c, "purity": 0.98, "recovery": 0.97} for c, _ in mixture]}
    return runtime.screen_sequences(runtime.distillation_sequences(doc, request)["comparison"])["comparison"]


@pytest.mark.parametrize("feed, codes, statuses", [
    ((0.9, 0.05, 0.05), {"best_of_screening", "clearly_worse"}, {"SEQ-1": "pending", "SEQ-2": "rejected"}),
    ((1 / 3, 1 / 3, 1 / 3), {"best_of_screening", "within_screening_error"}, {"SEQ-1": "pending", "SEQ-2": "pending"}),
])
def test_a_screened_comparison_is_reported_with_its_numbers(feed, codes, statuses):
    found = judged(_screened(feed))
    assert "fixture" not in {n["code"] for n in found["notes"]}
    assert {c["id"]: c["status"] for c in found["candidates"]} == statuses
    parts = [part for c in found["candidates"] for part in c["evidence"]]
    assert {r["code"] for part in parts for r in part["reasons"]} == codes
    known = json.loads((Path(__file__).resolve().parents[2] / "web" / "locales" / "en.json").read_text(encoding="utf-8"))["flowsheet"]["specs"]
    assert {f["quantity"] for part in parts for f in part["figures"]} <= {*TEXTS["quantities"], *known}


def test_the_assumptions_of_the_screening_have_texts():
    source = (Path(__file__).resolve().parents[1] / "opd_engine" / "synthesis" / "screening.py").read_text(encoding="utf-8")
    codes = {code for code in ("key_volatility", "constant_volatility", "sharp_split", "diagram_no_equilibrium") if f'"{code}"' in source}
    assert len(codes) == 4 and codes <= set(TEXTS["issues"])


def test_the_whole_chain_ends_in_a_reasoned_report():
    """Generated, screened, solved and costed: the same two sequences, judged with a small and with a large uncertainty (criteria of #380)."""
    from opd_engine.synthesis.evaluate import cost_and_search, evaluate

    solved = evaluate(Comparison.model_validate(_screened((1 / 3, 1 / 3, 1 / 3))))
    texts = json.loads((Path(__file__).resolve().parents[2] / "web" / "locales" / "en.json").read_text(encoding="utf-8"))
    tools = json.loads((Path(__file__).resolve().parents[2] / "web" / "locales" / "tools.json").read_text(encoding="utf-8"))
    names = {**TEXTS["quantities"], **texts["flowsheet"]["specs"], **tools["analysis"].get("costs", {}).get("names", {}), **texts["analysis"]["costs"]["names"]}
    utilities = texts["analysis"]["utilities"]["names"]
    for uncertainty, second, code in ((0.001, "rejected", "costlier"), (0.5, "accepted", "cannot_be_distinguished")):
        costed = cost_and_search(solved, operating_hours=8000, capital_charge=0.2, relative_uncertainty=uncertainty)
        found = judged(costed.to_dict())
        first, other = found["candidates"]
        assert found["origin"] == "calculated" and "fixture" not in {n["code"] for n in found["notes"]}
        assert first["status"] == "accepted" and first["reasons"][0]["code"] == "lowest_cost"
        assert (other["status"], [r["code"] for r in other["reasons"]]) == (second, [code])
        cost = {c.id: c.cost.annual_cost.value for c in costed.candidates}
        figures = {f["quantity"]: f["value"] for f in other["reasons"][0]["figures"]}
        assert figures["difference"] == pytest.approx(cost[other["id"]] - cost[first["id"]])
        assert figures["uncertainty"] == pytest.approx(uncertainty * (cost["SEQ-1"] ** 2 + cost["SEQ-2"] ** 2) ** 0.5)
        assert [p["part"] for p in other["evidence"]] == ["screening", "rigorous", "cost"]
        for candidate in found["candidates"]:
            for f in [*found["basis"], *(f for p in candidate["evidence"] for f in p["figures"])]:
                assert found["sources"][f["source"] - 1]["ref"]
                assert f["quantity"] in names or f["quantity"].rpartition("_")[0] in utilities, f["quantity"]
