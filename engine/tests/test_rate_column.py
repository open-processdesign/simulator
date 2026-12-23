"""Rate-based packed column (T159J2)."""

import copy
import json
import math
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("thermo")

from opd_engine.rate_column import film_matrix
from opd_engine.runtime import rate_column, simulate

EXAMPLE = json.loads((Path(__file__).parents[2] / "examples" / "benzene-toluene-rigorous-column.opd.json").read_text(encoding="utf-8"))
PACKING = {"unit": "T-1", "specific_area": 206.0, "voidage": 0.95, "c1": 0.05, "c2": 1.0, "c3": 3.0, "packing_size": 0.025, "critical_tension": 0.061}
CAS = {"benzene": "71-43-2", "toluene": "108-88-3", "p-xylene": "106-42-3", "methanol": "67-56-1", "water": "7732-18-5"}


def q(value, unit):
    return {"value": value, "unit": unit}


def column(z, package, stages, feed_stage, reflux, distillate, state, condenser="total"):
    """A solved column with one feed of 100 mol/s at 1 atm."""
    doc = {"format": "opd-flowsheet", "version": EXAMPLE["version"], "name": "column", "thermo": {"package": package},
           "components": [{"id": c, "name": c, "cas": CAS[c]} for c in z],
           "units": [{"id": "F", "type": "feed"}, {"id": "D", "type": "product"}, {"id": "B", "type": "product"},
                     {"id": "T-1", "type": "distillation_column", "options": {"condenser_type": condenser},
                      "specs": {"number_of_stages": q(stages, "1"), "feed_stage": q(feed_stage, "1"), "reflux_ratio": q(reflux, "1"),
                                "distillate_rate": q(distillate, "mol/s"), "pressure": q(101325, "Pa")}}],
           "streams": [{"id": "S1", "from": {"unit": "F", "port": "out"}, "to": {"unit": "T-1", "port": "in"},
                        "state": {"pressure": q(101325, "Pa"), "molar_flow": q(100, "mol/s"), "mole_fractions": z, **state}},
                       {"id": "S2", "from": {"unit": "T-1", "port": "distillate"}, "to": {"unit": "D", "port": "in"}},
                       {"id": "S3", "from": {"unit": "T-1", "port": "bottoms"}, "to": {"unit": "B", "port": "in"}}]}
    result = simulate(doc)
    assert result["converged"], result["issues"]
    return result["document"]


@pytest.fixture(scope="module")
def binary():
    return simulate(copy.deepcopy(EXAMPLE))["document"]


@pytest.fixture(scope="module")
def ternary():
    return column({"benzene": 0.4, "toluene": 0.35, "p-xylene": 0.25}, "PR", 20, 10, 3.0, 40, {"temperature": q(350, "K")}, "partial")


def solved(doc, **request):
    result = rate_column(doc, {**PACKING, **request})
    assert result["ok"], result["issues"]
    return result


def test_film_matrix_of_equal_pairs_is_diagonal():
    same = [[2.0] * 3 for _ in range(3)]
    assert film_matrix([0.2, 0.3, 0.5], same) == pytest.approx(2 * np.eye(2))
    assert film_matrix([0.2, 0.8], [[1, 3.0], [3.0, 1]]) == pytest.approx(np.array([[3.0]]))


def test_heights_from_the_ideal_stages_give_their_purity(binary):
    """Two independent ways: HETP for every ideal stage, and the film equations over the same height."""
    for product in solved(binary)["compositions"].values():
        assert product["rate_based"] == pytest.approx(product["ideal_stages"], abs=2e-3)


def test_the_answer_does_not_depend_on_the_segments(binary):
    top = [solved(binary, segments=n)["compositions"]["distillate"]["rate_based"][0] for n in (10, 20, 40)]
    assert abs(top[1] - top[2]) < 5e-5
    assert (top[0] - top[1]) / (top[1] - top[2]) == pytest.approx(4, rel=0.25)  # second order


def test_components_balance_at_every_height(ternary):
    result = solved(ternary, height_above=1.0, height_below=1.5)
    c = {k: np.array(v["values"]) for k, v in result["columns"].items()}
    D, feed = 40, {"benzene": 40, "toluene": 35, "p-xylene": 25}
    below = np.arange(len(c["depth"])) >= len(c["depth"]) // 2
    for k, cid in enumerate(result["species"]):
        out = D * result["compositions"]["distillate"]["rate_based"][k]
        net = c["vapor_flow"] * c[f"y_{cid}"] - c["liquid_flow"] * c[f"x_{cid}"] + below * feed[cid]
        assert net == pytest.approx(np.full(len(net), out), abs=2e-3)
        assert out + 60 * result["compositions"]["bottoms"]["rate_based"][k] == pytest.approx(feed[cid], abs=2e-3)


def test_duties_close_the_energy_balance(ternary):
    """Same feed and nearly the same products: the duties of the ideal-stage column, too."""
    values, ideal = solved(ternary)["values"], ternary["results"]["units"]["T-1"]
    for name in ("condenser_duty", "reboiler_duty"):
        assert values[name]["value"] == pytest.approx(ideal[name]["value"], rel=2e-3)


def test_more_packing_separates_better_up_to_a_limit(ternary):
    purity = [solved(ternary, height_above=h, height_below=h)["compositions"]["distillate"]["rate_based"][0] for h in (0.3, 1.0, 3.0, 8.0)]
    assert purity == sorted(purity) and purity[0] < 0.9 and purity[-1] > 0.9999


@pytest.mark.parametrize("state", [{"temperature": q(300, "K")}, {"vapor_fraction": q(0.5, "1")}, {"temperature": q(400, "K")}])
def test_subcooled_mixed_and_superheated_feed(state):
    doc = column({"benzene": 0.5, "toluene": 0.5}, "PR", 15, 8, 2.5, 50, state)
    product = solved(doc)["compositions"]["distillate"]
    assert product["rate_based"][0] == pytest.approx(product["ideal_stages"][0], abs=0.01)


def test_a_tall_column_with_strong_non_ideality():
    doc = column({"methanol": 0.4, "water": 0.6}, "NRTL", 14, 9, 1.5, 40, {"temperature": q(330, "K")})
    result = solved(doc, height_above=8, height_below=8)
    assert result["compositions"]["distillate"]["rate_based"][0] > 0.9999
    assert all(math.isfinite(v) for c in result["columns"].values() for v in c["values"])


def test_bad_requests_are_explained(binary):
    def code(doc, **request):
        return rate_column(doc, {**PACKING, **request})["issues"][0]["code"]

    assert code(binary, unit="X") == "hydraulics_column"
    assert code({**binary, "results": None}) == "hydraulics_need_results"
    assert code(binary, voidage=2) == "out_of_range"
    extractive = json.loads((Path(__file__).parents[2] / "examples" / "ethanol-extractive-distillation.opd.json").read_text(encoding="utf-8"))
    assert code(extractive) == "rate_column_simple"
