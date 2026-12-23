"""Catalyst decay and replacement economics (T223, T229)."""

import json
import math

import pytest

from opd_engine import catalyst as module
from opd_engine.runtime import catalyst_life, catalyst_life_json

DAY = 86400.0


def ok(**request):
    result = catalyst_life(request)
    assert result["ok"], result["issues"]
    return result


def v(result, name):
    return result["values"][name]["value"]


@pytest.mark.parametrize("order", [1.0, 2.0, 1.5, 0.5])
def test_activity_solves_the_decay_law(order):
    """da/dt = −k a^n checked numerically, and the inverse returns the time."""
    k, t, h = 1e-7, 5e6, 1.0
    a = module.activity(t, k, order)
    slope = (module.activity(t + h, k, order) - module.activity(t - h, k, order)) / (2 * h)
    assert slope == pytest.approx(-k * a ** order, rel=1e-5)
    assert module.time_to_activity(a, k, order) == pytest.approx(t)


@pytest.mark.parametrize("order, dead", [(0.0, 1e7), (0.5, 2e7)])
def test_below_first_order_the_catalyst_dies_in_finite_time(order, dead):
    assert module.activity(0.999 * dead, 1e-7, order) > 0
    assert module.activity(1.001 * dead, 1e-7, order) == 0
    result = ok(decay={"order": order, "rate": 1e-7}, damkohler=3.0)
    assert result["catalyst"]["conversion"][-1] == 0


def test_life_to_the_minimum_conversion_by_hand():
    """First order: X = 1 − exp(−a Da); with Da = 3 and X_min = 0.9, a = ln 10/3, t = −ln(a)/k_d."""
    r = ok(decay={"order": 1, "rate": 1e-7}, damkohler=3.0, minimum_conversion=0.9)
    a = math.log(10) / 3
    assert v(r, "activity_at_minimum") == pytest.approx(a)
    assert v(r, "life_to_minimum") == pytest.approx(-math.log(a) / 1e-7)
    assert v(r, "fresh_conversion") == pytest.approx(1 - math.exp(-3))
    assert r["catalyst"]["conversion"][-1] == pytest.approx(0.9)


def test_arrhenius_decay_rate():
    r = ok(decay={"order": 2, "pre_exponential": 1e3, "activation_energy": 1e5, "temperature": 700.0}, damkohler=2.0)
    assert v(r, "decay_rate") == pytest.approx(1e3 * math.exp(-1e5 / (module.R * 700)))


def test_the_economic_cycle_is_the_best_one():
    economics = {"feed_rate": 10.0, "value": 0.05, "catalyst_cost": 2e5, "shutdown_cost": 5e4, "shutdown_time": 5 * DAY}
    r = ok(decay={"order": 1, "rate": 2e-8}, damkohler=3.0, economics=economics)
    best = v(r, "economic_cycle")

    def gain(t):
        return (0.05 * 10 * module.mean_conversion(t, 2e-8, 1, 3.0) * t - 2.5e5) / (t + 5 * DAY)

    assert gain(best) == pytest.approx(v(r, "gain_rate"))
    assert gain(best) >= gain(best * 0.9) and gain(best) >= gain(best * 1.1)
    # A costlier change-out lengthens the best cycle.
    dear = ok(decay={"order": 1, "rate": 2e-8}, damkohler=3.0, economics={**economics, "catalyst_cost": 1e6})
    assert v(dear, "economic_cycle") > best
    # A minimum conversion can cut it short.
    tight = ok(decay={"order": 1, "rate": 2e-8}, damkohler=3.0, minimum_conversion=0.93, economics=economics)
    assert v(tight, "cycle") <= v(tight, "life_to_minimum") * (1 + 1e-9)


def test_mean_conversion_by_simpson_matches_the_integral():
    """First order decay and reaction: ∫ (1 − exp(−Da e^{−kt})) dt has no closed form; compare with scipy."""
    from scipy.integrate import quad

    t, k, da = 3e7, 5e-8, 2.0
    exact = quad(lambda s: 1 - math.exp(-da * math.exp(-k * s)), 0, t)[0] / t
    assert module.mean_conversion(t, k, 1, da) == pytest.approx(exact, rel=1e-8)


@pytest.mark.parametrize("request_, code", [
    ({"damkohler": 2.0}, "invalid_option"),
    ({"decay": {"rate": -1}, "damkohler": 2.0}, "out_of_range"),
    ({"decay": {"rate": 1e-7}, "damkohler": 0.5, "minimum_conversion": 0.9}, "catalyst_never_reaches"),
    ({"decay": {"rate": 1e-7}, "damkohler": 2.0, "economics": {"feed_rate": 0}}, "out_of_range"),
])
def test_invalid(request_, code):
    r = catalyst_life(request_)
    assert not r["ok"] and r["issues"][0]["code"] == code


def test_json():
    out = json.loads(catalyst_life_json(json.dumps({"decay": {"rate": 1e-7}, "damkohler": 2.0})))
    assert out["ok"] and len(out["catalyst"]["time"]) == 101
