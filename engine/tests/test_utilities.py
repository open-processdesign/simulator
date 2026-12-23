"""Utilities for duties and powers (T153A)."""

import json
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine.runtime import simulate, utilities, utilities_json
from opd_engine.utilities import default_utilities

EXAMPLES = Path(__file__).parents[2] / "examples"
YEAR = 8000 * 3600.0


def solved(units, streams=()):
    """A document with given results: {unit: (type, {result: value}, specs)}, [(from, port, to, port, T)]."""
    return {
        "units": [{"id": k, "type": t, "specs": s} for k, (t, _, s) in units.items()],
        "streams": [{"id": f"S{i}", "from": {"unit": a, "port": p}, "to": {"unit": b, "port": q}}
                    for i, (a, p, b, q, _) in enumerate(streams)],
        "results": {"converged": True,
                    "streams": {f"S{i}": {"temperature": {"value": s[4], "unit": "K"}} for i, s in enumerate(streams)},
                    "units": {k: {n: {"value": v, "unit": "W"} for n, v in r.items()} for k, (_, r, _) in units.items()}}}


def heater(duty, T_in, T_out, kind="heater"):
    return solved({"H": (kind, {"duty": duty}, {})}, [("A", "out", "H", "in", T_in), ("H", "out", "B", "in", T_out)])


def only(result):
    assert result["ok"], result["issues"]
    assert len(result["loads"]) == 1
    return result["loads"][0]


def test_steam_levels_are_saturation_temperatures():
    u = default_utilities()
    assert [round(u[k]["supply_temperature"] - 273.15) for k in ("lp_steam", "mp_steam", "hp_steam")] == [160, 185, 254]


@pytest.mark.parametrize("duty,T_in,T_out,expected", [
    (1e6, 300, 420, "lp_steam"),
    (1e6, 300, 430, "mp_steam"),
    (1e6, 300, 500, "hp_steam"),
    (1e6, 300, 800, "fired_heat"),
    (-1e6, 400, 320, "cooling_water"),
    (-1e6, 400, 310, "refrigerated_water"),
    (-1e6, 400, 280, "refrigeration"),
    (-1e6, 400, 200, None),
])
def test_level_selection(duty, T_in, T_out, expected):
    r = utilities(heater(duty, T_in, T_out), {})
    assert only(r)["utility"] == expected
    assert r["complete"] is (expected is not None)
    assert [i["code"] for i in r["issues"]] == ([] if expected else ["no_utility"])


def test_the_cheapest_fitting_utility_is_used():
    doc = heater(1e6, 300, 420)
    cheap = {"utilities": {"mp_steam": {"price": 5e-9}, "fired_heat": {"price": 1e-9}}}
    assert only(utilities(doc, cheap))["utility"] == "mp_steam"  # fired heat only where steam cannot reach


def test_amounts_cost_and_co2_by_hand():
    r = utilities(heater(1e6, 300, 420), {"assignments": {"H/duty": "lp_steam"}})
    row = only(r)
    assert row["mass_flow"]["value"] == pytest.approx(1e6 / 2.081e6, rel=2e-3)  # latent heat at 160 °C, steam tables
    assert row["annual_cost"]["value"] == pytest.approx(1e6 * YEAR / 1e9 * 7.78)
    assert row["annual_co2"]["value"] == pytest.approx(1e6 * YEAR / 1e9 * 56.1 / 0.85)
    cooling = only(utilities(heater(-1e6, 400, 320), {}))
    assert cooling["mass_flow"]["value"] == pytest.approx(1e6 / (4180 * 10), rel=2e-3)


