"""Rigorous equilibrium-stage distillation column (T15).

Bubble-point (BP) method of Wang and Henke, *Hydrocarbon Processing* 45(8):155 (1966), as
presented in Seader, Henley & Roper, *Separation Process Principles*, 3rd ed., Wiley (2011),
§10.3. Stage 1 is a total or partial condenser, stage N a partial reboiler; uniform pressure.
Specifications: number of stages, a stage for each feed, reflux ratio L₁/D and distillate rate D.

Each iteration:

1. K_ij from the property package at (T_j, P, x_j, y_j): K = φ_L / φ_V (equation of
   state) or γ·Psat/P (activity model), through `thermo` phase objects.
2. Component balances: one tridiagonal system per component (Thomas algorithm) for the
   liquid compositions, with total flows from the current vapour profile.
3. New stage temperatures from bubble points of the normalised x_j; y_j at the same time.
4. Condenser and reboiler duties and a new vapour profile from the stage energy balances.

For a single feed stage, a θ-method correction (Holland, *Fundamentals and Modeling of Separation
Processes*, Prentice-Hall, 1975) makes the computed distillate match its specification each iteration.
Optional surroundings of the stages (T1554, D1007), all from the same balances: a drum at a lower pressure
than the column, a reflux and distillate below their bubble point, the work of the pump behind the drum in
their enthalpy, and a heat loss U A (T_j − T_ambient) shared equally by the stages between condenser and reboiler.
Converged when the stage temperatures and vapour flows stop changing. (Element-wise
Wegstein acceleration was tried and rejected: it diverged on a non-ideal NRTL column; the
θ-method alone brings high-reflux columns from ~350 to ~15 iterations.)
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from ..liquid_stability import splits
from ..solve_monitor import checkpoint


class ColumnError(Exception):
    """Input that makes the column infeasible or a solver failure; `code` is an issue code."""

    def __init__(self, code: str, **params: Any) -> None:
        super().__init__(code)
        self.code = code
        self.params = params
        self.log: dict[str, Any] | None = None  # that of `ColumnResult`, up to the failure


@dataclass
class ColumnFeed:
    stage: int  # 1-based from the condenser
    flow: float  # mol/s
    composition: list[float]
    enthalpy: float  # J/mol


@dataclass
class ColumnDraw:
    stage: int  # 1-based from the condenser
    flow: float  # mol/s
    vapor: bool


@dataclass
class ColumnResult:
    T: list[float]  # stage temperatures, K (stage 1 = condenser)
    L: list[float]  # liquid leaving each stage, mol/s (L[0] = reflux, L[-1] = bottoms)
    V: list[float]  # vapour leaving each stage, mol/s (V[0] = D for a partial condenser)
    x: list[list[float]]
    y: list[list[float]]
    HL: list[float]  # J/mol
    HV: list[float]
    D: float
    B: float
    Qc: float  # condenser duty, W (negative: heat removed)
    Qr: float  # reboiler duty, W
    iterations: int
    # Starting values, limits and the largest changes of temperature (K) and relative vapour flow of each iteration (T1408).
    log: dict[str, Any] | None = None
    pump_power: float = 0.0  # reflux pump, W
    heat_loss: float = 0.0  # to the surroundings, W


def _thomas(a: list[float], b: list[float], c: list[float], d: list[float]) -> list[float]:
    """Solve a tridiagonal system (a: sub-, b: main, c: super-diagonal)."""
    n = len(b)
    cp, dp = [0.0] * n, [0.0] * n
    cp[0], dp[0] = c[0] / b[0], d[0] / b[0]
    for j in range(1, n):
        m = b[j] - a[j] * cp[j - 1]
        cp[j] = c[j] / m if j < n - 1 else 0.0
        dp[j] = (d[j] - a[j] * dp[j - 1]) / m
    out = [0.0] * n
    out[-1] = dp[-1]
    for j in range(n - 2, -1, -1):
        out[j] = dp[j] - cp[j] * out[j + 1]
    return out


class _RetryCold(ValueError):
    """The provisional stage profile did not pass the full checks."""


def _confirmed_bubble(th: Any, temperature: float, pressure: float,
                      composition: list[float], vapor: list[float]) -> bool:
    state = th.flash_raw(composition, P=pressure, VF=0.0)
    return (len(state.liquids) == 1 and state.gas is not None and state.T == temperature
            and list(state.gas.zs) == vapor and not splits(th.flasher.liquid, temperature, pressure, composition))


def solve_column(th: Any, *args: Any, **kwargs: Any) -> ColumnResult:
    """Solve with provisional bubbles when available, with a cold retry if needed."""
    factory = getattr(th, "column_bubble_candidate", None)
    provisional = factory() if factory is not None else None
    if provisional is not None:
        try:
            return _solve_column(th, *args, **kwargs, provisional=provisional)
        except (ColumnError, _RetryCold):
            pass
    return _solve_column(th, *args, **kwargs)


def _solve_column(th: Any, z: list[float], F: float, H_feed: float, P: float, n_stages: int,
                 feed_stage: int, reflux_ratio: float, D: float, max_iterations: int = 300,
                 tol_T: float = 1e-5, tol_V: float = 1e-7, *, partial_condenser: bool = False,
                 extra_feeds: tuple[ColumnFeed, ...] = (),
                 side_draws: tuple[ColumnDraw, ...] = (),
                 subcooling: float = 0.0, condenser_drop: float = 0.0, reflux_pump: float | None = None,
                 pump_efficiency: float = 0.75, loss: tuple[float, float] | None = None,
                 provisional: Any = None) -> ColumnResult:
    """Solve the column. `th` provides `flasher.liquid`, `flasher.gas` and `flash_raw`."""
    N = n_stages
    nc = len(z)
    p = [P - condenser_drop] + [P] * (N - 1)
    feed = [0.0] * N
    feed_energy = [0.0] * N
    feed_components = [[0.0] * nc for _ in range(N)]
    for inlet in (ColumnFeed(feed_stage, F, z, H_feed), *extra_feeds):
        j = inlet.stage - 1
        feed[j] += inlet.flow
        feed_energy[j] += inlet.flow * inlet.enthalpy
        for i, zi in enumerate(inlet.composition):
            feed_components[j][i] += inlet.flow * zi
    F = sum(feed)
    if not 0 < D < F:
        raise ColumnError("column_distillate_rate", D=D, F=F)
    liquid_draw, vapor_draw = [0.0] * N, [0.0] * N
    for draw in side_draws:
        phase_draw = vapor_draw if draw.vapor else liquid_draw
        phase_draw[draw.stage - 1] += draw.flow
    total_draw = sum(liquid_draw) + sum(vapor_draw)
    B = F - D - total_draw
    if B <= 0:
        raise ColumnError("column_side_draw_rate", draws=total_draw, available=F - D)
    liquid, gas = th.flasher.liquid, th.flasher.gas
    component_totals = [sum(rates) for rates in zip(*feed_components)]
    z = [rate / F for rate in component_totals]
    use_theta = not side_draws and sum(rate > 0 for rate in feed) == 1
    net_feed = [rate - liquid - vapor for rate, liquid, vapor in zip(feed, liquid_draw, vapor_draw)]

    # Initial guess: temperatures between the feed's bubble and dew points, constant molal overflow.
    Tb = th.flash_raw(z, P=P, VF=0.0).T
    Td = th.flash_raw(z, P=P, VF=1.0).T
    T = [Tb - 5 + (Td - Tb + 10) * j / (N - 1) for j in range(N)]
    Lr = reflux_ratio * D
    D_v = D if partial_condenser else 0.0
    D_l = D - D_v
    V = [D_v] + [Lr + D] * (N - 1)
    log = {"start": (T[0], T[-1], Lr + D), "rows": [], "tolerance": (tol_T, tol_V), "limit": max_iterations, "iterations": 0}

    def failed(iterations: int, reason: str, code: str) -> ColumnError:
        error = ColumnError("column_not_converged", iterations=iterations, reason=reason)
        error.log = {**log, "iterations": iterations, "reason": code}
        return error

    x = [list(z) for _ in range(N)]
    y = [list(z) for _ in range(N)]

    def totals(V: list[float]) -> list[float]:
        """Liquid flows from the vapour profile and the overall balance above each stage."""
        L, cum = [0.0] * N, 0.0
        for j in range(N):
            cum += net_feed[j] - (D_l if j == 0 else 0.0)
            L[j] = (V[j + 1] if j + 1 < N else 0.0) + cum - V[0]
        return L

    def bubble(composition: list[float], pressure: float) -> tuple[float, list[float]]:
        if provisional is not None and min(composition) > 0.0:
            try:
                temperature, _, vapor, _, _ = provisional.flash_PVF(pressure, 0.0, composition)
                return temperature, list(vapor.zs)
            except Exception as exc:
                raise _RetryCold from exc
        state = th.flash_raw(composition, P=pressure, VF=0.0)
        return state.T, list(state.gas.zs) if state.gas is not None else list(composition)

    def check_profile() -> None:
        for temperature, pressure, composition, vapor in zip(T, p, x, y):
            checkpoint()
            try:
                agrees = _confirmed_bubble(th, temperature, pressure, composition, vapor)
            except Exception as exc:
                raise _RetryCold from exc
            if not agrees:
                raise _RetryCold

    HL, HV = [0.0] * N, [0.0] * N
    liquid_phases, vapor_phases = [], []
    Qc = Qr = 0.0
    for it in range(1, max_iterations + 1):
        checkpoint()
        L = totals(V)
        if min(L) <= 0 or min(V[1:]) <= 0:
            raise failed(it, "negative flow", "negative_flow")
        # 1. K-values at the current profile.
        if it == 1:
            liquid_phases = [liquid.to(T=T[j], P=p[j], zs=x[j]) for j in range(N)]
            vapor_phases = [gas.to(T=T[j], P=p[j], zs=y[j]) for j in range(N)]
        K = [[math.exp(a - b) for a, b in zip(lp.lnphis(), gp.lnphis())]
             for lp, gp in zip(liquid_phases, vapor_phases)]
        # 2. Component balances (stage j: L_{j-1} x_{j-1} + V_{j+1} y_{j+1} + F z = (L_j + U_j) x_j + V_j y_j).
        xs_new = [[0.0] * nc for _ in range(N)]
        a = [0.0, *L[:-1]]
        for i in range(nc):
            b = [-(L[j] + liquid_draw[j] + (D_l if j == 0 else 0.0)
                   + (V[j] + vapor_draw[j]) * K[j][i]) for j in range(N)]
            c = [V[j + 1] * K[j + 1][i] if j + 1 < N else 0.0 for j in range(N)]
            d = [-rates[i] for rates in feed_components]
            col = _thomas(a, b, c, d)
            for j in range(N):
                xs_new[j][i] = max(col[j], 0.0)
        # θ-method correction (Holland): scale each component's profile so that the computed
        # distillate flows satisfy the distillate-rate specification exactly.
        d_ca = [(D_l + D_v * K[0][i]) * xs_new[0][i] for i in range(nc)]
        b_ca = [L[N - 1] * xs_new[N - 1][i] for i in range(nc)]
        if use_theta and all(dv > 0 for dv in d_ca):
            ratio = [b_ca[i] / d_ca[i] for i in range(nc)]

            def excess(theta: float) -> float:
                return sum(component_totals[i] / (1 + theta * ratio[i]) for i in range(nc)) - D

            lo_t, hi_t = 1e-10, 1e10
            if excess(lo_t) > 0 > excess(hi_t):
                for _ in range(200):  # bisection in log space
                    mid = math.sqrt(lo_t * hi_t)
                    if excess(mid) > 0:
                        lo_t = mid
                    else:
                        hi_t = mid
                theta = math.sqrt(lo_t * hi_t)
                for i in range(nc):
                    factor = (component_totals[i] / (1 + theta * ratio[i])) / d_ca[i]
                    for j in range(N):
                        xs_new[j][i] *= factor
        # 3. Bubble points of the normalised compositions → T_j, y_j.
        T_new = []
        for j in range(N):
            s = sum(xs_new[j])
            x[j] = [v / s for v in xs_new[j]]
            temperature, y[j] = bubble(x[j], p[j])
            T_new.append(temperature)
        dT = max(abs(a - b) for a, b in zip(T_new, T))
        T = T_new
        # 4. Enthalpies, duties and the new vapour profile from the energy balances.
        # The phase objects at this profile also supply the next iteration's K-values.
        for j in range(N):
            liquid_phases[j] = liquid.to(T=T[j], P=p[j], zs=x[j])
            vapor_phases[j] = gas.to(T=T[j], P=p[j], zs=y[j])
            HL[j], HV[j] = liquid_phases[j].H(), vapor_phases[j].H()
        if subcooling:
            HL[0] = liquid.to(T=T[0] - subcooling, P=p[0], zs=x[0]).H()
        lift = 0.0
        if reflux_pump is not None:
            lift = th.liquid_volume(x[0], T[0] - subcooling, p[0]) * (reflux_pump - p[0]) / pump_efficiency
            HL[0] += lift
        lost = [loss[0] / (N - 2) * (T[j] - loss[1]) if loss and 0 < j < N - 1 else 0.0 for j in range(N)]
        V_new = [0.0] * N
        V_new[0] = D_v
        V_new[1] = Lr + D
        cum = -D_v  # Σ_{m<j}(F_m − U_m) − V[0]
        for j in range(1, N - 1):  # balance of stage j (0-based) gives V_{j+1}
            cum += net_feed[j - 1] - (D_l if j - 1 == 0 else 0.0)
            alpha = HL[j - 1] - HV[j]
            beta = HV[j + 1] - HL[j]
            gamma = cum * (HL[j] - HL[j - 1]) + feed[j] * HL[j] - feed_energy[j]
            gamma += vapor_draw[j] * (HV[j] - HL[j]) + lost[j]
            V_new[j + 1] = (gamma - alpha * V_new[j]) / beta
        dV = max(abs(a - b) / max(abs(b), 1e-12) for a, b in zip(V_new[1:], V[1:]))
        V = V_new
        log["rows"].append((dT, dV))
        if dT < tol_T and dV < tol_V:
            if provisional is not None:
                check_profile()
            L = totals(V)
            distillate_energy = D_l * HL[0] + D_v * HV[0]
            Qc = -V[1] * HV[1] + L[0] * HL[0] + distillate_energy
            draw_energy = sum(ul * hl + uv * hv for ul, uv, hl, hv in zip(liquid_draw, vapor_draw, HL, HV))
            Qr = distillate_energy + B * HL[N - 1] + draw_energy + sum(lost) - sum(feed_energy) - Qc
            power = lift * (L[0] + D_l)
            T[0] -= subcooling
            return ColumnResult(T, L, V, x, y, HL, HV, D, B, Qc - power, Qr, it, {**log, "iterations": it}, power, sum(lost))
    raise failed(max_iterations, "iteration limit", "limit")
