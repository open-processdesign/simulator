# How long the site takes to open

Measured with `web/scripts/load-time.mjs` (T1303): an empty browser profile for the first visit, the same profile after closing
the browser for the second. Median of 3 runs. The workflow *load time* compares a pull request with `main` on one machine.

```bash
cd web && npm run build && npm run load-time                     # this build
npm run load-time -- ../old/web/dist dist                        # two builds in turns
MBPS=50 npm run load-time -- https://open-processdesign.github.io/simulator/   # first visit of the live site on a slower line
```

## Before the optimization round

Commit 65f3a4d on the live site, 26 December 2026, GitHub runner (AMD EPYC 9V45, 4 threads, fast network), Chromium of Playwright:

| | first visit | second visit |
|---|---:|---:|
| first paint, s | 0.32 | 0.10 |
| page usable, s | 0.53 | 0.26 |
| **engine ready, s** | **10.69** | **6.13** |
| start of Python, s | 1.46 | 1.31 |
| numpy, scipy, pandas, pydantic, s | 1.41 | 1.35 |
| thermo, chemicals, fluids, ht, s | 1.17 | 1.01 |
| compiled files put back, s | 0 | 0.25 |
| import of the engine, s | 3.66 | 0.93 |
| first calculation (warm-up), s | 1.94 | 0.79 |
| download for the page, MB | 0.6 | 0 |
| download for the engine, MB | 59.8 | 0 |

Where the time goes:

1. **Compiling Python on the first visit, about 4 s.** The packages hold source text only. The import takes 3.7 s and the first calculation 1.9 s; with compiled files 0.9 s and 0.8 s.
2. **Unpacking the packages, 2.4 to 2.6 s on every visit.** Pyodide unpacks with Python, one package after the other, and compiles all of the about 150 extension modules, also those the engine never imports. Nothing of this starts before Python runs.
3. **The start of Python itself, 1.3 to 1.5 s.** WebAssembly of 9.6 MB and the standard library.
4. **The first calculation, 0.8 s with compiled files.** `thermo` reads its tables of constants, about 100 files, and the names of chemicals.
5. **The download, 60 MB.** Hardly visible on the fast line above; at 50 Mbit/s it alone takes about 10 s. One table of names inside `chemicals` is 12.4 MB of it and is read only when a component is not found in the smaller tables.

## After the round

Changes T1304 to T1307 together, beside `main` before T1304, in turns on one GitHub runner (Intel Xeon Platinum 8573C, 4 threads), median of 3
runs. Compare the columns with each other, not with the table above: that was a faster machine.

| | first visit, before | after | second visit, before | after | first visit at 50 Mbit/s, before | after |
|---|---:|---:|---:|---:|---:|---:|
| **engine ready, s** | **14.5** | **6.1** | **9.0** | **5.9** | **22.9** | **11.4** |
| start of Python, s | 1.9 | 2.8 | 1.9 | 2.4 | 2.7 | 7.4 |
| unpacking and installing packages, s | 3.7 | 0.0 | 3.5 | 0.3 | 11.2 | 0.5 |
| import of the engine, s | 5.3 | 0.9 | 1.4 | 0.9 | 5.2 | 0.9 |
| first calculation (warm-up), s | 2.8 | 1.7 | 1.2 | 1.7 | 2.8 | 1.7 |
| all loaded and stored for use offline, s | 14.7 | 9.0 | 9.0 | 8.2 | | |
| download until the engine is ready, MB | 60.9 | 42.7 | 0 | 0 | 59.8 | 42.7 |

- The start of Python takes longer because downloads and unpacking run beside it.
- The first calculation of a second visit is 0.5 s slower: the browser optimises Python's own code while it runs, and there is less time for that before.
- A calculation that needs SciPy in the first 2 to 3 s after the engine is ready waits for it.
- All 21 examples give the same results, digit by digit, with the old and the new start (Pyodide under Node).
- Left: the start of Python, about 2 s, and the tables of constants that `thermo` reads for the first component, about 1 s.
