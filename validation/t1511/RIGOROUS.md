# T1511 rigorous runs — not validated

Both results use D977. Run from the repository root with the reference
dependencies installed.

    python validation/t1511/replay.py alcohols
    python validation/t1511/replay.py hydrocarbons

Each tree runs in its own process on one native numerical thread, with the
three D977 rounds and all D977 acceptance limits. The 55 s interactive
budget is replaced by 240 s per tree (`--seconds`). This offline allowance
was set after the first run and after an unscored timing run, so it is not
prospective. It changes no acceptance limit.

The first version of this replay gave each tree about 10 s and interrupted
the solver through Python line tracing. It reported a budget stop for all
ten trees. Tracing slowed each column solve, and one untraced attempt takes
35 to 37 s on the alcohols, so those stops described the replay and not the
solver. The interactive API still stops starting attempts after 55 s and
can therefore leave trees unevaluated.

**D977 runs.** All ten trees gave complete, balanced solutions, but in each
tree at least one product missed the common planned purity by more than
5e-6 (9e-6 to 8e-5 for the alcohols, 4e-5 to 1.9e-3 for the hydrocarbons).
Three reflux targets hold three purities, the fourth floats, and the stage
changes of D977 did not remove the gap. None of these rows qualified.

**D979 runs.** D979 replaces the stage changes by the rate correction that
the ternary code already uses. The rule was written after the D977 runs and
before these. All ten trees qualify after one correction. The tables below
show these runs. Purity is matched within 5e-6. Recovery is above its
minimum but not equal between the trees, by up to 9.4e-5 for the alcohols
and 2.7e-3 for the hydrocarbons.

**Reading.** Each feed has a lowest duty, but every other tree lies inside
the 30% screening band per total, so the trees cannot be distinguished.
Stage counts come from the shortcut and are not optimised.

## Equimolar alcohols — not validated

