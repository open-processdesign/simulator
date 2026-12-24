"""Derivatives of a flash without repeating it (T512).

At equilibrium the amounts n_ki of the components in the phases k and the temperature satisfy

    ln x_1i + ln φ_1i − ln x_ki − ln φ_ki = 0     for every further phase k
    Σ_k n_ki − f_i = 0
    one specification: T, the enthalpy Σ_k n_k h_k, or the amount of vapour as a share of the feed

The implicit function theorem gives how the solution moves with the feed f, the pressure and the specified
value: one linear system instead of one flash per input. The phases that are present are taken as fixed, so at a
bubble or dew point the derivatives hold on the side of the given state only.

ln φ and the enthalpy are differentiated by `thermo` where it has the derivatives (cubic equations of state), and
by central differences of the single phase elsewhere. Either way no flash is repeated, and no flash tolerance enters.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np

_TRACE = 1e-290
_ABSENT = 1e-15


def _differences(phase: Any, n: int) -> tuple[Any, Any, Any, Any, Any, Any]:
    """d ln φ and d(n h) to T, P and mole numbers, for one mole of the phase."""
    T, P, zs = phase.T, phase.P, np.array(phase.zs, dtype=float)

    def at(T: float, P: float, amounts: Any) -> tuple[Any, float]:
        total = float(amounts.sum())
        moved = phase.to(T=T, P=P, zs=[float(v) for v in amounts / total])
        return np.array(moved.lnphis(), dtype=float), total * float(moved.H())

    def central(step: float, move: Any) -> tuple[Any, float]:
        (a, ha), (b, hb) = move(step), move(-step)
        return (a - b) / (2 * step), (hb - ha) / (-2 * step)

    dT = central(1e-4 * T, lambda h: at(T + h, P, zs))
    dP = central(1e-4 * P, lambda h: at(T, P + h, zs))
    dn_phi, dn_h = np.zeros((n, n)), np.zeros(n)
    for j in range(n):
        h = 1e-5 if zs[j] > 2e-5 else 0.0
        if h:
            dn_phi[:, j], dn_h[j] = central(h, lambda s, j=j: at(T, P, zs + s * np.eye(n)[j]))
        else:  # no negative amounts: one-sided, second order
            e = np.eye(n)[j]
            (p0, h0), (p1, h1), (p2, h2) = (at(T, P, zs + s * e) for s in (0.0, 1e-5, 2e-5))
            dn_phi[:, j], dn_h[j] = (4 * p1 - p2 - 3 * p0) / 2e-5, (4 * h1 - h2 - 3 * h0) / 2e-5
    return dT[0], dP[0], dn_phi, dT[1], dP[1], dn_h


def _with_traces(phase: Any) -> Any:
    """`thermo` has no fugacity coefficient for an absent component; a trace of it has the right one."""
    if min(phase.zs) > 0.0:
        return phase
    zs = [max(float(z), _ABSENT) for z in phase.zs]
    return phase.to(T=phase.T, P=phase.P, zs=[z / math.fsum(zs) for z in zs])


def phase_derivatives(phase: Any) -> tuple[Any, Any, Any, Any, Any, Any]:
    n = len(phase.zs)
    phase = _with_traces(phase)
    try:
        values = (phase.dlnphis_dT(), phase.dlnphis_dP(), phase.dlnphis_dns(), phase.Cp(), phase.dH_dP(), phase.dnH_dns())
        found = tuple(np.array(v, dtype=float) for v in values)
        if found[2].shape == (n, n) and all(np.all(np.isfinite(v)) for v in found):
            return found  # type: ignore[return-value]
    except Exception:  # noqa: BLE001 — this phase has no derivatives of its own
        pass
    return _differences(phase, n)


@dataclass
class Moved:
    """Derivatives, one column per input: the feed flows f_1…f_n, P and the specified value.

    `amounts[k]` belongs to the component flows of phase k, `enthalpy[k]` to its enthalpy flow."""

    T: Any
    amounts: Any
    enthalpy: Any


def flash_derivatives(phases: list[Any], betas: list[float], feed: Any, spec: str) -> Moved:
    """`feed` holds the component flows, `phases` and `betas` the solved flash, vapour first. `spec` is "T", "H"
    (the enthalpy flow) or "VF"."""
    feed = np.asarray(feed, dtype=float)
    n, m, F = len(feed), len(phases), float(feed.sum())
    present = feed > 0
    size = n * m + 1  # n_ki, T
    A, B = np.zeros((size, size)), np.zeros((size, n + 2))
    x = np.array([p.zs for p in phases], dtype=float)
    N = np.array(betas, dtype=float) * F
    parts = [phase_derivatives(p) for p in phases]
    ln_phi = [_with_traces(p).lnphis() for p in phases] if m > 1 and not present.all() else []
    slopes = []
    for k, (phi_T, phi_P, phi_n, *_) in enumerate(parts):
        # ln(x_i φ_i) of phase k to its own amounts (N_k moles), to T and to P
        own = (np.diag(1.0 / np.maximum(x[k], _TRACE)) - 1.0 + phi_n) / N[k]
        slopes.append((own, phi_T, phi_P))
    row = 0
    for i in range(n):
        for k in range(1, m):
            if present[i] and x[0][i] > _TRACE and x[k][i] > _TRACE:
                A[row, :n], A[row, n * k:n * (k + 1)] = slopes[0][0][i], -slopes[k][0][i]
                A[row, -1] = slopes[0][1][i] - slopes[k][1][i]
                B[row, n] = -(slopes[0][2][i] - slopes[k][2][i])
                scale = np.abs(A[row]).max()  # traces make rows of very different size
                A[row], B[row] = A[row] / scale, B[row] / scale
            elif not present[i]:
                # The first of it spreads with equal fugacities at infinite dilution; no φ changes with an amount of zero.
                logs = ln_phi[0][i] - ln_phi[k][i] + math.log(N[k] / N[0])
                A[row, i], A[row, n * k + i] = (1.0, -math.exp(-logs)) if logs > 0 else (math.exp(logs), -1.0)
            else:  # in one phase only
                holder = max(range(m), key=lambda j: x[j][i])
                A[row, n * (k - 1 if k <= holder else k) + i] = 1.0
            row += 1
        A[row, [n * k + i for k in range(m)]] = 1.0
        B[row, i] = 1.0
        row += 1
    if spec == "T":
        A[row, -1], B[row, n + 1] = 1.0, 1.0
    elif spec == "H":
        for k, (*_, h_T, h_P, h_n) in enumerate(parts):
            A[row, n * k:n * (k + 1)] = h_n
            A[row, -1] += N[k] * h_T
            B[row, n] -= N[k] * h_P
        B[row, n + 1] = 1.0
    elif spec == "VF":
        A[row, :n] = 1.0
        B[row, :n], B[row, n + 1] = N[0] / F, F
    else:
        raise ValueError(f"unknown specification {spec}")
    columns = np.abs(A).max(axis=0)
    columns[columns == 0] = 1.0
    A = A / columns
    A[row], B[row] = A[row] / np.abs(A[row]).max(), B[row] / np.abs(A[row]).max()
    moved = np.linalg.solve(A, B) / columns[:, None]
    amounts = moved[:-1].reshape(m, n, n + 2)
    dT = moved[-1]
    pressure = np.eye(n + 2)[n]
    enthalpy = np.array([part[5] @ amounts[k] + N[k] * (part[3] * dT + part[4] * pressure) for k, part in enumerate(parts)])
    if not (np.all(np.isfinite(amounts)) and math.isfinite(float(np.sum(enthalpy)))):
        raise ValueError("the derivatives of this flash do not exist")
    return Moved(dT, amounts, enthalpy)


__all__ = ["Moved", "flash_derivatives", "phase_derivatives"]
