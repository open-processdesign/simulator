# Repeated separations and time to first cost comparison

Run from the root with the development and reference dependencies installed.

    PYTHONPATH=engine:engine/tests python validation/t1510/measure.py
    python -m pytest -q engine/tests/test_separation_store.py

These are repository test fixtures, with no published validation claim. The script runs the ordinary uncached adapter on every candidate for the equimolar alkane cases from test_sequences.case. Group each column first by its intended products and then by its actual inlet stream. The test counts real shortcut calls with reuse enabled and checks exact equality of every screening figure and reason against the full adapter.

| Components | Columns | Distinct cuts | Cuts with distinct feeds | Cached calls |
|---|---:|---:|---:|---:|
| 4 | 15 | 10 | 13 | 13 |
| 5 | 56 | 20 | 40 | 40 |

For example the same pentane/hexane cut in the four-component case needs 1836630.8894422571 and 1838559.554510766 W in different trees. For five components the isopentane versus pentane and hexane cut ranges from 6207254.920763893 to 6207796.526282136 W. Upstream losses and non-key distribution change the inlet. A cache keyed only by intended products would report a wrong duty on at least one path.

The first T1374 comparison on test_sequence_evaluate.case with test_sequence_cost.SETTINGS took 20.751 s in one local Python run, from generation through screening, rigorous evaluation and costing, excluding imports and additional search. Both candidates were costed. This exceeds 5 s. A single native timing cannot predict a browser time. The ternary comparison has no repeated cuts. D959 changes only the four- and five-component shortcut path.

## D1074 baseline profile

The first T1374 ranking took 16.55 s with 93 fixed-reflux column solves
across two qualifying candidates. Ranked inclusive stack counts out of
399 samples were 310 in the column solver (78%), including 262 in raw
flashes (66%) and 206 in liquid fugacity temperature derivatives (52%).
Screening accounted for 86 samples (22%), including 78 in property data
loading (20%). These counts overlap along the call stack. See D1074 for
the exact comparison and timing rules.

Extending the existing D981 target cache to the ternary comparison reduced
fixed-reflux solves from 93 to 81 and sampled wall time from 16.55 to
15.71 s. Both rows still met their targets. SEQ-1 had the lowest annual
cost at 2,024,519.51 USD/yr and SEQ-2 was indistinguishable at
2,243,164.82 USD/yr under the fixture uncertainty. The two complete
results matched exactly after omitting timing. **The 5 s target is still
missed.** Shared desktop load can account for a wall-time difference
this small. The 12 avoided solves are directly counted.

From the worktree root, reproduce the isolated comparisons with one
native numerical thread. Save results under `build/` so later runs can
compare the complete candidate order, status, figures and reasons.

```powershell
$env:PYTHONPATH = "$PWD\engine"
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
New-Item -ItemType Directory -Force build/sequence-speed | Out-Null
foreach ($case in 'ranking', 'four') {
    & ..\..\.venv\Scripts\python.exe validation/t1510/profile_sequence.py $case "build/sequence-speed/before-$case.json" --sample --cold-targets
    if ($LASTEXITCODE) { throw "Baseline failed for $case" }
    & ..\..\.venv\Scripts\python.exe validation/t1510/profile_sequence.py $case "build/sequence-speed/after-$case.json" --sample --against "build/sequence-speed/before-$case.json"
    if ($LASTEXITCODE) { throw "Comparison failed for $case" }
}
```

The profiler samples Python stacks at roughly 20 ms intervals, subject to
thread scheduling. Timings are native Python on a shared desktop. Browser
execution is expected to be slower. Browser, phone and peak memory were
not measured in this run.

The column and thermo checks passed 72 tests. The focused sequence batch
passed 72 tests, including the new scope and ranking identity checks.
The wider local sequence run reached 100% test execution and was
interrupted before its final summary. To get a confirmed result for the
additional screening and longer sequence cases, use the same environment
above and run:

```powershell
& ..\..\.venv\Scripts\python.exe -m pytest -q -n 2 --basetemp .pt engine/tests/test_screening.py engine/tests/test_sequence_evaluate.py::test_close_boilers_match_middle_purity_even_when_recoveries_differ engine/tests/test_sequence_cost.py::test_stop_retains_best_and_counts_solutions
```

## D1077 column work

| Case | Before, s | After, s | Fixed-reflux solves |
| --- | ---: | ---: | ---: |
| First T1374 ranking | 14.72 | 13.56 | 81 |
| Four-alcohol isolated SEQ-1 | 31.50 | 13.70 | 47 |

Both complete outcomes matched exactly with timing and timestamps removed.
The first ranking still exceeds 5 s. The four-alcohol timing measures one
tree in isolation. See [the D1077 replay and safety checks](../t1512/README.md#d1077-rigorous-column-timings).
