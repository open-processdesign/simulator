# T1513. Utility-selected column pressure

Status is partial. These are engineering replays, not validated results.
[D982](../../DECISIONS.md#d982---utility-based-column-pressure-candidates-t1513)
fixes the feed order, search, common product tolerances and ranking rule.

## Replay

From the repository root with the reference dependencies installed:

    .\.venv\Scripts\python.exe validation/t1513/replay.py alkanes
    .\.venv\Scripts\python.exe validation/t1513/replay.py propane
    .\.venv\Scripts\python.exe validation/t1513/replay.py aromatics --mode fixed
    .\.venv\Scripts\python.exe validation/t1513/replay.py aromatics --mode utility

Omit `--mode` to compare both pressure modes in one run, or use
`--sequence SEQ-1` / `--sequence SEQ-2` for one topology. Each topology is
attempted even if the fixed-pressure screen would eliminate it. The replay
prints pressures, temperatures, duties, utility services, product purities
and recoveries, annual bills and D772 cost differences. Rigorous cost ranking
uses the annual utility bill at 8000 h/year, with the same WVU prices for
both modes. The 10% per-bill uncertainty is the D777 scenario assumption.
Apply D772 as the root-sum-square of the two absolute cost uncertainties.

## Rule and scope

Passing `"pressure_selection": {}` to `distillation_sequences` asks
`screen_sequences` to set each column's pressure. Try the bubble pressures
derived from the planned cut compositions and utility temperature limits,
atmospheric and requested pressure, and the midpoints between eligible
boundaries. Each trial must fit a cooling service and a steam level at
10 K minimum approach. Choose the lowest local shortcut utility bill
and use that outlet state for the next column. Selected pressures are
stored in the generated OPD document and carried into rigorous evaluation.
Omitting the option uses the common-pressure calculation.

Vacuum is outside scope below 101.325 kPa absolute. The upper bound is
strictly below the lowest pure-component critical pressure in the fresh
feed. The existing equilibrium screen checks the selected pressures for
azeotropes, liquid splitting and component order. An optional
`"pressure_selection": {"decomposition_temperature": value}` sets a
documented limiting temperature in K. Candidates at or above the limit are
excluded using shortcut outlet temperatures and the full rigorous stage
temperature profile. The decomposition temperature is unknown for these
three feeds. The rigorous check assigns feasible utilities at the solved
temperatures, which may differ from the shortcut assignments.

The study is a finite, greedy search using constant pressure per column,
the existing enthalpy convention at the inlet, and the engine's isothermal
column-duty convention. Pressure-transfer hardware, its work and capital,
column pressure drop and heat integration are outside the comparison.
The Sequences interface lacks the pressure-mode and decomposition-limit
inputs and a utility-only ranking display. Use the engine request or replay
for this option.

## Measured comparisons

Pressures below are in kPa absolute, in column order. SEQ-1 is direct
(A/BC, B/C) and SEQ-2 is indirect (AB/C, A/B). A negative cost gap
(SEQ-1 minus SEQ-2) favours the direct train numerically.

| Feed | Mode | SEQ-1 pressures | SEQ-2 pressures | SEQ-1 USD/year | SEQ-2 USD/year | Signed gap / D772 band, USD/year |
| --- | --- | --- | --- | ---: | ---: | --- |
| Pentane / hexane / heptane | Fixed | 101.325 / 101.325 | 101.325 / 101.325 | 1,444,907.67 | 1,955,063.83 | -510,156.16 / 243,105.59 |
| Pentane / hexane / heptane | Selected | 157.611 / 101.325 | 105.557 / 157.611 | 1,242,582.05 | 1,374,501.94 | -131,919.89 / 185,290.74 |
| Propane / pentane / hexane | Fixed | 500.000 / 500.000 | 500.000 / 500.000 | unresolved | unresolved | unavailable |
| Propane / pentane / hexane | Selected | 340.946 / 336.662 | 912.926 / 340.946 | unresolved | unresolved | unavailable |
| Benzene / toluene / p-xylene | Fixed | 101.325 / 101.325 | 101.325 / 101.325 | 1,556,255.01 | 1,709,803.24 | -153,548.23 / 231,200.28 |
| Benzene / toluene / p-xylene | Selected | 101.325 / 101.325 | 101.325 / 101.325 | 1,556,255.01 | 1,709,803.24 | -153,548.23 / 231,200.28 |

For pentane / hexane / heptane, all four rigorous trains meet the common
purity plan within 4.5e-7 and meet the recovery minima. At fixed pressure
the direct train uses refrigerated water at T-1, and the indirect train
uses it at both condensers. The selected pressures put those condensers at
323.150 K to the shown precision, which fits cooling water at the model's
10 K approach. All eight reboilers use LP steam. Direct has a distinguishable
cost advantage at common pressure. With selected pressures the two options
fall within the band and the raw order stays direct first.

Each propane train fails to converge in the first rigorous column on its
shortcut design. The listed pressures are shortcut selections only and
there is no qualifying utility bill for this feed.

Both aromatic trains keep their original pressures and bills. They are
indistinguishable on both bases. None of the three prespecified feeds
demonstrates a reversal outside the band in both pressure modes.
