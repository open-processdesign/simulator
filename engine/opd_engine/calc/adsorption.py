"""Competitive adsorption of a gas mixture: equilibrium and the breakthrough of a fixed bed (T454).

Isotherm of each pure component, with p in Pa and q in mol/kg:
    q = q_1 (b_1 p)^n / (1 + (b_1 p)^n) + q_2 b_2 p / (1 + b_2 p)
Langmuir (n = 1, q_2 = 0), Sips (n ≠ 1) and dual-site Langmuir (n = 1). b(T) = b exp[ΔH/R (1/T − 1/T_ref)] with ΔH > 0 the
heat of adsorption.

Mixture:
    `extended`  extended Langmuir on every site, q_i = q_i,s (b_i p_i)^n_i / (1 + Σ_j (b_j p_j)^n_j) (Markham and Benton, J. Am.
                Chem. Soc. 53 (1931) 497). It is thermodynamically consistent only for equal capacities.
    `iast`      ideal adsorbed solution theory (Myers and Prausnitz, AIChE J. 11 (1965) 121): p_i = x_i P_i°(π), the same reduced
                spreading pressure π = ∫ q_i dp/p for all, Σ x_i = 1 and 1/q = Σ x_i/q_i(P_i°).

Bed: plug flow of an ideal gas at constant temperature and pressure; the velocity falls as gas is adsorbed. Linear driving force
∂q_i/∂t = k_i (q_i* − q_i) (Glueckauf, Trans. Faraday Soc. 51 (1955) 1540). First-order upwind cells and implicit time
steps, so amounts are conserved exactly and a front is smeared like one of twice as many mixed tanks at most.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from .core import Problem, answer, choice, known, number, optional, q, warning

R = 8.314462618


@dataclass(frozen=True)
class Isotherms:
    """Arrays by component at one temperature."""

    q1: Any
    b1: Any
    n: Any
    q2: Any
    b2: Any
    rule: str = "extended"

    def at(self, T: float, T_ref: float, heat: Any) -> "Isotherms":
        import numpy as np

        f = np.exp(np.asarray(heat, float) / R * (1 / T - 1 / T_ref))
        return Isotherms(self.q1, self.b1 * f, self.n, self.q2, self.b2 * f, self.rule)

    def pure(self, p: Any) -> tuple[Any, Any]:
        """(loading, reduced spreading pressure) of every component alone at its pressure in p[..., i]."""
        import numpy as np

        a, b = (self.b1 * p) ** self.n, self.b2 * p
        return self.q1 * a / (1 + a) + self.q2 * b / (1 + b), self.q1 / self.n * np.log1p(a) + self.q2 * np.log1p(b)

    def loading(self, p: Any) -> Any:
        """Loadings of the mixture for partial pressures p[..., i]."""
        import numpy as np

        p = np.maximum(np.asarray(p, float), 0.0)
        if self.rule == "extended":
            a, b = (self.b1 * p) ** self.n, self.b2 * p
            return self.q1 * a / (1 + a.sum(-1, keepdims=True)) + self.q2 * b / (1 + b.sum(-1, keepdims=True))
        return self._iast(p)[0]

    def _iast(self, p: Any) -> tuple[Any, Any]:
        import numpy as np

        out, spread = np.zeros_like(p), np.zeros(p.shape[:-1])
        on = [i for i in range(p.shape[-1]) if self.q1[i] + self.q2[i] > 0]
        if not on:
            return out, spread
        sub = Isotherms(self.q1[on], self.b1[on], self.n[on], self.q2[on], self.b2[on])
        x = np.maximum(p[..., on], 1e-25)
        pi = sub.pure(x)[1].max(-1)  # each component alone: a lower bound
        lnP = np.log(x)
        for _ in range(200):
            lnP = sub._pressure(pi[..., None], lnP)
            P0 = np.exp(lnP)
            share, q0 = x / P0, sub.pure(P0)[0]
            total = share.sum(-1)
            step = total * np.log(total) / (share / q0).sum(-1)
            pi = np.maximum(pi + step, 1e-3 * pi)
            if np.all(np.abs(step) <= 1e-12 * pi + 1e-300):
                break
        else:
            raise Problem("adsorption_not_converged")
        share = share / total[..., None]
        out[..., on] = share / (share / q0).sum(-1, keepdims=True)
        return out, pi

    def _pressure(self, pi: Any, start: Any) -> Any:
        """ln P° of every component at the spreading pressure pi: closed for one site, Newton in ln P for two."""
        import numpy as np

        u = np.minimum(pi * self.n / np.where(self.q1 > 0, self.q1, 1.0), 700.0)
        with np.errstate(divide="ignore"):
            one = (np.where(u > 30, u, np.log(np.expm1(u)))) / self.n - np.log(np.where(self.b1 > 0, self.b1, 1.0))
        if not np.any(self.q2 > 0):
            return one
        lnP = np.array(np.broadcast_to(start, np.broadcast_shapes(np.shape(pi), np.shape(start))), float)
        for _ in range(200):
            q0, s = self.pure(np.exp(lnP))
            step = np.clip((pi - s) / q0, -3.0, 3.0)
            lnP += step
            if np.all(np.abs(step) < 1e-13 * (1 + np.abs(lnP))):
                break
        else:
            raise Problem("adsorption_not_converged")
        return np.where(self.q2 > 0, lnP, one)


@dataclass(frozen=True)
class Run:
    """Course of one adsorption step of one bed; amounts in mol, by [time, component]."""

    time: Any
    entered: Any
    left: Any  # cumulative
    y: Any  # outlet mole fractions
    loading: Any  # at the end, by [cell, component]
    gas: float  # mol of gas in the voids

    def out_at(self, t: float) -> Any:
        import numpy as np

        return np.array([np.interp(t, self.time, self.left[:, i]) for i in range(self.left.shape[1])])


def bed(iso: Isotherms, rate: Any, flow: Any, P: float, T: float, mass: float, voids: float, end: float,
        start: Any = None, gas: Any = None, cells: int = 100, steps: int = 250) -> Run:
    """`flow` [mol/s] by component into `mass` kg of adsorbent with `voids` m³ of gas, until `end`. The bed starts with the loading `start`
    (mol/kg) and gas of the composition `gas`."""
    import numpy as np

    flow, rate = np.asarray(flow, float), np.asarray(rate, float)
    nc, dt = len(flow), end / steps
    N = np.zeros((cells + 1, steps + 1, nc))
    y, w = np.zeros((cells + 1, steps + 1, nc)), np.zeros((cells + 1, steps + 1, nc))
    N[0] = flow
    first = np.zeros(nc) if start is None else np.asarray(start, float)
    fill = np.asarray(gas, float) if gas is not None else flow / flow.sum()
    y[:, 0], w[:, 0] = fill, first
    m, held = mass / cells / dt, voids * P / (R * T) / cells / dt
    gain = rate * dt / (1 + rate * dt)
    unit = np.eye(nc)
    for d in range(2, cells + steps + 1):  # cells of one antidiagonal do not depend on each other
        k = np.arange(max(1, d - steps), min(cells, d - 1) + 1)
        j = d - k
        enter, old, before = N[k - 1, j], w[k, j - 1], y[k, j - 1]
        x, whole = before.copy(), enter.sum(-1)
        small = 1e-9 * flow.sum()  # of the composition only: the amounts are balanced below whatever the error

        def state(x: Any) -> tuple[Any, Any, Any]:
            taken = m * gain * (iso.loading(x * P) - old)
            out = whole - taken.sum(-1)
            return taken, out, enter - out[:, None] * x - taken - held * (x - before)

        taken, out, gap = state(x)
        for _ in range(80):
            if np.abs(gap).max() <= small:
                break
            jac = np.empty((len(k), nc, nc))
            h = 1e-7
            for c in range(nc):
                jac[:, :, c] = (state(x + h * unit[c])[0] - taken) / h
            slope = -jac - (out + held)[:, None, None] * unit + x[:, :, None] * jac.sum(1)[:, None, :]
            x = np.clip(x - np.linalg.solve(slope, gap[..., None])[..., 0], 0.0, 1.0)
            taken, out, gap = state(x)
        else:
            if np.abs(gap).max() > 1e-6 * flow.sum():
                raise Problem("adsorption_not_converged")
        if out.min() <= 0:
            raise Problem("adsorption_no_carrier")
        y[k, j], w[k, j], N[k, j] = x, old + taken / m, enter - taken - held * (x - before)
    time = np.linspace(0, end, steps + 1)
    left = np.vstack((np.zeros(nc), np.cumsum(N[cells, 1:], axis=0) * dt))
    return Run(time, time[:, None] * flow, left, y[cells], w[1:, steps], held * cells * dt)


def breakthrough_time(run: Run, key: int, limit: float, inlet: float) -> float | None:
    """First time at which the outlet mole fraction of the component reaches `limit` of the inlet."""
    import numpy as np

    ratio = run.y[:, key] / inlet
    above = np.nonzero(ratio >= limit)[0]
    if len(above) == 0:
        return None
    k = int(above[0])
    if k == 0:
        return 0.0
    return float(run.time[k - 1] + (run.time[k] - run.time[k - 1]) * (limit - ratio[k - 1]) / (ratio[k] - ratio[k - 1]))


# ---------------------------------------------------------------------- calculator

_COLUMNS = ("name", "fraction", "capacity", "affinity", "sips_exponent", "second_capacity", "second_affinity", "heat", "rate")
_MOST = 6


def adsorption_mixture(doc: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    import numpy as np

    known(request, ("components", "rule", "temperature", "reference_temperature", "pressure", "with_bed", "molar_flow", "adsorbent_mass", "bulk_density", "bed_voidage", "end_time", "breakthrough"))
    rows = request.get("components")
    if not isinstance(rows, list) or not 1 <= len(rows) <= _MOST or not all(isinstance(r, dict) for r in rows):
        raise Problem("adsorption_components", most=_MOST)
    for r in rows:
        known(r, _COLUMNS)
    names = [str(r.get("name") or k + 1) for k, r in enumerate(rows)]
    if len(set(names)) < len(names):
        raise Problem("adsorption_names")

    def column(key: str, default: float | None, **limits: Any) -> Any:
        return np.array([number(r, key, default, **limits) for r in rows], float)

    y = column("fraction", None, high=1.0, closed=True)
    if y.sum() > 1 + 1e-9:
        raise Problem("adsorption_fractions")
    q1, q2 = column("capacity", 0.0, closed=True), column("second_capacity", 0.0, closed=True)
    heat, rule = column("heat", 0.0, closed=True), choice(request, "rule", ("extended", "iast"), "iast")
    T, P = number(request, "temperature"), number(request, "pressure")
    T_ref = number(request, "reference_temperature", T)
    iso = Isotherms(q1, column("affinity", 0.0, closed=True), column("sips_exponent", 1.0, high=3.0), q2, column("second_affinity", 0.0, closed=True), rule).at(T, T_ref, heat)
    if not np.any(q1 * iso.b1 + q2 * iso.b2 > 0):
        raise Problem("adsorption_nothing")
    p, issues = y * P, []
    load, alone = iso.loading(p), iso.pure(p)[0]
    other = Isotherms(iso.q1, iso.b1, iso.n, iso.q2, iso.b2, "extended" if rule == "iast" else "iast").loading(p)
    total = float(load.sum())
    used = q1 + q2 > 0
    if rule == "extended" and used.sum() > 1 and np.ptp((q1 + q2)[used]) > 0.1 * (q1 + q2).max():
        issues.append(warning("adsorption_capacities"))
    x = load / total if total > 0 else load
    light = int(np.argmax(np.where(y > 0, np.where(load > 0, y / np.maximum(load, 1e-300), np.inf), -1)))  # the least adsorbed component
    table = {"columns": [{"key": "name", "unit": "name"}, {"key": "loading", "unit": "free"}, {"key": "loading_alone", "unit": "free"}, {"key": "loading_other", "unit": "free"}, {"key": "adsorbed_fraction", "unit": "1"}, {"key": "selectivity", "unit": "free"}],
             "rows": [[n, float(load[i]), float(alone[i]), float(other[i]), float(x[i]), float(x[i] / y[i] / (x[light] / y[light])) if y[i] > 0 and y[light] > 0 and x[light] > 0 else None] for i, n in enumerate(names)]}
    values = {"total_loading": q(total, "mol/kg")}
    tables, columns = {"equilibrium": table}, {}
    if request.get("with_bed"):
        rest = 1 - float(y.sum())
        flow = number(request, "molar_flow")
        mass, density, voidage = number(request, "adsorbent_mass"), number(request, "bulk_density", 650.0), number(request, "bed_voidage", 0.4, high=0.95)
        limit = number(request, "breakthrough", 0.05, high=0.95)
        k = np.array([number(r, "rate", None if used[i] else 0.0, closed=not used[i]) for i, r in enumerate(rows)])
        both = np.append(y, rest) if rest > 1e-12 else y
        extra = len(both) - len(y)
        pad = lambda a, v: np.append(a, [v] * extra)  # noqa: E731 — what is not listed does not adsorb
        whole = Isotherms(pad(iso.q1, 0.0), pad(iso.b1, 0.0), pad(iso.n, 1.0), pad(iso.q2, 0.0), pad(iso.b2, 0.0), rule)
        voids = voidage * mass / density
        full = np.array([mass * load[i] / (flow * y[i]) if y[i] > 0 else 0.0 for i in range(len(y))])
        end = optional(request, "end_time") or 1.6 * float(full.max()) + 5 * voids * P / (R * T * flow)
        clean, first = whole.q1 + whole.q2 == 0, None
        gas = np.where(clean, both, 0.0)
        if gas.sum() > 0:
            gas = gas / gas.sum()
        else:  # nothing is inert: the bed starts full of the least adsorbed component
            gas = np.eye(len(both))[light]
            first = whole.loading(gas * P)
            issues.append(warning("adsorption_without_inert", component=names[light]))
        run = bed(whole, pad(k, 0.0), both * flow, P, T, mass, voids, end, start=first, gas=gas, cells=120, steps=300)
        shown = np.unique(np.linspace(0, len(run.time) - 1, 151).round().astype(int))
        columns["time"] = {"unit": "s", "values": run.time[shown].tolist()}
        rows_out = []
        for i, n in enumerate(names):
            if y[i] <= 0:
                continue
            ratio = run.y[:, i] / y[i]
            columns[f"outlet_{i + 1}"] = {"unit": "1", "values": ratio[shown].tolist(), "label": n}
            t = breakthrough_time(run, i, limit, y[i])
            rows_out.append([n, float(full[i]), t, float(ratio.max()), float(run.loading[:, i].mean())])
            if t is None:
                issues.append(warning("adsorption_no_breakthrough", component=n))
        tables["breakthrough_times"] = {"columns": [{"key": "name", "unit": "name"}, {"key": "stoichiometric_time", "unit": "s"}, {"key": "breakthrough_time", "unit": "s"}, {"key": "highest_ratio", "unit": "1"}, {"key": "mean_loading", "unit": "free"}], "rows": rows_out}
    return answer(values, issues, columns, tables)
