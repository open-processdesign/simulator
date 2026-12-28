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

## Results of 2026-12-28, not validated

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
the lowest duty, so none is preferred. Raw results are in the four CSV files.
Runtime must come down before the budget can be tested again. The two exact
reuse options above and a retry that solves only the corrected column are
the first candidates.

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
