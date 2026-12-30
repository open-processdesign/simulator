# T1539 benzene design study

D992 sets the rules and limits. The replay brief targets 7.85 mol/s
benzene at a minimum whole-outlet mole fraction of 0.994 and 8,000 h/year.
The accepted capacity band is 7.81075–7.88925 mol/s. Both orders hold the
CHEMCAD fresh grade ratio and use the same utility catalogue, CEPCI 397,
annual capital charge of 0.20/year and heat-transfer coefficient of
500 W/(m² K). The WVU catalogue has an unstated year. No dated feed prices
were supplied for the price-record tool. The results are **partial and not
validated**. [D992](../../DECISIONS.md#d992---bounded-benzene-design-study-t1539)

## Designs with sized columns

From the run with 590 seconds and 60 solves. It finished after 407 seconds
and 19 solves. The default run (100 seconds) gives the same direct design
and stops before the columns of the indirect order.

| Quantity | Benzene first (direct) | Biphenyl first (indirect) |
| --- | ---: | ---: |
| Benzene component flow, mol/s | 7.851595 | 7.851709 |
| Benzene mole fraction | 0.995229 | 0.997453 |
| Purge fraction | 0.15 | 0.15 |
| First column: stages / feed / reflux | 24 / 14 / 1.25 | 35 / 29 / 1.25 |
| First column: diameter, tray height, trays | 0.753 m, 19.2 m, 32 | 0.856 m, 28.8 m, 48 |
| First column: condenser / reboiler, kW | 526.9 / 644.6 | 733.7 / 848.1 |
| Second column: stages / feed / reflux | 13 / 10 / 1.25 | 24 / 14 / 1.5 |
| Second column: diameter, tray height, trays | 0.411 m, 9.6 m, 16 | 0.722 m, 19.2 m, 32 |
| Second column: condenser / reboiler, kW | 193.2 / 195.5 | 583.8 / 589.1 |
| Recovered heat, MW | 3.43597 | 3.43164 |
| Minimum internal approach, K | 19.64 | 19.65 |
| Exchanger area at assumed U, m² | 152.1 | 151.9 |
| Heater / cooler left, kW | 367.9 / 607.9 | 367.6 / 607.3 |
| Annual utilities, USD/year | 520,344 | 698,381 |
| Priced bare-module capital, USD | 1,698,379 | 1,877,075 |
| Partial annual cost, USD/year | 860,020 | 1,073,796 |
| Partial annual cost before heat recovery, USD/year | 2,082,355 | 2,294,719 |

The largest overall relative mass and energy errors are 5.95e-8 and
1.43e-7. The partial costs differ by USD 213,776/year with a combined
screening uncertainty of USD 137,574/year. Reactor, phase separator and
stabilizer have no capital cost, and the ideal stabilizer has no duty, so
D772 leaves both whole-plant verdicts undecided. The hydraulics report a
`tray_hole_pitch` warning for the second direct column.

The table holds both designs at the starting purge of 0.15, before the purge search.

## Purge search with rigorous columns

Run of 30 December 2026 with `--seconds 590 --solves 90`, finished after
424 seconds and 49 solves on a Linux machine. Partial annual cost after heat recovery:

| Purge fraction | Benzene first (direct), USD/year | Biphenyl first (indirect), USD/year |
| ---: | ---: | ---: |
| 0.15 (start) | 860,020 | 1,073,796 |
| 0.16 | 852,348 | 1,065,539 |
| 0.17 (upper limit) | 845,808 | 1,058,463 |

All four trials met capacity, purity, balances and the 10 K approach. The cost
still falls at the limit of 0.17 that D992 sets, so this is the best point of the
range and not an optimum. It says little about the plant: no feed price is part of
the objective, and a larger purge loses more hydrogen. The gain (USD 14,212 and
15,333/year) is far below the screening uncertainty of about 10 % of the cost.

Earlier the trial ended with `recycle_not_converged` on `Reactor-out`. With the heat
exchanger in place both the reactor outlet and the gas return are torn. Only the gas
return got a new estimate after the purge changed, so the two swapped their errors in
every pass, which shrank by about 15 % per two passes: 12 passes were far too few, and a
pass takes seconds because of the columns. D1006 describes the search that replaced it.

## Column settings and solver observations

The first version used the shortcut (FUG) reflux directly and both
rigorous trials failed at the first column. The maintainer then solved the
columns of the direct order alone, with the feed states of the shortcut run.

| Column | Stages / feed | Reflux | Result |
| --- | --- | --- | --- |
| First cut | 29 / 17 | 1.385 (FUG), 1.5, 2.0, 2.5 | 300-iteration limit |
| First cut | 29 / 17 | 1.0 / 1.1 / 1.25 | Converged, benzene 0.99031 / 0.99474 / 0.99785 |
| First cut | 24 / 14 | 1.25 | Converged, benzene 0.99503 |
| Second cut | 18 / 14 | 0.0189 (FUG) | Negative flow |
| Second cut | 18 / 14 | 1.0 / 1.5 / 2.5 | Converged, toluene 0.98506 |

A FUG reflux near zero is not a usable setting. The failures at a higher
reflux describe the column solver on this feed, not an impossible design,
and need a task of their own. D992 now solves each cut alone with a fixed
ladder first. The indirect order needed five of these solves, because its
benzene column missed the purity at reflux 1.25, 1.1 and 1.0.

## Published comparison

All figures are for the direct design with sized columns.
Douglas Fig. 12.2-5 has the direct order and the two material returns,
as established by the T1535 topology check. Table 12.2-1 uses sharp
splits. All rows below use its 273.4 fresh-toluene basis. OPD sums each
component across all external outlets. The absolute comparison limit
is 0.15 printed flow units. [Douglas source and T1535 check](../t1535/README.md)

| Outlet component | Douglas | Direct OPD | Difference |
| --- | ---: | ---: | ---: |
| Hydrogen | 198.7 | 242.825 | +44.125 |
| Methane | 298.0 | 298.202 | +0.202 |
| Benzene | 265.0 | 265.356 | +0.356 |
| Toluene | 0.0 | 2.124 | +2.124 |
| Biphenyl | 4.2 | 2.960 | −1.240 |
| Total | 765.9 | 811.467 | +45.567 |

All six rows miss the limit. Both use 75% per-pass toluene conversion.
Here the second reaction converts 2% of available benzene, compared with
Douglas's 96.94% benzene selectivity. The 15% purge exceeds the Douglas
298/(298 + 2025) split of 12.83%. Fresh gas composition and fresh
gas-to-toluene ratio also differ. The design sends 0.1183 mol/s benzene
and 0.0133 mol/s toluene to the gas purge, while Douglas assumes full
aromatic retention. Turton chapter 1 has two recycles and a single
adiabatic reaction. Its different feed and reactor basis make it a
topology reference here. [Turton record](../../docs/VALIDATION.md#hda-plant-template---sanity-against-turton-et-al-ch-1)

The supplied CHEMCAD case offers an SRK stream table with the same feed
grades. OPD is scaled to its 29.7 kmol/h fresh-toluene rate for these total
stream comparisons. The limit is 0.5% for flow and 0.0005 absolute
for purity. [Supplied table](../../engine/tests/data/hda_chemcad_case.json)

| CHEMCAD stream | CHEMCAD, kmol/h | Direct OPD, kmol/h | Difference |
| --- | ---: | ---: | ---: |
| 6 reactor feed | 421.6968 | 421.8571 | +0.038% |
| 11 high-pressure flash liquid | 40.4460 | 40.5346 | +0.219% |
| 14 purge | 57.1873 | 57.1984 | +0.019% |
| 15 gas recycle | 324.0617 | 324.1241 | +0.019% |
| 20 benzene product | 28.4927 | 28.5342 | +0.146% |
| 22 biphenyl outlet | 0.3201 | 0.3684 | +15.084% |
| 24 liquid recycle | 9.4801 | 9.5817 | +1.072% |

Five of seven flows are within the limit. Product purity is 0.99523
against 0.9942, a miss of +0.00103. The ideal stabilizer strips all light
gas and keeps all aromatics at its cut. CHEMCAD uses a let-down flash and
a benzene overhead drum that can carry away gas and aromatics. The biphenyl
outlet of OPD is 12.7 mol% toluene, which adds to the flow of stream 22,
because the second column withdraws a fixed toluene rate.
Published column specifications, dimensions and duties, heat recovery data
and a common capital basis for a matched comparison remain open.

## Budget and replay

| Run | Material | FUG | Columns alone | Columns in loop | Purge | Heat recovery | Total solves | Seconds | Outcome |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Default, 100 s | 4 | 2 | 2 | 1 | 1 | 1 | 11 | 106 | Time budget. Direct design sized, indirect stays a shortcut design |
| Long, 590 s | 4 | 2 | 7 | 2 | 2 | 2 | 19 | 407 | Finished. Both designs sized |
| Long, 590 s and 90 solves, D1006 | 4 | 2 | 7 | 2 | 32 | 2 | 49 | 424 | Finished. Both designs sized and searched |
| One solve | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 0.4 | Stopped before the capacity correction |
| Stop callback | 2 | 0 | 0 | 0 | 0 | 0 | 2 | 0.4 | Direct sharp-cut project kept at 7.8500 mol/s |

In the first long run the two loops with rigorous columns took 164 s and the two
failed purge trials 202 s of the 407 s. An active recycle pass can finish
after the time limit. The replay checks that the returned projects and
trial documents load as OPD. `--output` writes each candidate as a project
along with the full reports. The default replay takes about 110 seconds.

```powershell
$env:PYTHONPATH = "$PWD\engine"
$env:OMP_NUM_THREADS = '1'
..\..\.venv\Scripts\python.exe validation/t1539/replay.py --output .t1539-replay
..\..\.venv\Scripts\python.exe validation/t1539/replay.py --seconds 590 --solves 60
..\..\.venv\Scripts\python.exe -m pytest -n 2 --basetemp .pt engine/tests/test_design_study.py engine/tests/test_design_brief.py engine/tests/test_design_recycle.py engine/tests/test_heat_recovery.py
```
