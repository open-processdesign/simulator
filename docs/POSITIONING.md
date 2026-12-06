# Positioning and outreach

Draft, 4 Dec 2026. Outreach plan added 4 Dec 2026 (T135).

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

## Outreach plan (T135, 4 Dec 2026)
Goal: students try it and report problems; a few instructors give feedback; contributors find an easy first step.

### GitHub
- Repository description, website link and topics (chemical-engineering, process-simulation, flowsheet, thermodynamics, education, pyodide, …).
- Discussions on, with an announcement post linking the starter issues.
- Starter issues labelled `good first issue` / `help wanted`: validate a textbook example (#45), add a coursework example (#46), NRTL parameters for the DME case (#47), review Turkish text or add a language (#48), first-try feedback (#49).
- README and CONTRIBUTING point to those issues.

### Reddit (one community per day, a different post for each, maintainer posts himself after checking each community's rules)
| Community | Angle |
|---|---|
| r/ChemicalEngineering | Practising engineers: check the results, validation cases |
| r/chemengineering | Students: coursework use, what is missing |
| r/EngineeringStudents | What simulation tasks courses ask for; "show the calculation" |
| r/opensource | Contributors: stack, how to help |
| r/Python | Showcase: Python engine in the browser via Pyodide |
| r/CodingTR | Turkish developers, contributors |

### Universities and instructors
- Short, personal email (EN/TR template) to instructors who teach process design or thermodynamics: ask for 10–15 minutes of feedback, an advisory role only if they want.
- Student clubs (e.g. ChemE student societies, AIChE/IChemE student chapters): a short demo in a club meeting.

### Other channels
- LinkedIn post with the demo video; Turkish ChemE groups.
- Hacker News "Show HN" once the first-run experience is smooth (the 70 MB first load is the first thing people notice).
- Paper or conference: an education-track paper or poster (e.g. a chemical engineering education journal or a national ChemE congress) after T130 "show the calculation" exists.

### Measure
- Stars, issues and discussions opened by people outside the project, example contributions, instructors who reply.

## Sustainability (T136)
- Core stays serverless, so running costs stay near zero.
- The DWSIM host and later accounts need money: department support, GitHub Sponsors, grants.
- Costs, the Sponsors setup steps and a department request template (EN/TR): `docs/SUSTAINABILITY.md`.
