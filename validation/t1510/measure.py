"""Run with PYTHONPATH=engine:engine/tests from the root. Inputs are test fixtures."""
import json
from collections import defaultdict
from time import perf_counter

from test_sequences import case, generate
from test_sequence_cost import SETTINGS
from test_sequence_evaluate import case as ternary
from opd_engine.runtime import simulate
from opd_engine.synthesis.evaluate import cost_and_search, evaluate


def measure(n):
    cuts = defaultdict(dict)
    solved = 0
    for candidate in generate(*case(n)).candidates:
        answer = simulate(candidate.document)
        if not answer["converged"]:
            raise RuntimeError(answer["issues"])
        results = answer["document"]["results"]
        for column in candidate.columns:
            key = tuple(column.distillate), tuple(column.bottoms)
            inlet = next(s["id"] for s in candidate.document["streams"] if s["to"]["unit"] == column.unit)
            feed = results["streams"][inlet]
            identity = json.dumps(feed, sort_keys=True)
            duty = results["units"][column.unit]["reboiler_duty"]["value"]
            cuts[key][identity] = duty
            solved += 1
    print(n, solved, len(cuts), sum(map(len, cuts.values())))
    for key, feeds in cuts.items():
        duties = list(feeds.values())
        if len(set(duties)) > 1:
            print(key, min(duties), max(duties))
            break


if __name__ == "__main__":
    start = perf_counter()
    ranked = cost_and_search(evaluate(ternary()), **SETTINGS)
    print("seconds", perf_counter()-start, [c.cost.status for c in ranked.candidates], flush=True)
    for size in (4, 5):
        measure(size)
