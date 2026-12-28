"""D982 source inputs and utility-cost comparison, not validated."""
import argparse
import math
import os
from time import monotonic

for variable in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[variable] = "1"

from opd_engine.synthesis.evaluate import PURITY_TOLERANCE, evaluate
from opd_engine.synthesis.report import difference_uncertainty
from opd_engine.synthesis.screening import screen
from opd_engine.synthesis.sequences import generate
from opd_engine.utilities import utilities

FEEDS = {
    "alkanes": (101325, (("pentane", "109-66-0"), ("hexane", "110-54-3"), ("heptane", "142-82-5"))),
    "propane": (500000, (("propane", "74-98-6"), ("pentane", "109-66-0"), ("hexane", "110-54-3"))),
    "aromatics": (101325, (("benzene", "71-43-2"), ("toluene", "108-88-3"), ("p-xylene", "106-42-3"))),
}
RELATIVE_UNCERTAINTY = 0.10


def quantity(value, unit):
    return {"value": value, "unit": unit}


def run(feed, mode, sequence):
    pressure, components = FEEDS[feed]
    doc = {"name": feed, "thermo": {"package": "PR"},
           "components": [{"id": name, "name": name, "cas": cas} for name, cas in components]}
    request = {"feed": {"pressure": quantity(pressure, "Pa"), "molar_flow": quantity(100, "mol/s"),
                        "vapor_fraction": quantity(0, "1"),
                        "mole_fractions": {name: 1 / 3 for name, _ in components}},
               "targets": [{"component": name, "purity": 0.98, "recovery": 0.98} for name, _ in components]}
    if mode == "utility":
        request["pressure_selection"] = {}
    comparison = screen(generate(doc, request))
    if comparison.halted:
        print(mode, [(r.code, r.params) for r in comparison.halted], flush=True)
        return {}
    chosen = [c for c in comparison.candidates if sequence in ("both", c.id)]
    costs = {}
    for c in chosen:
        if c.screening.status == "eliminated":
            c = c.model_copy(update={"screening": c.screening.model_copy(update={"status": "kept", "reasons": []})})
        trial = comparison.model_copy(update={"candidates": [c]})
        start = monotonic()
        solved = evaluate(trial).candidates[0]
        r = solved.rigorous
        pressures = [u["specs"]["pressure"]["value"] for u in solved.document["units"]
                     if u["type"] == "shortcut_column"]
        print(f"{mode} {c.id} {c.structure}, {r.status}, {monotonic() - start:.2f} s, Pa {pressures}", flush=True)
        if r.document:
            plan = utilities(r.document, {})
            for row in plan["loads"]:
                print(f"  {row['id']}: {row['duty']['value'] / 1e6:.5f} MW, "
                      f"{row['high_temperature']['value']:.3f} K, {row['utility']}", flush=True)
            design = {f.source.stream: f.value for f in r.figures if f.quantity == "design_purity"}
            for product in r.products:
                print(f"  {product.component} purity {product.purity.value:.9f}, recovery {product.recovery.value:.9f}, "
                      f"purity error {product.purity.value - design[product.stream]:+.2g}", flush=True)
            if r.status == "solved" and plan["complete"] and all(row["utility"] != "fired_heat" for row in plan["loads"]):
                costs[c.id] = plan["totals"]["annual_cost"]["value"]
                print(f"  utility bill USD/year {costs[c.id]:.2f}", flush=True)
        if r.status != "solved":
            print(f"  {[(reason.code, reason.params) for reason in r.reasons]}", flush=True)
    return costs


def order(costs, mode):
    if len(costs) != 2:
        print(f"{mode}: unresolved, fewer than two qualifying bills")
        return None
    a, b = costs["SEQ-1"], costs["SEQ-2"]
    gap = a - b
    band = difference_uncertainty(RELATIVE_UNCERTAINTY * a, RELATIVE_UNCERTAINTY * b)
    raw = "SEQ-1" if gap < 0 else "SEQ-2" if gap > 0 else "tie"
    print(f"{mode}: raw winner {raw}, signed gap {gap:+.2f}, D772 band {band:.2f} USD/year", flush=True)
    return math.copysign(1, gap) if abs(gap) > band else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("feed", choices=FEEDS)
    parser.add_argument("--mode", choices=("both", "fixed", "utility"), default="both")
    parser.add_argument("--sequence", choices=("both", "SEQ-1", "SEQ-2"), default="both")
    args = parser.parse_args()
    modes = ("fixed", "utility") if args.mode == "both" else (args.mode,)
    print(f"Not validated. {args.feed}, purity match tolerance {PURITY_TOLERANCE:g}, decomposition limit unknown.",
          flush=True)
    orders = [order(run(args.feed, mode, args.sequence), mode) for mode in modes]
    if len(orders) == 2:
        print("D982 ranking change:", "unresolved" if None in orders else
              "demonstrated" if orders[0] * orders[1] == -1 else "not demonstrated", flush=True)
