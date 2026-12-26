# How long a flowsheet takes to solve

Measured with `engine/scripts/measure_solve.py` (native Python) and `web/scripts/measure-solve.mjs` (Pyodide, the Python of the
browser; T1312). What the app does before the first calculation is in `docs/LOAD_TIME.md`.

```bash
python engine/scripts/measure_solve.py --save before.json          # times and answers of every example
python engine/scripts/measure_solve.py --compare before.json       # after a change: times side by side, exit 1 if a number moved
python engine/scripts/measure_solve.py --profile 20 hda-chemcad    # where the time goes
cd web && node scripts/measure-solve.mjs --compare ../before.json  # the same in Pyodide
```

## Optimization round, 26 December 2026 (T1313, T1314)

Seconds, median of 3 runs, on a cloud machine with 4 threads (x86-64). Pyodide 314.0.8 ran in Node 22, not in a browser window.
Before: commit 65f3a4d. After: this change. Both versions of a flowsheet ran at the same time, because the machine is shared and its
speed changes by up to a factor of two in minutes; so compare the two columns of a pair, not rows.

| Flowsheet | Units | Method | Pyodide before | after | Native before | after |
|---|---:|---|---:|---:|---:|---:|
| large-5-loops-with-flashes | 58 | PR | 59.66 | 28.33 | 26.32 | 11.58 |
| large-20-sections-one-loop | 198 | PR | 20.09 | 12.48 | 12.52 | 8.10 |
| butanol-water-decanter | 9 | NRTL | 15.78 | 5.33 | 6.94 | 2.92 |
| baking-soda-carbonation | 10 | PITZER | 9.50 | 5.59 | 4.25 | 2.00 |
| hda-chemcad-validation | 24 | SRK | 7.23 | 3.66 | 4.11 | 2.00 |
| hda-benzene-plant-template | 19 | PR | 5.83 | 2.81 | 4.37 | 2.60 |
| ethanol-extractive-distillation | 5 | UNIFAC_DORTMUND | 5.38 | 2.78 | 2.71 | 2.09 |
| two-stage-co2-membranes | 11 | PR | 2.30 | 1.38 | 1.49 | 1.01 |
| acetone-absorber-stripper | 10 | NRTL | 1.50 | 1.50 | 0.89 | 0.84 |
| hda-recycle-loop | 11 | PR | 1.38 | 0.74 | 0.75 | 0.37 |
| glauber-salt-neutralisation | 8 | PITZER | 1.14 | 0.78 | 0.61 | 0.41 |
| salt-works-recycle | 9 | PITZER | 0.77 | 0.54 | 0.45 | 0.32 |
| benzene-toluene-rigorous-column | 6 | PR | 0.76 | 0.59 | 0.66 | 0.51 |
| water-gas-shift-equilibrium | 6 | PR | 0.42 | 0.35 | 0.19 | 0.15 |
| dme-unit-200-validation | 11 | NRTL | 0.24 | 0.17 | 0.11 | 0.09 |
| toluene-cooler-shell-and-tube | 5 | IDEAL | 0.20 | 0.23 | 0.17 | 0.12 |
| cumene-unit-800-validation | 8 | SRK | 0.11 | 0.09 | 0.06 | 0.04 |
| mtbe-liquid-equilibrium | 3 | NRTL | 0.11 | 0.07 | 0.04 | 0.03 |
| steam-vaporizer-zones | 5 | IDEAL | 0.10 | 0.10 | 0.10 | 0.06 |
| benzene-toluene-column | 6 | PR | 0.08 | 0.09 | 0.06 | 0.05 |
| methanol-water-column-nrtl | 4 | NRTL | 0.05 | 0.04 | 0.04 | 0.03 |
| ethane-cracking-pfr | 3 | PR | 0.04 | 0.04 | 0.03 | 0.06 |
| flash-drum | 4 | PR | 0.02 | 0.03 | 0.01 | 0.01 |

Below about 0.3 s the differences are noise. The two `large` rows are drawn by `engine/scripts/large_flowsheets.py`: 5 hydrodealkylation loops, and 20 sections in one loop.

**The answers are the same to the last bit**: every number of the results and every message of the flowsheets above, natively and in Pyodide.

## The five slowest places before the change

Shares are of a profile in native Python; the seconds are those of the table.

1. **Search for a further phase with a cubic equation of state: 78 % of `hda-chemcad-validation`.** Every temperature that a P–H flash tries is tested from up to 14 starting compositions, about 2000 tests and 60 000 fugacity calculations in all. For each, `thermo` built a complete phase with derivatives, enthalpy and heat capacity. *Now only ln φ is calculated.*
2. **Streams with two liquids: nearly all of `butanol-water-decanter`.** 136 flashes, each a search for the temperature with a full search for phases at every step; most of it was the overhead of array operations on two or three numbers. *Now plain numbers where the operation is exact on them, and the function is not calculated twice at one point.*
3. **Salt solutions: nearly all of `baking-soda-carbonation`.** 430 equilibria, each with about 18 corrections of the activity coefficients and 60 Newton steps. *Same remedy; the number of steps is unchanged, so this is the slowest kind of flowsheet that is left.*
4. **The same search with UNIFAC: 76 % of `ethanol-extractive-distillation`.** *What depends on temperature only is kept.*
5. **Splits that nobody looks at: a quarter of what was left of the first place.** The share of a trial phase was solved for although only its side mattered. *Now the sign of the Rachford–Rice function decides where it is clear.*

## What would help next

These change the last digits of the answers, so they were left out:

- start the salt equilibria and the two-liquid search from the previous solution instead of from nothing;
- solve composition and activity coefficients of salt solutions in one Newton iteration;
- fewer passes of recycle loops (`large-5-loops-with-flashes` needs 28).
