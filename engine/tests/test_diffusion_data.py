import json
import statistics

import pytest

from opd_engine.diffusion_data import diffusion_data, pairs

PAIR = {"a": "7440-37-1", "b": "7440-59-7"}


def test_measurements_and_comparisons():
    result = diffusion_data(PAIR)
    assert result["ok"] and len(result["records"]) == 4
    assert result["validity"] == {"temperature": [77.2, 357], "pressure": [101325, 101325]}
    assert len({(r["temperature"], r["pressure"]) for r in result["records"]}) == 4
    for r in result["records"]:
        assert all(r[k] for k in ("pair", "phase", "solvent", "concentration", "method", "published",
                                  "uncertainty", "comparisons", "source"))
        assert all(r["source"][k] for k in ("publisher", "title", "year", "url", "license", "attribution", "table"))
        assert 0 < r["uncertainty"]["m2_s"] < r["coefficient_m2_s"]
    row = result["records"][1]
    # At 298 K, 0.7335 cm2/s and 0.004 cm2/s each use (0.01 m/cm)^2.
    assert row["coefficient_m2_s"] == pytest.approx(0.00007335)
    assert row["uncertainty"]["m2_s"] == pytest.approx(0.0000004)
    for method in ("gas_fuller", "gas_chapman_enskog"):
        # Each low-pressure correlation should be within 20% at 298 K.
        assert row["comparisons"][method]["coefficient_m2_s"] == pytest.approx(0.00007335, rel=0.2)
        assert result["mean_relative_deviation"][method] == pytest.approx(
            sum(r["comparisons"][method]["relative_deviation"] for r in result["records"]) / 4)
    json.dumps(result, allow_nan=False)


def test_filters_range_and_bad_input():
    r = diffusion_data({"a": PAIR["b"], "b": PAIR["a"], "solvent": PAIR["b"],
                        "phase": "gas", "temperature": 298, "pressure": 101325})
    assert r["ok"] and [row["temperature"] for row in r["records"]] == [298]
    for field, value in (("temperature", 400), ("pressure", 100000)):
        r = diffusion_data({**PAIR, field: value})
        assert r["ok"] and not r["records"] and not r["mean_relative_deviation"]
        assert r["issues"][0]["severity"] == "warning"
    assert not diffusion_data({**PAIR, "temperature": 300})["records"]
    for request in ([], {**PAIR, "phase": []}, {**PAIR, "temperature": float("nan")}):
        r = diffusion_data(request)
        assert not r["ok"]
        json.dumps(r, allow_nan=False)
    assert diffusion_data({**PAIR, "phase": "liquid"})["available"]["phase"] == ["gas"]


@pytest.mark.parametrize("cas,count", [("7440-37-1", 4), ("7727-37-9", 4), ("7439-90-9", 4), ("7782-44-7", 2)])
def test_catalog(cas, count):
    result = diffusion_data({"a": cas, "b": PAIR["b"], "solvent": PAIR["b"]})
    assert result["ok"]
    rows = result["records"]
    assert len(rows) == len({(r["temperature"], r["pressure"]) for r in rows}) == count
    for row in rows:
        assert {c["cas"] for c in row["pair"]} == {cas, PAIR["b"]}
        assert row["solvent"] == PAIR["b"] and row["comparisons"]
        assert 0 < row["uncertainty"]["m2_s"] < row["coefficient_m2_s"]
        assert all(row["source"][k] for k in ("publisher", "year", "title", "url", "license", "attribution", "table"))
    json.dumps(result, allow_nan=False)


def test_archive_covers_liquids_and_gases():
    listed = pairs()
    assert len(listed) > 95 and {"gas", "liquid"} == {phase for p in listed for phase in p["phases"]}
    for a, b, phase in (("67-56-1", "7732-18-5", "liquid"), ("1333-74-0", "7727-37-9", "gas")):
        result = diffusion_data({"a": b, "b": a})
        assert result["ok"] and {r["phase"] for r in result["records"]} == {phase}
        assert all(r["source"]["url"].startswith("https://doi.org/10.") and r["comparisons"] for r in result["records"])
        json.dumps(result, allow_nan=False)


def test_water_and_methanol_has_its_minimum():
    """Methanol and water at 25 °C (10.1021/je049828h and others): the mutual coefficient falls in the middle of the range, because the liquid is
    not ideal. Vignes' mean without a thermodynamic factor cannot show that."""
    rows = [r for r in diffusion_data({"a": "67-56-1", "b": "7732-18-5"})["records"] if r["temperature"] == pytest.approx(298.15)]
    lowest = min(rows, key=lambda r: r["coefficient_m2_s"])
    assert 0.2 < lowest["concentration"]["mole_fraction"] < 0.5 and 0.7e-9 < lowest["coefficient_m2_s"] < 1.1e-9
    dilute = min(rows, key=lambda r: r["concentration"]["mole_fraction"])
    assert 1.1e-9 < dilute["coefficient_m2_s"] < 1.7e-9


def test_correlations_against_the_whole_archive():
    """Median over the pairs: Fuller 6 %, Wilke–Chang with Vignes' mean 16 %; no pair of gases is off by more than 50 %."""
    off = {}
    for p in pairs():
        for method, value in diffusion_data({"a": p["a"], "b": p["b"]})["mean_relative_deviation"].items():
            off.setdefault(method, []).append(abs(value))
    assert statistics.median(off["gas_fuller"]) < 0.08 and max(off["gas_fuller"]) < 0.5
    assert statistics.median(off["liquid_vignes"]) < 0.2 and len(off["liquid_vignes"]) > 50
