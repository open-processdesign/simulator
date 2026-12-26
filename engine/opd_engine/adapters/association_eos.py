"""Equations of state with hydrogen bonding: PCP-SAFT and CPA (T188).

Both give the residual Helmholtz energy F = A_res / (R T) of n mol in the volume V; pressure, fugacity
coefficients, enthalpy and entropy are its derivatives, so the properties agree with each other.

- PC-SAFT: hard chain and dispersion of Gross & Sadowski (Ind. Eng. Chem. Res. 40 (2001) 1244),
  association (41 (2002) 5510), dipoles of Gross & Vrabec (AIChE J. 52 (2006) 1194).
- CPA: Soave–Redlich–Kwong with a pure-component a₀, b and c₁, and Wertheim's association with the simplified
  radial distribution function of Kontogeorgis et al. (Fluid Phase Equilib. 158–160 (1999) 201).

The derivatives in V and n are written out; those in T come from the complex step, which has no
truncation error. The fractions X of unbonded sites make Michelsen & Hendriks' function Q stationary
(Fluid Phase Equilib. 180 (2001) 165), so they count as constants in every first derivative.
"""

from __future__ import annotations

import cmath
import math
from collections.abc import Callable
from typing import Any

import numpy as np
from thermo.phases.phase import IdealGasDeparturePhase

from .quick_phases import QuickFlash

R = 8.31446261815324
_NA = 6.02214076e23
_STEP = 1e-30  # imaginary step
_PI6 = math.pi / 6

_A = np.array([[0.91056314451539, 0.63612814494991, 2.68613478913903, -26.5473624914884, 97.7592087835073, -159.591540865600, 91.2977740839123],
               [-0.30840169182720, 0.18605311591713, -2.50300472586548, 21.4197936296668, -65.2558853303492, 83.3186804808856, -33.7469229297323],
               [-0.09061483509767, 0.45278428063920, 0.59627007280101, -1.72418291311787, -4.13021125311661, 13.7766318697211, -8.67284703679646]])
_B = np.array([[0.72409469413165, 2.23827918609380, -4.00258494846342, -21.00357681484648, 26.8556413626615, 206.5513384066188, -355.60235612207947],
               [-0.57554980753450, 0.69950955214436, 3.89256733895307, -17.21547164777212, 192.6722644652495, -161.8264616487648, -165.2076934555607],
               [0.09768831158356, -0.25575749816100, -9.15585615297321, 20.64207597439724, -38.80443005206285, 93.6267740770146, -29.66690558514725]])
_AD = np.array([[0.30435038064, 0.95346405973, -1.16100802773], [-0.13585877707, -1.83963831920, 4.52586067320],
                [1.44933285154, 2.01311801180, 0.97512223853], [0.35569769252, -7.37249576667, -12.2810377713], [-2.06533084541, 8.23741345333, 5.93975747420]])
_BD = np.array([[0.21879385627, -0.58731641193, 3.48695755800], [-1.18964307357, 1.24891317047, -14.9159739347],
                [1.16268885692, -0.50852797392, 15.3720218600], [0, 0, 0], [0, 0, 0]])
_CD = np.array([[-0.06467735252, -0.95208758351, -0.62609792333], [0.19758818347, 2.99242575222, 1.29246858189],
                [-0.80875619458, -2.38026356489, 1.65427830900], [0.69028490492, -0.27012609786, -3.43967436378]])
_POWERS = np.arange(7)


