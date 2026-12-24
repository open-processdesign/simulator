"""Worked problems (T1031): the hand solutions are calculated again here, and the engine must come close to them."""

import json
from math import exp, log, log10, pi, sqrt
from pathlib import Path

import pytest

pytest.importorskip("thermo")

from opd_engine.runtime import simulate

ROOT = Path(__file__).parents[2]
PROBLEMS = {p.name.removesuffix(".problem.json"): json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "lessons").glob("*.problem.json"))}


def antoine(t):
    """Vapour pressures of benzene and toluene in mmHg, t in °C."""
    return 10 ** (6.90565 - 1211.033 / (t + 220.79)), 10 ** (6.95464 - 1344.8 / (t + 219.482))


def material_balance():
    methanol, water = 60 * 0.4 + 40 * 0.9, 60 * 0.6 + 40 * 0.1
    top, bottom = (0.95 * methanol, 0.1 * water), (0.05 * methanol, 0.9 * water)
    return methanol + water, methanol / 100, sum(top), top[0] / sum(top), sum(bottom), bottom[0] / sum(bottom)


def flash():
    kb, kt = (p / 760 for p in antoine(95))
    x = (1 - kt) / (kb - kt)
    share = (0.5 - x) / (kb * x - x)
    return x, kb * x, share, 100 * share


def column():
    low, high = 80.0, 110.0
    while high - low > 1e-6:
        t = (low + high) / 2
        low, high = (low, t) if sum(antoine(t)) / 2 > 760 else (t, high)
    pb, pt = antoine(round(low, 1))
    a = round(pb / pt, 2)
    theta = 2 * a / (a + 1)
    n_min, r_min = log(19 * 19) / log(a), 0.95 * a / (a - theta) + 0.05 / (1 - theta) - 1
    r = 1.3 * r_min
    x = (r - r_min) / (r + 1)
    y = 1 - exp((1 + 54.4 * x) * (x - 1) / ((11 + 117.2 * x) * sqrt(x)))
    return a, n_min, r_min, r, (n_min + y) / (1 - y), -(r + 1) * 50 * (0.95 * 30700 + 0.05 * 33200)


def exchanger():
    duty = 10 * 4190 * 30
    cold = 20 + duty / (15 * 4190)
    lmtd = (90 - cold - 40) / log((90 - cold) / 40)
    return duty, cold + 273.15, lmtd, duty / lmtd


def reactor():
    tau = 0.5 * 2e5 / (8.314 * 400) / 10
    return tau, 0.5 * tau / (1 + 0.5 * tau), 1 - exp(-0.5 * tau)


def pipe():
    rho, mu, d = 998.2, 1.002e-3, 0.1
    v = 15 / rho / (pi * d**2 / 4)
    re = rho * v * d / mu
    f = 0.25 / log10(4.6e-5 / (3.7 * d) + 5.74 / re**0.9) ** 2
    height = rho * 9.81 * 10
    return 15 / rho * 3e5 / 0.7, v, re, f, height, f * 200 / d * rho * v**2 / 2 + height


HAND = {"material-balance": material_balance, "flash": flash, "column": column, "exchanger": exchanger, "reactor": reactor, "pipe": pipe}


@pytest.mark.parametrize("name", PROBLEMS)
def test_hand_and_engine_agree(name):
    problem = PROBLEMS[name]
    steps = [s for s in problem["steps"] if "watch" in s]
    assert [s["value"] for s in steps] == pytest.approx(HAND[name](), rel=1e-4)
    results = simulate(problem["flowsheet"])["document"]["results"]
    assert results["converged"]
    for step in steps:
        watch = step["watch"]
        if watch["kind"] == "unit":
            found = results["units"][watch["id"]][watch["name"]]["value"]
        else:
            stream = results["streams"][watch["id"]]
            found = stream["mole_fractions"][watch["component"]] if "component" in watch else stream[watch["name"]]["value"]
        assert step["value"] == pytest.approx(found, rel=0.025), step["equation"]


def test_both_languages():
    for problem in PROBLEMS.values():
        for text in (problem["title"], problem["statement"], problem["note"], *(s["text"] for s in problem["steps"])):
            assert text["en"] and text["tr"]
