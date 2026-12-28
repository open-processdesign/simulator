"""Generator of distillation sequences and the shared data of the prototype (T1371; synthesis/sequences.py, contract.py)."""

import copy
import itertools
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

pytest.importorskip("thermo")

from jsonschema import Draft202012Validator

from opd_engine import runtime
from opd_engine.models import Flowsheet, load
from opd_engine.synthesis.contract import REASONS, Candidate, Comparison, Reason
from opd_engine.synthesis.sequences import generate, trees

SCHEMA = Draft202012Validator(json.loads((Path(__file__).resolve().parents[2] / "schema" / "flowsheet.schema.json").read_text(encoding="utf-8")))
MIXTURE = [("propane", "74-98-6"), ("isobutane", "75-28-5"), ("butane", "106-97-8"), ("isopentane", "78-78-4"), ("pentane", "109-66-0"), ("hexane", "110-54-3")]


def q(value, unit):
    return {"value": value, "unit": unit}


def case(n, purity=0.98, recovery=0.97):
    chosen = MIXTURE[-n:]
    doc = {"name": "Alkanes", "thermo": {"package": "PR"}, "components": [{"id": c, "name": c, "cas": cas} for c, cas in chosen]}
    request = {"feed": {"vapor_fraction": q(0, "1"), "pressure": q(5e5, "Pa"), "molar_flow": q(100, "mol/s"),
                        "mole_fractions": {c: 1 / n for c, _ in chosen}},
               "targets": [{"component": c, "purity": purity, "recovery": recovery} for c, _ in chosen]}
    return doc, request


def _brute_force(n):
    """The sequences counted another way: every order of the n − 1 cuts, where only the splits that it makes matter."""
    found = set()
    for order in itertools.permutations(range(1, n)):
        groups, splits = [tuple(range(n))], set()
        for cut in order:
            group = next(g for g in groups if g[0] < cut <= g[-1])
            parts = tuple(i for i in group if i < cut), tuple(i for i in group if i >= cut)
            groups.remove(group)
            groups.extend(parts)
            splits.add(parts)
        found.add(frozenset(splits))
    return found


@pytest.mark.parametrize("n, count", [(3, 2), (4, 5), (5, 14), (6, 42)])
def test_every_sequence_once(n, count):
    comparison = generate(*case(n))
    ids = comparison.problem.components
    made = [frozenset((tuple(ids.index(c) for c in s.distillate), tuple(ids.index(c) for c in s.bottoms)) for s in c.columns)
            for c in comparison.candidates]
    assert len(made) == count
    assert len(set(made)) == count and set(made) == _brute_force(n)
    assert len({c.structure for c in comparison.candidates}) == count
    assert {c.validation for c in comparison.candidates} == {"ternary" if n == 3 else "not_validated"}
    assert all(("not validated" in c.document["description"]) == (n > 3) for c in comparison.candidates)


def test_direct_sequence_comes_first():
    assert list(trees(0, 2)) == [(0, (1, 2)), ((0, 1), 2)]
    assert [c.structure for c in generate(*case(3)).candidates] == ["A/BC, B/C", "AB/C, A/B"]


@pytest.mark.parametrize("n", [3, 4, 6])
def test_candidates_are_ordinary_flowsheets(n):
    for candidate in generate(*case(n)).candidates:
        SCHEMA.validate(candidate.document)
        fs = load(candidate.document)
        assert load(json.dumps(fs.to_dict())).to_dict() == fs.to_dict()
        assert runtime.validate(candidate.document) == []
        places = [(p["x"], p["y"]) for p in candidate.document["layout"].values()]
        assert len(places) == len(set(places)) == 2 * n  # one feed, n − 1 columns, n products
        assert {u["id"] for u in candidate.document["units"]} == set(candidate.document["layout"])
        for column in candidate.columns:
            assert column.keys == (fs.unit(column.unit).options["light_key"], fs.unit(column.unit).options["heavy_key"])


