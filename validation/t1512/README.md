# T1512 part 1. Five-component rigorous replay, not validated

[D980](../../DECISIONS.md#d980---five-component-rigorous-engineering-trials-t1512)
records both feed sources, the prospective acceptance limits, and the
coverage rule. The five-component path reuses the D979 solver and terminal
rate correction. It preserves all 14 rows and tries the strongest reliable
shortcut scores first. A 55 s deadline and a cap of 15 flowsheet attempts
apply between solves. Six-component comparisons stop at screening.

## Where the time goes

The [D979 runs](../t1511/RIGOROUS.md) report 80–95 fixed-reflux column solves
per tree over two attempts, or about 13–16 per column target search.
Every reflux evaluation starts the column's temperature profile at its
feed bubble/dew estimate, its vapor profile at constant molar overflow
and its phase compositions at the feed composition. The solver then
iterates bubble points and material and energy balances across all stages.
The 106–119-stage hydrocarbon separations have more work per evaluation.

1. Memoize exact reflux evaluations within a target search. The explicit
   bracket check solves both endpoints, Brent evaluates them again, and
   the final profile is normally solved again at the returned root.
   Reuse the exact endpoint and final profiles with the same solver
   tolerances and trial reporting. That would avoid about three calls per
   column target search, or about 18 of the typical 90 calls in D979.
   This is a call estimate. The wall-time saving depends on the stages and
   iterations of the duplicated trials.
2. Reuse exact rigorous column inputs and outputs across trees and retries.
   With shared initial specifications, the 14 trees have four root cuts,
   so up to ten of 56 first-pass column target searches could be saved at
   the root alone. A terminal-only correction can also reuse its unchanged
   ancestors in a retry, saving one to three searches when those ancestors
   have identical inputs. Key by full inlet state, property method and
   column specifications and keep the store scoped to one run. T1510's
   shortcut count of 40 distinct states gives no rigorous hit count.

Nearby reflux trials could eventually start from previous stage profiles.
That can change convergence and requires a numerical comparison and a cold
fallback. No performance optimization was applied in this part. The
three- and four-component plans and generated rigorous documents match the
previous revision exactly across 32 fixture feeds in the solve-free comparison. The existing
solver and acceptance tolerances are shared. Numerical results were not
rerun in this part.

All 14 trees were kept by shortcut screening on each feed. SEQ-8 was first
for the hydrocarbons and SEQ-6 for the alcohols.

## Results of 2026-12-28 before exact reuse, not validated

| Feed | Run | Qualified | Lowest and highest duty of qualified trees, MW | Wall time |
| --- | --- | ---: | --- | ---: |
| hydrocarbons | bounded | 0 of 14 | none | 100 s |
| hydrocarbons | full | 12 of 14 | 12.63 to 14.29 | 1115 s |
| alcohols | bounded | 0 of 14 | none | 99 s |
| alcohols | full | 10 of 14 | 12.01 to 15.25 | 866 s |

The bounded runs start one hydrocarbon tree and two alcohol trees. Each
needs a rate correction, and the budget ends before it. No tree qualifies
within the budget on either feed. **The app's 55 s budget therefore does not
give a five-component comparison yet.** D980 coverage is formally
inconclusive because the full runs are incomplete. It cannot pass with
these bounded runs, because they contain no qualified tree.

In the full runs all trees that received their correction qualify. The six
others (hydrocarbon SEQ-8 and SEQ-13, alcohol SEQ-1, SEQ-7, SEQ-9 and
SEQ-12) used their 240 s allowance, or the 480 s watchdog, before it. This is
a time limit and says nothing about these trees. Six processes ran at once
on eight cores, which slows each solve. The two alcohol trees of the bounded
run took 35 and 60 s for one attempt, and one attempt in the full run took
215 to 330 s.

The qualified trees of each feed lie inside the 30% screening band around
the lowest duty, so none is preferred. The CSV files of these runs were
replaced by those of part 2 and remain in the repository history.
Runtime must come down before the budget can be tested again. The two exact
reuse options above and a retry that solves only the corrected column are
the first candidates.

## Part 2. Exact column target reuse, not validated

D981 applies to the five-component rigorous evaluation. Within a target
search, Brent and the trace see the same trial sequence, including the
bracket endpoints and final root. The solver computes each exact reflux
value once. Across a comparison, successful target profiles are shared by
full inlet state, ordered component data, effective property method and
parameters, and column ports, options and specifications. This lets a
retry run only the changed cut and any downstream cut with a changed
inlet or specification. The flowsheet still rebuilds streams, balances,
rating results and diagnostics through the reference adapter. Each
evaluation starts with an empty store.

To reproduce the serial before/after measurement from the repository root:

```powershell
.\.venv\Scripts\python.exe validation/t1512/measure.py hydrocarbons
.\.venv\Scripts\python.exe validation/t1512/measure.py alcohols
```

The script measures the first screening choice in each feed with the
offline allowance. It prints each flowsheet attempt's seconds and
fixed-reflux solve count. It compares the complete rigorous result,
excluding elapsed time, with the default cold result.

| Feed and first tree | Cold total | Exact reuse total | First attempt with reuse | Correction with reuse |
| --- | ---: | ---: | ---: | ---: |
| Hydrocarbons, SEQ-8 | 289.7 s / 124 solves | 139.8 s / 72 solves | 119.1 s / 50 solves | 20.7 s / 22 solves |
| Alcohols, SEQ-6 | 108.5 s / 114 solves | 50.2 s / 55 solves | 42.1 s / 45 solves | 8.1 s / 10 solves |

Both complete rigorous results were identical, including stage profiles,
trace, balances, product recoveries and duties. The first-attempt column
solve counts fell by 12 in both trees. The hydrocarbon correction
reran two target searches and the alcohol correction reran one.

An experimental warm start seeded the temperatures, phase compositions and
vapour flows from the closest completed profile within 15% of the new reflux
ratio. It solved the bracket endpoints cold and fell back to cold starts
after a seeded solve failed or the returned root missed the target.
Hydrocarbons took 106.3 s and 168 solves. Alcohols took 39.4 s and
114 solves. Both runs qualified and met the D981 limits on duty, reflux and
stream compositions. The largest stage mole fraction differences were
1.6033e-7 and 1.6037e-7, respectively, above the 1e-7 limit on both feeds.
The five-component evaluator uses exact reuse with cold starts.

At these timings the bounded hydrocarbon evaluation would return after
about 119 s, plus screening, with the first attempt complete. The alcohol
evaluation can start its second tree at about 42 s. Allow roughly 90–105 s
in total, plus screening, using the prior second-tree time as a guide.
The 55 s limit controls when another attempt may start. D980 tries all
eligible trees before any correction, even though the isolated alcohol
tree fit both attempts into 55 s. A bounded run on the full feeds is
needed to measure reuse across different trees and verify coverage.

## Run offline

From the repository root in PowerShell:

```powershell
foreach ($feed in 'hydrocarbons', 'alcohols') {
    .\.venv\Scripts\python.exe validation/t1512/replay.py $feed "validation/t1512/$feed-bounded.csv" --bounded
    .\.venv\Scripts\python.exe validation/t1512/replay.py $feed "validation/t1512/$feed-full.csv" --bounded-csv "validation/t1512/$feed-bounded.csv"
}
```

The full replay starts one process per tree with at most six active
(`--jobs`). Completed rows are saved atomically as each worker returns.
Run the same command to resume. Worker errors are retried. Use a different
output path when changing the feed or allowance. Use the same code and
inputs throughout a resumed run. Each worker can start attempts for up to
240 s and has an external timeout of 480 s. Based on T1511 timings and
three waves of jobs, allow roughly 5–12 minutes per full feed plus screening,
with up to about 24 minutes if each wave reaches the watchdog. The bounded
run stops starting trials at 55 s and can spend the length of one more
attempt before it returns. A tree can need a second attempt to qualify.

The CSV retains screening and rigorous status, elapsed solve time, attempts,
available duties and stages, and product recovery minus plan. Untouched
trees have blank duties and products. The replay prints the recovery ranges
across measured rows. The full replay records the number of column solves
per tree, then compares the bounded CSV to its qualifying
minimum-duty group. See D980 for the pass, fail and inconclusive conditions.
Full and bounded qualification, desktop and phone time and memory, and an
independent matched reference remain open.

### Both feeds with exact reuse, 2026-12-29

| Feed | Run | Qualified | Lowest and highest duty of qualified trees, MW | Wall time |
| --- | --- | ---: | --- | ---: |
| hydrocarbons | bounded | 0 of 14 | none | 85 s |
| hydrocarbons | full | 14 of 14 | 12.63 to 14.29 | 500 s |
| alcohols | bounded | 0 of 14 | none | 65 s |
| alcohols | full | 14 of 14 | 11.70 to 15.25 | 246 s |

All 28 trees now qualify in the full runs. The 22 trees that qualified
before have the same stage counts, duties, purities and recoveries, digit
for digit. The six trees that had run out of time qualify after one
correction. Five processes ran at once, six before.

**D980 coverage fails on both feeds.** The full runs are complete, so it is
no longer inconclusive. All 14 trees of each feed lie inside the 30%
screening band around the lowest duty, and the bounded runs qualify none.

- Hydrocarbons: the first attempt of one tree alone takes longer than 55 s
  (82 s here), and every tree needs a correction.
- Alcohols: the two trees that start, SEQ-6 and SEQ-1, both need a
  correction, which D980 leaves until every tree had its first attempt.
  Correcting a tree before starting the next one would fit SEQ-6 (50 s
  alone). It was not tried, because it would change D980 after its result.

The app therefore still gives no five-component comparison within 55 s.
That needs a longer allowance or a faster column solver.

## D1074 baseline profile

Isolated alcohol SEQ-6 took 40.84 s on the current Windows desktop with
D981 enabled. It used 55 fixed-reflux solves in two attempts (45 then 10).
The first attempt returned at 33.79 s and the correction qualified by
55 s in isolation. Of 1122 inclusive stack samples, 1115 were in column
solves (99.4%), including 993 in raw flashes (89%), 627 in phase stability
testing (56%), and 326 in the bubble/dew iteration (29%). The percentages
overlap along the call stack.

The extension of exact target reuse to smaller comparisons left the
D981 path at 55 solves. The repeated sample took 34.39 s and matched
the saved result exactly, including the 12,013,225.07 W reboiler total.
One of one isolated trees qualified before 55 s in both runs. These
timings illustrate the desktop run-to-run variability. The solve count
and amount of reused work were the same.

A separate probe saw 21,084 bubble/dew requests and 20,982 distinct
inputs when keyed by the same thermodynamic instance, composition,
pressure and vapour fraction. Only 102 requests (0.48%) repeated an
exact input, so an exact flash cache on that basis was not adopted.

| Bounded feed | D981 wall time, s | D1074 wall time, s | D1074 fixed-reflux solves | First attempts returned by 55 s | Qualified |
| --- | ---: | ---: | ---: | ---: | ---: |
| Alcohols | 65 | 61.83 | 92 | 1 | 0 of 14 |
| Hydrocarbons | 85 | 123.91 | 50 | 0 | 0 of 14 |

The D981 bounded CSVs did not record solve counts. For alcohols, SEQ-6
returned its first attempt at 28.84 s and SEQ-1 returned after the
deadline. For hydrocarbons, SEQ-8 was the only tree started and its
first attempt returned after the deadline. The runs received no rate
corrections. All bounded statuses, reasons and duties matched the saved
CSVs exactly. The saved full comparison qualified 14 of 14 on each
feed, so D980 coverage still fails on both.

An experiment skipped the eager evaluation of the starting composition's
activity coefficients in the stability-test shortcut. All three saved
comparisons matched, but the four- and five-alcohol trees took 27.51 s
and 39.90 s against 27.12 s and 34.39 s for the retained version. With
the same solve counts and no measured gain, the experiment was reverted.

The long replay below checks the saved full CSVs exactly for duties,
qualification, stage counts, products and reasons, then reports D980
coverage against the new bounded results. Use a new output directory
for a fresh run. Each feed's full command can take several minutes.
From the worktree root:

```powershell
$env:PYTHONPATH = "$PWD\engine"
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
New-Item -ItemType Directory -Force build/sequence-speed | Out-Null
foreach ($feed in 'alcohols', 'hydrocarbons') {
    $base = "build/sequence-speed/five-$feed"
    & ..\..\.venv\Scripts\python.exe validation/t1512/replay.py $feed "$base-bounded.csv" --bounded
    if ($LASTEXITCODE) { throw "Bounded replay failed for $feed" }
    & ..\..\.venv\Scripts\python.exe validation/t1512/replay.py $feed "$base-full.csv" --jobs 2 --bounded-csv "$base-bounded.csv" --reference-csv "validation/t1512/$feed-full.csv"
    if ($LASTEXITCODE) { throw "Full replay check failed for $feed" }
}
```

The five-component path remains not validated. Browser execution is expected
to be slower than native Python. Phone and peak memory remain open.

## D1077 rigorous column timings

Runs used one native numerical thread on the shared Windows desktop. The
example timings include the first property load and exclude imports. The
isolated sequence timings use the established offline allowance. The first
ranking includes screening, evaluation and costing. All seven complete results
matched exactly after removing timestamps and elapsed time.

| Case | Before, s | After, s | Fixed-reflux solves |
| --- | ---: | ---: | ---: |
| Benzene/toluene rigorous column (PR example) | 1.55 | 1.43 | 1 |
| Methanol/water (NRTL test fixture) | 1.67 | 1.30 | 1 |
| Ethanol extractive column (Dortmund UNIFAC example) | 3.11 | 2.12 | 1 |
| Butanol/water decanter and rigorous columns (NRTL recycle example) | 4.44 | 3.97 | MESH |
| Four alcohols, isolated SEQ-1 | 31.50 | 13.70 | 47 |
| Five alcohols, isolated SEQ-6 | 46.07 | 16.30 | 55 |
| First ternary ranking (IDEAL) | 14.72 | 13.56 | 81 |

A separate warm comparison toggled the provisional flash and gave
0.18–0.19 s versus 0.10–0.11 s for PR, 0.53–0.56 s versus 0.33–0.35 s for
NRTL, and 1.36–1.41 s versus 0.53–0.55 s for Dortmund UNIFAC. The recycle
example uses the MESH solver throughout. The first ranking uses the
composition-independent flash path. Small timing differences on this shared
desktop may reflect system load.

SEQ-6 still required 45 solves in its first attempt and 10 in the correction.
Its first attempt returned at 13.54 s and the final reboiler total remained
12,013,225.07 W. The four-alcohol SEQ-1 still required 36 and 11 solves and
its reboiler total remained 11,119,738.35 W. D980 full-feed coverage and the
published comparisons remain open.

The baseline SEQ-6 stack profile found 954 of 961 samples in the column
solver, 840 in raw flashes, 542 in Michelsen stability testing and 266 in
the bubble-point iteration. Most stability work was in the UNIFAC activity
routine. The Michelsen–Mollerup bubble algorithm repeatedly evaluates liquid
fugacity and its temperature derivative. The provisional path runs the
original bubble-point guesses and convergence algorithms. Each final stage
has a full bubble flash and an explicit liquid stability check at its own
pressure. A disagreement or failed check retries with full flashes from the
cold initial profile. Known split-prone mixtures use full flashes throughout.
The butanol/water test rejects the one-liquid bubble and finds a second liquid
in the converged two-liquid column.

In the recycle cProfile run, 28 MESH solves took 0.83 s cumulatively out of
6.73 s under instrumentation. Newton residuals and Jacobians took 0.65 s,
including 0.38 s in the stage liquid-split path. The existing MESH stability
and final recheck are used for those columns.

Phase objects computed for stage enthalpy also provide the next iteration's
fugacities. The component-balance loop had little sampled cost, so it keeps
its scalar arithmetic. Caching the raw property packages was reverted after
the isolation test showed that a deep copy still shared mutable vapour-pressure
correlation objects.

To compare the examples, use `validation/t1512/column_speed.py` with one of
`cubic`, `nrtl`, `extractive` or `recycle` and a JSON output path. After saving
the baseline, pass `--against <baseline.json>` to check the complete result.
Use `--warm --cold` and then `--warm` for a same-code comparison of the flash
paths. The D1074 commands above replay the full feeds and compare the full
CSVs. Each of those runs can take several minutes. The [four-component replay
commands](../t1511/RIGOROUS.md) cover the corresponding smaller full feeds.

### Full feeds and the 55 s budget after D1077

Measured on 31 December 2026 on the same shared Windows desktop, with one
numerical thread, one worker in the bounded runs and three workers in the full
runs. All 28 full trees match the saved duties, products, qualification and
reasons.

| Feed | One tree before (D981), s | One tree now, s | Qualified within the budget, before | Now |
| --- | ---: | ---: | ---: | ---: |
| Five alcohols | 53 to 92 | 16 to 23 | 0 of 14 | 2 of 14 |
| Five hydrocarbons | 113 to 182 | 29 to 42 | 0 of 14 | 0 of 14 |

The saved runs were made with a different number of workers and load, so the
times show the size of the change only. The coverage test passes for the
alcohols: SEQ-3 and SEQ-8 qualify within the budget and belong to the group
that cannot be told apart from the best. It fails for the hydrocarbons, where
no tree qualifies in time. The bounded alcohol run took 60.8 s in total,
because an attempt that has started is finished. The four-component runs are
in [T1511](../t1511/RIGOROUS.md).
