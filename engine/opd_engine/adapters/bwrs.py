"""Benedict–Webb–Rubin–Starling residual Helmholtz energy, SI (T329).

P = ρRT + (B0 RT − A0 − C0/T² + D0/T³ − E0/T⁴) ρ² + (b RT − a − d/T) ρ³ + α (a + d/T) ρ⁶
    + (c ρ³/T²) (1 + γρ²) exp(−γρ²)

The eleven constants follow from Tc, the critical density and the acentric factor (Han & Starling, Hydrocarbon
Processing 51 (5), 1972, 129; Starling, Fluid Thermodynamic Properties for Light Petroleum Systems, 1973). The
generalised constants were read in the documentation of pychemqt (https://pychemqt.readthedocs.io/en/latest/
_modules/lib/EoS/BWRS.html) and are checked in the tests against saturation data, which a wrong digit would spoil.

Pairs: A0, C0, D0 and E0 with (1 − k_ij) to the powers 1, 3, 4 and 5; Starling's own k_ij have no open source and
are not included, so k_ij is 0 until entered. The correlation holds for hydrocarbons and light gases with ω ≥ 0;
a negative ω (hydrogen, helium) is used as 0.
"""

from __future__ import annotations

from typing import Any, Callable

import numpy as np

_A = np.array([0.443690, 1.28438, 0.356306, 0.544979, 0.528629, 0.484011, 0.0705233, 0.504087, 0.0307452, 0.0732828, 0.006450])
_B = np.array([0.115449, -0.920731, 1.70871, -0.270896, 0.349261, 0.754130, -0.044448, 1.32245, 0.179433, 0.463492, -0.022143])


class BWRS:
    """The interface that `HelmholtzPhase` needs: `terms`, `isotherm`, `limit`."""

    last_liquid = None
    dense = 0.55

    def __init__(self, Tcs: Any, Vcs: Any, omegas: Any, kij: Any, gas_constant: float = 8.31446261815324) -> None:
        Tc, Vc, w, k = (np.asarray(v, dtype=float) for v in (Tcs, Vcs, omegas, kij))
        n = Tc.size
        if (not n or Vc.shape != (n,) or w.shape != (n,) or k.shape != (n, n) or not np.allclose(k, k.T) or np.any(k.diagonal())
                or not all(np.isfinite(v).all() for v in (Tc, Vc, w, k)) or np.any(Tc <= 0) or np.any(Vc <= 0) or np.any(k >= 1)):
            raise ValueError("invalid BWRS critical data or pair corrections")
        w = np.maximum(w, 0.0)
        f = _A[:, None] + _B[:, None] * w
        f[10] = _A[10] + _B[10] * w * np.exp(-3.8 * w)
        if np.any(f <= 0):
            raise ValueError("the BWRS correlation does not reach this acentric factor")
        # Energies divided by R; every power of the critical density appears as a volume.
        self.B0 = f[0] * Vc
        self.pairs = []  # (matrix, power of 1/T in the second coefficient, sign)
        for value, power, exponent, sign in ((f[1] * Tc, 1, 1, -1.0), (f[2] * Tc**3, 3, 3, -1.0),
                                             (f[8] * Tc**4, 4, 4, 1.0), (f[10] * Tc**5, 5, 5, -1.0)):
            root = np.sqrt(value * Vc)
            self.pairs.append((np.outer(root, root) * (1 - k) ** exponent, power, sign))
        self.gamma = np.sqrt(f[3]) * Vc
        cube = lambda v: np.cbrt(v)  # noqa: E731
        self.b = cube(f[4] * Vc**2)
        self.a = cube(f[5] * Tc * Vc**2)
        self.alpha = cube(f[6] * Vc**3)
        self.c = cube(f[7] * Tc**3 * Vc**2)
        self.d = cube(f[9] * Tc**2 * Vc**2)
        self.volume = Vc

    def limit(self, T: float, n: np.ndarray) -> float:
        """Smallest volume of the root search: the density stays below 4.5 times the critical one."""
        return float((np.real(n) @ self.volume) / 4.5)

    def _constants(self, T: Any, n: np.ndarray) -> tuple[Any, ...]:
        """Second coefficient B n², and the extensive sums S, each with its gradient."""
        linear = self.B0 @ n
        B, dB = n.sum() * linear, linear + n.sum() * self.B0
        for matrix, power, sign in self.pairs:
            row = matrix @ n
            B = B + sign * (n @ row) / T**power
            dB = dB + 2 * sign * row / T**power
        return B, dB

    def terms(self, T: Any, V: Any, n: np.ndarray, x: np.ndarray | None = None) -> tuple[Any, Any, np.ndarray, np.ndarray | None]:
        """F = A_res/RT, ∂F/∂V and ∂F/∂n_i. Every mixing rule is a power of a sum linear in n."""
        N = n.sum()
        B, dB = self._constants(T, n)
        b, a, d, c, alpha, g = (v @ n for v in (self.b, self.a, self.d, self.c, self.alpha, self.gamma))
        # third coefficient: N³-homogeneous, C = b³ − (a³ + d³/T)/T
        C = b**3 - (a**3 + d**3 / T) / T
        dC = 3 * (b**2 * self.b - (a**2 * self.a + d**2 * self.d / T) / T)
        # sixth: α³ (a³ + d³/T)/T
        inner = (a**3 + d**3 / T) / T
        dinner = 3 * (a**2 * self.a + d**2 * self.d / T) / T
        D = alpha**3 * inner
        dD = 3 * alpha**2 * self.alpha * inner + alpha**3 * dinner
        # exponential term: c³/T³ · ψ(u)/V², u = (g/V)², ψ = (1 − e^{−u})/u − e^{−u}/2
        u = (g / V) ** 2
        e = np.exp(-u)
        small = abs(u) < 1e-4
        ratio = 1 - u / 2 + u**2 / 6 if small else (1 - e) / u
        psi = ratio - e / 2
        slope = (-0.5 + u / 3 - u**2 / 8 if small else (e - ratio) / u) + e / 2
        E = c**3 / T**3
        dE = 3 * c**2 * self.c / T**3
        F = B / V + C / (2 * V**2) + D / (5 * V**5) + E * psi / V**2
        dV = -B / V**2 - C / V**3 - D / V**6 - 2 * E * (psi + slope * u) / V**3
        dn = dB / V + dC / (2 * V**2) + dD / (5 * V**5) + dE * psi / V**2 + E * slope * 2 * g * self.gamma / V**4
        return F, dV, dn, None

    def isotherm(self, T: float, n: np.ndarray) -> Callable[[complex], complex]:
        return lambda volume: self.terms(T, volume, n)[1]
