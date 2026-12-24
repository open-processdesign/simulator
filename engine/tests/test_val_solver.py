"""The recycle methods, one by one, the simultaneous solver, sensitivity studies and the command line (T957 to T961, T969, T975).

Every method solves the same cases. The expected values are written down by hand or come from balances that
numpy solves without the engine (`scripts/large_flowsheets.py`); none is a result that the engine gave before.
"""

from __future__ import annotations

import copy
import json
import math
import sys
from pathlib import Path

import pytest

pytest.importorskip("thermo")

sys.path.append(str(Path(__file__).resolve().parents[1] / "scripts"))

from large_flowsheets import error, exact, plant  # noqa: E402
from opd_engine.adapters.recycle import METHODS, Accelerator, newton_step  # noqa: E402
from opd_engine.adapters.reference import ReferenceAdapter  # noqa: E402
from opd_engine.simultaneous import simultaneous  # noqa: E402
from test_recycle import flash_loop, flow, mixer_splitter_loop, q, run, s  # noqa: E402

EACH = pytest.mark.parametrize("method", METHODS)


def passes(result):
    return next(i.params["passes"] for i in result.issues if i.code == "recycle_converged")


# ---------------------------------------------------------------- every method (T957 to T960)

@EACH
def test_recycle_of_a_mixer_and_a_splitter(method):
    """F = 100 mol/s and the share r returns: R = r F / (1 - r) and S2 = F / (1 - r)."""
    for r in (0.25, 0.6):
        res, _ = run(mixer_splitter_loop(r), recycle_method=method)
        assert flow(res, "S3") == pytest.approx(100 * r / (1 - r), rel=1e-6)
        assert flow(res, "S2", "benzene") == pytest.approx(50 / (1 - r), rel=1e-6)
        assert res["streams"]["S2"]["temperature"]["value"] == pytest.approx(300.0, abs=1e-4)


@EACH
def test_twice_the_feed_and_another_composition(method):
    """Recycles are proportional to the feed; the composition of a loop without separation is that of the feed."""
    doc = copy.deepcopy(mixer_splitter_loop(0.5))  # the feed is shared by all tests
    doc["streams"][0]["state"]["molar_flow"]["value"] = 200.0
    doc["streams"][0]["state"]["mole_fractions"] = {"benzene": 0.1, "toluene": 0.9}
    res, _ = run(doc, recycle_method=method)
    assert flow(res, "S3") == pytest.approx(200.0, rel=1e-6)
    assert flow(res, "S3", "benzene") == pytest.approx(20.0, rel=1e-6)


@EACH
def test_almost_everything_returns(method):
    """r = 0.95: the recycle is 19 times the feed. Substitution leaves the share r^k of it after k passes."""
    res, result = run(mixer_splitter_loop(0.95), recycle_method=method, max_iterations=500)
    assert flow(res, "S3") == pytest.approx(1900.0, rel=3e-6)
    if method == "direct":  # the change of a pass, half of (1 - r) r^k for each component, reaches the tolerance 1e-8
        assert passes(result) == pytest.approx(math.log(1e-8 / 0.025) / math.log(0.95), abs=3)
    else:
        assert passes(result) < 60


@EACH
def test_no_way_out_is_an_error(method):
    """r = 1: what enters never leaves, so no steady state exists."""
    result = ReferenceAdapter(recycle_method=method, max_iterations=60).simulate(mixer_splitter_loop(1.0))
    assert not result.converged and "results" not in result.document
    found = [i for i in result.issues if i.severity.value == "error"]
    assert [i.code for i in found] == ["recycle_not_converged"] and found[0].target.id == "S3"


@EACH
def test_balances_of_a_loop_with_a_flash(method):
    doc = flash_loop()
    for u in doc["units"]:
        if u["id"] in "HF":
            u["specs"]["temperature"]["value"] = 368.0  # between the bubble and the dew point
    res, _ = run(doc, recycle_method=method)
    assert flow(res, "S4") > 10 and flow(res, "S7") > 10
    for c in ("benzene", "toluene"):
        assert flow(res, "S4", c) + flow(res, "S7", c) == pytest.approx(50.0, rel=1e-6)
        assert flow(res, "S6", c) == pytest.approx(0.4 * flow(res, "S5", c), rel=1e-9)
    H = lambda sid: res["streams"][sid]["enthalpy_flow"]["value"]
    duty = res["units"]["H"]["duty"]["value"] + res["units"]["F"]["duty"]["value"]
    assert H("S4") + H("S7") - H("S1") == pytest.approx(duty, rel=1e-6)