@pytest.mark.parametrize("n, purity, recovery", [(3, 0.98, 0.97), (3, 0.95, 0.999), (3, 0.999, 0.9), (4, 0.98, 0.97)])
def test_candidates_solve_and_aim_at_the_targets(n, purity, recovery):
    comparison = generate(*case(n, purity, recovery))
    for candidate in comparison.candidates:
        result = runtime.simulate(candidate.document)
        assert result["converged"], result["issues"]
        streams = result["document"]["results"]["streams"]
        for component, stream in candidate.products.items():
            state = streams[stream]
            x = state["mole_fractions"][component]
            # The recoveries count the keys only; other components on the wrong side cost a little more.
            assert x >= purity - 2e-3
            assert x * state["molar_flow"]["value"] * n / 100 >= recovery - 2e-3


def test_setup_of_the_document_is_kept():
    doc, request = case(4)
    doc["thermo"]["binary_parameters"] = [
        {"i": "butane", "j": "hexane", "name": "kij", "value": 0.01, "source": "user"},
        {"i": "butane", "j": "pentane", "name": "kij", "value": 0.02, "source": "user"}]
    request["components"] = ["butane", "isopentane", "hexane"]
    request["feed"]["mole_fractions"] = {"butane": 0.2, "isopentane": 0.5, "hexane": 0.3, "pentane": 0}
    request["targets"] = [t for t in request["targets"] if t["component"] != "pentane"]
    before = copy.deepcopy((doc, request))
    comparison = generate(doc, request)
    assert (doc, request) == before
    for candidate in comparison.candidates:
        assert [c["id"] for c in candidate.document["components"]] == request["components"]
        assert [p["value"] for p in candidate.document["thermo"]["binary_parameters"]] == [0.01]


@pytest.mark.parametrize("change, code", [
    (lambda d, r: r.update(components=["pentane", "hexane"]), "sequence_components"),
    (lambda d, r: r.update(components="pentane"), "invalid_option"),
    (lambda d, r: r.update(components=["pentane", "hexane", "water"]), "unknown_component"),
    (lambda d, r: r.update(components=["pentane", "hexane", "hexane"]), "unknown_component"),
    (lambda d, r: r.pop("feed"), "sequence_feed"),
    (lambda d, r: r["feed"].pop("vapor_fraction"), "sequence_feed"),
    (lambda d, r: r["feed"].pop("pressure"), "missing_spec"),
    (lambda d, r: r["feed"].update(pressure=q(5, "bar")), "sequence_feed"),
    (lambda d, r: r["feed"].update(molar_flow=q(-1, "mol/s")), "out_of_range"),
    (lambda d, r: r["feed"]["mole_fractions"].update(hexane=0.9), "sequence_feed"),
    (lambda d, r: r["feed"].update(mole_fractions={"isopentane": 0.5, "pentane": 0.5, "hexane": 0}), "sequence_absent"),
    (lambda d, r: r.pop("targets"), "sequence_target"),
    (lambda d, r: r["targets"].pop(), "sequence_target"),
    (lambda d, r: r["targets"].append(r["targets"][0]), "sequence_target"),
    (lambda d, r: r["targets"][1].update(purity=1), "sequence_target"),
    (lambda d, r: r["targets"][1].update(recovery=None), "sequence_target"),
    (lambda d, r: r.update(pressure=0), "out_of_range"),
    (lambda d, r: r.update(reflux_ratio_factor=1), "out_of_range"),
    (lambda d, r: d.update(components=[{"id": 1}]), "invalid_document"),
])
def test_bad_input_is_an_issue(change, code):
    doc, request = case(3)
    change(doc, request)
    answer = json.loads(runtime.distillation_sequences_json(json.dumps(doc), json.dumps(request)))
    assert not answer["ok"] and answer["comparison"] is None
    assert [i["code"] for i in answer["issues"]] == [code]
    for lang in ("en", "tr"):
        assert code in json.loads((Path(__file__).resolve().parents[2] / "web" / "locales" / f"{lang}.json").read_text(encoding="utf-8"))["issues"]


# ------------------------------------------------------------------- the shared data


def _figure(quantity, value=1.0, unit="1"):
    return {"quantity": quantity, "value": value, "unit": unit, "source": {"kind": "calculation", "ref": "test"}}


def _reason(code):
    params, quantities = REASONS[code]
    return {"code": code, "params": {p: "x" for p in params}, "figures": [_figure(name) for name in quantities]}


def _comparison(n=3):
    answer = json.loads(runtime.distillation_sequences_json(*(json.dumps(part) for part in case(n))))
    assert answer["ok"]
    return answer["comparison"]


