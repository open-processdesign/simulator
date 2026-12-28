"""D978 shortcut replay of Ghadrdan et al. (2011), Fig. 1 and Table 1."""

import csv
from functools import cache
from itertools import combinations
from math import isclose
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine"))

from opd_engine.adapters.reference import _Thermo
from opd_engine.models import load
from opd_engine.synthesis.report import difference_uncertainty


ALCOHOLS = ("methanol", "ethanol", "1-propanol", "1-butanol")
CAS = ("67-56-1", "64-17-5", "71-23-8", "71-36-3")
PRESSURE = 101325
FRESH_FEED = (0.25,) * 4  # mol/s on a 1 mol/s fresh-feed basis
RECOVERY = 0.95
CUTS = {
    "Direct": ("A/BCD", "B/CD", "C/D"),
    "Indirect": ("ABC/D", "AB/C", "A/B"),
    "Direct-indirect": ("A/BCD", "BC/D", "B/C"),
    "Indirect-direct": ("ABC/D", "A/BC", "B/C"),
    "Prefractionator": ("AB/CD", "C/D", "A/B"),
}


def minimum_boilup(k_values, light_key, heavy_key, feed, distillate):
    """Use the reference shortcut's key-root bisection with q=1 and a prescribed split.

    The Underwood block is adapted from adapters/reference.py, which computes
    its distillate composition internally from Fenske non-key splits.
    """
    alpha = [k / k_values[heavy_key] for k in k_values]
    z = [rate / sum(feed) for rate in feed]
    distillate_rate = sum(distillate)
    x_d = [rate / distillate_rate for rate in distillate]

    def underwood(theta):
        return sum(a * zi / (a - theta) for a, zi in zip(alpha, z) if zi > 0)

    lo, hi = 1.0 + 1e-9, alpha[light_key] - 1e-9
    if lo >= hi or not underwood(lo) < 0 < underwood(hi):
        raise ValueError("Underwood key root is not bracketed")
    for _ in range(200):
        theta = (lo + hi) / 2
        if underwood(theta) > 0:
            hi = theta
        else:
            lo = theta
    r_min = sum(a * x / (a - theta) for a, x in zip(alpha, x_d) if x > 0) - 1
    if r_min <= 0:
        raise ValueError("Minimum reflux is not positive")
    return (r_min + 1) * distillate_rate


def replay(package="NRTL"):
    """Replay all cuts and check closure and final-component recoveries."""
    thermo = _Thermo(load({
        "name": "Ghadrdan Table 1",
        "components": [{"id": letter, "name": name, "cas": cas}
                       for letter, name, cas in zip("ABCD", ALCOHOLS, CAS)],
        "thermo": {"package": package},
        "units": [],
        "streams": [],
    }))
    products = {letter: [0.0] * 4 for letter in "ABCD"}
    for index, (letter, rate) in enumerate(zip("ABCD", FRESH_FEED)):
        neighbours = "ABCD"[max(0, index - 1):index] + "ABCD"[index + 1:index + 2]
        products[letter][index] = RECOVERY * rate
        for neighbour in neighbours:
            products[neighbour][index] = (1 - RECOVERY) * rate / len(neighbours)

    @cache
    def boilup(feed, light, heavy):
        z = [rate / sum(feed) for rate in feed]
        mid = thermo.flash_raw(z, P=PRESSURE, VF=0.5)
        k_values = [y / x if x > 0 else float("nan")
                    for y, x in zip(mid.gas.zs, mid.liquid0.zs)]
        return minimum_boilup(k_values, "ABCD".index(light[-1]), "ABCD".index(heavy[0]),
                              feed, rates(light))

    def rates(group):
        return tuple(map(sum, zip(*(products[letter] for letter in group))))

    def closes(inlet, *outlets):
        return all(isclose(a, b, rel_tol=0, abs_tol=1e-12)
                   for a, b in zip(inlet, map(sum, zip(*outlets))))

    result = {}
    for sequence, cuts in CUTS.items():
        streams = {"ABCD": FRESH_FEED}
        values = []
        for cut in cuts:
            light, heavy = cut.split("/")
            feed = streams.pop(light + heavy)
            top, bottom = rates(light), rates(heavy)
            if not closes(feed, top, bottom):
                raise ValueError(f"Component balance failed at {cut}")
            streams.update({light: top, heavy: bottom})
            values.append(boilup(feed, light, heavy) / sum(FRESH_FEED))
        if not closes(FRESH_FEED, *streams.values()) or any(
            not isclose(streams[letter][i] / FRESH_FEED[i], RECOVERY, rel_tol=0, abs_tol=1e-12)
            for i, letter in enumerate("ABCD")
        ):
            raise ValueError(f"Final recovery or component balance failed for {sequence}")
        result[sequence] = (*values, sum(values))
    return result


def printed_values():
    with Path(__file__).with_name("ghadrdan-table-1.csv").open(newline="", encoding="utf-8") as source:
        return {row["sequence"]: tuple(row[key] for key in ("column_1", "column_2", "column_3", "sum"))
                for row in csv.DictReader(source)}


def allowance(printed):
    return 0.05 * printed + 0.00005


def ranking(totals, bands):
    order = sorted(totals, key=totals.get)
    resolved = {(a, b) for a, b in combinations(order, 2)
                if totals[b] - totals[a] > difference_uncertainty(bands[a], bands[b])}
    best = order[0]
    winners = [name for name in order if (best, name) not in resolved]
    return order, winners, resolved


def main():
    printed = printed_values()
    replayed = replay()
    for name, values in printed.items():
        for label, source, ours in zip((*CUTS[name], "Total"), values, replayed[name]):
            gap = ours - float(source)
            status = "pass" if abs(gap) <= allowance(float(source)) else "miss"
            print(f"| {name} | {label} | {source} | {ours:.4f} | {gap:+.4f} | {status} |")
    source_totals = {name: float(values[-1]) for name, values in printed.items()}
    bands = {name: allowance(total) for name, total in source_totals.items()}
    ours = {name: values[-1] for name, values in replayed.items()}
    for label, totals in (("Source", source_totals), ("Replay", ours)):
        order, winners, resolved = ranking(totals, bands)
        print(label, "order", order, "winner group", winners, "resolved pairs", sorted(resolved))


if __name__ == "__main__":
    main()
