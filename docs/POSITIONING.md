# Positioning and outreach

Draft, 4 Dec 2026. The maintainer will add the outreach plan (T135).

## Audience
Chemical engineering students and their instructors first; then engineers who need a quick, free preliminary design tool.

## What exists (as we understand it; check before quoting)
| Tool | What it is | Gap for students |
|---|---|---|
| Aspen Plus / HYSYS, CHEMCAD, PRO/II | Commercial desktop simulators | Licences, Windows installs, results without the steps behind them |
| DWSIM | Open-source desktop simulator (GPL); a paid web version exists (Simulate 365) | Desktop install; the web version is paid |
| COCO / ChemSep | Free CAPE-OPEN simulator and column model | Windows only |
| BioSTEAM, IDAES, Cantera | Open-source libraries | Need programming; no flowsheet UI |

## Our difference
- Runs in the browser, free, no install, no account (engine in Pyodide, D011).
- Shows the calculation, not only the result (T130).
- Validated cases with stated tolerances (docs/VALIDATION.md) and a second engine as answer key (DWSIM, D036).
- English and Turkish.

## Outreach (placeholder, T135)
- Universities and instructors:
- Paper or conference:
- GitHub visibility:

## Sustainability (T136)
- Core stays serverless, so running costs stay near zero.
- The DWSIM host and later accounts need money: department support, GitHub Sponsors, grants.
