"""Pinch cascade, interval matches and independent network audit."""

import json
import math
import random
from copy import deepcopy
from time import monotonic

import pytest

pytest.importorskip("scipy")
pytest.importorskip("thermo")

from opd_engine.exchanger_network import check_network, synthesise


def stream(sid, side, supply, target, cp, film=None):
    return {"id": sid, "side": side, "supply_temperature": supply, "target_temperature": target,
            "heat_capacity_flow": cp, "film_coefficient": film}


def checked(request):
    result = synthesise(request)
    assert result["ok"], json.dumps(result["issues"])
    json.dumps(result, allow_nan=False)
    audit = check_network(request, result)
    assert audit["ok"], audit["issues"]
    assert audit["utility_excess"] == pytest.approx({"heating": 0, "cooling": 0}, abs=1e-7)
    return result


def test_four_stream_problem_table():
    request = {"approach": 40, "streams": [
        stream("H1", "hot", 180 + 273.15, 40 + 273.15, 2000),
        stream("H2", "hot", 150 + 273.15, 60 + 273.15, 4000),
        stream("C1", "cold", 20 + 273.15, 135 + 273.15, 3000),
        stream("C2", "cold", 80 + 273.15, 140 + 273.15, 2500),
    ]}
    # Textbook-style exercise. Shifted levels in °C: 160, 155, 130, 100, 40, 20.
    # Interval net heat in kW: -0.5*5, -3.5*25, +0.5*30, +3*60, +2*20.
    # Running sums: -2.5, -90, -75, 105, 145. Add 90 kW at the top;
    # 235 kW leaves the bottom. The pinch is at shifted 130 °C.
    result = checked(request)
    assert result["utilities"] == pytest.approx({"heating": 90_000, "cooling": 235_000})
    assert result["targets"]["pinches"][0] == pytest.approx({"hot": 423.15, "cold": 383.15})
    # All four streams and one utility participate on each side: 2 * (5 - 1).
    assert result["n_minus_one"] == 8
    assert result["units"] == len(result["matches"])


@pytest.mark.parametrize("approach,expected", [(20, 0), (21, 80)])
def test_isothermal_threshold_matches_t120(approach, expected):
    request = {"approach": approach, "streams": [
        {"id": "H", "side": "hot", "supply_temperature": 340, "target_temperature": 340, "duty": 100},
        {"id": "C", "side": "cold", "supply_temperature": 320, "target_temperature": 320, "duty": 80},
    ]}
    result = checked(request)
    # Below or at the threshold 80 W is recovered. Above it the entire 80/100 W needs utility.
    assert result["utilities"] == pytest.approx({"heating": expected, "cooling": 20 + expected})


def test_necessary_split_and_area():
    request = {"approach": 20, "streams": [stream("H", "hot", 400, 350, 2, 200),
               stream("C1", "cold", 330, 380, 1, 200), stream("C2", "cold", 330, 380, 1, 200)]}
    result = checked(request)
    assert result["units"] == result["minimum_pairs"] == result["n_minus_one"] == 2
    for match in result["matches"]:
        # Both cold streams need 50 W across the same 50 K range. The hot side must
        # split into two 1 W/K branches. U=100 and both terminal differences are 20 K.
        assert match["duty"] == pytest.approx(50)
        assert match["hot_fraction"] == pytest.approx(0.5)
        assert match["area"] == pytest.approx(50 / (100 * 20))
    altered = deepcopy(result)
    altered["matches"][0]["cold_out"] += 1
    assert not check_network(request, altered)["ok"]
    altered = deepcopy(result)
    altered["matches"][0]["hot_out"] += 1
    assert not check_network(request, altered)["ok"]


def test_unequal_terminal_differences():
    request = {"approach": 20, "streams": [
        stream("H", "hot", 420, 380, 2, 300), stream("C", "cold", 300, 320, 4, 150)]}
    match, = checked(request)["matches"]
    # 80 W, U = 100 W/(m² K), terminal differences 100 and 80 K.
    assert match["area"] == pytest.approx(80 * math.log(100 / 80) / (100 * 20))


def test_audit_reports_excess_utilities():
    request = {"approach": 20, "streams": [
        stream("H", "hot", 400, 350, 2), stream("C", "cold", 330, 380, 2)]}
    # The two utilities independently complete their process streams and respect
    # the approach, but replace 100 W of feasible process-to-process recovery.
    matches = [
        {"hot": "H", "cold": None, "hot_in": 400, "hot_out": 350, "cold_in": 330, "cold_out": 330, "duty": 100},
        {"hot": None, "cold": "C", "hot_in": 400, "hot_out": 400, "cold_in": 330, "cold_out": 380, "duty": 100},
    ]
    result = check_network(request, {"matches": matches})
    assert not result["ok"]
    assert result["utility_excess"] == pytest.approx({"heating": 100, "cooling": 100})


def test_small_random_networks():
    rng = random.Random(253)
    for _ in range(10):
        streams = []
        for side in ("hot", "cold"):
            for i in range(rng.randint(1, 3)):
                low, high = rng.randint(280, 340), rng.randint(350, 420)
                supply, target = (high, low) if side == "hot" else (low, high)
                streams.append(stream(f"{side}{i}", side, supply, target, rng.uniform(1, 5)))
        checked({"approach": rng.randint(5, 30), "streams": streams})


