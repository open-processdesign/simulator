# Feature gaps against other open simulators

Survey of 23 December 2026, requested by the maintainer. It compares the app on `main` (after PR #121) with free and open-source flowsheet simulators and lists what they have and we do not. Each gap is a task in `TASKS.md` (T140–T159), `blocked` until the maintainer schedules it.

How to read it: our side was checked in the code. The other side comes from each project's own pages or the page linked below, not from running the programs, so check a claim before quoting it in public. No code may be copied from these projects without a licence check (see `AGENTS.md` §5).

## Projects surveyed

| Project | What it is | Licence | Most relevant to us |
|---|---|---|---|
| [Choupo](https://www.choupo.org/) ([code](https://github.com/choupo-admin/choupo)) | Educational simulator, C++ engine compiled to WebAssembly, runs in the browser | GPL-3.0-or-later | **Closest competitor:** same audience and the same "show the calculation" idea; 171 interactive lessons, batch, costing, optimisation, regression |
| [Fluxsheet](https://github.com/almi2000/fluxsheet) | Browser flowsheets on a Python engine (`thermo`, `chemicals`); self-described early prototype | MIT | Undo/redo, copy/paste, auto-layout, phase diagrams, sensitivity charts, calculator blocks, dynamics |
| [DWSIM](https://en.wikipedia.org/wiki/DWSIM) ([news](https://dwsim.org/index.php/whatsnew/)) | Desktop simulator, the widest open feature set | GPL-3.0 | Compound creator, data regression, phase envelope, optimiser, TEA/LCA, many unit operations |
| [COCO](https://en.wikipedia.org/wiki/COCO_simulator) ([course notes](https://www.cocosimulator.org/downloads/FlowsheetingWithCOCOandChemsep_Notes.pdf)) | Free Windows simulator (CAPE-OPEN); not open source | Freeware | Property graphs, plotted parametric studies, information streams |
| [ChemSep LITE](https://skoge.folk.ntnu.no/prost/proceedings/distillation10/DA2010%20Sponsor%20Information/ChemSep/ChemSepLITE6v62/help/chemsep-help.pdf) | Column program shipped with COCO (help file of version 6.62) | Freeware | McCabe–Thiele, residue curves, tray and packing design, nonequilibrium stages |
| [BioSTEAM](https://biosteam.readthedocs.io/en/latest/index.html) ([units](https://biosteam.readthedocs.io/en/latest/API/units/index.html), [facilities](https://biosteam.readthedocs.io/en/latest/API/facilities/index.html)) | Python library, no flowsheet editor | see `ROADMAP.md` | TEA and LCA, utilities plant, heat exchanger network, evaporators, solids, tanks |
| [IDAES](https://idaes-pse.readthedocs.io/en/latest/explanations/concepts.html) ([units](https://idaes-pse.readthedocs.io/en/latest/reference_guides/model_libraries/generic/unit_models/index.html)) | Python equation-oriented optimisation framework | see `ROADMAP.md` | Optimisation, parameter estimation, uncertainty, diagnostics |
| [OpenModelica chemical simulator](https://github.com/FOSSEE/omchemsim) ([GUI report](https://static.fossee.in/fossee/reports-2025/semester_long_internship/OpenModelica_GUI_Report.pdf)) | Modelica library and a GUI from FOSSEE | not checked | Dynamic models; batch rectifier GUI |

Found but not reviewed, because their pages could not be read during the survey: [Rasadarshi](https://github.com/shankarananth/Rasadarshi) (web-based), [tpt-process](https://github.com/tpt-solutions/tpt-process) (Rust, WASM), [NeqSim](https://github.com/equinor/neqsim).

## Already in our engine but not reachable in the app

These look like missing features to a user, and need little new calculation work.

- **Set, Adjust and sensitivity (T114).** The engine solves them and Results shows a table, but there is no editor. A user has to write the `study` block into the file by hand. → T141
- **Petroleum cuts from an assay (T121).** The engine has the method, but the app cannot create cuts. → T159A
- **Mass flow, density, enthalpy, viscosity.** The property methods calculate them, but the stream table shows only temperature, pressure, molar flow, vapour fraction and mole fractions. → T140

Also found: the warning for water with hydrocarbons on the Thermodynamics view (`thermo.suggest.warnings.water_hydrocarbon`) still says that a three-phase flash is not available. It is (T112). → fix with T141

## Gaps, one by one

Priority is for students doing coursework. **1** = met in the first hours of use or in most courses; **2** = common in design, separation and reaction courses; **3** = specialised. Effort is a rough guess: S, M or L.

| Task | What we lack | Who has it | Priority | Effort |
|---|---|---|---|---|
| T140 | Full stream properties; feeds in mass flow and mass fractions | DWSIM, COCO | 1 | S |
| T141 | Editor for Set, Adjust and sensitivity; sensitivity chart and CSV | Fluxsheet, DWSIM, COCO, Choupo | 1 | M |
| T142 | Undo/redo, copy/paste/duplicate, auto-layout | Fluxsheet | 1 | M |
| T143 | Phase diagrams (T-xy, P-xy, x-y, P–T envelope) and property-against-temperature plots | Fluxsheet, DWSIM, COCO | 1 | M |
| T144 | McCabe–Thiele diagram for a solved column | Choupo, ChemSep | 1 | S |
| T145 | Component splitter and yield reactor | Fluxsheet, DWSIM (splitter), IDAES (yield) | 1 | S |
| T146 | Overall mass, component and energy balance check | Choupo, ChemSep (column) | 1 | S |
| T147 | Henry's law for dissolved gases; Wilson model | Choupo; Fluxsheet (Wilson) | 1 | M |
| T148 | Reversible and catalytic rate laws | Choupo (reversible) | 1 | M |
| T149 | User-defined components | DWSIM, BioSTEAM | 2 | M |
| T150 | Fit binary parameters to VLE data | DWSIM, Choupo, Fluxsheet | 2 | M |
| T151 | Batch reactor and batch distillation | Choupo, OpenModelica GUI (rectifier) | 2 | M |
| T152 | Ternary diagrams and residue curve maps | Choupo, ChemSep | 2 | M |
| T153 | Utilities: steam, cooling water and power by temperature level, cost and CO₂ | Choupo, Fluxsheet, BioSTEAM | 2 | M |
| T154 | Purchase costs for vessels, columns, compressors, heaters and reactors; material and pressure factors | BioSTEAM, Choupo, DWSIM | 2 | L |
| T155 | Optimiser and formula (calculator) blocks | DWSIM, Choupo, IDAES; Fluxsheet (formulas) | 2 | M |
| T156 | Tray flooding, packing capacity and pressure drop | ChemSep | 2 | M |
| T157 | Evaporator, single and multiple effect | BioSTEAM; Choupo, Fluxsheet, DWSIM (single) | 2 | M |
| T158 | Guided lessons with a prediction step | Choupo; DWSIM (tutorials) | 2 | L |
| T159 | Specialised group, split into T159A–K below | several | 3 | – |

### Specialised group (T159)

| Task | What we lack | Who has it |
|---|---|---|
| T159A | App screen for petroleum cuts | DWSIM |
| T159B | Solids: crystalliser, filter, dryer, cyclone | Choupo, BioSTEAM, DWSIM (part) |
| T159C | Membranes and adsorption | Choupo, BioSTEAM (adsorption), DWSIM |
| T159D | Fired heater, air cooler, co-current exchanger option | DWSIM (first two); the co-current gap was found in our own code |
| T159E | Storage tanks and relief valve sizing | BioSTEAM (tanks), DWSIM (relief valve) |
| T159F | Dynamic simulation with PID control | Choupo, Fluxsheet, IDAES (dynamic models) |
| T159G | Electrolytes | Choupo, DWSIM |
| T159H | More equations of state (PC-SAFT, Lee–Kesler–Plöcker) | DWSIM, Choupo (PC-SAFT) |
| T159I | Uncertainty analysis and life-cycle assessment | IDAES (uncertainty), BioSTEAM and DWSIM (LCA) |
| T159J | Rate-based (nonequilibrium) columns | ChemSep |
| T159K | Command line and Python package, user-written unit operations | Fluxsheet (command line), DWSIM, BioSTEAM |

Dynamics, electrolytes and petroleum are outside the current student focus unless the maintainer asks for them, so T159A, T159F and T159G stay last. Heat exchanger network synthesis (BioSTEAM) would follow the pinch analysis (T120) and is not proposed yet. CAPE-OPEN needs native Windows components, so it does not fit a browser app.

## Where we are ahead or equal

Worth keeping in view when choosing tasks. Against Fluxsheet's stated roadmap we already have PDF and Word reports, side draws and pumparounds, and film-coefficient exchanger rating. We also have instructor assignments with checked answers, sharing by link without an account, Turkish, pinch analysis, and validation against published plant cases and a second engine. Choupo's page describes a comparable solver log and composite curves, so "shows the calculation" alone no longer sets us apart (`docs/POSITIONING.md`).

## Suggested order

1. T140, T141, T146: mostly existing engine results made visible.
2. T142, T143, T144: what a student notices next to Fluxsheet and Choupo.
3. T145, T147, T148: missing building blocks for common assignments.
4. Priority 2 by course need; T153 before T155, because a cost optimisation needs operating costs.
