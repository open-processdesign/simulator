"""Linear systems of flowsheet size: sparse or dense, scaled, with a check of the structure (T287).

`solve(A, b)` scales rows and columns to a largest entry of one, factorises with SuperLU (sparse,
column order COLAMD) or LAPACK (dense, for small or full matrices), and refines the answer once with
its own residual. Both come with scipy, also in the browser.

Before that, `structure(A)` finds a maximum matching of equations and unknowns. When it is not
complete, no numbers can make the system solvable; the Dulmage–Mendelsohn sets reached from the
unmatched rows and columns name the equations that are too many and the unknowns that are not fixed
(Pothen and Fan, ACM Trans. Math. Softw. 16 (1990) 303).

`engine/scripts/benchmark_linear_systems.py` measures both ways on column-like systems.
"""

from __future__ import annotations

from typing import Any

# Below this size, or above this share of non-zeros, LAPACK is faster (see the benchmark script).
DENSE_SIZE = 120
DENSE_SHARE = 0.25


class SingularSystem(ValueError):
    """No unique solution. `equations` and `unknowns` are indices, empty if the cause is numerical."""

    def __init__(self, equations: list[int], unknowns: list[int]) -> None:
        super().__init__("the linear system is singular")
        self.equations = equations
        self.unknowns = unknowns


def structure(A: Any) -> dict[str, Any]:
    """Structural rank, equations of the overdetermined part and unknowns of the underdetermined part."""
    import numpy as np
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import maximum_bipartite_matching

    A = csr_matrix(A)
    A.eliminate_zeros()
    n, m = A.shape
    row_of = maximum_bipartite_matching(A, perm_type="row")  # for each column its row, or -1
    column_of = np.full(n, -1)
    for column, row in enumerate(row_of):
        if row >= 0:
            column_of[row] = column
    by_column = A.tocsc()

    def reach(start: list[int], neighbours: Any, back: Any) -> list[int]:
        """Alternating paths: over any entry out, over a matched entry back."""
        seen, queue = set(start), list(start)
        while queue:
            k = queue.pop()
            for other in neighbours(k):
                partner = int(back[other])
                if partner >= 0 and partner not in seen:
                    seen.add(partner)
                    queue.append(partner)
        return sorted(seen)

    rows = reach([i for i in range(n) if column_of[i] < 0], lambda i: A.indices[A.indptr[i]:A.indptr[i + 1]], row_of)
    columns = reach([j for j in range(m) if row_of[j] < 0], lambda j: by_column.indices[by_column.indptr[j]:by_column.indptr[j + 1]], column_of)
    return {"rank": int((row_of >= 0).sum()), "equations": rows, "unknowns": columns}


def solve(A: Any, b: Any, method: str = "auto") -> Any:
    """x with A x = b. `method`: "auto", "sparse" or "dense". Raises SingularSystem."""
    import warnings

    import numpy as np
    from scipy.linalg import LinAlgWarning, lu_factor, lu_solve
    from scipy.sparse import csc_matrix, diags
    from scipy.sparse.linalg import MatrixRankWarning, splu

    if method not in ("auto", "sparse", "dense"):
        raise ValueError(f"unknown method {method!r}")
    A = csc_matrix(A, dtype=float)
    b = np.asarray(b, dtype=float)
    n, m = A.shape
    if n != m or b.shape != (n,):
        raise ValueError("A must be square and b must fit it")
    if not (np.isfinite(A.data).all() and np.isfinite(b).all()):
        raise ValueError("the system holds values that are not finite")
    found = structure(A)
    if found["rank"] < n:
        raise SingularSystem(found["equations"], found["unknowns"])
    r = 1.0 / np.maximum(abs(A).max(axis=1).toarray().ravel(), 1e-300)
    scaled = csc_matrix(diags(r) @ A)
    c = 1.0 / np.maximum(abs(scaled).max(axis=0).toarray().ravel(), 1e-300)
    scaled = csc_matrix(scaled @ diags(c))
    dense = method == "dense" or (method == "auto" and (n <= DENSE_SIZE or scaled.nnz > DENSE_SHARE * n * n))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", MatrixRankWarning)
        warnings.simplefilter("ignore", LinAlgWarning)
        if dense:
            full = scaled.toarray()
            factors = lu_factor(full, check_finite=False)
            pivots = np.abs(np.diag(factors[0]))
            back = lambda v: lu_solve(factors, v, check_finite=False)
        else:
            try:
                lu = splu(scaled)
            except RuntimeError as exc:  # "Factor is exactly singular"
                raise SingularSystem([], []) from exc
            pivots = np.abs(lu.U.diagonal())
            back = lu.solve
    if n and pivots.min() <= 1e-15 * n * pivots.max():
        raise SingularSystem([], [])
    y = back(r * b)
    y = y + back(r * b - scaled @ y)
    if not np.isfinite(y).all():
        raise SingularSystem([], [])
    return c * y