class Sites:
    """Association sites of all components and the T-independent part of their pair strengths."""

    def __init__(self, donors: list[float], acceptors: list[float], dimers: list[float], pairs: dict[tuple[int, int], tuple[float, float]]) -> None:
        """`dimers` are the sites of acids: one site per molecule that bonds with any other (scheme 1A)."""
        bonding = {i for pair in pairs for i in pair}  # the other sites would only cost time
        rows = [(i, kind, n) for kind, counts in enumerate((donors, acceptors, dimers)) for i, n in enumerate(counts) if n and i in bonding]
        self.component = np.array([r[0] for r in rows], dtype=int)
        self.count = np.array([r[2] for r in rows], dtype=float)
        size = len(rows)
        self.volume, self.energy = np.zeros((size, size)), np.zeros((size, size))  # κ or β; ε/k in K
        for s, (i, kind_i, _) in enumerate(rows):
            for t, (j, kind_j, _) in enumerate(rows):
                strength = pairs.get((min(i, j), max(i, j)))
                if (kind_i != kind_j or kind_i == 2) and strength:
                    self.volume[s, t], self.energy[s, t] = strength
        self.last: np.ndarray | None = None  # unbonded fractions found last
        self.active = bool(size) and bool((self.volume > 0).any())

    def unbonded(self, strength: np.ndarray) -> np.ndarray:
        """X of 1/X_s = 1 + Σ_t strength_st X_t (strength holds the amounts of t)."""
        real = strength.real
        x = self.last  # neighbouring states follow each other
        if x is None or np.max(abs(x * (1 + real @ x) - 1)) > 0.3:
            x = 2 / (1 + np.sqrt(1 + 4 * real.sum(axis=1)))
            for _ in range(8):
                x = 0.5 * x + 0.5 / (1 + real @ x)
        diagonal = np.arange(len(x))
        for _ in range(60):
            jacobian = -real.copy()
            jacobian[diagonal, diagonal] -= 1 / (x * x)
            step = np.linalg.solve(jacobian, -(1 / x - 1 - real @ x))
            x = np.clip(x + step, 0.1 * x, 1.0)
            if np.max(abs(step) / x) < 1e-8:  # the error left is about its square
                break
        self.last = x
        if np.iscomplexobj(strength):  # one exact Newton step carries the imaginary part over
            jacobian = -real.copy()
            jacobian[diagonal, diagonal] -= 1 / (x * x)
            x = x + np.linalg.solve(jacobian, -(1 / x - 1 - strength @ x))
        return x


