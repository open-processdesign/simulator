# What no published case covers

Written by `engine/scripts/evidence_history.py gaps`; do not edit. Every example is solved and each unit and phase equilibrium is held against the cases in `validation/` (rule: D901). Listed here is what has no case at all. A case is added only where an open source prints its inputs; until then the gap stays on this list.

- Phase equilibria: 25 of 42 without a case, 13 partly covered.
- Units: 39 of 99 without a case, 34 partly covered.

## Phase equilibria

| Phases and method | Components | Why | Examples |
|---|---|---|---|
| vapour-liquid PR | Benzene, Hydrogen, Methane, Toluene | cases exist only for SRK | hda-benzene-plant-template; hda-recycle-loop |
| liquid-liquid NRTL | 1-Butanol, Water | no case contains 1-Butanol | butanol-water-decanter |
| vapour-liquid IDEAL | Benzene, Toluene, Water | no case of this mixture; pairs without a case for this method: Toluene–Benzene, Toluene–Water, Benzene–Water | steam-vaporizer-zones |
| vapour-liquid NRTL | 1-Butanol, Water | no case contains 1-Butanol | butanol-water-decanter |
| vapour-liquid NRTL | Acetone, Nitrogen, Water | no case of this mixture; pairs without a case for this method: Acetone–Nitrogen, Acetone–Water, Nitrogen–Water | acetone-absorber-stripper |
| vapour-liquid NRTL | Dimethyl ether, Methanol, Water | no case of this mixture; pairs without a case for this method: Dimethyl ether–Methanol, Dimethyl ether–Water | dme-unit-200-validation |
| vapour-liquid PITZER | Carbon dioxide, Sodium bicarbonate, Sodium carbonate, Water | no case contains Sodium carbonate, Sodium bicarbonate | baking-soda-carbonation |
| vapour-liquid PR | carbon dioxide, carbon monoxide, hydrogen, water | no case of this mixture; pairs without a case for this method: carbon dioxide–hydrogen, carbon dioxide–carbon monoxide, carbon dioxide–water, hydrogen–carbon monoxide, hydrogen–water, carbon monoxide–water | water-gas-shift-equilibrium |
| vapour-liquid UNIFAC_DORTMUND | Ethanol, Ethylene glycol, Water | cases exist only for NRTL, UNIQUAC, WILSON | ethanol-extractive-distillation |

## Units

| Unit | Components | Why | Examples |
|---|---|---|---|
| compressor | Carbon dioxide, Nitrogen, Oxygen | no case compares this unit with these components | two-stage-co2-membranes |
| crystallizer | Sodium bicarbonate, Sodium carbonate, Water | no case contains Sodium carbonate, Sodium bicarbonate | baking-soda-carbonation |
| crystallizer | Sodium chloride, Water | no case compares this unit with these components | salt-works-recycle |
| crystallizer | Sodium sulfate, Water | no case contains Sodium sulfate | glauber-salt-neutralisation |
| decanter | 1-Butanol, Water | no case contains 1-Butanol | butanol-water-decanter |
| distillation column | Ethanol, Ethylene glycol, Water | no case compares this unit with these components | ethanol-extractive-distillation |
| distillation column | benzene, toluene | no case compares this unit with these components | benzene-toluene-rigorous-column |
| equilibrium reactor | Isobutene, MTBE, Methanol | no case contains MTBE | mtbe-liquid-equilibrium |
| evaporator | Sodium chloride, Water | no case compares this unit with these components | salt-works-recycle |
| filter | Sodium bicarbonate, Sodium carbonate, Water | no case contains Sodium carbonate, Sodium bicarbonate | baking-soda-carbonation |
| filter | Sodium chloride, Water | no case compares this unit with these components | salt-works-recycle |
| filter | Sodium sulfate, Water | no case contains Sodium sulfate | glauber-salt-neutralisation |
| flash | Carbon dioxide, Sodium bicarbonate, Sodium carbonate, Water | no case contains Sodium carbonate, Sodium bicarbonate | baking-soda-carbonation |
| flash | carbon dioxide, carbon monoxide, hydrogen, water | no case compares this unit with these components | water-gas-shift-equilibrium |
| heat exchanger | Benzene, Toluene, Water | no case compares this unit with these components | steam-vaporizer-zones |
| heat exchanger | Toluene, Water | no case compares this unit with these components | toluene-cooler-shell-and-tube |
| heater | 1-Butanol, Water | no case contains 1-Butanol | butanol-water-decanter |
| heater | Acetone, Nitrogen, Water | no case compares this unit with these components | acetone-absorber-stripper |
| heater | Acetone, Water | no case compares this unit with these components | acetone-absorber-stripper |
| heater | Carbon dioxide, Nitrogen, Oxygen | no case compares this unit with these components | two-stage-co2-membranes |
| heater | carbon dioxide, carbon monoxide, hydrogen, water | no case compares this unit with these components | water-gas-shift-equilibrium |
| mixer | 1-Butanol, Water | no case contains 1-Butanol | butanol-water-decanter |
| mixer | Acetone, Water | no case compares this unit with these components | acetone-absorber-stripper |
| mixer | Carbon dioxide, Sodium bicarbonate, Sodium carbonate, Water | no case contains Sodium carbonate, Sodium bicarbonate | baking-soda-carbonation |
| mixer | Sodium hydroxide, Sodium sulfate, Sulfuric acid, Water | no case contains Sulfuric acid, Sodium hydroxide, Sodium sulfate | glauber-salt-neutralisation |
| pfr | ethane, ethylene, hydrogen | no case compares this unit with these components | ethane-cracking-pfr |
| pump | Acetone, Nitrogen, Water | no case compares this unit with these components | acetone-absorber-stripper |
| shortcut column | methanol, water | no case compares this unit with these components | methanol-water-column-nrtl |
| splitter | Sodium bicarbonate, Sodium carbonate, Water | no case contains Sodium carbonate, Sodium bicarbonate | baking-soda-carbonation |
| splitter | Sodium chloride, Water | no case compares this unit with these components | salt-works-recycle |
| splitter | Sodium sulfate, Water | no case contains Sodium sulfate | glauber-salt-neutralisation |
| stage column | 1-Butanol, Water | no case contains 1-Butanol | butanol-water-decanter |
| stage column | Acetone, Nitrogen, Water | no case compares this unit with these components | acetone-absorber-stripper |
| valve | Carbon dioxide, Nitrogen, Oxygen | no case compares this unit with these components | two-stage-co2-membranes |