def test_countercurrent_ends_are_both_checked():
    # Water returns at 40 °C, so a stream condensing at 45 °C leaves only 5 K there; 30 °C supply alone would fit.
    condenser = heater(-1e6, 318.15, 318.15)
    assert only(utilities(condenser, {}))["utility"] == "refrigerated_water"
    warmer = {"utilities": {"cooling_water": {"return_temperature": 308.15}}}
    assert only(utilities(condenser, warmer))["utility"] == "cooling_water"
    # A reactor is at its outlet temperature throughout, whatever the feed.
    assert only(utilities(heater(-1e6, 400, 318.15, "cstr"), {}))["utility"] == "refrigerated_water"
    assert only(utilities(heater(-1e6, 400, 318.15), {}))["utility"] == "cooling_water"


def test_power_and_generation():
    r = utilities(solved({"P": ("pump", {"power": 9500.0}, {}), "X": ("expander", {"power": 1000.0}, {})}), {})
    pump, expander = r["loads"]
    assert pump["consumption"]["value"] == pytest.approx(10000.0)
    assert expander["consumption"]["value"] == pytest.approx(-950.0)
    assert r["totals"]["annual_cost"]["value"] == pytest.approx(9.05 * 8000 * 0.06)
    assert r["totals"]["annual_co2"]["value"] == pytest.approx(9.05 * 8000 * 0.473)


def test_exchangers_and_intercoolers():
    r = utilities(solved({"E": ("heat_exchanger", {"duty": 1e6}, {}), "K": ("multistage_compressor",
                  {"power": 1e5, "intercooling_duty": 5e4}, {"intercool_temperature": {"value": 330.0, "unit": "K"}})}), {})
    assert {x["id"]: x["utility"] for x in r["loads"]} == {"K/intercooling_duty": "cooling_water", "K/power": "electricity"}


def test_leftover_duty_of_an_adiabatic_unit_is_no_load():
    assert utilities(heater(-0.02, 310, 310), {})["loads"] == []


def test_assignment_that_does_not_fit_is_flagged():
    r = utilities(heater(1e6, 300, 500), {"assignments": {"H/duty": "lp_steam"}})
    assert only(r)["utility"] == "lp_steam" and [i["code"] for i in r["issues"]] == ["utility_temperature_cross"]


def test_solved_example():
    doc = json.loads((EXAMPLES / "benzene-toluene-column.opd.json").read_text(encoding="utf-8"))
    r = json.loads(utilities_json(json.dumps(simulate(doc)["document"]), "{}"))
    loads = {x["id"]: x for x in r["loads"]}
    assert set(loads) == {"P-1/power", "H-1/duty", "T-1/condenser_duty", "T-1/reboiler_duty"}
    assert loads["T-1/condenser_duty"]["utility"] == "cooling_water"
    assert loads["T-1/reboiler_duty"]["low_temperature"]["value"] == pytest.approx(397.7, abs=1)  # toluene at the column pressure
    assert r["complete"] and r["totals"]["annual_cost"]["value"] == pytest.approx(
        sum(u["annual_cost"]["value"] for u in r["utilities"].values()))


@pytest.mark.parametrize("doc,request_,code", [
    ({"units": [], "streams": []}, {}, "utilities_need_results"),
    (heater(1e3, 300, 400), {"approach": -1}, "out_of_range"),
    (heater(1e3, 300, 400), {"motor_efficiency": 1.2}, "out_of_range"),
    (heater(1e3, 300, 400), {"operating_time": 4e7}, "out_of_range"),
    (heater(1e3, 300, 400), {"utilities": {"coal": {}}}, "unknown_utility"),
    (heater(1e3, 300, 400), {"utilities": {"lp_steam": {"price": -1}}}, "out_of_range"),
    (heater(1e3, 300, 400), {"utilities": {"cooling_water": {"return_temperature": 290.0}}}, "utility_temperatures"),
    (heater(1e3, 300, 400), {"assignments": {"H/duty": "cooling_water"}}, "unknown_utility"),
    (heater(1e3, 300, 400), {"assignments": {"Z/duty": "lp_steam"}}, "unknown_utility_load"),
])
def test_invalid_requests(doc, request_, code):
    r = utilities(doc, request_)
    assert not r["ok"] and [i["code"] for i in r["issues"]] == [code]
