"""Size reduction and screening (T444, T445, T446).

crusher
    Energy per mass of Bond, 10 W_i (1/√P80 − 1/√F80) with the 80 % passing sizes in µm, of Rittinger, K_R (1/x2 − 1/x1), or
    of Kick, K_K ln(x1/x2). The product follows Gates, Gaudin and Schuhmann, passing = (d/k)^n, through the given 80 % size; nothing
    becomes coarser. The slope n is an assumption about the product and not a property of the law.
ball_mill
    Size-mass balance with first-order breakage in N equal mixed tanks: p_i (1 + S_i τ) = f_i + τ Σ_j<i b_ij S_j p_j, on classes a factor √2 apart,
    S = a_T (x/x_0)^α/(1 + (x/µ)^Λ) with x_0 = 1 mm and B_ij = Φ (x_(i−1)/x_j)^γ + (1 − Φ)(x_(i−1)/x_j)^β. The defaults are those of one laboratory mill
    and mineral, KONA Powder and Particle Journal 34 (2017), CC BY 4.0: they show the method and do not describe your mill.
screen
    Share of a size that stays on the screen: after n chances to pass a square opening a between wires w, (1 − ((a − d)/(a + w))²)^n
    (geometry only: spheres that fall straight), or 1 − exp(−0.693 (d/d50)^m) with a given cut size, or a measured table.
All work is taken up as heat by the solids and their carrier.
"""

from __future__ import annotations

import math
from typing import Any

from ..calc.core import Problem, q, warning
from . import SOLIDS, WARNINGS, carrier, particles


def bond(index: float, product: float, feed: float) -> float:
    """J/kg from the work index [J/kg] and the 80 % sizes [m]."""
    return 10 * index * (1 / math.sqrt(product * 1e6) - 1 / math.sqrt(feed * 1e6))


def _ground(th: Any, feed: Any, before: dict, after: dict, power: float, results: dict) -> tuple[dict, dict]:
    (out,) = carrier.separated(th, feed, before, (1.0,), feed.P, power) if carrier.capacity(before) is not None or carrier.flowing(feed) else (feed,)
    return {"out": out}, {"power": q(power, "W"), **results, SOLIDS: {"out": after}}


# ---------------------------------------------------------------------- crusher (T444)

def crusher(u, v, inlets, outs, th, fs, solids):
    feed, part = inlets["in"], solids.get("in", {})
    carrier.need_solids(part)
    target, slope, law = v["product_size"], v["size_slope"], v["law"]
    constant = {"bond": "work_index", "rittinger": "rittinger_constant", "kick": "kick_constant"}[law]
    if v[constant] is None:
        raise Problem("missing_spec", spec=constant)
    after, power, weight, start_sum = {}, 0.0, 0.0, 0.0
    for name, solid in part.items():
        start = particles.passing_size(solid, 0.8, name)
        if start <= target:
            raise Problem("crusher_product", solid=name)
        energy = {"bond": lambda: bond(v[constant], target, start), "rittinger": lambda: v[constant] * (1 / target - 1 / start), "kick": lambda: v[constant] * math.log(start / target)}[law]()
        power += solid["mass_flow"] * energy
        top = target / 0.8 ** (1 / slope)
        largest = min(top, solid["psd"][-1]["size"])
        sizes = particles.grid(largest, 24)
        passing = [1.0 if k == len(sizes) - 1 else max(min((d / top) ** slope, 1.0), particles.finer(solid, d, name)) for k, d in enumerate(sizes)]
        after[name] = {**solid, "psd": [{"size": d, "passing": p} for d, p in zip(sizes, passing)]}
        weight += solid["mass_flow"]
        start_sum += solid["mass_flow"] * math.log(start / target)
    return _ground(th, feed, part, after, power, {"specific_work": q(power / weight, "J/kg"), "reduction_ratio": q(math.exp(start_sum / weight), "1")})


# ---------------------------------------------------------------------- ball mill (T445)

def breakage(sizes: list[float], v: dict[str, float]) -> tuple[list[float], list[list[float]]]:
    """(S_i [1/s], B_ij) for sizes from coarse to fine; the finest class is a sink."""
    S = [v["breakage_rate"] * (x / 1e-3) ** v["breakage_exponent"] / (1 + (x / v["breakage_peak_size"]) ** v["breakage_fall"]) for x in sizes]
    S[-1] = 0.0
    phi = v["fines_share"]

    def B(i: int, j: int) -> float:
        r = sizes[i - 1] / sizes[j]
        return phi * r ** v["fines_exponent"] + (1 - phi) * r ** v["coarse_exponent"]

    n = len(sizes)
    return S, [[(1.0 if i == j + 1 else B(i, j)) if i > j else 0.0 for j in range(n)] for i in range(n)]


