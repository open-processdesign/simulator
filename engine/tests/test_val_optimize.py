"""The optimiser on problems whose answer is known by hand (T520, T970).

A heater sets the outlet temperature and pressure, and formulas turn them into x = (T - 300) / 40 and
y = P / 1 bar - 1, both between 0 and 1, so every problem of a textbook can be put on a solved flowsheet.
"""

from __future__ import annotations

import math

import pytest

pytest.importorskip("thermo")

from test_optimize import HEATER_P, HEATER_T, T_OUT, detail, heater_doc, ok, q, ref, study  # noqa: E402

X, Y = "((T-300)/40)", "(P/100000-1)"
INPUTS = [{"variable": HEATER_T, "lower": 300, "upper": 340}, {"variable": HEATER_P, "lower": 1e5, "upper": 2e5}]


def formula(name, text):
    both = {"T": T_OUT, "P": ref("stream", "S2", "pressure")}
    text = text.replace("x", X).replace("y", Y)
    return {"id": name, "expression": text, "variables": {k: v for k, v in both.items() if f"({k}" in text}}


def solve(objective, *limits, n=2, goal="minimize"):
    """`limits`: (expression, lower, upper)."""
    formulas = [formula("f", objective)] + [formula(f"g{k}", text) for k, (text, _, _) in enumerate(limits)]
    constraints = [{"observe": ref("formula", f"g{k}"), **({"lower": a} if a is not None else {}), **({"upper": b} if b is not None else {})}
                   for k, (_, a, b) in enumerate(limits)]
    return study(heater_doc({"temperature": q(310, "K"), "pressure": q(110000, "Pa")}), formulas=formulas,
                 optimize={"goal": goal, "objective": ref("formula", "f"), "variables": INPUTS[:n], "constraints": constraints})


def answer(result):
    found = ok(result)["optimum"]
    scaled = [(v["value"]["value"] - low) / width for v, (low, width) in zip(found["variables"], ((300, 40), (1e5, 1e5)))]
    return found["objective"]["value"], scaled, found


@pytest.mark.parametrize("size", [1e-6, 1.0, 1e6])
def test_the_size_of_the_objective_does_not_matter(size):
    _, point, _ = answer(solve(f"{size}*((x-0.3)**2+(y-0.7)**2)"))
    assert point == pytest.approx([0.3, 0.7], abs=1e-4)


@pytest.mark.parametrize("a, b, radius", [(0.13, 0.87, 0.05), (0.93, 0.04, 0.02)])
def test_a_small_allowed_region_is_found(a, b, radius):
    """min x + y inside a circle: a + b - radius sqrt(2). The circles cover 0.8 and 0.1 % of the search area."""
    value, _, found = answer(solve("x+y", (f"(x-{a})**2+(y-{b})**2", None, radius**2)))
    assert value == pytest.approx(a + b - radius * math.sqrt(2), abs=2e-4) and found["active_constraints"] == 1


def test_two_sides_almost_an_equation():
    """min x² + y² on the line x + 2 y = 1: the foot of the perpendicular (0.2, 0.4), distance² 0.2."""
    value, point, _ = answer(solve("x**2+y**2", ("x+2*y", 0.999999, 1.000001)))
    assert value == pytest.approx(0.2, abs=1e-5) and point == pytest.approx([0.2, 0.4], abs=2e-3)


def test_a_curved_valley():
    """Rosenbrock's function with its lowest point 0 at (0.6, 0.36). The search along straight lines stopped at 0.0046."""
    value, point, _ = answer(solve("100*(y-x**2)**2+(0.6-x)**2"))
    assert 0 <= value < 5e-4 and point == pytest.approx([0.6, 0.36], abs=0.03)


def test_the_deeper_of_two_valleys():
    """50 (x-0.2)² (x-0.8)² - 0.1 x has a valley at each side; the slope makes the right one deeper."""
    value, [x], _ = answer(solve("(x-0.2)**2*(x-0.8)**2*50-0.1*x", n=1))
    slope = 100 * (x - 0.2) * (x - 0.8) * (2 * x - 1) - 0.1
    assert x > 0.8 and slope == pytest.approx(0, abs=0.01) and value < -0.08


def test_a_narrow_window_for_one_input():
    _, [x], _ = answer(solve("x", ("(x-0.5371)**2", None, 1e-6), n=1, goal="maximize"))
    assert x == pytest.approx(0.5381, abs=1e-5)


def test_limits_that_cannot_be_met_say_what_is_missing():
    """x + y is 2 at most: 2.5 is out of reach by 0.5 and the point that comes closest is the corner."""
    text = detail(solve("x", ("x+y", 2.5, None)))
    assert "no point within the bounds meets the constraints" in text and "g0 must be above 2.5 and misses it by 0.5" in text


def test_limits_that_exclude_each_other():
    """Each can be met alone, x + y ≥ 1.2 and x + y ≤ 0.8 together cannot: at best both miss by the same share."""
    text = detail(solve("x", ("x+y", 1.2, None), ("x+y", None, 0.8)))
    assert "meets the constraints" in text and "misses it by" in text


def test_a_limit_of_zero_and_a_steep_constraint():
    """The limit 0 has no size of its own, and the constraint changes by a million over the range."""
    value, [x], _ = answer(solve("0-x", ("1000000*(x-0.5)", None, 0.0), n=1))
    assert x == pytest.approx(0.5, abs=1e-6) and value == pytest.approx(-0.5, abs=1e-6)
