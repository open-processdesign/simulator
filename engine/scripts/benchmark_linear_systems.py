"""Time of the sparse and the dense solution against the size of the system (T287).

The matrices have the block tridiagonal pattern of a stage column: `components + 2` equations per
stage that see their own stage and its neighbours, the shape flowsheet Jacobians have as well.

A second table solves the balances of the coupled plants of `large_flowsheets.py` (T513) while the plant grows
and while its recycles approach total reflux, which makes the system stiff: the condition number rises.

    python engine/scripts/benchmark_linear_systems.py [--markdown]
"""

from __future__ import annotations

import json
import sys
import time

import numpy as np
from scipy.sparse import bmat

from large_flowsheets import balances
from opd_engine.linear_systems import solve

SIZES = (10, 20, 40, 80, 160, 320, 640)  # stages
BLOCK = 6  # four components, temperature and flow
DENSE_LIMIT = 2000


def column_like(stages: int, block: int = BLOCK, seed: int = 1):
    """A reproducible, well conditioned block tridiagonal matrix."""
    rng = np.random.default_rng(seed)
    parts = [[None] * stages for _ in range(stages)]
    for k in range(stages):
        parts[k][k] = rng.normal(size=(block, block)) + 4 * block * np.eye(block)
        if k:
            parts[k][k - 1] = -np.diag(rng.uniform(1, 5, block))
        if k + 1 < stages:
            parts[k][k + 1] = -np.diag(rng.uniform(1, 5, block))
    return bmat(parts, format="csc")


def measure(sizes=SIZES, repeats: int = 3) -> list[dict]:
    rows = []
    for stages in sizes:
        A = column_like(stages)
        n = A.shape[0]
        exact = np.linspace(-1, 1, n)
        b = A @ exact
        row = {"stages": stages, "unknowns": n, "nonzeros": int(A.nnz)}
        for method in ("sparse", "dense"):
            if method == "dense" and n > DENSE_LIMIT:
                row[method], row[f"{method}_error"] = None, None
                continue
            times = []
            for _ in range(repeats):
                start = time.perf_counter()
                x = solve(A, b, method)
                times.append(time.perf_counter() - start)
            row[method], row[f"{method}_error"] = min(times), float(np.abs(x - exact).max())
        rows.append(row)
    return rows


def measure_plants(sections=(5, 20, 100, 500, 2500), recycles=(0.5, 0.79, 0.7999), repeats: int = 3) -> list[dict]:
    """Balances of plants. `recycles` is the share of the gas that returns to its own section; with the
    0.2 that go back to the section before, 0.8 would leave no way out for the light components."""
    rows = []
    for inner in recycles:
        for n in sections:
            A, _ = balances(n, inner=inner)
            size = A.shape[0]
            exact = np.linspace(1, 2, size)
            b = A @ exact
            row = {"units": 10 * n - 2, "recycle": inner, "unknowns": size, "nonzeros": int(A.nnz),
                   "condition": float(np.linalg.cond(A.toarray())) if size <= DENSE_LIMIT else None}
            for method in ("sparse", "dense"):
                if method == "dense" and size > DENSE_LIMIT:
                    row[method], row[f"{method}_error"] = None, None
                    continue
                times = []
                for _ in range(repeats):
                    start = time.perf_counter()
                    x = solve(A, b, method)
                    times.append(time.perf_counter() - start)
                row[method], row[f"{method}_error"] = min(times), float(np.abs(x / exact - 1).max())
            rows.append(row)
    return rows


def main() -> None:
    rows, plants = measure(), measure_plants()
    if "--markdown" not in sys.argv:
        print(json.dumps({"columns": rows, "plants": plants}, indent=2))
        return
    ms = lambda v: "–" if v is None else f"{1000 * v:.2f}"
    print("| Stages | Unknowns | Non-zeros | Sparse [ms] | Dense [ms] | Largest error |")
    print("|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['stages']} | {r['unknowns']} | {r['nonzeros']} | {ms(r['sparse'])} | {ms(r['dense'])} | {r['sparse_error']:.1e} |")
    print("\n| Units | Own recycle | Unknowns | Condition number | Sparse [ms] | Dense [ms] | Largest relative error |")
    print("|---|---|---|---|---|---|---|")
    for r in plants:
        condition = "–" if r["condition"] is None else f"{r['condition']:.0f}"
        print(f"| {r['units']} | {r['recycle']} | {r['unknowns']} | {condition} | {ms(r['sparse'])} | {ms(r['dense'])} | {r['sparse_error']:.1e} |")


if __name__ == "__main__":
    main()
