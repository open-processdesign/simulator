"""McCabe–Thiele construction (T144A)."""

import math

import pytest

pytest.importorskip("thermo")

from test_distillation_column import column_doc, q

from opd_engine.mccabe import construct
from opd_engine.runtime import diagram, simulate

ALPHA = 2.5


def constant_alpha(x):
    return ALPHA * x / (1 + (ALPHA - 1) * x)


@pytest.mark.parametrize("quality", [1.0, 0.0, 0.5, 1.2])
def test_minimum_reflux_and_stages_for_constant_relative_volatility(quality):
    xD, xB, zF = 0.95, 0.05, 0.45
    c = construct(constant_alpha, xD, xB, zF, quality, 3.0)
    # Pinch: the equilibrium curve crosses the q-line at x; R_min follows from the slope to x_D.
    lo, hi = 0.0, 1.0
    for _ in range(100):
        x = 0.5 * (lo + hi)
        lo, hi = (x, hi) if quality * x - (quality - 1) * constant_alpha(x) < zF else (lo, x)
    slope = (xD - constant_alpha(x)) / (xD - x)
    assert c["minimum_reflux"] == pytest.approx(slope / (1 - slope), rel=1e-4)
    fenske = math.log(xD / (1 - xD) * (1 - xB) / xB) / math.log(ALPHA)
    assert math.ceil(c["minimum_stages"]) == math.ceil(fenske)
    assert c["steps"][1] > c["minimum_stages"]


def test_no_steps_below_the_minimum_reflux():
    c = construct(constant_alpha, 0.95, 0.05, 0.45, 1.0, 1.0)
    assert c["minimum_reflux"] > 1.0 and c["steps"] is None


def solved(**kwargs):
    out = simulate(column_doc(**kwargs))
    assert out["converged"], out["issues"]
    return out["document"]


def test_construction_agrees_with_the_rigorous_column():
    # Benzene–toluene is close to constant molar overflow. Stage 1 is the total condenser.
    N, feed_stage = 14, 7
    doc = solved(N=N, feed_stage=feed_stage)
    unit = next(u["id"] for u in doc["units"] if u["type"] == "distillation_column")
    r = diagram(doc, {"type": "mccabe_thiele", "unit": unit})
    assert r["ok"], r["issues"]
    values = {k: v["value"] for k, v in r["values"].items()}
    assert r["light"] == "benzene"
    assert values["stages"] == pytest.approx(N - 1, abs=1.0)
    assert values["feed_stage"] == pytest.approx(feed_stage - 1, abs=2)
    assert values["minimum_reflux_ratio"] < values["reflux_ratio"]
    xs, ys = (r["columns"][k]["values"] for k in ("step_x", "step_y"))
    assert xs[0] == ys[0] == pytest.approx(values["distillate_fraction"])
    assert xs[-1] <= values["bottoms_fraction"]
    # The rigorous stages lie on the same equilibrium curve.
    curve = r["columns"]["y"]["values"]
    for x, y in list(zip(r["columns"]["column_x"]["values"], r["columns"]["column_y"]["values"]))[1:]:
        k = min(int(x * 100), 99)
        assert curve[k] - 2e-3 <= y <= curve[k + 1] + 2e-3


def test_errors():
    doc = column_doc()
    unit = next(u["id"] for u in doc["units"] if u["type"] == "distillation_column")
    code = lambda d, u: diagram(d, {"type": "mccabe_thiele", "unit": u})["issues"][0]["code"]
    assert code(doc, unit) == "mccabe_not_solved"
    assert code(doc, doc["streams"][0]["from"]["unit"]) == "mccabe_needs_column"
