# T1374 engine timing

One wall-clock run on 27 December 2026, after imports. The feed is the first entry of [screening_feeds.json](../engine/tests/data/screening_feeds.json). The comparison is marked as a fixture. The capital charge and uncertainty are test inputs. This exercise measures execution and tests incumbent retention. It does not validate the economics of a plant.

| Operation | Elapsed | Processor and memory | Runtime and browser |
|---|---:|---|---|
| Generate, screen, solve, size, cost and report both sequences | 10.55 s | AMD EPYC 9V45 96-Core Processor, 8 GiB container limit | CPython 3.12.14, thermo 0.6.1, no browser |
| Reprice, try 16 neighbouring designs and report | 71.71 s | AMD EPYC 9V45 96-Core Processor, 8 GiB container limit | CPython 3.12.14, thermo 0.6.1, no browser |

The first ranking exceeded the 5 s target. The improvement finished within the 10 min target. These are single measurements. Chromium 156.0.8078.79 was installed but was not used. No browser performance claim follows.

The annual costs decreased from 2,024,519.51 to 2,013,921.92 USD/year for the direct sequence and from 2,243,164.82 to 2,237,383.33 USD/year for the indirect sequence. Both remained indistinguishable under the fixture uncertainty. These are calculated scenario costs on D853's common basis.

## Reproduce

From the root with engine reference and test dependencies installed, run the following in a fresh process.

```sh
OPENBLAS_NUM_THREADS=1 PYTHONPATH=engine:engine/tests python - <<'PY'
from time import perf_counter
from test_sequence_evaluate import case
from opd_engine.synthesis.evaluate import evaluate, cost_and_search
from opd_engine.synthesis.report import report

settings = dict(operating_hours=8000, capital_charge=0.2, relative_uncertainty=0.1)
start = perf_counter()
solved = evaluate(case().model_copy(update={"origin": "fixture"}))
for budget in (0, 16):
    result = cost_and_search(solved, budget=budget, **settings)
    ranking = report(result)
    print(perf_counter() - start, result.search, [c.cost.annual_cost.value for c in result.candidates])
    start = perf_counter()
PY
```
