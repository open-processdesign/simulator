"""Are the rules of the advice right? (T1431, D914)

From the repository root, about a minute and a half on four cores:

    python engine/scripts/advice_check.py                 writes docs/ADVICE_RULES.md
    python engine/scripts/advice_check.py high_pressure   prints the flowsheets of one rule

`cases()` gives small flowsheets for every rule. Whether the rule must speak follows from how each is built (a pump in front of a valve that takes
the pressure away again), never from what the rule says. Most are swept over a size, from far below to far above the usual, because a change
that pays in a large plant need not pay in a small one. Every advice is then calculated, on these flowsheets and on the examples.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from collections.abc import Callable, Iterator
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

Doc = dict[str, Any]
CAS = {"water": "7732-18-5", "nitrogen": "7727-37-9", "methane": "74-82-8", "ethanol": "64-17-5", "acetone": "67-64-1", "methanol": "67-56-1", "n-hexane": "110-54-3",
       "benzene": "71-43-2", "toluene": "108-88-3", "propane": "74-98-6", "n-butane": "106-97-8"}
FLOWS = (10.0, 100.0, 1000.0)  # mol/s

IMPROVED = ("better", "simpler", "faster", "closes", "matters")
DEPENDS = ("running_cost_lower", "trade_off", "cost_unknown")  # a price is missing, or the price of the product decides


def q(value: float, unit: str) -> Doc:
    return {"value": value, "unit": unit}


K, PA, ONE = (lambda v: q(v, "K")), (lambda v: q(v, "Pa")), (lambda v: q(v, "1"))


def lines(*rows: tuple[Any, ...], package: str = "PR") -> Doc:
    """Independent lines of units, each (composition, temperature, pressure, flow, (type, specs), ...)."""
    units: list[Doc] = []
    streams: list[Doc] = []
    names: dict[str, None] = {}
    for n, (content, T, P, flow, *chain) in enumerate(rows, 1):
        fractions = content if isinstance(content, dict) else {content: 1.0}
        names |= dict.fromkeys(fractions)
        ids = [f"FEED-{n}", *(f"{kind[0].upper()}-{n}{k}" for k, (kind, _) in enumerate(chain, 1)), f"PROD-{n}"]
        units += [{"id": ids[0], "type": "feed"}, *({"id": i, "type": kind, "specs": specs} for i, (kind, specs) in zip(ids[1:], chain)), {"id": ids[-1], "type": "product"}]
        start = len(streams)
        streams += [{"id": f"S{start + k}", "from": {"unit": a, "port": "out"}, "to": {"unit": b, "port": "in"}} for k, (a, b) in enumerate(zip(ids, ids[1:]), 1)]
        streams[start]["state"] = {"temperature": K(T), "pressure": PA(P), "molar_flow": q(flow, "mol/s"), "mole_fractions": fractions}
    for s in streams:
        if "state" in s:
            s["state"]["mole_fractions"] = {c: s["state"]["mole_fractions"].get(c, 0.0) for c in names}
    return {"format": "opd-flowsheet", "version": "0.1", "name": "case", "components": [{"id": c, "name": c, "cas": CAS[c]} for c in names],
            "thermo": {"package": package}, "units": units, "streams": streams}


def example(name: str) -> Doc:
    return json.loads((ROOT / "examples" / f"{name}.opd.json").read_text(encoding="utf-8"))  # type: ignore[no-any-return]


def column(kind: str = "rigorous-column", pair: tuple[str, str] = ("benzene", "toluene"), feed: float | None = None, scale: float = 1.0, **specs: float) -> Doc:
    text = (ROOT / "examples" / f"benzene-toluene-{kind}.opd.json").read_text(encoding="utf-8")
    for old, new in zip(("benzene", "toluene"), pair):
        text = text.replace(f'"{old}"', f'"{new}"').replace(f'"{CAS[old]}"', f'"{CAS[new]}"')
    doc: Doc = json.loads(text)
    given = next(u for u in doc["units"] if u["id"] == "T-1")["specs"]
    given |= {name: q(value, "Pa" if name == "pressure" else "1") for name, value in specs.items()}
    for amount in (v for v in given.values() if v["unit"] == "mol/s"):
        amount["value"] *= scale
    for s in doc["streams"]:
        if "state" in s:
            s["state"]["molar_flow"]["value"] *= scale
            if feed:
                s["state"] |= {"temperature": K(feed), "pressure": PA(specs["pressure"])}
    return doc


def loop(purge: float) -> Doc:
    doc = example("hda-recycle-loop")
    next(u for u in doc["units"] if u["id"] == "SP-1")["specs"]["split_out1"]["value"] = purge
    return doc


def loose(doc: Doc, tolerance: float) -> Doc:
    """Solved with loops that are closed less tightly than the engine does it."""
    from opd_engine.adapters.reference import ReferenceAdapter

    found: Doc = ReferenceAdapter(tolerance=tolerance).simulate(doc).document
    return found


def flash(a: str, b: str, package: str) -> Doc:
    doc = lines(({a: 0.5, b: 0.5}, 300.0, 101325.0, 100.0, ("flash", {"vapor_fraction": ONE(0.5), "pressure": PA(101325.0)})), package=package)
    doc["units"][1]["id"] = "F-1"
    doc["units"][-1] = {"id": "GAS", "type": "product"}
    doc["units"].append({"id": "LIQUID", "type": "product"})
    doc["streams"][0]["to"]["unit"] = "F-1"
    doc["streams"][1:] = [{"id": "S2", "from": {"unit": "F-1", "port": "vapor"}, "to": {"unit": "GAS", "port": "in"}}, {"id": "S3", "from": {"unit": "F-1", "port": "liquid"}, "to": {"unit": "LIQUID", "port": "in"}}]
    return doc


GASES = ("propane", "n-butane")
Case = tuple[str, str, bool, Callable[[], Doc]]


def cases() -> Iterator[Case]:
    """(rule, what it is, must the rule speak, flowsheet)"""
    def heat(T: float) -> tuple[str, Doc]:
        return "heater", {"temperature": K(T)}

    for F in FLOWS:
        for T in (400.0, 600.0):
            yield "cooler_and_heater", f"{F:g} mol/s of nitrogen cooled from {T:g} K, water heated from 300 to 350 K", True, lambda F=F, T=T: lines(("nitrogen", T, 1e6, F, heat(320.0)), ("water", 300.0, 5e5, F / 5, heat(350.0)))
        yield "cooler_and_heater", f"{F:g} mol/s cooled from 305 K, the other heated from 300 K", False, lambda F=F: lines(("nitrogen", 305.0, 1e6, F, heat(290.0)), ("water", 300.0, 5e5, F / 5, heat(350.0)))
    yield "cooler_and_heater", "cooled from 330 K, the other heated from 340 K", False, lambda: lines(("nitrogen", 330.0, 1e6, 100.0, heat(310.0)), ("water", 340.0, 5e5, 20.0, heat(370.0)))
    yield "cooler_and_heater", "only heaters", False, lambda: lines(("nitrogen", 300.0, 1e6, 100.0, heat(400.0)), ("water", 300.0, 5e5, 20.0, heat(350.0)))

    for F in FLOWS:
        for T in (350.0, 420.0):
            yield "hot_product", f"{F:g} mol/s of water at 10 bar heated from 300 to {T:g} K, leaves hot", True, lambda F=F, T=T: lines(("water", 300.0, 1e6, F, heat(T)))
        yield "hot_product", f"{F:g} mol/s heated from 300 to 308 K", False, lambda F=F: lines(("water", 300.0, 1e6, F, heat(308.0)))
    yield "hot_product", "product cooler than what is heated", False, lambda: lines(("water", 300.0, 1e6, 100.0, heat(290.0)), ("water", 340.0, 1e6, 100.0, heat(345.0)))

    for factor in (1.6, 2.0, 3.0):
        for scale in (0.01, 1.0):
            yield "reflux_high", f"{factor:g} times the minimum reflux, {scale:g} of the example's feed", True, lambda f=factor, s=scale: column("column", scale=s, reflux_ratio_factor=f)
    for factor in (1.1, 1.25, 1.45):
        yield "reflux_high", f"{factor:g} times the minimum reflux", False, lambda f=factor: column("column", reflux_ratio_factor=f)

    for stages, feed, reflux in ((12, 6, 4.0), (15, 8, 3.0), (15, 8, 5.0), (20, 10, 5.0)):
        for scale in (0.01, 1.0):
            yield "few_stages", f"{stages} stages with a reflux of {reflux:g}, {scale:g} of the example's feed", True, lambda a=stages, b=feed, r=reflux, s=scale: column(scale=s, number_of_stages=a, feed_stage=b, reflux_ratio=r, pressure=101325.0)
    for stages, feed, reflux in ((25, 13, 1.6), (30, 15, 1.4), (40, 20, 1.4)):
        yield "few_stages", f"{stages} stages with a reflux of {reflux:g}", False, lambda a=stages, b=feed, r=reflux: column(number_of_stages=a, feed_stage=b, reflux_ratio=r, pressure=101325.0)

    for stage in (3, 5, 16, 18):
        for reflux in (2.5, 4.0):
            yield "feed_stage", f"feed on stage {stage} of 20, reflux {reflux:g}", True, lambda s=stage, r=reflux: column(number_of_stages=20, feed_stage=s, reflux_ratio=r, pressure=101325.0)
    for stage in (10, 11, 12):
        yield "feed_stage", f"feed on stage {stage} of 20", False, lambda s=stage: column(number_of_stages=20, feed_stage=s, reflux_ratio=2.5, pressure=101325.0)

    for P in (6e5, 8e5, 1e6):
        for scale in (0.01, 1.0):
            yield "cold_condenser", f"propane and butane at {P / 1e5:g} bar, {scale:g} of the example's feed", True, lambda P=P, s=scale: column("column", GASES, 290.0, s, pressure=P)
        yield "cold_condenser", f"propane and butane at {P / 1e5:g} bar, rigorous, reflux 2", True, lambda P=P: column("rigorous-column", GASES, 290.0, pressure=P, reflux_ratio=2.0)
    for P in (1.01325e5, 2e5):
        yield "cold_condenser", f"benzene and toluene at {P / 1e5:g} bar", False, lambda P=P: column("column", pressure=P)
    yield "cold_condenser", "propane and butane at 19 bar", False, lambda: column("column", GASES, 320.0, pressure=1.9e6)

    for P in (2e5, 4e5, 8e5):
        for scale in (0.01, 1.0):
            yield "high_pressure", f"benzene and toluene at {P / 1e5:g} bar, {scale:g} of the example's feed", True, lambda P=P, s=scale: column(pressure=P, scale=s)
    for P in (1.01325e5, 1.2e5):
        yield "high_pressure", f"benzene and toluene at {P / 1e5:g} bar", False, lambda P=P: column(pressure=P)
    yield "high_pressure", "propane and butane at 19 bar", False, lambda: column("column", GASES, 320.0, pressure=1.9e6)

    for F in FLOWS:
        for P in (6e5, 2e6):
            yield "throttled_pressure", f"{F:g} mol/s of water pumped to {P / 1e5:g} bar and throttled to 3 bar", True, lambda F=F, P=P: lines(("water", 300.0, 1e5, F, ("pump", {"pressure": PA(P)}), ("valve", {"pressure": PA(3e5)})))
    yield "throttled_pressure", "100 mol/s of nitrogen compressed to 6 bar and throttled to 3 bar", True, lambda: lines(("nitrogen", 300.0, 2e5, 100.0, ("compressor", {"pressure": PA(6e5)}), ("valve", {"pressure": PA(3e5)})))
    yield "throttled_pressure", "a control valve that takes half a bar", False, lambda: lines(("water", 300.0, 1e5, 100.0, ("pump", {"pressure": PA(1e6)}), ("valve", {"pressure_drop": PA(5e4)})))
    yield "throttled_pressure", "a heater between them that needs its pressure", False, lambda: lines(("water", 300.0, 1e5, 100.0, ("pump", {"pressure": PA(1e6)}), ("heater", {"temperature": K(400.0), "pressure": PA(9e5)}), ("valve", {"pressure": PA(3e5)})))
    yield "throttled_pressure", "a valve without a pump", False, lambda: lines(("water", 300.0, 1e6, 100.0, ("valve", {"pressure": PA(3e5)})))

    for F in FLOWS:
        for r in (8.0, 20.0):
            yield "hot_compressor", f"{F:g} mol/s of nitrogen from 1 to {r:g} bar", True, lambda F=F, r=r: lines(("nitrogen", 300.0, 1e5, F, ("compressor", {"pressure": PA(r * 1e5)})))
        yield "hot_compressor", f"{F:g} mol/s of nitrogen from 1 to 20 bar, then heated to 700 K", True, lambda F=F: lines(("nitrogen", 300.0, 1e5, F, ("compressor", {"pressure": PA(2e6)}), heat(700.0)))
    for r in (1.5, 2.0, 2.5):
        yield "hot_compressor", f"nitrogen from 1 to {r:g} bar", False, lambda r=r: lines(("nitrogen", 300.0, 1e5, 100.0, ("compressor", {"pressure": PA(r * 1e5)})))

    for F in (300.0, 1000.0, 3000.0):
        for r in (5.0, 10.0):
            yield "valve_with_power", f"{F:g} mol/s of nitrogen at 400 K from {r:g} bar to 1 bar", True, lambda F=F, r=r: lines(("nitrogen", 400.0, r * 1e5, F, ("valve", {"pressure": PA(1e5)})))
    yield "valve_with_power", "10 mol/s of nitrogen from 10 bar to 1 bar", False, lambda: lines(("nitrogen", 400.0, 1e6, 10.0, ("valve", {"pressure": PA(1e5)})))
    yield "valve_with_power", "a large flow of water", False, lambda: lines(("water", 300.0, 1e6, 9000.0, ("valve", {"pressure": PA(2e5)})))
    yield "valve_with_power", "a small pressure drop", False, lambda: lines(("nitrogen", 400.0, 1e6, 300.0, ("valve", {"pressure": PA(9.5e5)})))

    for F in FLOWS:
        yield "one_utility_level", f"{F:g} mol/s of nitrogen cooled from 500 to 285 K", True, lambda F=F: lines(("nitrogen", 500.0, 1e6, F, heat(285.0)))
        yield "one_utility_level", f"{F:g} mol/s of nitrogen heated from 300 to 500 K", True, lambda F=F: lines(("nitrogen", 300.0, 1e6, F, heat(500.0)))
    for text, T1, T2 in (("cooled from 300 to 285 K", 300.0, 285.0), ("cooled from 500 to 330 K", 500.0, 330.0), ("heated from 300 to 400 K", 300.0, 400.0)):
        yield "one_utility_level", f"nitrogen {text}", False, lambda a=T1, b=T2: lines(("nitrogen", a, 1e6, 100.0, heat(b)))

    for F in FLOWS:
        yield "heated_then_cooled", f"{F:g} mol/s of water heated to 350 K and cooled to 320 K", True, lambda F=F: lines(("water", 300.0, 5e5, F, heat(350.0), heat(320.0)))
        yield "heated_then_cooled", f"{F:g} mol/s of nitrogen cooled to 300 K and heated to 400 K", True, lambda F=F: lines(("nitrogen", 450.0, 5e5, F, heat(300.0), heat(400.0)))
    yield "heated_then_cooled", "heated twice", False, lambda: lines(("water", 300.0, 5e5, 100.0, heat(320.0), heat(350.0)))
    yield "heated_then_cooled", "cooled twice", False, lambda: lines(("nitrogen", 450.0, 5e5, 100.0, heat(400.0), heat(320.0)))
    yield "heated_then_cooled", "a compressor between heater and cooler", False, lambda: lines(("nitrogen", 280.0, 1e5, 100.0, heat(300.0), ("compressor", {"pressure": PA(2e5)}), heat(310.0)))

    for text, unit in (("a valve without a pressure drop", ("valve", {"pressure_drop": PA(0.0)})), ("a heater to the temperature that the stream has", heat(300.0)), ("a heater without a duty", ("heater", {"duty": q(0.0, "W")})),
                       ("a pump to the pressure that the stream has", ("pump", {"pressure": PA(5e5)}))):
        yield "no_effect", text, True, lambda u=unit: lines(("water", 300.0, 5e5, 100.0, u, heat(350.0)))
    for text, unit in (("a valve that takes 0.1 bar", ("valve", {"pressure_drop": PA(1e4)})), ("a heater that adds 1 K", heat(301.0)), ("a pump that adds 1 bar", ("pump", {"pressure_increase": PA(1e5)}))):
        yield "no_effect", text, False, lambda u=unit: lines(("water", 300.0, 5e5, 100.0, u, heat(350.0)))

    for purge in (0.02, 0.03, 0.04):
        yield "slow_recycle", f"HDA loop with a purge of {purge:.0%}", True, lambda p=purge: loop(p)
        yield "build_up", f"methane in the HDA loop with a purge of {purge:.0%}", True, lambda p=purge: loop(p)
    for purge in (0.3, 0.4, 0.5):
        yield "slow_recycle", f"HDA loop with a purge of {purge:.0%}", False, lambda p=purge: loop(p)
        yield "build_up", f"methane in the HDA loop with a purge of {purge:.0%}", False, lambda p=purge: loop(p)

    for purge in (0.05, 0.1, 0.2):
        yield "open_balance", f"HDA loop with a purge of {purge:.0%}, closed to 1 % only", True, lambda p=purge: loose(loop(p), 1e-2)
        yield "open_balance", f"HDA loop with a purge of {purge:.0%}", False, lambda p=purge: loop(p)

    for a, b in (("ethanol", "water"), ("ethanol", "benzene"), ("ethanol", "toluene"), ("acetone", "n-hexane"), ("acetone", "benzene"), ("methanol", "toluene")):
        yield "uncertain_pair", f"{a} and {b} half evaporated; no measured k_ij", True, lambda a=a, b=b: flash(a, b, "PR")
    yield "uncertain_pair", "n-hexane and toluene half evaporated; the k_ij was measured", False, lambda: flash("n-hexane", "toluene", "PR")
    yield "uncertain_pair", "a mixture of gases", False, lambda: lines(({"nitrogen": 0.5, "methane": 0.5}, 300.0, 1e6, 100.0, heat(400.0)))
    yield "uncertain_pair", "only 1 % of the second component", False, lambda: lines(({"ethanol": 0.99, "water": 0.01}, 300.0, 1e6, 100.0, heat(330.0)))


def run(job: tuple[str, str]) -> list[Doc]:
    """The advice on one flowsheet with the answer of its check. A job is (rule, text of the case), or ("", name of an example)."""
    from opd_engine.runtime import advise, simulate, try_advice

    rule, text = job
    must = None
    if rule:
        must, make = next((m, f) for r, t, m, f in cases() if (r, t) == job)
        doc = make()
    else:
        doc = example(text)
    if not (doc.get("results") or {}).get("converged"):
        solved = simulate(doc)
        assert solved["converged"], (job, solved["issues"])
        doc = solved["document"]
    rows = []
    for a in advise(doc)["advice"]:
        if rule in ("", a["rule"]):
            answer = try_advice(doc, {"change": a["change"], "check": a["check"]})
            rows.append({"rule": a["rule"], "case": text, "must": must, "advice": a["id"], "outcome": answer["outcome"] or "not_solved",
                         "cost": answer["figures"].get("annual_cost", {}).get("difference")})
    return rows or [{"rule": rule, "case": text, "must": must, "advice": None, "outcome": None, "cost": None}] if rule else rows


def collect(only: str = "") -> list[Doc]:
    jobs = [(r, t) for r, t, _, _ in cases() if only in ("", r)] + [("", p.name.removesuffix(".opd.json")) for p in sorted((ROOT / "examples").glob("*.opd.json")) if not only]
    with ProcessPoolExecutor(4) as pool:
        return [row for rows in pool.map(run, jobs) for row in rows]


def verdict(outcome: str) -> str:
    return "improved" if outcome in IMPROVED else "depends" if outcome in DEPENDS else "not"


def markdown(rows: list[Doc]) -> str:
    from opd_engine.advice.rules import RULES, VERSION

    out = ["# Are the rules of the advice right?", "", f"Written by `engine/scripts/advice_check.py` for version {VERSION} of the rules (T1431). Do not edit by hand.", "",
           "For every rule there are flowsheets where it must speak and flowsheets where it must stay silent; which is which follows from how they are built. Every advice, on these and on the examples of the repository, was then "
           "calculated on a copy. *Improved*: cheaper with equipment, simpler, or the question of the rule was answered with yes. *Depends*: the running cost falls but a price is missing, or the price of the product decides. "
           "*Did not improve*: no gain, a product was lost, or the copy did not solve.", "",
           "The flowsheets are ours and most are swept over a size from a pilot plant to a large one, so the share is a property of this list, not a probability for your plant. A rule that is wrong more often than right is removed or narrowed.", "",
           "| Rule | Must speak: spoke | Must be silent: silent | Advice calculated | Improved | Depends | Did not improve | Share that did not improve |", "|---|---|---|---|---|---|---|---|"]
    for rule in RULES:
        mine = [r for r in rows if r["rule"] == rule["id"]]
        speak, silent = ({r["case"]: r["advice"] is not None for r in mine if r["must"] is must} for must in (True, False))
        count = Counter(verdict(r["outcome"]) for r in mine if r["advice"])
        total = sum(count.values())
        out.append(f"| `{rule['id']}` | {sum(speak.values())} of {len(speak)} | {len(silent) - sum(silent.values())} of {len(silent)} | {total} | {count['improved']} | {count['depends']} | {count['not']} | {count['not'] / total:.0%} |")
    out += ["", "## Advice that did not improve the flowsheet", "", "| Rule | Flowsheet | Answer | Yearly cost, USD |", "|---|---|---|---|"]
    out += [f"| `{r['rule']}` | {r['case']} | {r['outcome'].replace('_', ' ')} | {'–' if r['cost'] is None else format(r['cost'], '+,.0f')} |" for r in rows if r["advice"] and verdict(r["outcome"]) == "not"]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    wanted = sys.argv[1] if len(sys.argv) > 1 else ""
    answers = collect(wanted)
    if wanted:
        for row in answers:
            print(row)
    else:
        (ROOT / "docs" / "ADVICE_RULES.md").write_text(markdown(answers), encoding="utf-8")
