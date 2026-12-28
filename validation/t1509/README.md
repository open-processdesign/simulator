# Open sequence comparisons

Run from the root with the reference engine. Each script solves both orders. The first uses the existing System 1 case documents. The second reuses their connections and builds System 2 from Table 1 and Table 4. Its document(order) function returns the full input.

    python validation/t1377/compare.py
    python validation/t1509/replay.py

## Patil and Jadhav (2016)

[Original tables](https://www.tsijournals.com/articles/simulation-analysis-of-fully-thermally-coupled-distillation-column.pdf). See [System 1 under D851](../t1377/FORMAL.md) for the first case. D958 was committed at 4ef14ca before solving System 2.

System 2, Table 1 p. 1626. Benzene/toluene/ethylbenzene mole fractions 0.33/0.33/0.34, 100 kmol/h saturated liquid, feed and column pressure 1.75 bar, total condensers, Peng–Robinson, minimum product mole percentages 99.5/96/96. OPD conventions under D958 include both ends in the stage count, kettle reboilers, zero pressure drop, default PR pairs and saturated liquid transfer. The original stage convention, pair parameters, transfer state and recovery specifications are **okunmadı** in the tables.

Table 4, p. 1629 for stages and feed, p. 1630 for all other columns. Rates in kmol/h and heat in kW. Preserve signs and precision.

| Order | Column | Stages | Feed | Reflux | Distillate | Bottoms | Condenser | Reboiler |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Direct | B1 | 51 | 22 | 3.125 | 32.9 | 67.1 | −1114.50 | 649.00 |
| Direct | B2 | 35 | 18 | 2.593 | 32.775 | 34.325 | −1057.88 | 1067.51 |
| Indirect | B1 | 51 | 19 | 1.57 | 65.5 | 34.5 | −1489.82 | 1019.23 |
| Indirect | B2 | 35 | 27 | 1.65 | 32.7 | 32.8 | −711.98 | 726.65 |

[Full results](results.txt) list calculated value, reference, absolute limit and outcome for each comparison. Table 4 p. 1630 totals are 1716.5 and 1745.88 kW respectively. OPD gives 2221.41 and 2253.18 kW. Both totals fail. The differences concentrate in B1 reboilers (+503.44 and +506.49 kW). All condensers and B2 reboilers pass. A similar offset cancels in the difference between sequences. The tables cannot establish its cause. Indirect benzene and toluene purities reach only 95.42% and 94.45%. Recoveries differ. The same direction therefore does not validate the ranking.

## Indirect winners with missing inputs

[CET 76, 134](https://www.aidic.it/cet/19/76/134.pdf), Table 3 p. 801 for direct and Table 4 p. 802 for indirect. Each row in both tables has 10.00/10.00/80.00 mol % in the order below. Sequence reboiler loads in kW.

| Components | Direct baseline | Indirect baseline | Direct optimised | Indirect optimised |
|---|---:|---:|---:|---:|
| n-pentane/n-hexane/n-heptane | 29.21 | 26.00 | 29.00 | 24.60 |
| Benzene/toluene/ethylbenzene | 44.11 | 30.55 | 39.12 | 30.50 |
| Isopentane/n-pentane/n-hexane | 103.03 | 32.60 | 41.84 | 32.20 |

Feed flow and state, pressures, property method, stages, feed trays, reflux, product specifications, recoveries and individual duties are **okunmadı** in these tables. Even the aromatic feed differs from System 2. These rows cannot be replayed from the reported totals. G1 stays closed.
