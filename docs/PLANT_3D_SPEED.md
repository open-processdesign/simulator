# Speed of the plant in three dimensions (T1551)

Measured on 2026-12-28. Both programs print lines that begin with `SPEED` and run with the pull requests that change the 3D plant.

**The machine:** a hosted runner of GitHub (`ubuntu-26.04` image) with Chromium and **no graphics card**: the processor draws every picture (SwiftShader), at 903 × 592 points for the desktop window. A computer or phone with a graphics chip draws these scenes in another way, so the times below are not those of a visitor.

**The phone is imitated:** window of 390 × 844 points at three times the sharpness, touch, and a processor slowed down four times. **No real phone and no computer with a graphics card was measured.**

### Opening and memory

By `web/e2e/plant3d-speed.spec.ts`, with a second browser test beside it.

| Window | Units / streams | Opened in, s | Memory of the page, MB |
|---|---|---:|---|
| Desktop, 1440 × 900 | 48 / 56 | 0.8 | 17 → 19 |
| Desktop, 1440 × 900 | 98 / 116 | 1.2 | 18 → 21 |
| Desktop, 1440 × 900 | 198 / 236 | 5.7 | 18 → 24 |
| Imitated phone | 48 / 56 | 1.2 | 15 → 17 |
| Imitated phone | 98 / 116 | 2.2 | 15 → 18 |

- *Opened* runs from the change of the page to the second picture, with the engine and three.js already loaded. The engine's work is in it.
- *Memory* is what JavaScript holds after a collection, before and after; the memory of the graphics card is not in it. Opening and closing the view ten times raised it from 15.8 to 16.7 MB (T1542).

### Time per picture

By `web/scripts/plant-speed.mjs`, with nothing beside it. At every step of detail the same turn of 12 pictures is drawn three times, from the same places, and each picture is finished before the next begins. The steps follow each other in both directions. Milliseconds per picture, middle of 36; in brackets the middles of the three turns.

| Window | Units | Full detail | First step | Second step | Full ÷ second |
|---|---:|---|---|---|---:|
| Desktop | 48 | 91 (120, 89, 83) | 63 (66, 64, 48) | 32 (32, 32, 25) | 2.8 |
| Desktop | 98 | 97 (106, 96, 96) | 71 (77, 71, 70) | 40 (40, 40, 40) | 2.4 |
| Desktop | 198 | 144 (157, 140, 142) | 109 (121, 109, 109) | 67 (67, 69, 67) | 2.1 |
| Imitated phone | 48 | 93 (103, 92, 90) | 59 (65, 57, 55) | 24 (25, 25, 24) | 3.9 |
| Imitated phone | 98 | 135 (148, 133, 134) | 96 (96, 98, 93) | 45 (43, 46, 47) | 3.0 |

- Every step is faster than the one before, at every size and in every turn. The script fails if that changes.
- The drawing alone is timed. The page around it, the names and the browser's own work come on top.

**A correction.** The first version of this page gave pictures per second in which the simplest drawing was slower than the full one for 198 units (10.7 → 2.9) and for 98 units on the imitated phone (35 → 20). Those figures were wrong and are gone: they counted the calls of the browser, which run ahead of the pictures for a moment after a change, over a few seconds, with another test beside them. The drawing itself had no such fault.

## The limit

Below **30 pictures per second** the detail goes down in two steps (D1001): first shadows and sharpness, then outlines and some sides of round bodies. Sizes, places, names and colours stay, and a line under the picture says so. On this machine every plant ends at the second step, and the test holds that.

## What is loaded

The view with three.js is one file of 628 kB, 159 kB compressed. It is fetched when the view is opened for the first time and is not part of the start of the site (`npm run budget`).

## Still open

Measure on a real phone and on a computer with a graphics card. Until then no number of units is promised to run smoothly.
