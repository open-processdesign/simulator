# T1377 part 2 — Fixed-column comparison under D851

**All ten signed duty checks are within their limits.** Both indirect bottoms rates are outside the printed-flow limit. Both benzene purities fall short of the specified minimum. The sequence ranking remains **unverified**.

[Decision D851](../../DECISIONS.md#d851--prospective-t1377-comparison-protocol) was merged at `299dd36` before this replay on `a9662a1` with thermo 0.6.1. The [exploratory results](README.md) were known. This checks reproducibility against Aspen Plus. It provides no experimental evidence.

## Patil and Jadhav (2016), System 1

[Original paper](https://www.tsijournals.com/articles/simulation-analysis-of-fully-thermally-coupled-distillation-column.pdf), Table 1, p. 1626. Each sequence takes 100 kmol/h of saturated liquid at 10 atm. Benzene, toluene and p-xylene mole fractions are 0.33, 0.33 and 0.34. Both columns use Peng–Robinson at 10 atm and a total condenser.

Table 3, p. 1629 supplies the following fixed inputs and the reference duties and bottoms below. The stage count includes the condenser and kettle reboiler. D851 assumes no pressure drop and saturated liquid transfer. B2 receives the computed B1 bottoms in the direct case and B1 distillate in the indirect case. Both linked flowsheets use the existing equilibrium-stage solver. No search, fitting or cost comparison was performed.

| Sequence | Column | Stages | Feed stage | Reflux ratio | Distillate (kmol/h) |
|---|---|---:|---:|---:|---:|
| Direct | B1 | 31 | 15 | 5.1 | 32.38 |
| Direct | B2 | 40 | 20 | 3.929 | 32.99 |
| Indirect | B1 | 31 | 11 | 2.194 | 65.99 |
| Indirect | B2 | 40 | 22 | 3.99 | 32.99 |

Differences in specified stages, feed stages and reflux ratios are zero in every column. The largest absolute difference in the returned reflux ratio is below 10⁻¹⁵. Fixed distillate rates agree within SI round-trip precision.

The OPD pair table gives benzene/toluene −0.002 (database, NIST ThermoML, 333–391 K, including [2009](https://doi.org/10.1016/j.fluid.2009.03.012) and [2011](https://doi.org/10.1016/j.fluid.2011.10.009)), benzene/p-xylene −0.0016 and toluene/p-xylene −0.0004 (both estimated by E-PPR78). Aspen's binary parameters, stage convention and pressure profile are unknown. The differences cannot be attributed to any one of these choices.

### Heat duties

All quantities except percentages are in kW. Δ is OPD minus published. Relative error divides Δ by the absolute published value. Each sign must match and |Δ| must be at most 2% of the absolute reference plus half the last printed digit. The two totals use the printed precision of the totals themselves. Values shown are rounded after comparison.

| Sequence | Column | Duty | Published | OPD | Δ | Δ (%) | Limit |
|---|---|---|---:|---:|---:|---:|---:|
| Direct | B1 | Condenser | −1337.1176 | −1335.0670 | +2.0506 | +0.153 | 26.742402 |
| Direct | B1 | Reboiler | 1381.36 | 1376.3503 | −5.0097 | −0.363 | 27.6322 |
| Direct | B2 | Condenser | −1173.67 | −1175.4522 | −1.7822 | −0.152 | 23.4784 |
| Direct | B2 | Reboiler | 1183.18 | 1187.4411 | +4.2611 | +0.360 | 23.6686 |
| Direct | Both | Reboilers | 2564.54 | 2563.7914 | −0.7486 | −0.029 | 51.2958 |
| Indirect | B1 | Condenser | −1538.48 | −1532.9143 | +5.5657 | +0.362 | 30.7746 |
| Indirect | B1 | Reboiler | 1574.63 | 1570.6986 | −3.9314 | −0.250 | 31.4976 |
| Indirect | B2 | Condenser | −1119.00 | −1111.7439 | +7.2561 | +0.648 | 22.3850 |
| Indirect | B2 | Reboiler | 1134.27 | 1127.4066 | −6.8634 | −0.605 | 22.6904 |
| Indirect | Both | Reboilers | 2708.9 | 2698.1052 | −10.7948 | −0.398 | 54.2280 |

### Material closure and products

Each computed column closes within 1.2 × 10⁻¹³ kmol/h against a limit of 0.00001 kmol/h. The separate bottoms limit is 0.005 kmol/h. Direct B1 and B2 reproduce 67.62 and 34.63 kmol/h. With the printed distillates fixed, indirect B1 requires 100 − 65.99 = 34.01 versus 33.99 printed (+0.02). Indirect B2 requires 65.99 − 32.99 = 33.00 versus 32.99 printed (+0.01). Both discrepancies are present in the published flow arithmetic.

The required minimum mole percentages come from Table 1, p. 1626. Achieved values are OPD results. Recovery divides the component flow in its final product by that component's original feed flow. Comparisons use unrounded mole fractions.

| Product | Minimum (%) | Direct purity (%) | Direct recovery (%) | Indirect purity (%) | Indirect recovery (%) |
|---|---:|---:|---:|---:|---:|
| Benzene | 99.5 | 99.0766 | 97.2151 | 99.4741 | 99.4440 |
| Toluene | 91 | 93.4096 | 93.3813 | 93.3053 | 93.3053 |
| p-Xylene | 92 | 94.5557 | 96.3077 | 94.0136 | 94.0413 |

The direct total is lower in both tables of results, but recoveries differ. D851 excludes a ranking inference from this case.

## Emtir et al. (2003) — ranking unavailable

[Table 3, p. 35](http://silverstripe.fkit.hr/cabeq/assets/Uploads/Cabeq-2003-01-5.pdf) reports 8.01 × 10⁶ kJ/h direct and 8.99 × 10⁶ kJ/h indirect. D851 requires all three products at 0.99 or higher, comparable recoveries and a consistent direction beyond 10,000 kJ/h throughout the grid. Documented recovery specifications are missing. The earlier runs did not achieve all three purities. No grid was rerun or counted as validation. There is no eligible ranking comparison or observed reversal.

## Reproduce

Run `PYTHONPATH=engine python validation/t1377/compare.py` from the repository root with reference dependencies installed. Standard output contains the [full numerical checks](formal.csv), and standard error lists the PR parameters. The [direct](../patil-direct.case.json) and [indirect](../patil-indirect.case.json) Validation Center cases check individual duties and bottoms. The replay also checks totals, inputs, closure and products.
