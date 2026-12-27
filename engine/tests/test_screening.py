"""Shortcut screening of the sequences (T1372; synthesis/screening.py).

The rigorous duties in data/screening_feeds.json come from scripts/build_screening_feeds.py.
"""

import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine import runtime
from opd_engine.models import load
from opd_engine.synthesis import screening
from opd_engine.synthesis.contract import Comparison
from opd_engine.synthesis.sequences import generate

FEEDS = json.loads((Path(__file__).parent / "data" / "screening_feeds.json").read_text(encoding="utf-8"))
CAS = {"methanol": "67-56-1", "ethanol": "64-17-5", "propanol": "71-23-8", "butanol": "71-36-3", "water": "7732-18-5",
       "acetone": "67-64-1", "chloroform": "67-66-3", "benzene": "71-43-2", "ethane": "74-84-0", "co2": "124-38-9",
       "methane": "74-82-8", "propane": "74-98-6", "pentane": "109-66-0", "hexane": "110-54-3", "heptane": "142-82-5", "decane": "124-18-5"}


def q(value, unit):
    return {"value": value, "unit": unit}


def comparison(package, pressure, *ids, fractions=None, share=0.95):
    n = len(ids)
    return generate(
        {"name": "Mixture", "thermo": {"package": package}, "components": [{"id": c, "name": c, "cas": CAS[c]} for c in ids]},
        {"feed": {"vapor_fraction": q(0, "1"), "pressure": q(pressure, "Pa"), "molar_flow": q(100, "mol/s"),
                  "mole_fractions": dict(zip(ids, fractions or [1 / n] * n))},
         "targets": [{"component": c, "purity": share, "recovery": share} for c in ids]})


def test_the_best_rigorous_sequence_is_never_eliminated():
    assert len(FEEDS) >= 20
    eliminated = 0
    for row in FEEDS:
        result = screening.screen(generate(row["document"], row["request"]))
        assert not result.halted
        duties = row["reboiler_duty"]
        assert set(duties) == {c.structure for c in result.candidates}
        assert all(isinstance(v, float) for v in duties.values()), "every sequence of the reference was solved"
        best = min(duties, key=duties.get)
        status = {c.structure: c.screening.status for c in result.candidates}
        assert status[best] == "kept", (row["document"]["name"], row["request"]["feed"], duties)
        eliminated += sum(s == "eliminated" for s in status.values())
    assert eliminated >= 5  # it does leave something out


def test_the_error_covers_the_difference_to_the_rigorous_duties():
    """Between two sequences of one feed, the shortcut and the rigorous ratio of the duties differ by less than half the limit."""
    worst = 0.0
    for row in FEEDS:
        result = screening.screen(generate(row["document"], row["request"]))
        sure = {c.structure: c.screening.figures[0].value for c in result.candidates
                if not {"shortcut_failed", "assumption_not_met"} & {r.code for r in c.screening.reasons}}
        for a in sure:
            for b in sure:
                worst = max(worst, (sure[a] / sure[b]) / (row["reboiler_duty"][a] / row["reboiler_duty"][b]) - 1)
    assert worst < screening.SCREENING_ERROR / 2


def test_an_elimination_keeps_its_reason_and_numbers():
    row = next(r for r in FEEDS if list(r["request"]["feed"]["mole_fractions"].values())[0] == 0.8)
    result = screening.screen(generate(row["document"], row["request"]))
    out = next(c for c in result.candidates if c.screening.status == "eliminated").screening
    best = next(c for c in result.candidates if c.screening.reasons[0].code == "best_of_screening")
    (reason,) = out.reasons
    numbers = {f.quantity: f.value for f in reason.figures}
    assert reason.code == "clearly_worse" and reason.params == {"best": best.id}
    assert numbers["best_measure"] == best.screening.figures[0].value
    assert numbers["screening_measure"] > (1 + numbers["screening_error"]) * numbers["best_measure"]
    solved = runtime.simulate(next(c for c in result.candidates if c.screening is out).document)["document"]["results"]["units"]
    assert numbers["screening_measure"] == pytest.approx(sum(u["reboiler_duty"]["value"] for u in solved.values() if "reboiler_duty" in u))


