"""Aqueous amines with carbon dioxide and hydrogen sulfide as a property method of the flowsheet (T1281), package AMINE.

Components are water, one of MEA, DEA and MDEA, the two acid gases and gases that only dissolve. Streams carry these; the ions follow from
them, as in `calc/acid_gas.py`, with the constants of Kent and Eisenberg (Hydrocarbon Processing 55 (1976) 87) for the same reactions.

Liquid, all amounts per mole of the stream's components:

- Species from the balances of amine, carbon, sulfur and charge. Concentrations are per volume of water and amine at 25 °C, since the loadings behind
  the constants belong to the solution without gas.
- f(CO2) = H(T) [CO2], f(H2S) = H(T) [H2S] with the molecular species, as Kent and Eisenberg have it.
- f(water) = γ x' Psat φsat, f(amine) = γ x' Psat with the mole fractions x' among the species that are really there, so that ions and carbamate
  lower both. γ is that of water and free amine from NRTL, whose parameters come from measured mixtures. Other gases follow Henry's law.
- Enthalpy: water with amine as in the NRTL package, the heat of solution −R T² d ln H/dT of the molecular gases, and for each reaction its extent
  times R T² d ln K/dT. The heat of absorption then agrees with the change of the pressures with temperature (Gibbs and Helmholtz); a test holds this.
- Entropy from (H − G)/T, volume of water and amine alone.

The gas is that of Soave, Redlich and Kwong.

`AmineFlash` solves the two phases itself. The pressure of a bound gas rises with a power of 2 to 6 of its loading, for which the successive substitution of
other mixtures runs away; here it is damped and only finds a start for Newton's method.
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Any

import numpy as np
from scipy.optimize import brentq
from thermo import EquilibriumState, FlashVL

from ..calc.acid_gas import AMINE_T, amine_constants
from .k_models import R, SplitPhase

WATER, CO2, H2S = "7732-18-5", "124-38-9", "7783-06-4"
ACID = frozenset({CO2, H2S})
AMINE_CAS = {"141-43-5": "mea", "111-42-2": "dea", "105-59-9": "mdea"}
_V_WATER = 1.8069e-5  # m³/mol at 25 °C, for the Poynting factor too
_LITRE = 1e-3


@lru_cache(maxsize=4096)
def _at(amine: str, T: float) -> tuple[tuple[float, ...], tuple[float, ...]]:
    """ln of K1, K2, K(H2S), K(water), K(base), K(carbamate) and of Henry's constants of CO2 and H2S (Pa L/mol), and R T² times their slopes."""

    def logs(t: float) -> tuple[float, ...]:
        k, co2, h2s = amine_constants(amine, t)
        return tuple(math.log(v) if v > 0 else -math.inf for v in (k.first, k.second, k.sulfide, k.water, k.base, k.carbamate, co2, h2s))

    edge = min(max(T, AMINE_T[0]), AMINE_T[1])
    values, up, down = logs(edge), logs(edge + 0.05), logs(edge - 0.05)
    heats = tuple(R * edge * edge * (a - b) / 0.1 if a > -math.inf else 0.0 for a, b in zip(up, down))
    # The correlations are polynomials in 1/T: outside their range they continue with the heat of reaction of its end.
    return tuple(v + q / R * (1 / edge - 1 / T) for v, q in zip(values, heats)), heats