@EACH
def test_speed_on_a_linear_map(method):
    """x = A x + b with A = [[0.8, 0.15], [0.1, 0.7]]: eigenvalues 0.75 ± sqrt(0.0175) = 0.8823 and 0.6177.
    Substitution loses the share 0.8823 per pass in the end, Newton needs one step, the others stay between."""
    A, b = [[0.8, 0.15], [0.1, 0.7]], [1.0, 2.0]
    det = 0.2 * 0.3 - 0.15 * 0.1
    answer = [(0.3 * b[0] + 0.15 * b[1]) / det, (0.1 * b[0] + 0.2 * b[1]) / det]
    g = lambda x: [sum(a * v for a, v in zip(row, x)) + c for row, c in zip(A, b)]
    x, errors, acc = [0.0, 0.0], [], Accelerator("direct" if method == "newton" else method)
    for _ in range(40):
        x = newton_step(x, g(x), g) if method == "newton" else acc.next(x, g(x))
        errors.append(max(abs(a - c) for a, c in zip(x, answer)))
    if method == "newton":
        assert errors[1] < 1e-8 * max(answer)  # the first from differences, the second repairs their round-off
    elif method == "direct":
        assert errors[-1] / errors[-2] == pytest.approx(0.75 + math.sqrt(0.0175), abs=1e-4)
    else:
        assert errors[-1] < 1e-3 * max(answer) * 0.8823**40


@EACH
def test_plant_against_its_linear_balances(method):
    result = ReferenceAdapter(recycle_method=method).simulate(plant(2))
    assert result.converged and error(result.document, exact(2)) < 1e-6


@EACH
def test_two_loops_one_inside_the_other(method):
    """The inner splitter returns 0.5 to the inner mixer, the outer one 0.4 of the rest to the outer mixer:
    outlet of the inner loop P1 = 100 / (1 - 0.4), so R2 = 0.4 P1 and R1 = P1."""
    doc = {**mixer_splitter_loop(0.5)}
    feed = doc["streams"][0]["state"]
    doc["units"] = [{"id": "FEED", "type": "feed"}, {"id": "M2", "type": "mixer"}, {"id": "M1", "type": "mixer"},
                    {"id": "SP1", "type": "splitter", "specs": {"split_back": q(0.5, "1")}},
                    {"id": "SP2", "type": "splitter", "specs": {"split_back": q(0.4, "1")}}, {"id": "P", "type": "product"}]
    doc["streams"] = [s("S1", "FEED", "out", "M2", "in1", feed), s("S2", "M2", "out", "M1", "in1"), s("S3", "M1", "out", "SP1", "in"),
                      s("R1", "SP1", "back", "M1", "in2"), s("S4", "SP1", "out", "SP2", "in"),
                      s("R2", "SP2", "back", "M2", "in2"), s("S5", "SP2", "out", "P", "in")]
    res, _ = run(doc, recycle_method=method)
    outlet = 100 / 0.6
    assert flow(res, "R2") == pytest.approx(0.4 * outlet, rel=1e-6)
    assert flow(res, "R1") == pytest.approx(outlet, rel=1e-6)
    assert flow(res, "S5") == pytest.approx(100.0, rel=1e-6)


# ---------------------------------------------------------------- recycles and targets together (T961)

def with_target(target: float, lower: float = 0.05, upper: float = 0.95, start: float = 0.3) -> dict:
    """The mixer and splitter, with the share that returns adjusted until the recycle S3 has the wanted flow."""
    doc = mixer_splitter_loop(start)
    doc["study"] = {"adjust": [{"variable": {"kind": "unit", "id": "SP", "field": "split_back"},
                                "observe": {"kind": "stream", "id": "S3", "field": "molar_flow"},
                                "target": q(target, "mol/s"), "lower": lower, "upper": upper}]}
    return doc


@pytest.mark.parametrize("target", [50.0, 300.0, 900.0])
def test_share_for_a_wanted_recycle(target):
    """R = r F / (1 - r), so r = R / (R + F)."""
    r = simultaneous(with_target(target))
    assert r["ok"], r["issues"]
    [found] = r["simultaneous"]["adjusted"]
    assert found["value"]["value"] == pytest.approx(target / (target + 100), rel=1e-7)
    assert found["observed"]["value"] == pytest.approx(target, rel=1e-7)


@pytest.mark.parametrize("start", [0.06, 0.5, 0.94])
def test_the_start_does_not_change_the_answer(start):
    r = simultaneous(with_target(300.0, start=start))
    assert r["ok"] and r["simultaneous"]["adjusted"][0]["value"]["value"] == pytest.approx(0.75, rel=1e-7)