@pytest.mark.parametrize("package, pressure, ids, code, pair", [
    ("NRTL", 101325, ("methanol", "ethanol", "water"), "azeotrope", ["ethanol", "water"]),
    ("UNIFAC", 101325, ("acetone", "chloroform", "benzene"), "azeotrope", ["acetone", "chloroform"]),
    ("PR", 2e6, ("ethane", "co2", "propane"), "azeotrope", ["ethane", "co2"]),
    ("NRTL", 101325, ("ethanol", "water", "butanol"), "second_liquid", ["water", "butanol"]),
])
def test_azeotrope_and_second_liquid_stop_it(package, pressure, ids, code, pair):
    result = screening.screen(comparison(package, pressure, *ids))
    reason = next(r for r in result.halted if r.code == code)
    assert reason.params["components"] == pair
    assert {c.screening.status for c in result.candidates} == {"not_run"}
    assert Comparison.model_validate(result.to_dict()) == result


def test_place_of_an_azeotrope():
    """Ethanol and water at 1 atm, the same place as in the T-x-y diagram of test_diagrams.py."""
    result = screening.screen(comparison("UNIFAC", 101325, "methanol", "ethanol", "water"))
    numbers = {f.quantity: f.value for f in result.halted[0].figures}
    assert numbers["temperature"] == pytest.approx(351.3, abs=0.3)
    assert numbers["x_ethanol"] == pytest.approx(0.895, abs=0.02)


def test_azeotrope_of_three_components_is_looked_for(monkeypatch):
    from opd_engine import ternary

    monkeypatch.setattr(ternary, "_ternary_azeotropes", lambda boil: [[0.2, 0.3, 0.5]])
    result = screening.screen(comparison("NRTL", 101325, "methanol", "propanol", "butanol"))
    assert [r.params["components"] for r in result.halted] == [["methanol", "propanol", "butanol"]]


def test_order_against_the_volatility_is_an_error():
    answer = json.loads(runtime.screen_sequences_json(json.dumps(comparison("PR", 101325, "hexane", "pentane", "heptane").to_dict())))
    assert not answer["ok"] and [i["code"] for i in answer["issues"]] == ["sequence_order"]
    assert answer["issues"][0]["params"] == {"light": "hexane", "heavy": "pentane"}


def _codes(result):
    assert {c.screening.status for c in result.candidates} == {"kept"}
    return [[r.code for r in c.screening.reasons] for c in result.candidates]


def test_kept_when_the_mixture_cannot_be_checked():
    result = screening.screen(comparison("PR", 6e6, "methane", "propane", "heptane"))
    assert _codes(result) == [["screening_not_possible"]] * 2


def test_kept_when_a_shortcut_fails_or_its_assumptions_do_not_hold():
    result = screening.screen(comparison("PR", 2e5, "propane", "hexane", "decane"))
    codes = _codes(result)
    assert codes[0] == ["assumption_not_met"] and codes[1] == ["shortcut_failed"]
    assert result.candidates[0].screening.reasons[0].params["assumption"] == "constant_volatility"


def test_an_estimate_in_doubt_eliminates_nothing(monkeypatch):
    """The better of two sequences rests on a column outside the assumptions, so the other one stays."""
    row = next(r for r in FEEDS if list(r["request"]["feed"]["mole_fractions"].values())[0] == 0.8)
    made = generate(row["document"], row["request"])
    best = next(c.id for c in screening.screen(made).candidates if c.screening.reasons[0].code == "best_of_screening")
    estimate = screening._estimate

    def doubtful(candidate, *rest):
        figures, doubt = estimate(candidate, *rest)
        if candidate.id == best:
            doubt = screening.Reason(code="assumption_not_met", params={"unit": "T-1", "assumption": "constant_volatility"})
        return figures, doubt

    monkeypatch.setattr(screening, "_estimate", doubtful)
    assert sorted(_codes(screening.screen(made))) == [["assumption_not_met"], ["best_of_screening"]]


def test_the_app_gets_the_same_through_json():
    made = comparison("PR", 2e5, "pentane", "hexane", "heptane")
    answer = json.loads(runtime.screen_sequences_json(json.dumps(made.to_dict())))
    assert answer["ok"] and answer["issues"] == []
    assert Comparison.model_validate(answer["comparison"]) == screening.screen(made)
    assert load(answer["comparison"]["candidates"][0]["document"])
    assert json.loads(runtime.screen_sequences_json("{}"))["issues"][0]["code"] == "invalid_document"
