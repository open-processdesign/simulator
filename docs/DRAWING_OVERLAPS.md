# Drawing label overlaps (T1582)

D1079 allows zero positive-area intersections involving visible text. The
browser test compares unit tags, unit names, stream numbers and conditions
against one another and against unit symbol and port boxes. It records the
actual zoom and offending pairs in each test's `overlaps.json`.

Unit tags and names now scale together, so a growing tag stays clear of its
name. The drawing gives symbols and ports priority, then unit tags and stream
numbers, then names and stream conditions. Labels that run out of room are
hidden until there is room again. Select a symbol or pipe to reach its details.

The tag of a unit is never hidden in a shipped example, and the browser test
checks it at every zoom. Labels beside a symbol therefore start clear of its
box, and the butanol product of the decanter example moved up by 25 units.

## Edge measurements at 1440 × 900

Each row lists pair counts in the order **fit / 50% / 69% / 100% / 150%**.
The first 21 cases were opened from the File menu. The solved HDA replay used
results from the same repository's native Python engine, since the sandbox
blocked browser network access. Edge rendered the built site in both passes.

| Example file | Before | After |
| --- | --- | --- |
| acetone-absorber-stripper | 8 / 3 / 8 / 2 / 2 | 0 / 0 / 0 / 0 / 0 |
| baking-soda-carbonation | 13 / 2 / 13 / 2 / 2 | 0 / 0 / 0 / 0 / 0 |
| benzene-toluene-column | 0 / 0 / 5 / 0 / 0 | 0 / 0 / 0 / 0 / 0 |
| benzene-toluene-rigorous-column | 0 / 0 / 5 / 0 / 0 | 0 / 0 / 0 / 0 / 0 |
| butanol-water-decanter | 8 / 5 / 8 / 4 / 4 | 0 / 0 / 0 / 0 / 0 |
| cumene-unit-800-validation | 9 / 1 / 9 / 1 / 1 | 0 / 0 / 0 / 0 / 0 |
| dme-unit-200-validation | 0 / 0 / 11 / 0 / 0 | 0 / 0 / 0 / 0 / 0 |
| ethane-cracking-pfr | 0 / 0 / 3 / 0 / 0 | 0 / 0 / 0 / 0 / 0 |
| ethanol-extractive-distillation | 0 / 0 / 4 / 0 / 0 | 0 / 0 / 0 / 0 / 0 |
| flash-drum | 1 / 1 / 5 / 1 / 1 | 0 / 0 / 0 / 0 / 0 |
| glauber-salt-neutralisation | 1 / 1 / 9 / 1 / 1 | 0 / 0 / 0 / 0 / 0 |
| hda-benzene-plant-template | 4 / 4 / 25 / 4 / 4 | 0 / 0 / 0 / 0 / 0 |
| hda-chemcad-validation | 3 / 3 / 35 / 10 / 10 | 0 / 0 / 0 / 0 / 0 |
| hda-recycle-loop | 10 / 1 / 10 / 1 / 1 | 0 / 0 / 0 / 0 / 0 |
| methanol-water-column-nrtl | 0 / 0 / 3 / 0 / 0 | 0 / 0 / 0 / 0 / 0 |
| mtbe-liquid-equilibrium | 0 / 0 / 3 / 0 / 0 | 0 / 0 / 0 / 0 / 0 |
| salt-works-recycle | 2 / 2 / 12 / 2 / 2 | 0 / 0 / 0 / 0 / 0 |
| steam-vaporizer-zones | 1 / 3 / 7 / 1 / 1 | 0 / 0 / 0 / 0 / 0 |
| toluene-cooler-shell-and-tube | 1 / 3 / 8 / 1 / 1 | 0 / 0 / 0 / 0 / 0 |
| two-stage-co2-membranes | 2 / 3 / 14 / 2 / 2 | 0 / 0 / 0 / 0 / 0 |
| water-gas-shift-equilibrium | 1 / 1 / 7 / 1 / 1 | 0 / 0 / 0 / 0 / 0 |
| hda-recycle-loop, solved | 13 / 21 / 14 / 4 / 4 | 0 / 0 / 0 / 0 / 0 |
| **Total** | **77 / 54 / 218 / 37 / 37** | **0 / 0 / 0 / 0 / 0** |

Run `npx playwright test e2e/drawing.spec.ts --trace off` from `web` after
building. `DRAWING_BASELINE=1` records overlaps without applying the zero limit.