class PcSaft:
    """`components`: dicts with m, sigma (Å), epsilon (K), mu (D), donors, acceptors, kappa, energy (K)."""

    def __init__(self, components: list[dict[str, float]], kij: np.ndarray, cross: dict[tuple[int, int], tuple[float, float]]) -> None:
        n = len(components)
        get = lambda key: np.array([float(c.get(key, 0.0)) for c in components])  # noqa: E731
        self.m, self.sigma, self.epsilon = get("m"), get("sigma"), get("epsilon")
        self.sigma_ij = (self.sigma[:, None] + self.sigma) / 2
        self.epsilon_ij = np.sqrt(np.outer(self.epsilon, self.epsilon)) * (1 - kij)
        mm = np.outer(self.m, self.m) * self.sigma_ij**3
        self.disp1, self.disp2 = mm * self.epsilon_ij, mm * self.epsilon_ij**2
        kappa, energy, donors, acceptors = get("kappa"), get("energy"), get("donors"), get("acceptors")
        pairs = {}
        for i in range(n):
            for j in range(i, n):
                if (i, j) in cross:
                    pairs[i, j] = cross[i, j]
                elif kappa[i] > 0 and kappa[j] > 0:
                    pairs[i, j] = (math.sqrt(kappa[i] * kappa[j]), (energy[i] + energy[j]) / 2)
        self.sites = Sites(list(donors), list(acceptors), [], {k: (v * (self.sigma[k[0]] * self.sigma[k[1]]) ** 1.5, e) for k, (v, e) in pairs.items()})
        self._dipoles(get("mu"))

    def _dipoles(self, mu: np.ndarray) -> None:
        self.polar = np.flatnonzero(mu)
        p = self.polar
        if not len(p):
            return
        mu2 = mu[p] ** 2 / self.m[p] * 1e-19 / 1.380649e-23  # K·Å³
        s, m = self.sigma_ij[np.ix_(p, p)], np.minimum(self.m[p], 2.0)
        mij = np.sqrt(np.outer(m, m))
        mijk = np.cbrt(m[:, None, None] * m[None, :, None] * m[None, None, :])
        def basis(x):
            return np.stack([np.ones_like(x), (x - 1) / x, (x - 1) / x * (x - 2) / x])
        self.j2a, self.j2b = np.tensordot(_AD, basis(mij), 1), np.tensordot(_BD, basis(mij), 1) * self.epsilon_ij[np.ix_(p, p)]
        self.j3 = np.tensordot(_CD, basis(mijk), 1)
        self.f2 = np.outer(mu2, mu2) / s**3
        self.f3 = mu2[:, None, None] * mu2[None, :, None] * mu2[None, None, :] / (s[:, :, None] * s[:, None, :] * s[None, :, :])

    def limit(self, T: float, n: np.ndarray) -> float:
        """Molar volume in m³/mol at a packing fraction of 1."""
        d = self.sigma * (1 - 0.12 * np.exp(-3 * self.epsilon / T))
        return float(_PI6 * (n * self.m * d**3).sum()) * _NA * 1e-30

    last_liquid: float | None = None  # reduced density of the last liquid found
    dense = 0.55  # packing fraction from which liquid densities are searched

    def terms(self, T: Any, volume: Any, n: np.ndarray, x: np.ndarray | None = None) -> tuple[Any, Any, np.ndarray, np.ndarray | None]:
        """F, ∂F/∂V, ∂F/∂n and the unbonded fractions; give `x` to keep these constant."""
        V = volume * 1e30 / _NA  # Å³ per molecule, with n as numbers of molecules
        m, N = self.m, n.sum()
        d = self.sigma * (1 - 0.12 * np.exp(-3 * self.epsilon / T))
        weights = np.stack([m, m * d, m * d * d, m * d**3])  # ζ_k = π/6 Σ n weights / V
        z0, z1, z2, z3 = _PI6 * (weights @ n) / V
        u = 1 - z3
        log_u = np.log(u)
        # Hard spheres
        hs = (3 * z1 * z2 / u + z2**3 / (z3 * u * u) + (z2**3 / z3**2 - z0) * log_u) / _PI6
        g0 = -V * log_u / _PI6
        g1 = V * 3 * z2 / u / _PI6
        g2 = V * (3 * z1 / u + 3 * z2 * z2 / (z3 * u * u) + 3 * z2 * z2 / z3**2 * log_u) / _PI6
        g3 = V * (3 * z1 * z2 / u**2 + z2**3 * (3 * z3 - 1) / (z3**2 * u**3) - 2 * z2**3 / z3**3 * log_u - (z2**3 / z3**2 - z0) / u) / _PI6
        F, dV = V * hs, hs
        # Chains
        h = d / 2
        g = 1 / u + 3 * h * z2 / u**2 + 2 * (h * z2) ** 2 / u**3
        g_z2 = 3 * h / u**2 + 4 * h * h * z2 / u**3
        g_z3 = 1 / u**2 + 6 * h * z2 / u**3 + 6 * (h * z2) ** 2 / u**4
        bonds = n * (m - 1)
        dn = -(m - 1) * np.log(g)
        F = F + dn @ n
        g2 = g2 - (bonds * g_z2 / g).sum()
        g3 = g3 - (bonds * g_z3 / g).sum()
        # Dispersion
        mean = (m @ n) / N
        c1, c2 = (mean - 1) / mean, (mean - 1) * (mean - 2) / mean**2
        c1_m, c2_m = 1 / mean**2, (3 * mean - 4) / mean**3
        powers = z3**_POWERS
        slopes = np.concatenate([[0], _POWERS[1:] * powers[:-1]])
        a, b = _A[0] + c1 * _A[1] + c2 * _A[2], _B[0] + c1 * _B[1] + c2 * _B[2]
        i1, i2, i1_z, i2_z = a @ powers, b @ powers, a @ slopes, b @ slopes
        i1_m, i2_m = (c1_m * _A[1] + c2_m * _A[2]) @ powers, (c1_m * _B[1] + c2_m * _B[2]) @ powers
        p1, q1 = (8 * z3 - 2 * z3**2) / u**4, (20 * z3 - 27 * z3**2 + 12 * z3**3 - 2 * z3**4) / (u * (2 - z3)) ** 2
        p1_z = (8 - 4 * z3) / u**4 + 4 * p1 / u
        q1_z = (20 - 54 * z3 + 36 * z3**2 - 8 * z3**3) / (u * (2 - z3)) ** 2 + 2 * q1 * (1 / u + 1 / (2 - z3))
        c = 1 / (1 + mean * p1 + (1 - mean) * q1)
        c_z, c_m = -c * c * (mean * p1_z + (1 - mean) * q1_z), -c * c * (p1 - q1)
        row1, row2 = self.disp1 @ n / T, self.disp2 @ n / T**2
        s1, s2 = row1 @ n, row2 @ n
        k = -math.pi / V
        disp = k * (2 * s1 * i1 + s2 * mean * c * i2)
        F = F + disp
        dV = dV - disp / V
        g3 = g3 + k * (2 * s1 * i1_z + s2 * mean * (c_z * i2 + c * i2_z))
        by_mean = k * (2 * s1 * i1_m + s2 * (c * i2 + mean * (c_m * i2 + c * i2_m)))
        dn = dn + k * (4 * row1 * i1 + 2 * row2 * mean * c * i2) + by_mean * (m - mean) / N
        # Dipoles
        p = self.polar
        if len(p) and (n[p].real > 0).any():
            np_ = n[p]
            e = powers[:5]
            e_z = slopes[:5]
            j2 = self.j2a + self.j2b / T
            t2 = self.f2 * np.tensordot(e, j2, 1) / T**2
            t2_z = self.f2 * np.tensordot(e_z, j2, 1) / T**2
            t3 = self.f3 * np.tensordot(e[:4], self.j3, 1) / T**3
            t3_z = self.f3 * np.tensordot(e_z[:4], self.j3, 1) / T**3
            k2, k3 = -math.pi / V, -4 * math.pi**2 / 3 / V**2
            row2, row3 = t2 @ np_, (t3 @ np_) @ np_
            f2, f3 = k2 * (row2 @ np_), k3 * (row3 @ np_)
            both = f2 * f2 / (f2 - f3)
            w2, w3 = both * (2 / f2 - 1 / (f2 - f3)), both / (f2 - f3)
            F = F + both
            dV = dV - (w2 * f2 + 2 * w3 * f3) / V
            g3 = g3 + w2 * k2 * (t2_z @ np_ @ np_) + w3 * k3 * (t3_z @ np_ @ np_ @ np_)
            dn = dn.astype(np.result_type(dn, both))
            dn[p] += w2 * k2 * 2 * row2 + w3 * k3 * 3 * row3
        # Association
        sites = self.sites
        if sites.active:
            i = sites.component
            dd = d[i][:, None] * d[i] / (d[i][:, None] + d[i])
            contact = 1 / u + 3 * dd * z2 / u**2 + 2 * (dd * z2) ** 2 / u**3
            base = sites.volume * np.expm1(sites.energy / T) / V
            amount = sites.count * n[i]
            strength = base * contact
            if x is None:
                x = sites.unbonded(strength * amount)
            ax = amount * x
            whole = ax @ strength @ ax
            F = F + (amount * (np.log(x) - x + 1)).sum() - whole / 2
            dV = dV + whole / 2 / V
            g2 = g2 - ax @ (base * (3 * dd / u**2 + 4 * dd * dd * z2 / u**3)) @ ax / 2
            g3 = g3 - ax @ (base * (1 / u**2 + 6 * dd * z2 / u**3 + 6 * (dd * z2) ** 2 / u**4)) @ ax / 2
            bonded = np.zeros(len(n), dtype=np.result_type(F))
            np.add.at(bonded, i, sites.count * np.log(x))
            dn = dn + bonded
        gs = np.array([g0, g1, g2, g3])
        dV = dV - (g0 * z0 + g1 * z1 + g2 * z2 + g3 * z3) / V
        dn = dn + _PI6 / V * (gs @ weights)
        return F, dV * 1e30 / _NA, dn, x

    def isotherm(self, T: float, n: np.ndarray) -> Callable[[complex], complex]:
        """∂F/∂V as a function of V alone, for the density search: the same equations as in `terms`,
        with everything that does not depend on V worked out before and plain numbers in the loop."""
        m, N = self.m, float(n.sum())
        d = self.sigma * (1 - 0.12 * np.exp(-3 * self.epsilon / T))
        k0, k1, k2, k3 = (_PI6 * (np.stack([m, m * d, m * d * d, m * d**3]) @ n)).tolist()
        chains = [(b, h) for b, h in zip((n * (m - 1)).tolist(), (d / 2).tolist()) if b]
        mean = float(m @ n) / N
        c1, c2 = (mean - 1) / mean, (mean - 1) * (mean - 2) / mean**2
        a, b = (_A[0] + c1 * _A[1] + c2 * _A[2]).tolist(), (_B[0] + c1 * _B[1] + c2 * _B[2]).tolist()
        s1, s2 = 2 * float(self.disp1 @ n @ n) / T, float(self.disp2 @ n @ n) / T**2 * mean
        p, sites = self.polar, self.sites
        polar = bool(len(p)) and bool((n[p] > 0).any())
        if polar:
            c = n[p]
            pairs = (np.einsum("i,j,ij,kij->k", c, c, self.f2, self.j2a + self.j2b / T) / T**2).tolist()
            triples = (np.einsum("i,j,l,ijl,kijl->k", c, c, c, self.f3, self.j3) / T**3).tolist()
        if sites.active:
            i = sites.component
            dd = d[i][:, None] * d[i] / (d[i][:, None] + d[i])
            base0, amount = sites.volume * np.expm1(sites.energy / T), sites.count * n[i]

        def slope(volume: complex) -> complex:
            V = volume * 1e30 / _NA
            z0, z1, z2, z3 = k0 / V, k1 / V, k2 / V, k3 / V
            u = 1 - z3
            log_u = cmath.log(u)
            w = z2 / z3
            dV = (3 * z1 * z2 / u + w * z2 * z2 / (u * u) + (w * w * z2 - z0) * log_u) / _PI6
            g0 = -V * log_u / _PI6
            g1 = V * 3 * z2 / u / _PI6
            g2 = V * (3 * z1 / u + 3 * w * z2 / (u * u) + 3 * w * w * log_u) / _PI6
            g3 = V * (3 * z1 * z2 / u**2 + w * w * z2 * (3 * z3 - 1) / u**3 - 2 * w**3 * log_u - (w * w * z2 - z0) / u) / _PI6
            for bond, h in chains:
                y = h * z2 / u
                g = 1 + 3 * y + 2 * y * y  # times 1/u
                g2 -= bond * h * (3 + 4 * y) / u / g
                g3 -= bond * (1 + 6 * y + 6 * y * y) / u / g
            i1 = i2 = i1_z = i2_z = 0.0
            for ak, bk in zip(reversed(a), reversed(b)):  # Horner's rule with the derivative
                i1_z, i2_z = i1_z * z3 + i1, i2_z * z3 + i2
                i1, i2 = i1 * z3 + ak, i2 * z3 + bk
            v = (u * (2 - z3)) ** 2
            p1, q1 = (8 * z3 - 2 * z3**2) / u**4, (20 * z3 - 27 * z3**2 + 12 * z3**3 - 2 * z3**4) / v
            p1_z = (8 - 4 * z3) / u**4 + 4 * p1 / u
            q1_z = (20 - 54 * z3 + 36 * z3**2 - 8 * z3**3) / v + 2 * q1 * (1 / u + 1 / (2 - z3))
            c = 1 / (1 + mean * p1 + (1 - mean) * q1)
            c_z = -c * c * (mean * p1_z + (1 - mean) * q1_z)
            k = -math.pi / V
            dV -= k * (s1 * i1 + s2 * c * i2) / V
            g3 += k * (s1 * i1_z + s2 * (c_z * i2 + c * i2_z))
            if polar:
                t2 = t2_z = t3 = t3_z = 0.0
                for tk in reversed(pairs):
                    t2_z, t2 = t2_z * z3 + t2, t2 * z3 + tk
                for tk in reversed(triples):
                    t3_z, t3 = t3_z * z3 + t3, t3 * z3 + tk
                k3_ = -4 * math.pi**2 / 3 / V**2
                f2, f3 = k * t2, k3_ * t3
                both = f2 * f2 / (f2 - f3)
                w2, w3 = both * (2 / f2 - 1 / (f2 - f3)), both / (f2 - f3)
                dV -= (w2 * f2 + 2 * w3 * f3) / V
                g3 += w2 * k * t2_z + w3 * k3_ * t3_z
            if sites.active:
                e = dd * (z2 / u)
                base = base0 / V
                strength = base * (1 + 3 * e + 2 * e * e) / u
                ax = amount * sites.unbonded(strength * amount)
                dV += ax @ strength @ ax / 2 / V
                g2 -= ax @ (base * dd * (3 + 4 * e)) @ ax / (2 * u * u)
                g3 -= ax @ (base * (1 + 6 * e + 6 * e * e)) @ ax / (2 * u * u)
            return (dV - (g0 * z0 + g1 * z1 + g2 * z2 + g3 * z3) / V) * 1e30 / _NA

        return slope


