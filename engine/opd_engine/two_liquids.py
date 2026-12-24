"""Split of one liquid into two at a given temperature and pressure, for the stages of a column (T395).

- Stability: tangent-plane test of Michelsen (Fluid Phase Equilib. 9 (1982) 1), started from each nearly pure component. A liquid is
  unstable if some composition w has Σ exp(ln φ_i(z) + ln z_i − ln φ_i(w)) > 1.
- Split: x'_i φ'_i = x''_i φ''_i for every component. Successive substitution comes close, Newton's method finishes.

`split` works with any function ln φ(x), so tests can use equations of their own.
"""

from __future__ import annotations

from typing import Any, Callable

import numpy as np

_SAME = 1e-4  # compositions closer than this are one phase
LnPhi = Callable[[Any], Any]


def unstable(ln_phi: LnPhi, z: Any) -> Any:
    """The composition of a second liquid that lowers the Gibbs energy of the liquid z, or None if z is stable."""
    level, best, found = ln_phi(z) + np.log(z), 1e-9, None
    for k in range(len(z)):
        w = 0.02 * z
        w[k] += 0.98
        for _ in range(100):
            new = np.exp(np.clip(level - ln_phi(w), -300, 300))
            total = new.sum()
            new /= total
            moved = np.abs(new - w).max()
            w = np.maximum(new, 1e-300)
            if moved < 1e-8 or np.abs(w - z).max() < _SAME:
                break
        if total - 1 > best and np.abs(w - z).max() >= _SAME:
            best, found = total - 1, w
    return found


def _shares(z: Any, K: Any) -> float:
    """Share of the second liquid from Σ z (K − 1)/(1 + β (K − 1)) = 0; below 0 or above 1 if only one liquid is left."""
    d = K - 1
    if z @ d <= 0:
        return 0.0
    if (z / K) @ d >= 0:
        return 1.0
    low, high = 0.0, 1.0
    for _ in range(60):
        beta = 0.5 * (low + high)
        low, high = (beta, high) if (z * d / (1 + beta * d)).sum() > 0 else (low, beta)
    return 0.5 * (low + high)


def _refine(ln_phi: LnPhi, z: Any, second: Any) -> Any:
    """Newton's method for the amounts of the second liquid per mole of z; None if it does not arrive at two liquids."""
    c, eye = len(z), np.eye(len(z))

    def gap(n: Any) -> tuple[Any, float]:
        a, b = n / n.sum(), (z - n) / (1 - n.sum())
        return np.log(a) + ln_phi(a) - np.log(b) - ln_phi(b), float(n.sum())

    def slopes(x: Any, total: float) -> Any:
        """Derivatives of ln x + ln φ by the amounts of a phase."""
        base, out = ln_phi(x), np.empty((c, c))
        for k in range(c):
            step = 1e-6
            moved = (x + step * eye[k]) / (1 + step)
            out[:, k] = (ln_phi(moved) - base) / step
        return (out + np.diag(1 / x) - 1) / total

    n, J, before = second, None, np.inf
    g, share = gap(n)
    for _ in range(40):
        error = np.abs(g).max()
        if error < 1e-11:
            break
        if J is None or error > 0.1 * before:  # the last Jacobian serves again as long as the error falls quickly
            J = slopes(n / share, share) + slopes((z - n) / (1 - share), 1 - share)
        before = error
        step = np.linalg.solve(J, -g)
        with np.errstate(divide="ignore"):
            t = min(1.0, *(0.9 / np.maximum(np.maximum(-step / n, step / (z - n)), 1e-300)))
        n = n + t * step
        g, share = gap(n)
        if np.abs(n / share - (z - n) / (1 - share)).max() < _SAME:
            return None
    else:
        if not np.abs(g).max() < 1e-8:
            return None
    return n


def _substitute(ln_phi: LnPhi, z: Any, first: Any, second: Any) -> Any:
    """Amounts of the second liquid after successive substitution from two trial compositions."""
    for _ in range(200):
        K = np.exp(np.clip(ln_phi(first) - ln_phi(second), -300, 300))
        beta = _shares(z, K)
        if not 0 < beta < 1:
            raise ArithmeticError("one liquid")
        a = z / (1 + beta * (K - 1))
        b = K * a
        moved = max(np.abs(a / a.sum() - first).max(), np.abs(b / b.sum() - second).max())
        first, second = a / a.sum(), b / b.sum()
        if np.abs(first - second).max() < _SAME:
            raise ArithmeticError("one liquid")
        if moved < 1e-3:
            break
    return beta * second


def split(ln_phi: LnPhi, z: Any, near: Any = None) -> Any:
    """(share of the second liquid, x', x'') of the liquid z, or None if it stays one liquid. `near`: (x', x'') of a neighbour."""
    z = np.maximum(np.asarray(z, float), 1e-14)
    z = z / z.sum()
    for pair in (near, None) if near is not None else (None,):
        if pair is None:
            w = unstable(ln_phi, z)
            if w is None:
                return None
            pair = z, w
        try:
            n = _refine(ln_phi, z, _substitute(ln_phi, z, *pair))
        except (ArithmeticError, np.linalg.LinAlgError):
            continue
        if n is not None:
            return float(n.sum()), (z - n) / (1 - n.sum()), n / n.sum()
    return None
