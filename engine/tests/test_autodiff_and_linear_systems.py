"""Automatic differentiation with derivative checks (T288) and sparse linear systems (T287)."""

from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy.sparse import csc_matrix, eye

from opd_engine import autodiff as ad
from opd_engine.linear_systems import SingularSystem, solve, structure

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.append(str(SCRIPTS))  # the scripts use each other
spec = importlib.util.spec_from_file_location("benchmark", SCRIPTS / "benchmark_linear_systems.py")
benchmark = importlib.util.module_from_spec(spec)
spec.loader.exec_module(benchmark)


def test_rules_by_hand():
    x, y = 1.7, 0.6
    values, J = ad.jacobian(lambda v: [v[0] * v[1], v[0] / v[1], v[0] ** 3, 2 ** v[1], v[0] ** v[1], 5 - v[0], 1 / v[1], 3.0], [x, y])
    assert values == pytest.approx([x * y, x / y, x**3, 2**y, x**y, 5 - x, 1 / y, 3.0])
    expected = [[y, x], [1 / y, -x / y**2], [3 * x**2, 0], [0, 2**y * math.log(2)], [y * x ** (y - 1), x**y * math.log(x)], [-1, 0], [0, -1 / y**2], [0, 0]]
    assert J.toarray() == pytest.approx(np.array(expected), rel=1e-14)


@pytest.mark.parametrize("name", ["exp", "log", "sqrt", "sin", "cos", "tanh"])
def test_functions_against_differences(name):
    f = getattr(ad, name)
    assert f(0.8) == getattr(math, name)(0.8)
    assert ad.check(lambda v: [f(v[0] * v[1])], [0.4, 1.9], tolerance=1e-9)["ok"]


def antoine(v):
    """Isothermal flash of three components with Antoine pressures: a small process model."""
    A, B, C, z = (6.87987, 6.95087, 6.99891), (1196.76, 1342.31, 1453.43), (219.161, 219.187, 215.307), (0.3, 0.3, 0.4)
    T, share, *x = v
    K = [ad.exp((a - b / (T + c)) * math.log(10)) / 760 for a, b, c in zip(A, B, C)]
    return [x_i * (1 + share * (k - 1)) - z_i for x_i, k, z_i in zip(x, K, z)] + [sum(k * x_i for k, x_i in zip(K, x)) - sum(x), sum(x) - 1]


def test_a_process_model_and_a_wrong_derivative():
    x = [100.0, 0.4, 0.2, 0.3, 0.5]
    assert ad.check(antoine, x, tolerance=1e-8)["ok"]
    J = ad.jacobian(antoine, x)[1].toarray()
    J[3, 0] *= 1.01
    report = ad.check(antoine, x, J)
    assert not report["ok"] and (report["wrong"][0]["row"], report["wrong"][0]["column"]) == (3, 0)
    assert report["error"] == pytest.approx(0.01 * abs(J[3, 0]) * 100 / 1.01 / max(abs(J[3] * [100, 1, 1, 1, 1])), rel=0.1)


def test_newton_with_exact_derivatives_solves_the_flash():
    def fixed_share(v):  # the closure sum(x) = 1 follows from the other four equations
        return antoine([v[0], 0.4, *v[1:]])[:4]

    x = [100.0, 0.2, 0.3, 0.5]
    for _ in range(12):
        r, J = ad.jacobian(fixed_share, x)
        x = [a - d for a, d in zip(x, solve(J, r))]
    assert max(map(abs, antoine([x[0], 0.4, *x[1:]]))) < 1e-12 and 80 < x[0] < 138
    with pytest.raises(SingularSystem):  # with the share free the equations depend on each other
        solve(ad.jacobian(antoine, [x[0], 0.4, *x[1:]])[1], [0.0] * 5)


def test_gradients_stay_sparse_and_kinks_show():
    n = 2000
    _, J = ad.jacobian(lambda v: [v[k] * v[k + 1] for k in range(n - 1)], [1.0] * n)
    assert J.nnz == 2 * (n - 1)
    assert not ad.check(lambda v: [abs(v[0])], [0.0])["ok"]
    with pytest.raises(TypeError):
        math.exp(ad.Dual(1.0, {0: 1.0}))  # would drop the derivative without a word


@pytest.mark.parametrize("method", ["auto", "sparse", "dense"])
def test_solution_of_badly_scaled_systems(method):
    rng = np.random.default_rng(4)
    A = benchmark.column_like(40)
    n = A.shape[0]
    rows, columns = 10.0 ** rng.uniform(-8, 8, n), 10.0 ** rng.uniform(-6, 6, n)
    x = rng.normal(size=n) / columns
    scaled = csc_matrix(A.multiply(rows[:, None]).multiply(columns[None, :]))
    assert solve(scaled, scaled @ x, method) == pytest.approx(x, rel=1e-9)


def test_structure_names_equations_and_unknowns():
    #  x0 alone is set twice (rows 0 and 1); x2 and x3 share the one equation 3.
    A = csc_matrix(np.array([[1.0, 0, 0, 0], [2.0, 0, 0, 0], [0, 1.0, 0, 0], [0, 0, 1.0, 1.0]]))
    assert structure(A) == {"rank": 3, "equations": [0, 1], "unknowns": [2, 3]}
    with pytest.raises(SingularSystem) as error:
        solve(A, [1, 2, 3, 4])
    assert (error.value.equations, error.value.unknowns) == ([0, 1], [2, 3])


@pytest.mark.parametrize("method", ["sparse", "dense"])
def test_numerically_singular_and_bad_input(method):
    with pytest.raises(SingularSystem) as error:
        solve(np.array([[1.0, 2.0], [2.0, 4.0]]), [1.0, 2.0], method)
    assert error.value.equations == []
    for A, b in ((np.ones((2, 3)), [1, 1]), (np.eye(2), [1, 1, 1]), (np.eye(2), [1, math.nan]), (np.array([[math.inf, 0], [0, 1]]), [1, 1])):
        with pytest.raises(ValueError):
            solve(A, b, method)
    with pytest.raises(ValueError):
        solve(eye(2), [1, 1], "magic")


def test_benchmark_runs_and_both_ways_agree():
    rows = benchmark.measure(sizes=(10, 60), repeats=1)
    assert [r["unknowns"] for r in rows] == [60, 360]
    assert all(r["sparse_error"] < 1e-10 and r["dense_error"] < 1e-10 for r in rows)


def test_balances_of_growing_plants_stay_exact_and_sparse():
    """T513: the matrix grows with the plant, its non-zeros per unknown do not, and neither does the error."""
    rows = benchmark.measure_plants(sections=(5, 100, 2500), recycles=(0.5, 0.7999), repeats=1)
    assert [r["unknowns"] for r in rows] == [20, 400, 10_000] * 2
    assert all(r["nonzeros"] < 10 * r["unknowns"] for r in rows)
    assert all(r["sparse_error"] < 1e-12 and (r["dense_error"] or 0.0) < 1e-12 for r in rows)
    stiff = [r["condition"] for r in rows if r["unknowns"] == 400]
    assert stiff[1] > 20 * stiff[0]  # the recycles really make it harder


def test_a_plant_without_a_way_out_has_no_solution():
    """Everything that enters comes back: hydrogen, which leaves with neither gas nor liquid, cannot be balanced."""
    from scipy.sparse import identity, kron
    closed = identity(8) - kron(csc_matrix([[0.0, 1.0], [1.0, 0.0]]), eye(4))
    with pytest.raises(SingularSystem):
        solve(closed.tocsc(), np.ones(8))