def mill(feed: list[float], S: list[float], B: list[list[float]], time: float, tanks: int) -> list[float]:
    """Mass fractions leaving `tanks` equal mixed tanks with a total mean residence time."""
    n, tau, p = len(feed), time / tanks, list(feed)
    b = [[B[i][j] - (B[i + 1][j] if i + 1 < n else 0.0) for j in range(n)] for i in range(n)]
    for _ in range(tanks):
        f, p = p, []
        for i in range(n):
            p.append((f[i] + tau * math.fsum(b[i][j] * S[j] * p[j] for j in range(i))) / (1 + S[i] * tau))
    return p


def ball_mill(u, v, inlets, outs, th, fs, solids):
    feed, part = inlets["in"], solids.get("in", {})
    carrier.need_solids(part)
    total = particles.mass(part)
    time = v["residence_time"] if v["residence_time"] is not None else v["mill_holdup"] / total
    after, power, shrink = {}, 0.0, 0.0
    for name, solid in part.items():
        if not solid.get("psd"):
            raise Problem("solids_psd", solid=name)
        sizes = particles.grid(solid["psd"][-1]["size"], 30)
        passing = [particles.finer(solid, d, name) for d in sizes[:-1]] + [1.0]
        fractions = [b - a for a, b in zip([0.0, *passing], passing)]
        S, B = breakage(sizes[::-1], v)
        product = mill(fractions[::-1], S, B, time, int(v["mill_tanks"]))[::-1]
        after[name] = particles.with_classes(solid, sizes, [solid["mass_flow"] * f for f in product])
        start, end = particles.passing_size(solid, 0.8, name), particles.passing_size(after[name], 0.8, name)
        power += solid["mass_flow"] * max(bond(v["work_index"], end, start), 0.0)
        shrink += solid["mass_flow"] / total * math.log(start / end)
    if v["mill_power"] is not None:
        power = v["mill_power"]
    return _ground(th, feed, part, after, power, {"specific_work": q(power / total, "J/kg"), "reduction_ratio": q(math.exp(shrink), "1"), "residence_time": q(time, "s"), "solids_holdup": q(time * total, "kg")})


# ---------------------------------------------------------------------- screen (T446)

def screen(u, v, inlets, outs, th, fs, solids):
    feed, part = inlets["in"], solids.get("in", {})
    carrier.need_solids(part)
    if v["screen_model"] == "opening":
        if v["screen_opening"] is None or v["wire_diameter"] is None:
            raise Problem("missing_spec", spec="screen_opening / wire_diameter")
        a, w, n = v["screen_opening"], v["wire_diameter"], v["chances"]
        kept = lambda d, s: 1.0 if d >= a else (1 - ((a - d) / (a + w)) ** 2) ** n  # noqa: E731
    elif v["screen_model"] == "cut_size":
        if v["screen_cut"] is None:
            raise Problem("missing_spec", spec="screen_cut")
        kept = lambda d, s: -math.expm1(-particles.LN2 * (d / v["screen_cut"]) ** v["screen_sharpness"])  # noqa: E731
    else:
        rows = particles.table(v["partition"], ("size", "share"), "screen_table")
        if any(r["share"] > 1 for r in rows):
            raise Problem("screen_table")
        kept = lambda d, s: particles.between(rows, d, "size", "share")  # noqa: E731
    coarse, fine = particles.split(part, kept)
    share = v["liquid_to_oversize"]
    if share is None:  # the carrier divides like the solids
        share = particles.mass(coarse) / particles.mass(part)
    above, below = carrier.separated(th, feed, part, (share, 1 - share), feed.P)
    results = {"oversize_flow": q(particles.mass(coarse), "kg/s"), "undersize_flow": q(particles.mass(fine), "kg/s")}
    issues = []
    if v["screen_model"] == "opening":
        a = v["screen_opening"]
        meant = math.fsum(s["mass_flow"] * f for n, s in part.items() for _, d, f in particles.classes(s, n) if d < a)
        got = math.fsum(s["mass_flow"] * f for n, s in fine.items() for _, d, f in particles.classes(s, n) if d < a)
        if meant > 0:
            results["screen_efficiency"] = q(got / meant, "1")
            if got / meant < 0.6:
                issues.append(warning("screen_poor", u.id, percent=round(100 * got / meant)))
    return {"oversize": above, "undersize": below}, {**results, SOLIDS: {"oversize": coarse, "undersize": fine}, WARNINGS: issues}