class Speciation:
    """Species of a solution in mol/L for given totals of amine, carbon and sulfur."""

    __slots__ = ("amine", "carbon", "sulfur", "h", "oh", "free_amine", "protonated", "carbamate", "bicarbonate", "carbonate", "free_co2", "bisulfide", "free_h2s")

    def __init__(self, ln_k: tuple[float, ...], amine: float, carbon: float, sulfur: float) -> None:
        k1, k2, ks, kw, kb, kc = (math.exp(v) for v in ln_k[:6])
        self.amine, self.carbon, self.sulfur = amine, carbon, sulfur

        def parts(h: float) -> tuple[float, float, float]:
            """Bicarbonate, free amine and what the charges miss."""
            a, d = h / k1 + 1 + k2 / h, 1 + h / kb
            if kc > 0:  # a (d + kc b) b + kc amine b = carbon (d + kc b)
                p, q, r = a * kc, a * d + kc * (amine - carbon), carbon * d
                root = math.sqrt(q * q + 4 * p * r)
                b = 2 * r / (q + root) if q >= 0 else (root - q) / (2 * p)
            else:
                b = carbon / a
            free = amine / (d + kc * b)
            return b, free, h + free * h / kb - kw / h - b * (1 + 2 * k2 / h) - kc * free * b - sulfur / (1 + h / ks)

        # In between, the charge rises steadily with h: Newton's method on ln h would do, but the bracket cannot fail.
        ln_h = brentq(lambda v: parts(math.exp(v))[2], -34.5, 2.3, xtol=1e-14, rtol=1e-15, maxiter=200)
        h = self.h = math.exp(ln_h)
        b, free, _ = parts(h)
        self.oh, self.free_amine, self.protonated, self.bicarbonate, self.carbonate, self.carbamate = kw / h, free, free * h / kb, b, k2 * b / h, kc * free * b
        # As shares of the total, so that they hold for a gas that is not there.
        self.free_co2 = (h / k1) / (h / k1 + 1 + k2 / h + kc * free)
        self.free_h2s = 1 / (1 + ks / h)
        self.bisulfide = sulfur * (1 - self.free_h2s)

    def extents(self) -> tuple[float, ...]:
        """mol/L of CO2 + H2O = HCO3- + H+, HCO3- = CO3-- + H+, H2S = HS- + H+, H2O = H+ + OH-, BH+ = B + H+, B + HCO3- = BCOO- + H2O."""
        return (self.bicarbonate + self.carbonate + self.carbamate, self.carbonate, self.bisulfide, self.oh, -self.protonated, self.carbamate)


class AmineLiquid(SplitPhase):
    """`caloric` is the liquid of the NRTL package for the same components; the acid gases are taken out before it is asked."""

    model_attributes = SplitPhase.model_attributes + ("solution",)

    def __init__(self, solution: "Solution", caloric: Any, gases: list[Any]) -> None:
        super().__init__(solution.ln_phis, caloric, gases, liquid=True, one_equation=False)
        self.solution = solution
        self.parts = self.h = None

    def to_TP_zs(self, T: float, P: float, zs: list[float]) -> "AmineLiquid":
        new = super().to_TP_zs(T, P, zs)
        new.solution = self.solution
        new.parts = new.h = None
        return new

    def _parts(self) -> Any:
        """The solvents and the species, which the fugacities and the enthalpy share."""
        if self.parts is None:
            self.parts = self.solution.parts(self.T, self.P, self.zs)
        return self.parts

    def lnphis(self) -> list[float]:
        if self._lnphis is None:
            self._lnphis = self.solution.ln_phis(self.T, self.P, self.zs, self._parts())
        return self._lnphis

    def H(self) -> float:
        if self.h is None:
            self.h = self.solution.enthalpy(self.T, self.P, self.zs, self._parts())
        return self.h

    def S(self) -> float:
        return (self.H() - self.G()) / self.T

    def Cp(self) -> float:
        up, down = (self.solution.enthalpy(self.T + d, self.P, self.zs) for d in (0.05, -0.05))
        return (up - down) / 0.1

    dH_dT = dH_dT_P = Cp

    def V(self) -> float:
        return self.solution.volume(self.T, self.P, self.zs)

    def dP_dV(self) -> float:
        return self.caloric.to(T=self.T, P=self.P, zs=self.solution.without_gas(self.zs)[0]).dP_dV()


