# Are the rules of the advice right?

Written by `engine/scripts/advice_check.py` for version 7 of the rules (T1431). Do not edit by hand.

For every rule there are flowsheets where it must speak and flowsheets where it must stay silent; which is which follows from how they are built. Every advice, on these and on the examples of the repository, was then calculated on a copy. *Improved*: cheaper with equipment, simpler, or the question of the rule was answered with yes. *Depends*: the running cost falls but a price is missing, or the price of the product decides. *Did not improve*: no gain, a product was lost, or the copy did not solve.

The flowsheets are ours and most are swept over a size from a pilot plant to a large one, so the share is a property of this list, not a probability for your plant. A rule that is wrong more often than right is removed or narrowed.

| Rule | Must speak: spoke | Must be silent: silent | Advice calculated | Improved | Depends | Did not improve | Share that did not improve |
|---|---|---|---|---|---|---|---|
| `cooler_and_heater` | 6 of 6 | 5 of 5 | 11 | 9 | 2 | 0 | 0% |
| `hot_product` | 6 of 6 | 4 of 4 | 9 | 9 | 0 | 0 | 0% |
| `reflux_high` | 6 of 6 | 3 of 3 | 6 | 0 | 6 | 0 | 0% |
| `few_stages` | 8 of 8 | 3 of 3 | 8 | 8 | 0 | 0 | 0% |
| `feed_stage` | 8 of 8 | 3 of 3 | 8 | 8 | 0 | 0 | 0% |
| `cold_condenser` | 9 of 9 | 3 of 3 | 9 | 0 | 6 | 3 | 33% |
| `high_pressure` | 6 of 6 | 3 of 3 | 9 | 7 | 1 | 1 | 11% |
| `throttled_pressure` | 7 of 7 | 3 of 3 | 7 | 7 | 0 | 0 | 0% |
| `hot_compressor` | 9 of 9 | 3 of 3 | 12 | 9 | 0 | 3 | 25% |
| `valve_with_power` | 6 of 6 | 3 of 3 | 7 | 7 | 0 | 0 | 0% |
| `one_utility_level` | 6 of 6 | 3 of 3 | 12 | 10 | 1 | 1 | 8% |
| `heated_then_cooled` | 6 of 6 | 3 of 3 | 6 | 6 | 0 | 0 | 0% |
| `no_effect` | 4 of 4 | 3 of 3 | 5 | 5 | 0 | 0 | 0% |
| `slow_recycle` | 3 of 3 | 3 of 3 | 3 | 3 | 0 | 0 | 0% |
| `build_up` | 3 of 3 | 3 of 3 | 4 | 0 | 4 | 0 | 0% |
| `open_balance` | 3 of 3 | 3 of 3 | 3 | 3 | 0 | 0 | 0% |
| `uncertain_pair` | 6 of 6 | 3 of 3 | 7 | 7 | 0 | 0 | 0% |

## Advice that did not improve the flowsheet

| Rule | Flowsheet | Answer | Yearly cost, USD |
|---|---|---|---|
| `cold_condenser` | propane and butane at 6 bar, rigorous, reflux 2 | not solved | – |
| `cold_condenser` | propane and butane at 8 bar, rigorous, reflux 2 | not solved | – |
| `cold_condenser` | propane and butane at 10 bar, rigorous, reflux 2 | no gain | – |
| `hot_compressor` | 10 mol/s of nitrogen from 1 to 20 bar, then heated to 700 K | no gain | +38,955 |
| `hot_compressor` | 100 mol/s of nitrogen from 1 to 20 bar, then heated to 700 K | no gain | +103,129 |
| `one_utility_level` | 10 mol/s of nitrogen heated from 300 to 500 K | no gain | +337 |
| `high_pressure` | hda-chemcad-validation | no gain | – |
| `hot_compressor` | hda-chemcad-validation | no gain | +3,639 |
