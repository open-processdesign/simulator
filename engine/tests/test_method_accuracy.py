"""Errors of the property methods against published measurements (T1422)."""

import copy
import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine import runtime
from opd_engine.methods.accuracy import independence

ROOT = Path(__file__).resolve().parents[2]
CASES = {c["id"]: c for c in (json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "validation").glob("*.case.json")))}


def q(value, unit):
    return {"value": value, "unit": unit}


def flash(first, second, T, x=.5, P=101325.0, package="NRTL"):
    doc = {
        "format": "opd-flowsheet", "version": "0.1", "name": "t", "thermo": {"package": package},
        "components": [{"id": i, "name": n, "cas": c} for i, n, c in (first, second)],
        "units": [{"id": "FEED", "type": "feed"}, {"id": "F-1", "type": "flash", "specs": {"temperature": q(T, "K"), "pressure": q(P, "Pa")}},
                  {"id": "TOP", "type": "product"}, {"id": "END", "type": "product"}],
        "streams": [{"id": "S1", "from": {"unit": "FEED", "port": "out"}, "to": {"unit": "F-1", "port": "in"},
                     "state": {"temperature": q(300.0, "K"), "pressure": q(P, "Pa"), "molar_flow": q(1.0, "mol/s"), "mole_fractions": {first[0]: x, second[0]: 1 - x}}},
                    {"id": "S2", "from": {"unit": "F-1", "port": "vapor"}, "to": {"unit": "TOP", "port": "in"}},
                    {"id": "S3", "from": {"unit": "F-1", "port": "liquid"}, "to": {"unit": "END", "port": "in"}}],
    }
    result = runtime.simulate(doc)
    assert result["converged"], result["issues"]
    return result["document"]


ETHANOL, WATER, ACETONE, METHANOL = ("e", "ethanol", "64-17-5"), ("w", "water", "7732-18-5"), ("a", "acetone", "67-64-1"), ("m", "methanol", "67-56-1")


def judge(solved, *methods, cases=None, **thermo):
    answers = [{"method": m, "thermo": {"package": m, **thermo}} for m in methods]
    result = runtime.method_accuracy(solved, {"answers": answers, "cases": list(cases or CASES.values())})
    assert result["ok"], result["issues"]
    return {row["case"]: row for row in result["cases"]}


@pytest.fixture(scope="module")
def acetone():
    return flash(ACETONE, METHANOL, 329.2)


def test_the_errors_are_those_of_the_validation_center(acetone):
    row = judge(acetone, "NRTL", "IDEAL")["acetone-methanol-1atm"]
    assert row["units"] == ["F-1"] and row["differences"] == []
    summary = {s["quantity"]: s for s in runtime.benchmark(None, {**CASES["acetone-methanol-1atm"], "models": ["NRTL"]})["summary"]}
    nrtl, ideal = (m["quantities"] for m in row["methods"])
    for name in ("temperature", "y"):
        assert nrtl[name]["mean"] == pytest.approx(summary[name]["mean"]) and nrtl[name]["largest"] == pytest.approx(summary[name]["largest"])
        assert nrtl[name]["points"] == summary[name]["points"] and nrtl[name]["failed"] == 0
        assert ideal[name]["mean"] > 2 * nrtl[name]["mean"]


def test_what_lies_outside_the_measurements_is_said():
    solved = flash(ACETONE, METHANOL, 380.0, P=5e5)
    row = judge(solved, "NRTL")["acetone-methanol-1atm"]
    assert {"temperature", "pressure"} <= {d["what"] for d in row["differences"]}


def test_a_mixture_without_a_case_has_none():
    assert judge(flash(("b", "1-butanol", "71-36-3"), WATER, 370.0, x=.2), "NRTL") == {}


def test_only_independent_measurements_make_an_order(acetone):
    rows = judge(acetone, "NRTL", "WILSON", "UNIFAC", "IDEAL", "PR")
    for row in rows.values():
        status = {m["method"]: m["independence"] for m in row["methods"]}
        for name, order in row["order"].items():
            assert len(order) > 1 and all(status[m] == "yes" for m in order)
            means = [next(r for r in row["methods"] if r["method"] == m)["quantities"][name]["mean"] for m in order]
            assert means == sorted(means)
        assert status["IDEAL"] == "yes" and status["UNIFAC"] == "unknown"


def test_independence_goes_by_the_named_articles():
    binary = copy.deepcopy(CASES["ethanol-water-1atm"])
    assert independence(binary, "IDEAL") == "yes"  # no parameters at all
    assert independence(binary, "UNIFAC_DORTMUND") == "unknown"  # the table of groups does not list its measurements
    # The archive fit of this pair names the article of the case: no independent check. With another article it would be one.
    fitted = copy.deepcopy(CASES["cyclohexane-nonane-1atm"])
    assert independence(fitted, "NRTL") == "no"
    fitted["source"] = {**fitted["source"], "url": "https://doi.org/10.1234/another", "data": ""}
    assert independence(fitted, "NRTL") == "yes"
    assert independence(CASES["ethanol-glycol-water-1atm"], "NRTL") == "same_article"  # other points of the same authors
    assert independence(CASES["methanol-ethanol-water-1atm"], "NRTL") == "yes"  # three components, parameters of pairs


def test_parameters_of_the_user_are_not_judged_by_points_without_them(acetone):
    pair = [{"i": "a", "j": "m", "name": "nrtl_b", "value": 90.0, "source": "user"}]
    row = judge(acetone, "NRTL", binary_parameters=pair)["acetone-methanol-1atm"]
    assert row["methods"][0]["status"] == "own_parameters" and row["methods"][0]["quantities"] == {}


def test_a_method_that_cannot_take_the_components(acetone):
    row = judge(acetone, "GERG2008", "NRTL")["acetone-methanol-1atm"]
    assert [m["status"] for m in row["methods"]] == ["not_usable", "compared"]


def test_bad_input_is_refused(acetone):
    answers = [{"method": "NRTL", "thermo": {"package": "NRTL"}}]
    for solved, request in ((acetone, {}), (acetone, {"answers": answers}), (acetone, {"answers": [{"method": "x"}], "cases": []}),
                            ({**acetone, "results": None}, {"answers": answers, "cases": []})):
        assert not runtime.method_accuracy(solved, request)["ok"]
    assert json.loads(runtime.method_accuracy_json(json.dumps(acetone), json.dumps({"answers": answers, "cases": list(CASES.values())})))["ok"]