def test_a_share_beyond_its_bound_is_named():
    """1900 mol/s needs r = 0.95; with 0.9 as the limit the input stands at its bound."""
    r = simultaneous(with_target(1900.0, upper=0.9))
    [issue] = [i for i in r["issues"] if i.severity.value == "error"]
    assert not r["ok"] and issue.code == "simultaneous_bound" and issue.params["items"] == ["SP.split_back"]


def test_target_inside_a_plant_against_its_linear_balances():
    """The gas share of the last section that brings a wanted flow, found again from the exact balances."""
    doc = plant(2, inner=0.7)
    wanted = sum(exact(2, inner=0.7)["mixed0"].values())
    for k in (0, 1):
        next(u for u in doc["units"] if u["id"] == f"G-{k}")["specs"]["split_out1"]["value"] = 0.7
    changed = copy.deepcopy(doc)
    next(u for u in changed["units"] if u["id"] == "G-0")["specs"]["split_out1"]["value"] = 0.4
    changed["study"] = {"adjust": [{"variable": {"kind": "unit", "id": "G-0", "field": "split_out1"},
                                    "observe": {"kind": "stream", "id": "mixed0", "field": "molar_flow"},
                                    "target": q(wanted, "mol/s"), "lower": 0.1, "upper": 0.8}]}
    r = simultaneous(changed)
    assert r["ok"], r["issues"]
    assert r["simultaneous"]["adjusted"][0]["value"]["value"] == pytest.approx(0.7, rel=1e-7)
    assert error(r["document"], exact(2, inner=0.7)) < 1e-8


# ---------------------------------------------------------------- sensitivity (T969), command line (T975)

def sweep(doc, unit, field, values, *observe):
    doc = copy.deepcopy(doc)
    doc["study"] = {"sensitivity": {"variable": {"kind": "unit", "id": unit, "field": field}, "values": values,
                                    "observe": [dict(zip(("kind", "id", "field"), o)) for o in observe]}}
    result = ReferenceAdapter().simulate(doc)
    assert result.converged, result.issues
    return result.document["results"]["study"]["sensitivity"]["rows"]


def test_response_of_a_recycle_to_its_share():
    """R = r F / (1 - r) for each row, whatever the row before it was; the values are given up and down."""
    shares = [0.1, 0.8, 0.5, 0.0, 0.9, 0.5]
    rows = sweep(mixer_splitter_loop(0.3), "SP", "split_back", shares, ("stream", "S3", "molar_flow"), ("stream", "S4", "molar_flow"))
    assert [row["input"]["value"] for row in rows] == shares
    assert [row["outputs"][0]["value"] for row in rows] == pytest.approx([100 * r / (1 - r) for r in shares], rel=1e-6, abs=1e-6)
    assert [row["outputs"][1]["value"] for row in rows] == pytest.approx([100.0] * 6, rel=1e-6)  # what enters leaves


def test_response_of_a_plant_to_one_of_its_recycles():
    """The balances that numpy solves have one share for all sections, so the plant has a single section."""
    shares = [0.2, 0.5, 0.8]
    rows = sweep(plant(1), "G-0", "split_out1", shares, ("stream", "mixed0", "molar_flow"), ("stream", "gas0", "molar_flow"))
    for r, row in zip(shares, rows):
        known = exact(1, inner=r)
        assert row["outputs"][0]["value"] == pytest.approx(sum(known["mixed0"].values()), rel=1e-6)
        assert row["outputs"][1]["value"] == pytest.approx(sum(known["gas0"].values()), rel=1e-6)


def test_a_share_without_a_solution_leaves_the_other_rows():
    rows = sweep(mixer_splitter_loop(0.3), "SP", "split_back", [0.5, 1.0, 0.75], ("stream", "S3", "molar_flow"))
    assert "error" in rows[1] and [rows[k]["outputs"][0]["value"] for k in (0, 2)] == pytest.approx([100.0, 300.0], rel=1e-6)


def test_command_line_and_python_give_the_same_numbers(tmp_path):
    from opd_engine import runtime
    from opd_engine.__main__ import main

    source, solved = tmp_path / "plant.opd.json", tmp_path / "solved.opd.json"
    source.write_text(json.dumps(plant(2)), encoding="utf-8")
    assert main(["solve", str(source), "-q", "-o", str(solved)]) == 0
    first = json.loads(solved.read_text(encoding="utf-8"))
    assert first["results"]["streams"] == runtime.simulate(plant(2))["document"]["results"]["streams"]
    assert error(first, exact(2)) < 1e-6