def test_review_four_stream_network():
    rows = [
        ("H1", "hot", 150, 60, 2000), ("H2", "hot", 90, 60, 8000),
        ("C1", "cold", 20, 125, 2500), ("C2", "cold", 25, 100, 3000),
    ]
    request = {"approach": 10, "streams": [stream(sid, side, a + 273.15, b + 273.15, cp)
                                          for sid, side, a, b, cp in rows]}
    result = checked(request)
    # Shifted levels (°C): 145, 130, 105, 85, 55, 30, 25.
    # Net heats (kW): 30, -12.5, -70, 135, -137.5, -12.5.
    # The minimum and final residual are both -67.5 kW.
    assert result["utilities"] == pytest.approx({"heating": 67_500, "cooling": 0})
    assert result["pairs"] <= result["units"] <= 8
    assert result["units"] == len(result["matches"])
    print(f"Four streams: {result['units']} units, {result['regions']}")


def test_one_exchanger_per_pair_in_series():
    request = {"approach": 20, "streams": [
        stream("H", "hot", 440, 340, 1),
        stream("C1", "cold", 360, 410, 1),
        stream("C2", "cold", 295, 345, 1),
    ]}
    result = checked(request)
    # C1 must use the first 50 W of hot duty: its 410 K target requires at least 430 K.
    # H then follows 390 -> 340 K for C2, with terminal differences of 45 K.
    assert result["units"] == result["pairs"] == 2
    region, = result["regions"]
    assert region["realization"] == "one_per_pair"
    by_cold = {m["cold"]: m for m in result["matches"]}
    assert (by_cold["C1"]["hot_in"], by_cold["C1"]["hot_out"]) == pytest.approx((440, 390))
    assert (by_cold["C2"]["hot_in"], by_cold["C2"]["hot_out"]) == pytest.approx((390, 340))


def test_sixteen_streams_at_utility_targets():
    rng = random.Random(253260)
    streams = []
    for side in ("hot", "cold"):
        for i in range(8):
            low, high = rng.randint(280, 340), rng.randint(350, 420)
            supply, target = (high, low) if side == "hot" else (low, high)
            streams.append(stream(f"{side}{i}", side, supply, target, rng.uniform(1, 5)))
    start = monotonic()
    result = checked({"approach": 10, "streams": streams})
    elapsed = monotonic() - start
    assert elapsed < 15
    assert result["units"] == len(result["matches"])
    for region in result["regions"]:
        bound = region["pair_lower_bound"]
        assert bound is None or bound <= region["pairs"]
        assert region["pairs_proven_minimum"] == (bound == region["pairs"])
    print(f"Sixteen streams: {result['units']} units in {elapsed:.2f} s, {result['regions']}")


def test_milp_timeout_without_incumbent_uses_utility_lp(monkeypatch):
    from scipy import optimize

    monkeypatch.setattr(optimize, "milp", lambda *args, **kwargs: optimize.OptimizeResult(
        success=False, status=1, x=None, mip_dual_bound=None))
    result = checked({"approach": 20, "streams": [
        stream("H", "hot", 400, 350, 2), stream("C", "cold", 330, 380, 3)]})
    # Hot and cold bands coincide. Recover all 100 W of hot duty; the cold needs 150 W.
    assert result["utilities"] == pytest.approx({"heating": 50, "cooling": 0})
    assert result["minimum_pairs"] is None
    assert all(r["pair_source"] == "lp" and not r["pairs_proven_minimum"] for r in result["regions"])


def test_document_heater_extraction():
    doc = {"units": [{"id": "H", "type": "heater"}, {"id": "C", "type": "heater"}], "streams": [],
           "results": {"converged": True, "units": {"H": {"duty": {"value": -100, "unit": "W"}},
                                                    "C": {"duty": {"value": 150, "unit": "W"}}},
                       "streams": {}}}
    doc["approach"] = 40
    for uid, temperatures in (("H", (400, 300)), ("C", (280, 380))):
        for direction, port, temperature in zip(("to", "from"), ("in", "out"), temperatures):
            sid = f"{uid}/{port}"
            doc["streams"].append({"id": sid, direction: {"unit": uid, "port": port},
                                   ("from" if direction == "to" else "to"): {"unit": sid, "port": "end"}})
            doc["results"]["streams"][sid] = {"temperature": {"value": temperature, "unit": "K"}}
    # T120 regression case: overlap is 80 K with a 1 W/K hot side. Recover 80 W.
    assert checked(doc)["utilities"] == pytest.approx({"heating": 70, "cooling": 20})


@pytest.mark.parametrize("request_value", [None, {}, {"approach": 0, "streams": []},
    {"approach": 10, "streams": [stream("H", "hot", 350, 400, 1)]},
    {"approach": 10, "streams": [stream("H", "hot", 400, 350, float("nan"))]}])
def test_bad_input_is_serializable(request_value):
    result = synthesise(request_value)
    assert not result["ok"] and result["issues"]
    json.dumps(result, allow_nan=False)
