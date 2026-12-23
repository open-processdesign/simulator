"""E-factor, process mass intensity and atom economy (T259)."""

import json
import math
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine import green
from opd_engine.runtime import green_metrics, green_metrics_json, simulate

EXAMPLE = Path(__file__).parents[2] / "examples" / "water-gas-shift-equilibrium.opd.json"
M = {"co": 0.0280101, "h2o": 0.01801528, "co2": 0.0440095, "h2": 0.00201588}


@pytest.fixture(scope="module")
def solved():
    result = simulate(json.loads(EXAMPLE.read_text()))
    assert result["document"]["results"]["converged"]
    return result["document"]


def mass(doc, stream, only=None):
    state = doc["results"]["streams"][stream]
    flow = state["molar_flow"]["value"]
    return math.fsum(flow * x * M[c] for c, x in state["mole_fractions"].items() if only is None or c in only)


def streams_of(doc, unit, end="to"):
    return [s["id"] for s in doc["streams"] if s[end]["unit"] == unit]


def test_atom_economy_by_hand():
    """CO + H2O -> CO2 + H2: hydrogen is 2.016 of 46.03 g, CO2 44.01 of 46.03 g."""
    economy = green.atom_economy({"co": -1, "h2o": -1, "co2": 1, "h2": 1}, M)
    assert economy["h2"] == pytest.approx(0.00201588 / (0.0280101 + 0.01801528))
    assert economy["co2"] + economy["h2"] == pytest.approx(1.0, rel=1e-3)


def test_e_factor_and_pmi_by_hand(solved):
    result = green_metrics(solved, {"outlets": {"PROD-1": "product"}, "desired": "h2"})
    assert result["ok"], result["issues"]
    v = {k: q["value"] for k, q in result["values"].items()}
    feed = math.fsum(mass(solved, s) for s in streams_of(solved, "FEED-1", "from"))
    product = math.fsum(mass(solved, s) for s in streams_of(solved, "PROD-1"))
    waste = math.fsum(mass(solved, s) for s in streams_of(solved, "PROD-2"))
    water = math.fsum(mass(solved, s, {"h2o"}) for s in streams_of(solved, "PROD-2"))
    assert v["input"] == pytest.approx(feed, rel=1e-9) and v["product"] == pytest.approx(product, rel=1e-9)
    assert v["e_factor"] == pytest.approx(waste / product, rel=1e-9)
    assert v["e_factor_simple"] == pytest.approx((waste - water) / product, rel=1e-9)
    # Nothing recycled: PMI = cEF + 1 when the balance closes.
    assert v["pmi"] == pytest.approx(v["e_factor"] + 1, rel=1e-6)
    assert abs(v["balance_residual"]) < 1e-6 * feed and not result["issues"]
    assert v["atom_economy"] == pytest.approx(green.atom_economy({"co": -1, "h2o": -1, "co2": 1, "h2": 1}, M)["h2"], rel=1e-4)
    assert [r["unit"] for r in result["green"]["reactions"]] == ["R-1"]


def test_only_the_named_components_count_as_product(solved):
    whole = green_metrics(solved, {"outlets": {"PROD-1": "product"}})["values"]
    pure = green_metrics(solved, {"outlets": {"PROD-1": "product"}, "product_components": ["h2"]})["values"]
    h2 = math.fsum(mass(solved, s, {"h2"}) for s in streams_of(solved, "PROD-1"))
    assert pure["product"]["value"] == pytest.approx(h2, rel=1e-9)
    assert pure["waste"]["value"] == pytest.approx(whole["waste"]["value"] + whole["product"]["value"] - h2, rel=1e-9)
    assert pure["e_factor"]["value"] > whole["e_factor"]["value"]


def test_recycled_outlets_are_neither_product_nor_waste(solved):
    v = green_metrics(solved, {"outlets": {"PROD-1": "product", "PROD-2": "recycled"}})["values"]
    assert v["waste"]["value"] == 0 and v["e_factor"]["value"] == 0
    assert v["recycled"]["value"] > 0 and v["pmi"]["value"] > 1


@pytest.mark.parametrize("request_, code", [
    ({}, "green_no_product"),
    ({"outlets": {"R-1": "product"}}, "invalid_option"),
    ({"outlets": {"PROD-1": "sold"}}, "invalid_option"),
    ({"outlets": {"PROD-1": "product"}, "product_components": ["xenon"]}, "invalid_option"),
    ({"outlets": {"PROD-1": "product"}, "desired": "xenon"}, "invalid_option"),
])
def test_invalid_requests(solved, request_, code):
    result = green_metrics(solved, request_)
    assert not result["ok"] and result["issues"][0]["code"] == code


def test_needs_results_and_warns_on_unbalanced_reactions(solved):
    bare = {k: v for k, v in solved.items() if k != "results"}
    assert green_metrics(bare, {"outlets": {"PROD-1": "product"}})["issues"][0]["code"] == "green_need_results"
    broken = json.loads(json.dumps(solved))
    reactor = next(u for u in broken["units"] if u["id"] == "R-1")
    reactor["options"]["reactions"][0]["stoichiometry"]["h2"] = 2
    codes = {i["code"] for i in green_metrics(broken, {"outlets": {"PROD-1": "product"}})["issues"]}
    assert "reaction_unbalanced" in codes


def test_json_call(solved):
    out = json.loads(green_metrics_json(json.dumps(solved), json.dumps({"outlets": {"PROD-1": "product"}})))
    assert out["ok"] and out["values"]["e_factor"]["unit"] == "1"
