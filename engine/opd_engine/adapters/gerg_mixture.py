"""GERG-2008 for phase equilibrium (T342): the equation of `gerg2008.py` with exact fugacities.

Kunz & Wagner, J. Chem. Eng. Data 57 (2012) 3032, https://doi.org/10.1021/je300655b; coefficients from NIST AGA8
(`gerg2008_data.py`). Written in amounts n and volume V instead of mole fractions, so that ∂F/∂n gives the fugacities.
"""

from collections.abc import Callable
from typing import Any

import numpy as np

from .. import gerg2008
from ..gerg2008_data import CRITICAL, DEPARTURE, DEPARTURE_PAIRS, PURE, REDUCING

T_RANGE = (90.0, 450.0)  # K, "normal range" of the equation
P_MAX = 35e6
_TINY = 1e-300
COMPONENTS = frozenset(aliases[1] for aliases in gerg2008._COMPONENTS)


class Gerg:
    """The interface that `HelmholtzPhase` needs: `terms`, `isotherm`, `limit`."""

    last_liquid = None
    dense = 0.7

    def __init__(self, cas: list[str | None]) -> None:
        missing = [c for c in cas if c not in COMPONENTS]
        if missing:
            raise ValueError(f"GERG-2008 does not cover {', '.join(map(str, missing))}")
        index = [gerg2008._INDEX[c] for c in cas]
        rho, Tc = (np.array([CRITICAL[i - 1][k] for i in index]) for k in (1, 2))
        v = 1e-3 / rho  # m³/mol
        self.v, self.Tc = v, Tc
        pure = [(k, *row) for k, i in enumerate(index) for row in PURE[i - 1]]
        self.owner = np.array([row[0] for row in pure])
        self.pure = np.array([row[1:] for row in pure], dtype=float).T
        pairs, factors, departure = [], [], []
        for a in range(len(cas)):
            for b in range(a + 1, len(cas)):
                i, j = (a, b) if index[a] < index[b] else (b, a)
                key = index[i], index[j]
                bv, gv, bt, gt = REDUCING[key]
                cube = ((v[i] ** (1 / 3) + v[j] ** (1 / 3)) / 2) ** 3
                pairs.append((i, j, 2 * bv * gv * cube, bv * bv, 2 * bt * gt * np.sqrt(Tc[i] * Tc[j]), bt * bt))
                if key in DEPARTURE_PAIRS:
                    name, factor = DEPARTURE_PAIRS[key]
                    departure += [(len(factors), *row) for row in DEPARTURE[name]]
                    factors.append((i, j, factor))
        table = np.array(pairs, dtype=float).reshape(-1, 6).T
        self.i, self.j = table[0].astype(int), table[1].astype(int)
        self.volumes, self.temperatures = table[2:4], table[4:6]
        self.members = np.array([(i, j) for i, j, _ in factors], dtype=int).reshape(-1, 2).T
        self.factors = np.array([f for *_, f in factors], dtype=float)
        self.of = np.array([row[0] for row in departure], dtype=int)
        self.departure = np.array([row[1:] for row in departure], dtype=float).reshape(-1, 7).T
        self.n = len(cas)

    def _sum(self, n: np.ndarray, own: np.ndarray, pairs: np.ndarray) -> tuple[Any, np.ndarray]:
        """N² times a reducing quantity, Σ n_i² own_i + Σ g n_i n_j (n_i + n_j)/(β² n_i + n_j), and its gradient."""
        a, b, (g, beta) = n[self.i], n[self.j], pairs
        D = beta * a + b + _TINY
        s = (a + b) / D
        value = (n * n) @ own + (g * a * b * s).sum()
        slope = (2 * n * own).astype(np.result_type(n, D))
        np.add.at(slope, self.i, g * b * (s + a / D * (1 - beta * s)))
        np.add.at(slope, self.j, g * a * (s + b / D * (1 - s)))
        return value, slope

    def _reduced(self, T: Any, V: Any, n: np.ndarray) -> tuple[Any, ...]:
        N = n.sum()
        Yv, dYv = self._sum(n, self.v, self.volumes)
        Yt, dYt = self._sum(n, self.Tc, self.temperatures)
        return N, Yv / (N * V), dYv / Yv - 1 / N, Yt / (N * N * T), dYt / Yt - 2 / N

    def limit(self, T: float, n: np.ndarray) -> float:
        """Smallest volume of the root search: 4.5 times the reducing density."""
        n = np.real(n)
        return float(self._sum(n, self.v, self.volumes)[0] / n.sum() / 4.5)

    def name(self, T: float, V: float, n: np.ndarray) -> str | None:
        """The name "l" or "g" where the density settles it, else None (`thermo` then judges from derivatives of P).

        Cold liquid water has a density that hardly changes with temperature, and there those derivatives name it a gas."""
        n = np.real(n)
        N = n.sum()
        dense = float(self._sum(n, self.v, self.volumes)[0] / (N * V))
        cold = T * N * N / float(self._sum(n, self.Tc, self.temperatures)[0])
        if cold >= 1.0:  # a dense gas beside water, for example, is no second liquid
            return "g"
        pure = np.count_nonzero(n) == 1
        if cold < (1.0 if pure else 0.9):
            if dense > (1.0 if pure else 1.3):
                return "l"
            if dense < (1.0 if pure else 0.6):
                return "g"
        return None

    def first_branch(self, T: float, V: float, n: np.ndarray, slope: Callable[[float], float]) -> bool:
        """False for a "gas" beyond the point where the pressure of the gas stops rising with density.

        Below the critical temperature the isotherm of a multiparameter equation swings several times between gas and
        liquid. A root on such a swing is no state of the fluid, though its Gibbs energy may be the lowest."""
        n = np.real(n)
        N = n.sum()
        dense = float(self._sum(n, self.v, self.volumes)[0] / (N * V))
        if dense < 0.05 or T * N * N >= float(self._sum(n, self.Tc, self.temperatures)[0]):
            return True
        return all(slope(k / 24 / V) > 0 for k in range(1, 25))

    def terms(self, T: Any, V: Any, n: np.ndarray, x: np.ndarray | None = None) -> tuple[Any, Any, np.ndarray, np.ndarray | None]:
        """F = A_res/RT, ∂F/∂V and ∂F/∂n_i."""
        N, delta, ddelta, tau, dtau = self._reduced(T, V, n)
        amplitude, d, t, c = self.pure
        ld, lt = np.log(delta), np.log(tau)
        damp = np.exp(c * ld) * (c > 0)
        term = amplitude * np.exp(d * ld + t * lt - damp)
        weight = n[self.owner]
        own = np.zeros(self.n, dtype=term.dtype)
        np.add.at(own, self.owner, term)
        F = n @ own
        by_delta = (weight * term * (d - c * damp)).sum()  # δ ∂F/∂δ
        by_tau = (weight * term * t).sum()
        dn = own.astype(np.result_type(own, n))
        if self.factors.size:
            amplitude, d, t, eta, eps, beta, gamma = self.departure
            term = amplitude * np.exp(d * ld + t * lt - eta * (delta - eps) ** 2 - beta * (delta - gamma))
            alpha = np.zeros(self.factors.size, dtype=term.dtype)
            np.add.at(alpha, self.of, term)
            i, j = self.members
            pair = n[i] * n[j] / N * self.factors
            F = F + pair @ alpha
            by_delta = by_delta + (pair[self.of] * term * (d - delta * (2 * eta * (delta - eps) + beta))).sum()
            by_tau = by_tau + (pair[self.of] * term * t).sum()
            dn = dn - (pair @ alpha) / N
            np.add.at(dn, i, n[j] / N * self.factors * alpha)
            np.add.at(dn, j, n[i] / N * self.factors * alpha)
        return F, -by_delta / V, dn + by_delta * ddelta + by_tau * dtau, None

    def isotherm(self, T: float, n: np.ndarray) -> Callable[[complex], complex]:
        """V → ∂F/∂V, with everything that does not depend on V taken out."""
        N, unit, _, tau, _ = self._reduced(T, 1.0, n)
        a, d, t, c = self.pure
        a = a * n[self.owner] * tau**t
        live = a != 0
        a, d, c = a[live], d[live], c[live]
        damped = c > 0
        if self.factors.size:
            i, j = self.members
            b, e, t, eta, eps, beta, gamma = self.departure
            b = b * (n[i] * n[j] / N * self.factors)[self.of] * tau**t

        def curve(volume: complex) -> complex:
            delta = unit / volume
            log = np.log(delta)
            damp = np.exp(c * log) * damped
            total = (a * np.exp(d * log - damp) * (d - c * damp)).sum()
            if self.factors.size:
                total += (b * np.exp(e * log - eta * (delta - eps) ** 2 - beta * (delta - gamma)) * (e - delta * (2 * eta * (delta - eps) + beta))).sum()
            return -total / volume

        return curve