class Solution:
    def __init__(self, cas: list[str], base: Any, gas: Any, constants: Any, props: Any) -> None:
        self.cas, self.base, self.gases = cas, base, props.HeatCapacityGases
        self.water, self.amine = cas.index(WATER), next(k for k, c in enumerate(cas) if c in AMINE_CAS)
        self.co2, self.h2s = (cas.index(c) if c in cas else None for c in (CO2, H2S))
        self.acid = [k for k in (self.co2, self.h2s) if k is not None]
        self.kind = AMINE_CAS[cas[self.amine]]
        self.volumes = [float(props.VolumeLiquids[k].T_dependent_property(298.15)) / _LITRE for k in (self.water, self.amine)]  # L/mol
        self.psat = props.VaporPressures[self.water]
        self.gas = gas
        self._saturated: dict[float, float] = {}

    def without_gas(self, zs: list[float]) -> tuple[list[float], float]:
        """The liquid without its acid gases, and its share."""
        acid = set(self.acid)
        rest = [0.0 if k in acid else max(z, 0.0) for k, z in enumerate(zs)]
        total = sum(rest)
        if total < 1e-9:  # a trial liquid made of acid gas alone
            rest[self.water] += 1e-9
            total = sum(rest)
        return [z / total for z in rest], total

    def species(self, T: float, zs: list[float]) -> tuple[Speciation, float]:
        """Species and the litres of solution per mole."""
        w, a = max(zs[self.water], 0.0), max(zs[self.amine], 0.0)
        litres = w * self.volumes[0] + a * self.volumes[1] + 1e-5 * (1 - w - a) + 1e-12
        c, s = (max(zs[k], 0.0) / litres if k is not None else 0.0 for k in (self.co2, self.h2s))
        return Speciation(_at(self.kind, T)[0], a / litres, c, s), litres

    def _water_factor(self, T: float, P: float) -> float:
        if T not in self._saturated:
            if len(self._saturated) > 5000:
                self._saturated.clear()
            self._saturated[T] = _saturation(self.gas, self.psat, T, 0.0, [float(k == self.water) for k in range(len(self.cas))], self.water)
        return self._saturated[T] + _V_WATER * P / (R * T)

    def parts(self, T: float, P: float, zs: list[float]) -> tuple[Any, float, Speciation, float]:
        rest, share = self.without_gas(zs)
        return (self.base.to(T=T, P=P, zs=rest), share, *self.species(T, zs))

    def ln_phis(self, T: float, P: float, zs: list[float], parts: Any = None) -> list[float]:
        base, share, s, litres = parts or self.parts(T, P, zs)
        out = [float(v) for v in base.lnphis()]  # γ Psat/P, or Henry's constant over P
        ln_k = _at(self.kind, T)[0]
        # Mole fractions among the species that are there: each bicarbonate and carbonate has taken a molecule of water, each carbamate one of amine.
        solvent = zs[self.water] + max(zs[self.amine], 0.0)
        water = max(zs[self.water] - litres * (s.bicarbonate + s.carbonate), 1e-3 * zs[self.water])
        amount = share - solvent + water + litres * (s.free_amine + s.protonated + s.carbamate + s.bicarbonate + s.carbonate + s.free_co2 * s.carbon + s.sulfur)
        out[self.water] += self._water_factor(T, P) + math.log(water / zs[self.water] / amount) if zs[self.water] > 0 else 0.0
        out[self.amine] += math.log((s.free_amine / s.amine if s.amine > 0 else 1.0) / amount)
        if self.co2 is not None:
            out[self.co2] = ln_k[6] + math.log(s.free_co2 / litres / P)
        if self.h2s is not None:
            out[self.h2s] = ln_k[7] + math.log(s.free_h2s / litres / P)
        return out

    def enthalpy(self, T: float, P: float, zs: list[float], parts: Any = None) -> float:
        base, share, s, litres = parts or self.parts(T, P, zs)
        heats = _at(self.kind, T)[1]
        h = share * base.H() + litres * sum(e * q for e, q in zip(s.extents(), heats))
        for k, q in ((self.co2, heats[6]), (self.h2s, heats[7])):
            if k is not None and zs[k] > 0:
                h += zs[k] * (float(self.gases[k].T_dependent_property_integral(298.15, T)) - q)
        return h

    def volume(self, T: float, P: float, zs: list[float]) -> float:
        rest, share = self.without_gas(zs)
        return share * self.base.to(T=T, P=P, zs=rest).V()


def pure_liquid(liquid: Any, gas: Any, psat: Any) -> Any:
    """ln φ of pure water with the same corrections as in the solution."""
    def logs(T: float, P: float, zs: list[float]) -> list[float]:
        return [float(liquid.to(T=T, P=P, zs=[1.0]).lnphis()[0]) + _saturation(gas, psat, T, P, [1.0], 0)]
    return logs


