"""The register of rules (T1423, D907)."""

import copy
import hashlib
import json
import re

import pytest

pytest.importorskip("thermo")

from test_evidence_ranges import ROOT

from opd_engine.advice.check import CHECKS, ChangeError, changed
from opd_engine.advice.find import FINDERS, speaks
from opd_engine.advice.rules import RULES, VERSION
from opd_engine.runtime import advice_rules, advice_rules_json, advise, advise_json, simulate

#: Version and fingerprint of what decides. When a condition, a limit or a proposal changes: raise VERSION in rules.py and write both here.
KNOWN = (7, "055644")


EXAMPLE = json.loads((ROOT / "examples" / "benzene-toluene-column.opd.json").read_text(encoding="utf-8"))


def column(factor):
    doc = copy.deepcopy(EXAMPLE)
    next(u for u in doc["units"] if u["id"] == "T-1")["specs"]["reflux_ratio_factor"]["value"] = factor
    return simulate(doc)["document"]


@pytest.mark.parametrize("rule", RULES, ids=lambda r: r["id"])
def test_a_rule_is_complete(rule):
    assert rule["id"] in FINDERS and rule["group"] in ("heat", "columns", "pressure", "utilities", "recycles")
    assert rule["check"] in CHECKS, "a rule without a calculation that checks it is not allowed"
    assert rule["sources"] or rule["own"], "name the source, or say that the rule is our own"
    assert all(text and url.startswith("https://") for text, url in rule["sources"])
    assert rule["when"] and all(side in ("above", "below") and limit in rule["limits"] for _, side, limit in rule["when"])
    for key in ("reason", "drawback", "range", *(("own",) if rule["own"] else ())):
        assert set(rule[key]) == {"en", "tr"} and all(rule[key].values())


def test_register_and_finders_belong_together():
    ids = [r["id"] for r in RULES]
    assert len(set(ids)) == len(ids) and set(FINDERS) == set(ids)
    decides = [[r["id"], r["when"], r["limits"], r["check"]] for r in RULES]
    assert (VERSION, hashlib.sha256(json.dumps(decides).encode()).hexdigest()[:6]) == KNOWN
    shown = advice_rules()
    assert shown["version"] == VERSION and [r["id"] for r in shown["rules"]] == ids
    assert json.loads(advice_rules_json()) == json.loads(json.dumps(shown))
    assert all(re.fullmatch(r"[a-z_]+", i) for i in ids)


def test_a_condition_is_strict_on_both_sides():
    rule = {"when": [("a", "above", "x"), ("b", "below", "x")], "limits": {"x": (2.0, "1")}}
    assert speaks(rule, {"a": (2.1, "1"), "b": (1.9, "1")})
    assert not speaks(rule, {"a": (2.0, "1"), "b": (1.9, "1")}) and not speaks(rule, {"a": (2.1, "1"), "b": (2.0, "1")})


def test_the_same_flowsheet_gives_the_same_advice_and_stays_as_it_is():
    doc = column(2.0)
    before = json.dumps(doc)
    first, second = advise(doc), advise(copy.deepcopy(doc))
    assert first == second and first["advice"] and json.dumps(doc) == before
    assert json.loads(advise_json(json.dumps(doc))) == json.loads(json.dumps(first))
    unsolved = advise(EXAMPLE)
    assert not unsolved["ok"] and unsolved["issues"][0]["code"] == "advice_need_results"


def test_high_reflux_is_named_and_the_estimate_is_near_the_solved_copy():
    assert not [a for f in (1.3, 1.5) for a in advise(column(f))["advice"] if a["rule"] == "reflux_high"]
    doc = column(2.0)
    advice, = [a for a in advise(doc)["advice"] if a["rule"] == "reflux_high"]
    assert (advice["id"], advice["units"]) == ("reflux_high/T-1", ["T-1"])
    assert advice["values"]["reflux_factor"]["value"] == pytest.approx(2.0)
    solved = CHECKS["solve_copy"](doc, advice["change"])
    assert solved["converged"]
    duty = [d["results"]["units"]["T-1"]["reboiler_duty"]["value"] for d in (doc, solved["document"])]
    assert duty[1] < duty[0]
    # The estimate leaves out that the vapour of the feed differs from that of the bottom; a tenth is enough for a first number.
    assert advice["estimate"]["heating"]["value"] == pytest.approx(duty[1] - duty[0], rel=0.1)


def test_a_change_that_no_longer_fits_is_refused():
    doc = EXAMPLE
    with pytest.raises(ChangeError):
        changed(doc, [{"op": "spec", "unit": "T-9", "name": "pressure", "value": {"value": 1e5, "unit": "Pa"}}])
    with pytest.raises(ChangeError):
        changed(doc, [{"op": "delete", "unit": "T-1"}])


def test_every_rule_has_its_sentences_in_the_app():
    """The screen fills the sentences with the values of the finders and the limits of the register (T1430)."""
    texts = json.loads((ROOT / "web" / "locales" / "tools.json").read_text(encoding="utf-8"))["advice"]["rules"]
    given = set(re.findall(r'"(\w+)": \(', "".join(p.read_text(encoding="utf-8") for p in (ROOT / "engine" / "opd_engine" / "advice").glob("*.py"))))
    assert set(texts) == {r["id"] for r in RULES}
    for rule in RULES:
        for name, both in texts[rule["id"]].items():
            used = [set(re.findall(r"{{(\w+)}}", text)) for text in both]
            assert used[0] == used[1] and used[0] <= given | set(rule["limits"]) | {"first", "second", "about", "feed"}, (rule["id"], name)
