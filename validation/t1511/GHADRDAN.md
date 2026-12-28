# T1511 Ghadrdan Table 1 shortcut comparison

**D978 result: miss.** Nine of 20 values pass. The raw order and winner
group differ, and three source distinctions are unresolved in the replay.
The finite-stage results remain [not validated](RIGOROUS.md).

## Source and replay basis

Ghadrdan, Halvorsen and Skogestad (2011), [Table 1 and Fig. 1, p. 1383
(PDF page 3)](https://skoge.folk.ntnu.no/publications/2011/ghadrdan_cherd/ghadran-final.pdf#page=3)
give the five simple configurations and their minimum vapor flows divided
by the original train feed. The [transcription](ghadrdan-table-1.csv)
preserves the printed totals. The direct columns add to 2.5226 at printed
precision, while the total is 2.5227.

Section 1 and Fig. 2 describe ideal-mixture Underwood diagrams with
sharp-split peaks and 95% recovery operating points. For the direct train
the text describes an A/B cut followed by a B/C cut, each at 95% recovery,
and gives about 25% of fresh feed as the first distillate. It attributes
an extra peak in the second-column diagram to leakage from the first cut.
It gives no complete component-by-product recovery matrix. Sections 2–3
mention pressure differences across the dividing wall and the effect of
relative volatility on Kaibel operation. Table 1 and the related text
give no numerical volatility or pressure basis for the simple trains.
The cited [2006 conference paper](https://skoge.folk.ntnu.no/publications/2006/halvorsen_kaibel_aiche06/paper216d.pdf)
uses 6:4:2:1 for an illustrative equimolar feed without identifying it
as the alcohol feed or tying those values to Table 1.

The D978 fallback uses the bundled NRTL fits cited in [RIGOROUS.md](RIGOROUS.md)
at 101325 Pa, with A through D denoting equimolar methanol, ethanol,
1-propanol and 1-butanol. Every column feed is saturated liquid for the
Underwood calculation (q = 1). As in the engine shortcut, each column's
constant relative volatilities come from its own 50% vapor flash at the
column pressure. The replay adapts the engine's adjacent-key Underwood
bisection locally to accept D978's prescribed distillate composition.
Each final product recovers 95% of its component. Each end component
sends its 5% loss to its one neighbour and each inner component sends
2.5% to each neighbour. Component and total material balances close to
1e-12 mol/s on the 1 mol/s fresh-feed basis. The two parallel branches
in the prefractionator row are mapped as C/D then A/B using the close
correspondence of the printed values to the same cuts in the direct
and indirect rows. The figure gives the topology without column numbers.

Reproduce from the repo root with `python validation/t1511/ghadrdan.py`.
The frozen allowance for each value is 5% of the printed value plus
0.00005. Gaps are replay minus printed, and verdicts use unrounded replay
values.

| Sequence | Cut | Printed | Replay | Gap | D978 |
| --- | --- | ---: | ---: | ---: | ---: |
| Direct | A/BCD | 1.2109 | 0.9867 | -0.2242 | miss |
| Direct | B/CD | 0.6984 | 0.8033 | +0.1049 | miss |
| Direct | C/D | 0.6133 | 0.5666 | -0.0467 | miss |
| Direct | Total | 2.5227 | 2.3566 | -0.1661 | miss |
| Indirect | ABC/D | 1.1021 | 1.0786 | -0.0235 | pass |
| Indirect | AB/C | 0.9471 | 0.9613 | +0.0142 | pass |
| Indirect | A/B | 0.8793 | 0.8749 | -0.0044 | pass |
| Indirect | Total | 2.9285 | 2.9148 | -0.0137 | pass |
| Direct-indirect | A/BCD | 1.2109 | 0.9867 | -0.2242 | miss |
| Direct-indirect | BC/D | 0.8732 | 0.8225 | -0.0507 | miss |
| Direct-indirect | B/C | 0.6361 | 0.6884 | +0.0523 | miss |
| Direct-indirect | Total | 2.7202 | 2.4976 | -0.2226 | miss |
| Indirect-direct | ABC/D | 1.1021 | 1.0786 | -0.0235 | pass |
| Indirect-direct | A/BC | 0.9372 | 1.0258 | +0.0886 | miss |
| Indirect-direct | B/C | 0.6270 | 0.6884 | +0.0614 | miss |
| Indirect-direct | Total | 2.6663 | 2.7928 | +0.1265 | pass |
| Prefractionator | AB/CD | 1.0376 | 1.0514 | +0.0138 | pass |
| Prefractionator | C/D | 0.6137 | 0.5666 | -0.0471 | miss |
| Prefractionator | A/B | 0.8795 | 0.8749 | -0.0046 | pass |
| Prefractionator | Total | 2.5308 | 2.4930 | -0.0378 | pass |

## Order

- Printed raw order, lowest first: Direct, Prefractionator,
  Indirect-direct, Direct-indirect, Indirect.
- Replay raw order, lowest first: Direct, Prefractionator,
  Direct-indirect, Indirect-direct, Indirect.
- D772 winner group: Direct and Prefractionator in both. The source also
  includes Indirect-direct, and the replay includes Direct-indirect.

The root-sum-square bands below use each train's allowance from its
printed total. A positive gap means the first train has lower boilup.

| Source-distinguishable pair, lower train first | Printed gap | Replay gap | Combined band | D978 |
| --- | ---: | ---: | ---: | --- |
| Direct, Direct-indirect | 0.1975 | 0.1410 | 0.1856 | unresolved |
| Direct, Indirect | 0.4058 | 0.5583 | 0.1933 | retained |
| Prefractionator, Direct-indirect | 0.1894 | 0.0046 | 0.1858 | unresolved |
| Prefractionator, Indirect | 0.3977 | 0.4219 | 0.1936 | retained |
| Indirect-direct, Indirect | 0.2622 | 0.1220 | 0.1981 | unresolved |
| Direct-indirect, Indirect | 0.2083 | 0.4173 | 0.1999 | retained |

## Unscored diagnostics

Changing only the flash model to the engine's IDEAL package reduces the
first A/BCD gap from -0.2242 to -0.1540 and changes the Direct train gap
from -0.1661 to -0.0681. This measures sensitivity to the volatility
basis. The source's actual volatilities remain unknown.

The fixed D978 product allocation feeds the same aggregate BC product
material to both terminal B/C cuts, giving 0.6884 in each. The source
prints 0.6361 and 0.6270, a difference of 0.0091. Its individual column
feeds, full impurity allocation and shortcut thermodynamic settings
remain open. A matched finite-stage reference is still needed.

A least-squares fit of one constant volatility set (three free ratios) to
the 15 printed column values gives adjacent ratios of 1.64, 2.15 and 2.20.
A/BCD still falls 14.6% short while A/B is 7.5% and A/BC 8.0% high. With
the D978 allocation, no single constant set therefore reproduces the table,
so the volatility basis alone does not explain the misses. The source must
differ in the impurity allocation or in volatilities chosen per column. The
fitted ratios are a diagnostic and are used nowhere else.
