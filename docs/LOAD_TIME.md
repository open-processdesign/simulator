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