A = methanol, B = ethanol, C = 1-propanol, D = 1-butanol. Use the Ghadrdan
composition, saturated liquid, and an engineering run basis of 100 mol/s,
101325 Pa and 95% minimum purity and recovery for every product. This
pressure and throughput are simulation inputs. The bundled NRTL data use
ChemSep for methanol/1-butanol and NIST ThermoML fits for the other five
pairs. The corresponding publications are
[methanol/ethanol](https://doi.org/10.1021/je0601309),
[methanol/1-propanol](https://doi.org/10.1016/j.jct.2011.08.006),
[ethanol/1-propanol](https://doi.org/10.1016/j.fluid.2012.05.016),
[ethanol/1-propanol](https://doi.org/10.1016/j.fluid.2015.04.009),
[ethanol/1-butanol](https://doi.org/10.1021/je500731x) and
[1-propanol/1-butanol](https://doi.org/10.1016/j.jct.2010.02.001).

| Tree | Attempts / column solves / time | Stages T-1/T-2/T-3 | Total reboiler duty, MW | Largest purity gap | Recovery minus plan, A/B/C/D | Result | Ranking (D978) |
| --- | --- | --- | ---: | ---: | --- | --- | --- |
| A/BCD, B/CD, C/D | 2 / 90 / 74 s | 32/27/22 | 11.12 | 3e-10 | 0/0/+1.8e-05/-1.8e-05 | targets met | reference |
| AB/CD, A/B, C/D | 2 / 88 / 76 s | 27/31/22 | 11.30 | 3e-09 | 0/0/-3.2e-05/+3.2e-05 | targets met | cannot be distinguished |
| A/BCD, BC/D, B/C | 2 / 83 / 69 s | 32/22/25 | 12.03 | 2e-09 | 0/-1.2e-05/+1.2e-05/0 | targets met | cannot be distinguished |
| ABC/D, A/BC, B/C | 2 / 81 / 72 s | 24/34/25 | 12.60 | 7e-10 | 0/-5.7e-06/+5.7e-06/0 | targets met | cannot be distinguished |
| ABC/D, AB/C, A/B | 2 / 80 / 73 s | 24/25/31 | 13.18 | 2e-12 | -8.4e-05/+8.2e-05/0/0 | targets met | cannot be distinguished |

The duties span 11.12 to 13.18 MW.

## Equimolar hydrocarbons — not validated

A = n-butane, B = isopentane, C = n-pentane, D = n-hexane. Use the existing
`test_sequences.case(4)` fixture, with a saturated-liquid feed of
100 mol/s at 500000 Pa and 98% minimum purity and 97% minimum recovery
for each product. The PR package's bundled interaction parameters use
ChemSep for n-butane/n-pentane and n-butane/n-hexane. The other four
are E-PPR78 estimates at 298.15 K (Qian, Jaubert and Privat,
*Fluid Phase Equilibria* 354, 2013, p. 212).
[Engine parameter references](../../engine/opd_engine/adapters/cubic_kij.py).

| Tree | Attempts / column solves / time | Stages T-1/T-2/T-3 | Total reboiler duty, MW | Largest purity gap | Recovery minus plan, A/B/C/D | Result | Ranking (D978) |
| --- | --- | --- | ---: | ---: | --- | --- | --- |
| AB/CD, A/B, C/D | 2 / 86 / 147 s | 119/29/29 | 11.29 | 2e-08 | -3.6e-05/+3.6e-05/+1.7e-05/-1.7e-05 | targets met | reference |
| A/BCD, B/CD, C/D | 2 / 92 / 143 s | 31/114/29 | 11.39 | 3e-06 | 0/0/-2.0e-03/+2.0e-03 | targets met | cannot be distinguished |
| A/BCD, BC/D, B/C | 2 / 85 / 112 s | 31/29/106 | 12.12 | 3e-15 | 0/+6.8e-04/-6.8e-04/0 | targets met | cannot be distinguished |
| ABC/D, AB/C, A/B | 2 / 94 / 155 s | 28/119/29 | 12.29 | 6e-07 | +1.3e-03/-1.3e-03/0/0 | targets met | cannot be distinguished |
| ABC/D, A/BC, B/C | 2 / 95 / 119 s | 28/28/106 | 12.43 | 2e-15 | 0/+1.4e-03/-1.4e-03/0 | targets met | cannot be distinguished |

The duties span 11.29 to 12.43 MW.

The separate [D978 shortcut comparison](GHADRDAN.md) is complete.

## D1074 baseline profile

On the current Windows desktop, isolated alcohol SEQ-1 took 50.06 s
and 90 fixed-reflux solves in two attempts. The first attempt took
25.28 s and did not match all product targets. The corrected result
qualified before 55 s in isolation. Of 1369 inclusive stack samples,
1364 were in column solves (99.6%), including 1221 in raw flashes (89%),
695 in phase stability testing (51%) and 459 in the bubble/dew iteration
(34%). The percentages are nested where one operation calls another.

With exact target reuse, isolated SEQ-1 took 27.12 s and 47 fixed-reflux
solves. The two attempts used 36 and 11 solves (45 each before).
Both results gave a reboiler total of 11,119,738.35 W with identical
products, reasons, traces and stage profiles. The first attempt returned
at 20.67 s and one of one isolated trees qualified within 55 s both
before and after.

| Alcohols, all five trees | Wall time, s | Fixed-reflux solves | First attempts returned by 55 s | Qualified |
| --- | ---: | ---: | ---: | ---: |
| Before target reuse | 65.37 | 86 | 1 | 0 of 5 |
| With target reuse | 65.95 | 123 | 3 | 0 of 5 |

The same budget bought four attempts with reuse and two before. Four
trees returned with reuse, with the last returning after the deadline.
Both overlapping completed rows (SEQ-1 and SEQ-2) matched exactly.
None qualified and no rate correction started. The fifth tree had zero
attempts and the budget reason. Other test processes were active during
the cold bounded run, so the wall times include shared desktop load.

The bounded hydrocarbon fixture took 103.90 s and 46 fixed-reflux solves
before reuse, and 68.88 s and 37 with reuse. Only SEQ-1 started in each
run. Both returned after the deadline and qualified 0 of 5. The two
complete bounded comparisons matched exactly after omitting timing.

The remaining full-feed four-component identity replay is a long run.
From the worktree root, run each fixture tree with the D979 settings
before and after enabling target reuse. Use the same 240 s offline
allowance per tree. A zero exit from each comparison establishes the
same qualification, duties, reasons and complete profiles for that
tree, and therefore the same D978 ranking across the feed.

```powershell
$env:PYTHONPATH = "$PWD\engine"
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
New-Item -ItemType Directory -Force build/sequence-speed | Out-Null
foreach ($feed in 'alcohols', 'hydrocarbons') {
    foreach ($tree in 'SEQ-1', 'SEQ-2', 'SEQ-3', 'SEQ-4', 'SEQ-5') {
        $base = "build/sequence-speed/four-$feed-$tree"
        & ..\..\.venv\Scripts\python.exe validation/t1510/profile_sequence.py four "$base-before.json" --feed $feed --tree $tree --cold-targets
        if ($LASTEXITCODE) { throw "Cold replay failed for $feed $tree" }
        & ..\..\.venv\Scripts\python.exe validation/t1510/profile_sequence.py four "$base-after.json" --feed $feed --tree $tree --against "$base-before.json"
        if ($LASTEXITCODE) { throw "Identity check failed for $feed $tree" }
    }
}
```

Browser execution is expected to be slower than these native Python runs.
Phone and peak memory remain open. The rigorous results remain not validated.

## The 55 s budget after D1077

Measured on 31 December 2026 with `validation/t1510/profile_sequence.py
four-bounded`, one numerical thread, shared Windows desktop.

| Bounded feed | Wall time, s | Fixed-reflux solves | First attempts returned by 55 s | Qualified by 55 s |
| --- | ---: | ---: | ---: | ---: |
| Four alcohols | 51.57 | 199 | 5 of 5 | 5 of 5 |
| Four hydrocarbons | 57.82 | 158 | 4 of 5 | 0 of 5 |

Before D1077 neither feed qualified a tree. Each tree needs a second attempt
for the rate correction, and the hydrocarbon run has no time left for it.
