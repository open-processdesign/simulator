# T1515 several feeds and mixed products

**Engineering replay passed. Independent validation remains partial. Results
are not validated.** [D984](../../DECISIONS.md#d984---several-feeds-and-mixed-products-t1515)
fixes the inputs and limits before the runs.

From the repository root on Windows:

```powershell
$env:PYTHONPATH = 'engine'
.venv\Scripts\python.exe validation/t1515/replay.py
```

Pass `feeds` or `group` to replay one case. Both use Peng–Robinson at
101325 Pa, the D982 engineering component set and 100 mol/s total.

## Candidate decisions and products

The two-feed case uses two saturated-liquid inlets of 50 mol/s with
pentane / hexane / heptane mole fractions of (1/2, 1/3, 1/6) and
(1/6, 1/3, 1/2). The adiabatic mixer gives 331.996774 K and a vapour
fraction of 0.0138911 at 101325 Pa. Its enthalpy residual is 6.98e-9 W.
Both candidates are admissible because the two adjacent cut boundaries
can be taken in either order. The shortcut cost exclusion calibration is
outside D984, so both proceed to the finite-stage solve and meet the
whole-sequence product and balance checks.

| Case | Candidate | Product | Total molar purity | Molar recovery |
| --- | --- | --- | ---: | ---: |
| Two feeds | SEQ-1 A/BC, B/C | Pentane | 0.990010000 | 0.990010000 |
| | | Hexane | 0.980020187 | 0.980020187 |
| | | Heptane | 0.990010000 | 0.990010000 |
| Two feeds | SEQ-2 AB/C, A/B | Pentane | 0.990010000 | 0.990010000 |
| | | Hexane | 0.980020007 | 0.980020007 |
| | | Heptane | 0.990010000 | 0.990010000 |
| Blend | SEQ-1 A/BC | Pentane | 0.980020000 | 0.980020000 |
| | | Hexane + heptane | 0.990010000 | 0.990010000 |

The blend case uses one equimolar saturated-liquid feed. A/BC is the only
admissible candidate because any second cut would split the hexane and
heptane product. It meets the 0.98 purity and recovery minima and the
planned purity checks. Its hexane and heptane fractions are 0.490011524
and 0.499998476 of the full product stream, both in [0.45, 0.55].

## Whole-sequence closure

These are signed outlet-minus-inlet errors, with net column heat subtracted
in the energy column. The replay reconstructs them from external feed and
product streams and both column duties. The evaluator also checks each
unit, including the mixer.

| Case | Candidate | Total mol/s | Pentane mol/s | Hexane mol/s | Heptane mol/s | kg/s | W |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Two feeds | SEQ-1 | 0 | -7.11e-15 | -7.11e-15 | +1.42e-14 | +1.78e-15 | +6.98e-9 |
| Two feeds | SEQ-2 | 0 | 0 | 0 | +1.42e-14 | +1.78e-15 | +6.75e-9 |
| Blend | SEQ-1 | 0 | -7.11e-15 | +7.11e-15 | +1.42e-14 | +1.78e-15 | 0 |

At 33.333 mol/s per component the D984 overall component tolerance is
0.00333 mol/s. The unit and overall relative limits are 1e-4 for mass and
1e-3 for energy. The calculated purities are within 5e-6 of the common
plan and both prescribed minima hold for every product.

The compatibility test uses a generation snapshot from the parent commit.
Fresh-process comparisons against that commit matched the legacy request's
generated and screened comparisons, finite-stage design and the complete
SEQ-1 rigorous result exactly. A repeat in one shared process produced a
4.99 W difference in the second reboiler (2.76 MW) despite identical
plans. The fresh-process comparisons avoid mixing solver history.

The local Ghadrdan Table 1 and Lin workbook replays cover other feed and
product specifications. A filename and text search in `validation/` and
`docs/` found no matched independent example for either D984 case.
The current shell has no network access for an external reference search.
No published feed, product or duty value is assumed here.

The Sequences interface cannot enter several feeds, define mixed product
groups or ranges, or display the corresponding group evidence. The engine
option uses fixed pressures and inlet mixing. Rigorous grouped designs
are limited to two products with a singleton on one side. Additional
grouped trees remain at shortcut screening.
