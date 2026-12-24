---
name: stress-flowsheet
description: Use when a change can affect how flowsheets solve - a new or changed unit, property method, flash, column, recycle or tear logic - or when a flowsheet does not converge, converges only sometimes, depends on the starting values, or shows an open balance ("yakınsamıyor", "çözülmüyor", recycle_not_converged). Runs flowsheets away from their design point and checks what must always hold
---

# Stress a flowsheet

An example that solves proves one point. Users change a feed, draw the units in another order and double the plant, and they judge a simulator by whether it still answers. Commercial simulators are ahead mostly here, not in their equations.

```bash
python .claude/skills/stress-flowsheet/stress.py examples/hda-recycle-loop.opd.json
python .claude/skills/stress-flowsheet/stress.py examples/*.opd.json      # about a minute
```

Run it on the examples that contain what you changed, before and after the change. For a new unit, first write a small flowsheet with it, and one with it inside a recycle.

## What it checks

| Run | Must hold |
|---|---|
| Design point | balances close, no nan, no negative flow, fractions add up to 1 |
| Lists reversed | the order in which units, components and streams were drawn does not change the answer |
| Twice the size | same temperatures and compositions, twice the flows |
| Every recycle method | the same solution |
| Disturbed feeds (`--runs`, `--spread`, `--seed`) | the balances close whenever it converges |

- `broken` is a defect, whatever the numbers look like. Exit code 1.
- `stopped` is a disturbed run that ended with a reason. Decide whether the problem is really impossible (a flash with no liquid, a column without feed) or the solver gave up. Raise `--spread` to 0.3 to find the edge.
- `--save folder` writes each failed document, so you can open it in the app or make a test from it.

## When something fails

1. Make it small: take units away until the failure disappears. Keep the smallest document that fails.
2. Find the first unit with a wrong result, not the last one with an error. Inside a loop, look at the first pass: a unit may get an empty or absurd stream only because the loop has just started.
3. Place it:

| Sign | Usual cause |
|---|---|
| Depends on the order of units | choice of tear streams, or the starting value of a tear |
| Fails in the first pass only | a unit refuses an inlet that would be fine after a few passes |
| The error swings or shrinks slowly | acceleration: compare `python engine/scripts/compare_recycle_methods.py` |
| Methods give different solutions | tolerance too loose, or several steady states. Find out which |
| Fails near a phase boundary, close to the critical point, or for a pure component | the flash; see the `_flash_…_bisect` and `_edge` functions in `adapters/reference.py` |
| Component builds up without limit | no way out for it: a missing purge. This is the user's problem, and the message should say so |
| Balance open after convergence | the unit reports a duty or stream that it did not use |

4. Write the failing test from the small document, then fix the cause (`systematic-debugging`, `test-driven-development`). More iterations, a looser tolerance or a caught exception hide the cause. A better starting value or a bracketed method removes it.
5. If the problem is impossible, the fix is a message that names the unit and what to change, in English and Turkish.

## Known open

`hda-benzene-plant-template` fails with the lists reversed: `column_empty_feed` at T-101 (T1041 in `TASKS.md`).
