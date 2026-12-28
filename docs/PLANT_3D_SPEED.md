# Speed of the plant in three dimensions (T1551)

Measured on 2026-12-28 by `web/e2e/plant3d-speed.spec.ts`, which runs with every pull request and prints lines that begin with `SPEED`.

**The machine:** a hosted runner of GitHub (`ubuntu-26.04` image) with Chromium and **no graphics card**: the processor draws every picture (SwiftShader), while a second browser test runs beside it. A computer or phone with a graphics chip draws these scenes in another way, so the pictures per second below are not those of a visitor.

**The phone is imitated:** window of 390 × 844 points at three times the sharpness, touch, and a processor slowed down four times. **No real phone and no computer with a graphics card was measured.**

| Window | Units / streams | Opened in, s | Pictures per second, full detail | First step | Second step | Memory of the page, MB |
|---|---|---:|---:|---:|---:|---|
| Desktop, 1440 × 900 | 48 / 56 | 0.8 | 3.8 | 3.1 | 6.7 | 17 → 19 |
| Desktop, 1440 × 900 | 98 / 116 | 1.2 | 3.2 | 1.3 | 3.3 | 18 → 21 |
| Desktop, 1440 × 900 | 198 / 236 | 5.7 | 10.7 | 3.3 | 2.9 | 18 → 24 |
| Imitated phone | 48 / 56 | 1.2 | 7.0 | 18.0 | 31.7 | 15 → 17 |
| Imitated phone | 98 / 116 | 2.2 | 34.8 | 12.9 | 19.9 | 15 → 18 |

- *Opened* runs from the change of the page to the second picture, with the engine and three.js already loaded. The engine's work is in it.
- The pictures are counted while a key turns the plant for 12 s. The view lowers its detail within that time, so a figure for one step rests on as few as four pictures and is rough: a large plant fills less of the window at first, and the second step builds all bodies anew. Read the table as "a few pictures per second without a graphics card", not as a comparison of the steps.
- *Memory* is what JavaScript holds after a collection, before and after; the memory of the graphics card is not in it. Opening and closing the view ten times raised it from 15.8 to 16.7 MB (T1542).

## The limit

Below **30 pictures per second** the detail goes down in two steps (D1001): first shadows and sharpness, then outlines and some sides of round bodies. Sizes, places, names and colours stay, and a line under the picture says so. All runs above ended at the second step, and the test holds that.

## What is loaded

The view with three.js is one file of 628 kB, 159 kB compressed. It is fetched when the view is opened for the first time and is not part of the start of the site (`npm run budget`).

## Still open

Measure on a real phone and on a computer with a graphics card. Until then no number of units is promised to run smoothly.
