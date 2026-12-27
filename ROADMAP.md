# ROADMAP

Scope rule: chemical engineering first. Other disciplines only after Phase 1 is validated.

## Phase 1 — Chemical engineering core (Nov 2026 – Mar 2027)

### Milestone M0 — Foundations (done 13 Nov 2026)
Repo, agent rules, design system, engine-independent data format, adapter interface.

### Milestone M1 — Working demo (target: 15 Dec 2026, latest 22 Dec)
"Any process can be built and simulated from a link."
- Web app: Components → Thermodynamics → Flowsheet → Run → Results.
- Flowsheet canvas with unit palette: Feed, Product, Mixer, Splitter, Flash, Heater/Cooler, Heat exchanger, Pump, Compressor, Valve, Conversion reactor, Shortcut column.
- Side panel for unit settings; stream table; status dots (solved / missing input / error).
- Thermo: Peng–Robinson, SRK, NRTL, ideal (Raoult).
- Engine: in-house `reference` adapter (MIT `thermo`) running in the browser (Pyodide). No server needed (D011). DWSIM is used for reference validation in GitHub Actions.
- Recycle loops: own tear-stream solver (Wegstein / direct substitution).
- Clear error messages for missing inputs.
- English + Turkish UI. Save/load OPD JSON files (no accounts yet).
- Deployed on GitHub Pages (free) with the "education and preliminary design" notice.

### Milestone M2 — Rigorous units + DWSIM (Jan 2027)
DWSIM shadow comparisons against `reference` in GitHub Actions (T90–T92). Rigorous distillation column, equilibrium/PFR/CSTR reactors, shell-and-tube exchanger, component database search, unit sets (SI / metric / English), result export (CSV).

