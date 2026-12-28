"""Fast D970 checks for source costing, matched rates and verdict boundaries."""
import runpy
from pathlib import Path

import pytest

from opd_engine.runtime import validate

REPLAY = runpy.run_path(str(Path(__file__).resolve().parents[2] / "validation/t1377/lin.py"))


@pytest.mark.parametrize("case", ["118", "811"])
def test_matched_rate_pair_and_source_cost(case):
    a, b, c = REPLAY["rates"](case)
    assert a + b + c == pytest.approx(300)
    for order, top_rates in (("direct", (a, b)), ("indirect", (a + b, a))):
        doc = REPLAY["document"](case, order)
        assert not [issue for issue in validate(doc) if issue["severity"] == "error"]
        units = [unit for unit in doc["units"] if unit["id"] in ("T-1", "T-2")]
        assert [unit["specs"]["top_rate"]["value"] * 3.6 for unit in units] == pytest.approx(top_rates)
        tac, refs = REPLAY["references"](case, order)
        for unit, ref in zip(units, refs, strict=True):
            assert unit["specs"]["number_of_stages"]["value"] == int(ref["N"])
            assert unit["specs"]["feed_stage"]["value"] == int(ref["FS"])
            capital, operating = REPLAY["price"](ref, *(float(ref[key]) for key in ("QC", "QR", "CT", "RT")))
            assert capital == pytest.approx(float(ref["capital"]), rel=1e-10)
            assert operating == pytest.approx(float(ref["operating"]), rel=1e-10)
        assert sum(ref["capital"] / 3 + ref["operating"] for ref in refs) == pytest.approx(tac)


def test_ranking_has_a_strict_margin_and_sign():
    matched = REPLAY["matched_gap"]
    assert matched(120., 110., 100.)
    assert matched(-120., -110., 100.)
    assert not matched(120., 100., 100.)
    assert not matched(100., 120., 100.)
    assert not matched(-120., 110., 100.)
