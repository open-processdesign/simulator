# Template comparison records

From the repository root with the reference engine installed, run

    python validation/templates/replay.py petrochemical

Use the category stored in each template file. Only linked cases run. The reader passes the saved OPD example and its existing case file to the same benchmark function as the Validation Center. The CSV records each input limit from the case, the reference, computed result and signed deviation. An absolute limit uses the displayed unit. Otherwise the limit is fractional. A gap remains a miss. A missing comparison never counts as a pass.

## Petrochemical templates (T1525)

Limits predate the run in commit 8050574. [CSV](petrochemical.csv).

- [Cumene](../cumene-unit-800.case.json). Turton, *Cumene Production – Change in Reactor Conditions*, Appendix 1. All 13 checks on the existing CHEMCAD transcription pass. The WVU URL returned HTTP 403. Original pages **okunmadı** in this review. Stream 6 feeds the reactor section. The published extents are inputs, so this cannot establish predictive kinetics.
- [HDA](../hda-chemcad.case.json). The [supplied model data](../../engine/tests/data/hda_chemcad_case.json) yield 29 passes in 30 checks. R-6 duty is −1.37554585 against −1.39 MMBtu/h, a relative difference of 1.03987% against 1%. See the existing heat-of-reaction note in the case. This reference is a supplied project. It cannot validate the separate teaching loop or the Turton-based design goal.
- The ethane example gives Fogler kinetics. A matching published operating point with independent outlet values remains unverified. The teaching cases remain outside the reference set.

Inputs, assumptions, known gaps and source pointers stay beside the projects. No comparison validates operation away from its saved point.

The maintainer subsequently supplied the original WVU Unit 800 PDF. See the
[T1525 source audit and D972 validation plan](../T1525.md) for the source,
the discrepancies and the scope of the next comparisons.

## Nieminen methanol unit checks (T1530)

Run `python validation/templates/replay.py nieminen` for the two isolated
alternate-method cases. [CSV](nieminen.csv) · [Source audit and limits](../T1530.md).

## Refrigeration templates (T1531)

Run `python validation/templates/replay.py refrigeration` for both PRSV cases.
The replay reports 13 passes for Purdue and three passes with seven gaps for
the biomass study. Energy changes use the heat-into-fluid convention and the
compressor denominator in COP is the power delivered to the refrigerant.
See the [CSV](refrigeration.csv) and [D967 source audit and results](../T1531.md).

## Hydrogen templates (T1528)

Run `python validation/templates/replay.py hydrogen` for the six earlier shift
checks and the two NETL Case 1 screens. The NETL reformer passes nine checks.
The conditional knock-out passes nine checks with one gas water molar-flow gap.
The conversion row uses methane consumed per unit of total feed. The NETL
shift conversion and PSA design performance carry zero independent checks.
See the [25 replay rows](hydrogen.csv) and the [D969 audit and results](../T1528.md).