class Cpa:
    """`components`: dicts with a0 (Pa·m⁶/mol²), b (m³/mol), c1, Tc, donors, acceptors, dimers, beta, energy (K)."""

    last_liquid: float | None = None  # as in PcSaft
    dense = 0.97  # of b/V

    def __init__(self, components: list[dict[str, float]], kij: np.ndarray, cross: dict[tuple[int, int], tuple[float, float]]) -> None:
        n = len(components)
        get = lambda key: np.array([float(c.get(key, 0.0)) for c in components])  # noqa: E731
        self.a0, self.b, self.c1, self.Tc = get("a0"), get("b"), get("c1"), get("Tc")
        self.k = 1 - kij
        beta, energy = get("beta"), get("energy")
        pairs = {}
        for i in range(n):
            for j in range(i, n):
                if (i, j) in cross:
                    pairs[i, j] = cross[i, j]
                elif beta[i] > 0 and beta[j] > 0:
                    pairs[i, j] = (math.sqrt(beta[i] * beta[j]), (energy[i] + energy[j]) / 2)
        self.sites = Sites(list(get("donors")), list(get("acceptors")), list(get("dimers")), {k: (v * (self.b[k[0]] + self.b[k[1]]) / 2, e) for k, (v, e) in pairs.items()})

    def limit(self, T: float, n: np.ndarray) -> float:
        return float(self.b @ n)

    def terms(self, T: Any, V: Any, n: np.ndarray, x: np.ndarray | None = None) -> tuple[Any, Any, np.ndarray, np.ndarray | None]:
        N, B = n.sum(), self.b @ n
        root = np.sqrt(self.a0) * (1 + self.c1 * (1 - np.sqrt(T / self.Tc)))
        row = root * ((root * self.k) @ n)
        D = row @ n
        q, ln = 1 / (R * T * B), np.log(1 + B / V)
        F = -N * np.log(1 - B / V) - D * q * ln
        dV = -N * B / (V * (V - B)) + D * q * B / (V * (V + B))
        by_b = N / (V - B) + D * q * ln / B - D * q / (V + B)
        dn = -np.log(1 - B / V) + self.b * by_b - 2 * row * q * ln
        sites = self.sites
        if sites.active:
            i = sites.component
            g = 1 / (1 - 0.475 * B / V)
            base = sites.volume * np.expm1(sites.energy / T) / V
            amount = sites.count * n[i]
            if x is None:
                x = sites.unbonded(base * g * amount)
            ax = amount * x
            whole = ax @ base @ ax * g
            F = F + (amount * (np.log(x) - x + 1)).sum() - whole / 2
            dV = dV + whole / 2 / V * (1 + 0.475 * B / V * g)
            bonded = np.zeros(len(n), dtype=np.result_type(F))
            np.add.at(bonded, i, sites.count * np.log(x))
            dn = dn + bonded - whole / 2 * 0.475 / V * g * self.b
        return F, dV, dn, x

    def isotherm(self, T: float, n: np.ndarray) -> Callable[[complex], complex]:
        """∂F/∂V as a function of V alone, for the density search."""
        N, B = float(n.sum()), float(self.b @ n)
        root = np.sqrt(self.a0) * (1 + self.c1 * (1 - np.sqrt(T / self.Tc)))
        attraction = float((root * n) @ self.k @ (root * n)) / (R * T)
        sites = self.sites
        if sites.active:
            base0, amount = sites.volume * np.expm1(sites.energy / T), sites.count * n[sites.component]

        def slope(V: complex) -> complex:
            dV = -N * B / (V * (V - B)) + attraction / (V * (V + B))
            if sites.active:
                g = 1 / (1 - 0.475 * B / V)
                strength = base0 * (g / V)
                ax = amount * sites.unbonded(strength * amount)
                dV += ax @ strength @ ax / 2 / V * (1 + 0.475 * B / V * g)
            return dV

        return slope


