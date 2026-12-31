"""Fugacity coefficients at one temperature and pressure for many compositions, and the stability test that asks for them (T1313).

Four fifths of the time of a flowsheet with a cubic equation of state went into the search for a further phase
(Michelsen, *Fluid Phase Equilibria* 9 (1982) 1), which `thermo` makes at every temperature that a P–H flash tries.
Each of its steps needs ln φ at another composition, and `thermo` builds a complete phase for that, with the
temperature derivatives, enthalpy, entropy and heat capacity of the mixture.

The classes here calculate ln φ alone. What depends on the temperature only is kept in the phase that is asked.
**Every operation is the one of `thermo`, in its order**, so the numbers are the same to the last bit; the tests hold
this. Whatever is not covered goes to `thermo` as before.
"""

from __future__ import annotations

from copy import copy
from math import exp, isinf, isnan, log
from typing import Any

from chemicals.rachford_rice import flash_inner_loop
from fluids.numerics import UnconvergedError, trunc_exp, trunc_log
from thermo import CEOSGas, CEOSLiquid, FlashVL, NRTL, PRMIX, SRKMIX, UNIFAC
from thermo.eos import R_inv
from thermo.eos_mix_methods import PR_lnphis, SRK_lnphis
from thermo.eos_volume import volume_solutions_halley
from thermo.flash.flash_utils import dew_bubble_Michelsen_Mollerup, dew_bubble_newton_zs
from thermo.nrtl import nrtl_gammas, nrtl_xj_Gs_jis_and_Gs_taus_jis


class QuickCubic:
    """`lnphis_at_zs` of Peng–Robinson and Soave–Redlich–Kwong phases."""

    __slots__ = ()

    def _pairs(self) -> tuple[Any, ...] | None:
        """(a α)_i, (a α)_ij below the diagonal and b_i at the temperature of the phase."""
        try:
            return self._quick
        except AttributeError:
            pass
        found, eos = None, self.eos_mix
        if self.eos_class in (PRMIX, SRKMIX) and type(eos) is self.eos_class and not self.vectorized and eos.N > 1 and eos.T == self.T and hasattr(eos, "a_alpha_roots"):
            roots = eos.a_alpha_roots
            found = (eos.a_alphas, [[eos.one_minus_kijs[i][j] * (roots[i] * roots[j]) for j in range(i)] for i in range(eos.N)], eos.bs)
        self._quick = found
        return found

    def lnphis_at_zs(self, zs: list[float], most_stable: bool = False) -> list[float]:
        pairs = self._pairs()
        if pairs is None:
            return super().lnphis_at_zs(zs, most_stable)
        a_alphas, below, bs = pairs
        T, P, N = self.T, self.P, len(bs)
        rows = [0.0] * N
        a_alpha = 0.0
        for i in range(N):
            z = zs[i]
            a = a_alphas[i]
            if a == 0.0 or z == 0.0:
                continue
            row, j = rows[i], 0
            for a_ij in below[i]:
                t = a_ij * z
                rows[j] += t
                row += zs[j] * a_ij
                t *= zs[j]
                a_alpha += t + t
                j += 1
            t = a * z
            rows[i] = row + t
            a_alpha += t * z
        if self.eos_class is PRMIX:
            b = 0.0
            for i in range(N):
                b += bs[i] * zs[i]
            roots, ln_phi = volume_solutions_halley(T, P, b, 2.0 * b, -b * b, a_alpha), PR_lnphis
        else:
            b = sum([bi * zi for bi, zi in zip(bs, zs)])
            roots, ln_phi = volume_solutions_halley(T, P, b, b, 0.0, a_alpha), SRK_lnphis
        found = [V for V in roots if V > b]
        if not found:
            return super().lnphis_at_zs(zs, most_stable)  # says what is wrong
        V = max(found) if self.is_gas else min(found)
        return ln_phi(T, P, P * V * R_inv / T, b, a_alpha, bs, rows, N)


class QuickGas(QuickCubic, CEOSGas):
    __slots__ = ()


class QuickLiquid(QuickCubic, CEOSLiquid):
    __slots__ = ()


