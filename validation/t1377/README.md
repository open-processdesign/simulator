# T1377 exploratory calculation

See the [formal D851 comparison](FORMAL.md) for the subsequent fixed-column replay.

Run against open-processdesign/simulator at 210af3a, thermo 0.6.1. No engine modifications. The local DECISIONS.md notes were written before calculation and committed later. The 2% duty threshold was an investigation trigger only. No formal acceptance tolerance was set before the runs. No pass is claimed. These are simulation comparisons only.

## Patil and Jadhav, 2016

[Paper](https://www.tsijournals.com/articles/simulation-analysis-of-fully-thermally-coupled-distillation-column.pdf), System 1. Table 1 (p. 1626) specifies benzene/toluene/p-xylene 0.33/0.33/0.34 at 100 kmol/h, saturated liquid, 10 atm, Peng–Robinson, total condenser. Purity targets are 99.5/91/92 mol %. All published column data and duties below are from Table 3 (p. 1629). Error is 100 × (OPD/reference − 1).

| Column | Stages | Feed | Reflux | D kmol/h | Published reboiler kW | OPD kW | Error % |
|---|---:|---:|---:|---:|---:|---:|---:|
| Direct B1 |31|15|5.1|32.38|1381.36|1376.35|−0.363|
| Direct B2 |40|20|3.929|32.99|1183.18|1187.44|+0.360|
| Direct total |||||2564.54|2563.79|−0.029|
| Indirect B1 |31|11|2.194|65.99|1574.63|1570.70|−0.250|
| Indirect B2 |40|22|3.99|32.99|1134.27|1127.41|−0.605|
| Indirect total |||||2708.90|2698.11|−0.398|

Both end stages included. Constant pressure, kettle reboiler, saturated liquid transfer with computed composition. Direct B1 bottoms feed B2. Indirect B1 overhead feeds B2. Table 3 gives indirect bottoms of 33.99 and 32.99 kmol/h. Closing balances at fixed distillate instead gives 34.01 and 33.00. Direct bottoms match 67.62 and 34.63. OPD uses estimated PR interactions for both pairs involving p-xylene (parameters.txt). The paper's exact parameters and stage convention are unverified.

Computed purities in feed component order are 99.077/93.410/94.556 and 99.474/93.305/94.014 mol %. Benzene recoveries computed as distillate rate times benzene fraction divided by 33 kmol/h are 97.215% and 99.444%. Both miss the benzene target. Duty agreement alone cannot establish a fair ranking.

The fixed inputs were feed rate, state, composition, pressure, model family, condenser type, stages, feed locations, reflux ratios and distillate rates. The engine solved temperatures, compositions, bottom rates and heat duties. Published duties and purity targets were comparison data only. Recovery is product molar flow times its component fraction divided by that component’s original feed rate. The table gives computed percentages.

| Product | Direct purity | Direct recovery | Indirect purity | Indirect recovery |
|---|---:|---:|---:|---:|
| Benzene |99.077|97.215|99.474|99.444|
| Toluene |93.410|93.381|93.305|93.305|
| p-Xylene |94.556|96.308|94.014|94.041|

## Emtir et al., 2003

[Paper](http://silverstripe.fkit.hr/cabeq/assets/Uploads/Cabeq-2003-01-5.pdf), p. 32 Table 1 and assumptions, p. 35 Table 3. Normalize equal ethanol/propanol/butanol feed fractions to thirds. Use 100 kmol/h, saturated liquids, 101.33 kPa, zero pressure drop. Take direct actual trays 91/98 and reflux 2.25/1.67, indirect 93/88 and 0.90/1.87. Fix direct overheads to 33.503 and 32.99 kmol/h, indirect to 100 − 33.503 and 33.503, using Table 1 product totals and closing the rounded balance by difference. Do not use the inconsistent butanol component flow.

Tray efficiencies and feed positions are exploratory assumptions, not literature inputs. UNIQUAC uses an estimated propanol/butanol interaction. NRTL is a sensitivity alternative. See [products.csv](products.csv) for computed product mole fractions and duties. No cost comparison.

All 72 runs converged. UNIQUAC direct totals span 2253.77–2255.70 kW versus 2533.44–2534.08 indirect. NRTL gives 2261.10–2262.05 versus 2540.34–2540.86 kW. Direct requires less heat throughout this grid, but no run meets all three 99 mol % targets. The ranking at specification remains unverified.

**Ranking unverified.** For both sequences products.csv records purity and recovery as fractions for every scenario. The engine computed product compositions and duties at fixed reflux, pressure and derived flow splits. The original paper supplies no feed locations or efficiency values for these runs.

## Reproduction

From validation/t1377 run `python summarize.py` to regenerate products.csv from the two saved logs without running either simulation. The logs contain one line per column with (reboiler kW, condenser kW) and product flows in kmol/h with mole fractions. Components a/b/c follow feed order for each paper.

For independent reproduction in a clean copy with engine dev and reference dependencies installed, set `export PYTHONPATH=../../engine:../../engine/tests`. Use `python run1377.py > patil.log` for System 1 and `python params.py` for parameter sources. The separate `emtir.py` driver writes the sensitivity runs to stdout. Only the saved Emtir output was used to prepare this report.
