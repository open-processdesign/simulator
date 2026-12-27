# Open Process Design — Simulator

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24826381.svg)](https://doi.org/10.5281/zenodo.24826381)

An open-source, web-based, general-purpose chemical process simulator.
Open a link, build any flowsheet, run it, read the results — no installation, no license fee.

**Live demo: https://open-processdesign.github.io/simulator/** — runs entirely in your browser
(the first visit downloads about 70 MB for the calculation engine; after that it also works without internet, on a phone, a tablet or a computer).

> **Status:** v0.1.0 released (2026-11-22) — see [CHANGELOG.md](CHANGELOG.md). Demo video: [docs/media/demo.mp4](docs/media/demo.mp4) (98 s).
> Results are for **education and preliminary design only**. Verify them before use.

![Flowsheet of a simplified HDA process with recycle, stream table below the canvas](docs/screenshots/flowsheet.png)

## Try it

1. Open the demo. Choose **File → Examples** (15 cases: flash drum, columns, reactors, heat exchangers, HDA plant, Turton's cumene and DME validation cases), or start empty.
2. **Components:** search by name, formula or CAS number (1347 components from the MIT-licensed `chemicals` database).
3. **Thermodynamics:** Ideal (Raoult), Peng–Robinson, SRK, NRTL or UNIQUAC; see where each binary parameter comes from, or enter your own.
4. **Flowsheet:** drag units from the palette, connect an outlet (right) to an inlet (left), set specs in the side panel. Dots: grey = not checked, hollow green = inputs complete, amber = missing input, red = error, green = solved.
5. **Run**, then read the stream table, unit results and messages; click a message to jump to the unit or stream.
6. **File → Save as file** keeps the process as an `.opd.json` file you can open again or share.

Units: feed, product, mixer, splitter, flash, heater/cooler, heat exchanger, valve, pump, compressor,
conversion reactor, CSTR, PFR, equilibrium reactor, shortcut column (Fenske–Underwood–Gilliland), rigorous distillation
column. Heat exchangers with zone analysis (phase change) and optional shell-and-tube geometry (Kern); equilibrium
reactor in the gas or liquid phase. Property methods: Ideal, Peng–Robinson, SRK, NRTL, UNIQUAC. Recycle loops converge
automatically (Wegstein).
Unit sets SI / Metric / English; CSV export. Guides: [English](docs/USER_GUIDE.md) · [Türkçe](docs/USER_GUIDE.tr.md) · machine translations, not reviewed: [Español](docs/USER_GUIDE.es.md) · [Português (Brasil)](docs/USER_GUIDE.pt-BR.md) · [Deutsch](docs/USER_GUIDE.de.md) · [Français](docs/USER_GUIDE.fr.md) · [Italiano](docs/USER_GUIDE.it.md) · [Polski](docs/USER_GUIDE.pl.md) · [Nederlands](docs/USER_GUIDE.nl.md) · [Bahasa Indonesia](docs/USER_GUIDE.id.md) · [हिन्दी](docs/USER_GUIDE.hi.md) · [简体中文](docs/USER_GUIDE.zh-Hans.md) · [日本語](docs/USER_GUIDE.ja.md) · [한국어](docs/USER_GUIDE.ko.md) · [العربية](docs/USER_GUIDE.ar.md). Theory: [English](docs/THEORY.md) · [Türkçe](docs/THEORY.tr.md).
How each model is checked: [docs/VALIDATION.md](docs/VALIDATION.md). The **Validation Center** (Analysis view) solves published cases in your browser and shows the error of every value.

| Components | Thermodynamics | Results |
|---|---|---|
| ![Component search](docs/screenshots/components.png) | ![Property method and k_ij sources](docs/screenshots/thermodynamics.png) | ![Stream table and unit results](docs/screenshots/results.png) |

## Why

- Commercial simulators (Aspen, CHEMCAD) are expensive; many universities cannot license them.
- Free tools are powerful but hard to learn.
- Students graduate without enough hands-on simulation practice.

## What it is

- **Web-based:** runs in the browser, shareable by link.
- **General-purpose:** any process, not a fixed set of examples (HDA is only a validation case).
- **Simple workflow:** Components → Thermodynamics → Flowsheet → Run → Results.
- **Familiar to CHEMCAD users:** unit palette, side-panel settings, stream tables.
- **Clear errors:** tells you *what* is missing *where*, instead of "convergence failed".
- **Bilingual:** English (default), Turkish.

## Architecture (short)

```
Browser UI (React) ──► Web Worker ──► Python engine layer on Pyodide ──► Engine adapter ──► reference engine (MIT thermo)
        │                                                                     └──► DWSIM service (after the demo)
        └── OPD flowsheet format (engine-independent JSON, schema/flowsheet.schema.json)
```

For the demo there is no server: the engine layer (`engine/opd_engine`) runs in the browser on Pyodide
(DECISIONS.md D011, D014). The UI and data never depend on a specific engine; DWSIM joins later as a separate
service behind the same adapter interface, and engines are replaced module by module ("strangler fig").
See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [DECISIONS.md](DECISIONS.md).

## Command line and Python

The engine also runs without the app (Python 3.12+), for example to solve many cases in a script:

```bash
pip install "opd-engine[reference] @ git+https://github.com/open-processdesign/simulator#subdirectory=engine"
opd solve examples/flash-drum.opd.json --set F-101.temperature=370 --csv streams.csv
opd check examples/flash-drum.opd.json
opd solve examples/flash-drum.opd.json --units examples/own_units.py   # your own unit operation
opd benchmark validation      # engine against published values
```

`--units` replaces units of the flowsheet by Python functions, see [examples/own_units.py](examples/own_units.py).
It runs the code of that file, so use only files you trust. The app itself never runs such code.

```python
import json
from opd_engine.runtime import simulate

result = simulate(json.load(open("examples/flash-drum.opd.json")))   # a dict; values in SI units
result["document"]["results"]["streams"]["S2"]["mole_fractions"]
```

## Develop

```bash
# engine (Python 3.12+)
cd engine && pip install -e ".[dev,reference]" && pytest

# web app (Node 22)
cd web && npm ci && npm run dev    # http://localhost:5173
npm test                           # unit tests
```

Every push to `main` is tested and published to GitHub Pages (`.github/workflows/pages.yml`).

DWSIM is used as a separate service and credited as such; this project does not use the DWSIM name or logo for its own product.

## Repository map

| Path | Purpose |
|---|---|
| `ROADMAP.md` | Phases and milestones |
| `TASKS.md` | Task list (agents pick from here) |
| `PROGRESS.md` | Log of every work session |
| `DECISIONS.md` | Decisions and their reasons |
| `QUESTIONS.md` | Open questions for the maintainer |
| `AGENTS.md` | Rules for all AI agents (incl. the lock rule) |
| `docs/` | Architecture and design system |
| `schema/` | OPD flowsheet JSON Schema |
| `examples/` | Example flowsheets |
| `design/` | Design tokens |
| `engine/` | Engine layer (Python): OPD models, adapters, reference engine, recycle solver |
| `web/` | Web app (React, TypeScript, React Flow); runs the engine in a Web Worker |

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and the [code of conduct](CODE_OF_CONDUCT.md).

You do not need to code to help: validate results, build process templates, collect literature
parameters, translate, report bugs. Start with an issue labelled
[`good first issue`](https://github.com/open-processdesign/simulator/labels/good%20first%20issue). Code contributions go through pull requests; `main` is protected
and nothing merges without review and passing tests.

## Cite

If you use the simulator in coursework, teaching or a paper, please cite it. GitHub's **Cite this repository** button
(from [CITATION.cff](CITATION.cff)) gives APA and BibTeX. Each release is archived on Zenodo: [10.5281/zenodo.24826381](https://doi.org/10.5281/zenodo.24826381)
(all versions; v0.1.3 is [10.5281/zenodo.24826382](https://doi.org/10.5281/zenodo.24826382)).

## License

Code: [GNU GPL v3](LICENSE). Data contributions: open data license (CC BY 4.0, planned).
