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

DATA = json.loads(script.DATA.read_text(encoding="utf-8"))
QUICK = ["IDEAL", "NRTL", "WILSON", "UNIQUAC", "UNIFAC_DORTMUND", "REGULAR"]
#: Methods that describe the publication and are left out all the same.
LOST = {("tetrahydrofuran", "water"): ["WILSON"]}
#: Pairs about which the app knows nothing at the boiling point: no parameters fitted to measurements.
OPEN = {("acetone", "hexane"), ("ethyl acetate", "cyclohexane"), ("2-propanol", "hexane"), ("acetic acid", "toluene"), ("acetic acid", "heptane")}
#: What the methods fitted to measurements say is not what is published.
CONTRADICTED = {("tetrahydrofuran", "water"), ("2-propanol", "toluene")}


def key(mixture):
    return tuple(mixture["components"])


def test_the_list():
    assert len(DATA["mixtures"]) >= 20 and len({key(m) for m in DATA["mixtures"]}) == len(DATA["mixtures"])
    assert {m["source"] for m in DATA["mixtures"]} == set(DATA["sources"])


@pytest.mark.parametrize("mixture", DATA["mixtures"], ids=lambda m: "-".join(m["components"]).replace(" ", "_"))
def test_published_mixture(mixture):
    result = script.check(mixture, DATA["cas"], QUICK)
    assert list(result["lost"]) == LOST.get(key(mixture), [])
    fact = result["fact"]
    if key(mixture) in OPEN:
        assert fact["why_open"] == "no_measurements"
        return
    assert fact["why_open"] is None
    if key(mixture) in CONTRADICTED:
        return
    kind = mixture["kind"]
    assert fact["split"] in ((True,) if kind == "heterogeneous" else (False, None))
    if kind == "homogeneous":
        assert fact["azeotrope"] is True
    if kind == "none":
        assert fact["split"] is False and fact["azeotrope"] is False
    elif "x" in fact:
        assert fact["x"][0] - .06 <= result["x"] <= fact["x"][1] + .06
        assert fact["temperature"][0] - 2 <= mixture["temperature_C"] + 273.15 <= fact["temperature"][1] + 2
    if kind != "none":
        assert "IDEAL" not in result["kept"]