class HelmholtzPhase(IdealGasDeparturePhase):
    """A phase of `thermo` whose departures come from one of the models above."""

    ideal_gas_basis = True
    pure_references = ("HeatCapacityGases",)
    model_attributes = ("Hfs", "Gfs", "Sfs", "model", "liquid") + pure_references
    __slots__ = ("model", "_V", "_x", "_F", "_dn")

    def __init__(self, model: PcSaft | Cpa, HeatCapacityGases: list[Any], *, liquid: bool, T: float = 298.15, P: float = 101325.0,
                 zs: list[float] | None = None) -> None:
        self.model, self.HeatCapacityGases, self.liquid = model, HeatCapacityGases, liquid
        self.N = len(HeatCapacityGases)
        self.vectorized = False
        self.Hfs = self.Gfs = self.Sfs = None
        self._set(T, P, zs or [1.0 / self.N] * self.N)

    def _new(self) -> "HelmholtzPhase":
        new = self.__class__.__new__(self.__class__)
        for name in ("model", "HeatCapacityGases", "liquid", "N", "vectorized", "Hfs", "Gfs", "Sfs"):
            setattr(new, name, getattr(self, name))
        return new

    def _set(self, T: float, P: float, zs: list[float], V: float | None = None) -> None:
        self.T, self.zs = T, zs
        n = np.array(zs, dtype=float)
        self._V = V if V is not None else self._volume(T, P, n)
        F, dV, dn, self._x = self.model.terms(T, self._V, n)
        self._F, self._dn = float(F), dn
        self.P = P if V is None else float(R * T * (1 / V - dV))

    def _volume(self, T: float, P: float, n: np.ndarray) -> float:
        """Molar volume of the liquid or gas root; of the other one where the wanted root does not exist."""
        limit = self.model.limit(T, n)
        curve = self.model.isotherm(T, n)
        near = self.model.last_liquid if self.liquid else None  # neighbouring states follow each other
        if near is not None:
            V = self._newton(T, P, n, limit, near, curve, safe=False)
            if V is not None and limit / V > max(0.8 * near, 0.25 * self.model.dense):
                self.model.last_liquid = limit / V
                return V
        order = (self.model.dense, None) if self.liquid else (None, self.model.dense)
        for start in order:
            V = self._newton(T, P, n, limit, start, curve)
            if V is not None and start is None and hasattr(self.model, "first_branch"):
                if not self.model.first_branch(T, V, n, lambda rho: self._pressure(T, 1 / rho, n, curve)[1]):
                    continue
            if V is not None:
                if self.liquid and start and limit / V > 0.25 * self.model.dense:
                    self.model.last_liquid = limit / V
                return V
        return self._scan(T, P, n, limit, curve)

    def _pressure(self, T: float, V: float, n: np.ndarray, curve: Callable[[complex], complex] | None = None) -> tuple[float, float]:
        """P and ∂P/∂ρ; ρ in mol/m³. `curve` is the isotherm, given where many points of one are needed."""
        h = V * _STEP
        volume = complex(V, h)
        p = R * T * (1 / volume - (curve or self.model.isotherm(T, n))(volume))
        return float(p.real), float(-p.imag / h * V * V)

    def _newton(self, T: float, P: float, n: np.ndarray, limit: float, start: float | None,
                curve: Callable[[complex], complex], safe: bool = True) -> float | None:
        """Newton's method on the density, from dense or from the ideal gas; None past a spinodal."""
        top = 1 / limit
        rho = start * top if start else min(P / (R * T), 0.2 * top)
        if start and safe:  # P must lie above the target for a safe descent
            for _ in range(20):
                if self._pressure(T, 1 / rho, n, curve)[0] > P:
                    break
                rho += 0.3 * (top - rho)
        for _ in range(80):
            p, slope = self._pressure(T, 1 / rho, n, curve)
            if not math.isfinite(p) or slope <= 0:
                return None
            step = (P - p) / slope if start else (P - p) / max(slope, 1e-3 * R * T)
            if start:
                step = max(step, -0.5 * rho)
            else:
                step = min(step, 0.5 * rho + 0.02 * top)
            new = rho + step
            if not 0 < new < top:
                return None
            if abs(step) < 1e-7 * rho:  # the error left is about its square
                return 1 / new
            rho = new
        return 1 / rho if abs(step) < 1e-8 * rho else None

    def _scan(self, T: float, P: float, n: np.ndarray, limit: float, curve: Callable[[complex], complex]) -> float:
        """Roots of P(ρ) by brackets; for states near the critical point."""
        top = 1 / limit
        grid = np.concatenate([np.geomspace(1e-9, 0.05, 25), np.linspace(0.06, min(0.98, self.model.dense + 0.12), 60)]) * top
        values = [self._pressure(T, 1 / r, n, curve)[0] - P for r in grid]
        brackets = [(a, b) for a, b, fa, fb in zip(grid, grid[1:], values, values[1:]) if fa < 0 <= fb]
        if not brackets:
            raise ValueError("no density at this pressure")
        low, high = brackets[-1 if self.liquid else 0]
        for _ in range(100):
            middle = 0.5 * (low + high)
            low, high = (middle, high) if self._pressure(T, 1 / middle, n, curve)[0] < P else (low, middle)
            if high - low < 1e-13 * high:
                break
        return 2 / (low + high)

    def to_TP_zs(self, T: float, P: float, zs: list[float]) -> "HelmholtzPhase":
        new = self._new()
        new._set(T, P, zs)
        return new

    def to(self, zs: list[float], T: float | None = None, P: float | None = None, V: float | None = None) -> "HelmholtzPhase":
        new = self._new()
        if T is not None:
            new._set(T, P, zs, None if P is not None else V)
            return new
        from scipy.optimize import brentq
        n = np.array(zs, dtype=float)
        T = brentq(lambda t: self._pressure(t, V, n)[0] - P, 50.0, 3000.0, xtol=1e-9)
        new._set(T, P, zs, V)
        return new

    @property
    def force_phase(self) -> str | None:
        """The name of a single phase, where the model can tell it."""
        name = getattr(self.model, "name", None)
        return name(self.T, self._V, np.array(self.zs, dtype=float)) if name else None

    def V(self) -> float:
        return self._V

    def _by_T(self) -> float:
        """∂F/∂T at constant volume."""
        return self.model.terms(self.T + 1j * _STEP, self._V, np.array(self.zs, dtype=float), self._x)[0].imag / _STEP

    def lnphis(self) -> list[float]:
        return (self._dn - math.log(self.P * self._V / (R * self.T))).tolist()

    def lnphi(self) -> float:
        return sum(z * v for z, v in zip(self.zs, self.lnphis()))

    def lnphis_at_zs(self, zs: list[float], most_stable: bool = False) -> list[float]:
        return self.to_TP_zs(self.T, self.P, zs).lnphis()

    def H_dep(self) -> float:
        return R * self.T * (self.P * self._V / (R * self.T) - 1 - self.T * self._by_T())

    def S_dep(self) -> float:
        return R * (math.log(self.P * self._V / (R * self.T)) - self._F - self.T * self._by_T())

    def _slope(self, name: str) -> float:
        h = 1e-3 * self.T
        high, low = (getattr(self.to_TP_zs(self.T + s * h, self.P, self.zs), name)() for s in (1, -1))
        return (high - low) / (2 * h)

    def dH_dep_dT(self) -> float:
        return self._slope("H_dep")

    Cp_dep = dH_dep_dT_P = dH_dep_dT

    def dS_dep_dT(self) -> float:
        return self.dH_dep_dT() / self.T

    def dH_dep_dP_T(self) -> float:
        return self._V + self.T * self.dP_dT() / self.dP_dV()

    def dS_dep_dP_T(self) -> float:
        return self.dP_dT() / self.dP_dV() + R / self.P

    def _dP_dV_at(self, T: float, V: float) -> float:
        return -self._pressure(T, V, np.array(self.zs, dtype=float))[1] / V**2

    def dP_dV(self) -> float:
        return self._dP_dV_at(self.T, self._V)

    def d2P_dV2(self) -> float:
        h = 1e-4 * self._V
        return (self._dP_dV_at(self.T, self._V + h) - self._dP_dV_at(self.T, self._V - h)) / (2 * h)

    def d2P_dTdV(self) -> float:
        h = 1e-4 * self.T
        return (self._dP_dV_at(self.T + h, self._V) - self._dP_dV_at(self.T - h, self._V)) / (2 * h)

    def d2P_dT2(self) -> float:
        n, h = np.array(self.zs, dtype=float), 1e-3 * self.T
        low, middle, high = (self._pressure(self.T + s * h, self._V, n)[0] for s in (-1, 0, 1))
        return (high - 2 * middle + low) / h**2

    def dP_dT(self) -> float:
        T = self.T + 1j * _STEP
        return float((R * T * (1 / self._V - self.model.terms(T, self._V, np.array(self.zs, dtype=complex))[1])).imag / _STEP)

    def dlnphis_dT(self) -> list[float]:
        n, h = np.array(self.zs, dtype=complex), _STEP
        T = self.T + 1j * h
        V = self._V - 1j * h * self.dP_dT() / self.dP_dV()  # follows T at constant P
        dn = self.model.terms(T, V, n)[2]
        return ((dn - np.log(self.P * V / (R * T))).imag / h).tolist()

    def dlnphis_dP(self) -> list[float]:
        h = 1e-4 * self.P
        high, low = (self.to_TP_zs(self.T, self.P + s * h, self.zs).lnphis() for s in (1, -1))
        return [(a - b) / (2 * h) for a, b in zip(high, low)]


class BubbleDewFlash(QuickFlash):
    """`FlashVL` without the search for further phases at each bubble and dew point. That search takes
    three quarters of the time with these equations. What it guards against, a "gas" that is the
    liquid itself, shows in the two densities. P–T flashes keep the full test."""

    _edge = False

    def flash_PVF_2P(self, *args: Any, **kwargs: Any) -> Any:
        self._edge = True
        try:
            return super().flash_PVF_2P(*args, **kwargs)
        finally:
            self._edge = False

    def stability_test_Michelsen(self, T: float, P: float, zs: list[float], min_phase: Any, other_phase: Any, **kwargs: Any) -> Any:
        if self._edge:
            return abs(min_phase.V() / other_phase.V() - 1) > 1e-3, (None,) * 8
        return super().stability_test_Michelsen(T, P, zs, min_phase, other_phase, **kwargs)
