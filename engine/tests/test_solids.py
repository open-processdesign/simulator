"""Crystalliser, filter, dryer and cyclone (T159B)."""

import json
import math

import numpy as np
import pytest

pytest.importorskip("scipy")

from opd_engine.runtime import solids, solids_json
from opd_engine.solids import wet_bulb


def run(request, doc=None):
    r = solids(doc or {}, request)
    assert r["ok"], r["issues"]
    return {k: v["value"] for k, v in r["values"].items()}, r


def codes(request, doc=None):
    r = solids(doc or {}, request)
    assert not r["ok"]
    return [i["code"] for i in r["issues"]]


# --- Crystalliser ----------------------------------------------------------------------------------

CRYSTAL = {"type": "crystallizer", "feed": 10000.0, "solute_fraction": 0.30, "solubility": 0.215, "evaporated": 0.05,
           "hydrate_ratio": 286.14 / 105.99, "growth_rate": 1e-8, "residence_time": 3600.0, "crystal_density": 1460.0}


def test_hydrate_balance_matches_geankoplis():
    # Geankoplis, example 12.11-1: 10 000 kg of 30 % Na2CO3, cooled to 293 K (21.5 kg per 100 kg of water).
    # Without evaporation 6370 kg of decahydrate crystallise and 3630 kg of liquor remain.
    v, _ = run({**CRYSTAL, "evaporated": 0})
    assert v["crystals"] == pytest.approx(6370, rel=2e-3)
    assert v["liquor"] == pytest.approx(3630, rel=4e-3)


def test_crystalliser_closes_both_balances():
    v, _ = run(CRYSTAL)
    assert v["crystals"] + v["liquor"] + v["evaporated"] == pytest.approx(10000)
    solute = v["crystals"] / CRYSTAL["hydrate_ratio"] + v["liquor"] * v["liquor_fraction"]
    assert solute == pytest.approx(3000)
    assert v["liquor_fraction"] == pytest.approx(0.215 / 1.215)


def test_msmpr_sizes_and_nuclei():
    v, r = run(CRYSTAL)
    size = 1e-8 * 3600
    assert v["dominant_size"] == pytest.approx(3 * size)
    assert np.interp(v["median_size"], r["columns"]["size"]["values"], r["columns"]["passing"]["values"]) == pytest.approx(0.5, abs=2e-3)
    # In steady state every nucleus leaves as a crystal: mean mass 6 k_v ρ (G τ)³.
    assert v["nuclei"] * 6 * math.pi / 6 * 1460 * size**3 == pytest.approx(v["crystals"])


def test_crystalliser_messages():
    assert codes({**CRYSTAL, "solubility": 1.0}) == ["crystallizer_unsaturated"]
    assert codes({**CRYSTAL, "evaporated": 0.9}) == ["crystallizer_no_liquor"]


# --- Filter ----------------------------------------------------------------------------------------

FILTER = {"type": "filter", "filtrate_volume": 3.37, "pressure_drop": 338e3, "viscosity": 8.937e-4, "solids_per_filtrate": 23.47,
          "cake_resistance": 1.863e11, "medium_resistance": 10.63e10, "solid_density": 2600.0, "cake_porosity": 0.5}


def test_filter_time_matches_geankoplis():
    # Geankoplis, examples 14.2-1 and 14.2-2: 20 frames of 0.873 m², 3.37 m³ of filtrate → 269.7 s.
    v, r = run({**FILTER, "area": 17.46})
    assert v["time"] == pytest.approx(269.7, rel=0.01)
    assert r["columns"]["filtrate"]["values"][-1] == pytest.approx(3.37)


def test_filter_area_is_the_inverse_and_the_curve_follows_the_rate():
    time = run({**FILTER, "area": 17.46})[0]["time"]
    v, r = run({**FILTER, "time": time})
    assert v["area"] == pytest.approx(17.46)
    t, V = (r["columns"][k]["values"] for k in ("time", "filtrate"))
    assert (V[-1] - V[-2]) / (t[-1] - t[-2]) == pytest.approx(v["final_flow"], rel=0.01)


def test_compressible_cake_gains_less_from_pressure():
    def gain(s):
        slow, fast = (run({**FILTER, "area": 17.46, "compressibility": s, "pressure_drop": p})[0]["time"] for p in (1e5, 4e5))
        return slow / fast
    assert gain(0) == pytest.approx(4)
    assert gain(0.8) < 2