def _saturation(gas: Any, psat: Any, T: float, P: float, pure: list[float], k: int) -> float:
    """ln of the fugacity coefficient of saturated steam and the Poynting factor."""
    ps = psat.T_dependent_property(T)
    return gas.to(T=T, P=ps, zs=pure).lnphis()[k] + _V_WATER * (P - ps) / (R * T)


def range_issues(th: Any, states: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """Solutions outside the range of the constants, and those that hold more gas than the amine can bind."""
    if len(th.ids) < 2:
        return []
    solution = th.flasher.liquid.solution
    outside, loaded, rich = [], [], 0.0
    for sid, st in states.items():
        phase = th.split_phases(th.flash_raw(st.zs, P=st.P, H=st.H))[1] if st.VF is None or 0 < st.VF < 1 else st if st.VF == 0 else None
        if phase is None or phase.zs[solution.amine] < 1e-3:
            continue
        if not AMINE_T[0] - 10 <= st.T <= AMINE_T[1]:
            outside.append(sid)
        load = sum(phase.zs[k] for k in solution.acid) / phase.zs[solution.amine]
        if load > 1:
            loaded.append(sid)
            rich = max(rich, load)
    issues = []
    if outside:
        issues.append(("amine_range", {"streams": ", ".join(outside[:5]), "min": 288.15, "max": AMINE_T[1]}))
    if loaded:
        issues.append(("amine_overloaded", {"streams": ", ".join(loaded[:5]), "loading": round(rich, 2)}))
    if solution.kind == "mdea" and solution.h2s is not None:
        issues.append(("amine_mdea_uncertain", {}))
    return issues


class _NotFound(ValueError):
    pass


class AmineFlash(FlashVL):
    """Two phases of which the liquid is an `AmineLiquid`. Specifications: T–P, P–VF, T–VF, P–H and P–S."""

    def flash(self, zs: Any = None, **spec: Any) -> Any:
        given = {k: float(v) for k, v in spec.items() if v is not None}
        names = set(given)
        zs = [float(z) for z in zs]
        if names == {"T", "P"}:
            return self._tp(zs, given["T"], given["P"])
        if names in ({"P", "VF"}, {"T", "VF"}):
            return self._fraction(zs, given.get("T"), given.get("P"), given["VF"])
        if names in ({"P", "H"}, {"P", "S"}):
            name = "H" if "H" in names else "S"
            return self._energy(zs, given["P"], name, given[name])
        return super().flash(zs=zs, **spec)

    # ---- pieces

    def _logs(self, liquid: bool, T: float, P: float, x: Any) -> Any:
        phase = self.liquid if liquid else self.gas
        return np.array(phase.to(T=T, P=P, zs=[float(v) for v in x]).lnphis())

    def _state(self, zs: list[float], T: float, P: float, v: float, x: Any = None, y: Any = None) -> Any:
        gas = self.gas.to(T=T, P=P, zs=[float(a) for a in y]) if v > 0 or y is not None else None
        liquids = [self.liquid.to(T=T, P=P, zs=[float(a) for a in x])] if v < 1 or x is not None else []
        betas = [v, 1.0 - v] if gas is not None and liquids else [1.0]
        return EquilibriumState(T, P, zs, gas=gas, liquids=liquids, solids=[], betas=betas, flash_specs={"T": T, "P": P, "zs": zs},
                                flash_convergence={"iterations": 0, "err": 0.0}, constants=self.constants, correlations=self.correlations,
                                settings=self.settings, flasher=self)

    @staticmethod
    def _split(z: Any, ln_k: Any, v: float) -> tuple[Any, Any]:
        k = np.exp(np.clip(ln_k, -60, 60))
        x = z / (1 + v * (k - 1))
        return x, k * x

    @staticmethod
    def _share(z: Any, ln_k: Any) -> float:
        """Vapour fraction of the Rachford–Rice equation, held at 0 or 1 where only one phase is left."""
        k = np.exp(np.clip(ln_k, -30, 30))

        def f(v: float) -> float:
            return float((z * (k - 1) / (1 + v * (k - 1))).sum())
        if f(0.0) <= 0:
            return 0.0
        if f(1.0) >= 0:
            return 1.0
        return float(brentq(f, 0.0, 1.0, xtol=1e-15, rtol=1e-14))

    def _liquid_beside(self, T: float, P: float, z: Any, start: Any = None) -> tuple[Any, float]:
        """The liquid that would condense first from a gas z, and Σ x (above 1: it does condense)."""
        ln_v = self._logs(False, T, P, z)
        x = np.zeros(len(z))
        solvents = [self.liquid.solution.water, self.liquid.solution.amine]
        x[solvents] = z[solvents] + 1e-300
        x = start.copy() if start is not None else x / x.sum()
        total, before = 0.0, None
        for _ in range(200):
            new = z * np.exp(np.clip(ln_v - self._logs(True, T, P, x), -300, 300))
            total = float(new.sum())
            new /= total
            change = np.abs(new - x).max()
            x = np.where(new > 0, np.exp(0.6 * np.log(np.maximum(x, 1e-300)) + 0.4 * np.log(np.maximum(new, 1e-300))), 0.0)
            x /= x.sum()
            if change < 1e-10 and before is not None and abs(total / before - 1) < 1e-10:
                break
            before = total
        return x, total

    def _start(self, z: Any, T: float, P: float) -> tuple[Any, float]:
        """ln K and the vapour fraction by damped substitution, from a liquid that holds what the solvents can."""
        x = z.copy()
        ln_k = self._logs(True, T, P, x) - self._logs(False, T, P, z)
        v = self._share(z, ln_k)
        for count in range(60):
            v = self._share(z, ln_k)
            x, y = self._split(z, ln_k, v)
            x, y = x / x.sum(), y / y.sum()
            new = self._logs(True, T, P, x) - self._logs(False, T, P, y)
            step = np.clip(new - ln_k, -3, 3)
            ln_k = ln_k + 0.3 * step
            if count > 5 and np.abs(np.where(z > 0, step, 0)).max() < 0.05:
                break
        return ln_k, v

    def _newton(self, z: Any, ln_k: Any, v: float, T: float, P: float, extra: Any = None) -> tuple[Any, float, float, float]:
        """ln K, v, T and P of two phases. Without `extra` T and P are given; with it, `extra(x, y, v, T, P)` has to vanish too and the last unknown is
        named by its attribute `unknown` ("T" or "P"). Fixed vapour fraction: `extra.v`."""
        c = len(z)
        present = z > 0
        fixed_v = getattr(extra, "v", None)
        unknown = getattr(extra, "unknown", None)

        def unpack(X: Any) -> tuple[Any, float, float, float]:
            moved = math.exp(X[c]) if unknown and fixed_v is not None else math.exp(X[c + 1]) if unknown else None
            return X[:c], fixed_v if fixed_v is not None else float(X[c]), moved if unknown == "T" else T, moved if unknown == "P" else P

        def residual(X: Any) -> Any:
            lk, vf, t, p = unpack(X)
            x, y = self._split(z, lk, vf)
            if min(x.min(), y.min()) < 0 or not (150 < t < 700):
                raise _NotFound("composition")
            rr = float(y.sum() - x.sum())
            x, y = x / x.sum(), y / y.sum()
            out = [*np.where(present, lk - self._logs(True, t, p, x) + self._logs(False, t, p, y), 0.0), rr]
            if extra is not None and fixed_v is None:
                out.append(extra(x, y, vf, t, p))
            return np.array(out)

        X = np.array([*ln_k] + ([] if fixed_v is not None else [v]) + ([math.log(T if unknown == "T" else P)] if unknown else []))
        r = residual(X)
        for _ in range(40):
            size = np.abs(r).max()
            if size < 1e-11:
                break
            J = np.empty((len(r), len(X)))
            for k in range(len(X)):
                d = 1e-6
                moved = X.copy()
                moved[k] += d if k != c or fixed_v is not None or v < 0.5 else -d
                d = moved[k] - X[k]
                J[:, k] = (residual(moved) - r) / d
            for k in np.flatnonzero(~present):
                J[k] = 0.0
                J[k, k] = 1.0
            step = np.linalg.solve(J, -r)
            step *= min(1.0, 2.0 / max(np.abs(step[:c]).max(), 1e-300))
            if fixed_v is None:
                vf = X[c]
                room = 1 - vf if step[c] > 0 else vf
                if abs(step[c]) > room:
                    step *= 0.9 * room / abs(step[c])
            if unknown:
                step *= min(1.0, 0.1 / max(abs(step[-1]), 1e-300)) if unknown == "T" else 1.0
            for half in range(12):
                try:
                    trial = residual(X + step * 0.5**half)
                except (_NotFound, ValueError, ArithmeticError):
                    continue
                if np.abs(trial).max() < size * (1 - 0.1 * 0.5**half) or size < 1e-9:
                    break
            else:
                raise _NotFound("no step")
            X, r = X + step * 0.5**half, trial
        if np.abs(r).max() > 1e-8:
            raise _NotFound("not converged")
        return unpack(X)

    # ---- specifications

    def _boiling(self, z: Any, T: float, P: float) -> float:
        """Σ z K of a liquid z: above 1 it gives off vapour."""
        ln_l = self._logs(True, T, P, z)
        y = z * np.exp(np.clip(ln_l, -300, 300))
        if y.sum() < 0.5:
            return float(y.sum())
        for _ in range(4):
            y = z * np.exp(np.clip(ln_l - self._logs(False, T, P, y / y.sum()), -300, 300))
        return float(y.sum())

    def _tp(self, zs: list[float], T: float, P: float) -> Any:
        z = np.array(zs)
        if self._boiling(z, T, P) <= 1:
            return self._state(zs, T, P, 0.0, x=z)
        x, condensing = self._liquid_beside(T, P, z)
        if condensing <= 1:
            return self._state(zs, T, P, 1.0, y=z)
        ln_k, v = self._start(z, T, P)
        ln_k, v, _, _ = self._newton(z, ln_k, min(max(v, 1e-9), 1 - 1e-9), T, P)
        return self._both(zs, z, ln_k, v, T, P)

    def _both(self, zs: list[float], z: Any, ln_k: Any, v: float, T: float, P: float) -> Any:
        self.last = T
        self.near = (z, ln_k, v, T, P)
        x, y = self._split(z, ln_k, v)
        return self._state(zs, T, P, v, x / x.sum(), y / y.sum())

    def _fraction(self, zs: list[float], T: float | None, P: float | None, v: float) -> Any:
        """Bubble point (v = 0), dew point (v = 1) or a state between them; T or P is None."""
        z = np.array(zs)

        def at(u: float) -> tuple[float, float]:
            return (u, P) if T is None else (T, math.exp(-u))  # type: ignore[return-value]

        def boils(u: float) -> float:
            t, p = at(u)
            ln_l = self._logs(True, t, p, z)
            y = z * np.exp(np.clip(ln_l, -300, 300))
            for _ in range(8):
                y = z * np.exp(np.clip(ln_l - self._logs(False, t, p, y / y.sum()), -300, 300))
            return math.log(y.sum())

        dew: list[Any] = [None]

        def dry(u: float) -> float:
            t, p = at(u)
            dew[0], total = self._liquid_beside(t, p, z, dew[0])
            return -math.log(total)

        def crossing(f: Any) -> float:
            """Both rise with temperature and with falling pressure."""
            step, u = (15.0, 330.0) if T is None else (1.0, -math.log(2e5))
            low, high = (230.0, 640.0) if T is None else (-math.log(5e7), -math.log(1e-3))
            up = f(u) < 0
            for _ in range(60):
                w = min(max(u + (step if up else -step), low), high)
                if (f(w) < 0) != up:
                    return float(brentq(f, min(u, w), max(u, w), xtol=1e-11 * max(1.0, abs(w)), rtol=1e-14))
                if w in (low, high):
                    break
                u = w
            raise ValueError("no bubble or dew point")

        if v <= 0:
            t, p = at(crossing(boils))
            y = z * np.exp(np.clip(self._logs(True, t, p, z), -300, 300))
            for _ in range(8):
                y = z * np.exp(np.clip(self._logs(True, t, p, z) - self._logs(False, t, p, y / y.sum()), -300, 300))
            return self._state(zs, t, p, 0.0, z, y / y.sum())
        if v >= 1:
            t, p = at(crossing(dry))
            return self._state(zs, t, p, 1.0, self._liquid_beside(t, p, z)[0], z)

        def vapor(u: float) -> float:
            return self._tp(zs, *at(u)).VF - v

        u = crossing(vapor)
        found = self._tp(zs, *at(u))
        return found if found.phase_count == 2 else self._state(zs, *at(u), v, z, z)

    def _alone(self, liquid: bool, z: Any, P: float, name: str, value: float) -> float:
        """The temperature at which one phase alone has the value of H or S."""
        phase, T = self.liquid if liquid else self.gas, getattr(self, "last", 330.0)
        zs = [float(v) for v in z]

        def miss(t: float) -> float:
            return float(getattr(phase.to(T=t, P=P, zs=zs), name)() - value)

        f, slope = miss(T), 80.0 if name == "H" else 80.0 / T
        for _ in range(40):
            new = min(max(T - min(max(f / slope, -60.0), 60.0), 180.0), 1500.0)
            if abs(new - T) < 1e-10 * T:
                return new
            g = miss(new)
            if new == T or (g - f) / (new - T) <= 0:
                break
            T, f, slope = new, g, (g - f) / (new - T)
        raise _NotFound(name)

    def _energy(self, zs: list[float], P: float, name: str, value: float) -> Any:
        """The state with the given H or S: one phase if it is stable at its temperature, otherwise two."""
        z = np.array(zs)
        for liquid in (True, False):
            try:
                T = self._alone(liquid, z, P, name, value)
                if liquid and self._boiling(z, T, P) <= 1 or not liquid and self._liquid_beside(T, P, z)[1] <= 1:
                    self.last = T
                    return self._state(zs, T, P, 0.0, x=z) if liquid else self._state(zs, T, P, 1.0, y=z)
            except (ValueError, ArithmeticError):
                continue

        class Balance:
            unknown = "T"

            def __call__(balance, x: Any, y: Any, v: float, t: float, p: float) -> float:
                parts = [getattr(phase.to(T=t, P=p, zs=[float(a) for a in c]), name)() for phase, c in ((self.liquid, x), (self.gas, y))]
                return float(((1 - v) * parts[0] + v * parts[1] - value) / (R * 300 if name == "H" else R))

        def settled(ln_k: Any, v: float, T: float) -> Any:
            ln_k, v, T, _ = self._newton(z, ln_k, v, T, P, Balance())
            return self._both(zs, z, ln_k, v, T, P)

        near = getattr(self, "near", None)
        if near is not None and np.abs(near[0] - z).max() < 0.1 and 0.5 < near[4] / P < 2:
            try:
                return settled(near[1], near[2], near[3])
            except (_NotFound, np.linalg.LinAlgError, ValueError, ArithmeticError):
                pass
        scale = 75.0 if name == "H" else 0.2

        def miss(t: float) -> float:
            return float((getattr(self._tp(zs, t, P), name)() - value) / scale)

        T = getattr(self, "last", 320.0)
        f, step = miss(T), 5.0
        low = high = T
        while f and (miss(low) > 0 if f > 0 else miss(high) < 0):
            if f > 0:
                low = max(low - step, 200.0)
            else:
                high = min(high + step, 1500.0)
            step *= 2
            if step > 5000:
                raise ValueError(f"no temperature with this {name}")
        T = float(brentq(miss, low, high, xtol=2.0, rtol=1e-14)) if high > low else T
        state = self._tp(zs, T, P)
        if state.phase_count == 2:
            try:
                return settled(self.near[1], self.near[2], T)
            except (_NotFound, np.linalg.LinAlgError, ValueError, ArithmeticError):
                pass
        T = self.last = float(brentq(miss, low, high, xtol=1e-11, rtol=1e-14)) if high > low else T
        return self._tp(zs, T, P)
