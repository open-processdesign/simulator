# T1518 pressure swing

Status is **partial, not validated** under D991 and D976. The replay
runs the positive engineering case, the small-shift refusal and the
available acetone/methanol comparison.

```powershell
$env:PYTHONPATH = "$PWD\engine"
$env:OMP_NUM_THREADS = '1'
& ..\..\.venv\Scripts\python.exe validation/t1518/replay.py --published-settings
& ..\..\.venv\Scripts\python.exe -m pytest -q -n 2 --basetemp .pt engine/tests/test_pressure_swing.py engine/tests/test_screening.py
```

Use `--screen-only` for the two equilibrium screens and the endpoint
comparison. Omit `--published-settings` to skip the conditional column run.

## Rule and engineering runs

T1372 locates a homogeneous azeotrope at each requested pressure.
The operating window is 10 to 1,000 kPa absolute and below either pure
critical pressure. The two azeotropes must have the same boiling type
and differ by at least 0.05 in mole fraction. Both orders are considered
on the binary component balance. The feed goes to the order with the
smaller positive limiting recycle. A finite-stage circulation factor
sets the design recycle above that limit. Minimum-boiling systems
recycle distillate and maximum-boiling systems recycle bottoms.

The acetone/methanol engineering case uses bundled UNIQUAC pair data, an
equimolar feed at 100 kmol/h, 298.15 K and 100 kPa, and columns at 100 and
1,000 kPa. The 16- and 20-stage columns use feed stages 8 and 10, with
recycle entering stage 8 of the first column. Stage 1 is the total
condenser and the last stage is the partial reboiler. Reflux ratios of
6 and 4 and a circulation factor of 2.5 were selected for this
demonstration. Both product targets are 99.5 mol% purity and recovery.

| Result | Calculated |
| --- | ---: |
| Acetone azeotrope shift, percentage points, high minus low | -43.7764 |
| Limiting recycle, mol/s | 6.46274 |
| Solved transfer / recycle, mol/s | 30.04573 / 16.15684 |
| Acetone mole fraction in transfer / recycle | 0.720133 / 0.481945 |
| Both product rates, mol/s | 13.88889 each |
| Both product purities and recoveries, % | 99.72141 each |
| Reboiler duties, MW | 6.38815 / 2.58563 |
| Largest overall component residual, mol/s | 6.21e-8 |
| Overall relative mass / energy residual magnitude | 1.28e-9 / 1.88e-9 |

The recycle converged in 21 passes. Pressure transfer uses the existing
column inlet enthalpy convention. Hardware, power, utilities and heat
integration are outside this calculation.

The Wilson ethanol/water screen at 90.000 and 101.325 kPa gives ethanol
fractions 0.882537 and 0.879302. The 0.32354 percentage-point movement
is below 5 percentage points, so the engine declines the design with
`shift_too_small`. The NRTL acetone/chloroform test exercises
maximum-boiling screening and a high-pressure-first bottoms recycle
topology. The rigorous demonstration is for the minimum-boiling case.

## Mtogo et al. comparison

Source is Mtogo et al., ACS Omega 8 (2023), 726–736, published online
22 December 2022. Table 1 specifies UNIQUAC for acetone/methanol. Table 2
gives 1 and 10 bar, 16 and 20 stages, fresh/recycle/second feed trays
8/8/10, reflux ratios 2.15/0.29 and diameters 2.18/1.06 m. Section 2.1
gives the equimolar 100 kmol/h fresh feed at room temperature, 50 kmol/h
product rates and 99.5 mol% purities. The published topology uses
distillate circulation. The replay uses the printed pressures, stage
and tray numbers directly in OPD, with OPD's condenser and reboiler
counting convention. Table 3 belongs to the heat-integrated design.
Table 4 supplies 31.95 GJ/h (8.875 MW) for the nonintegrated reboilers.
The diameter comparison remains open.
[Article and tables](https://pmc.ncbi.nlm.nih.gov/articles/PMC9835167/)

| Endpoint check | Mtogo | OPD bundled UNIQUAC | OPD minus Mtogo | D991 |
| --- | ---: | ---: | ---: | --- |
| Acetone x at 100 kPa | 0.78300 | 0.79130 | +0.00830 | Within 0.02 |
| Acetone x at 1,000 kPa | 0.31500 | 0.35354 | +0.03854 | Outside 0.02 |
| Signed shift | -0.46800 | -0.43776 | +0.03024 | Outside 0.02 |
| Temperature at 100 kPa, K | 328.150 | 328.135 | -0.015 | Within 3 K |
| Temperature at 1,000 kPa, K | 407.950 | 407.131 | -0.819 | Within 3 K |

The conditional closed-loop solve with the published reflux ratios and
a 1.2 circulation factor gives 77.6804 mol% for both products, a miss of
21.8196 percentage points. The product rates are 50 kmol/h by design.
The reboilers sum to 2.60751 MW, 70.62% below the published duty. Purity
and duty are outside the predeclared 0.002 absolute and 5% relative
limits. The fixed reflux and circulation specs differ from the authors'
purity-controlled reflux calculation. The comparison uses the conditional
run's duties.

A matched replay still needs the exact fresh-feed temperature and state,
Aspen interaction coefficients, stage and pressure conventions, full
stream and block specification sets, and paired transfer and recycle
rates and states. The conditional run uses the bundled UNIQUAC
coefficients and an explicit engineering feed assumption. The site lacks pressure-swing request
controls and a view for the screening and recycle evidence.
