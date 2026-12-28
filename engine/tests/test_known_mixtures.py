"""Published azeotropes and second liquids against the elimination of methods (T1417).

`scripts/check_method_elimination.py` runs every method (minutes); here are the quick ones. What fails is listed below and in
docs/VALIDATION.md, not tuned away.
"""

import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("thermo")

sys.path.append(str(Path(__file__).resolve().parents[1] / "scripts"))

import check_method_elimination as script

from opd_engine import runtime

DATA = json.loads(script.DATA.read_text(encoding="utf-8"))
QUICK = ["IDEAL", "NRTL", "WILSON", "UNIQUAC", "UNIFAC_DORTMUND", "REGULAR", "GRAYSON"]
#: Pairs about which the app knows nothing at the boiling point: no parameters fitted to measurements.
OPEN = {("acetone", "hexane"), ("ethyl acetate", "cyclohexane"), ("2-propanol", "hexane"), ("acetic acid", "toluene"), ("acetic acid", "heptane")}
#: What the methods fitted to measurements say is not what is published.
CONTRADICTED = {("2-propanol", "toluene")}


def key(mixture):
    return tuple(mixture["components"])


def test_the_list():
    assert len(DATA["mixtures"]) >= 20 and len({key(m) for m in DATA["mixtures"]}) == len(DATA["mixtures"])
    assert {m["source"] for m in DATA["mixtures"]} == set(DATA["sources"])


@pytest.mark.parametrize("mixture", DATA["mixtures"], ids=lambda m: "-".join(m["components"]).replace(" ", "_"))
def test_published_mixture(mixture):
    result = script.check(mixture, DATA["cas"], QUICK)
    assert result["lost"] == {}  # no method that describes the publication is left out
    fact = result["fact"]
    if key(mixture) in OPEN:
        assert fact["why_open"] == "no_measurements"
        return
    assert fact["why_open"] is None
    if key(mixture) in CONTRADICTED:
        return
    kind = mixture["kind"]
    assert fact["split"] in ((True, None) if kind == "heterogeneous" else (False, None))
    if kind == "heterogeneous" and fact["split"] is None:
        assert fact["likely_split"]  # said, though not measured
    if kind == "homogeneous":
        assert fact["azeotrope"] is True
    if kind == "none":
        assert fact["split"] is False and fact["azeotrope"] is False
    elif "x" in fact:
        assert fact["x"][0] - .06 <= result["x"] <= fact["x"][1] + .06
        assert fact["temperature"][0] - 2 <= mixture["temperature_C"] + 273.15 <= fact["temperature"][1] + 2
    if kind != "none":
        assert "IDEAL" not in result["kept"]


@pytest.mark.parametrize("mixture", DATA["later"], ids=lambda m: "-".join(m["components"]).replace(" ", "_"))
def test_no_right_method_is_left_out_of_the_later_pairs(mixture):
    assert script.check(mixture, DATA["cas"], QUICK)["lost"] == {}


def test_a_second_liquid_that_only_fitted_parameters_give_leaves_nothing_out():
    """NRTL, UNIQUAC and modified UNIFAC all split tert-butanol and water, which mix completely."""
    pair = next(m for m in DATA["later"] if m["components"] == ["tert-butanol", "water"])
    doc = script.document(pair, DATA["cas"])
    result = runtime.eliminate_methods(doc, {"methods": QUICK, "behaviour": runtime.method_behaviour(doc, {"methods": QUICK})["methods"]})
    assert result["facts"][0]["split"] is None and result["facts"][0]["likely_split"] == ["NRTL", "UNIQUAC", "UNIFAC_DORTMUND"]
    wilson = next(m for m in result["methods"] if m["method"] == "WILSON")
    assert wilson["verdict"] == "remains" and "second_liquid_likely" in [c["code"] for c in wilson["cautions"]]