def test_comparison_survives_json():
    data = _comparison()
    assert Comparison.model_validate(data).to_dict() == data
    assert data["origin"] == "calculated" and {c["screening"]["status"] for c in data["candidates"]} == {"not_run"}


def _solved(candidate):
    return {"status": "solved", "reasons": [_reason("targets_met")], "document": candidate["document"], "products": [
        {"component": c, "stream": s, "purity": _figure("purity"), "recovery": _figure("recovery")} for c, s in candidate["products"].items()]}


def test_a_complete_candidate_is_accepted():
    candidate = _comparison()["candidates"][0]
    candidate.update(screening={"status": "kept", "reasons": [_reason("within_screening_error")]}, rigorous=_solved(candidate),
                     cost={"status": "costed", "annual_cost": _figure("annual_cost", 5e5, "USD"), "uncertainty": _figure("uncertainty", 1e5, "USD")},
                     verdict={"status": "accepted", "reasons": [_reason("cannot_be_distinguished")]})
    Candidate.model_validate(candidate)


@pytest.mark.parametrize("n, change", [
    (3, {"screening": {"status": "eliminated"}}),
    (3, {"screening": {"status": "eliminated", "reasons": [_reason("shortcut_failed")]}}),
    (3, {"screening": {"status": "kept"}}),
    (3, {"rigorous": {"status": "not_converged", "reasons": [_reason("purity_not_reached")]}}),
    (3, {"rigorous": {"status": "infeasible", "reasons": [_reason("not_converged")]}}),
    (3, {"rigorous": {"status": "solved", "reasons": [_reason("targets_met")]}}),
    (3, {"rigorous": {"status": "not_converged", "reasons": [_reason("not_converged")]},
         "verdict": {"status": "rejected", "reasons": [_reason("not_converged")]}}),
    (3, {"verdict": {"status": "undecided"}}),
    (3, {"cost": {"status": "costed", "annual_cost": _figure("annual_cost")}}),
    (3, {"cost": {"status": "costed", "annual_cost": _figure("annual_cost"), "uncertainty": _figure("uncertainty")}}),
])
def test_contradictions_are_refused(n, change):
    with pytest.raises(ValidationError):
        Candidate.model_validate({**_comparison(n)["candidates"][0], **change})


def test_reasons_need_their_names_and_numbers():
    for code in REASONS:
        Reason.model_validate(_reason(code))
    for bad in ({"code": "looks_good"}, {**_reason("clearly_worse"), "figures": []}, {**_reason("clearly_worse"), "params": {}},
                {**_reason("clearly_worse"), "params": {"best": "SEQ-1", "score": "high"}},
                {**_reason("azeotrope"), "params": {"components": 0.9}}):
        with pytest.raises(ValidationError):
            Reason.model_validate(bad)


def test_comparison_as_a_whole():
    data = _comparison()
    halted = {**data, "halted": [_reason("azeotrope")]}
    Comparison.model_validate(halted)
    halted["candidates"] = [{**data["candidates"][0], "screening": {"status": "eliminated", "reasons": [_reason("clearly_worse")]}}]
    with pytest.raises(ValidationError, match="halted"):
        Comparison.model_validate(halted)
    with pytest.raises(ValidationError, match="twice"):
        Comparison.model_validate({**data, "candidates": [data["candidates"][0]] * 2})
    first = data["candidates"][0]
    first.update(rigorous=_solved(first), cost={"status": "costed", "annual_cost": _figure("annual_cost", 5e5, "USD"), "uncertainty": _figure("uncertainty", 1e5, "USD")})
    with pytest.raises(ValidationError, match="basis"):
        Comparison.model_validate(data)
    assert isinstance(Flowsheet.model_validate(first["document"]), Flowsheet)


@pytest.mark.parametrize("size", [4, 5])
def test_rigorous_scope_is_independent_of_validation(size):
    data = _comparison(size)
    data["candidates"][0]["rigorous"] = {"status": "infeasible", "reasons": [_reason("purity_not_reached")]}
    if size == 5:
        with pytest.raises(ValidationError, match="at most four"):
            Comparison.model_validate(data)
    else:
        candidate = Comparison.model_validate(data).candidates[0]
        assert candidate.rigorous.status == "infeasible"
        assert candidate.validation == "not_validated"
