"""Every rule speaks where it must and is silent where it must be (T1431)."""

import importlib.util
import re
from collections import Counter

import pytest

pytest.importorskip("thermo")

from test_evidence_ranges import ROOT

from opd_engine.advice.rules import RULES, VERSION
from opd_engine.runtime import advise, simulate

spec = importlib.util.spec_from_file_location("advice_check", ROOT / "engine" / "scripts" / "advice_check.py")
advice_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(advice_check)
CASES = list(advice_check.cases())


@pytest.mark.parametrize("rule", [r["id"] for r in RULES])
def test_a_rule_speaks_where_it_must_and_only_there(rule):
    count = Counter()
    for name, text, must, make in CASES:
        if name != rule:
            continue
        doc = make()
        if not (doc.get("results") or {}).get("converged"):
            solved = simulate(doc)
            assert solved["converged"], (text, solved["issues"])
            doc = solved["document"]
        assert any(a["rule"] == rule for a in advise(doc)["advice"]) is must, text
        count[must] += 1
    assert min(count[True], count[False]) >= 3


def test_the_published_table_belongs_to_these_rules():
    """After a change of a rule: python engine/scripts/advice_check.py. A rule that is wrong more often than right has to go or to be narrowed."""
    text = (ROOT / "docs" / "ADVICE_RULES.md").read_text(encoding="utf-8")
    assert f"for version {VERSION} of the rules" in text
    rows = re.findall(r"^\| `(\w+)` \| (\d+) of (\d+) \| (\d+) of (\d+) \| (\d+) \| (\d+) \| (\d+) \| (\d+) \|", text, re.M)
    assert [r[0] for r in rows] == [r["id"] for r in RULES]
    for rule, *numbers in rows:
        spoke, must, silent, quiet, total, improved, depends, wrong = map(int, numbers)
        assert (spoke, silent) == (must, quiet) and total == improved + depends + wrong and wrong <= improved + depends, rule
        assert (must, quiet) == tuple(sum(c[0] == rule and c[2] is side for c in CASES) for side in (True, False)), rule