def _unifac(model: Any) -> Any:
    """xs → γ of UNIFAC or its Dortmund form at the temperature of `model`."""
    psis, columns = model.psis(), list(zip(*model.psis()))
    pure, vs, Qs = list(zip(*model.lnGammas_subgroups_pure())), model.vs, model.Qs
    counts = list(zip(*vs))  # groups of each component
    rs, qs = model.rs, model.qs
    powers = model.rs_34 if model.version == 1 else None

    def over(values: list[float], xs: list[float]) -> list[float]:
        total = 0.0
        for v, x in zip(values, xs):
            total += v * x
        inverse = 1.0 / total
        return [v * inverse for v in values]

    def gammas(xs: list[float]) -> list[float]:
        shares, total = [], 0.0
        for row in vs:
            t = 0.0
            for v, x in zip(row, xs):
                t += v * x
            shares.append(t)
            total += t
        inverse = 1.0 / total
        shares = [s * inverse for s in shares]
        total = 0.0
        for s, Q in zip(shares, Qs):
            total += s * Q
        inverse = 1.0 / total
        thetas = [Q * s * inverse for s, Q in zip(shares, Qs)]
        sums = []
        for column in columns:
            t = 0.0
            for theta, psi in zip(thetas, column):
                t += theta * psi
            sums.append(t)
        ratios = [theta * (1.0 / t) for theta, t in zip(thetas, sums)]
        groups = []
        for row, Q, t in zip(psis, Qs, sums):
            last = 1.0
            for ratio, psi in zip(ratios, row):
                last -= ratio * psi
            groups.append(Q * (last - log(t)))
        V, F = over(rs, xs), over(qs, xs)
        out = []
        for i, V_mod in enumerate(V if powers is None else over(powers, xs)):
            residual = 0.0
            for v, g, g_pure in zip(counts[i], groups, pure[i]):
                residual += v * (g - g_pure)
            V_F = V[i] / F[i]
            out.append(exp(residual + (1.0 - V_mod + log(V_mod) - 5.0 * qs[i] * (1.0 - V_F + log(V_F)))))
        return out

    return gammas


def activity_ln_phi(phase: Any) -> Any:
    """zs → ln φ of a liquid with activity coefficients at the temperature and pressure of `phase`, or None if this is not covered."""
    if phase.has_henry_components or phase.composition_independent or getattr(phase, "vectorized", False):
        return None
    model, N, T, P_inv = phase.GibbsExcessModel, phase.N, phase.T, 1.0 / phase.P
    if model.T != T:
        return None
    model.gammas()  # leaves in the model what depends on the temperature only
    Psats, Poyntings, phis_sat = phase.Psats(), phase.Poyntings(), phase.phis_sat()
    if min(Psats) <= 0.0:
        return None
    if type(model) is NRTL and not model.vectorized:
        taus, Gs, Gs_transposed, Gs_taus_transposed = model.taus(), model.Gs(), model.Gs_transposed(), model.Gs_taus_transposed()

        def gammas(zs: list[float]) -> list[float]:
            sums, weighted = [0.0] * N, [0.0] * N
            nrtl_xj_Gs_jis_and_Gs_taus_jis(N, zs, Gs, taus, Gs_transposed, Gs_taus_transposed, sums, weighted)
            return nrtl_gammas(zs, N, Gs, taus, [1.0 / s for s in sums], weighted, [0.0] * N)
    elif type(model) is UNIFAC and not model.vectorized and not model.skip_comb and model.version != 4 and N > 1:
        gammas = _unifac(model)
    else:
        def gammas(zs: list[float]) -> list[float]:
            return model.to_T_xs(T, zs).gammas()

    def ln_phi(zs: list[float]) -> list[float]:
        found = gammas(zs)
        return [log(found[i] * Psats[i] * Poyntings[i] * phis_sat[i] * P_inv) for i in range(N)]

    return ln_phi


class QuickActivity:
    """For liquids with activity coefficients: `lnphis_at_zs` with the parts that depend on temperature and pressure kept."""

    def lnphis_at_zs(self, zs: list[float], most_stable: bool = False) -> list[float]:
        try:
            quick = self._quick
        except AttributeError:
            quick = self._quick = activity_ln_phi(self)
        if quick is not None:
            try:
                return quick(zs)
            except (ArithmeticError, ValueError):
                pass
        return super().lnphis_at_zs(zs, most_stable)


def _trial(P: float, zs: list[float], fugacities: list[float], w: list[float], ln_phi: Any, passes: int, tolerance: float) -> tuple[Any, ...] | None:
    """One trial phase from the composition `w` by successive substitution: (sum of its amounts, K, composition, ln φ, whether
    the split can be calculated); None if it does not converge. `stability_iteration_Michelsen` of `thermo` without the split at the end."""
    N = len(zs)
    for f in fugacities:
        if isinf(f):
            return 1e100, [0.0] * N, w, None, False
    Ks = [w[i] / zs[i] if zs[i] != 0.0 else 0.0 for i in range(N)]
    total = inverse = 1.0
    for _ in range(passes):
        logs = ln_phi(w)
        error = 0.0
        try:
            phis = [exp(v) for v in logs]
        except OverflowError:
            phis = [trunc_exp(v) for v in logs]
        for i in range(N):
            f = P * w[i] * phis[i]
            if f != 0.0:
                c = fugacities[i] / f * inverse
                Ks[i] *= c
                error += (c - 1.0) * (c - 1.0)
        if error < tolerance:
            return total, Ks, w, logs, not isinf(error)
        w = [K * z for K, z in zip(Ks, zs)]
        total = 0.0
        for x in w:
            total += x
        if total == 0.0:
            return total, Ks, w, logs, not isinf(error)
        inverse = 1.0 / total
        w = [x * inverse for x in w]
        if not 1e-300 < total < 1e300 and any(isnan(x) for x in w):
            return None
    return None