def test_filter_needs_area_or_time():
    assert codes(FILTER) == ["invalid_option"]


# --- Dryer -----------------------------------------------------------------------------------------

DRYER = {"type": "dryer", "dry_solid": 100.0, "area": 5.0, "air_temperature": 338.75, "humidity": 0.01, "coefficient": 62.45,
         "moisture_start": 0.4, "moisture_end": 0.05, "moisture_critical": 0.2, "moisture_equilibrium": 0.01}


def test_wet_bulb_and_constant_rate_match_geankoplis():
    # Geankoplis, example 9.6-3: air at 65.6 °C, H = 0.010, h = 62.45 → T_w = 28.9 °C, 3.39 kg/(m²·h).
    assert wet_bulb(338.75, 0.010) - 273.15 == pytest.approx(28.9, abs=0.3)
    assert run(DRYER)[0]["rate"] * 3600 == pytest.approx(3.39, rel=0.01)


def test_drying_times_by_hand():
    v, r = run(DRYER)
    base = 100 / (5 * v["rate"])
    assert v["constant_time"] == pytest.approx(base * 0.2)
    assert v["falling_time"] == pytest.approx(base * 0.19 * math.log(0.19 / 0.04))
    X = r["columns"]["moisture"]["values"]
    assert X[0] == pytest.approx(0.4) and X[-1] == pytest.approx(0.05)
    assert X == sorted(X, reverse=True)


def test_one_period_only():
    assert run({**DRYER, "moisture_end": 0.25})[0]["falling_time"] == 0
    low, _ = run({**DRYER, "moisture_start": 0.15})
    assert low["constant_time"] == 0
    assert low["falling_time"] == pytest.approx(100 / (5 * low["rate"]) * 0.19 * math.log(0.14 / 0.04))


def test_dryer_messages():
    assert codes({**DRYER, "moisture_end": 0.5}) == ["dryer_moisture_order"]
    assert codes({**DRYER, "moisture_equilibrium": 0.06}) == ["dryer_equilibrium"]
    assert codes({**DRYER, "humidity": 0.9, "air_temperature": 300.0}) == ["dryer_saturated"]


# --- Cyclone ---------------------------------------------------------------------------------------

def q(value, unit="1"):
    return {"value": value, "unit": unit}


AIR = {"results": {"converged": True, "streams": {"S1": {"vapor_fraction": q(1.0), "volumetric_flow": q(2.5, "m3/s"),
       "density": q(1.2, "kg/m3"), "viscosity": q(1.8e-5, "Pa*s")}}}}
CYCLONE = {"type": "cyclone", "stream": "S1", "particle_density": 2000.0, "median_size": 20e-6, "inlet_velocity": 20.0}


def test_cyclone_by_hand():
    v, r = run(CYCLONE, AIR)
    assert v["diameter"] == pytest.approx(1.0)
    assert v["cut_size"] == pytest.approx(math.sqrt(9 * 1.8e-5 * 0.25 / (2 * math.pi * 6 * 20 * 1998.8)))
    assert v["pressure_drop"] == pytest.approx(8 * 240)
    assert np.interp(v["cut_size"], r["columns"]["size"]["values"], r["columns"]["efficiency"]["values"]) == pytest.approx(0.5, abs=5e-3)


def test_narrow_feed_gives_the_grade_efficiency_and_small_cyclones_catch_more():
    v, _ = run({**CYCLONE, "spread": 1.0001}, AIR)
    assert v["efficiency"] == pytest.approx(1 / (1 + (v["cut_size"] / 20e-6) ** 2), rel=1e-3)
    assert run({**CYCLONE, "count": 4}, AIR)[0]["efficiency"] > run(CYCLONE, AIR)[0]["efficiency"]


def test_cyclone_messages():
    assert codes(CYCLONE) == ["safety_need_results"]
    assert [i["code"] for i in run({**CYCLONE, "inlet_velocity": 35.0}, AIR)[1]["issues"]] == ["cyclone_velocity"]
    assert codes({"type": "mill"}) == ["invalid_option"]


def test_json():
    assert json.loads(solids_json("{}", json.dumps(CRYSTAL)))["ok"]