### Milestone M3 — Validated release v0.1 (target: 15 Mar 2027)
- Validation suite: HDA (vs. maintainer's CHEMCAD case — done, T29), plus 2–3 literature cases (cumene, DME — done).
- Acceptance criterion for each key result: |x_new − x_ref| / |x_ref| < ε (ε recorded per quantity in `docs/VALIDATION.md`).
- Validated HDA template shipped in the app.
- 2-minute demo video, user guide, contributor guide.

## Design guidance (requested 4 Dec 2026; not scheduled yet)
Help users who know their design goal set up each unit correctly. The engine still computes; guidance only suggests inputs and never fills in results.
- **Unit input hints:** when a unit is selected (flash, condenser, column, heat exchanger, …), the side panel explains which specifications define it (e.g. flash: T and P, or P and duty), typical ranges, and common mistakes.
- **Property-method suggestion:** from the selected components and conditions, a rule-based suggestion (e.g. PR/SRK for hydrocarbons and light gases, NRTL/UNIQUAC for polar liquids, a warning for electrolytes or missing binary parameters), with the reason shown; the user decides.
- **Suggested design goals:** a section of ready design goals and templates (e.g. "benzene from toluene (HDA)", "separate a binary mixture by distillation") that open a validated example with its goal, key specifications and what to check.
- **Canvas-first layout:** the site opens straight on the flowsheet canvas as the main view; components, property method, run, results and files move to a top bar; clicking a unit opens its specifications in a right-side panel or a small pop-up next to it (to be decided with a mock-up).
- **Equipment symbols:** an own SVG line-art set in the familiar engineering shapes (ISO 10628 / P&ID style, as users know from other simulators but drawn by us), so a condenser looks like a condenser: flash drum, column with condenser and reboiler, heat exchanger, pump, compressor, valve, mixer/splitter, CSTR/PFR. Soft-black 1.5–2 px strokes, orange outline when selected, status dot, nodes about 64–96 px, ports where the pipes connect physically, variants per type (e.g. total/partial condenser, kettle/thermosiphon reboiler).

## Calculation coverage (requested 4 Dec 2026; not scheduled yet)
Goal: the calculations users expect from commercial simulators, built from permissively licensed libraries where they exist (licences checked 4 Dec 2026; the repo is GPL-3, but permissive sources keep the open-core option of D036 open):

| Library | Licence | Use |
|---|---|---|
| `thermo`, `chemicals` (in use) | MIT | UNIFAC / Dortmund UNIFAC / PSRK, IAPWS-95/97 steam, three-phase (VLLE) flash, more property data |
| `fluids` | MIT | pipe and fitting pressure drop, two-phase flow, control valve sizing (IEC 60534), pump/compressor helpers, vessel geometry |
| `ht` | MIT | heat-exchanger correlations (Bell–Delaware, air coolers, boiling/condensing coefficients) |
| BioSTEAM / Thermosteam | NCSA / MIT | equipment sizing and purchase/installed cost (Seider, Turton correlations, CEPCI), TEA (CAPEX, OPEX, NPV) — server side (needs `numba`, not Pyodide) |
| Cantera | BSD-3 | Gibbs minimisation, detailed kinetics, combustion |
| CoolProp | MIT | high-accuracy pure fluids and refrigerants; tried and not added (D744, `docs/COOLPROP_TRIAL.md`), a reference in tests only |
| Pyomo / IDAES | BSD-3 | equation-oriented optimisation and design specs (later) |
| SciPy | BSD-3 | solvers (in use) |

Not used: `iapws` (GPL-3; `chemicals` already has IAPWS), Reaktoro (LGPL, conda only) unless electrolytes become a goal.

Missing today, grouped: activity models (UNIFAC family), steam tables, three-phase flash and decanter, Gibbs reactor, flowsheet specs (Adjust, Set, design specs, sensitivity), column family (absorber, stripper, extractive, liquid–liquid extraction; partial condenser, side draws, pumparounds, several feeds, condenser/reboiler types; rate-based optional), pressure equipment (expander, polytropic compressor, pipe), equipment sizing and costing, heat integration (pinch), petroleum pseudo-components.

## Education and reach (requested 4 Dec 2026; not scheduled yet)
Main audience: chemical engineering students and their instructors. Positioning and the outreach plan are in `docs/POSITIONING.md`.
- **Show the calculation:** for any unit, a step-by-step view of what the engine solved: the equations (e.g. the flash's Rachford–Rice equation and K-values), the numbers put into them, iterations and the result, with textbook references. Commercial simulators hide this; for students it is the main reason to use ours.
- **Instructor mode:** assignment templates (a flowsheet with some inputs hidden or locked), a target and tolerance per result, and a check that tells a student which results are within tolerance, without revealing the answer.
- **Report export:** PDF and Word report with the flowsheet drawing, stream table, unit results, property method and engine version, ready for a lab or design report.
- **Share by link:** a simulation encoded in a link (or stored file) that opens read-only or as a copy, so students and instructors can exchange work without accounts.
- **First-run tour:** a short guided tour on an example process (components → property method → flowsheet → run → results), skippable, in English and Turkish.
- **Outreach (placeholder):** universities and instructors, a paper or conference talk, GitHub visibility. The maintainer will give the details.
- **Sustainability:** department or university support, GitHub Sponsors, and hosting costs if hosted solving is requested; keep the core usable without a server.

## Professional platform (requested 23 Dec 2026)
Goal: grow from a coursework simulator into a process simulation and engineering design platform, without losing the simple interface. Tasks and their order are in `TASKS.md` (T189–T321).
- **Trust first.** The Validation Center (T315) comes before new equipment: every model is tested against independent literature or simulator values, the errors are published in the app, and each change to the code repeats the check. New models are not finished without a case there.
- **Then the solver:** model comparison, degrees of freedom, convergence diagnostics; later a simultaneous (equation-oriented) solver.
- **Then the breadth:** rate-based columns, piping and pumps, detailed equipment design, dynamics and control, exergy and heat exchanger networks, P&ID and engineering documents, extensions.
- Mechanical design and process safety stay preliminary and educational; results need review against the applicable standards.
- Students remain the first audience, and the core keeps running without a server.

## Autonomous process design (requested 27 Dec 2026)
Long-term goal: a general-purpose simulator that can also propose, calculate and compare processes, and shows the evidence for every answer. Two independent tracks, tasks in `TASKS.md` (*Full vision in two tracks*), no dates.
- **Track 1:** evidence for the user's own flowsheet, steps behind every number, leaving out unsuitable property methods, comparing methods over a whole process, checked advice; more languages last, one after the other.
- **Track 2:** optimisation, distillation sequences beyond three components, process templates, from a goal to a process; the plant in three dimensions last.
- Steps beyond three components start only after a published ranking is reproduced (gate G1). Arbitrary processes from a goal remain research: T1540 ends with a recommendation, not with a promise.
- Unchanged: browser only, no paid service, no score of reliability, no new classroom features, the user decides.

## Phase 2 — after March 2027
User accounts, MCP server (users' own Claude operates the site), process template library, parameter library with provenance, VLE regression wizard, first own engine modules in shadow mode.

## Phase 3+ — later
Equipment design workspace (pumps, piping, NPSH, vessels), then bioprocess and energy cycles. Each workspace owned and validated by volunteers of that discipline.
