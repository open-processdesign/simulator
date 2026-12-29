# T1516 feed flash before a direct ternary train

**The matched-product engineering replay passed. Results are not validated.**
[D985](../../DECISIONS.md#d985---adiabatic-feed-flash-before-a-direct-ternary-train-t1516)
records the phase screen, tolerances, routing revisions and cost basis.

Run from the assigned worktree on Windows. One full replay took 50 seconds on the final run.

```powershell
$env:PYTHONPATH = "$PWD\engine"
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
..\..\.venv\Scripts\python.exe validation/t1516/replay.py
```

Pass `offer`, `refuse` or `alkane` for an individual case.

## Rule and candidate decisions

The opt-in phase gate requires a converged adiabatic vapour-liquid split,
vapour fraction in [0.01, 0.99] and a vapour light-component mole fraction
at least 1.25 times that in the fresh feed. The magnitude and enrichment
cutoffs are engineering choices. The flash and both columns run at the
fresh-feed pressure. The liquid enters the original first-column feed tray
and the vapour enters one tray higher. Both phases and every product are
accounted for. The study covers the direct topology A/BC, B/C.

| Feed at 100 mol/s, equimolar and PR | SEQ-1 A/BC, B/C | SEQ-2 AB/C, A/B |
| --- | --- | --- |
| Propane / pentane / hexane, 500 kPa, inlet vapour fraction 0.02, minima 0.95 | Offered. The flash gave 2.00000003 mol/s of vapour at 0.862740478 propane mole fraction, an enrichment of 2.58822143. The baseline failed T-1 with negative stage flow, leaving the pair unresolved. | The flash option is outside the direct-train scope. |
| Same propane feed with inlet vapour fraction 0 | Refused. The flash returned 100 mol/s of liquid and zero vapour. | The flash option is outside the direct-train scope. |
| Pentane / hexane / heptane, 101.325 kPa, inlet vapour fraction 0.02, minima 0.98 | Offered. The flash gave 2 mol/s of vapour at 0.666384226 pentane mole fraction, enrichment 1.99915268. The direct pair solved. | The flash option is outside the direct-train scope. The shortcut bill of USD 1,958,875/year also exceeded the direct estimate of USD 1,423,307/year by more than the 30% screening margin. |

The propane cases kept both original trees in shortcut screening because
T-1 key relative volatility varied by more than a factor of 1.5. The
replay evaluates the direct tree for comparison and reports the indirect
tree's screening disposition. An earlier vapour bypass trial used a
light-product mixer. At the 0.98 pentane slate the vapour exceeded the
light product's impurity allowance. At a separate 0.90 slate the attempt
gave 0.905738780 hexane purity against the 0.900100000 common design.
D985 records the resulting move to separate feed trays.

## Matched products and closure

In the pentane case both trains meet the 0.98 minimum purity and recovery
and the 5e-6 planned purity tolerance for each product. Recovery uses
external fresh-feed component flow. The maximum pairwise purity and
recovery difference is 1.31e-7 against a 1e-5 absolute limit.

| Product | Baseline purity and recovery | Flash purity and recovery |
| --- | ---: | ---: |
| Pentane | 0.990010000 | 0.990010000 |
| Hexane | 0.980020186 | 0.980020317 |
| Heptane | 0.990010000 | 0.990010000 |

Signed overall residuals follow. The evaluator also checks each process
unit. Limits are 1e-4 relative total mass and molar flow, 1e-3 relative
energy and max(1e-9 mol/s, 1e-4 of entering flow) per component.

| Train | Total mol/s | Pentane mol/s | Hexane mol/s | Heptane mol/s | Mass kg/s | Energy W |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 0 | 0 | 0 | +1.42e-14 | +1.78e-15 | +4.66e-10 |
| Flash | 0 | -8.74e-6 | +4.30e-6 | +4.43e-6 | +1.85e-7 | 0 |

## Duties and economics

| Quantity | Baseline | With flash |
| --- | ---: | ---: |
| Flash duty, W | — | -1.60e-8 |
| T-1 reboiler, W | +2,312,395 | +2,311,667 |
| T-1 condenser, W | -2,172,423 | -2,171,694 |
| T-2 reboiler, W | +2,755,654 | +2,755,654 |
| T-2 condenser, W | -2,697,426 | -2,697,426 |
| Utility bill, USD/year | 1,440,234.69 | 1,439,978.24 |
| Equipment module capital, USD | 1,417,086.40 | 1,464,470.88 |

Utility assignment uses the existing catalogue at 8,000 h/year and a 10 K
minimum approach. The bill difference is USD 256.44/year, inside the
USD 203,661.81/year D772 band using 10% per bill. The utility costs are
indistinguishable on this basis. Existing hydraulics, separator rating
and module costing at CEPCI 397 give USD 40,277.04 for the flash vessel and
USD 47,384.48 additional module capital for the train as a whole. The
estimate excludes capital annualization, piping, pressure drop, controls,
specified final delivery phase or temperature and operability.

The local T1377, T1511 and T1515 sequence references cover other feed or
product bases. Independent validation needs a published matched pair
with inlet state, phase split, tray placement, column specifications,
product flows and duties. The Sequences interface lacks an opt-in
control and a view for the phase gate, paired results and flash flowsheet.
