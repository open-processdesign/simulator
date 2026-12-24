# TASKS

Status: `todo` · `wip` · `review` · `done` · `blocked`. Tag `[handoff-ok]` = ChatGPT may take it. The maintainer can also assign tasks directly (D037). Active statuses include the assigned agent.
Agents take the **first unblocked `todo`** from top to bottom (see `AGENTS.md`).

Work happens in manual sessions that Berkay starts; there are no scheduled night sessions (D034). No server: the demo runs fully in the browser (D011).

## Maintainer-requested coordination
| ID | Task | Status |
|---|---|---|
| D037 | Document the Claude and ChatGPT handoff workflow. | done (PR #39) |

## M0 — Foundations
| ID | Task | Status |
|---|---|---|
| T00 | Repo, agent rules, roadmap, design system, OPD schema v0.1, adapter interface | done |

## M1 — Working demo (target 15 Dec 2026)
| ID | Task | Depends | Status |
|---|---|---|---|
| T01 | **Web scaffold.** `web/`: Vite + React + TypeScript + Tailwind + shadcn/ui. Load `design/tokens.css`, fonts (Geist, Geist Mono, Source Serif 4, self-hosted). i18next with `web/locales/en.json` + `tr.json`, language switch. App shell: top bar + 5-step workflow nav (Components, Thermodynamics, Flowsheet, Run, Results) with empty pages. Vitest + one smoke test. GitHub Actions CI for web. | – | done |
| T02 | **OPD models.** `engine/opd_engine/models.py`: Pydantic v2 models matching `schema/flowsheet.schema.json`; load/validate `examples/*.opd.json`; pytest; CI job for Python. `[handoff-ok]` | – | done |
| T03 | **Engine runtime spike.** Run `opd_engine` + `thermo` in the browser with Pyodide inside a Web Worker; solve `examples/flash-drum.opd.json` from a test page. Record load time and size. If it fails, fall back to a FastAPI service on a free container host (see D012). | T02 | done |
| T04 | **Reference adapter.** `engine/opd_engine/adapters/reference.py` using MIT `thermo`: Feed, Mixer, Splitter, Heater/Cooler, Valve, Flash (PT and PQ), PR/SRK/ideal. Sequential-modular solve for acyclic flowsheets. Tests vs. textbook flash example (cite source). | T02 | done |
| T05 | **Components + Thermodynamics pages.** Component search/add/remove (`chemicals` database via the engine runtime), thermo package select, binary-parameter source table (database / user / missing → k_ij = 0). | T01, T03 | done |
| T06 | **Flowsheet canvas.** React Flow (`@xyflow/react`, MIT): unit palette by category, drag-drop, connect ports → streams, side panel for unit/stream specs, status dots. State = OPD document. | T01, T02 | done |
| T07 | **Run + Results.** Run button → engine runtime; stream table (T, P, flow, phase fraction, composition), unit results, issue list that highlights the unit/stream on the canvas. | T04, T06 | done |
| T08 | **Recycle loops.** Tear-stream selection + Wegstein / direct substitution in the reference adapter, with convergence report. Cite textbook source. | T04 | done |
| T09 | **More demo units** (reference adapter, from textbooks): Pump, Compressor, Heat exchanger (two-stream, energy balance), Conversion reactor, Shortcut column (Fenske–Underwood–Gilliland). One unit per session if needed. | T04 | done |
| T10 | **Save/load + deploy.** Save/open OPD JSON file, example gallery (flash drum, simple HDA-like loop), disclaimer banner, GitHub Pages deployment via Actions. | T07 | done |
| T11 | **Demo check.** Build one process end-to-end in both languages, fix blockers, update README with link and screenshots. | T08, T09, T10 | done |
| T12 | **NRTL property package (M1 gap).** NRTL activity coefficients in the reference engine (ChemSep NRTL table → user values → missing = ideal with warning); NRTL binary-parameter table in the UI (b_ij, b_ji, α); validation vs. experimental VLE. | T05 | done |
| T13 | **Unit sets.** SI / Metric (°C, bar, kmol/h, kW) / English (°F, psia, lbmol/h, Btu/h) for every input and result in the UI; storage stays SI (D007); choice remembered per browser. | T07 | done |
| T14 | **CSV export.** Stream table and unit results as a CSV file in the current unit set; Excel-friendly in both languages (UTF-8 BOM; Turkish uses `;` and decimal comma). | T13 | done |
| T15 | **Rigorous distillation column (M2).** Equilibrium-stage column (MESH) by the bubble-point method with θ-correction: total condenser, partial reboiler, specs N, feed stage, R, D; any property package; checks vs. MESH residuals and FUG. | T09, T12 | done |
| T16 | **Column stage profiles.** Optional `results.profiles` (axis + series) in the OPD format; the rigorous column stores T, L, V, x, y per stage; Results step shows temperature and composition charts with hover and a table view. | T15 | done |
| T17 | **Kinetic reactors (M2).** CSTR and PFR with power-law kinetics (k₀, Eₐ, orders; gas or liquid concentration basis); isothermal or given duty (adiabatic); PFR length profile; checks vs. analytic first-order conversions and energy balance. | T09, T16 | done |
| T18 | **Equilibrium reactor (M2).** Gas-phase chemical equilibrium with K(T) from formation data (+ fugacity coefficients); one or more reactions; isothermal or adiabatic; checks vs. WGS correlation and equilibrium conditions. | T17 | done |
| T19 | **Docs (M3 start).** CONTRIBUTING, code of conduct, user guide (EN/TR), docs/VALIDATION.md listing every model check with reference and tolerance; README updated. | – | done |
| T20 | **Heat-exchanger rating.** Given UA (or U and area), the exchanger finds its duty from Q = UA·LMTD (counter-current) instead of a fixed outlet; UA option in the side panel. | T09 | done |
| T21 | **UNIQUAC property package.** UNIQUAC liquid (user values → ChemSep UNIQUAC table → missing = ideal with warning), r/q from UNIFAC groups; UI binary table (b_ij, b_ji). | T12 | done |
| T22 | **Zoned heat exchanger.** Equal-duty zones + bubble/dew boundaries; zoned UA, internal pinch and cross; rating on zoned UA; T–Q curves on the Results page. | T20 | done |
| T23 | **Liquid-phase equilibrium reactor.** Activities against the pure liquid; user ln K correlations; phase-mismatch warning; MTBE example. | T18 | done |
| T24 | **Shell-and-tube geometry (Kern).** Optional geometry → area, film coefficients, U, pressure drops. | T22 | done |
| T25 | **Literature validation case 1:** cumene Unit 800 (Turton, CHEMCAD table). | – | done |
| T26 | **Literature validation case 2:** DME Unit 200 (Turton, CHEMCAD table). | – | done |
| T27 | **HDA template from the literature base case** (swap to CHEMCAD numbers when available, Q8). | – | done |
| T28 | **v0.1 release:** demo video, CHANGELOG, final docs check. | T23–T27 | done — tagged `v0.1.0` |
| T29 | **HDA vs. maintainer's CHEMCAD case (Q8).** Rebuild the CHEMCAD flowsheet, test against its stream table; shortcut-column condenser temperature and pressure drop. | T27 | done |
| T31 | **HDA: one reactor as in the design drawing;** CHEMCAD dialog values (recording) into the validation. | T29 | done |
| T30 | **v0.1.1:** user guide for the new column options, versions, CHANGELOG, tag; delete merged `agent/*` branches. | T29 | done |

## DWSIM reference validation (GitHub Actions)
| ID | Task | Depends | Status |
|---|---|---|---|
| T90 | **DWSIM MCP Server spike.** Owner: Claude. Run the DWSIM 10 MCP Server (headless, GPL-3, multi-arch Docker image) unmodified on the host (Oracle Always Free A1 first, D036), pinned version; solve `examples/flash-drum.opd.json` through it from a script and compare with `reference`. Record version, memory use and solve time in DECISIONS.md. Server files: `deploy/dwsim-mcp/`; check: `engine/scripts/dwsim_smoke.py`. | – | done — runs on a GitHub runner (`dwsim-smoke` workflow, D039); available in CI without a permanent host |
| T91 | **DWSIM adapter, part 1.** Owner: Claude. OPD → DWSIM MCP calls for acyclic flowsheets (feed, product, mixer, splitter, heater, valve, flash, pump; PR/SRK), results mapped back, shadow comparison in `dwsim-smoke` (D040). | T90 | done |
| T92A | **DWSIM shadow validation baseline.** Owner: ChatGPT. Record the observed differences and fail the comparison when either solver fails. | T91 | done (ChatGPT, PR #56, reviewed by Claude) |
| T92B | **DWSIM compressor.** Add pressure specifications and efficiency, map power back to OPD results, and shadow-compare a gas compression case. | T92A | done (ChatGPT, PR #57, reviewed by Claude) |
| T92C | **DWSIM material recycle loops.** Use the existing tear-stream plan to insert native DWSIM recycle units and shadow-compare a mixer–splitter loop. | T92B | done (ChatGPT, PR #58, reviewed by Claude) |
| T92D | **DWSIM heat exchanger, specified duty.** Map the two sides, duty and pressure drops, and shadow-compare the outlet states and balance. | T92C | done (ChatGPT, PR #59, reviewed by Claude) |
| T92E | **DWSIM heat exchanger, outlet temperature.** Support a specified hot or cold outlet temperature and check both modes on DWSIM. | T92D | done (ChatGPT, PR #60, reviewed by Claude) |
| T92F | **DWSIM heat exchanger, specified UA.** Solve both outlet temperatures and duty from a specified overall conductance. | T92E | done (ChatGPT, PR #61, reviewed by Claude) |
| T92G | **DWSIM heat exchanger, specified U and area.** Accept both inputs together, validate them, and compare with direct UA and the reference engine. | T92F | done (ChatGPT, PR #62, reviewed by Claude) |
| T92H | **DWSIM property packages.** Map IDEAL, NRTL and UNIQUAC and shadow-compare flash cases. | T92G | done (ChatGPT, PR #63, reviewed by Claude) |
| T92J | **DWSIM flash specifications.** Map a specified duty or molar vapour fraction, plus temperature with pressure drop. Verify the imposed conditions and molar balance in the shadow runner. | T92H | done (ChatGPT, PR #68, reviewed by Claude) |
| T92K | **DWSIM fixed-conversion reactor.** Map adiabatic and specified-temperature modes using an ordered reaction set, and recombine the native vapour and liquid products into the OPD outlet. Check component balances against the solved streams. | T92H | done (ChatGPT, PR #69, reviewed by Claude) |
| T92L | **DWSIM conversion reactor with specified duty.** Apply the signed heat duty once to the combined products and verify both heating and cooling with sequential reactions. | T92K | done (ChatGPT, PR #70, reviewed by Claude) |
| T92M | **DWSIM gas-phase equilibrium reactor.** Map a single formation-data reaction at a specified temperature and verify the water-gas shift equilibrium. | T92L | done (ChatGPT, PR #71, reviewed by Claude) |
| T92N | **DWSIM adiabatic gas-phase equilibrium reactor.** Support a single formation-data reaction with zero heat duty and validate the solved water-gas shift outlet. | T92M | done (ChatGPT, PR #72, reviewed by Claude) |
| T92O | **DWSIM gas-phase equilibrium with specified duty.** Supply signed native heat input and verify the coupled equilibrium and energy balance for heating and cooling. | T92N | done (ChatGPT, PR #73, reviewed by Claude) |
| T92P | **DWSIM gas equilibrium correlations.** Translate numeric OPD `ln_k` coefficients and reconcile gas standard pressures. Verify a reaction with a nonzero change in gas moles. | T92O | done (ChatGPT, PR #74, reviewed by Claude) |
| T92Q | **DWSIM Gibbs reactor.** Map fixed-temperature gas-phase Gibbs minimization and shadow-check elemental balances and duty. | T92P, T113 | done (ChatGPT, PR #100, reviewed by Claude) |
| T92S | **DWSIM custom binary-parameter validation.** Reject unsupported overrides before solving so CI comparisons use equivalent inputs. | T92H | done (ChatGPT, PR #118, reviewed by Claude; D065) |

## Design guidance (see ROADMAP; status `blocked` until the maintainer schedules it — do not start)
| ID | Task | Depends | Status |
|---|---|---|---|
| T100 | **Unit input hints.** Per unit type: which spec combinations define it, typical ranges, common mistakes; shown in the side panel (EN/TR), with sources. | – | done (Claude, maintainer-approved 6 Dec 2026) |
| T101 | **Property-method suggestion.** Rule-based suggestion from component families and conditions, with the reason and a link to the user guide; never changes the choice by itself. | – | done (Claude, maintainer-approved 6 Dec 2026) |
| T103 | **Equipment symbols.** Own SVG set in ISO 10628 / P&ID shapes for every unit type; design tokens from `docs/DESIGN_SYSTEM.md` (soft-black strokes, orange selection, status dot); ports at physical positions; light and dark themes. No copied artwork from other products. | – | done (Claude, PR #65) |
| T103b | **Equipment symbol variants.** Variants per type once the units have the options (total/partial condenser, kettle/thermosiphon reboiler, column with condenser and reboiler drawn, fired heater vs. utility heater). | T103 | done for the options that exist: columns with condenser and reboiler, partial condenser, thermosiphon reboiler (ChatGPT, PR #105, reviewed by Claude), cooler; fired heater waits for a fired-heater unit option |
| T104 | **Canvas-first layout.** Open on the flowsheet canvas; steps (components, thermo, run, results, files) in the top bar; unit specs in a right-side panel or a pop-up at the unit (choose with a mock-up); keep keyboard access and EN/TR. | – | done (Claude, PR #66) |
| T102 | **Suggested design goals.** A gallery of design goals that open validated templates (HDA, cumene, DME, binary distillation) with the goal, key specs and checks. | T100 | done (Claude, maintainer-approved 6 Dec 2026) |

## Calculation coverage (T110–T121 assigned to ChatGPT by the maintainer)
| ID | Task | Depends | Status |
|---|---|---|---|
| T110 | **UNIFAC family.** UNIFAC, Dortmund UNIFAC and PSRK from `thermo` (MIT) as property methods; group assignment from the database; validation vs. VLE data. | – | done (ChatGPT, PR #78, reviewed by Claude): UNIFAC and Dortmund UNIFAC; PSRK moved to T110b |
| T111 | **Steam tables.** IAPWS-97 water/steam package from `chemicals` (MIT) for utilities and pure-water streams. | – | done (ChatGPT, PR #80, reviewed by Claude) |
| T112 | **Three-phase flash and decanter.** VLLE flash from `thermo`; `decanter` and three-outlet flash units; validation vs. LLE data. | T110 | done (ChatGPT, PR #82, reviewed by Claude) |
| T113 | **Gibbs reactor.** Equilibrium by Gibbs minimisation without stoichiometry (Cantera, BSD-3, or own from textbook). | – | done (ChatGPT, PR #84, reviewed by Claude) |
| T114 | **Flowsheet specs.** Adjust (vary X to meet Y), Set, design specs, sensitivity tables; solved in the sequential loop. | – | done (ChatGPT, PR #86, reviewed by Claude) |
| T115 | **Column family 1.** Partial and total condensers with options, several feeds, side draws, pumparounds, reboiler types; specs on purity or recovery. | T114 | done (ChatGPT, T115A–F, reviewed by Claude) |
| T115A | **Partial condenser.** Model an equilibrium vapour distillate and liquid reflux in the rigorous column. | – | done (ChatGPT, PR #96, reviewed by Claude) |
| T115B | **Multiple feeds.** Accept feeds on independently specified stages of the rigorous column. | T115A | done (ChatGPT, PR #97, reviewed by Claude) |
| T115C | **Side draws.** Support specified liquid and vapour withdrawals on interior column stages. | T115B | done (ChatGPT, PR #98, reviewed by Claude) |
| T115D | **Pumparounds.** Verify a controlled liquid side draw, cooler, and return to a separately specified interior stage. | T115C | done (ChatGPT, PR #101, reviewed by Claude) |
| T115E | **Reboiler types.** Add reboiler options with explicit equilibrium and hydraulic assumptions. | T115D | done (ChatGPT, PR #102, reviewed by Claude) |
| T115F | **Column purity and recovery specs.** Solve a selected column operating variable against a component purity or recovery target. | T115E | done (ChatGPT, PR #103, reviewed by Claude) |
| T116 | **Column family 2.** Absorber, stripper, extractive distillation, liquid–liquid extraction column; rate-based model optional later. | T112, T115 | done (ChatGPT, PRs #106–#108, reviewed by Claude) |
| T116A | **Isothermal absorber and stripper.** Countercurrent equilibrium stages with separate gas and liquid feeds and products. Report the heat to maintain the common stage temperature. | T112, T115 | done (ChatGPT, PR #106, reviewed by Claude) |
| T116B | **Extractive distillation.** Verify a solvent-fed rigorous distillation column with an independent separation benchmark. | T116A | done (ChatGPT, PR #107, reviewed by Claude) |
| T116C | **Liquid–liquid extraction column.** Solve countercurrent stages with two distinct liquid phases. | T112, T116B | done (ChatGPT, PR #108, reviewed by Claude) |
| T117 | **Pressure equipment.** Expander, polytropic compressor, multistage compressor with intercooling, pipe segment with `fluids` (MIT) pressure drop. | – | done (ChatGPT, PR #89, reviewed by Claude) |
| T118 | **Equipment sizing.** Vessels, columns (diameter, height, trays/packing), exchangers (area, Bell–Delaware with `ht`), pumps/compressors, valves (`fluids` IEC 60534). | T115 | done — preliminary sizing (PRs #109, #111–#114) |
| T119 | **Browser costing and economics.** CEPCI scaling, installation factor, CAPEX, annual OPEX and revenue, NPV, and Turton purchase-cost correlations for centrifugal pumps and fixed-tube-sheet exchangers. Broader equipment correlations and material/pressure adjustments are future scope. | T118 | done for this scope (PRs #115–#116) |
| T120 | **Heat integration.** Pinch analysis and composite curves from the flowsheet's heat duties. | – | done (ChatGPT, PR #85, reviewed by Claude) |
| T121 | **Petroleum fractions.** Pseudo-components from assay curves (TBP/ASTM D86). | – | done (ChatGPT, PR #93, reviewed by Claude) |

## Education and reach (see ROADMAP; status `blocked` until the maintainer schedules it — do not start)
| ID | Task | Depends | Status |
|---|---|---|---|
| T130 | **Show the calculation.** Engine records a solution trace per unit (equations, inputs, iterations, result, reference); Results step shows it step by step (EN/TR). Start with flash, heater, mixer, splitter. | – | done (Claude, maintainer-approved 6 Dec 2026) |
| T131 | **Instructor mode.** Assignment file: hidden/locked inputs, target results with tolerances; student view checks results within tolerance without showing the answer. | T133 | done (Claude, maintainer-approved 6 Dec 2026) |
| T137 | **Flash drum classroom assignment.** Publish a student OPD file and verify the answer against the browser engine's reference solver. | T131 | done (PR #119) |
| T138 | **Classroom file import regression.** Exercise the published assignment through the ordinary Open file and Results workflow. | T137 | done (ChatGPT, PR #120, reviewed by Claude) |
| T132 | **Report export.** PDF and Word report: flowsheet image, stream table, unit results, property method, engine and version, issues. | – | done (Claude, maintainer-approved 6 Dec 2026) |
| T133 | **Share by link.** Compressed OPD document in the URL (small cases) or a stored file; opens read-only or as a copy; no accounts. | – | done (Claude, maintainer-approved 6 Dec 2026) |
| T134 | **First-run tour.** Guided tour on an example process, skippable, remembered per browser, EN/TR. | T104 | done (Claude, maintainer-approved 6 Dec 2026) |
| T135 | **Outreach plan.** Fill `docs/POSITIONING.md` with the maintainer's plan (universities, instructors, paper/conference, GitHub). | – | done (maintainer-requested 4 Dec 2026) |
| T136 | **Sustainability.** GitHub Sponsors page, a note for department support, host cost estimate; core stays serverless. | – | done (Claude, docs; the Sponsors profile itself needs the maintainer, see `docs/SUSTAINABILITY.md`) |

## Gaps against other open simulators (survey: `docs/COMPETITOR_GAPS.md`; approved by the maintainer 23 Dec 2026: software work may start; changes to the look need his approval first)
Visual redesign tasks are kept separately, from T160.

### Priority 1 — everyday coursework
| ID | Task | Depends | Status |
|---|---|---|---|
| T140 | **Full stream properties.** Split into T140A and T140B. | – | done |
| T140A | **Stream property results.** Mass and volumetric flow, mass fractions, molar mass, density, enthalpy, entropy, heat capacity and viscosity from the engine, in Results, CSV and the report. | – | done (Claude) |
| T140B | **Mass-basis feeds.** Enter mass flow and mass fractions in the feed panel; choose which stream table rows to show. After the T161–T165 workspace redesign, which changes the same panel. | T140A | done |
| T141 | **Study editor.** Set up Set, Adjust and sensitivity (T114) in the app instead of the file; sensitivity chart and CSV export. Also correct the outdated three-phase flash warning on the Thermodynamics view. | T114 | done (2026-12-23) |
| T142 | **Canvas editing.** Split into T142A and T142B. | T104 | wip (Claude) |
| T142A | **Undo, redo, copy, paste, duplicate** with the usual shortcuts; Ctrl+click selects several units. | T104 | done (Claude) |
| T142B | **Buttons and automatic layout.** The same commands in the command bar and an automatic layout. Visible change, so it needs the maintainer's approval. | T142A | done with T170; layout from PR #147 |
| T143 | **Phase diagrams.** Split into T143A and T143B. | – | done (2026-12-23) |
| T143A | **Diagram calculations.** T-x-y, P-x-y with azeotropes, P–T envelope with the critical point, and pure-component properties against temperature, as an engine call. | – | done (Claude) |
| T143B | **Diagram view.** Plots, table view and CSV export in the app. New view, so it needs the maintainer's approval. | T143A | done (2026-12-23) |
| T144 | **McCabe–Thiele view.** Split into T144A and T144B. | T143 | done (2026-12-23) |
| T144A | **Construction in the engine.** Equilibrium curve, operating lines, q-line, stages, minimum reflux and minimum stages for a solved binary column. | T143A | done (Claude) |
| T144B | **McCabe–Thiele plot in the app.** Together with T143B; needs the maintainer's approval. | T143B, T144A | done (2026-12-23) |
| T145 | **Component splitter and yield reactor.** Split into T145A and T145B. | – | done |
| T145A | **Engine models.** Splitter by component recovery; reactor by specified mass yields with an elemental balance check. | – | done (Claude) |
| T145B | **App support.** Palette entries, symbols, and the recovery and yield tables in the side panel. After the workspace redesign; the look needs the maintainer's approval. | T145A | done |
| T146 | **Balance check.** Overall mass, component and energy balance of the flowsheet and of each unit, with the closure error, in Results and the report. | – | done (Claude) |
| T147 | **Henry's law and Wilson.** Split into T147A and T147B. | – | done |
| T147A | **Wilson and Henry's law in the engine.** Wilson as a property method; dissolved gases with NRTL and Wilson. Checked against azeotropes and published solubilities. | – | done (Claude) |
| T147B | **Henry components in the app.** Choose the dissolved gases and see their constants on the Thermodynamics view; suggest NRTL with Henry's law for polar liquids with light gases (D048). New panel, so it needs the maintainer's approval. | T147A | done |
| T148 | **More rate laws.** Split into T148A and T148B. | T17 | done |
| T148A | **Rate laws in the engine.** Reversible reactions (own reverse rate or thermodynamic K), Langmuir–Hinshelwood terms, partial pressures and rates per catalyst mass in the CSTR and PFR. | T17 | done (Claude) |
| T148B | **Rate-law editor.** The same options in the side panel. After the workspace redesign; the look needs the maintainer's approval. | T148A | done |

### Priority 2 — design, separation and reaction courses
| ID | Task | Depends | Status |
|---|---|---|---|
| T149 | **User-defined components.** Split into T149A and T149B. | – | done |
| T149A | **User components in the engine.** Entered constants, heat capacity and Antoine equation; missing values from Joback groups or correlations, each with its source. | – | done (Claude) |
| T149B | **Component form.** Enter the constants or pick groups in the app and see the source of every value. New form, so it needs the maintainer's approval. | T149A | done |
| T150 | **VLE regression.** Split into T150A and T150B. | T143 | done (2026-12-23) |
| T150A | **Fit in the engine.** NRTL, Wilson, UNIQUAC or k_ij parameters from T-P-x-(y) data, with standard errors and deviations per point. | T143A | done (Claude) |
| T150B | **Regression view.** Enter or paste data, see the fit plotted and save the parameters with source `regression`. New view, so it needs the maintainer's approval. | T143B, T150A | done (2026-12-23) |
| T151 | **Batch units.** Split into T151A and T151B. | – | done (2026-12-23) |
| T151A | **Batch calculations.** Batch reactor (isothermal or with a duty, constant volume or pressure) and simple batch distillation, as an engine call. A batch rectifier can follow later. | T148A | done (Claude) |
| T151B | **Batch view.** Inputs and time profiles in the app. New view, so it needs the maintainer's approval. | T143B, T151A | done (2026-12-23) |
| T152 | **Ternary diagrams.** Split into T152A–T152D. | T143 | done (2026-12-23) |
| T152A | **Ternary calculations.** Liquid–liquid tie lines with plait point, countercurrent extraction stages, residue curves with azeotropes and distillation boundaries, as engine calls. | T143A | done (Claude) |
| T152B | **Ternary view.** Triangle in the app. New view, so it needs the maintainer's approval. | T143B, T152A | done (2026-12-23) |
| T152C | **Heteroazeotropes.** Residue curves with two boiling liquids (e.g. water–ethanol–benzene). | T152A | done (Claude) |
| T152D | **UNIQUAC database pairs.** r and q of the C2–C4 alkanols now match the ones the shipped parameters were fitted with; pairs whose UNIQUAC and NRTL parameters still disagree carry a warning. | – | done (Claude) |
| T153 | **Utilities.** Split into T153A and T153B. | – | done (2026-12-23) |
| T153A | **Utility calculation.** Steam, fired heat, cooling water, refrigeration and electricity for the unit duties by temperature level; consumption, annual cost and CO₂ with editable prices and factors, as an engine call. | – | done (Claude) |
| T153B | **Utility table in the app.** Results section with editable prices. New section, so it needs the maintainer's approval. | T153A | done (2026-12-23) |
| T154 | **More equipment costs.** Split into T154A and T154B. | T118, T119 | done (2026-12-23) |
| T154A | **Cost calculation.** Pumps, compressors with drives, expanders, exchangers, fired heaters, vessels, columns with trays or packing, and reactors, with material and pressure factors, bare module, total module and grassroots cost, as an engine call. | T153A | done (Claude) |
| T154B | **Cost table in the app.** Replace the two correlations of T119 with the engine's estimate. Changes the economics section, so it needs the maintainer's approval. | T153B, T154A | done (2026-12-23) |
| T155 | **Optimiser and formulas.** Split into T155A and T155B. | T141 | done (2026-12-23) |
| T155A | **Optimiser and formula calculation.** Minimise or maximise a result, formula, or total cost over up to five inputs with bounds and constraints; formulas that calculate an input or an indicator. In the study block of the file. | T114, T153A, T154A | done (Claude) |
| T155B | **Optimiser and formulas in the app.** Part of the study editor. New form, so it needs the maintainer's approval. | T141, T155A | done (2026-12-23) |
| T156 | **Column hydraulics.** Split into T156A and T156B. | T118 | done (2026-12-23) |
| T156A | **Hydraulics calculation.** Sieve tray flooding, weeping, pressure drop and downcomer backup; packing flooding and pressure drop, for each solved stage; diameter from a flooding target. | T118 | done (Claude) |
| T156B | **Hydraulics in the app.** New view, so it needs the maintainer's approval. | T156A | done (2026-12-23) |
| T157 | **Evaporators.** Split into T157A and T157B. | – | done (2026-12-23) |
| T157A | **Evaporator calculation.** One to ten effects, forward or backward feed, boiling-point rise; area for a product or product for an area; steam economy. | – | done (Claude) |
| T157B | **Evaporators in the app.** New view, so it needs the maintainer's approval. | T157A | done (2026-12-23) |
| T158 | **Guided lessons.** Split into T158A and T158B. | T131, T134 | done (2026-12-23) |
| T158A | **Lesson files.** Six lessons on the example files (EN/TR): predict, run, compare, explain; every answer is checked against the engine in the tests. | T131, T134 | done (Claude) |
| T158B | **Lessons in the app.** Lesson card and list. New view, so it needs the maintainer's approval. | T158A | done (2026-12-23) |

### Priority 3 — specialised (split before starting)
| ID | Task | Depends | Status |
|---|---|---|---|
| T159A | **Petroleum cuts in the app.** Assay entry screen for the T121 method. | T121 | done |
| T159B | **Solids tools.** Crystalliser, filter, dryer and cyclone as tools of the Analysis view. | – | done |
| T159B2 | **Solid phase in the format.** Solids in streams, so that these units can stand in a flowsheet. Format decision and engine: ChatGPT. Drawings and input screens: Claude, after that (look approval). | T159B | in progress (engine part 1 done 2026-12-24); screens done; remaining (ChatGPT): crystalliser, dryer, cyclone. Inert recycles in #273 |
| T159C | **Membranes and adsorption.** Gas permeation module and fixed-bed breakthrough as tools of the Analysis view. Reverse osmosis and regeneration are not included. | – | done |
| T159D | **More heat equipment.** Air cooler and fired heater as tools of the Analysis view; co-current flow in the heat exchanger (`options.flow`). | – | done |
| T159D2 | **Flow direction in the app.** A choice for `options.flow` in the exchanger's properties; its look needs Berkay's approval. | T159D | done |
| T159E | **Storage tanks and relief valve sizing.** Two tools of the Analysis view; the roof and orifice are chosen by rule. | T118 | done |
| T159F | **PID control loop.** Tuning rules, stability margins and the step response as a tool of the Analysis view. | T151 | done |
| T159F2 | **Dynamic flowsheet.** Response over time with hold-up in streams and PI controllers, in the Analysis view. Hold-up inside units (levels, trays) is not modelled. | T159F | done |
| T159G | **Electrolytes.** Now T187. | T147 | moved |
| T159H | **More equations of state.** PC-SAFT is now T188. Lee–Kesler–Plöcker stays here. | – | done (engine; ChatGPT, #275; screen open) |
| T159I | **Uncertainty and life-cycle assessment.** Split into T159I1 and T159I2. | T153, T155 | done |
| T159I1 | **Uncertainty.** Monte Carlo with Latin hypercube sampling and rank correlation, in the Analysis view. | T155 | done |
| T159I2 | **Carbon footprint.** Greenhouse gases of a solved flowsheet, cradle to gate, per kilogram of product. Footprints of the feeds are entered; other impact categories need inventory data. | T153 | done |
| T159J | **Packed height from mass transfer.** HETP of every stage of a solved column from film coefficients, in the hydraulics tool. | T156A | done |
| T159J2 | **Rate-based column solver** with film equations instead of ideal stages, for packed distillation columns with one feed. | T159J | done |
| T159K | **Command line and Python package,** user-written unit operations. Split into T159K1 and T159K2. | – | done |
| T159K1 | **Command line.** `opd solve` and `opd check`, and installation with pip from the repository. | – | done |
| T159K2 | **User-written unit operations.** Python and the command line only: code in a shared file must not run in someone's browser without a decision on safety. | T159K1 | done |

## M2 / M3 — later (to be detailed after the demo)
- Done in M2: rigorous column (T14), kinetic reactors (T17), equilibrium reactor (T18), HX rating (T20), unit sets, CSV export, docs (T19), UNIQUAC (T21), zoned HX (T22).
- Validation: HDA vs. CHEMCAD done (T29); cumene and DME done (T25, T26). HDA columns stay FUG shortcut columns (Q9 closed: CHEMCAD column specs not available).
- Demo video.

## Workspace redesign (maintainer-requested 23 Dec 2026; study: `docs/UI_STUDY.md`)
Layout patterns of commercial simulators in our own design system and artwork. One PR per task.

| ID | Task | Depends | Status |
|---|---|---|---|
| T160 | **Study.** How CHEMCAD, Aspen Plus, HYSYS, DWSIM and ProMax lay out their workspace; gaps in our app; tasks T161–T168. | – | done (Claude) |
| T161 | **Command bar and status bar.** Soft-black title bar with the views; a command bar with grouped tools (Run, next missing input, canvas display, reports); a status bar with engine, run state, missing inputs and property method. Run keeps the flowsheet open. | T160 | done (Claude), PR #124 |
| T162 | **Left panel.** Unit palette as searchable tiles with larger symbols; an Explorer tab with components, property method, units and streams with their status. | T161 | done (Claude), PR #124 |
| T163 | **Bottom panel.** Tabs for streams, units and messages; can be closed and resized. | T161 | done (Claude), PR #124 |
| T164 | **Values on the flowsheet.** Stream numbers in tags; temperature, pressure, flow and vapour fraction shown beside them on request; title block with a phase legend. | T161 | done (Claude), PR #124 |
| T165 | **Unit panel with results.** Inputs and Results tabs for the selected unit or stream, with the equipment symbol in the header. | T161 | done (Claude), PR #124 |
| T166 | **Results view.** Section list (summary, streams, units, profiles, heat integration, economics, calculation), messages no longer first. | T163 | done (Claude) |
| T167 | **New 2D equipment symbols.** Redraw all symbols: simplified, better looking, one stroke system, own artwork; ports keep their names. A drawing per equipment subtype, drawing styles, colours the user can change. | – | done (Claude), PR #124 |
| T168 | **3D-looking equipment pictures.** Own renders of the real equipment, shown as 2D images in the unit panel. | T165, T167 | done (Claude) |
| T169 | **Right-click menus and settings window.** Menus on units, streams and the empty flowsheet, with adding a connected unit or one inside a stream; double click opens a settings window that starts on what is special to the equipment. | T165 | done (Claude), PR #151 |
| T170 | **Layout after CHEMCAD and Aspen Plus.** Quick access and ribbon tabs, explorer with the views in every view, palette and properties on the right. Built on PR #147. | T169 | done (Claude), PR #151 |
| T171 | **Process tabs.** Several processes open at once, each with its own history and results; example library; drafts restored after a reload. From PR #147. | T170 | done (ChatGPT, Claude), PR #154 |
| T172 | **Phone and tablet layout.** Views and tools at the foot of a phone, tools for a tapped unit, settings on the full screen, larger targets on touch screens. | T170 | done (Claude, #207) |
| T173 | **Offline use.** Installable app; the app, the engine and its compiled Python are kept on the device. | T172 | done (Claude, #207) |

## Thermodynamic databases and models (maintainer-requested 23 Dec 2026)
Open data only: every table states its source and licence. New panels need the maintainer's approval of the look.

| ID | Task | Depends | Status |
|---|---|---|---|
| T180 | **k_ij of SRK and Peng–Robinson.** SRK database, more Peng–Robinson pairs, wrong entries replaced, source of each value shown. | – | done (Claude) |
| T181 | **NRTL, Wilson and UNIQUAC gaps.** More pairs, each with its source; estimates clearly marked. | T180 | done (Claude) |
| T182 | **Data files for the regression.** Read measured data from CSV files and check their consistency. The view exists (T150B). | T150B | done (Claude) |
| T183 | **Henry constants 2023.** Sander's 2023 compilation; the panel is T147B. | T147A | done (Claude) |
| T184 | **Formation data.** Missing enthalpies and Gibbs energies of formation, measured or estimated, with their source. | – | done (Claude) |
| T185 | **UNIFAC gaps.** Missing groups of components and missing interactions between groups, original and Dortmund. | – | done (Claude) |
| T186 | **Property correlations.** Equations of the DIPPR type for vapour pressure, heat capacity, density, viscosity and the rest, from open tables or entered. | T149A | done (Claude) |
| T187 | **Electrolytes.** Ion database and an activity model for salt solutions (was T159G): pH, solubility, cooling, evaporation. | – | done (Claude) |
| T187B | **Electrolytes on the flowsheet.** A property method for streams with dissolved salts and solids (evaporators, crystallisers). | T187, T159B2 | done (engine; ChatGPT, #274; screen open) |
| T188 | **PC-SAFT and CPA** with their parameter tables (was T159H). | T180 | done (Claude, PR #183; D145) |

## Engineering platform backlog (maintainer-requested 23 Dec 2026, T189–T321)

The maintainer's plan for a professional process simulation and design platform, recorded by ChatGPT (PR #171) and checked against the code by Claude. IDs T189–T285 are his; T286–T321 number his unnumbered items.

- **linked**: tracked under the task named beside it; do not start it here. **done**: existed already under that task.
- Rules for all rows: data needs a source, licence, units and validity range, and says if it is measured or estimated. New models come with a benchmark case (T315). Changes to the look need the maintainer's approval, except tools in the existing Analysis layout.
- Mechanical design and safety rows (T218, T261–T270) are for preliminary design and teaching. The app must say that they do not replace a review against the applicable standards.
- Since 23 Dec 2026 (maintainer): ChatGPT writes the engine side of this backlog, Claude the interface. Rows marked `todo (ChatGPT)` are engine work; rows marked `todo` are interface work for Claude.

Order of work:

| Step | Work | Tasks |
|---|---|---|
| 1 | Electrolytes, PC-SAFT and CPA | T187, T188 (thermodynamics thread) |
| 2 | Validation Center and data quality | T315, T314 |
| 3 | Property model comparison | T199 (T313) |
| 4 | Degrees of freedom and convergence diagnostics | T291, T296, T290 |
| 5 | Rate-based columns | T159J2 |
| 6 | Piping and pump networks | T302, T303, T200, T201, T204–T206 |
| 7 | Detailed equipment design | T208–T219 |
| 8 | Dynamics and control | T159F2, T232–T239 |
| 9 | Energy integration and exergy | T251–T256 |
| 10 | P&ID and engineering documents | T271–T285 |
| 11 | Equation-oriented solver | T286–T289 |
| 12 | Extensions and assistant | T319, T318 |

The maintainer put the model comparison before the Validation Center in his list and named the Validation Center as his main recommendation; it goes first because the comparison needs its reference values.

### Thermodynamics and physical properties

| ID | Scope | Depends on / tracked under | Status |
|---|---|---|---|
| T189 | PRSV with compound-specific parameters and saturation checks. | – | done (engine and vapour pressure screen; 2026-12-24; choice on the flowsheet open) |
| T190 | GERG-2008 natural gas mixture properties and reference cases. | – | done (engine 2026-12-24; screen, Claude, 2026-12-24) |
| T191 | Hayden–O’Connell vapour association for polar systems. | – | done (engine; ChatGPT, #276; screen open) |
| T192 | PSRK mixture fugacity derivatives and independent VLE validation. | T110b | blocked |
| T193 | Lee–Kesler–Plöcker mixture model. | T159H | linked |
| T194 | Solid–liquid equilibria and solubility curves of molecular solids (salts are in T187). | T187, T311 | done (engine 2026-12-24; screen, Claude, 2026-12-24) |
| T195 | Gas hydrate equilibrium boundary and validity limits. | – | done (engine; ChatGPT, #277; screen open) |
| T196 | Extend the P–T envelope (T143A already has the critical point, cricondentherm and cricondenbar) to critical loci, quality lines and branch tracking. | T143 | done (engine 2026-12-24; screen, Claude, 2026-12-24) |
| T197 | Electrolyte NRTL and extensions with speciation benchmarks. The Pitzer model itself is T187. | T187 | done (engine; 2026-12-24; speciation with this model open) |
| T198 | Binary diffusion coefficients with units and applicability ranges. Correlations only; measured data stay with T309. | T309 | done (Claude; D214) |
| T199 | Compare property models on the same inputs with phase and duty differences. | T180, T181 | done (Claude) |

### Equipment and mechanical design

| ID | Scope | Depends on / tracked under | Status |
|---|---|---|---|
| T200 | Import pump head, efficiency and NPSH curves. | T300 | done (Claude; D147). Curves are entered or read from a CSV file; a reference set of curves waits for T300. |
| T201 | Find pump and system curve intersections. | T200 | done (Claude; D147) |
| T202 | Compressor performance maps with corrected flow and speed. | T301 | done (Claude; D240). Maps are entered or read from a CSV file; a reference set of maps waits for T301. |
| T203 | Display surge and choke boundaries within map limits. | T202 | done (Claude; D240) |
| T204 | Two-phase pipe pressure loss and flow regime. The pipe unit is single-phase liquid today (T117). | T117 | done (Claude; D146) |
| T205 | Solve connected pipe networks with pressure and flow constraints. | – | done (Claude; D148) |
| T206 | Fitting losses for elbows, valves and connectors. | T303 | done (Claude; D146) |
| T207 | Economic pipe diameter selection with energy and capital costs. | T205 | done (Claude; D148) |
| T208 | Extend shell-and-tube design. Kern (T24) and film corrections for the ideal tube bank (T118) exist; add leakage and bypass details and vibration checks. | T24, T118 | done (Claude; D210) |
| T209 | Plate heat exchanger sizing and pressure loss. | – | done (Claude; D151) |
| T210 | Bring the air cooler of the Analysis view into the flowsheet as a unit. | T159D | done |
| T211 | Detailed tray geometry. Flooding, weeping, pressure drop and downcomer backup exist (T156). | T156 | done (Claude; D157) |
| T212 | Packing constants chosen from a database instead of entered; hydraulics and mass-transfer height exist (T156, T159J). | T299 | done (engine; ChatGPT, #279; screen open) |
| T213 | Rate-based distillation and absorption. | T159J2 | linked |
| T214 | Agitator power and motor sizing. | – | done (ChatGPT, Claude; engine and screen, 2026-12-24) |
| T215 | Vacuum systems and ejector performance. Steam jet ejectors left out: they need vendor or HEI performance data. | – | done (Claude; D211) |
| T216 | Cooling tower heat and water balances. | – | done (Claude; D152) |
| T217 | Multiple-effect evaporators, one to ten effects, forward or backward feed. Vapour recompression would be a new task. | T157 | done |
| T218 | Preliminary pressure vessel mechanical sizing with independent review. | – | done (Claude; D153) |
| T219 | Generate equipment datasheets with assumptions and units. | – | done (Claude; D154) |

### Reactions and reactors

| ID | Scope | Depends on / tracked under | Status |
|---|---|---|---|
| T220 | Searchable reaction kinetic data and applicability ranges. | T297 | in progress (engine; first records) |
| T221 | Langmuir–Hinshelwood rate laws (done in T148). What is left, benchmark parameter sets, is part of T220. | T148 | done |
| T222 | Eley–Rideal kinetics with unit checks. | T148 | done (engine; 2026-12-24) |
| T223 | Catalyst activity decay over time. Decay laws only; catalyst data stay with T298. | T298 | done (Claude; D215) |
| T224 | Detailed packed-bed model including pressure loss and heat transfer. | – | done (ChatGPT, Claude; engine and screen, 2026-12-24) |
| T225 | Fluidised-bed reactor model. | – | done (ChatGPT, Claude; engine and screen, 2026-12-24) |
| T226 | Trickle-bed reactor with phase transfer. | – | done (ChatGPT, Claude; engine and screen, 2026-12-24) |
| T227 | Reactive distillation with coupled phase and reaction equilibrium. | T115 | done (ChatGPT, Claude; engine and screen, 2026-12-24) |
| T228 | Compare axial profiles across runs. Profiles of one PFR run exist (T17). | T17 | done (2026-12-23) |
| T229 | Catalyst replacement and lifetime economics. | T223 | done (Claude; D215) |

### Dynamics and control

| ID | Scope | Depends on / tracked under | Status |
|---|---|---|---|
| T230 | Dynamic flowsheet solver with material and energy inventories. | T159F2 | linked |
| T231 | PID controllers inside the dynamic flowsheet. The single control loop exists (T159F). | T159F2 | linked |
| T232 | Cascade control with nested loops. | T231 | done (Claude; D155) |
| T233 | Feedforward control with measured disturbances. | T231 | done (Claude; D155) |
| T234 | Split-range control with actuator limits. | T231 | done (Claude; D155) |
| T235 | Dynamic control valves and actuator response. | T230 | done (Claude; D155) |
| T236 | Sensor response and measurement delays. | T230 | done (Claude; D155) |
| T237 | Startup and shutdown scenario simulation. | T230 | done (Claude; D155) |
| T238 | Disturbance scenarios and response metrics. | T230 | done (Claude; D155) |
| T239 | Live time-series plots and trend export. Trend export (CSV) is done (D155); live plots need progress events from the engine worker. | T230 | done (Claude; D245) |
| T240 | Controller tuning: SIMC, Ziegler–Nichols, Cohen–Coon, margins and step response of one loop. | T159F | done |

### Economics

| ID | Scope | Depends on / tracked under | Status |
|---|---|---|---|
| T241 | Annual cash flow table with construction and operating periods. | T154 | done (2026-12-23) |
| T242 | IRR, ROI and payback beside the existing NPV (T119), with documented conventions. | T241 | done (2026-12-23) |
| T243 | Depreciation schedules and residual value. | T241 | done (2026-12-23) |
| T244 | Tax and financing scenarios. | T243 | done (2026-12-23) |
| T245 | Feed and product price records with currency and date. | T307 | done (Claude; D242). Prices are entered with their source; a reference data set waits for T307. |
| T246 | Location factors by country and cost basis. | – | done (engine; 2026-12-23) |
| T247 | Historical CEPCI input and licensed index series. | T307 | done (Claude; D242). The user enters the index values; CEPCI is licensed and no values are shipped. |
| T248 | Minimum selling price for a target return. | T242 | done (2026-12-23) |
| T249 | Break-even production and price analysis. | T241 | done (engine; 2026-12-23) |
| T250 | Compare economic scenarios on a common basis. | T241 | done (engine; 2026-12-23) |

### Energy and sustainability

| ID | Scope | Depends on / tracked under | Status |
|---|---|---|---|
| T251 | Stream exergy and reference environment. | – | done (2026-12-23) |
| T252 | Exergy destruction and losses by unit. | T251 | done (2026-12-23) |
| T253 | Heat exchanger network synthesis from pinch targets. | T120 | done (ChatGPT, Claude; engine and screen, 2026-12-24) |
| T254 | Utility system optimisation. | T153, T155 | done (engine 2026-12-23; screen, Claude, 2026-12-24) |
| T255 | Steam header and condensate network balances. | T153 | done (engine 2026-12-23; screen, Claude, 2026-12-24) |
| T256 | Water pinch and reuse targets. One contaminant; fixed loads, sources and sinks, reuse and regeneration. Several contaminants are not covered. | – | done (ChatGPT, Claude; D161, D204) |
| T257 | Carbon footprint beyond utility emissions: feeds, burned and vented streams, sharing between products. | T159I2 | done |
| T258 | Impact categories other than climate change. Needs an open inventory database; the carbon footprint is T159I2. | T159I2, T308 | blocked |
| T259 | E-factor and atom economy with boundary definitions. | – | done (ChatGPT, Claude; D158, D204) |
| T260 | Energy and material Sankey diagrams with balance residuals. | T146 | done (ChatGPT, Claude; engine and screen, 2026-12-24) |

### Safety and environment

| ID | Scope | Depends on / tracked under | Status |
|---|---|---|---|
| T261 | Link chemicals to versioned safety data sheets by CAS. | – | done (engine 2026-12-23; screen, Claude, 2026-12-24) |
| T262 | GHS classifications with jurisdiction and source. | T261 | done (engine 2026-12-23; screen, Claude, 2026-12-24) |
| T263 | Chemical compatibility matrix with reviewed evidence. | – | done (engine 2026-12-23; screen, Claude, 2026-12-24) |
| T264 | HAZOP worksheet with review and action tracking. | – | done (engine and app; 2026-12-23) |
| T265 | Configurable risk matrix linked to worksheet entries. | T264 | done (engine and app; 2026-12-23) |
| T266 | Materials compatibility and corrosion data with service conditions. | T306 | done (engine; ChatGPT, #282; screen open) |
| T267 | Design limits and alarm management with units. | – | done (engine and app; 2026-12-23) |
| T268 | Waste stream characterisation and reporting. | – | done (engine 2026-12-23; screen, Claude, 2026-12-24) |
| T269 | Emissions inventory by stream and utility. | T257 | done (engine 2026-12-23; screen, Claude, 2026-12-24) |
| T270 | Process safety report with assumptions and review status. | T264, T265, T267 | done (engine and app; 2026-12-23) |

### Drawings and engineering documents

| ID | Scope | Depends on / tracked under | Status |
|---|---|---|---|
| T271 | P&ID drawing mode linked to flowsheet objects. | – | done (2026-12-23) |
| T272 | ISA instrumentation symbols with original artwork. | T271 | done (2026-12-23) |
| T273 | Configurable equipment tags and collision-free renumbering. | – | done (Claude; D159) |
| T274 | Automatic orthogonal stream routing around equipment and labels. | T142 | done |
| T275 | Nested subflowsheets with explicit boundary ports. | – | done |
| T276 | Reusable modular process blocks. | T275 | done |
| T277 | Drawing layers with visibility and locking. | T271 | done |
| T278 | Drawing notes, callouts and dimensions. | – | done |
| T279 | Three-dimensional equipment illustrations. | T168 | done as T168 |
| T280 | SVG, DXF and high-resolution drawing exports. | – | done (2026-12-23) |
| T281 | Equipment list with tags and design conditions. | – | done (Claude; D156) |
| T282 | Line list linked to streams and piping. | – | done (Claude; D156) |
| T283 | Instrument list linked to control devices. | T272 | done (2026-12-24) |
| T284 | Materials selection schedule with references. | T266 | done (engine 2026-12-24; screen, Claude, 2026-12-24) |
| T285 | Consolidated engineering design report. The report export exists (T132); add lists and calculations. | T132, T281–T284 | done |

### Solver and computation

| ID | Scope | Depends on / tracked under | Status |
|---|---|---|---|
| T286 | Equation-oriented simultaneous flowsheet solver. Split: T286A is done; still open is opening the unit models, with exact derivatives from T288. | T291 | wip (Claude: T286A) |
| T286A | **Recycles and design targets solved together** (simultaneous modular): tear streams and adjusted inputs are one Newton system. | T286 | done (Claude; D244) |
| T287 | Sparse linear algebra backend and scaling benchmarks. | – | done (Claude; D243) |
| T288 | Automatic differentiation with numerical derivative checks. | – | done (Claude; D243) |
| T289 | Homotopy and continuation for difficult cases. | T286 | done (Claude; D244) |
| T290 | Add Broyden and Newton to the recycle solver (Wegstein and direct substitution exist, T08) and compare all of them on common cases. | T08 | done (Claude; D144) |
| T291 | Degrees-of-freedom checks and inconsistent specification reporting. | – | done (Claude) |
| T292 | Measurement reconciliation with uncertainty and mass and energy constraints. | T146 | done (Claude; D212) |
| T293 | Extend parameter estimation beyond binary VLE fits, first to kinetics. | T150 | done (engine 2026-12-24; screen, Claude, 2026-12-24) |
| T294 | Multi-objective optimisation with Pareto plots. The single-objective optimiser exists (T155). | T155 | done (ChatGPT, Claude; engine and screen, 2026-12-24) |
| T295 | Parallel execution of independent studies with deterministic results. | – | done (engine; 2026-12-24) |
| T296 | Convergence diagnostics by equation, unit and recycle residual. | T291 | done (Claude) |

### Reference datasets

| ID | Scope | Depends on / tracked under | Status |
|---|---|---|---|
| T297 | Reaction kinetics including Arrhenius parameters, rate basis and reaction orders. | – | in progress (engine; first records) |
| T298 | Catalyst properties and provenance. | – | done (engine; 2026-12-24) |
| T299 | Packing area, void fraction and packing factors. | – | done (engine; ChatGPT, #278; screen open) |
| T300 | Pump head, efficiency and NPSH data. | – | done (engine; ChatGPT, #280; screen open) |
| T301 | Compressor maps and operating envelopes. | – | done (engine; ChatGPT, #281; screen open) |
| T302 | Pipe sizes, schedules and roughness. | – | done (Claude; D146) |
| T303 | Fitting loss coefficients and equivalent lengths. | – | done (Claude; D146) |
| T304 | Fouling resistances by service. | – | in progress (engine; first records) |
| T305 | Tray geometries and hydraulic correlations. | – | done (engine; 2026-12-24; weeping, flooding and entrainment equations open) |
| T306 | Materials and mechanical property data by temperature. | – | in progress (engine; first records) |
| T307 | Cost correlations, price indices and allowable ranges. | – | done (engine; 2026-12-24) |
| T308 | Emissions factors by region, year and system boundary. | – | done (engine; 2026-12-24) |
| T309 | Binary diffusion measurements and correlations. | – | in progress (engine; first records) |
| T310 | Mass transfer coefficients and validity ranges. | – | done (engine; 2026-12-24) |
| T311 | Solid solubility data by solvent and temperature. | – | done (engine; ChatGPT, #283; screen open) |

### Validation, education and platform

| ID | Scope | Depends on / tracked under | Status |
|---|---|---|---|
| T312 | Extend calculation traces from flash, heater, mixer and splitter (T130) to the other units. | T130 | done (2026-12-24) |
| T313 | Side-by-side PR, SRK, NRTL, Wilson and UNIQUAC comparisons. | T199 | done |
| T314 | Data quality indicators for measured, regressed, estimated and missing inputs. | T180, T181 | done |
| T315 | Validation Center. Split into T315A–T315C. | T146 | wip (Claude) |
| T315A | **Benchmark files and runner.** Cases with source, tolerance and known gaps as data files; `opd benchmark`; every case runs in the tests and is summarised in each pull request. | T315 | done (Claude) |
| T315B | **Validation view.** The same cases solved live in the app, with the error of each value. In the Analysis layout. | T315A | done (Claude) |
| T315C | **More independent cases.** Electrolytes, reactors, hydraulics, costing and DWSIM results as benchmarks. | T315A | wip (Claude: electrolytes D246; gases, pipe friction, diffusion, melting curves, cooling tower, water, vessel and pump cost D251; reactors, columns and DWSIM are free) |
| T316 | Persistent process revision history and restore. | T171 | done (Claude) |
| T317 | Compare two process documents including inputs, results and units. | T171 | done (Claude) |
| T318 | Engineering assistant for trace-based result explanations and error diagnosis. | T312 | todo (Claude UI, engine ready in #272) |
| T319 | Python API and extension points for custom units. Needs the safety decision of T159K2. | T159K2 | linked |
| T320 | Extend instructor tools (T131) with several assignments and class management; accounts would need a server (D011). | T131, T158 | done without accounts (2026-12-23) |
| T321 | Digital twin pilot with read-only plant data mapping and timestamp handling. | – | done, pilot (Claude; D241). Reads files only; a live link to a plant historian would be a new task. |
| T322 | **Ship to the site.** A skill with a checked script that takes finished work from a branch to the published site. | – | done (Claude) |
| T323 | Data library: screen for the data modules with sources (kinetics, catalysts, fouling, steels, purchase costs, emission factors, tray dimensions, gas diffusion). | T297–T312 | done |
| T324 | Screens for the single equations: film mass transfer coefficients, sieve tray equations, and electrolyte NRTL beside Pitzer. | T323 | done |
| T1040 | **Skills for calculations.** `add-calculation`, `validate-calculation` and `stress-flowsheet`, each with a tested script. | – | done (Claude; D450) |
| T1041 | `hda-benzene-plant-template` does not solve for some orders of its units (reversed list, and 5 of 12 random orders): `column_empty_feed` at T-101. Found by `stress.py`; the cause is not yet known. | T1040 | todo |
| T1042 | `invalid_spec`, raised in `electrolytes.py`, has no text in `web/locales/`. Found by `check.py`. | T1040 | todo |

## Closed without implementation

| ID | Scope | Reason and reopening condition |
|---|---|---|
| T92 | Remaining DWSIM adapter extensions | Closed at the maintainer's request. The pinned MCP has no binary override or kinetic-reaction setter. Geometry and column mappings were unfinished. Reopen a specific mapping when its API and an independent regression case are available. Existing CI comparisons remain in use. |
| T92I | DWSIM UNIQUAC comparison | The pinned image contains inconsistent directional methanol–water parameters. Reopen after an upstream correction passes the existing comparison. |
| T92R | DWSIM ideal-liquid reaction duty | PR #104 closed without merge. Reopen when independent caloric data at the fixture conditions resolve the liquid-enthalpy discrepancy. |
| T110b | PSRK | `thermo` 0.6.1 mixture fugacity evaluation reaches an unimplemented composition derivative. Reopen when an implementation is available and passes VLE validation. |

- UI-EQUIPMENT (ChatGPT, done, PR #147) Equipment actions and workspace interaction review.

- UI-WORKSPACE (ChatGPT, PR #147) Responsive application shell, drawing tools, panel controls, diagnostics and viewport checks. Covers the T142B command and layout work pending review.