class QuickFlash(FlashVL):
    """`FlashVL` whose stability test uses the quick ln φ, and calculates the split of a trial phase only where it is looked at."""

    def provisional_bubbles(self) -> QuickFlash:
        """Reuse the ordinary P-VF guesses and bubble solvers, without their stability check.

        The bounded solver uses stability inside its own search and stays on the full path.
        The caller must check every final stage and retry cold on failure.
        """
        provisional = copy(self)
        provisional.bubble_P_flash_algos = [dew_bubble_Michelsen_Mollerup, dew_bubble_newton_zs]
        provisional.stability_test_Michelsen = lambda *args, **kwargs: (True, None)
        return provisional

    def stability_test_Michelsen(self, T: float, P: float, zs: list[float], min_phase: Any, other_phase: Any,
                                 existing_comps: Any = None, skip: Any = None, expect_liquid: bool = False, expect_aqueous: bool = False,
                                 handle_iffy: bool = False, lowest_dG: bool = False, highest_comp_diff: bool = False,
                                 min_comp_diff: Any = None, all_solutions: bool = False) -> Any:
        if skip is not None or handle_iffy or lowest_dG or highest_comp_diff or all_solutions or min_phase.vectorized:
            return super().stability_test_Michelsen(
                T, P, zs, min_phase, other_phase, existing_comps=existing_comps, skip=skip, expect_liquid=expect_liquid,
                expect_aqueous=expect_aqueous, handle_iffy=handle_iffy, lowest_dG=lowest_dG, highest_comp_diff=highest_comp_diff,
                min_comp_diff=min_comp_diff, all_solutions=all_solutions)
        if min_phase.T != T or min_phase.P != P:
            min_phase = min_phase.to_TP_zs(T=T, P=P, zs=zs)
        if other_phase.T != T or other_phase.P != P:
            other_phase = other_phase.to_TP_zs(T=T, P=P, zs=zs)
        guesses = self.stab.incipient_guesses(T, P, zs, expect_liquid=expect_liquid, expect_aqueous=expect_aqueous,
                                              existing_phases=len(existing_comps) if existing_comps is not None else 0)
        known = [zs] if existing_comps is None else existing_comps
        N, feed, fugacities = self.N, min_phase.zs, min_phase.fugacities_lowest_Gibbs()

        def ln_phi(x: list[float]) -> list[float]:
            return other_phase.lnphis_at_zs(x, most_stable=True)

        for number, start in enumerate(guesses):
            try:
                trial = _trial(P, feed, fugacities, start, ln_phi, self.PT_STABILITY_MAXITER, self.PT_STABILITY_XTOL)
            except UnconvergedError:
                continue
            if trial is None:
                continue
            total, Ks, w, logs, split = trial
            apart = abs(total - 1.0)
            if apart < 1e-9 or apart > 1e20 or not split:  # the feed itself
                continue
            size = 0.0
            for K in Ks:
                ln_k = trunc_log(K)
                size += ln_k * ln_k
            if size < 1e-7 or isinf(size):
                continue
            if _outside(feed, Ks):
                continue
            try:
                share, rest, new = flash_inner_loop(feed, Ks)
            except Exception:  # noqa: BLE001 — as `thermo`: so close to the feed that there is no split
                continue
            if zs == rest or any(_alike(x, new, N) for x in known):
                continue
            if share < -1e-6 or share > 1.0 + 1e-6:
                continue
            dG = 0.0
            if share != 0.0:
                for i in range(N):
                    dG += w[i] * (trunc_log(w[i]) + logs[i])
                dG *= share
            return False, (rest, new, share, self.stab.incipient_guess_name(number, expect_liquid=expect_liquid), number, apart, size, dG)
        return True, (None,) * 8


def _outside(zs: list[float], Ks: list[float]) -> bool:
    """Whether the share of the new phase in the split is certainly below 0 or above 1, so that it need not be calculated:
    the sign of the Rachford–Rice function, which falls from pole to pole, a little beyond either end."""
    for share, sign in ((-1e-5, 1.0), (1.0 + 1e-5, -1.0)):
        rest = 0.0
        for z, K in zip(zs, Ks):
            if z != 0.0:
                part = 1.0 + share * (K - 1.0)
                if part <= 0.0:  # beyond the pole
                    break
                rest += z * (K - 1.0) / part
        else:
            if rest * sign < -1e-9:
                return True
    return False


def _alike(x: list[float], y: list[float], N: int) -> bool:
    if sum([abs(x[i] - y[i]) for i in range(N)]) / N < 1e-4:
        return True
    return sum([abs(1.0 - (x[i] / (y[i] if y[i] != 0.0 else 1))) for i in range(N)]) / N < 0.02
