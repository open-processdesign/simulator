"""Phases of a mixture at given temperature and pressure: vapour, up to two liquids (T514) and pure solids (T358).

`thermo` starts its search for a second liquid from few compositions and takes the vapour and liquid that a
two-phase flash returned for settled. For water with a hydrocarbon it then reports vapour and one liquid where
two liquids exist. This search adds one phase at a time and tests again after each:

- **Stability** (Michelsen, *Fluid Phase Equilibria* 9 (1982) 1). A phase in equilibrium has the potentials
  d_i = ln x_i + ln φ_i(x). The state is unstable if amounts W exist with
  1 + Σ W_i (ln W_i + ln φ_i(W) − d_i − 1) < 0. The search starts from a gas with φ = 1 and from liquids that
  are nearly pure in one component, for every component: liquids that do not mix are each rich in one of them.
- **Split** (Michelsen, *Computers & Chemical Engineering* 18 (1994) 545). For fixed φ the amounts β of the phases
  minimise Σ β_j − Σ z_i ln Σ_j β_j / φ_ij with β ≥ 0. A phase whose amount falls to zero leaves. φ is then
  updated until it stays, with the dominant-eigenvalue acceleration.
- **Pure solids.** The solid of component i sets a ceiling for its potential, ln k_i = ln (f_solid / P). With
  E_i = Σ_j β_j / φ_ij the potential in the fluid is ln (z_i / E_i). Below the ceiling the function above holds. Above it
  the solid takes what is too much, z_i − k_i E_i, and the term −z_i ln E_i goes on as its tangent, −k_i E_i. The
  function stays convex with one unknown per fluid phase, so solids come and go without a choice of phases.

`SplitFlash` uses the search for every stream of a mixture that can form two liquids; `split_pairs` finds them.
A light gas such as nitrogen can form a liquid of its own beside another one only near its critical temperature or
below it. Such pairs (`cold_pairs`) count there and not in warmer streams (T1070).
Both liquids together are the liquid of the stream, as in the outlet of a drum without a boot. With P and H, S or
the vapour fraction given, the temperature is searched. Two components with two liquids boil at one temperature,
where H jumps: there the state is the mixture of both ends of the jump that has the H asked for, which is again an
equilibrium of the same phases.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
from thermo import EquilibriumState, IdealGas
from thermo.phase_identification import identify_sort_phases

from .dense_phases import as_gas
from .quick_phases import QuickActivity, QuickCubic, QuickFlash

_UNSTABLE = 1e-9
_SETTLED = 1e-13  # change of ln φ
_ACCEPTED = 1e-8  # the same, when round-off of the model stops the iteration earlier
_PASSES = 300
_MOST = math.exp(700.0)  # largest share z/E, against overflow
_COLDEST = 60.0  # K, lowest temperature of a search
_COLD = 1.05  # a liquid rich in a gas such as nitrogen ends a little above the critical temperature of that gas


@dataclass
class Part:
    gas: bool
    amount: float  # mol per mol of mixture
    xs: list[float]
    phase: Any


class NotSettled(ValueError):
    pass


class _Mixture:
    def __init__(self, gas: Any, liquid: Any, zs: list[float], T: float, P: float) -> None:
        self.models = {True: gas, False: liquid}
        self.T, self.P = T, P
        self.present = np.array([z > 0 for z in zs])
        self.z = np.array(zs, dtype=float)[self.present]
        self.all = bool(self.present.all())
        self.quick: dict[bool, Any] = {}  # ln φ of a composition at this T and P, where the phase offers a short way (T1313)

    def logs(self, gas: bool, x: list[float]) -> list[float]:
        """`ln_phi` from and to plain numbers."""
        quick = self.quick.get(gas)
        if quick is None or not self.all:
            return self.ln_phi(gas, np.array(x)).tolist()
        return [float(v) for v in quick(x)]

    def full(self, x: Any) -> list[float]:
        if self.all:
            return x.tolist()
        out = np.zeros(len(self.present))
        out[self.present] = x
        return [float(v) for v in out]

    def phase(self, gas: bool, x: Any) -> Any:
        return self.models[gas].to(T=self.T, P=self.P, zs=self.full(x))

    def is_gas(self, gas: bool, x: Any) -> bool:
        """An equation of state may have one root only, which then counts for both models: its volume names it."""
        a, b = self.ln_phi(True, x), self.ln_phi(False, x)
        if np.abs(a - b).max() > 1e-9:
            return gas
        z = self.P * float(self.phase(gas, x).V()) / (8.31446 * self.T)
        if z <= 0.4:
            return False
        # A cold liquid or one of large molecules at high pressure has a z like that of a gas, but it can hardly be compressed.
        step = 1e-4
        denser = self.models[gas].to(T=self.T, P=self.P * (1.0 + step), zs=self.full(x))
        return -math.log(self.P * (1.0 + step) * float(denser.V()) / (8.31446 * self.T * z * (1.0 + step))) / step > 0.05

    def ln_phi(self, gas: bool, x: Any) -> Any:
        quick = self.quick.get(gas)
        if quick is None:
            phase = self.phase(gas, x)
            logs = phase.lnphis()
            if type(phase) is IdealGas:
                self.quick[gas] = lambda zs: logs
            elif isinstance(phase, (QuickCubic, QuickActivity)):
                self.quick[gas] = phase.lnphis_at_zs
        else:
            logs = quick(self.full(x))
        logs = np.array(logs, dtype=float)
        return logs if self.all else logs[self.present]


def _stationary(mix: _Mixture, d: Any, known: list[tuple[bool, Any]], gas: bool, x: Any) -> tuple[float, Any]:
    """Successive substitution from x: how far the tangent plane lies above the phase that it ends at, for the best amount of it, and its composition."""
    # Plain numbers wherever the operation is exact on them: most time went into calls on arrays of a few elements (T1314).
    d, x = d.tolist(), x.tolist()
    there = [y.tolist() for g, y in known if g == gas]
    for _ in range(60):
        ln_phi = mix.logs(gas, x)
        if not all(map(math.isfinite, ln_phi)):
            break
        w = np.exp([a - b for a, b in zip(d, ln_phi)])
        total = float(w.sum())
        new = [v / total for v in w.tolist()] if total else (w / total).tolist()
        moved = _apart(new, x)
        x = new
        if any(_apart(y, x) < 1e-6 for y in there):
            break  # back at a phase that is there already
        if moved < 1e-9:
            break
    ln_phi, d, x = np.array(mix.logs(gas, x)), np.array(d), np.array(x)
    return -float(np.sum(x * (np.log(np.maximum(x, 1e-300)) + ln_phi - d))), x


def _apart(x: list[float], y: list[float]) -> float:
    """Largest difference of two compositions; nan if there is one, as with arrays."""
    apart = [abs(a - b) for a, b in zip(x, y)]
    return math.nan if any(v != v for v in apart) else max(apart)


def _missing_phase(mix: _Mixture, d: Any, known: list[tuple[bool, Any]], limit: float = _UNSTABLE) -> tuple[bool, Any] | None:
    """Composition of a phase that lowers the Gibbs energy, or None: the one with the lowest sum of the search."""
    n = len(d)
    trials = [(True, np.exp(d - d.max()))]
    trials += [(False, np.where(np.arange(n) == k, 1.0, 1e-3)) for k in range(n)]
    best: tuple[float, bool, Any] | None = None
    for gas, start in trials:
        try:
            found = _stationary(mix, d, known, gas, start / start.sum())
        except (ValueError, ArithmeticError):  # the equation has no state at a composition on the way: no such phase from this start
            continue
        if found[0] > limit and (best is None or found[0] > best[0]):
            best = found[0], gas, found[1]
    return None if best is None else (best[1], best[2])


def _share(z: Any, e: Any, most: Any) -> Any:
    """z/E of every component, or the ceiling that its solid sets."""
    with np.errstate(divide="ignore"):
        return np.minimum(z / e, most)


def _amounts(z: Any, ln_phi: Any, start: Any, ceiling: Any) -> Any:
    """β ≥ 0 for the rows of ln φ, one per phase (Newton's method with an active set)."""
    if np.isinf(ceiling).all():
        return _fluid_amounts(z, ln_phi, start)
    scale = ln_phi.min(axis=0)
    a = np.exp(scale - ln_phi)  # 1/φ over the largest 1/φ of the component: 0…1
    most = np.exp(np.minimum(ceiling - scale, 700.0))
    frozen = np.isfinite(ceiling)
    from_here = np.where(frozen, z / most, 0.0)  # E below which the solid is there

    def value(b: Any) -> float:
        e = b @ a
        if np.any(e[~frozen] <= 0):
            return math.inf
        inside = np.maximum(e, from_here)
        return float(b.sum() - np.sum(z * np.log(inside)) - np.sum(np.where(e < from_here, most * (e - from_here), 0.0)))

    # 1/φ is scaled per component, which adds a constant to the function only.
    b = np.maximum(start, 0.0)
    if not np.all((b @ a)[~frozen] > 0):
        b = np.full(len(start), 1.0 / len(start))
    active, left = b > 0, None
    for _ in range(200):
        e = b @ a
        w = _share(z, e, most)
        gradient = 1.0 - a @ w
        # An absent phase returns if the function falls with its amount: one at a time, and not the one that has just left.
        waiting = [j for j in range(len(b)) if not active[j] and gradient[j] < -1e-13 and j != left]
        if waiting:
            active[min(waiting, key=lambda j: gradient[j])] = True
        k = np.flatnonzero(active)
        if not len(k):
            break  # only solids
        curved = e > from_here
        hessian = (a[k][:, curved] * (z / np.where(curved, e, 1.0) ** 2)[curved]) @ a[k][:, curved].T
        step = np.zeros(len(b))
        try:
            size = np.sqrt(np.diag(hessian))  # a phase of a trace component is steeper by many orders
            size = np.where(size > 0, size, 1.0)
            step[k] = -np.linalg.solve(hessian / np.outer(size, size) + 1e-14 * np.eye(len(k)), gradient[k] / size) / size
        except np.linalg.LinAlgError as exc:
            raise NotSettled("amounts of the phases") from exc
        if np.any(frozen):  # where solids fix most potentials the function is nearly straight
            step *= min(1.0, 2.0 / max(float(np.abs(step).max()), 1e-300))
        length, leaves = 1.0, None
        for j in k:
            if b[j] + length * step[j] < 0:
                length, leaves = -b[j] / step[j] if step[j] else 0.0, j
        now, tried = value(b), length
        for _ in range(40):
            if value(np.maximum(b + tried * step, 0.0)) <= now + 1e-15 * abs(now):
                break
            tried *= 0.5
        if tried < length and np.all(np.abs(step) <= 1e-5 * b):
            tried = length  # so near the minimum the function itself is round-off, and the full step is the better guide
        b = np.maximum(b + tried * step, 0.0)
        if leaves is not None and tried == length:
            b[leaves], active[leaves], left = 0.0, False, leaves
            continue
        if left is None and np.all(np.abs(step) <= 1e-11 * b):
            break
        left = None
    return b


def _fluid_amounts(z: Any, ln_phi: Any, start: Any) -> Any:
    """`_amounts` without solids, the usual case: the same steps, without the terms that are zero then (T1313)."""
    a = np.exp(ln_phi.min(axis=0) - ln_phi)
    total = np.add.reduce

    def value(b: Any) -> float:
        e = b @ a
        if e.min() <= 0:
            return math.inf
        return float(total(b) - total(z * np.log(e)))

    b = np.maximum(start, 0.0)
    if not (b @ a).min() > 0:
        b = np.full(len(start), 1.0 / len(start))
    count = len(start)
    active, left, now = [v > 0 for v in b.tolist()], None, None  # `now`: the function at b, where it is known
    for _ in range(200):
        e = b @ a
        inside = e.min() > 0
        gradient = 1.0 - a @ (np.minimum(z / e, _MOST) if inside else _share(z, e, _MOST))
        every = all(active)
        if not every:
            slopes = gradient.tolist()
            waiting = [j for j in range(count) if not active[j] and slopes[j] < -1e-13 and j != left]
            if waiting:
                active[min(waiting, key=lambda j: slopes[j])] = True
        k = [j for j in range(count) if active[j]]
        rows = a if every else a[k]
        if inside:
            hessian = (rows * (z / e**2)) @ rows.T
        else:
            curved = e > 0
            hessian = (rows[:, curved] * (z / np.where(curved, e, 1.0) ** 2)[curved]) @ rows[:, curved].T
        try:
            slopes = gradient.tolist()
            curves = hessian.tolist()
            size = [math.sqrt(row[n]) if row[n] > 0 else 1.0 for n, row in enumerate(curves)]
            scaled = [[v / (p * q) for v, q in zip(row, size)] for row, p in zip(curves, size)]
            for n, row in enumerate(scaled):
                row[n] += 1e-14
            found = np.linalg.solve(scaled, [slopes[j] / p for j, p in zip(k, size)]).tolist()
        except np.linalg.LinAlgError as exc:
            raise NotSettled("amounts of the phases") from exc
        changes = [0.0] * count
        for j, v, p in zip(k, found, size):
            changes[j] = -v / p
        amounts = b.tolist()
        length, leaves = 1.0, None
        for j in k:
            if amounts[j] + length * changes[j] < 0:
                length, leaves = -amounts[j] / changes[j] if changes[j] else 0.0, j
        if now is None:
            now = value(b)
        tried, limit = length, now + 1e-15 * abs(now)
        for _ in range(40):
            there = _moved(amounts, tried, changes)
            now = value(there)
            if now <= limit:
                break
            tried *= 0.5
        else:
            there, now = _moved(amounts, tried, changes), None
        if tried < length and all(abs(v) <= 1e-5 * at for v, at in zip(changes, amounts)):
            tried, there, now = length, _moved(amounts, length, changes), None
        b = there
        if leaves is not None and tried == length:
            b[leaves], active[leaves], left, now = 0.0, False, leaves, None
            continue
        if left is None and all(abs(v) <= 1e-11 * at for v, at in zip(changes, b.tolist())):
            break
        left = None
    return b


def _moved(amounts: list[float], length: float, changes: list[float]) -> Any:
    return np.array([max(at + length * v, 0.0) for at, v in zip(amounts, changes)])


def _compositions(z: Any, ln_phi: Any, b: Any, ceiling: Any) -> tuple[Any, Any]:
    """Mole fractions in the phases for their amounts, and what is left for the solids."""
    scale = ln_phi.min(axis=0)
    a = np.exp(scale - ln_phi)
    x = _share(z, b @ a, np.exp(np.minimum(ceiling - scale, 700.0))) * a
    solid = np.where(np.isfinite(ceiling), np.maximum(z - b @ x, 0.0), 0.0)
    return x / x.sum(axis=1, keepdims=True), solid


def _energy(x: Any, b: Any, ln_phi: Any, solid: Any, ceiling: Any) -> float:
    """Gibbs energy of the phases and the solids over RT."""
    frozen = np.isfinite(ceiling)
    return float(b @ np.sum(x * (np.log(np.maximum(x, 1e-300)) + ln_phi), axis=1)) + float(np.sum(solid[frozen] * ceiling[frozen]))


def _settle(mix: _Mixture, kinds: list[bool], xs: list[Any], start: Any, ceiling: Any) -> tuple[list[bool], list[Any], Any, Any]:
    ln_phi = np.array([mix.ln_phi(g, x) for g, x in zip(kinds, xs)])
    b, before, last, since = start, None, None, 0
    kept: tuple[Any, ...] | None = None  # the state before a long step, and its Gibbs energy
    lowest = math.inf
    share = 1.0  # of each change that is made
    for count in range(_PASSES):
        b = _amounts(mix.z, ln_phi, b, ceiling)
        if np.any(b <= 0):
            if kept is not None:
                (ln_phi, b), kept, since = kept, None, 0
                continue
            keep = np.flatnonzero(b > 0)
            if not len(keep):
                return [], [], b[keep], ln_phi[keep]
            kinds, ln_phi, b, before, last = [kinds[j] for j in keep], ln_phi[keep], b[keep], None, None
        x, solid = _compositions(mix.z, ln_phi, b, ceiling)
        for j in range(len(kinds)):  # two phases that have become one
            for k in range(j):
                if kinds[j] == kinds[k] and np.abs(x[j] - x[k]).max() < 1e-7:
                    raise NotSettled("two phases became one")
        new = np.array([mix.ln_phi(g, row) for g, row in zip(kinds, x)])
        change = new - ln_phi
        size = float(np.abs(change).max())
        if not math.isfinite(size):
            raise NotSettled("fugacities")
        energy = _energy(x, b, new, solid, ceiling)
        if kept is not None and energy > lowest + 1e-13 * abs(lowest):  # the long step led away
            (ln_phi, b), kept, since = kept, None, 0
            continue
        lowest, kept = energy, None
        if size < _SETTLED or before is not None and before <= size < 100 * _SETTLED:  # settled, or as far as round-off allows
            return kinds, list(x), b, new
        old = ln_phi
        ln_phi, since = old + share * change, since + 1
        # Back and forth between two states, or slow with such a part in it: shorter steps meet in the middle.
        if share > 0.1 and last is not None and since > 5 and np.sum(change * last) < -0.9 * np.sum(last * last) or count == _PASSES // 2:
            share, since = 0.5 * share, 0
        if last is not None and since > 2 and size < 0.1:
            # One slow direction left: the changes are then a geometric series, which can be summed.
            ratio = float(np.sum(change * last) / np.sum(last * last))
            if 0 < ratio < 0.999 and np.abs(change - ratio * last).max() < 0.1 * size:
                kept = new, b
                ln_phi, since = old + share * change / (1.0 - ratio), 0
        before, last = size, change
    if size < _ACCEPTED:
        return kinds, list(x), b, new
    x, b, new, solid = _newton(mix, kinds, ln_phi, b, ceiling)
    if _energy(x, b, new, solid, ceiling) > energy + 1e-10 * abs(energy):
        raise NotSettled("the phases do not settle")  # another solution of the equations, not the equilibrium
    return kinds, list(x), b, new


def _newton(mix: _Mixture, kinds: list[bool], ln_phi: Any, b: Any, ceiling: Any) -> tuple[Any, Any, Any, Any]:
    """The last steps where two liquids are close to mixing: the iteration then has several slow directions at once."""
    shape = ln_phi.shape

    def once(flat: Any) -> tuple[Any, Any, Any, Any]:
        ln_phi = flat.reshape(shape)
        amounts = _amounts(mix.z, ln_phi, b, ceiling)
        x, solid = _compositions(mix.z, ln_phi, amounts, ceiling)
        return x, amounts, np.array([mix.ln_phi(g, row) for g, row in zip(kinds, x)]), solid

    at = ln_phi.ravel()
    for _ in range(12):
        x, amounts, new, solid = once(at)
        rest = new.ravel() - at
        size = np.abs(rest).max()
        if np.any(amounts <= 0) or not math.isfinite(size) or size > 1.0:
            break
        if size < _ACCEPTED:
            return x, amounts, new, solid
        b, step = amounts, 1e-5
        slopes = [(once(at + step * unit)[2].ravel() - once(at - step * unit)[2].ravel()) / (2 * step) for unit in np.eye(len(at))]
        at = at + np.linalg.lstsq(np.eye(len(at)) - np.array(slopes).T, rest, rcond=1e-12)[0]
    raise NotSettled("the phases do not settle")


def _named(mix: _Mixture, kinds: list[bool], xs: list[Any]) -> list[bool]:
    """A phase can turn from liquid to gas while it settles, where the equation of state has one root only."""
    named = [mix.is_gas(g, x) for g, x in zip(kinds, xs)]
    return named if named.count(True) < 2 else kinds


def _phases(mix: _Mixture, liquids: int, ceiling: Any) -> tuple[list[bool], list[Any], Any, Any]:
    """Kinds, compositions and amounts of the fluid phases, and the potentials ln x φ (those of the solids where one is)."""
    single = min((True, False), key=lambda g: float(np.sum(mix.z * mix.ln_phi(g, mix.z))))
    single = mix.is_gas(single, mix.z)
    kinds, xs, b = [single], [mix.z], np.array([1.0])
    ln_phi = np.array([mix.ln_phi(single, mix.z)])
    if np.any(np.log(mix.z) + ln_phi[0] > ceiling):
        kinds, xs, b, ln_phi = _settle(mix, kinds, xs, b, ceiling)
        kinds = _named(mix, kinds, xs)
    d = ceiling
    for _ in range(8):
        d = np.sum([b[j] * (np.log(xs[j]) + ln_phi[j]) for j in range(len(kinds))], axis=0) / b.sum() if kinds else ceiling
        more = _missing_phase(mix, d, list(zip(kinds, xs)))
        if more is None or len(kinds) == liquids + 1:
            break
        more = mix.is_gas(*more), more[1]
        if more[0] and True in kinds:  # a better gas than the one there: take its place
            xs[kinds.index(True)] = more[1]
        elif not more[0] and kinds.count(False) == liquids:
            break
        else:
            kinds, xs, b = [*kinds, more[0]], [*xs, more[1]], np.append(b, 1e-3)
        kinds, xs, b, ln_phi = _settle(mix, kinds, xs, b / b.sum(), ceiling)
        kinds = _named(mix, kinds, xs)
    return kinds, xs, b, d


def equilibrium(gas: Any, liquid: Any, zs: list[float], T: float, P: float, liquids: int = 2) -> list[Part]:
    """Vapour first, then the liquids. `gas` and `liquid` are phases of `thermo` or objects like them."""
    mix = _Mixture(gas, liquid, zs, T, P)
    kinds, xs, b, _ = _phases(mix, liquids, np.full(len(mix.z), math.inf))
    order = sorted(range(len(kinds)), key=lambda j: not kinds[j])
    return [Part(kinds[j], float(b[j] / b.sum()), mix.full(xs[j]), mix.phase(kinds[j], xs[j])) for j in order]


def with_solids(gas: Any, liquid: Any, zs: list[float], T: float, P: float, solids: dict[int, float],
                liquids: int = 2) -> tuple[list[Part], dict[int, float], dict[int, float]]:
    """As `equilibrium`, with pure solids: `solids` gives ln (f_solid / P) of the components that can freeze.

    Back come the fluid phases, the moles of each solid per mole of mixture and ln (f / P) of every component."""
    mix = _Mixture(gas, liquid, zs, T, P)
    ceiling = np.array([solids.get(int(i), math.inf) for i in np.flatnonzero(mix.present)])
    kinds, xs, b, d = _phases(mix, liquids, ceiling)
    order = sorted(range(len(kinds)), key=lambda j: not kinds[j])
    parts = [Part(kinds[j], float(b[j]), mix.full(xs[j]), mix.phase(kinds[j], xs[j])) for j in order]
    left = mix.z - (np.sum([b[j] * xs[j] for j in range(len(kinds))], axis=0) if kinds else 0.0)
    found, potentials = {}, {}
    for k, i in enumerate(np.flatnonzero(mix.present)):
        potentials[int(i)] = float(d[k])
        if math.isfinite(ceiling[k]) and d[k] > ceiling[k] - 1e-9 and left[k] > 1e-13:
            found[int(i)] = float(left[k])
    return parts, found, potentials


def split_pairs(liquid: Any, tcs: list[float], skip: list[bool], shares: tuple[float, ...] = ()) -> list[tuple[int, int]]:
    """Pairs of components that can form two liquids: the fugacity of a component then falls
    somewhere while its share rises. Pairs with a component above its critical temperature do not count,
    nor do those of `skip` (dissolved gases, for which the liquid model holds at high dilution only).
    The pairs are tried at three temperatures, or at `shares` of the lower critical temperature."""
    n, P = len(tcs), 1e7  # a pressure at which each has a liquid root
    grid = np.concatenate([[1e-6, 1e-5, 1e-4, 1e-3], np.linspace(0.01, 0.99, 50), [1 - 1e-3, 1 - 1e-4, 1 - 1e-5, 1 - 1e-6]])

    def activity(i: int, j: int, x: float, T: float) -> Any:
        zs = [0.0] * n
        zs[i], zs[j] = x, 1.0 - x
        found = liquid.to(T=T, P=P, zs=zs).lnphis()
        return float(found[i]), float(found[j])

    pairs = []
    for i in range(n):
        for j in range(i):
            lower = min(tcs[i], tcs[j])
            for T in [share * lower for share in shares] or (280.0, 330.0, 380.0):
                if skip[i] or skip[j] or T > 0.95 * lower:
                    continue
                try:
                    dilute_i, pure_j = activity(i, j, 1e-6, T)
                    pure_i, dilute_j = activity(i, j, 1.0 - 1e-6, T)
                    if dilute_i - pure_i + dilute_j - pure_j < 2.0:  # ln γ∞ of both; a symmetric pair splits from 4
                        continue
                    ln_f = [math.log(x) + activity(i, j, float(x), T)[0] for x in grid]
                except (ValueError, ArithmeticError):
                    continue
                if any(b < a for a, b in zip(ln_f, ln_f[1:])):
                    pairs.append((j, i))
                    break
    return pairs


def closes(state: Any) -> bool:
    """Whether the phases of a flash result add up to the mixture."""
    return bool(np.abs(np.dot(state.betas, [p.zs for p in state.phases]) - np.array(state.zs)).max() <= 1e-7)


def cold_pairs(liquid: Any, tcs: list[float], skip: list[bool]) -> dict[tuple[int, int], float]:
    """Pairs whose lighter component is above its critical temperature at the temperatures of `split_pairs`, and the
    temperature up to which two liquids are possible. Hydrogen and helium are liquids only below all that is calculated here."""
    light = [_COLDEST / _COLD < T < 280.0 / 0.95 for T in tcs]
    found = split_pairs(liquid, tcs, skip, (0.6, 0.85)) if any(light) else []
    return {(i, j): _COLD * min(tcs[i], tcs[j]) for i, j in found if (light[i] or light[j]) and _COLD * min(tcs[i], tcs[j]) > _COLDEST}


class SplitFlash(QuickFlash):
    """`usual` is the flasher for streams that hold no pair of `pairs`, and with one liquid only."""

    _near = 330.0  # temperature of the last search
    usual: Any
    skip: list[bool]
    _pairs: list[tuple[int, int]] | None = None
    _cold: dict[tuple[int, int], float] | None = None

    @property
    def pairs(self) -> list[tuple[int, int]]:
        if self._pairs is None:
            self._pairs = split_pairs(self.liquid, self.constants.Tcs, self.skip)
        return self._pairs

    def concerns(self, zs: Any, T: float = math.inf) -> bool:
        return any(zs[i] > 0 and zs[j] > 0 for i, j in self.pairs) or T < self.cold_below(zs)

    def cold_below(self, zs: Any) -> float:
        """Temperature below which a light gas in the mixture can form a second liquid; 0 if none does."""
        if self._cold is None:
            self._cold = cold_pairs(self.liquid, self.constants.Tcs, self.skip)
        return max((limit for (i, j), limit in self._cold.items() if zs[i] > 0 and zs[j] > 0), default=0.0)

    def flash(self, zs: Any = None, **spec: Any) -> Any:
        given = {k: float(v) for k, v in spec.items() if v is not None}
        names = set(given)
        if zs is None or names not in ({"T", "P"}, {"P", "VF"}, {"P", "H"}, {"P", "S"}):
            return self.usual.flash(zs=zs, **spec)
        if not self.concerns(zs, given.get("T", math.inf)):
            limit = 0.0 if "T" in names else self.cold_below(zs)
            try:
                found = self.usual.flash(zs=zs, **spec)
                if not limit or found.T >= limit and closes(found) or self._holds(found):
                    return found
                self._near = min(max(found.T, 1.2 * _COLDEST), limit)
            except Exception:
                if not limit:
                    raise
                self._near = limit
        if names == {"T", "P"}:
            return self._at(zs, given["T"], given["P"])
        if "VF" in names and self.concerns(zs):
            try:
                found = self.usual.flash(zs=zs, **spec)
                if self._holds(found):
                    return found
            except Exception:
                pass
        name = (names - {"P"}).pop()
        return self._search(zs, given["P"], name, given[name])

    def _holds(self, found: Any) -> bool:
        """Whether an answer with one liquid is the equilibrium: its phases add up to the mixture and none is missing."""
        if not closes(found):
            return False  # `thermo` 0.6.1 can return the bubble point of water alone for water with a hydrocarbon
        known = [(found.gas is not None and k == 0, p) for k, p in enumerate(found.phases)]
        mix = _Mixture(self.gas, self.liquid, found.zs, found.T, found.P)
        xs = [np.array(p.zs, dtype=float)[mix.present] for _, p in known]
        gas, x = known[0][0], xs[0]
        d = np.log(x) + mix.ln_phi(gas, x)
        return _missing_phase(mix, d, [(g, y) for (g, _), y in zip(known, xs)], 1e-6) is None

    def _at(self, zs: Any, T: float, P: float) -> Any:
        try:
            parts = equilibrium(self.gas, self.liquid, zs, T, P)
        except (NotSettled, ArithmeticError):
            return as_gas(self.usual.flash(zs=zs, T=T, P=P))
        return self._state(zs, T, P, [p.phase for p in parts], [p.amount for p in parts])

    def _state(self, zs: Any, T: float, P: float, phases: list[Any], amounts: list[float]) -> Any:
        gas, liquids, _, betas = identify_sort_phases(list(phases), list(amounts), self.constants, self.correlations, settings=self.settings, skip_solids=True)
        state = EquilibriumState(
            T, P, list(zs), gas=gas, liquids=liquids, solids=[], betas=betas, flash_specs={"T": T, "P": P, "zs": zs},
            flash_convergence={"iterations": 0, "err": 0.0}, constants=self.constants, correlations=self.correlations, settings=self.settings, flasher=self)
        if len(liquids) > 1:
            state.liquid0 = state.liquid_bulk  # both together, for all that asks for "the liquid"
        return as_gas(state)

    def _search(self, zs: Any, P: float, name: str, value: float) -> Any:
        share = name == "VF"

        from scipy.optimize import brentq

        def size(state: Any) -> float:
            if not share:
                return float(getattr(state, name)())
            return 0.0 if state.gas is None else 1.0 if not state.liquids else float(state.VF)

        # A bubble point is the last state without vapour, a dew point the first without liquid.
        goal = value if not share else min(max(value, 1e-12), 1.0 - 1e-12)
        margin = 0.0 if share else 1e-13 * max(1.0, abs(value))
        low = high = self._at(zs, self._near, P)
        factor = 1.02
        while size(low) > goal:
            if low.T <= _COLDEST:
                raise ValueError(f"P–{name} flash: no temperature found")
            high, low = low, self._at(zs, max(low.T / factor, _COLDEST), P)
            factor = min(factor**2, 1.5)
        while size(high) < goal:
            low, high = high, self._at(zs, high.T * factor, P)
            factor = min(factor**2, 1.5)
            if high.T > 5000.0:
                raise ValueError(f"P–{name} flash: no temperature found")
        ends = [low, high]

        def rest(T: float) -> float:
            if T in (low.T, high.T):
                return size(low if T == low.T else high) - goal
            state = self._at(zs, T, P)
            off = size(state) - goal
            if abs(off) <= margin:
                off = 0.0
            if off <= 0 and T > ends[0].T:
                ends[0] = state
            if off >= 0 and T < ends[1].T:
                ends[1] = state
            return off

        if size(low) < goal < size(high):
            brentq(rest, low.T, high.T, xtol=1e-9 * high.T, rtol=1e-9)
        low, high = ends
        self._near = high.T
        a, b = size(low) - goal, size(high) - goal
        if a >= -margin:
            return low
        if b <= margin:
            return high
        return self._between(zs, P, low, high, -a / (b - a))

    def _between(self, zs: Any, P: float, low: Any, high: Any, share: float) -> Any:
        """The mixture of two states at (nearly) one temperature; phases of one kind that are alike are joined."""
        parts: list[list[Any]] = []
        for state, weight in ((low, 1.0 - share), (high, share)):
            for k, phase in enumerate(state.phases):
                gas = state.gas is not None and k == 0
                amount = weight * state.betas[k]
                alike = next((p for p in parts if p[0] == gas and max(abs(x - y) for x, y in zip(p[2], phase.zs)) < 1e-3), None)
                if alike is None:
                    parts.append([gas, amount, list(phase.zs)])
                else:
                    total = alike[1] + amount
                    alike[2] = [(alike[1] * x + amount * y) / total for x, y in zip(alike[2], phase.zs)]
                    alike[1] = total
        T = low.T + share * (high.T - low.T)
        parts.sort(key=lambda p: not p[0])
        return self._state(zs, T, P, [(self.gas if g else self.liquid).to(T=T, P=P, zs=xs) for g, _, xs in parts], [amount for _, amount, _ in parts])


__all__ = ["NotSettled", "Part", "SplitFlash", "closes", "cold_pairs", "equilibrium", "split_pairs", "with_solids"]
