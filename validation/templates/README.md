# Template comparison records

From the repository root with the reference engine installed, run

    python validation/templates/replay.py petrochemical

Use the category stored in each template file. Only linked cases run. The reader passes the saved OPD example and its existing case file to the same benchmark function as the Validation Center. The CSV records each input limit from the case, the reference, computed result and signed deviation. An absolute limit uses the displayed unit. Otherwise the limit is fractional. A gap remains a miss. A missing comparison never counts as a pass.

## Template regression check (T1533)

Run `python validation/templates/replay.py --check` from the repository root.
The engine workflow runs `--report` on each pull request and main push. It
uses the existing Validation Center benchmark solves and adds the uncovered
saved points and distinct sidecar endpoints. The benchmark still compares each
linked reference at its own stated inputs and tolerance. Outside the saved
point, the current endpoints have convergence checks only. The report prints
its runtime and keeps recorded misses out of the pass count. A missing result,
new miss, or larger deviation blocks the check. See [D973](../../DECISIONS.md#D973).

| Points on 28 December 2026 | Solved | Failed | Templates without a range |
|---|---:|---:|---:|
| Saved points | 37 | 0 | 35 |
| Distinct endpoint probes beyond the saved points | 0 | 8 | |

Seventeen templates link 18 cases. The cases give 126 measurements within
their limits and 24 recorded gaps across seven templates. Those gaps cover DME
heat of reaction and estimated VLE parameters (6), CHEMCAD HDA heat of reaction
(1), PSRK dense-gas water (5), reconstructed NETL knock-out feed and VLE (1),
rounded Patil outlet rates (2), PRSV biomass compressor enthalpy rise (7), and
undocumented second-stage membrane pressures (2). The report lists the
individual measurement, deviation, limit and cause for each gap. Twenty
templates have no linked reference.

On the maintainer's Windows clone with native numerical threads limited to
one, the standalone template replay passed in 27.56 s while the full
Validation Center report was running. The full report passed and measured
18.67 s (0.31 min) for its incremental template check. The added work runs in
the existing report job alongside
the four engine shards. The target is at most one extra minute. The Actions
runner prints its own measurement.

### D961 open boundaries

The supported upper capacity and reflux-factor limits already coincide with
the saved points. HDA capacity scales both fresh feeds and all saved tear
estimates together. Both columns reject all four distinct open-boundary
inputs below. CI records each rejection as a failed solve and accepts only the
same error at the same documented open boundary.

| Input applied to both templates | Benzene–toluene column | HDA template | Cause |
|---|---|---|---|
| S1 = 0 mol/s, all saved flow rates set to 0 | `column_empty_feed`, T-1 | `column_empty_feed`, T-101 | No column feed |
| Heavy-key recovery = 0 | `out_of_range`, T-1 | `out_of_range`, T-101 | Recovery must be strictly positive |
| Heavy-key recovery = 1 | `out_of_range`, T-1 | `out_of_range`, T-101 | Recovery must be strictly below one |
| Reflux factor = 1 | `out_of_range`, T-1 | `out_of_range`, T-101 | FUG requires reflux above minimum |

The [boundary record](open-boundaries.json) contains the exact engine messages.
Extend the sidecar format to express open and closed bounds explicitly for
consumers. Add independently sourced finite operating limits and endpoint
reference values as they become available. Existing template source and
whole-process replay tasks retain their partial status.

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
See the [replay rows](hydrogen.csv) and the [D969 audit and results](../T1528.md).

## D1070 template coverage

The full replay on Windows solved 40 saved points in 23.58 s. It recorded
126 passes and 29 gaps, with zero failed reference measurements. The eight
open endpoints refused their documented inputs. Thirty-eight templates have
no tested range and 19 have no linked reference.

- [Petrochemical](petrochemical.csv) adds the fixed-geometry Fogler Aspen
  check. The teaching ethane point has different inputs. The HDA and
  cumene loop scope remains in [T1525](../T1525.md).
- [Separation](separation.csv) records Gil's base-case purity. Its
  ethanol-basis duty runs in the [separation template test](../../engine/tests/test_separation_templates.py).
  The preheated Table 5 results require a different point. [T1526](../T1526.md)
- [Energy](energy.csv) adds two Rankine equipment checks and the five
  Brayton equipment checks. The Rankine test also checks net work and
  efficiency, and the Brayton cycle-level gaps are in [T1527](../T1527.md).
- [Hydrogen](hydrogen.csv) adds the Deka published equilibrium gap.
  NETL's stage and PSA input requirements are in [T1528](../T1528.md).

## D1071 supplementary refrigeration benchmark

The [cold-room case](../r134a-cold-room.case.json) is a standalone Validation
Center comparison. Its 11 checks pass and the refrigeration test also checks
internal closure. The two shipped template replays remain in
[refrigeration.csv](refrigeration.csv). The source audit and results are
in [T1531](../T1531.md#d1071-cold-room-comparison).
