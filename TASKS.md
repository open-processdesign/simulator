# TASKS

Status: `todo` · `wip` · `review` · `done` · `blocked`. Tag `[handoff-ok]` = ChatGPT may take it. The maintainer can also assign tasks directly (D037). Active statuses include the assigned agent.
Agents take the **first unblocked `todo`** from top to bottom (see `AGENTS.md`). In *Full vision in two tracks* each agent takes only the rows with its own name. Rows in the last section, *Archive*, are set aside: do not start them unless the maintainer asks.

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
| T142 | **Canvas editing.** Split into T142A and T142B. | T104 | done (T142A and T142B) |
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
| T159B2 | **Solid phase in the format.** Solids in streams, so that these units can stand in a flowsheet. Format decision and engine: ChatGPT. Drawings and input screens: Claude, after that (look approval). | T159B | done: solids in streams, crystalliser, dryer and cyclone in the flowsheet (T433–T449, T519); inert recycles #273 |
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
| T192 | PSRK mixture fugacity derivatives and independent VLE validation. | T110b | done (T327, D410) |
| T193 | Lee–Kesler–Plöcker mixture model. | T159H | done (#275, #295) |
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
| T220 | Searchable reaction kinetic data and applicability ranges. | T297 | done (Claude): searchable in *Data library*, and a law goes into a reactor from its settings; 14 laws |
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
| T286 | Equation-oriented simultaneous flowsheet solver. Split: T286A is done; still open is opening the unit models, with exact derivatives from T288. | T291 | done (Claude): every stream as an unknown, each unit a block of equations (D453); the phases of a flash stay inside the block |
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
| T297 | Reaction kinetics including Arrhenius parameters, rate basis and reaction orders. | – | done (Claude, D800): Arrhenius, power, reversible and Langmuir–Hinshelwood laws in published units; 14 laws of open articles. Methanation is left out (article CC BY-NC) |
| T298 | Catalyst properties and provenance. | – | done (engine; 2026-12-24) |
| T300 | Pump head, efficiency and NPSH data. | – | done (engine; ChatGPT, #280; screen open) |
| T301 | Compressor maps and operating envelopes. | – | done (engine; ChatGPT, #281; screen open) |
| T302 | Pipe sizes, schedules and roughness. | – | done (Claude; D146) |
| T303 | Fitting loss coefficients and equivalent lengths. | – | done (Claude; D146) |
| T305 | Tray geometries and hydraulic correlations. | – | done (engine; 2026-12-24; weeping, flooding and entrainment equations open) |
| T306 | Materials and mechanical property data by temperature. | – | done (Claude, D801): conductivity, specific heat, elastic modulus, expansion and retained yield strength of 11 metals, 28 records from NBS and NIST. Allowable stresses stay the user's (code tables are not free) |
| T307 | Cost correlations, price indices and allowable ranges. | – | done (engine; 2026-12-24) |
| T308 | Emissions factors by region, year and system boundary. | – | done (engine; 2026-12-24) |
| T309 | Binary diffusion measurements and correlations. | – | done (T377: 100 pairs, D436; correlations T198) |
| T310 | Mass transfer coefficients and validity ranges. | – | done (engine; 2026-12-24) |
| T311 | Solid solubility data by solvent and temperature. | – | done (engine; ChatGPT, #283; screen open) |

### Validation, education and platform

| ID | Scope | Depends on / tracked under | Status |
|---|---|---|---|
| T312 | Extend calculation traces from flash, heater, mixer and splitter (T130) to the other units. | T130 | done (2026-12-24) |
| T313 | Side-by-side PR, SRK, NRTL, Wilson and UNIQUAC comparisons. | T199 | done |
| T314 | Data quality indicators for measured, regressed, estimated and missing inputs. | T180, T181 | done |
| T315 | Validation Center. Split into T315A–T315C. | T146 | done (T315A–T315C) |
| T315A | **Benchmark files and runner.** Cases with source, tolerance and known gaps as data files; `opd benchmark`; every case runs in the tests and is summarised in each pull request. | T315 | done (Claude) |
| T315B | **Validation view.** The same cases solved live in the app, with the error of each value. In the Analysis layout. | T315A | done (Claude) |
| T315C | **More independent cases.** Electrolytes, reactors, hydraulics, costing and DWSIM results as benchmarks. | T315A | done (Claude): electrolytes D246; gases, pipe friction, diffusion, melting curves, cooling tower, water, vessel and pump cost D251; reactors and DWSIM (11 cases, D802); columns T526–T528, T691 |
| T316 | Persistent process revision history and restore. | T171 | done (Claude) |
| T317 | Compare two process documents including inputs, results and units. | T171 | done (Claude) |
| T318 | Engineering assistant for trace-based result explanations and error diagnosis. | T312 | done (Claude, D473) |
| T319 | Python API and extension points for custom units. Needs the safety decision of T159K2. | T159K2 | linked |
| T320 | Extend instructor tools (T131) with several assignments and class management; accounts would need a server (D011). | T131, T158 | done without accounts (2026-12-23) |
| T321 | Digital twin pilot with read-only plant data mapping and timestamp handling. | – | done, pilot (Claude; D241). Reads files only; a live link to a plant historian would be a new task. |
| T322 | **Ship to the site.** A skill with a checked script that takes finished work from a branch to the published site. | – | done (Claude) |
| T323 | Data library: screen for the data modules with sources (kinetics, catalysts, fouling, steels, purchase costs, emission factors, tray dimensions, gas diffusion). | T297–T312 | done |
| T324 | Screens for the single equations: film mass transfer coefficients, sieve tray equations, and electrolyte NRTL beside Pitzer. | T323 | done |
| T1040 | **Skills for calculations.** `add-calculation`, `validate-calculation` and `stress-flowsheet`, each with a tested script. | – | done (Claude; D450) |
| T1041 | `hda-benzene-plant-template` does not solve for some orders of its units (reversed list, and 5 of 12 random orders): `column_empty_feed` at T-101. Found by `stress.py`; Cause: the tear stream could be the one that brings a feed in. | T1040 | done (Claude; D404) |
| T1042 | `invalid_spec`, raised in `electrolytes.py`, has no text in `web/locales/`. Found by `check.py`. | T1040 | done (Claude; the existing text `invalid_option` is used) |
| T1070 | **Flash of cryogenic mixtures.** In a scan of 26 mixtures, a few flashes of hydrogen, nitrogen and ammonia below 100 K, where ammonia would be solid, still disagree between T–P and P–VF. Find out which answer is wrong. Also hexane, water and methane with NRTL near 145 K, where the search for two liquids gives up and one liquid is returned. | T514 | done (Claude, 2026-12-25): the T–P answer lacked a nitrogen-rich liquid below about 95 K; above that both answers were right, because the vapour fraction does not change with temperature; D782 |

## Closed without implementation

| ID | Scope | Reason and reopening condition |
|---|---|---|
| T92 | Remaining DWSIM adapter extensions | Closed at the maintainer's request. The pinned MCP has no binary override or kinetic-reaction setter. Geometry and column mappings were unfinished. Reopen a specific mapping when its API and an independent regression case are available. Existing CI comparisons remain in use. |
| T92I | DWSIM UNIQUAC comparison | The pinned image contains inconsistent directional methanol–water parameters. Reopen after an upstream correction passes the existing comparison. |
| T92R | DWSIM ideal-liquid reaction duty | PR #104 closed without merge. Reopen when independent caloric data at the fixture conditions resolve the liquid-enthalpy discrepancy. |
| T110b | PSRK | `thermo` 0.6.1 mixture fugacity evaluation reaches an unimplemented composition derivative. Reopen when an implementation is available and passes VLE validation. **Reopened and done with T327 (D410): own fugacities instead of those of `thermo`.** |

- UI-EQUIPMENT (ChatGPT, done, PR #147) Equipment actions and workspace interaction review.

- UI-WORKSPACE (ChatGPT, PR #147) Responsive application shell, drawing tools, panel controls, diagnostics and viewport checks. Covers the T142B command and layout work pending review.


## CHEMCAD calculation parity backlog (maintainer-requested 24 Dec 2026)

T325 records the complete 212-point gap review as individually trackable work items T326–T537, ordered by the original review. See [CHEMCAD parity plan](docs/CHEMCAD_PARITY.md) for priority, acceptance criteria, source/validation rules, and interpretation. These are proposed scope items, not claims of missing code or of exact feature parity. Linked items stay with their existing tasks/PRs. Audit items must inspect current `main` and pending work before implementation; mark already-covered items done with evidence. For partial items extend only the uncovered scope. Related IDs are cross-references, not automatic prerequisites. Preserve existing task order and assignments; within this backlog, prioritize P0 before P1/P2/P3 subject to dependencies and maintainer instructions. No new implementation or deployment is part of T325.

| ID | Scope | Related work | Status |
|---|---|---|---|
| T325 | Record all 212 calculation, data and validation gaps and deduplicate against existing work. | T189–T324 | done (ChatGPT, documentation only, PR #284) |

### Thermodynamic models (P0)

| ID | Scope | Related work | Status |
|---|---|---|---|
| T326 | Integrate PRSV as a flowsheet property method; validate mixture flashes and caloric results. | T189 | done (Claude; D403) |
| T327 | Resolve PSRK mixture fugacity derivatives; validate independently before reopening. | T192, T110b | done (PR of `agent/T327-psrk`, D410) |
| T328 | Complete Lee-Kesler-Plocker mixture EOS under the existing task; confirm flash and caloric limits. | T159H, T193; PR #275 | done (#275, screen #295): package LKP on the property page |
| T329 | Implement BWRS mixture EOS with independently sourced coefficients and property/flash tests. | — | done (Claude; D405) |
| T330 | Audit API-SRK support; implement the documented variant only if required and absent. | — | done (Claude, audit; D405): not added, it gives nearly the numbers of SRK |
| T331 | Audit modified SRK variants and source-backed parameter requirements. | — | done (Claude, audit; D405): not added, PRSV covers the need |
| T332 | Implement Grayson-Streed petroleum K-value model with applicable range tests. | — | done (PR of `agent/T339-k-values`, D407): package GRAYSON; components without published liquid constants (N2, CO2, polar) are refused |
| T334 | Check Van Laar activity model coverage; add binary VLE calculations if absent. | — | done (Claude; D402) |
| T335 | Check Margules activity model coverage; add supported activity formulations if absent. | — | done (Claude; D402) |
| T336 | Implement Flory-Huggins solution activity model with polymer/solvent benchmarks. | — | done (Claude; D405, D406) |
| T337 | Check Scatchard-Hildebrand regular-solution coverage; add validated mixture model if absent. | — | done (Claude; D402) |
| T338 | Check volume-translated Peng-Robinson density and caloric consistency; close missing functionality. | — | done (Claude; D405) |
| T339 | Audit user-defined K-value correlations and safe extension interfaces. | T159K | done (PR of `agent/T339-k-values`, D407): `thermo.k_values` per component; code of the user stays in Python (D133) |
| T340 | Audit polynomial K-value correlations with documented units and range checks. | — | done (PR of `agent/T339-k-values`, D407) |
| T341 | Audit tabulated K-value interpolation with bounds and warnings. | — | done (PR of `agent/T339-k-values`, D407) |
| T342 | Extend GERG-2008 beyond the current single-phase analysis tool where validated phase-equilibrium and flowsheet use is supported. | T190 | done (PR of `agent/T342-gerg-flowsheet`, D408): package GERG2008 with phase equilibrium |
| T343 | Audit separate equilibrium and enthalpy model selection; validate consistent reference states. | — | done (PR of `agent/T339-k-values`, D407): `thermo.enthalpy` |
| T344 | Audit local unit-level thermodynamic model overrides and stream reflashing. | — | done (PR of `agent/T344-unit-thermo`, D409): `unit.thermo` |
| T345 | Audit multiple BIP sets and selection per model/unit. | T180, T181 | done (PR of `agent/T344-unit-thermo`, D409): a parameter set belongs to a method, so each unit can have its own |

### Electrolytes and special systems (P0)

| ID | Scope | Related work | Status |
|---|---|---|---|
| T346 | Extend electrolyte NRTL beyond the current limited NaCl/KCl conditions with sourced parameters and tests. | T197, T324 | done (17 uni-univalent electrolytes at 25 °C, own fit to Hamer and Wu for 15 of them, warning beyond the fitted molality; other temperatures and fitted mixtures: T1283; Claude, Duet) |
| T347 | Integrate Pitzer evaporation/crystallisation and remaining duties, mixed salts and recycle support in the existing task. | T187B; PR #274 | done (Claude, 2026-12-24): duties, NaCl and KCl together, recycles, design targets, units and method on the screen, example "Salt works" |
| T348 | Extend multicomponent ionic speciation, electroneutrality and activity-based equilibrium with independent benchmarks. | T187, T197 | done (audited: 8 reactions with Pitzer activities exist since T187; now checked against two pH standards over temperature, and charge, elements and mass action of random mixtures; Claude, Duet) |
| T349 | Fit electrolyte interaction and reaction equilibrium parameters to measured data with uncertainty. | T150, T197 | done (`calc/electrolyte_fit.py`: electrolyte NRTL, Pitzer, constant of an amine, with 95 % intervals; Claude, Duet) |
| T350 | Couple electrolyte VLE with vapor/liquid material and energy balances. | T187B | done (`calc/electrolyte_flash.py`: boiling to a temperature, share or heat with balances and crystals; an analysis tool, only water evaporates; Claude, Duet) |
| T351 | Couple electrolyte solid precipitation and solution equilibria to streams and duties. | T187B, T194 | done (Claude, 2026-12-24): crystals, solution and heat in `adapters/brine.py` |
| T352 | Model amine gas sweetening (MEA, DEA, MDEA) with sourced speciation and equilibrium data. | T197 | done (Analysis tool "Amine gas sweetening": Kent and Eisenberg for MEA and DEA, MDEA fitted to five measurements; an equilibrium absorber; Claude, Duet) |
| T353 | Model sour-water equilibria with dissolved ammonia and acid gases. | T197 | done (Analysis tool "Sour water": the SWEQ model of EPA-600/2-80-067, 20 to 140 °C, with caustic; Claude, Duet) |
| T354 | Model TEG gas dehydration with validated water/glycol equilibria. | T188 | done (Analysis tool "Gas drying with glycol (TEG)": absorber stages, dew and frost point, reboiler; Claude, Duet) |
| T355 | Extend gas hydrate equilibrium from the current limited methane-water benchmark to justified mixtures/ranges. | T195; PR #277 | done (Duet, D764: `calc/gas_hydrate.py`, eight formers with liquid water; ice and measured data for mixtures with ethane, propane or H₂S are left, T1302) |
| T356 | Calculate solid CO2 equilibrium with independent phase-boundary data. | T194 | done (in "Freezing out: dry ice and other solids"; 17 measured frost points within 1.2 K; no SLE data with liquid methane were found with numbers; Claude, Duet) |
| T357 | Implement coupled vapor-liquid-solid flash with material and energy closure. | T159B2, T194 | done (`calc/solid_flash.py`: gas, liquid and several pure solids at a temperature or for a heat, from a solved stream; an analysis tool, not a unit of the flowsheet: T1280; Claude, Duet) |
| T358 | Implement coupled vapor-liquid-liquid-solid equilibrium where supported by data. | T112, T159B2, T194 | done (`calc/solid_flash.py`, `adapters/phase_split.py`; D496) |
| T359 | Couple pH, speciation and precipitation to flowsheet unit balances and recycles. | T187B, T197 | done (Claude, 2026-12-25): salts, acids, bases and crystals with water on PITZER flowsheets, pH and species of every stream, recycles, heat (D780, D781). Open: T1340 to T1342 |
| T1340 | Carbon dioxide and ammonia that leave a PITZER flowsheet as gas: today both stay dissolved, and the stream is marked when their pressure would exceed that of the stream. | T359 | done (Claude, 2026-12-25): CO₂, NH₃ and steam leave as an ideal gas in valve, heater, flash drum and brine evaporator, also in recycles (D820, D821); carbamate is T1349 |
| T1341 | Double salts and mixed crystals on PITZER flowsheets (glaserite, astrakanite, carnallite). | T359 | done (Claude, 2026-12-25): nine double salts as components (glaserite, bloedite = astrakanite, schoenite, leonite, carnallite, kainite, syngenite, glauberite, trona; D822, D823); crystals of varying composition are T1348 |
| T1342 | A target for the pH of a stream when all streams are unknowns of the simultaneous solver. | T359, T512 | done (Claude, 2026-12-25): 18 of 18 cases converge (D824) |

### Physical properties and data (P0)

| ID | Scope | Related work | Status |
|---|---|---|---|
| T360 | Extend measured/regressed Peng-Robinson BIPs with source, temperature and applicable range. | T180 | done (Claude; 1,369 pairs from ThermoML, D430) |
| T361 | Extend measured/regressed SRK BIPs with source, temperature and applicable range. | T180 | done (Claude; 1,405 pairs from ThermoML, D430) |
| T362 | Expand NRTL interaction parameter pairs and distinguish estimated values. | T181 | done (Claude; 1,195 pairs from ThermoML, D430) |
| T363 | Expand Wilson parameter pairs and applicable temperature ranges. | T181 | done (Claude; 1,182 pairs from ThermoML, D430) |
| T364 | Expand UNIQUAC parameter pairs and ensure consistent r/q conventions. | T181 | done (Claude; 1,137 pairs from ThermoML, D430) |
| T365 | Expand original and Dortmund UNIFAC groups and interactions with documented provenance. | T185 | done (Claude; 1,528 mixtures compared, D435) |
| T366 | Expand temperature-dependent interaction parameters and document equation conventions. | T180, T181 | done (D434) |
| T367 | Expand validated PC-SAFT/CPA cross-interaction parameters, accounting for association limitations. | T188 | done (Claude; 160 pairs of PC-SAFT and 353 of CPA, D431) |
| T368 | Extend experimental Henry constants for nonaqueous solvents and temperature ranges. | T183 | done (Claude; 450 pairs, D431) |
| T369 | Expand sourced standard formation enthalpy records. | T184 | done (Claude, Duet): measured liquids replace estimates of the gas; 242 enthalpies and 358 entropies of the index remain estimates and are marked so in the app |
| T370 | Expand sourced Gibbs formation energy records. | T184 | done (Claude, Duet): measured liquids replace estimates of the gas; 242 enthalpies and 358 entropies of the index remain estimates and are marked so in the app |
| T371 | Audit and extend pure-component property regression including residuals and uncertainty. | T149A, T150, T186 | done (Claude, Duet): nothing fitted pure-component data before; ten equations with standard errors, intervals and checks of the residuals (`calc/property_fit.py`). Then (Claude): 469 liquid properties compared with ThermoML measurements and corrected, D432 |
| T372 | Expand vapor-pressure correlations and documented validity ranges. | T186 | done (Claude, Duet): audit of critical and boiling points; three critical points and four boiling points corrected, vapour pressures that rest on them rebuilt; ranges are shown in *Property data*. Rest: T1273. Then (Claude): 39 vapour pressure equations fitted to measurements, D432 |
| T373 | Expand heat-capacity correlations and documented validity ranges. | T186 | done (Claude, Duet): 96 components had a liquid value far from any measurement (carbon tetrachloride 69 instead of 131 J/(mol K), nitric acid 64 instead of 110, phenol 861 instead of about 200); the range of every equation is shown in *Property data*. Then (Claude): 62 liquid heat capacities fitted to measurements, D432 |
| T374 | Validate density and viscosity of pure fluids and mixtures independently, including pressure effects. | T186, T188 | done (Claude, Duet): `adapters/transport.py`, `test_transport.py`; viscosity of aqueous mixtures was T1272. Then (Claude): 1,152 viscosity and 2,295 density pairs compared, terms for the pairs that mixing misses, D432 |
| T375 | Extend and validate mixture thermal conductivity correlations. | T186 | done (Claude, Duet): the same files; liquid mixtures not compared with measurements. Then (Claude): all 7 measured liquid pairs of the archive, D432 |
| T376 | Audit and validate surface tension mixture models. | T186 | done (Claude, Duet): water with alcohols, acids and ketones by Tamura, Kurata and Odani. Then (Claude): 318 measured pairs, D432 |
| T377 | Expand experimental binary diffusion measurements and associated ranges under existing task. | T309 | done (Claude; 100 pairs, D436) |
| T378 | Expand solvent/temperature solubility records under existing task; no unsupported extrapolation. | T311; PR #283 | done (Claude; 427 pairs, D436) |

### Distillation and mass transfer (P1)

| ID | Scope | Related work | Status |
|---|---|---|---|
| T379 | Support multiple independent feeds and corresponding energy balances in packed rate-based distillation. | T159J2 | done (up to three feeds, each split into its vapour and liquid, in `rate_based_column`; the analysis tool keeps one feed) |
| T380 | Add rate-based absorption with coupled transfer and nonisothermal balance. | T116A, T159J2 | done (unit `rate_based_column` without condenser and reboiler) |
| T381 | Add rate-based stripping with coupled transfer and nonisothermal balance. | T116A, T159J2 | done (the same unit; steam stripping tested) |
| T382 | Extend isothermal absorber to adiabatic and specified nonisothermal conditions. | T116A | done (unit `stage_column` without exchangers: adiabatic, given stage temperatures or heat loss; `absorber` and `stripper` stay isothermal) |
| T383 | Audit reboiled absorbers and refluxed strippers; add coherent integrated modes if absent. | T115, T116A | done (neither existed; `stage_column` with a reboiler or a condenser only) |
| T384 | Add rate-based tray column with interfacial heat and mass transfer. | T156, T159J2 | done (sieve trays with the AIChE transfer units; other tray types have no openable equations yet) |
| T385 | Extend rate-based calculations to structured packing using suitable correlations. | T159J, T159J2, T299 | done (Bravo, Rocha and Fair (1985) with the wetted area for gauze or a given one; checked with a published calculation for Sulzer DX) |
| T386 | Audit Murphree stage efficiency and validate the effect on column products and duty. | T15, T156 | done (only the overall tray efficiency existed, for the height; Murphree vapour efficiency in the stage equations, checked with Lewis's exact relation) |
| T387 | Audit multicomponent Maxwell-Stefan transport in rate-based models. | T159J2, T310 | done (the matrix of `rate_column.py` is right and agrees with the new solver; it takes the liquid film as ideal and one temperature, which changed a methanol and water column by less than 0.0001 and is left as it is) |
| T388 | Couple hydraulic stage pressure profiles with rigorous separation calculation. | T156, T115 | done (`pressure_profile` from sieve trays or packing, solved together with the separation) |
| T389 | Expand tray-type-specific flooding correlations and verify validity ranges. | T305 | done (Kister–Haas for sieve trays, system limit of Stupin and Kister for every tray; valve and bubble-cap flooding: no openable source with the coefficients) |
| T390 | Extend and validate entrainment correlations by tray type. | T305 | done (Fair’s chart by Ogboja and Kuye, Bennett, both for sieve trays; other trays: no openable source) |
| T391 | Extend measured-calibrated weeping and dumping correlations; verify original coefficient sources. | T305 | done (Froude number of the holes; stability factor of Summers et al. for sieve, fixed and moving valves; a weep rate needs an openable source) |
| T392 | Expand random packing catalogue and integrate selection without duplicating the existing work. | T299, T212; PRs #278–279 | linked (existing task; do not duplicate) |
| T393 | Expand structured packing geometry and hydraulic/mass-transfer catalogue. | T299, T212 | done (ten packings from four open sources, wetted area of steel and plastic sheets; hydraulic constants still entered by hand, see T299) |
| T394 | Integrate the reactive distillation model into flowsheet material and energy balances. | T227 | done (unit `reactive_column` with the rate laws of the reactors and formation enthalpies; no published case with complete data found, see VALIDATION.md) |
| T395 | Audit rigorous heteroazeotropic and three-phase column capability with independent benchmark. | T112, T115, T152C | done (Claude Duet): the columns calculate one liquid per stage and now warn where two are stable; the decanter agrees with a published plant; stages with two liquids are T1290 |

### Batch processes (P2)

| ID | Scope | Related work | Status |
|---|---|---|---|
| T396 | Implement equilibrium-stage rigorous batch rectifier beyond simple batch distillation. | T151 | done (Claude, 2026-12-24) |
| T397 | Implement time-variable reflux for the rigorous batch rectifier. | T151 | done (Claude, 2026-12-24) |
| T398 | Implement constant product-purity control in batch distillation. | T151 | done (Claude, 2026-12-24) |
| T399 | Model tray/packing liquid inventory during batch separation. | T151 | done (Claude, 2026-12-24) |
| T400 | Model batch reflux drum and reboiler inventory and energy dynamics. | T151 | done (Claude, 2026-12-24) |
| T401 | Calculate product cut composition, mass, duration and transitions. | T151 | done (Claude, 2026-12-24) |
| T402 | Support batch operation step scheduling and termination conditions. | T151 | done (Claude, 2026-12-24) |
| T403 | Optimize batch cycle duration subject to product and operating constraints. | T151, T155 | done (Claude, 2026-12-24) |
| T404 | Add semi-batch reactors with time-dependent feed and closed balances. | T151 | done (Claude, 2026-12-24) |
| T405 | Add jacket/coil heat transfer and thermal response to batch reactor. | T151 | done (Claude, 2026-12-24) |
| T406 | Extend batch reactor to variable inventory and feed/withdrawal with mass and volume consistency. | T151 | done (Claude, 2026-12-24) |

### Reactors (P1)

| ID | Scope | Related work | Status |
|---|---|---|---|
| T407 | Integrate packed-bed reactor as a flowsheet unit using solved inlet states. | T224 | done (Claude, 2026-12-24) |
| T408 | Integrate fluidized-bed reactor as a flowsheet unit using solved inlet states. | T225 | done (Claude, 2026-12-24) |
| T409 | Integrate trickle-bed reactor as a flowsheet unit using solved inlet states. | T226 | done (Claude, 2026-12-24) |
| T410 | Extend gas-liquid kinetics with coupled mass transfer and phase equilibrium. | T17, T226 | done (Claude, 2026-12-24) |
| T411 | Extend gas-liquid-solid heterogeneous kinetics and transfer limitations. | T224, T226 | done (Claude, 2026-12-24) |
| T412 | Model polymerization kinetics using independently documented rate laws. | T17, T148 | done (Claude, 2026-12-24) |
| T413 | Calculate polymer molecular-weight distribution and moments with a benchmark. | T17 | done (Claude, 2026-12-24) |
| T414 | Extend kinetic parameter estimation to multiple coupled reactions with uncertainty and identifiability checks. | T293 | done (Claude, 2026-12-24) |
| T415 | Extend sourced kinetic rate-constant data under the existing task. | T220, T297 | done with T297 |
| T416 | Expand catalyst physical and kinetic records with provenance and applicable conditions. | T298 | linked (existing task; do not duplicate) |
| T417 | Couple catalyst deactivation and changing reaction rates to the flowsheet. | T223, T229 | done (Claude, 2026-12-24) |

### Heat transfer and thermal equipment (P1)

| ID | Scope | Related work | Status |
|---|---|---|---|
| T418 | Implement double-pipe exchanger sizing and fixed-geometry rating. | T118 | done (Claude, 2026-12-24) |
| T419 | Implement multistream heat exchanger with coupled energy balance and temperature constraints. | T20, T22 | done (Claude, 2026-12-24) |
| T420 | Extend multistream heat exchanger to LNG cryogenic/phase-change service with reference benchmarks. | T20, T22 | done (Claude, 2026-12-24) |
| T422 | Integrate plate exchanger design/rating into flowsheet. | T209 | done (Claude, 2026-12-24) |
| T423 | Integrate detailed Bell-Delaware geometry and pressure losses with flowsheet rating. | T208 | done (Claude, 2026-12-24) |
| T424 | Implement fixed-bundle air-cooler off-design rating rather than required-area sizing only. | T210 | done (Claude, 2026-12-24) |
| T425 | Extend kettle reboiler thermal sizing and geometry-based rating. | T115E, T118 | done (Claude, 2026-12-24) |
| T426 | Couple thermosiphon circulation hydraulics and thermal duty. | T115E | done (Claude, 2026-12-24); no published circulation case was found, so the circulation rate rests on the balance tests only |
| T427 | Audit forced-circulation reboiler rating; add validated mode if absent. | T115E | done (Claude, 2026-12-24) |
| T428 | Expand validated film-condensation heat transfer and pressure-loss correlations. | T22, T208 | done (Claude, 2026-12-24) |
| T429 | Expand validated flow-boiling heat transfer and pressure-loss correlations. | T22, T208 | done (Claude, 2026-12-24) |
| T431 | Integrate fired-heater process heat, combustion and efficiency model as a flowsheet unit. | T159D | done (Claude, 2026-12-24) |
| T432 | Integrate multiple-effect evaporator balances as a flowsheet unit. | T157, T217 | done (Claude, 2026-12-24) |

### Solids and mechanical separation (P1)

| ID | Scope | Related work | Status |
|---|---|---|---|
| T433 | Expose and use particle-size distributions in flowsheet solids models. | T159B2 | done (Claude, 2026-12-24) |
| T434 | Complete and validate solid recycle under the existing task, including limitations beyond fixed split. | T159B2; PR #273 | linked (existing task; do not duplicate) |
| T435 | Integrate crystallizer material and energy balances and PSD into flowsheet. | T159B2 | done (Claude, 2026-12-24) |
| T436 | Implement rotary dryer design/rating with solids moisture and heat balance. | T159B | done (Claude, 2026-12-24) |
| T437 | Implement continuous solids dryer with gas/solids balances. | T159B | done (Claude, 2026-12-24) |
| T438 | Integrate batch drying results and solids inventory with flowsheet. | T159B2 | done (Claude, 2026-12-24) |
| T439 | Integrate cyclone separation and pressure drop with flowsheet and PSD. | T159B2 | done (Claude, 2026-12-24) |
| T440 | Implement hydrocyclone grade-efficiency and pressure-loss model. | T159B2 | done (Claude, 2026-12-24) |
| T441 | Implement centrifuge solids separation and energy/throughput model. | T159B2 | done (Claude, 2026-12-24) |
| T442 | Implement baghouse filtration efficiency and pressure drop. | T159B2 | done (Claude, 2026-12-24) |
| T443 | Implement electrostatic precipitator collection efficiency with justified model. | T159B2 | done (Claude, 2026-12-24) |
| T444 | Implement crusher size reduction and power requirement. | T159B2 | done (Claude, 2026-12-24) |
| T445 | Implement grinder product PSD and energy demand. | T159B2 | done (Claude, 2026-12-24) |
| T446 | Implement screening/classification with size-dependent split. | T159B2 | done (Claude, 2026-12-24) |
| T447 | Implement sedimentation/thickener solids and liquid balances. | T159B2 | done (Claude, 2026-12-24) |
| T448 | Implement solids washing with liquid/solute recovery balances. | T159B2 | done (Claude, 2026-12-24) |
| T449 | Couple filter geometry, cake resistance and duty/time/throughput to the existing filter unit. | T159B2 | done (Claude, 2026-12-24) |

### Membranes and adsorption (P3)

| ID | Scope | Related work | Status |
|---|---|---|---|
| T450 | Integrate gas membrane permeation and phase/material balances into flowsheet. | T159C | done (unit `gas_membrane`: four flow patterns, feed and bore pressure drop, adiabatic; checked with Geankoplis 13.4 to 13.6) |
| T451 | Model staged membrane separation with coupled pressure and recycle cases. | T159C | done (stages joined on the flowsheet with compressors and recycle; example `two-stage-co2-membranes`, within 0.05 % of the CO₂ that CHEMCAD captures; pressure drop inside fibres) |
| T452 | Implement reverse-osmosis membrane with water and solute transport and pressure work. | T159C | done (unit `reverse_osmosis`: solution–diffusion, film, osmotic pressure, pump and energy recovery; checked with Geankoplis and a measured plant) |
| T453 | Integrate adsorption column with flowsheet stream states. | T159C | done (unit `adsorption_beds`, means over a cycle, competitive isotherms) |
| T454 | Audit competitive multicomponent adsorption and extend where unsupported. | T159C | done (audit: `separation.py` had one component only; new calculator `adsorption_mixture` with extended Langmuir, ideal adsorbed solution and breakthrough; 16 measured mixtures) |
| T455 | Model adsorbent regeneration and cyclic recovery with energy balances. | T159C | done (regeneration by hot gas with its heat balance or by pressure with purge; taken to equilibrium, see `docs/VALIDATION.md`) |

### Hydraulics and pressure networks (P1)

| ID | Scope | Related work | Status |
|---|---|---|---|
| T456 | Extend simultaneous pressure-flow network from liquid to compressible gas. | T205 | done (Claude, 2026-12-24) |
| T457 | Extend pressure-flow network to validated two-phase flow. | T204, T205 | done (Claude, 2026-12-24); checked against exact limits and balances, no published two-phase network with complete data was found |
| T458 | Audit reverse-flow handling and verify signed pressure losses and mass balances. | T205 | done (Claude, 2026-12-24) |
| T459 | Model time-dependent pipe flow with inventories and independently checked transients. | T205 | done (Claude, 2026-12-24) |
| T460 | Integrate pressure/flow network nodes as flowsheet units with consistent pressure specs. | T205 | done (Claude, 2026-12-24) |
| T461 | Embed pump head/efficiency/NPSH curve rating in flowsheet rather than separate analysis. | T200, T201 | done (Claude, 2026-12-24) |
| T462 | Embed compressor speed map and operating limits in flowsheet. | T202, T203 | done (Claude, 2026-12-24) |
| T463 | Audit parallel pump operating points and flow sharing; verify network benchmark. | T201, T205 | done (Claude, 2026-12-24) |
| T464 | Audit series pump operating points; verify network benchmark. | T201, T205 | done (Claude, 2026-12-24) |
| T465 | Implement sourced steam-jet ejector performance model; block until suitable experimental/vendor data are available. | T215 | done (Claude, 2026-12-24) |
| T466 | Audit orifice sizing/rating modes and applicability. | T118 | done (Claude, 2026-12-24) |
| T467 | Integrate control-valve Cv/Kv rating and opening into flowsheet. | T118, T235 | done (Claude, 2026-12-24) |
| T468 | Extend choked-flow and cavitation checks for valves with valid ranges. | T118 | done (Claude, 2026-12-24) |
| T469 | Expand independently sourced pump performance data under existing task; illustrative curves are not certified. | T300; PR #280 | linked (existing task; do not duplicate) |
| T470 | Expand sourced compressor maps under existing task; distinguish illustrative endpoints from verified surge/choke. | T301; PR #281 | linked (existing task; do not duplicate) |

### Dynamics and control (P2)

| ID | Scope | Related work | Status |
|---|---|---|---|
| T471 | Implement material and energy inventories inside units, not only upstream stream lags. | T159F2, T230 | done (Claude, 2026-12-24) |
| T472 | Implement dynamic flash vessel with inventory and pressure coupling. | T159F2 | done (Claude, 2026-12-24) |
| T473 | Implement dynamic separator phase inventories and outlet flows. | T159F2 | done (Claude, 2026-12-24) |
| T474 | Implement dynamic storage tank mass, level and thermal balance. | T159F2 | done (Claude, 2026-12-24) |
| T475 | Implement dynamic CSTR species and energy balances. | T159F2, T17 | done (Claude, 2026-12-24) |
| T476 | Implement dynamic PFR axial inventories and time integration. | T159F2, T17 | done (Claude, 2026-12-24) |
| T477 | Implement dynamic distillation column with stage holdup and energy balances. | T159F2, T15 | done (Claude, 2026-12-24) |
| T478 | Implement dynamic heat exchanger with thermal inventories. | T159F2, T20 | done (Claude, 2026-12-24) |
| T479 | Model dynamic reboiler liquid inventory and duty response. | T159F2 | done (Claude, 2026-12-24) |
| T480 | Model dynamic condenser vapor/liquid inventory and thermal response. | T159F2 | done (Claude, 2026-12-24) |
| T481 | Couple dynamic vessel pressure to material/energy inventories and outlet hydraulics. | T159F2 | done (Claude, 2026-12-24) |
| T482 | Calculate liquid level from inventory, geometry and flow. | T159F2 | done (Claude, 2026-12-24) |
| T483 | Couple dynamic vapor-liquid equilibrium with instantaneous or finite transfer assumptions as validated. | T159F2, T112 | done (Claude, 2026-12-24) |
| T484 | Integrate full PID behavior including derivative and anti-windup into dynamic flowsheet. | T231, T240 | done (Claude, 2026-12-24) |
| T485 | Implement pressure-driven dynamics with coupled network flows and phase balances. | T159F2, T205 | done (Claude, 2026-12-24) |
| T486 | Add reusable time-delay behavior for process signals/streams as appropriate. | T236 | done (Claude, 2026-12-24) |
| T487 | Extend dynamic schedules to event-based switches and termination conditions. | T237, T238 | done (Claude, 2026-12-24) |
| T488 | Implement a consistent differential-algebraic equation solver for dynamic flowsheets. | T286, T159F2 | done (Claude, 2026-12-24) |
| T489 | Audit stiff numerical integration, error control and event handling against reference solutions. | T159F2 | done (Claude, 2026-12-24) |
| T490 | Initialize dynamic equipment inventories from a converged steady-state solution and validate consistency. | T159F2 | done (Claude, 2026-12-24) |

### Process safety and operability (P3)

| ID | Scope | Related work | Status |
|---|---|---|---|
| T491 | Extend relief modelling beyond the current preliminary tool to validated multiphase cases. | T159E, T205 | done (Claude, 2026-12-24) |
| T493 | Develop validated emergency depressurization model with standard applicability limits. | T159F2, T159E | done (Claude, 2026-12-24) |
| T494 | Develop validated transient blowdown calculations with inventory and boundary conditions. | T159F2, T159E | done (Claude, 2026-12-24) |
| T496 | Extend relief device performance rating and applicability checks. | T159E | done (Claude, 2026-12-24) |
| T497 | Audit coupled relief backpressure support, with independent reference cases. | T159E | done (Claude, 2026-12-24) |
| T498 | Audit bursting-disc sizing and applicability against appropriate sources. | T159E | done (Claude, 2026-12-24) |
| T499 | Develop validated flare-header hydraulic analysis for preliminary engineering. | T205, T159E | done (Claude, 2026-12-24) |

### Economics (P1)

| ID | Scope | Related work | Status |
|---|---|---|---|
| T502 | Expand independently sourced equipment purchase-cost correlations and range coverage. | T154, T307 | done (Claude, 2026-12-24) |
| T503 | Expand material correction factors with documented bases and limits. | T154, T307 | done (Claude, 2026-12-24) |
| T504 | Expand pressure correction factors with documented bases and limits. | T154, T307 | done (Claude, 2026-12-24) |
| T505 | Extend installed-cost factors by equipment class and size; distinguish purchase and installed estimates. | T154 | done (Claude, 2026-12-24) |
| T506 | Extend preliminary piping and instrumentation cost estimates. | T154, T281–T283 | done (Claude, 2026-12-24) |
| T507 | Expand operating and maintenance cost scenarios, with user-supplied sourced assumptions. | T241, T245 | done (Claude, 2026-12-24) |
| T508 | Apply uncertainty propagation to project capital cost and economics. | T159I1, T241 | done (Claude, 2026-12-24) |
| T509 | Couple equipment sizing/rating with economic constrained optimization. | T155, T294 | done (Claude, 2026-12-24) |

### Solver and numerical methods (P0)

| ID | Scope | Related work | Status |
|---|---|---|---|
| T510 | Complete full equation-oriented flowsheet solver through the existing task, beyond simultaneous modular recycles and studies. | T286 | linked (existing task; do not duplicate) |
| T511 | Expose unit equations and solve coupled unit constraints simultaneously; coordinate within T286. | T286 | done (Claude): D453 |
| T512 | Extend verified automatic/analytic Jacobians to open unit equations. | T288, T286 | done (Claude): exact for mixer, splitters, heater, valve and flash through the implicit function theorem; by moved inlets for the other units (D453) |
| T513 | Benchmark sparse solver scaling on increasing flowsheet sizes and stiffness. | T287, T286 | done (Claude Duet): balances of plants up to 25,000 units; time grows with the size, the error stays below 1e-13 |
| T514 | Audit phase-stability coverage and validate against independent equilibrium cases. | T112, T188 | done (Claude): every stream is searched for a second liquid where a pair of its components can split (D452) |
| T515 | Improve multiphase flash convergence while preserving material/energy closure and original tolerances. | T112, T286 | done (Claude): activity models (D451), hydrocarbon–water and three phases (D452) |
| T516 | Audit and verify convergence across phase appearance/disappearance. | T112, T286 | done (Claude): scan of 26 mixtures from bubble to dew point; faults fixed (D451, D452); cryogenic mixtures with hydrogen or ammonia stay open (T1070) |
| T517 | Audit detection of multiple steady-state solutions with independently reproducible cases. | T286, T289 | done (Claude Duet): the stirred tank warns and lets you choose; the simultaneous solution searches loops. Nothing was detected before (D643) |
| T518 | Extend recycle convergence benchmarks to larger coupled loops, with diagnostics. | T290, T296 | done (Claude Duet; D640 to D642) |
| T519 | Extend simultaneous solver to solids and electrolyte inventory/constraints. | T159B2, T187B, T286 | done (Claude, 2026-12-24) |
| T520 | Extend nonlinear constrained optimization robustness and scaling; validate infeasible cases. | T155, T294 | done (Claude Duet; D644) |

### Independent validation (P0)

| ID | Scope | Related work | Status |
|---|---|---|---|
| T521 | Benchmark high-pressure gas mixtures against independent measurements. | T315C | done (Claude Duet; dew points of a natural gas and CO₂ with water to 17.5 MPa) |
| T522 | Benchmark multicomponent VLE against independent experimental data. | T315C | done (Claude; 151 ternary data sets of ThermoML and four ternary cases of the Validation Center) |
| T523 | Benchmark multicomponent VLLE against independent experimental data. | T315C | done (Claude Duet; water, ethanol and n-hexane) |
| T524 | Benchmark electrolyte speciation across documented conditions beyond initial cases. | T315C, T197 | done (Claude Duet; pH of buffers and dissolved gases; no open table of measured ion concentrations found) |
| T525 | Benchmark natural gas and petroleum-fraction properties against independent data. | T315C, T121, T190 | done (Claude Duet; natural gas; no measured petroleum fraction with complete data found) |
| T526 | Benchmark absorbers and strippers using independent industrial or published cases. | T315C, T116A | done (Claude Duet): two field tests of oil absorbers in the Validation Center; no measured stripper with all inputs was found |
| T527 | Benchmark rigorous multicomponent distillation against independent published results. | T315C, T115 | done (Claude Duet): plant data of a butane splitter and a CHEMCAD depropanizer in the Validation Center, ChemSep in `test_val_columns.py` |
| T528 | Benchmark rate-based columns against independent measurements. | T315C, T159J2 | done (Claude Duet): measured heights of two sheet packings, `test_val_columns.py`; no measured tray column with all inputs was found |
| T529 | Benchmark packed-bed and fluidized-bed reactors against independent data. | T315C, T224, T225 | done (ammonia synthesis within 0.5 % NH₃; fluidised bed 17 % against 22 % measured; `test_measured_equipment.py`) |
| T530 | Verify exchanger design/rating against independently available equipment performance data. | T315C, T208 | done (MSRE exchanger −5 % (Kern) and +8 % (Bell–Delaware); plain tubes −21 %; `test_measured_equipment.py`) |
| T531 | Validate pump and compressor predicted performance against independently sourced measurements. | T315C, T300, T301 | done (NASA compressor stage and ORNL pump; similarity laws within 1 %; `test_measured_equipment.py`) |
| T532 | Validate two-phase piping against independent measurements. | T315C, T204 | done (53 runs with air and water; Beggs–Brill on average 34 % high; `test_measured_equipment.py`) |
| T533 | Validate solids separation equipment against measured cases. | T315C, T159B2 | done (cyclone drop 13 to 33 % high; hydrocyclone split 1.7 to 1.9 times too high, a known gap; `test_measured_equipment.py`) |
| T534 | Validate dynamic processes against exact and independent published transient cases. | T315C, T159F2 | done (Claude, 2026-12-24) |
| T535 | Benchmark large plant flowsheets with multiple coupled recycles. | T315C, T286 | done (Claude Duet): rows of coupled sections and of hydrodealkylation loops, `engine/scripts/large_flowsheets.py` |
| T536 | Validate equipment costing against independent source examples on comparable cost bases. | T315C, T307 | done (NREL contractor prices: −5 to −85 %, known gaps; `test_measured_equipment.py`) |
| T537 | Compare equivalent CHEMCAD, DWSIM and independent experimental reference cases where inputs/data/permissions permit; retain documented differences. | T315C, T92 | done (Claude, D793): the HDA plant of CHEMCAD and the drums of DWSIM against measurements, `test_programs.py`; new CHEMCAD results stay open, they need a person with a licence |


## Calculation-by-calculation validation campaign (maintainer-requested 24 Dec 2026)

T538 records the requested 3,900-scenario target in [validation campaign](docs/VALIDATION_CAMPAIGN.md). Each suite below has a separate task and unique planned case-ID range in [the 3,900-slot registry](docs/validation_case_plan.csv). These are work items and planned fixture slots, not existing test results. Start each suite by auditing reusable tests and T315C, then implement only uncovered cases. The target is a planning baseline, not a reason to invent reference results or count duplicates. Existing and in-flight calculation suites can proceed when the calculation is available. Parity suites depend on the referenced T326–T537 scope and must be coordinated with original implementation tasks. Do not delay testing new models until the whole campaign is complete.

| ID | Scope | Related work | Status |
|---|---|---|---|
| T538 | Record 477 distinct validation/infrastructure tasks and a 3,900-slot scenario registry. | T315, T325 | done (ChatGPT; planning only; PR #285) |
| T539 | **Coverage inventory and test discovery.** Enumerate every implemented engine function, calculation mode, public runtime entry, spec combination and output quantity; link to exact test IDs. Reconcile omissions against the 257 current suites and 212 parity suites; create additional granular tasks for uncovered functions. | T315A–C, T538 | done (Claude, D490) |
| T540 | **Reference fixture schema.** Build on T315A: input units, model/version, expected values, reference/source and licence, uncertainty, absolute/relative tolerances, deterministic seed, and known deviations. Validate fixture schema and duplicate fingerprints. | T315A–C, T538 | done (Claude, D490) |
| T541 | **Automated per-calculation pytest runner.** Reuse existing tests and parametrized fixtures. Separate quick unit/negative/conservation tests from independent benchmark and slow scenarios; report each case ID without hiding failed values. | T315A–C, T538 | done (Claude, D490) |
| T542 | **Cross-simulator comparison runner.** Extend T315C and existing DWSIM shadow workflow only for supported mappings. Import user-authorized CHEMCAD output fixtures (no proprietary software/data retrieval) and compare equivalent specifications, model parameters and reference states. | T315A–C, T538 | done (Claude, D491) |
| T543 | **Validation Center campaign tracking.** Extend T315B to show category/suite/case, verified fixtures, passed/failed/blocked/not run and reference. Distinguish total targets from real executed cases; display per-value error and units. | T315A–C, T538 | done (Claude, D494) |
| T544 | **CI regression and scheduled campaign.** Required fast regression gates on PRs; sharded slow independent benchmarks on protected workflow/schedule after approved setup; archive machine-readable summaries and keep failures visible. Do not disable existing tests or branch protection. | T315A–C, T538 | done (Claude, D493) |
| T545 | **Stress and determinism harness.** Set justified complexity/time/memory budgets per environment; seed repeatable cases; compare native and browser, recycle stability, step-size/grid refinement and failure diagnostics. Do not call repeated identical executions distinct scenarios. | T315A–C, T538 | done (Claude, D493) |
| T546 | **Validation release audit and evidence.** Review per-calculation coverage, independent data, unresolved failures, applicability ranges, licensed reference access, qualified safety review and actual execution logs. Publish a versioned coverage report, not an unsupported commercial-parity claim. | T315A–C, T538 | done (Claude, D494) |

### Validation suites: Thermodynamic and physical properties (1000 planned scenarios)

| ID | Calculation-specific validation suite | Source calculation/task | Planned case IDs | Status |
|---|---|---|---|---|
| T547 | Existing/in-flight calculation test: Ideal gas / Raoult property method; pressure, fugacity and ideal limits | T04 | VAL-TH-0001–VAL-TH-0013 (13) | done (Claude Duet): 13 of 13 cases linked |
| T548 | Existing/in-flight calculation test: Peng-Robinson EOS; Z roots, fugacity, departure enthalpy and density | T04,T180 | VAL-TH-0014–VAL-TH-0026 (13) | done (Claude Duet): 13 of 13 cases linked |
| T549 | Existing/in-flight calculation test: SRK EOS; Z roots, fugacity, departure enthalpy and density | T04,T180 | VAL-TH-0027–VAL-TH-0039 (13) | done (Claude Duet): 13 of 13 cases linked |
| T550 | Existing/in-flight calculation test: NRTL activity coefficients; binary and multicomponent excess properties | T12,T181 | VAL-TH-0040–VAL-TH-0052 (13) | done (Claude Duet): 13 of 13 cases linked |
| T551 | Existing/in-flight calculation test: UNIQUAC activity coefficients; r/q consistency and excess properties | T21,T181 | VAL-TH-0053–VAL-TH-0065 (13) | done (Claude Duet): 13 of 13 cases linked |
| T552 | Existing/in-flight calculation test: Wilson activity coefficients and miscible liquid limits | T147A,T181 | VAL-TH-0066–VAL-TH-0078 (13) | done (Claude Duet): 13 of 13 cases linked |
| T553 | Existing/in-flight calculation test: Original UNIFAC activity coefficients and group assignment | T110,T185 | VAL-TH-0079–VAL-TH-0091 (13) | done (Claude Duet): 13 of 13 cases linked |
| T554 | Existing/in-flight calculation test: Dortmund UNIFAC activity coefficients and group interactions | T110,T185 | VAL-TH-0092–VAL-TH-0104 (13) | done (Claude Duet): 13 of 13 cases linked |
| T555 | Existing/in-flight calculation test: IAPWS-IF97 water and steam properties, regions, enthalpy and saturation | T111 | VAL-TH-0105–VAL-TH-0117 (13) | done (Claude Duet): 12 of 13 cases linked |
| T556 | Existing/in-flight calculation test: Henry law dissolved gas solubility and temperature response | T147A,T183 | VAL-TH-0118–VAL-TH-0130 (13) | done (Claude Duet): 13 of 13 cases linked |
| T557 | Existing/in-flight calculation test: PC-SAFT density, compressibility, fugacity and association | T188 | VAL-TH-0131–VAL-TH-0143 (13) | done (Claude Duet): 13 of 13 cases linked |
| T558 | Existing/in-flight calculation test: CPA mixture association and water-hydrocarbon mutual solubility | T188 | VAL-TH-0144–VAL-TH-0156 (13) | done (Claude Duet): 13 of 13 cases linked |
| T559 | Existing/in-flight calculation test: PRSV pure-component vapor-pressure fitting and saturation | T189 | VAL-TH-0157–VAL-TH-0169 (13) | done (Claude Duet): 13 of 13 cases linked |
| T560 | Existing/in-flight calculation test: GERG-2008 single-phase natural-gas properties | T190 | VAL-TH-0170–VAL-TH-0182 (13) | done (Claude Duet): 13 of 13 cases linked |
| T561 | Existing/in-flight calculation test: Lee-Kesler-Plocker EOS and caloric derivatives when merged | T159H | VAL-TH-0183–VAL-TH-0195 (13) | done (Claude Duet): 13 of 13 cases linked |
| T562 | Existing/in-flight calculation test: Hayden-OConnell vapor fugacity when implemented | T191 | VAL-TH-0196–VAL-TH-0208 (13) | done (Claude Duet): 13 of 13 cases linked |
| T563 | Existing/in-flight calculation test: Stream molar mass, molar/mass/volumetric flow transformations | T140A | VAL-TH-0209–VAL-TH-0220 (12) | done (Claude Duet): 12 of 12 cases linked |
| T564 | Existing/in-flight calculation test: Mixture density and volume basis, phase-specific densities | T140A | VAL-TH-0221–VAL-TH-0232 (12) | done (Claude Duet): 12 of 12 cases linked |
| T565 | Existing/in-flight calculation test: Mixture enthalpy and entropy reference states, consistency | T140A | VAL-TH-0233–VAL-TH-0244 (12) | done (Claude Duet): 12 of 12 cases linked |
| T566 | Existing/in-flight calculation test: Mixture isobaric heat capacity and derivative consistency | T140A | VAL-TH-0245–VAL-TH-0256 (12) | done (Claude Duet): 11 of 12 cases linked |
| T567 | Existing/in-flight calculation test: Mixture viscosity, pure/mixture limits and unsupported phase warnings | T140A | VAL-TH-0257–VAL-TH-0268 (12) | done (Claude Duet): 9 of 12 cases linked |
| T568 | Existing/in-flight calculation test: User-defined pure properties, Joback group estimates and provenance | T149A | VAL-TH-0269–VAL-TH-0280 (12) | done (Claude Duet): 12 of 12 cases linked |
| T569 | Existing/in-flight calculation test: Vapor pressure: Antoine and supported DIPPR-type correlations | T186 | VAL-TH-0281–VAL-TH-0292 (12) | done (Claude Duet): 12 of 12 cases linked |
| T570 | Existing/in-flight calculation test: Pure-component liquid and gas heat-capacity correlations | T186 | VAL-TH-0293–VAL-TH-0304 (12) | done (Claude Duet): 12 of 12 cases linked |
| T571 | Existing/in-flight calculation test: Pure-component liquid and gas density correlations | T186 | VAL-TH-0305–VAL-TH-0316 (12) | done (Claude Duet): 12 of 12 cases linked |
| T572 | Existing/in-flight calculation test: Pure-component viscosity correlations | T186 | VAL-TH-0317–VAL-TH-0328 (12) | done (Claude Duet): 11 of 12 cases linked |
| T573 | Existing/in-flight calculation test: Supported thermal conductivity and other transport-property correlations | T186 | VAL-TH-0329–VAL-TH-0340 (12) | done (Claude Duet): 11 of 12 cases linked |
| T574 | Existing/in-flight calculation test: Formation enthalpy and Gibbs energy data, reaction reference consistency | T184 | VAL-TH-0341–VAL-TH-0352 (12) | done (Claude Duet): 8 of 12 cases linked |
| T575 | Existing/in-flight calculation test: Fuller gas binary diffusivity | T198,T309 | VAL-TH-0353–VAL-TH-0364 (12) | done (Claude Duet): 12 of 12 cases linked |
| T576 | Existing/in-flight calculation test: Chapman-Enskog gas binary diffusivity | T198,T309 | VAL-TH-0365–VAL-TH-0376 (12) | done (Claude Duet): 12 of 12 cases linked |
| T577 | Existing/in-flight calculation test: Wilke-Chang dilute liquid diffusivity | T198 | VAL-TH-0377–VAL-TH-0388 (12) | done (Claude Duet): 9 of 12 cases linked |
| T578 | Existing/in-flight calculation test: Vignes liquid-mixture diffusivity | T198 | VAL-TH-0389–VAL-TH-0400 (12) | done (Claude Duet): 9 of 12 cases linked |
| T579 | Existing/in-flight calculation test: Sherwood/mass-transfer film correlations by supported geometry | T310 | VAL-TH-0401–VAL-TH-0412 (12) | done (Claude Duet): 12 of 12 cases linked |
| T580 | Existing/in-flight calculation test: TBP petroleum cut pseudo-component characterization | T121 | VAL-TH-0413–VAL-TH-0424 (12) | done (Claude Duet): 12 of 12 cases linked |
| T581 | Existing/in-flight calculation test: ASTM D86 petroleum cut pseudo-component characterization | T121 | VAL-TH-0425–VAL-TH-0436 (12) | done (Claude Duet): 12 of 12 cases linked |
| T582 | Existing/in-flight calculation test: Property method model comparison and equivalent-input handling | T199 | VAL-TH-0437–VAL-TH-0448 (12) | done (Claude Duet): 11 of 12 cases linked |
| T583 | Existing/in-flight calculation test: NRTL binary regression, residuals, uncertainty | T150A,T182 | VAL-TH-0449–VAL-TH-0460 (12) | done (Claude Duet): 12 of 12 cases linked |
| T584 | Existing/in-flight calculation test: Wilson binary regression, residuals, uncertainty | T150A,T182 | VAL-TH-0461–VAL-TH-0472 (12) | done (Claude Duet): 12 of 12 cases linked |
| T585 | Existing/in-flight calculation test: UNIQUAC binary regression, residuals, uncertainty | T150A,T182 | VAL-TH-0473–VAL-TH-0484 (12) | done (Claude Duet): 12 of 12 cases linked |
| T586 | Existing/in-flight calculation test: Cubic-EOS binary interaction regression and uncertainty | T150A,T182 | VAL-TH-0485–VAL-TH-0496 (12) | done (Claude Duet): 12 of 12 cases linked |
| T587 | Existing/in-flight calculation test: Property data quality, estimated/missing/range warnings | T314 | VAL-TH-0497–VAL-TH-0508 (12) | done (Claude Duet): 11 of 12 cases linked |
| T588 | Parity verification/coverage: Integrate PRSV as a flowsheet property method; validate mixture flashes and caloric results. | T326 | VAL-TH-0509–VAL-TH-0520 (12) | done (Claude Duet): 12 of 12 cases linked |
| T589 | Parity verification/coverage: Resolve PSRK mixture fugacity derivatives; validate independently before reopening. | T327 | VAL-TH-0521–VAL-TH-0532 (12) | done (Claude Duet): 12 of 12 cases linked |
| T590 | Parity verification/coverage: Complete Lee-Kesler-Plocker mixture EOS under the existing task; confirm flash and caloric limits. | T328 | VAL-TH-0533–VAL-TH-0544 (12) | done (Claude Duet): 12 of 12 cases linked; two known gaps, T1310 and T1311 |
| T591 | Parity verification/coverage: Implement BWRS mixture EOS with independently sourced coefficients and property/flash tests. | T329 | VAL-TH-0545–VAL-TH-0556 (12) | done (Claude Duet): 12 of 12 cases linked |
| T592 | Parity verification/coverage: Audit API-SRK support; implement the documented variant only if required and absent. | T330 | VAL-TH-0557–VAL-TH-0568 (12) | done (Claude Duet): 7 of 12 cases linked; API-SRK is not in the engine (D405), the cases test the reason |
| T593 | Parity verification/coverage: Audit modified SRK variants and source-backed parameter requirements. | T331 | VAL-TH-0569–VAL-TH-0580 (12) | done (Claude Duet): 7 of 12 cases linked; modified SRK is not in the engine (D405), the cases test the reason |
| T594 | Parity verification/coverage: Implement Grayson-Streed petroleum K-value model with applicable range tests. | T332 | VAL-TH-0581–VAL-TH-0592 (12) | done (Claude Duet): 12 of 12 cases linked; no measured K-values found that can be opened; 6 % too high vapour pressure at 0.9 Tc |
| T596 | Parity verification/coverage: Check Van Laar activity model coverage; add binary VLE calculations if absent. | T334 | VAL-TH-0605–VAL-TH-0616 (12) | done (Claude Duet): 12 of 12 cases linked; exactly at an azeotrope the bubble point needs T515 (#308) |
| T597 | Parity verification/coverage: Check Margules activity model coverage; add supported activity formulations if absent. | T335 | VAL-TH-0617–VAL-TH-0628 (12) | done (Claude Duet): 12 of 12 cases linked |
| T598 | Parity verification/coverage: Implement Flory-Huggins solution activity model with polymer/solvent benchmarks. | T336 | VAL-TH-0629–VAL-TH-0640 (12) | done (Claude Duet): 10 of 12 cases linked |
| T599 | Parity verification/coverage: Check Scatchard-Hildebrand regular-solution coverage; add validated mixture model if absent. | T337 | VAL-TH-0641–VAL-TH-0652 (12) | done (Claude Duet): 11 of 12 cases linked |
| T600 | Parity verification/coverage: Check volume-translated Peng-Robinson density and caloric consistency; close missing functionality. | T338 | VAL-TH-0653–VAL-TH-0664 (12) | done (Claude Duet): 12 of 12 cases linked |
| T601 | Parity verification/coverage: Audit user-defined K-value correlations and safe extension interfaces. | T339 | VAL-TH-0665–VAL-TH-0676 (12) | done (Claude Duet): 9 of 12 cases linked |
| T602 | Parity verification/coverage: Audit polynomial K-value correlations with documented units and range checks. | T340 | VAL-TH-0677–VAL-TH-0688 (12) | done (Claude Duet): 9 of 12 cases linked |
| T603 | Parity verification/coverage: Audit tabulated K-value interpolation with bounds and warnings. | T341 | VAL-TH-0689–VAL-TH-0700 (12) | done (Claude Duet): 9 of 12 cases linked |
| T604 | Parity verification/coverage: Extend GERG-2008 beyond the current single-phase analysis tool where validated phase-equilibrium and flowsheet use is supported. | T342 | VAL-TH-0701–VAL-TH-0712 (12) | done (Claude Duet): 11 of 12 cases linked |
| T605 | Parity verification/coverage: Audit separate equilibrium and enthalpy model selection; validate consistent reference states. | T343 | VAL-TH-0713–VAL-TH-0724 (12) | done (Claude Duet): 10 of 12 cases linked |
| T606 | Parity verification/coverage: Audit local unit-level thermodynamic model overrides and stream reflashing. | T344 | VAL-TH-0725–VAL-TH-0736 (12) | done (Claude Duet): 9 of 12 cases linked |
| T607 | Parity verification/coverage: Audit multiple BIP sets and selection per model/unit. | T345 | VAL-TH-0737–VAL-TH-0748 (12) | done (Claude Duet): 7 of 12 cases linked |
| T608 | Parity verification/coverage: Extend measured/regressed Peng-Robinson BIPs with source, temperature and applicable range. | T360 | VAL-TH-0749–VAL-TH-0760 (12) | done (Claude): 12 of 12 cases linked |
| T609 | Parity verification/coverage: Extend measured/regressed SRK BIPs with source, temperature and applicable range. | T361 | VAL-TH-0761–VAL-TH-0772 (12) | done (Claude): 10 of 12 cases linked |
| T610 | Parity verification/coverage: Expand NRTL interaction parameter pairs and distinguish estimated values. | T362 | VAL-TH-0773–VAL-TH-0784 (12) | done (Claude): 12 of 12 cases linked |
| T611 | Parity verification/coverage: Expand Wilson parameter pairs and applicable temperature ranges. | T363 | VAL-TH-0785–VAL-TH-0796 (12) | done (Claude): 12 of 12 cases linked |
| T612 | Parity verification/coverage: Expand UNIQUAC parameter pairs and ensure consistent r/q conventions. | T364 | VAL-TH-0797–VAL-TH-0808 (12) | done (Claude): 12 of 12 cases linked |
| T613 | Parity verification/coverage: Expand original and Dortmund UNIFAC groups and interactions with documented provenance. | T365 | VAL-TH-0809–VAL-TH-0820 (12) | done (Claude): 12 of 12 cases linked |
| T614 | Parity verification/coverage: Expand temperature-dependent interaction parameters and document equation conventions. | T366 | VAL-TH-0821–VAL-TH-0832 (12) | done (Claude): 11 of 12 cases linked |
| T615 | Parity verification/coverage: Expand validated PC-SAFT/CPA cross-interaction parameters, accounting for association limitations. | T367 | VAL-TH-0833–VAL-TH-0844 (12) | done (Claude): 12 of 12 cases linked |
| T616 | Parity verification/coverage: Extend experimental Henry constants for nonaqueous solvents and temperature ranges. | T368 | VAL-TH-0845–VAL-TH-0856 (12) | done (Claude): 12 of 12 cases linked |
| T617 | Parity verification/coverage: Expand sourced standard formation enthalpy records. | T369 | VAL-TH-0857–VAL-TH-0868 (12) | done (Claude Duet): 12 of 12 cases linked |
| T618 | Parity verification/coverage: Expand sourced Gibbs formation energy records. | T370 | VAL-TH-0869–VAL-TH-0880 (12) | done (Claude Duet): 11 of 12 cases linked |
| T619 | Parity verification/coverage: Audit and extend pure-component property regression including residuals and uncertainty. | T371 | VAL-TH-0881–VAL-TH-0892 (12) | done (Claude Duet): 9 of 12 cases linked |
| T620 | Parity verification/coverage: Expand vapor-pressure correlations and documented validity ranges. | T372 | VAL-TH-0893–VAL-TH-0904 (12) | done (Claude Duet): 12 of 12 cases linked |
| T621 | Parity verification/coverage: Expand heat-capacity correlations and documented validity ranges. | T373 | VAL-TH-0905–VAL-TH-0916 (12) | done (Claude Duet): 11 of 12 cases linked |
| T622 | Parity verification/coverage: Validate density and viscosity of pure fluids and mixtures independently, including pressure effects. | T374 | VAL-TH-0917–VAL-TH-0928 (12) | done (Claude Duet): 11 of 12 cases linked |
| T623 | Parity verification/coverage: Extend and validate mixture thermal conductivity correlations. | T375 | VAL-TH-0929–VAL-TH-0940 (12) | done (Claude Duet): 8 of 12 cases linked |
| T624 | Parity verification/coverage: Audit and validate surface tension mixture models. | T376 | VAL-TH-0941–VAL-TH-0952 (12) | done (Claude Duet): 7 of 12 cases linked |
| T625 | Parity verification/coverage: Expand experimental binary diffusion measurements and associated ranges under existing task. | T377 | VAL-TH-0953–VAL-TH-0964 (12) | done (Claude Duet): 10 of 12 cases linked |
| T626 | Parity verification/coverage: Expand solvent/temperature solubility records under existing task; no unsupported extrapolation. | T378 | VAL-TH-0965–VAL-TH-0976 (12) | done (Claude Duet): 9 of 12 cases linked |
| T627 | Parity verification/coverage: Benchmark high-pressure gas mixtures against independent measurements. | T521 | VAL-TH-0977–VAL-TH-0988 (12) | done (Claude Duet): 11 of 12 cases linked |
| T628 | Parity verification/coverage: Benchmark natural gas and petroleum-fraction properties against independent data. | T525 | VAL-TH-0989–VAL-TH-1000 (12) | done (Claude Duet): 7 of 12 cases linked |

### Validation suites: Phase equilibria and special separations (500 planned scenarios)

| ID | Calculation-specific validation suite | Source calculation/task | Planned case IDs | Status |
|---|---|---|---|---|
| T629 | Existing/in-flight calculation test: TP flash, vapor fraction and component closure | T04 | VAL-PH-0001–VAL-PH-0011 (11) | done (Claude Duet): 11 of 11 cases linked |
| T630 | Existing/in-flight calculation test: PQ / pressure-vapor-fraction flash, specified fraction | T04 | VAL-PH-0012–VAL-PH-0022 (11) | done (Claude Duet): 11 of 11 cases linked |
| T631 | Existing/in-flight calculation test: PH flash / isenthalpic inversion | T04 | VAL-PH-0023–VAL-PH-0033 (11) | done (Claude Duet): 11 of 11 cases linked |
| T632 | Existing/in-flight calculation test: Bubble point and dew point at fixed pressure | T04 | VAL-PH-0034–VAL-PH-0044 (11) | done (Claude Duet): 11 of 11 cases linked |
| T633 | Existing/in-flight calculation test: Bubble pressure and dew pressure at fixed temperature | T04,T143A | VAL-PH-0045–VAL-PH-0055 (11) | done (Claude Duet): 11 of 11 cases linked |
| T634 | Existing/in-flight calculation test: Three-phase VLLE flash material and phase closure | T112 | VAL-PH-0056–VAL-PH-0066 (11) | done (Claude Duet): 11 of 11 cases linked |
| T635 | Existing/in-flight calculation test: Liquid-liquid decanter tie-line and split | T112 | VAL-PH-0067–VAL-PH-0077 (11) | done (Claude Duet): 11 of 11 cases linked |
| T636 | Existing/in-flight calculation test: Binary T-x-y diagram and azeotrope | T143A | VAL-PH-0078–VAL-PH-0088 (11) | done (Claude Duet): 11 of 11 cases linked |
| T637 | Existing/in-flight calculation test: Binary P-x-y diagram and azeotrope | T143A | VAL-PH-0089–VAL-PH-0099 (11) | done (Claude Duet): 11 of 11 cases linked |
| T638 | Existing/in-flight calculation test: P-T phase envelope critical point and extrema | T143A,T196 | VAL-PH-0100–VAL-PH-0110 (11) | done (Claude Duet): 10 of 11 cases linked |
| T639 | Existing/in-flight calculation test: Quality lines and critical locus branch tracking | T196 | VAL-PH-0111–VAL-PH-0121 (11) | done (Claude Duet): 10 of 11 cases linked |
| T640 | Existing/in-flight calculation test: Ternary LLE tie lines and plait point | T152A | VAL-PH-0122–VAL-PH-0132 (11) | done (Claude Duet): 11 of 11 cases linked |
| T641 | Existing/in-flight calculation test: Residue curves, distillation boundaries and heteroazeotropes | T152A,T152C | VAL-PH-0133–VAL-PH-0143 (11) | done (Claude Duet): 9 of 11 cases linked |
| T642 | Existing/in-flight calculation test: Solid-liquid eutectic diagram | T194 | VAL-PH-0144–VAL-PH-0154 (11) | done (Claude Duet): 10 of 11 cases linked |
| T643 | Existing/in-flight calculation test: Solid solubility versus temperature and solvent | T194,T311 | VAL-PH-0155–VAL-PH-0165 (11) | done (Claude Duet): 10 of 11 cases linked |
| T644 | Existing/in-flight calculation test: Pitzer aqueous activity coefficients and pH | T187 | VAL-PH-0166–VAL-PH-0176 (11) | done (Claude Duet): 10 of 11 cases linked |
| T645 | Existing/in-flight calculation test: Electrolyte solution density and boiling/freezing point | T187 | VAL-PH-0177–VAL-PH-0187 (11) | done (Claude Duet): 9 of 11 cases linked |
| T646 | Existing/in-flight calculation test: Electrolyte precipitation on cooling and evaporation | T187 | VAL-PH-0188–VAL-PH-0198 (11) | done (Claude Duet): 10 of 11 cases linked |
| T647 | Existing/in-flight calculation test: Electrolyte NRTL existing NaCl/KCl scope | T197,T324 | VAL-PH-0199–VAL-PH-0209 (11) | done (Claude Duet): 9 of 11 cases linked |
| T648 | Existing/in-flight calculation test: Methane hydrate equilibrium boundary when implemented | T195 | VAL-PH-0210–VAL-PH-0220 (11) | done (Claude Duet): 9 of 11 cases linked |
| T649 | Existing/in-flight calculation test: Gas membrane component permeation, retentate/permeate closure | T159C | VAL-PH-0221–VAL-PH-0231 (11) | done (Claude Duet): 11 of 11 cases linked |
| T650 | Existing/in-flight calculation test: Fixed-bed adsorption breakthrough curve and time | T159C | VAL-PH-0232–VAL-PH-0242 (11) | done (Claude Duet): 11 of 11 cases linked |
| T651 | Existing/in-flight calculation test: Component recovery splitter with recovery bounds | T145A | VAL-PH-0243–VAL-PH-0253 (11) | done (Claude Duet): 9 of 11 cases linked |
| T652 | Existing/in-flight calculation test: Countercurrent liquid-liquid extraction stages | T116C | VAL-PH-0254–VAL-PH-0264 (11) | done (Claude Duet): 11 of 11 cases linked |
| T653 | Parity verification/coverage: Extend electrolyte NRTL beyond the current limited NaCl/KCl conditions with sourced parameters and tests. | T346 | VAL-PH-0265–VAL-PH-0275 (11) | done (`test_electrolyte_fit.py`, `test_electrolyte_nrtl.py`; sources and limits in `docs/VALIDATION.md`) |
| T654 | Parity verification/coverage: Integrate Pitzer evaporation/crystallisation and remaining duties, mixed salts and recycle support in the existing task. | T347 | VAL-PH-0276–VAL-PH-0286 (11) | done (Claude, 2026-12-25): all 11 cases linked |
| T655 | Parity verification/coverage: Extend multicomponent ionic speciation, electroneutrality and activity-based equilibrium with independent benchmarks. | T348 | VAL-PH-0287–VAL-PH-0297 (11) | done (`test_speciation.py`, `test_electrolytes.py`; sources and limits in `docs/VALIDATION.md`) |
| T656 | Parity verification/coverage: Fit electrolyte interaction and reaction equilibrium parameters to measured data with uncertainty. | T349 | VAL-PH-0298–VAL-PH-0308 (11) | done (`test_electrolyte_fit.py`; sources and limits in `docs/VALIDATION.md`) |
| T657 | Parity verification/coverage: Couple electrolyte VLE with vapor/liquid material and energy balances. | T350 | VAL-PH-0309–VAL-PH-0319 (11) | done (`test_electrolyte_flash.py`; sources and limits in `docs/VALIDATION.md`) |
| T658 | Parity verification/coverage: Couple electrolyte solid precipitation and solution equilibria to streams and duties. | T351 | VAL-PH-0320–VAL-PH-0330 (11) | done (Claude, 2026-12-25): all 11 cases linked |
| T659 | Parity verification/coverage: Model amine gas sweetening (MEA, DEA, MDEA) with sourced speciation and equilibrium data. | T352 | VAL-PH-0331–VAL-PH-0340 (10) | done (`test_acid_gas.py`; sources and limits in `docs/VALIDATION.md`) |
| T660 | Parity verification/coverage: Model sour-water equilibria with dissolved ammonia and acid gases. | T353 | VAL-PH-0341–VAL-PH-0350 (10) | done (`test_acid_gas.py`; sources and limits in `docs/VALIDATION.md`) |
| T661 | Parity verification/coverage: Model TEG gas dehydration with validated water/glycol equilibria. | T354 | VAL-PH-0351–VAL-PH-0360 (10) | done (`test_glycol.py`; sources and limits in `docs/VALIDATION.md`) |
| T662 | Parity verification/coverage: Extend gas hydrate equilibrium from the current limited methane-water benchmark to justified mixtures/ranges. | T355 | VAL-PH-0361–VAL-PH-0370 (10) | linked (Duet; 8 of 10 cases) |
| T663 | Parity verification/coverage: Calculate solid CO2 equilibrium with independent phase-boundary data. | T356 | VAL-PH-0371–VAL-PH-0380 (10) | done (`test_solid_flash.py`; sources and limits in `docs/VALIDATION.md`) |
| T664 | Parity verification/coverage: Implement coupled vapor-liquid-solid flash with material and energy closure. | T357 | VAL-PH-0381–VAL-PH-0390 (10) | done (`test_solid_flash.py`; sources and limits in `docs/VALIDATION.md`) |
| T665 | Parity verification/coverage: Implement coupled vapor-liquid-liquid-solid equilibrium where supported by data. | T358 | VAL-PH-0391–VAL-PH-0400 (10) | done (`test_val_four_phases.py`, 10 of 10 cases linked) |
| T666 | Parity verification/coverage: Couple pH, speciation and precipitation to flowsheet unit balances and recycles. | T359 | VAL-PH-0401–VAL-PH-0410 (10) | done (Claude, 2026-12-25): all 10 cases linked |
| T667 | Parity verification/coverage: Integrate gas membrane permeation and phase/material balances into flowsheet. | T450 | VAL-PH-0411–VAL-PH-0420 (10) | done (8 of 10 cases linked; `test_membranes.py`; sources and limits in `docs/VALIDATION.md`) |
| T668 | Parity verification/coverage: Model staged membrane separation with coupled pressure and recycle cases. | T451 | VAL-PH-0421–VAL-PH-0430 (10) | done (5 of 10 cases linked; `test_membranes.py`; sources and limits in `docs/VALIDATION.md`) |
| T669 | Parity verification/coverage: Implement reverse-osmosis membrane with water and solute transport and pressure work. | T452 | VAL-PH-0431–VAL-PH-0440 (10) | done (10 of 10 cases linked; `test_membranes.py`; sources and limits in `docs/VALIDATION.md`) |
| T670 | Parity verification/coverage: Integrate adsorption column with flowsheet stream states. | T453 | VAL-PH-0441–VAL-PH-0450 (10) | done (6 of 10 cases linked; `test_adsorption.py`; sources and limits in `docs/VALIDATION.md`) |
| T671 | Parity verification/coverage: Audit competitive multicomponent adsorption and extend where unsupported. | T454 | VAL-PH-0451–VAL-PH-0460 (10) | done (9 of 10 cases linked; `test_adsorption.py`; sources and limits in `docs/VALIDATION.md`) |
| T672 | Parity verification/coverage: Model adsorbent regeneration and cyclic recovery with energy balances. | T455 | VAL-PH-0461–VAL-PH-0470 (10) | done (9 of 10 cases linked; `test_adsorption.py`; sources and limits in `docs/VALIDATION.md`) |
| T673 | Parity verification/coverage: Benchmark multicomponent VLE against independent experimental data. | T522 | VAL-PH-0471–VAL-PH-0480 (10) | done (Claude): 9 of 10 cases linked |
| T674 | Parity verification/coverage: Benchmark multicomponent VLLE against independent experimental data. | T523 | VAL-PH-0481–VAL-PH-0490 (10) | done (Claude Duet): 7 of 10 cases linked |
| T675 | Parity verification/coverage: Benchmark electrolyte speciation across documented conditions beyond initial cases. | T524 | VAL-PH-0491–VAL-PH-0500 (10) | done (Claude Duet): 7 of 10 cases linked |

### Validation suites: Distillation, mass transfer and batch separation (300 planned scenarios)

| ID | Calculation-specific validation suite | Source calculation/task | Planned case IDs | Status |
|---|---|---|---|---|
| T676 | Existing/in-flight calculation test: Fenske minimum stages | T09 | VAL-DS-0001–VAL-DS-0006 (6) | done (Claude Duet): 6 of 6 cases linked |
| T677 | Existing/in-flight calculation test: Underwood minimum reflux | T09 | VAL-DS-0007–VAL-DS-0012 (6) | done (Claude Duet): 6 of 6 cases linked |
| T678 | Existing/in-flight calculation test: Gilliland stage/reflux relation | T09 | VAL-DS-0013–VAL-DS-0018 (6) | done (Claude Duet): 6 of 6 cases linked |
| T679 | Existing/in-flight calculation test: Shortcut column key recovery, condenser temperature and pressure drop | T09 | VAL-DS-0019–VAL-DS-0024 (6) | done (Claude Duet): 5 of 6 cases linked |
| T680 | Existing/in-flight calculation test: Rigorous equilibrium-stage MESH column and stage profiles | T15,T16 | VAL-DS-0025–VAL-DS-0030 (6) | done (Claude Duet): 6 of 6 cases linked |
| T681 | Existing/in-flight calculation test: Partial condenser vapor/liquid distribution | T115A | VAL-DS-0031–VAL-DS-0036 (6) | done (Claude Duet): 6 of 6 cases linked |
| T682 | Existing/in-flight calculation test: Multiple independent feed stages | T115B | VAL-DS-0037–VAL-DS-0042 (6) | done (Claude Duet): 5 of 6 cases linked |
| T683 | Existing/in-flight calculation test: Liquid and vapor stage side draws | T115C | VAL-DS-0043–VAL-DS-0048 (6) | done (Claude Duet): 5 of 6 cases linked |
| T684 | Existing/in-flight calculation test: Pumparound heat and mass balance | T115D | VAL-DS-0049–VAL-DS-0054 (6) | done (Claude Duet): 5 of 6 cases linked |
| T685 | Existing/in-flight calculation test: Kettle reboiler equilibrium and duty | T115E | VAL-DS-0055–VAL-DS-0060 (6) | done (Claude Duet): 6 of 6 cases linked |
| T686 | Existing/in-flight calculation test: Thermosiphon reboiler circulation and duty | T115E | VAL-DS-0061–VAL-DS-0065 (5) | done (Claude Duet): 4 of 5 cases linked |
| T687 | Existing/in-flight calculation test: Product purity adjustment and unreachable purity behavior | T115F | VAL-DS-0066–VAL-DS-0070 (5) | done (Claude Duet): 5 of 5 cases linked |
| T688 | Existing/in-flight calculation test: Product recovery adjustment and unreachable recovery behavior | T115F | VAL-DS-0071–VAL-DS-0075 (5) | done (Claude Duet): 5 of 5 cases linked |
| T689 | Existing/in-flight calculation test: Isothermal multistage absorber | T116A | VAL-DS-0076–VAL-DS-0080 (5) | done (Claude Duet): 5 of 5 cases linked |
| T690 | Existing/in-flight calculation test: Isothermal multistage stripper | T116A | VAL-DS-0081–VAL-DS-0085 (5) | done (Claude Duet): 5 of 5 cases linked |
| T691 | Existing/in-flight calculation test: Solvent extractive distillation | T116B | VAL-DS-0086–VAL-DS-0090 (5) | done (Claude): 5 of 5 cases linked |
| T692 | Existing/in-flight calculation test: McCabe-Thiele construction including q-line, stages and minimum reflux | T144A | VAL-DS-0091–VAL-DS-0095 (5) | done (Claude Duet): 5 of 5 cases linked |
| T693 | Existing/in-flight calculation test: Sieve tray flooding and pressure drop | T156,T211 | VAL-DS-0096–VAL-DS-0100 (5) | done (Claude Duet): 5 of 5 cases linked |
| T694 | Existing/in-flight calculation test: Tray weeping and downcomer backup | T156,T211 | VAL-DS-0101–VAL-DS-0105 (5) | done (Claude Duet): 5 of 5 cases linked |
| T695 | Existing/in-flight calculation test: Tray layout geometry, areas, hole patterns and residence time | T211,T305 | VAL-DS-0106–VAL-DS-0110 (5) | done (Claude Duet): 5 of 5 cases linked |
| T696 | Existing/in-flight calculation test: Sieve tray liquid height and pressure-drop equation cases | T305,T324 | VAL-DS-0111–VAL-DS-0115 (5) | done (Claude Duet): 5 of 5 cases linked |
| T697 | Existing/in-flight calculation test: Packing flooding and pressure drop | T156,T159J | VAL-DS-0116–VAL-DS-0120 (5) | done (Claude Duet): 5 of 5 cases linked |
| T698 | Existing/in-flight calculation test: Packing mass-transfer height and HETP | T159J | VAL-DS-0121–VAL-DS-0125 (5) | done (Claude Duet): 5 of 5 cases linked |
| T699 | Existing/in-flight calculation test: Rate-based packed distillation with one feed | T159J2 | VAL-DS-0126–VAL-DS-0130 (5) | done (Claude Duet): 5 of 5 cases linked |
| T700 | Existing/in-flight calculation test: Reactive distillation phase/reaction equilibrium | T227 | VAL-DS-0131–VAL-DS-0135 (5) | done (Claude Duet): 5 of 5 cases linked |
| T701 | Existing/in-flight calculation test: Simple batch distillation and transient composition | T151A | VAL-DS-0136–VAL-DS-0140 (5) | done (Claude Duet): 5 of 5 cases linked |
| T702 | Existing/in-flight calculation test: Packing catalog-to-hydraulic-calculation consistency | T212,T299 | VAL-DS-0141–VAL-DS-0145 (5) | done (Claude): 5 of 5 cases linked |
| T703 | Parity verification/coverage: Support multiple independent feeds and corresponding energy balances in packed rate-based distillation. | T379 | VAL-DS-0146–VAL-DS-0150 (5) | done (Claude): 4 of 5 cases linked |
| T704 | Parity verification/coverage: Add rate-based absorption with coupled transfer and nonisothermal balance. | T380 | VAL-DS-0151–VAL-DS-0155 (5) | done (Claude Duet): 5 of 5 cases linked |
| T705 | Parity verification/coverage: Add rate-based stripping with coupled transfer and nonisothermal balance. | T381 | VAL-DS-0156–VAL-DS-0160 (5) | done (Claude): 5 of 5 cases linked |
| T706 | Parity verification/coverage: Extend isothermal absorber to adiabatic and specified nonisothermal conditions. | T382 | VAL-DS-0161–VAL-DS-0165 (5) | done (Claude Duet): 5 of 5 cases linked |
| T707 | Parity verification/coverage: Audit reboiled absorbers and refluxed strippers; add coherent integrated modes if absent. | T383 | VAL-DS-0166–VAL-DS-0170 (5) | done (Claude Duet): 4 of 5 cases linked |
| T708 | Parity verification/coverage: Add rate-based tray column with interfacial heat and mass transfer. | T384 | VAL-DS-0171–VAL-DS-0175 (5) | done (Claude Duet): 4 of 5 cases linked |
| T709 | Parity verification/coverage: Extend rate-based calculations to structured packing using suitable correlations. | T385 | VAL-DS-0176–VAL-DS-0180 (5) | done (Claude Duet): 5 of 5 cases linked |
| T710 | Parity verification/coverage: Audit Murphree stage efficiency and validate the effect on column products and duty. | T386 | VAL-DS-0181–VAL-DS-0185 (5) | done (Claude Duet): 4 of 5 cases linked |
| T711 | Parity verification/coverage: Audit multicomponent Maxwell-Stefan transport in rate-based models. | T387 | VAL-DS-0186–VAL-DS-0190 (5) | done (Claude Duet): 4 of 5 cases linked |
| T712 | Parity verification/coverage: Couple hydraulic stage pressure profiles with rigorous separation calculation. | T388 | VAL-DS-0191–VAL-DS-0195 (5) | done (Claude Duet): 3 of 5 cases linked |
| T713 | Parity verification/coverage: Expand tray-type-specific flooding correlations and verify validity ranges. | T389 | VAL-DS-0196–VAL-DS-0200 (5) | done (Claude): 5 of 5 cases linked |
| T714 | Parity verification/coverage: Extend and validate entrainment correlations by tray type. | T390 | VAL-DS-0201–VAL-DS-0205 (5) | done (Claude): 5 of 5 cases linked |
| T715 | Parity verification/coverage: Extend measured-calibrated weeping and dumping correlations; verify original coefficient sources. | T391 | VAL-DS-0206–VAL-DS-0210 (5) | done (Claude): 4 of 5 cases linked |
| T717 | Parity verification/coverage: Expand structured packing geometry and hydraulic/mass-transfer catalogue. | T393 | VAL-DS-0216–VAL-DS-0220 (5) | done (Claude): 4 of 5 cases linked |
| T718 | Parity verification/coverage: Integrate the reactive distillation model into flowsheet material and energy balances. | T394 | VAL-DS-0221–VAL-DS-0225 (5) | done (Claude Duet): 4 of 5 cases linked |
| T719 | Parity verification/coverage: Audit rigorous heteroazeotropic and three-phase column capability with independent benchmark. | T395 | VAL-DS-0226–VAL-DS-0230 (5) | done (Claude Duet): 4 of 5 cases linked |
| T720 | Parity verification/coverage: Implement equilibrium-stage rigorous batch rectifier beyond simple batch distillation. | T396 | VAL-DS-0231–VAL-DS-0235 (5) | done (Claude Duet): 5 of 5 cases linked |
| T721 | Parity verification/coverage: Implement time-variable reflux for the rigorous batch rectifier. | T397 | VAL-DS-0236–VAL-DS-0240 (5) | done (Claude Duet): 5 of 5 cases linked |
| T722 | Parity verification/coverage: Implement constant product-purity control in batch distillation. | T398 | VAL-DS-0241–VAL-DS-0245 (5) | done (Claude Duet): 5 of 5 cases linked |
| T723 | Parity verification/coverage: Model tray/packing liquid inventory during batch separation. | T399 | VAL-DS-0246–VAL-DS-0250 (5) | done (Claude Duet): 5 of 5 cases linked |
| T724 | Parity verification/coverage: Model batch reflux drum and reboiler inventory and energy dynamics. | T400 | VAL-DS-0251–VAL-DS-0255 (5) | done (Claude Duet): 5 of 5 cases linked |
| T725 | Parity verification/coverage: Calculate product cut composition, mass, duration and transitions. | T401 | VAL-DS-0256–VAL-DS-0260 (5) | done (Claude Duet): 5 of 5 cases linked |
| T726 | Parity verification/coverage: Support batch operation step scheduling and termination conditions. | T402 | VAL-DS-0261–VAL-DS-0265 (5) | done (Claude Duet): 5 of 5 cases linked |
| T727 | Parity verification/coverage: Optimize batch cycle duration subject to product and operating constraints. | T403 | VAL-DS-0266–VAL-DS-0270 (5) | done (Claude Duet): 5 of 5 cases linked |
| T728 | Parity verification/coverage: Add semi-batch reactors with time-dependent feed and closed balances. | T404 | VAL-DS-0271–VAL-DS-0275 (5) | done (Claude Duet): 5 of 5 cases linked |
| T729 | Parity verification/coverage: Add jacket/coil heat transfer and thermal response to batch reactor. | T405 | VAL-DS-0276–VAL-DS-0280 (5) | done (Claude Duet): 5 of 5 cases linked |
| T730 | Parity verification/coverage: Extend batch reactor to variable inventory and feed/withdrawal with mass and volume consistency. | T406 | VAL-DS-0281–VAL-DS-0285 (5) | done (Claude Duet): 5 of 5 cases linked |
| T731 | Parity verification/coverage: Benchmark absorbers and strippers using independent industrial or published cases. | T526 | VAL-DS-0286–VAL-DS-0290 (5) | done (Claude Duet): 4 of 5 cases linked |
| T732 | Parity verification/coverage: Benchmark rigorous multicomponent distillation against independent published results. | T527 | VAL-DS-0291–VAL-DS-0295 (5) | done (Claude Duet): 5 of 5 cases linked |
| T733 | Parity verification/coverage: Benchmark rate-based columns against independent measurements. | T528 | VAL-DS-0296–VAL-DS-0300 (5) | done (Claude Duet): 5 of 5 cases linked |

### Validation suites: Reactors and kinetics (300 planned scenarios)

| ID | Calculation-specific validation suite | Source calculation/task | Planned case IDs | Status |
|---|---|---|---|---|
| T734 | Existing/in-flight calculation test: Conversion reactor specified conversion and stoichiometric balance | T09 | VAL-RX-0001–VAL-RX-0009 (9) | done (Claude Duet): 6 of 9 cases linked |
| T735 | Existing/in-flight calculation test: Yield reactor mass yield and elemental closure | T145A | VAL-RX-0010–VAL-RX-0018 (9) | done (Claude Duet): 4 of 9 cases linked |
| T736 | Existing/in-flight calculation test: CSTR first-order kinetics and concentration balance | T17 | VAL-RX-0019–VAL-RX-0027 (9) | done (Claude Duet): 8 of 9 cases linked |
| T737 | Existing/in-flight calculation test: CSTR higher-order reversible/adiabatic operation | T17 | VAL-RX-0028–VAL-RX-0036 (9) | done (Claude Duet): 8 of 9 cases linked |
| T738 | Existing/in-flight calculation test: PFR isothermal kinetics and axial profile | T17 | VAL-RX-0037–VAL-RX-0045 (9) | done (Claude Duet): 9 of 9 cases linked |
| T739 | Existing/in-flight calculation test: Adiabatic PFR energy balance and axial temperature | T17 | VAL-RX-0046–VAL-RX-0054 (9) | done (Claude Duet): 9 of 9 cases linked |
| T740 | Existing/in-flight calculation test: Gas equilibrium reaction K and fugacity relation | T18 | VAL-RX-0055–VAL-RX-0063 (9) | done (Claude Duet): 7 of 9 cases linked; the constant of ammonia is 5 to 7 % below JANAF, and 3 to 7 % less ammonia than observed at 300 atm |
| T741 | Existing/in-flight calculation test: Liquid equilibrium reaction activity and K relation | T23 | VAL-RX-0064–VAL-RX-0072 (9) | done (Claude Duet): 6 of 9 cases linked |
| T742 | Existing/in-flight calculation test: Gibbs minimization and elemental balance | T113 | VAL-RX-0073–VAL-RX-0081 (9) | done (Claude Duet): 7 of 9 cases linked; ideal gas only |
| T743 | Existing/in-flight calculation test: Arrhenius temperature dependence and units | T148 | VAL-RX-0082–VAL-RX-0090 (9) | done (Claude Duet): 6 of 9 cases linked |
| T744 | Existing/in-flight calculation test: Reversible reaction with explicit reverse rate or equilibrium K | T148 | VAL-RX-0091–VAL-RX-0099 (9) | done (Claude Duet): 9 of 9 cases linked |
| T745 | Existing/in-flight calculation test: Langmuir-Hinshelwood reaction-rate model | T148,T221 | VAL-RX-0100–VAL-RX-0108 (9) | done (Claude Duet): 7 of 9 cases linked |
| T746 | Existing/in-flight calculation test: Eley-Rideal reaction-rate model | T222 | VAL-RX-0109–VAL-RX-0116 (8) | done (Claude Duet): 6 of 8 cases linked; no published example with numbers was found |
| T747 | Existing/in-flight calculation test: Batch reactor isothermal constant-volume calculation | T151A | VAL-RX-0117–VAL-RX-0124 (8) | done (Claude Duet): 8 of 8 cases linked |
| T748 | Existing/in-flight calculation test: Batch reactor non-isothermal constant-pressure calculation | T151A | VAL-RX-0125–VAL-RX-0132 (8) | done (Claude Duet): 8 of 8 cases linked |
| T749 | Existing/in-flight calculation test: Agitator impeller power and motor sizing | T214 | VAL-RX-0133–VAL-RX-0140 (8) | done (Claude Duet): 4 of 8 cases linked |
| T750 | Existing/in-flight calculation test: Catalyst activity decay model | T223 | VAL-RX-0141–VAL-RX-0148 (8) | done (Claude Duet): 7 of 8 cases linked |
| T751 | Existing/in-flight calculation test: Packed-bed reactor pressure drop, heat transfer and conversion profiles | T224 | VAL-RX-0149–VAL-RX-0156 (8) | done (Claude Duet): 8 of 8 cases linked |
| T752 | Existing/in-flight calculation test: Fluidized-bed reactor conversion and phase balances | T225 | VAL-RX-0157–VAL-RX-0164 (8) | done (Claude Duet): 6 of 8 cases linked; 17 % for an example with 20 % calculated and 22 % measured: the model has no catalyst in bubbles and clouds |
| T753 | Existing/in-flight calculation test: Trickle-bed reactor transfer and conversion | T226 | VAL-RX-0165–VAL-RX-0172 (8) | done (Claude Duet): 5 of 8 cases linked; no published example of first order with every constant was found |
| T754 | Existing/in-flight calculation test: Catalyst replacement cycle and lifecycle economics | T229 | VAL-RX-0173–VAL-RX-0180 (8) | done (Claude Duet): 5 of 8 cases linked |
| T755 | Existing/in-flight calculation test: Kinetic parameter regression and identifiability | T293 | VAL-RX-0181–VAL-RX-0188 (8) | done (Claude Duet): 8 of 8 cases linked; the source of the first case prints 116 kJ/mol beside a table that gives 121.5 |
| T756 | Existing/in-flight calculation test: Reaction kinetic data units, ranges and basis | T297 | VAL-RX-0189–VAL-RX-0196 (8) | done (Claude Duet): 5 of 8 cases linked |
| T757 | Existing/in-flight calculation test: Catalyst catalog values, provenance and absent properties | T298 | VAL-RX-0197–VAL-RX-0204 (8) | done (Claude Duet): 4 of 8 cases linked |
| T758 | Parity verification/coverage: Integrate packed-bed reactor as a flowsheet unit using solved inlet states. | T407 | VAL-RX-0205–VAL-RX-0212 (8) | done (Claude Duet): 6 of 8 cases linked |
| T759 | Parity verification/coverage: Integrate fluidized-bed reactor as a flowsheet unit using solved inlet states. | T408 | VAL-RX-0213–VAL-RX-0220 (8) | done (Claude Duet): 5 of 8 cases linked |
| T760 | Parity verification/coverage: Integrate trickle-bed reactor as a flowsheet unit using solved inlet states. | T409 | VAL-RX-0221–VAL-RX-0228 (8) | done (Claude Duet): 4 of 8 cases linked |
| T761 | Parity verification/coverage: Extend gas-liquid kinetics with coupled mass transfer and phase equilibrium. | T410 | VAL-RX-0229–VAL-RX-0236 (8) | done (Claude Duet): 4 of 8 cases linked |
| T762 | Parity verification/coverage: Extend gas-liquid-solid heterogeneous kinetics and transfer limitations. | T411 | VAL-RX-0237–VAL-RX-0244 (8) | done (Claude Duet): 5 of 8 cases linked |
| T763 | Parity verification/coverage: Model polymerization kinetics using independently documented rate laws. | T412 | VAL-RX-0245–VAL-RX-0252 (8) | done (Claude Duet): 8 of 8 cases linked; no gel effect: results above 20 % conversion are too low, a known gap |
| T764 | Parity verification/coverage: Calculate polymer molecular-weight distribution and moments with a benchmark. | T413 | VAL-RX-0253–VAL-RX-0260 (8) | done (Claude Duet): 6 of 8 cases linked |
| T765 | Parity verification/coverage: Extend kinetic parameter estimation to multiple coupled reactions with uncertainty and identifiability checks. | T414 | VAL-RX-0261–VAL-RX-0268 (8) | done (Claude Duet): 6 of 8 cases linked |
| T766 | Parity verification/coverage: Extend sourced kinetic rate-constant data under the existing task. | T415 | VAL-RX-0269–VAL-RX-0276 (8) | done (Claude Duet): 5 of 8 cases linked; same records as T756, not duplicated |
| T767 | Parity verification/coverage: Expand catalyst physical and kinetic records with provenance and applicable conditions. | T416 | VAL-RX-0277–VAL-RX-0284 (8) | done (Claude Duet): 4 of 8 cases linked; same records as T757, not duplicated |
| T768 | Parity verification/coverage: Couple catalyst deactivation and changing reaction rates to the flowsheet. | T417 | VAL-RX-0285–VAL-RX-0292 (8) | done (Claude Duet): 5 of 8 cases linked |
| T769 | Parity verification/coverage: Benchmark packed-bed and fluidized-bed reactors against independent data. | T529 | VAL-RX-0293–VAL-RX-0300 (8) | done (Claude Duet): 8 of 8 cases linked; 14 measured ammonia profiles within 0.5 % NH₃ (root mean square); the fluidised bed gives 17 % where 22 % was measured |

### Validation suites: Heat transfer and utilities (300 planned scenarios)

| ID | Calculation-specific validation suite | Source calculation/task | Planned case IDs | Status |
|---|---|---|---|---|
| T770 | Existing/in-flight calculation test: Heater/cooler specified temperature and signed duty | T04 | VAL-HT-0001–VAL-HT-0008 (8) | done (Claude Duet): 8 of 8 cases linked; the liquid heat capacity of water is 8 % (PR) and 15 % (SRK) high, a known gap in the Validation Center |
| T771 | Existing/in-flight calculation test: Heater/cooler specified duty and outlet state | T04 | VAL-HT-0009–VAL-HT-0016 (8) | done (Claude Duet): 8 of 8 cases linked |
| T772 | Existing/in-flight calculation test: Two-stream exchanger energy balance and temperature specifications | T09 | VAL-HT-0017–VAL-HT-0024 (8) | done (Claude Duet): 8 of 8 cases linked |
| T773 | Existing/in-flight calculation test: UA-LMTD countercurrent rating and zero approach limits | T20 | VAL-HT-0025–VAL-HT-0032 (8) | done (Claude Duet): 8 of 8 cases linked |
| T774 | Existing/in-flight calculation test: Co-current exchanger rating | T159D2 | VAL-HT-0033–VAL-HT-0040 (8) | done (Claude Duet): 8 of 8 cases linked |
| T775 | Existing/in-flight calculation test: Zoned sensible/latent heat-transfer duty and internal pinch | T22 | VAL-HT-0041–VAL-HT-0048 (8) | done (Claude Duet): 8 of 8 cases linked |
| T776 | Existing/in-flight calculation test: Kern shell-and-tube geometry rating and film coefficients | T24 | VAL-HT-0049–VAL-HT-0056 (8) | done (Claude Duet): 8 of 8 cases linked |
| T777 | Existing/in-flight calculation test: Shell-and-tube preliminary area and exchanger sizing | T118 | VAL-HT-0057–VAL-HT-0064 (8) | done (Claude Duet): 8 of 8 cases linked |
| T778 | Existing/in-flight calculation test: Bell-Delaware leakage, bypass, heat transfer and pressure drop | T208 | VAL-HT-0065–VAL-HT-0072 (8) | done (Claude Duet): 7 of 8 cases linked; zero clearances stopped the calculator (fixed) |
| T779 | Existing/in-flight calculation test: Tube vibration frequency and supported screening limits | T208 | VAL-HT-0073–VAL-HT-0080 (8) | done (Claude Duet): 6 of 8 cases linked; screening only |
| T780 | Existing/in-flight calculation test: Plate heat exchanger sizing and chevron geometry | T209 | VAL-HT-0081–VAL-HT-0088 (8) | done (Claude Duet): 8 of 8 cases linked |
| T781 | Existing/in-flight calculation test: Plate heat exchanger fixed plate-count rating | T209 | VAL-HT-0089–VAL-HT-0096 (8) | done (Claude Duet): 7 of 8 cases linked |
| T782 | Existing/in-flight calculation test: Air cooler air flow, duty, fan power and finned area | T159D,T210 | VAL-HT-0097–VAL-HT-0104 (8) | done (Claude Duet): 8 of 8 cases linked; no published bundle with every input |
| T783 | Existing/in-flight calculation test: Fired heater efficiency, fuel, air and calculated emissions | T159D | VAL-HT-0105–VAL-HT-0112 (8) | done (Claude Duet): 8 of 8 cases linked; the water dew point was up to 1.3 K low (fixed) |
| T784 | Existing/in-flight calculation test: Cooling tower Merkel number, evaporation, drift and makeup | T216 | VAL-HT-0113–VAL-HT-0120 (8) | done (Claude Duet): 8 of 8 cases linked; one printed Merkel number stays a known gap |
| T785 | Existing/in-flight calculation test: Multiple-effect evaporation forward feed | T157,T217 | VAL-HT-0121–VAL-HT-0128 (8) | done (Claude Duet): 8 of 8 cases linked |
| T786 | Existing/in-flight calculation test: Multiple-effect evaporation backward feed | T157,T217 | VAL-HT-0129–VAL-HT-0136 (8) | done (Claude Duet): 8 of 8 cases linked |
| T787 | Existing/in-flight calculation test: Pinch temperature and minimum utility targets | T120 | VAL-HT-0137–VAL-HT-0144 (8) | done (Claude Duet): 8 of 8 cases linked |
| T788 | Existing/in-flight calculation test: Composite and grand composite curves | T120 | VAL-HT-0145–VAL-HT-0152 (8) | done (Claude Duet): 6 of 8 cases linked |
| T789 | Existing/in-flight calculation test: Heat exchanger network synthesis energy targets | T253 | VAL-HT-0153–VAL-HT-0160 (8) | done (Claude Duet): 8 of 8 cases linked |
| T790 | Existing/in-flight calculation test: Utility demand and utility system optimization | T153,T254 | VAL-HT-0161–VAL-HT-0168 (8) | done (Claude Duet): 8 of 8 cases linked; the default prices were not compared with the book again |
| T791 | Existing/in-flight calculation test: Steam header and condensate network balance | T255 | VAL-HT-0169–VAL-HT-0176 (8) | done (Claude Duet): 8 of 8 cases linked |
| T792 | Existing/in-flight calculation test: Fouling resistance data and range checks | T304 | VAL-HT-0177–VAL-HT-0184 (8) | done (Claude Duet): 5 of 8 cases linked; data of one open source |
| T793 | Parity verification/coverage: Implement double-pipe exchanger sizing and fixed-geometry rating. | T418 | VAL-HT-0185–VAL-HT-0192 (8) | done (Claude Duet): 8 of 8 cases linked |
| T794 | Parity verification/coverage: Implement multistream heat exchanger with coupled energy balance and temperature constraints. | T419 | VAL-HT-0193–VAL-HT-0200 (8) | done (Claude Duet): 5 of 8 cases linked |
| T795 | Parity verification/coverage: Extend multistream heat exchanger to LNG cryogenic/phase-change service with reference benchmarks. | T420 | VAL-HT-0201–VAL-HT-0208 (8) | done (Claude Duet): 6 of 8 cases linked; the cold exchanger differs from its source by 6 % in U·A and 1.4 K, because the binary parameters of the source are not published |
| T797 | Parity verification/coverage: Integrate plate exchanger design/rating into flowsheet. | T422 | VAL-HT-0217–VAL-HT-0223 (7) | done (Claude Duet): 6 of 7 cases linked |
| T798 | Parity verification/coverage: Integrate detailed Bell-Delaware geometry and pressure losses with flowsheet rating. | T423 | VAL-HT-0224–VAL-HT-0230 (7) | done (Claude Duet): 6 of 7 cases linked |
| T799 | Parity verification/coverage: Implement fixed-bundle air-cooler off-design rating rather than required-area sizing only. | T424 | VAL-HT-0231–VAL-HT-0237 (7) | done (Claude Duet): 5 of 7 cases linked |
| T800 | Parity verification/coverage: Extend kettle reboiler thermal sizing and geometry-based rating. | T425 | VAL-HT-0238–VAL-HT-0244 (7) | done (Claude Duet): 5 of 7 cases linked |
| T801 | Parity verification/coverage: Couple thermosiphon circulation hydraulics and thermal duty. | T426 | VAL-HT-0245–VAL-HT-0251 (7) | done (Claude Duet): 6 of 7 cases linked |
| T802 | Parity verification/coverage: Audit forced-circulation reboiler rating; add validated mode if absent. | T427 | VAL-HT-0252–VAL-HT-0258 (7) | done (Claude Duet): 4 of 7 cases linked |
| T803 | Parity verification/coverage: Expand validated film-condensation heat transfer and pressure-loss correlations. | T428 | VAL-HT-0259–VAL-HT-0265 (7) | done (Claude Duet): 6 of 7 cases linked |
| T804 | Parity verification/coverage: Expand validated flow-boiling heat transfer and pressure-loss correlations. | T429 | VAL-HT-0266–VAL-HT-0272 (7) | done (Claude Duet): 6 of 7 cases linked |
| T805 | Parity verification/coverage: Expand fouling resistance data with service conditions and applicability under existing task. | T430 | VAL-HT-0273–VAL-HT-0279 (7) | done (Claude Duet): 3 of 7 cases linked; only what the open source covers; more data wait for T304 |
| T806 | Parity verification/coverage: Integrate fired-heater process heat, combustion and efficiency model as a flowsheet unit. | T431 | VAL-HT-0280–VAL-HT-0286 (7) | done (Claude Duet): 6 of 7 cases linked |
| T807 | Parity verification/coverage: Integrate multiple-effect evaporator balances as a flowsheet unit. | T432 | VAL-HT-0287–VAL-HT-0293 (7) | done (Claude Duet): 6 of 7 cases linked |
| T808 | Parity verification/coverage: Verify exchanger design/rating against independently available equipment performance data. | T530 | VAL-HT-0294–VAL-HT-0300 (7) | done (Claude Duet): 5 of 7 cases linked; measured overall coefficient −5 % (Kern) and +8 % (Bell–Delaware); film in plain tubes 21 % low |

### Validation suites: Hydraulics and pressure equipment (300 planned scenarios)

| ID | Calculation-specific validation suite | Source calculation/task | Planned case IDs | Status |
|---|---|---|---|---|
| T809 | Existing/in-flight calculation test: Isenthalpic valve outlet and pressure specification | T04 | VAL-HY-0001–VAL-HY-0008 (8) | done (Claude Duet): 7 of 8 cases linked; a valve that raises the pressure now warns; PR cools gases 1 to 3 K too much and cools hydrogen, which warms |
| T810 | Existing/in-flight calculation test: Pump pressure rise, efficiency and shaft power | T09 | VAL-HY-0009–VAL-HY-0016 (8) | done (Claude Duet): 7 of 8 cases linked; a pump that lowers the pressure now warns |
| T811 | Existing/in-flight calculation test: Compressor isentropic pressure/temperature/power | T09 | VAL-HY-0017–VAL-HY-0024 (8) | done (Claude Duet): 7 of 8 cases linked; a compressor that lowers the pressure now warns |
| T812 | Existing/in-flight calculation test: Expander efficiency and energy recovery | T117 | VAL-HY-0025–VAL-HY-0032 (8) | done (Claude Duet): 7 of 8 cases linked |
| T813 | Existing/in-flight calculation test: Polytropic compressor and pressure/enthalpy calculations | T117 | VAL-HY-0033–VAL-HY-0040 (8) | done (Claude Duet): 8 of 8 cases linked; no published example of a real gas with every input was found |
| T814 | Existing/in-flight calculation test: Multistage compression with intercooling | T117 | VAL-HY-0041–VAL-HY-0048 (8) | done (Claude Duet): 8 of 8 cases linked |
| T815 | Existing/in-flight calculation test: Single-phase liquid pipe pressure loss | T117 | VAL-HY-0049–VAL-HY-0056 (8) | done (Claude Duet): 8 of 8 cases linked; the pipe stopped with IF97 water (fixed) |
| T816 | Existing/in-flight calculation test: Single-phase compressible gas pipe pressure loss | T204 | VAL-HY-0057–VAL-HY-0064 (8) | done (Claude Duet): 8 of 8 cases linked |
| T817 | Existing/in-flight calculation test: Two-phase pipe pressure loss and regime | T204 | VAL-HY-0065–VAL-HY-0072 (8) | done (Claude Duet): 8 of 8 cases linked; against the published correlation, not against measurements |
| T818 | Existing/in-flight calculation test: Fitting loss coefficients and elevation/static head | T206,T303 | VAL-HY-0073–VAL-HY-0080 (8) | done (Claude Duet): 7 of 8 cases linked |
| T819 | Existing/in-flight calculation test: Liquid network pressure and flow balance including loops | T205 | VAL-HY-0081–VAL-HY-0088 (8) | done (Claude Duet): 7 of 8 cases linked |
| T820 | Existing/in-flight calculation test: Economic pipe diameter annual-cost comparison | T207 | VAL-HY-0089–VAL-HY-0096 (8) | done (Claude Duet): 4 of 8 cases linked |
| T821 | Existing/in-flight calculation test: Pump/system operating point and curve interpolation | T200,T201 | VAL-HY-0097–VAL-HY-0104 (8) | done (Claude Duet): 8 of 8 cases linked |
| T822 | Existing/in-flight calculation test: NPSH margin from sourced or user-entered curves | T200,T300 | VAL-HY-0105–VAL-HY-0111 (7) | done (Claude Duet): 7 of 7 cases linked |
| T823 | Existing/in-flight calculation test: Pump speed affinity law response | T201 | VAL-HY-0112–VAL-HY-0118 (7) | done (Claude Duet): 7 of 7 cases linked |
| T824 | Existing/in-flight calculation test: Compressor map corrected variables, interpolation and limits | T202,T203 | VAL-HY-0119–VAL-HY-0125 (7) | done (Claude Duet): 7 of 7 cases linked |
| T825 | Existing/in-flight calculation test: Control-valve Kv/Cv preliminary sizing | T118 | VAL-HY-0126–VAL-HY-0132 (7) | done (Claude Duet): 6 of 7 cases linked; example 3 differs by 3 % because its pipe diameters differ from ours |
| T826 | Existing/in-flight calculation test: Separator vessel diameter/height preliminary sizing | T118 | VAL-HY-0133–VAL-HY-0139 (7) | done (Claude Duet): 6 of 7 cases linked |
| T827 | Existing/in-flight calculation test: Pump and compressor preliminary equipment sizing | T118 | VAL-HY-0140–VAL-HY-0146 (7) | done (Claude Duet): 6 of 7 cases linked |
| T828 | Existing/in-flight calculation test: Vacuum air leakage and pumping-load estimation | T215 | VAL-HY-0147–VAL-HY-0153 (7) | done (Claude Duet): 6 of 7 cases linked |
| T829 | Existing/in-flight calculation test: Liquid jet pump model | T215 | VAL-HY-0154–VAL-HY-0160 (7) | done (Claude Duet): 2 of 7 cases linked; the equations are those of `fluids`; no measured jet pump was found |
| T830 | Existing/in-flight calculation test: Pipe size/schedule and roughness table lookup | T302 | VAL-HY-0161–VAL-HY-0167 (7) | done (Claude Duet): 5 of 7 cases linked; tables of `fluids`; a sample of the sizes is compared with the standard |
| T831 | Existing/in-flight calculation test: Compressor map source and range checks | T301 | VAL-HY-0168–VAL-HY-0174 (7) | done (Claude Duet): 4 of 7 cases linked; illustrative map: its end points are not a verified surge line |
| T832 | Existing/in-flight calculation test: Pump curve source and range checks | T300 | VAL-HY-0175–VAL-HY-0181 (7) | done (Claude Duet): 4 of 7 cases linked; illustrative curve, not a certified pump |
| T833 | Parity verification/coverage: Extend simultaneous pressure-flow network from liquid to compressible gas. | T456 | VAL-HY-0182–VAL-HY-0188 (7) | done (Claude Duet): 5 of 7 cases linked |
| T834 | Parity verification/coverage: Extend pressure-flow network to validated two-phase flow. | T457 | VAL-HY-0189–VAL-HY-0195 (7) | done (Claude Duet): 4 of 7 cases linked; the correlation is checked, not the network |
| T835 | Parity verification/coverage: Audit reverse-flow handling and verify signed pressure losses and mass balances. | T458 | VAL-HY-0196–VAL-HY-0202 (7) | done (Claude Duet): 5 of 7 cases linked |
| T836 | Parity verification/coverage: Model time-dependent pipe flow with inventories and independently checked transients. | T459 | VAL-HY-0203–VAL-HY-0209 (7) | done (Claude Duet): 7 of 7 cases linked |
| T837 | Parity verification/coverage: Integrate pressure/flow network nodes as flowsheet units with consistent pressure specs. | T460 | VAL-HY-0210–VAL-HY-0216 (7) | done (Claude Duet): 4 of 7 cases linked |
| T838 | Parity verification/coverage: Embed pump head/efficiency/NPSH curve rating in flowsheet rather than separate analysis. | T461 | VAL-HY-0217–VAL-HY-0223 (7) | done (Claude Duet): 5 of 7 cases linked |
| T839 | Parity verification/coverage: Embed compressor speed map and operating limits in flowsheet. | T462 | VAL-HY-0224–VAL-HY-0230 (7) | done (Claude Duet): 5 of 7 cases linked |
| T840 | Parity verification/coverage: Audit parallel pump operating points and flow sharing; verify network benchmark. | T463 | VAL-HY-0231–VAL-HY-0237 (7) | done (Claude Duet): 4 of 7 cases linked |
| T841 | Parity verification/coverage: Audit series pump operating points; verify network benchmark. | T464 | VAL-HY-0238–VAL-HY-0244 (7) | done (Claude Duet): 3 of 7 cases linked |
| T842 | Parity verification/coverage: Implement sourced steam-jet ejector performance model; block until suitable experimental/vendor data are available. | T465 | VAL-HY-0245–VAL-HY-0251 (7) | done (Claude Duet): 5 of 7 cases linked; the correlation has a standard deviation of 6 to 9 % |
| T843 | Parity verification/coverage: Audit orifice sizing/rating modes and applicability. | T466 | VAL-HY-0252–VAL-HY-0258 (7) | done (Claude Duet): 4 of 7 cases linked |
| T844 | Parity verification/coverage: Integrate control-valve Cv/Kv rating and opening into flowsheet. | T467 | VAL-HY-0259–VAL-HY-0265 (7) | done (Claude Duet): 5 of 7 cases linked |
| T845 | Parity verification/coverage: Extend choked-flow and cavitation checks for valves with valid ranges. | T468 | VAL-HY-0266–VAL-HY-0272 (7) | done (Claude Duet): 4 of 7 cases linked; the coefficient of incipient cavitation is entered by the user |
| T846 | Parity verification/coverage: Expand independently sourced pump performance data under existing task; illustrative curves are not certified. | T469 | VAL-HY-0273–VAL-HY-0279 (7) | done (Claude Duet): 4 of 7 cases linked; same record as T832, not duplicated |
| T847 | Parity verification/coverage: Expand sourced compressor maps under existing task; distinguish illustrative endpoints from verified surge/choke. | T470 | VAL-HY-0280–VAL-HY-0286 (7) | done (Claude Duet): 4 of 7 cases linked; same record as T831, not duplicated |
| T848 | Parity verification/coverage: Validate pump and compressor predicted performance against independently sourced measurements. | T531 | VAL-HY-0287–VAL-HY-0293 (7) | done (Claude Duet): 7 of 7 cases linked; a compressor stage at four speeds and a pump at two; the rise of temperature at another speed is 6 % high |
| T849 | Parity verification/coverage: Validate two-phase piping against independent measurements. | T532 | VAL-HY-0294–VAL-HY-0300 (7) | done (Claude Duet): 5 of 7 cases linked; 53 runs with air and water: Beggs–Brill 34 % high on average and never low, Lockhart–Martinelli 18 % low |

### Validation suites: Dynamic simulation and control (300 planned scenarios)

| ID | Calculation-specific validation suite | Source calculation/task | Planned case IDs | Status |
|---|---|---|---|---|
| T850 | Existing/in-flight calculation test: Single-loop PID step response and stability margins | T159F | VAL-DY-0001–VAL-DY-0009 (9) | done (Claude Duet): 9 of 9 cases linked |
| T851 | Existing/in-flight calculation test: Ziegler-Nichols tuning | T240 | VAL-DY-0010–VAL-DY-0018 (9) | done (Claude Duet): 9 of 9 cases linked |
| T852 | Existing/in-flight calculation test: Cohen-Coon tuning | T240 | VAL-DY-0019–VAL-DY-0027 (9) | done (Claude Duet): 9 of 9 cases linked |
| T853 | Existing/in-flight calculation test: SIMC tuning | T240 | VAL-DY-0028–VAL-DY-0036 (9) | done (Claude Duet): 9 of 9 cases linked |
| T854 | Existing/in-flight calculation test: Dynamic stream hold-up and first-order response | T159F2 | VAL-DY-0037–VAL-DY-0045 (9) | done (Claude Duet): 9 of 9 cases linked |
| T855 | Existing/in-flight calculation test: Dynamic PI control loop and recycle response | T159F2 | VAL-DY-0046–VAL-DY-0054 (9) | done (Claude Duet): 9 of 9 cases linked |
| T856 | Existing/in-flight calculation test: Cascade control response | T232 | VAL-DY-0055–VAL-DY-0063 (9) | done (Claude Duet): 9 of 9 cases linked |
| T857 | Existing/in-flight calculation test: Feedforward control with disturbance response | T233 | VAL-DY-0064–VAL-DY-0072 (9) | done (Claude Duet): 9 of 9 cases linked |
| T858 | Existing/in-flight calculation test: Split-range control with actuator bounds | T234 | VAL-DY-0073–VAL-DY-0081 (9) | done (Claude Duet): 9 of 9 cases linked |
| T859 | Existing/in-flight calculation test: Actuator lag and rate limits | T235 | VAL-DY-0082–VAL-DY-0090 (9) | done (Claude Duet): 9 of 9 cases linked |
| T860 | Existing/in-flight calculation test: Sensor lag and measurement delay | T236 | VAL-DY-0091–VAL-DY-0099 (9) | done (Claude Duet): 9 of 9 cases linked |
| T861 | Existing/in-flight calculation test: Process ramp startup and shutdown scenarios | T237 | VAL-DY-0100–VAL-DY-0108 (9) | done (Claude Duet): 9 of 9 cases linked |
| T862 | Existing/in-flight calculation test: Overshoot, settling time and integrated absolute error | T238 | VAL-DY-0109–VAL-DY-0117 (9) | done (Claude Duet): 9 of 9 cases linked |
| T863 | Existing/in-flight calculation test: Time-series export and time-grid consistency | T239 | VAL-DY-0118–VAL-DY-0126 (9) | done (Claude Duet): 9 of 9 cases linked |
| T864 | Parity verification/coverage: Implement material and energy inventories inside units, not only upstream stream lags. | T471 | VAL-DY-0127–VAL-DY-0135 (9) | done (Claude Duet): 9 of 9 cases linked |
| T865 | Parity verification/coverage: Implement dynamic flash vessel with inventory and pressure coupling. | T472 | VAL-DY-0136–VAL-DY-0144 (9) | done (Claude Duet): 9 of 9 cases linked |
| T866 | Parity verification/coverage: Implement dynamic separator phase inventories and outlet flows. | T473 | VAL-DY-0145–VAL-DY-0153 (9) | done (Claude Duet): 9 of 9 cases linked |
| T867 | Parity verification/coverage: Implement dynamic storage tank mass, level and thermal balance. | T474 | VAL-DY-0154–VAL-DY-0162 (9) | done (Claude Duet): 9 of 9 cases linked |
| T868 | Parity verification/coverage: Implement dynamic CSTR species and energy balances. | T475 | VAL-DY-0163–VAL-DY-0171 (9) | done (Claude Duet): 9 of 9 cases linked |
| T869 | Parity verification/coverage: Implement dynamic PFR axial inventories and time integration. | T476 | VAL-DY-0172–VAL-DY-0180 (9) | done (Claude Duet): 9 of 9 cases linked |
| T870 | Parity verification/coverage: Implement dynamic distillation column with stage holdup and energy balances. | T477 | VAL-DY-0181–VAL-DY-0188 (8) | done (Claude Duet): 8 of 8 cases linked |
| T871 | Parity verification/coverage: Implement dynamic heat exchanger with thermal inventories. | T478 | VAL-DY-0189–VAL-DY-0196 (8) | done (Claude Duet): 8 of 8 cases linked |
| T872 | Parity verification/coverage: Model dynamic reboiler liquid inventory and duty response. | T479 | VAL-DY-0197–VAL-DY-0204 (8) | done (Claude Duet): 8 of 8 cases linked |
| T873 | Parity verification/coverage: Model dynamic condenser vapor/liquid inventory and thermal response. | T480 | VAL-DY-0205–VAL-DY-0212 (8) | done (Claude Duet): 8 of 8 cases linked |
| T874 | Parity verification/coverage: Couple dynamic vessel pressure to material/energy inventories and outlet hydraulics. | T481 | VAL-DY-0213–VAL-DY-0220 (8) | done (Claude Duet): 8 of 8 cases linked |
| T875 | Parity verification/coverage: Calculate liquid level from inventory, geometry and flow. | T482 | VAL-DY-0221–VAL-DY-0228 (8) | done (Claude Duet): 8 of 8 cases linked |
| T876 | Parity verification/coverage: Couple dynamic vapor-liquid equilibrium with instantaneous or finite transfer assumptions as validated. | T483 | VAL-DY-0229–VAL-DY-0236 (8) | done (Claude Duet): 8 of 8 cases linked |
| T877 | Parity verification/coverage: Integrate full PID behavior including derivative and anti-windup into dynamic flowsheet. | T484 | VAL-DY-0237–VAL-DY-0244 (8) | done (Claude Duet): 8 of 8 cases linked |
| T878 | Parity verification/coverage: Implement pressure-driven dynamics with coupled network flows and phase balances. | T485 | VAL-DY-0245–VAL-DY-0252 (8) | done (Claude Duet): 8 of 8 cases linked |
| T879 | Parity verification/coverage: Add reusable time-delay behavior for process signals/streams as appropriate. | T486 | VAL-DY-0253–VAL-DY-0260 (8) | done (Claude Duet): 8 of 8 cases linked |
| T880 | Parity verification/coverage: Extend dynamic schedules to event-based switches and termination conditions. | T487 | VAL-DY-0261–VAL-DY-0268 (8) | done (Claude Duet): 8 of 8 cases linked |
| T881 | Parity verification/coverage: Implement a consistent differential-algebraic equation solver for dynamic flowsheets. | T488 | VAL-DY-0269–VAL-DY-0276 (8) | done (Claude Duet): 8 of 8 cases linked |
| T882 | Parity verification/coverage: Audit stiff numerical integration, error control and event handling against reference solutions. | T489 | VAL-DY-0277–VAL-DY-0284 (8) | done (Claude Duet): 8 of 8 cases linked |
| T883 | Parity verification/coverage: Initialize dynamic equipment inventories from a converged steady-state solution and validate consistency. | T490 | VAL-DY-0285–VAL-DY-0292 (8) | done (Claude Duet): 8 of 8 cases linked |
| T884 | Parity verification/coverage: Validate dynamic processes against exact and independent published transient cases. | T534 | VAL-DY-0293–VAL-DY-0300 (8) | done (Claude Duet): 6 of 8 cases linked; no second published transient case found |

### Validation suites: Economics (150 planned scenarios)

| ID | Calculation-specific validation suite | Source calculation/task | Planned case IDs | Status |
|---|---|---|---|---|
| T885 | Existing/in-flight calculation test: Equipment purchase-cost correlation and factors for pumps | T119,T154 | VAL-EC-0001–VAL-EC-0006 (6) | done (Claude Duet): 6 of 6 cases linked |
| T886 | Existing/in-flight calculation test: Equipment purchase-cost correlation for compressors/expanders | T154 | VAL-EC-0007–VAL-EC-0012 (6) | done (Claude Duet): 6 of 6 cases linked |
| T887 | Existing/in-flight calculation test: Equipment purchase-cost correlation for exchangers | T154 | VAL-EC-0013–VAL-EC-0018 (6) | done (Claude Duet): 6 of 6 cases linked |
| T888 | Existing/in-flight calculation test: Equipment purchase-cost correlation for heaters | T154 | VAL-EC-0019–VAL-EC-0024 (6) | done (Claude Duet): 6 of 6 cases linked |
| T889 | Existing/in-flight calculation test: Equipment purchase-cost correlation for vessels/columns/reactors | T154 | VAL-EC-0025–VAL-EC-0030 (6) | done (Claude Duet): 6 of 6 cases linked |
| T890 | Existing/in-flight calculation test: Bare-module, total-module and grassroots CAPEX | T154 | VAL-EC-0031–VAL-EC-0036 (6) | done (Claude Duet): 6 of 6 cases linked |
| T891 | Existing/in-flight calculation test: Annual OPEX, utility cost and revenue | T119,T153 | VAL-EC-0037–VAL-EC-0042 (6) | done (Claude Duet): 6 of 6 cases linked |
| T892 | Existing/in-flight calculation test: Discounted annual cash flow and NPV | T119,T241 | VAL-EC-0043–VAL-EC-0048 (6) | done (Claude Duet): 6 of 6 cases linked |
| T893 | Existing/in-flight calculation test: IRR, ROI and payback with documented conventions | T242 | VAL-EC-0049–VAL-EC-0054 (6) | done (Claude Duet): 6 of 6 cases linked |
| T894 | Existing/in-flight calculation test: Straight-line and declining-balance depreciation | T243 | VAL-EC-0055–VAL-EC-0060 (6) | done (Claude Duet): 6 of 6 cases linked |
| T895 | Existing/in-flight calculation test: Sum-of-years-digits and MACRS depreciation schedules | T243 | VAL-EC-0061–VAL-EC-0065 (5) | done (Claude Duet): 5 of 5 cases linked |
| T896 | Existing/in-flight calculation test: Tax and financing cash flow with loans and loss treatment | T244 | VAL-EC-0066–VAL-EC-0070 (5) | done (Claude Duet): 5 of 5 cases linked |
| T897 | Existing/in-flight calculation test: Price, currency exchange and time-basis conversion | T245 | VAL-EC-0071–VAL-EC-0075 (5) | done (Claude Duet): 5 of 5 cases linked |
| T898 | Existing/in-flight calculation test: Location factor calculation | T246 | VAL-EC-0076–VAL-EC-0080 (5) | done (Claude Duet): 5 of 5 cases linked |
| T899 | Existing/in-flight calculation test: Cost index escalation with user-supplied lawful indices | T247 | VAL-EC-0081–VAL-EC-0085 (5) | done (Claude Duet): 5 of 5 cases linked |
| T900 | Existing/in-flight calculation test: Minimum selling price to meet return target | T248 | VAL-EC-0086–VAL-EC-0090 (5) | done (Claude Duet): 5 of 5 cases linked |
| T901 | Existing/in-flight calculation test: Economic break-even production and price | T249 | VAL-EC-0091–VAL-EC-0095 (5) | done (Claude Duet): 5 of 5 cases linked |
| T902 | Existing/in-flight calculation test: Economic scenario comparison on common basis | T250 | VAL-EC-0096–VAL-EC-0100 (5) | done (Claude Duet): 5 of 5 cases linked |
| T903 | Existing/in-flight calculation test: Sourced cost correlations, unit and range checks | T307 | VAL-EC-0101–VAL-EC-0105 (5) | done (Claude Duet): 5 of 5 cases linked |
| T904 | Parity verification/coverage: Expand independently sourced equipment purchase-cost correlations and range coverage. | T502 | VAL-EC-0106–VAL-EC-0110 (5) | done (Claude Duet): 5 of 5 cases linked |
| T905 | Parity verification/coverage: Expand material correction factors with documented bases and limits. | T503 | VAL-EC-0111–VAL-EC-0115 (5) | done (Claude Duet): 5 of 5 cases linked |
| T906 | Parity verification/coverage: Expand pressure correction factors with documented bases and limits. | T504 | VAL-EC-0116–VAL-EC-0120 (5) | done (Claude Duet): 5 of 5 cases linked |
| T907 | Parity verification/coverage: Extend installed-cost factors by equipment class and size; distinguish purchase and installed estimates. | T505 | VAL-EC-0121–VAL-EC-0125 (5) | done (Claude Duet): 5 of 5 cases linked |
| T908 | Parity verification/coverage: Extend preliminary piping and instrumentation cost estimates. | T506 | VAL-EC-0126–VAL-EC-0130 (5) | done (Claude Duet): 5 of 5 cases linked |
| T909 | Parity verification/coverage: Expand operating and maintenance cost scenarios, with user-supplied sourced assumptions. | T507 | VAL-EC-0131–VAL-EC-0135 (5) | done (Claude Duet): 5 of 5 cases linked |
| T910 | Parity verification/coverage: Apply uncertainty propagation to project capital cost and economics. | T508 | VAL-EC-0136–VAL-EC-0140 (5) | done (Claude Duet): 5 of 5 cases linked |
| T911 | Parity verification/coverage: Couple equipment sizing/rating with economic constrained optimization. | T509 | VAL-EC-0141–VAL-EC-0145 (5) | done (Claude Duet): 5 of 5 cases linked |
| T912 | Parity verification/coverage: Validate equipment costing against independent source examples on comparable cost bases. | T536 | VAL-EC-0146–VAL-EC-0150 (5) | done (Claude Duet): 5 of 5 cases linked |

### Validation suites: Solids handling (150 planned scenarios)

| ID | Calculation-specific validation suite | Source calculation/task | Planned case IDs | Status |
|---|---|---|---|---|
| T913 | Existing/in-flight calculation test: Inert solid feed mass, density and sensible energy | T159B2 | VAL-SL-0001–VAL-SL-0006 (6) | done (Claude Duet): 6 of 6 cases linked |
| T914 | Existing/in-flight calculation test: Inert solid mixer routing and balance | T159B2 | VAL-SL-0007–VAL-SL-0012 (6) | done (Claude Duet): 6 of 6 cases linked |
| T915 | Existing/in-flight calculation test: Inert solid splitter routing and balance | T159B2 | VAL-SL-0013–VAL-SL-0018 (6) | done (Claude Duet): 6 of 6 cases linked |
| T916 | Existing/in-flight calculation test: Inert solids in supported valves, heaters and pumps | T159B2 | VAL-SL-0019–VAL-SL-0024 (6) | done (Claude Duet): 6 of 6 cases linked |
| T917 | Existing/in-flight calculation test: Fixed-recovery filter cake and liquid carryover | T159B2 | VAL-SL-0025–VAL-SL-0030 (6) | done (Claude Duet): 6 of 6 cases linked |
| T918 | Existing/in-flight calculation test: Solid recycle fixed-split routing when merged | T159B2 | VAL-SL-0031–VAL-SL-0036 (6) | done (Claude Duet): 6 of 6 cases linked |
| T919 | Existing/in-flight calculation test: Crystallizer yield, crystal size and solids balance | T159B | VAL-SL-0037–VAL-SL-0042 (6) | done (Claude Duet): 6 of 6 cases linked |
| T920 | Existing/in-flight calculation test: Filter area/time calculation | T159B | VAL-SL-0043–VAL-SL-0048 (6) | done (Claude Duet): 6 of 6 cases linked |
| T921 | Existing/in-flight calculation test: Batch dryer moisture and drying time | T159B | VAL-SL-0049–VAL-SL-0054 (6) | done (Claude Duet): 6 of 6 cases linked |
| T922 | Existing/in-flight calculation test: Cyclone size, collection efficiency and pressure drop | T159B | VAL-SL-0055–VAL-SL-0060 (6) | done (Claude Duet): 6 of 6 cases linked |
| T923 | Parity verification/coverage: Expose and use particle-size distributions in flowsheet solids models. | T433 | VAL-SL-0061–VAL-SL-0065 (5) | done (Claude Duet): 5 of 5 cases linked |
| T924 | Parity verification/coverage: Complete and validate solid recycle under the existing task, including limitations beyond fixed split. | T434 | VAL-SL-0066–VAL-SL-0070 (5) | done (Claude Duet): 5 of 5 cases linked |
| T925 | Parity verification/coverage: Integrate crystallizer material and energy balances and PSD into flowsheet. | T435 | VAL-SL-0071–VAL-SL-0075 (5) | done (Claude Duet): 5 of 5 cases linked |
| T926 | Parity verification/coverage: Implement rotary dryer design/rating with solids moisture and heat balance. | T436 | VAL-SL-0076–VAL-SL-0080 (5) | done (Claude Duet): 5 of 5 cases linked |
| T927 | Parity verification/coverage: Implement continuous solids dryer with gas/solids balances. | T437 | VAL-SL-0081–VAL-SL-0085 (5) | done (Claude Duet): 5 of 5 cases linked |
| T928 | Parity verification/coverage: Integrate batch drying results and solids inventory with flowsheet. | T438 | VAL-SL-0086–VAL-SL-0090 (5) | done (Claude Duet): 5 of 5 cases linked |
| T929 | Parity verification/coverage: Integrate cyclone separation and pressure drop with flowsheet and PSD. | T439 | VAL-SL-0091–VAL-SL-0095 (5) | done (Claude Duet): 5 of 5 cases linked |
| T930 | Parity verification/coverage: Implement hydrocyclone grade-efficiency and pressure-loss model. | T440 | VAL-SL-0096–VAL-SL-0100 (5) | done (Claude Duet): 5 of 5 cases linked |
| T931 | Parity verification/coverage: Implement centrifuge solids separation and energy/throughput model. | T441 | VAL-SL-0101–VAL-SL-0105 (5) | done (Claude Duet): 5 of 5 cases linked |
| T932 | Parity verification/coverage: Implement baghouse filtration efficiency and pressure drop. | T442 | VAL-SL-0106–VAL-SL-0110 (5) | done (Claude Duet): 5 of 5 cases linked |
| T933 | Parity verification/coverage: Implement electrostatic precipitator collection efficiency with justified model. | T443 | VAL-SL-0111–VAL-SL-0115 (5) | done (Claude Duet): 5 of 5 cases linked |
| T934 | Parity verification/coverage: Implement crusher size reduction and power requirement. | T444 | VAL-SL-0116–VAL-SL-0120 (5) | done (Claude Duet): 5 of 5 cases linked |
| T935 | Parity verification/coverage: Implement grinder product PSD and energy demand. | T445 | VAL-SL-0121–VAL-SL-0125 (5) | done (Claude Duet): 5 of 5 cases linked |
| T936 | Parity verification/coverage: Implement screening/classification with size-dependent split. | T446 | VAL-SL-0126–VAL-SL-0130 (5) | done (Claude Duet): 5 of 5 cases linked |
| T937 | Parity verification/coverage: Implement sedimentation/thickener solids and liquid balances. | T447 | VAL-SL-0131–VAL-SL-0135 (5) | done (Claude Duet): 5 of 5 cases linked |
| T938 | Parity verification/coverage: Implement solids washing with liquid/solute recovery balances. | T448 | VAL-SL-0136–VAL-SL-0140 (5) | done (Claude Duet): 5 of 5 cases linked |
| T939 | Parity verification/coverage: Couple filter geometry, cake resistance and duty/time/throughput to the existing filter unit. | T449 | VAL-SL-0141–VAL-SL-0145 (5) | done (Claude Duet): 5 of 5 cases linked |
| T940 | Parity verification/coverage: Validate solids separation equipment against measured cases. | T533 | VAL-SL-0146–VAL-SL-0150 (5) | done (Claude Duet): 5 of 5 cases linked |

### Validation suites: Integrated plant flowsheets (100 planned scenarios)

| ID | Calculation-specific validation suite | Source calculation/task | Planned case IDs | Status |
|---|---|---|---|---|
| T941 | Existing/in-flight calculation test: HDA benzene plant CHEMCAD case, matched inputs and all disclosed stream/duty differences | T29,T31 | VAL-PL-0001–VAL-PL-0009 (9) | done (Claude Duet): 8 of 9 cases linked |
| T942 | Existing/in-flight calculation test: Turton cumene Unit 800 published CHEMCAD flowsheet | T25 | VAL-PL-0010–VAL-PL-0018 (9) | done (Claude Duet): 6 of 9 cases linked |
| T943 | Existing/in-flight calculation test: Turton DME Unit 200 published CHEMCAD flowsheet | T26 | VAL-PL-0019–VAL-PL-0027 (9) | done (Claude Duet): 5 of 9 cases linked |
| T944 | Existing/in-flight calculation test: HDA template plausibility and conservation, not independent validation | T27 | VAL-PL-0028–VAL-PL-0036 (9) | done (Claude Duet): 6 of 9 cases linked |
| T945 | Existing/in-flight calculation test: Eligible DWSIM shadow comparisons on supported property methods and equivalent spec | T92A,T92H | VAL-PL-0037–VAL-PL-0044 (8) | done (Claude Duet): 8 of 8 cases linked; compared with a record of DWSIM 10.3.0, see D760 |
| T946 | Existing/in-flight calculation test: Eligible DWSIM compressor/recycle/exchanger comparison matrices | T92B,T92C,T92D,T92E,T92F,T92G | VAL-PL-0045–VAL-PL-0052 (8) | done (Claude Duet): 8 of 8 cases linked; compared with a record of DWSIM 10.3.0, see D760 |
| T947 | Existing/in-flight calculation test: Eligible DWSIM flash and reactor comparison matrices | T92J,T92K,T92L,T92M,T92N,T92O,T92P,T92Q | VAL-PL-0053–VAL-PL-0060 (8) | done (Claude Duet): 8 of 8 cases linked; compared with a record of DWSIM 10.3.0, see D760 |
| T948 | Existing/in-flight calculation test: Integrated flowsheets composed of mixing, compression, flash and heat duties | T114,T146 | VAL-PL-0061–VAL-PL-0068 (8) | done (Claude Duet): 7 of 8 cases linked |
| T949 | Existing/in-flight calculation test: Integrated separation flowsheets with multiple coupled recycles and feeds | T115,T116,T146 | VAL-PL-0069–VAL-PL-0076 (8) | done (Claude Duet): 7 of 8 cases linked |
| T950 | Existing/in-flight calculation test: Integrated plant-level steady/dynamic cases and mass-energy closure | T159F2,T286 | VAL-PL-0077–VAL-PL-0084 (8) | done (Claude Duet): 7 of 8 cases linked |
| T951 | Parity verification/coverage: Benchmark large plant flowsheets with multiple coupled recycles. | T535 | VAL-PL-0085–VAL-PL-0092 (8) | done (Claude Duet): 5 of 8 cases linked |
| T952 | Parity verification/coverage: Compare equivalent CHEMCAD, DWSIM and independent experimental reference cases where inputs/data/permissions permit; retain documented differences. | T537 | VAL-PL-0093–VAL-PL-0100 (8) | done (Claude Duet): 8 of 8 cases linked; no new CHEMCAD case: a licence is needed |

### Validation suites: Solver, stress/edge, safety and other engineering calculations (500 planned scenarios)

| ID | Calculation-specific validation suite | Source calculation/task | Planned case IDs | Status |
|---|---|---|---|---|
| T953 | Existing/in-flight calculation test: Feed validation, composition normalization and SI unit conversions | T04 | VAL-ST-0001–VAL-ST-0008 (8) | done (Claude Duet): 8 of 8 cases linked |
| T954 | Existing/in-flight calculation test: Mixer total/component mass and enthalpy balances, different inlet states | T04 | VAL-ST-0009–VAL-ST-0016 (8) | done (Claude Duet): 7 of 8 cases linked |
| T955 | Existing/in-flight calculation test: Splitter total/component mass and energy balances | T04 | VAL-ST-0017–VAL-ST-0024 (8) | done (Claude Duet): 7 of 8 cases linked |
| T956 | Existing/in-flight calculation test: Unit and entire flowsheet mass/component/energy closure and sign conventions | T146 | VAL-ST-0025–VAL-ST-0032 (8) | done (Claude Duet): 8 of 8 cases linked |
| T957 | Existing/in-flight calculation test: Direct-substitution recycle convergence and unreachable cases | T08 | VAL-ST-0033–VAL-ST-0040 (8) | done (Claude Duet): 8 of 8 cases linked |
| T958 | Existing/in-flight calculation test: Wegstein recycle convergence and bounds | T08,T290 | VAL-ST-0041–VAL-ST-0048 (8) | done (Claude Duet): 8 of 8 cases linked |
| T959 | Existing/in-flight calculation test: Broyden recycle convergence | T290 | VAL-ST-0049–VAL-ST-0056 (8) | done (Claude Duet): 8 of 8 cases linked |
| T960 | Existing/in-flight calculation test: Newton recycle convergence | T290 | VAL-ST-0057–VAL-ST-0064 (8) | done (Claude Duet): 8 of 8 cases linked |
| T961 | Existing/in-flight calculation test: Simultaneous recycle and design-target solution | T286A | VAL-ST-0065–VAL-ST-0072 (8) | done (Claude Duet): 8 of 8 cases linked |
| T962 | Existing/in-flight calculation test: Sparse solver scaling and conditioning | T287 | VAL-ST-0073–VAL-ST-0080 (8) | done (Claude Duet): 7 of 8 cases linked |
| T963 | Existing/in-flight calculation test: Automatic differentiation versus independent numerical differences | T288 | VAL-ST-0081–VAL-ST-0088 (8) | done (Claude Duet): 7 of 8 cases linked |
| T964 | Existing/in-flight calculation test: Continuation/homotopy residual and solution consistency | T289 | VAL-ST-0089–VAL-ST-0096 (8) | done (Claude Duet): 2 of 8 cases linked |
| T965 | Existing/in-flight calculation test: Degrees of freedom and inconsistent specification detection | T291 | VAL-ST-0097–VAL-ST-0104 (8) | done (Claude Duet): 6 of 8 cases linked |
| T966 | Existing/in-flight calculation test: Measurement reconciliation with uncertainty and gross errors | T292 | VAL-ST-0105–VAL-ST-0112 (8) | done (Claude Duet): 7 of 8 cases linked |
| T967 | Existing/in-flight calculation test: Convergence diagnostics and failed-unit/recycle handling | T296 | VAL-ST-0113–VAL-ST-0120 (8) | done (Claude Duet): 7 of 8 cases linked |
| T968 | Existing/in-flight calculation test: Set formulas, design specifications and Adjust target solver | T114 | VAL-ST-0121–VAL-ST-0128 (8) | done (Claude Duet): 6 of 8 cases linked |
| T969 | Existing/in-flight calculation test: Sensitivity studies with independent perturbation response | T114,T155 | VAL-ST-0129–VAL-ST-0136 (8) | done (Claude Duet): 7 of 8 cases linked |
| T970 | Existing/in-flight calculation test: Single objective constrained optimization | T155 | VAL-ST-0137–VAL-ST-0144 (8) | done (Claude Duet): 8 of 8 cases linked |
| T971 | Existing/in-flight calculation test: Multiobjective Pareto optimization | T294 | VAL-ST-0145–VAL-ST-0152 (8) | done (Claude Duet): 5 of 8 cases linked |
| T972 | Existing/in-flight calculation test: Parallel independent studies and determinism | T295 | VAL-ST-0153–VAL-ST-0160 (8) | done (Claude Duet): 5 of 8 cases linked |
| T973 | Existing/in-flight calculation test: Latin-hypercube Monte Carlo and rank correlation | T159I1 | VAL-ST-0161–VAL-ST-0168 (8) | done (Claude Duet): 7 of 8 cases linked |
| T974 | Existing/in-flight calculation test: Metric/English/SI and mass-basis feed equivalence | T13,T140B | VAL-ST-0169–VAL-ST-0176 (8) | done (Claude Duet): 8 of 8 cases linked |
| T975 | Existing/in-flight calculation test: CLI/Python runtime numerical equivalence | T159K | VAL-ST-0177–VAL-ST-0184 (8) | done (Claude Duet): 6 of 8 cases linked |
| T976 | Existing/in-flight calculation test: Browser/native numerical equivalence including offline runtime | T03,T173 | VAL-ST-0185–VAL-ST-0192 (8) | done (Claude Duet): 8 of 8 cases linked |
| T977 | Existing/in-flight calculation test: Preliminary storage tank calculation and input validity | T159E | VAL-ST-0193–VAL-ST-0200 (8) | done (Claude Duet): 7 of 8 cases linked |
| T978 | Existing/in-flight calculation test: Preliminary relief valve output applicability and independent review | T159E | VAL-ST-0201–VAL-ST-0208 (8) | done (Claude Duet): 7 of 8 cases linked; arithmetic only, the independent safety review of the tool is open |
| T979 | Existing/in-flight calculation test: Preliminary vessel shell/head, pressure and mass sizing | T218 | VAL-ST-0209–VAL-ST-0216 (8) | done (Claude Duet): 7 of 8 cases linked |
| T980 | Existing/in-flight calculation test: Stream physical and chemical exergy | T251 | VAL-ST-0217–VAL-ST-0224 (8) | done (Claude Duet): 8 of 8 cases linked |
| T981 | Existing/in-flight calculation test: Exergy destruction, heat boundary and efficiency | T252 | VAL-ST-0225–VAL-ST-0232 (8) | done (Claude Duet): 8 of 8 cases linked |
| T982 | Existing/in-flight calculation test: Water pinch, reuse and regeneration with one contaminant | T256 | VAL-ST-0233–VAL-ST-0240 (8) | done (Claude Duet): 8 of 8 cases linked |
| T983 | Existing/in-flight calculation test: Carbon footprint including feed, utility, flaring/vent boundary | T257 | VAL-ST-0241–VAL-ST-0248 (8) | done (Claude Duet): 8 of 8 cases linked |
| T984 | Existing/in-flight calculation test: E-factor and atom economy, mass intensity and carbon efficiency | T259 | VAL-ST-0249–VAL-ST-0256 (8) | done (Claude Duet): 7 of 8 cases linked |
| T985 | Existing/in-flight calculation test: Energy/material Sankey balance residual consistency | T260 | VAL-ST-0257–VAL-ST-0264 (8) | done (Claude Duet): 7 of 8 cases linked |
| T986 | Existing/in-flight calculation test: Waste-stream mass, organic carbon and oxygen demand | T268 | VAL-ST-0265–VAL-ST-0272 (8) | done (Claude Duet): 8 of 8 cases linked |
| T987 | Existing/in-flight calculation test: Emissions inventory and emission factor source checks | T269,T308 | VAL-ST-0273–VAL-ST-0280 (8) | done (Claude Duet): 8 of 8 cases linked |
| T988 | Existing/in-flight calculation test: Design-limit and alarm arithmetic checks | T267 | VAL-ST-0281–VAL-ST-0288 (8) | done (Claude Duet): 8 of 8 cases linked |
| T989 | Existing/in-flight calculation test: Plant-data timestamps, aggregation and measured/simulated comparisons | T321 | VAL-ST-0289–VAL-ST-0296 (8) | done (Claude Duet): 8 of 8 cases linked |
| T990 | Existing/in-flight calculation test: Calculation trace quantities agree with actual solver outputs | T312 | VAL-ST-0297–VAL-ST-0304 (8) | done (Claude Duet): 8 of 8 cases linked |
| T991 | Existing/in-flight calculation test: Diagnostic explanations do not fabricate numerical results | T318 | VAL-ST-0305–VAL-ST-0312 (8) | done (Claude Duet): 8 of 8 cases linked |
| T992 | Existing/in-flight calculation test: Validation runner negative cases: missing reference, nonconvergence and preserved failed results | T315A,T315B,T315C | VAL-ST-0313–VAL-ST-0320 (8) | done (Claude Duet): 8 of 8 cases linked |
| T993 | Existing/in-flight calculation test: Nested and copied block solves preserve numerical results and external boundaries | T275,T276 | VAL-ST-0321–VAL-ST-0328 (8) | done (Claude Duet): 8 of 8 cases linked |
| T994 | Parity verification/coverage: Extend relief modelling beyond the current preliminary tool to validated multiphase cases. | T491 | VAL-ST-0329–VAL-ST-0336 (8) | done (Claude Duet): 8 of 8 cases linked |
| T996 | Parity verification/coverage: Develop validated emergency depressurization model with standard applicability limits. | T493 | VAL-ST-0345–VAL-ST-0352 (8) | done (Claude Duet): 8 of 8 cases linked |
| T997 | Parity verification/coverage: Develop validated transient blowdown calculations with inventory and boundary conditions. | T494 | VAL-ST-0353–VAL-ST-0360 (8) | done (Claude Duet): 8 of 8 cases linked |
| T999 | Parity verification/coverage: Extend relief device performance rating and applicability checks. | T496 | VAL-ST-0369–VAL-ST-0376 (8) | done (Claude Duet): 8 of 8 cases linked |
| T1000 | Parity verification/coverage: Audit coupled relief backpressure support, with independent reference cases. | T497 | VAL-ST-0377–VAL-ST-0384 (8) | done (Claude Duet): 8 of 8 cases linked |
| T1001 | Parity verification/coverage: Audit bursting-disc sizing and applicability against appropriate sources. | T498 | VAL-ST-0385–VAL-ST-0392 (8) | done (Claude Duet): 8 of 8 cases linked |
| T1002 | Parity verification/coverage: Develop validated flare-header hydraulic analysis for preliminary engineering. | T499 | VAL-ST-0393–VAL-ST-0400 (8) | done (Claude Duet): 8 of 8 cases linked |
| T1005 | Parity verification/coverage: Complete full equation-oriented flowsheet solver through the existing task, beyond simultaneous modular recycles and studies. | T510 | VAL-ST-0417–VAL-ST-0424 (8) | done (Claude, T1346): 8 of 8 cases linked; `test_unit_equations.py`, `test_large_flowsheets.py` |
| T1006 | Parity verification/coverage: Expose unit equations and solve coupled unit constraints simultaneously; coordinate within T286. | T511 | VAL-ST-0425–VAL-ST-0432 (8) | done (Claude): 5 of 8 cases linked |
| T1007 | Parity verification/coverage: Extend verified automatic/analytic Jacobians to open unit equations. | T512 | VAL-ST-0433–VAL-ST-0440 (8) | done (Claude): 5 of 8 cases linked |
| T1008 | Parity verification/coverage: Benchmark sparse solver scaling on increasing flowsheet sizes and stiffness. | T513 | VAL-ST-0441–VAL-ST-0448 (8) | done (Claude Duet): 5 of 8 cases linked |
| T1009 | Parity verification/coverage: Audit phase-stability coverage and validate against independent equilibrium cases. | T514 | VAL-ST-0449–VAL-ST-0456 (8) | done (Claude): 7 of 8 cases linked |
| T1010 | Parity verification/coverage: Improve multiphase flash convergence while preserving material/energy closure and original tolerances. | T515 | VAL-ST-0457–VAL-ST-0464 (8) | done (Claude): 7 of 8 cases linked |
| T1011 | Parity verification/coverage: Audit and verify convergence across phase appearance/disappearance. | T516 | VAL-ST-0465–VAL-ST-0472 (8) | done (Claude): 7 of 8 cases linked |
| T1012 | Parity verification/coverage: Audit detection of multiple steady-state solutions with independently reproducible cases. | T517 | VAL-ST-0473–VAL-ST-0479 (7) | done (Claude Duet): 6 of 7 cases linked |
| T1013 | Parity verification/coverage: Extend recycle convergence benchmarks to larger coupled loops, with diagnostics. | T518 | VAL-ST-0480–VAL-ST-0486 (7) | done (Claude Duet): 7 of 7 cases linked |
| T1014 | Parity verification/coverage: Extend simultaneous solver to solids and electrolyte inventory/constraints. | T519 | VAL-ST-0487–VAL-ST-0493 (7) | done (Claude): 7 of 7 cases linked |
| T1015 | Parity verification/coverage: Extend nonlinear constrained optimization robustness and scaling; validate infeasible cases. | T520 | VAL-ST-0494–VAL-ST-0500 (7) | done (Claude Duet): 7 of 7 cases linked |

## General gaps (24 Dec 2026)

Found when the maintainer asked what is missing beside the calculation backlogs. The first ones protect the rest while two sessions merge at once. Owner: Project Claude ([work split](docs/WORK_SPLIT.md)).

| ID | Scope | Related work | Status |
|---|---|---|---|
| T1016 | **Work split.** Record who does what, the exception to the lock rule, and the tasks below. | – | done (Claude, D400) |
| T1017 | **End-to-end tests in a browser.** Open the built site with the real engine: load an example, run it, read the stream table, edit and run again, save and reopen a file, both languages. Runs on every pull request. | – | done (Claude, D401) |
| T1018 | **Same tests in Firefox and WebKit** (Safari), on a schedule, so that a browser difference is seen. | T1017 | done (Claude, D478) |
| T1019 | **Crash screen.** Today an error in one view leaves an empty page. Catch it, keep the flowsheet, offer to save it and to reload. | – | done (Claude, D470) |
| T1020 | **"Report a wrong result".** Opens a prepared GitHub issue with the unit, the value and the versions. The user sees the text and decides whether the flowsheet is included; nothing is sent by itself. Adds issue templates. | – | done (Claude, D475) |
| T1021 | **Theory manual.** For every unit and property method: equations, assumptions, limits, sources, English and Turkish. Built from the trace catalogue where it exists, so that text and calculation agree. | T312 | done (Claude): `docs/THEORY.md`, `docs/THEORY_PHASE_EQUILIBRIUM.md`, `docs/THEORY_UNITS.md` and their Turkish versions (D480) |
| T1022 | **Accessibility (WCAG 2.2 AA).** Audit keyboard, focus, contrast, names and tables; fix; automatic check inside T1017. | T1017 | done (Claude, D477) |
| T1023 | **Load time.** Measure first load and time to the first result, split the 1.4 MB main script, set a budget that the tests check. | T1017 | done (Claude, D476) |
| T1024 | **Large flowsheets.** Measure drawing and solving with 50, 100 and 200 units; fix what is slow; keep the measurement as a test. | T1017 | done (Claude Duet): 48, 98 and 198 units; `web/e2e/large.spec.ts` and `test_large_flowsheets.py` keep the measurement |
| T1025 | **Read stream data from Excel and CSV.** Feeds (flow, composition, temperature, pressure) with units, with a preview before anything changes. | – | done (Claude, D474) |
| T1026 | **Open DWSIM files.** Read the XML of the user's own `.dwxmz`/`.dwxml` file: components, streams, connections and the units that exist here; list what was left out. No DWSIM code is copied. | – | done (Claude, D479) |
| T1027 | **Screens for the engine work of #274–#283.** Evaporator, crystalliser, PITZER and LKP on the flowsheet; packing, pump and compressor records to choose from; Hayden–O'Connell, methane hydrate, corrosion and solubility data. Split when started. | T187B, T159H, T191, T195, T212, T266, T299–T301, T311 | done (Claude, D472; rest in T1027B, T1027C) |
| T1027B | **Pitzer brines on the flowsheet** (#274): property method, evaporator and crystalliser with imposed water removal. The flowsheet has a multiple-effect evaporator and a solution crystalliser meanwhile (T431, T444). | T347 | done by T347: *Salt solutions (Pitzer)* with evaporator and crystalliser, their duties and recycles (example `salt-works-recycle`) |
| T1029 | **File compatibility.** The format is fixed at version 0.1. Keep a set of saved files from every release and test that each still opens and gives the same result; define how a version step is migrated. | – | done (Claude, D471) |
| T1030 | **Dependency and licence check.** Known vulnerabilities and licences of npm and Python packages, reported on a schedule. | – | done (Claude, D478) |
| T1031 | **Worked course problems.** Complete exercises with a hand solution beside the program's steps, one per main topic (balances, flash, distillation, exchanger, reactor, piping). Openly licensed or own problems only. | T1021 | done (Claude): `lessons/*.problem.json`, *Analysis → Worked problems* (D481) |
| T1032 | **Harden the data modules of #274–#283.** Methane hydrate and solubility answer with `ok` and `issues` instead of an exception; tests that notice a changed constant; an openly readable source for the packing table (it cites a Scribd upload); examples in `docs/engine-requests.md`. | T195, T299, T311 | done (Claude, D472) |
| T1071 | **Specifications that no solved test uses.** The coverage record (T539) lists about 100 optional specifications of 25 unit types that no converged test sets, among them those of the fired heater, the ball mill, the pipe manifold and the decay of catalysts. Solve each one, check that it acts in the right direction and that the balances close. | T539 | done (Claude; D830, D831): `test_val_specifications.py`; the CI job `campaign` names a specification without a test |

### Found while testing (Claude Duet, T1260–T1299)

| Task | What | Depends on | Status |
|---|---|---|---|
| T1260 | **Liquid enthalpy of the activity-coefficient packages.** With IDEAL, NRTL and the others, liquid water between 300 and 400 K takes 9 % too little heat: its heat capacity comes out as 4.09 kJ/(kg K) at 295 K, 3.74 at 365 K and 3.23 at 425 K, against 4.18, 4.21 and 4.31 of IF97; toluene is 6 % low between 300 and 370 K. Compare the caloric options of `GibbsExcessLiquid`. Belongs to the thermodynamic range (project Claude). **Done:** heat capacity from the data of the liquid, heat of vaporization at the normal boiling point: 0.02 % for water, 0.01 % for toluene (D660). The 8 and 15 % of PR and SRK for water are a limit of these equations; the app says so. | T770 | done (Claude, Duet) |
| T1261 | **GERG-2008 calls liquid water a vapour at 300 K.** Pure water at 300 K and 1 to 50 bar has the density of the liquid (997 kg/m³) but a vapour fraction of 1, so a pump refuses it; at 350 K the fraction is 0. Belongs to T342 (project Claude). **Done:** the phase is named from the density, and a root of the equation between gas and liquid is no longer taken for a gas (D661). | T342, T770 | done (Claude, Duet) |
| T1262 | **Roughness that is not given.** The pipe unit, the liquid network and the pump's line take a smooth wall when the roughness is left out; the line tool and the economic diameter take commercial steel (0.046 mm). For 10 L/s of water in 100 mm that is 13 % less friction. Use one rule and say which value was used; saved files with an empty field would change. | T204, T205 | done (Claude Duet; D613): results show the roughness used and new pipes start with steel; empty fields of saved files keep their value |
| T1263 | **IF97 in the hydraulic tools.** The pipe unit works with IF97 (T815); the line, pump, network and relief tools of the Analysis view still refuse it although density and viscosity are there. | T815 | done (Claude Duet): `test_if97_tools.py`; relief lines need steam that stays dry |
| T1264 | **Areas of the standard orifices.** The table under the relief orifice tool shows every area as 0.00 m², because the unit alone gives two decimals; seen on the live site. | T491 | done (Claude Duet): areas with six decimals, numbers of valves without decimals |
| T1230 | **Steady states of columns and of several reactions.** The search of T517 covers one reaction in a stirred tank and the tear streams of loops. Columns (Bekiaris et al.) and tanks with several reactions can have more than one state as well. | T517 | done (columns on request, D497; states on a separate curve are not found) |
| T1270 | **Enthalpy of another method for a superheated vapour.** An equation of state combined with the enthalpy of another method took the enthalpy of its liquid for a vapour with one density: propane from 300 to 360 K at 15 bar needed 80 % too little heat. | T343 | done (Claude, Duet) |
| T1271 | **A vessel that runs full stops late.** The dynamic plant ends at the end of the step in which the vessel fills, 0.3 to 3 % above full, depending on the accuracy asked for. Locate the event as for the other conditions. Belongs to T471–T490. | T473 | done (Duet, D762) |
| T1280 | Freezing on the flowsheet: exchangers, valves and separators that warn or split off dry ice and other solids with `calc/solid_flash.py`. | T357 | done (Duet, D763; every stream warns, splitting is T1301) |
| T1301 | **Solid outlet for dry ice and other frozen components.** A drum or cooler that leads the solid of `calc/solid_flash.py` to its own outlet, with its heat in the duty. Until then the flowsheet warns (`stream_freezes`) and the Analysis page gives the amount. | T1280 | done (Claude, D840: unit `freeze_out_drum`) |
| T1302 | **Hydrate: ice and more measurements.** Extend `calc/gas_hydrate.py` below 273.15 K, and compare mixtures with ethane, propane, nitrogen and H₂S with measured points. | T355 | done (Claude, D841; what no open table covers is T1360) |
| T1272 | **Viscosity of water with alcohols, acids and glycols.** ln μ by mole fractions gives 0.93 mPa s for 40 % ethanol in water at 25 °C; 2.85 is measured. Fit an interaction parameter (Grunberg and Nissan) per pair to open data, for example ThermoML, and say where none exists. | T374 | done (Claude; `adapters/mixture_rules.py`, 989 pairs from ThermoML, D432) |
| T1274 | **Theory manual, first part.** Enthalpy, heat capacity, formation data, density, transport properties and fitted equations, English and Turkish (`docs/THEORY.md`). Phase equilibrium and units remain in T1021. | T1021 | done (Claude, Duet) |
| T1290 | **Stages with two liquids.** The columns calculate one liquid; heteroazeotropic columns end in a wrong steady state or do not converge (dehydration of ethanol with cyclohexane: ProSim's column of 45 stages). Needed: a three-phase flash on the stages and starts for several steady states. | T395 | done for the stages (option "liquids on a stage" of the general column, example of butanol and water with a decanter, D414); ProSim's column and starts for several steady states followed in T1033 and T1230 |
| T1033 | **Dehydration columns with an entrainer.** ProSim's column of 45 stages is not reproduced with its published streams (see docs/VALIDATION.md): the cyclohexane balance of a dry column does not close with them. Needed: the closed flowsheet with decanter and make-up, and a start from a column filled with the entrainer, to find the dry steady state. | T1290 | done: the closed plant agrees with ProSim (`ethanol-dehydration-cyclohexane` in the Validation Center, D498); the published streams had been misread |
| T1291 | **Wetted share of sheet packings.** Without `wetted_share` the rate-based column takes the equation for gauze also for sheet metal, and the packed height comes out 1.6 to 2 times the measured one. A new default would change saved files; ask for the material instead. | T528 | done (option "surface of the packing": gauze, steel or plastic sheet; steel gives 1.0 to 1.33 times four measured heights) |
| T1292 | **Duties of the shortcut column with a vapour distillate.** With `condenser_temperature` the reflux returns in the state of the distillate. If that is mostly vapour, the condenser duty is close to zero and the reboiler duty far too small (0.6 instead of 1,058 MJ/h in a published depropanizer). The reflux must be liquid. | T676, T679 | done (Duet, D761) |
| T1200 | **Rows with many settings.** In the flare header and the pressure network the tables with five to seven columns are wider than the form, so that values are cut off; each row becomes a block of its own fields, like the steps of the batch rectifier. | T499, T456 | done (Claude, 2026-12-24) |
| T1293 | **Dense gas lost in a flash.** Above about 10 MPa the flash of CO₂ and water called both phases liquids and the vapour outlet stayed empty, with 40 % of the feed missing. The phase above its pseudo-critical temperature is the gas; two real liquids leave together with a warning. PSRK finds the pressure at a given temperature and vapour fraction. | T521 | done (Claude Duet, D592) |
| T1294 | **Flash drum with two liquids.** The drum now calculates vapour and two liquids for every specification (T514, D452). The three-phase flash takes a temperature, a duty or a vapour fraction (D455). | T523 | done |
| T1295 | **PSRK bubble pressures above the critical point.** For methane or CO₂ with methanol at 300 to 400 K the result can be a state that is not in equilibrium. Test Σ K x = 1 after the flash and say that there is no bubble point. | T521 | done (Duet, D722) |
| T1320 | **Heat capacity of gases above the range of the reference equation of state.** `thermo` extrapolated the last slope: ethylene 17 % and acetylene 45 % too high at 1000 K. TRC, Shomate or NASA above the join (D740). | T373 | done (Claude Duet, 2026-12-24) |
| T1321 | **Bubble point beside a failing flash.** On some processors `thermo` raises PhaseCountReducedError at one temperature of the bisection, and `test_pressure_is_found_at_a_given_temperature_and_vapour_share` failed at random. The bisection takes a neighbouring temperature. | T1293 | done (Claude Duet, 2026-12-24) |
| T1322 | **Critical point of the phase envelope** by a cubic instead of a straight line; it was up to 0.9 K off (D742). | T143A | done (Claude Duet, 2026-12-24) |
| T1323 | **Azeotrope of ethanol and water with WILSON.** With the parameters of the database it moves the wrong way with pressure: 0.844 at 0.3 atm, 0.869 at 1 atm, 0.924 at 5 atm; NRTL, UNIQUAC and UNIFAC go the other way, as the heats of vaporization demand. Check the set and its range. | T597 | done (Duet, D743) |
| T1324 | **Viscosity of gas mixtures.** Brokaw's equation got molecular diameters in place of polar parameters; mixtures with CO₂ were 4 to 12 % too viscous (D741). | T374 | done (Claude Duet, 2026-12-24) |
| T1345 | **Cyclohexane with chlorobenzene, and a warning outside the range of a parameter.** The estimate for this pair makes benzene–cyclohexane–chlorobenzene boil up to 8 K too low (`validation/benzene-cyclohexane-chlorobenzene-1atm.case.json`): find measurements. And say so when a flash lies far outside the temperatures of a fitted parameter; today only its reference shows the range. | T361, T673 | done (Claude): the article's own temperatures do not belong to its pressure; pairs without a table follow PC-SAFT with its published k_ij (D811); warning `fitted_range` (D812) |
| T1346 | **Planned cases without a test.** The campaign counted 611 planned cases without a test or an agreed reason. Link each to the test that covers it, or write the test; keep the reason where no open data exist. | T539–T546 | done (Claude): 211 cases linked, 399 open with their reason; gases in water corrected (D810) |
| T1300 | **Density of a pure liquid above 0.9 Tc.** The correlations of the library end there and are extrapolated without a word: liquid water with a cubic or activity method is 5 % too heavy at 620 K and 21 % at 640 K. Join them with the critical density, or take the volume of the equation of state, and say so in the results. | T571 | done (Duet, D701) |
| T1310 | **Vapour pressures of Lee–Kesler–Plöcker.** The engine (like NIST's `teqp`) takes the simple and the reference fluid at one reduced volume. Lee and Kesler take them at one reduced temperature and pressure, and then propane and hexane boil within 1.5 % of the reference equations; ours are 5 to 7 % high at 0.7 Tc and 9 to 11 % at 0.6 Tc, and heats of vaporisation 3 to 4 % low. Write ln φ, H and V of both fluids at the same Tr and Pr, with a rule for the phase that one of them does not have there. `test_known_gap_of_lkp_vapour_pressures` holds the numbers. | T328 | done (Duet, D721) |
| T1311 | **Pair parameters of Lee–Kesler–Plöcker.** Without them light gases dissolve far too little: K of methane over benzene and toluene at 322 K and 33 bar is 333 instead of 17.4 (Seader and Henley, example 2.6), and hydrogen leaves the liquid completely. The app says only that a parameter is missing. A k_ij of −0.25 brings methane back. Find an openable source for Plöcker's table or its correlation with Tc·Vc, or fit to measured data; until then warn clearly for hydrogen and methane with heavy components. | T328 | done (Duet, D721) |
| T1330 | **Equations written more than once.** Gnielinski's film coefficient (written out in two calculations, taken from `ht` in a third) and Ergun's pressure drop (three calculations) are each written once in `flow_correlations.py`. | T418, T425, T224, T225, T407 | done (Claude Duet, 2026-12-26, D765): 230 recorded results unchanged but for rounding |
| T1312 | **Time to solve a flowsheet, measured.** Every example and two larger rows of loops, natively and in Pyodide, with a comparison of the answers before and after a change. | T513, T518 | done (Claude Duet, 2026-12-26): `engine/scripts/measure_solve.py`, `web/scripts/measure-solve.mjs`; times in `docs/SOLVE_TIMES.md` |
| T1313 | **Search for a further phase.** The largest part of the time of flowsheets with cubic equations of state, UNIFAC and NRTL: only ln φ is calculated, and what depends on temperature is kept. | T1312 | done (Claude Duet, 2026-12-26, D723): same answers to the last bit |
| T1314 | **Two liquids and salt solutions.** Short sums on plain numbers instead of arrays, no function calculated twice at one point. | T1312, T514, T359 | done (Claude Duet, 2026-12-26, D723): same answers to the last bit |
| T1331 | **Smooth wall for the liquid film of the reboiler tubes** (the maintainer's decision on D765), as in the shell-and-tube and double-pipe exchangers. Pressure drop keeps the roughness, the lower limits of Re stay. | T425, T1330 | done (Claude Duet, 2026-12-26, D766) |

## Optimization round (26 Dec 2026)

Faster and simpler, no new features. Site: T1303–T1309.

| ID | Task | Depends / cases | From | Status |
|---|---|---|---|---|
| T1303 | **Measure the opening of the site**: first and second visit, time until the engine is ready, download; a script that can be run again. | T1023 | Maintainer | done (Claude Duet): `docs/LOAD_TIME.md` |
| T1304 | **Unpack the Python packages in the browser**, beside the start of Python, and start all downloads at once. | T1303 | Slowest places | done (Claude Duet) |
| T1305 | **Compiled Python comes with the site** instead of being compiled in the browser; the large table of names is fetched when it is needed. | T1304 | Slowest places | done (Claude Duet) |
| T1306 | **SciPy is loaded when a calculation needs it**, not by every start of the engine. | – | Slowest places | done (Claude Duet) |
| T1307 | **SciPy is downloaded after the start**: 14 MB that neither the start nor a flash uses. | T1305, T1306 | Slowest places | done (Claude Duet) |
| T1325 | **Try CoolProp in the browser engine**: start, memory, accuracy, and the tests that use it as a reference. | – | Maintainer | done (Claude Duet): not added, the maintainer's decision (D744); `docs/COOLPROP_TRIAL.md` |
| T1326 | **Density of liquids under pressure above 0.95 Tc.** The effect of pressure was left out there; up to 39 % too light. | T1300, T1325 | Found while testing | done (Claude Duet, D745): 19 → 2.5 % on average over 20 fluids |
| T1332 | **Trial of the whole site**: a script opens and solves every example, the reboilers and every tool of the Analysis page in a browser, tries it offline, on a phone and in both languages, and sets every number beside an older version. | T1303, T1312 | Maintainer | done (Claude Duet, D768): `npm run try-site`, workflow *try site* |
| T1333 | **Where a first-time user got stuck**: raw names in messages, a run with missing inputs called "not converged", *Next input* without effect, a chosen way to specify forgotten, −0.00, units on top of each other, the welcome card over the File menu on a phone. | – | Trial of the site as a new user | done (Claude Duet, D767) |
| T1334 | **Two messages of the tools**: a sentence that began with ": " where there is no unit to name, and "PR is not available in the solid_liquid engine yet" where the tool needs an activity-coefficient method. | T1332 | Trial of the site | done (Claude Duet) |
| T1335 | **Lowest temperature above the melting point**: the solid–liquid tool names the melting point instead of "solid_liquid: t min is outside the allowed range" | T1332 | Trial of the site | done (Claude Duet) |
| T1308 | **Turkish names in the component search**: 150 common components, matched by CAS number, each name with a source; found in both languages, shown first in Turkish. Files keep the English name and id. | T1333 | Maintainer | done (Claude Duet, D705): `docs/TURKISH_NAMES.md` |
| T1309 | **Settings window opens on what is missing**: while a unit misses a required input, on *Inputs* with the cursor in the first empty one; on touch screens without the cursor, so that no keyboard opens. | T169, T1333 | Maintainer | done (Claude Duet, D706) |

## Distillation sequence prototype (maintainer-approved 27 Dec 2026)

A first step towards autonomous process design; the simulator stays general-purpose. The prototype lists the distillation sequences of a mixture, solves them at equal purity and explains the comparison. Eight tasks, no more.

**Order (maintainer, 27 Dec 2026, replaces the earlier gate):** implementation may start now, in the order of the *Depends* column. ChatGPT does the calculation (T1370, T1373, T1374, T1377), Claude Duet the sequences, screening, report and screen (T1371, T1372, T1375, T1376). The HDA–CHEMCAD comparison and the usability trial with 3–5 students stay open as later work and no longer block these tasks. Criteria and dependencies are unchanged. Scope, criteria and code to reuse are in the issue of each task.

| ID | Task | Depends | Acceptance criteria | Status |
|---|---|---|---|---|
| T1370 | **Purity and recovery constraints, whole-number stages** ([#375](https://github.com/open-processdesign/simulator/issues/375)). Let the existing Study optimiser hold a minimum mole fraction and a minimum recovery of a component in a product stream, and vary whole numbers (stages, feed stage). | – | On a column with known results the requested purity **and** the requested minimum recovery are both held; the number of stages and the feed stage come out as whole numbers. A specification that cannot be met is reported as such, separately from a solve that did not converge. | done (ChatGPT, #388) |
| T1371 | **Generator of distillation sequences** ([#376](https://github.com/open-processdesign/simulator/issues/376)). List every sequence of simple columns (one feed, two products, sharp splits) that separates an ordered mixture into its components. | – | 3, 4, 5 and 6 components give 2, 5, 14 and 42 sequences, none missing and none twice. Six components is the upper limit. Rigorous validation of the prototype stays limited to ternary mixtures; results for four to six components are labelled as not validated. | done (Claude, Duet; D769): `synthesis/sequences.py`; shared data in `synthesis/contract.py` |
| T1372 | **Shortcut screening and azeotrope check** ([#377](https://github.com/open-processdesign/simulator/issues/377)). Estimate each sequence with the shortcut method and leave out only those that are clearly worse; look for azeotropes and a second liquid first. | T1371 | On at least 20 feeds the best sequence of the rigorous solution is never eliminated. A candidate is **kept** whenever the screening is inconclusive (shortcut fails, its assumptions do not hold, or the difference is within its error). With an azeotrope or a second liquid phase it stops and says why. Every elimination stores its reason and the numbers behind it. | done (Claude, Duet; D770): `synthesis/screening.py`; checked with the costs of T1374, measure changed to the cost of the utilities (D771) |
| T1373 | **Rigorous solution at equal purity** ([#378](https://github.com/open-processdesign/simulator/issues/378)). Solve the remaining sequences with rigorous columns, all to the same product specifications. Ternary mixtures only. | T1370, T1371, T1372 | All three products reach the target purity and the minimum recovery; mass and energy balances close. Sequences are compared at equal purity, not at equal recovery alone (in a trial the cost gap changed from 14 % to 27 %). A numerical convergence failure and a physically infeasible specification are two different results, each with its evidence. A failed solve never counts as "infeasible" and never removes a candidate silently. | done (ChatGPT, #395; D852): `synthesis/evaluate.py` |
| T1374 | **Size, cost, bounded search and stop** ([#379](https://github.com/open-processdesign/simulator/issues/379)). Size and cost each sequence and improve it by a search with a fixed budget that the user can stop. | T1370, T1373 | The same input gives the same result. One economic basis for all candidates: same cost year and index, utility prices, annual operating hours and capital charge, all shown with the result. Stopping keeps the best result so far. **Targets, not limits, until measured on documented reference hardware:** first ranking under 5 s, improvement under 10 min. Record processor, memory, browser and version with each measurement. | done (ChatGPT, #396; D853): `cost_and_search` in `synthesis/evaluate.py`. The first ranking takes 10.6 s in the engine (target 5 s); time in the browser not measured |
| T1375 | **Report of evidence and reasons** ([#380](https://github.com/open-processdesign/simulator/issues/380)). Explain the comparison: what was calculated, on which basis, and why each candidate was accepted or rejected. | T1372, T1373, T1374 | Every candidate has a stated reason for being accepted or rejected, including those left out by the screening and those that did not converge. Every number points to a calculation or a source; no reliability score. When the difference is smaller than the uncertainty it says "cannot be distinguished". | done (Claude, Duet; D772, D773): `synthesis/report.py`, `web/src/report/sequences.ts`; checked on calculated ternary comparisons |
| T1376 | **Comparison screen** ([#381](https://github.com/open-processdesign/simulator/issues/381)). Show the sequences side by side and open any of them on the canvas. | T1371, T1374, T1375 | Works in Turkish, in English and on a phone. Any generated alternative, not only the best one, can be saved as an editable OPD project, opened again and solved with the same numbers. | done (Claude, Duet; D776, D777): `web/src/synthesis`, `web/src/analysis/SequenceTool.tsx` |
| T1377 | **Validation against a published example** ([#382](https://github.com/open-processdesign/simulator/issues/382)). **Part 1, literature search (done):** find a ternary example that compares the direct and the indirect sequence and publishes its inputs completely. **Part 2, calculation:** reproduce it. | literature search: – ; calculation: T1373, T1374 | Part 1: a source with feed rate and condition, composition, pressure, property method, stages and feed stages, reflux, purity or recovery and the duties of **both** sequences; the cost basis too if costs are compared. Each value is read in the original table, not in a summary, and what is missing is written down. Numerical tolerances for each quantity are justified (property data, rounding of the table, model differences) and recorded in `DECISIONS.md` **before** any of our results is compared with the published ones. Part 2: the same ranking as published; differences in stages, reflux and duty are stated. If no complete example is found, or the ranking is not reproduced and the reason stays unknown: stop and ask the maintainer. | calculation merged (ChatGPT, #400), ranking blocked [D851 comparison](validation/t1377/FORMAL.md). Ten duty checks within limits. Two flow gaps and two benzene purity misses. Ranking blocked pending matched recovery specifications. D970 [Lin replay](validation/t1377/LIN-2020.md) reproduces EPB 118's conditional indirect ranking. EPB 811 remains unresolved at the investigation thresholds. The maintainer opened G1 on 2026-12-28 on the EPB 118 result (D976). |

## Full vision in two tracks (maintainer-requested 27 Dec 2026)

The rest of the long-term vision (ten modules), after the eight tasks of the prototype. 104 tasks in two tracks: 52 for Claude Duet, 52 for ChatGPT. **The tracks are independent**: no task depends on one of the other track, nobody reviews or merges for the other, and each side owns its files (`docs/WORK_SPLIT.md`). Each side works from top to bottom through its own list, after its open prototype tasks (T1375 and T1376; T1377).

Valid for every row: runs in the browser without a server, no paid service, no invented number, no score of reliability, no classroom features. English and Turkish texts. The user decides; nothing changes a flowsheet by itself. What exists is extended, not written again.

### Track 1: evidence, methods, advice, languages (Claude Duet, T1400–T1451)

#### Evidence for the user's own flowsheet

Module 1. The Validation Center shows how well published cases are met; this shows which of them say something about the flowsheet that is open. Builds on `benchmark.py`, `validation/*.case.json` and *Data quality* (T315).

| ID | Task | Depends | Acceptance criteria | Status |
|---|---|---|---|---|
| T1400 | **Range of every published case.** Derive from each case what it covers: components, property method, kind of unit, temperature, pressure, composition, and the kind of evidence (measurement, textbook, standard, other simulator). | – | The index is built from the case files and never typed by hand; a test fails when a case is missing from it. What a case does not state is marked unknown, not guessed. | done (Claude Duet, D900): `engine/opd_engine/evidence/ranges.py` |
| T1401 | **Match a solved flowsheet to the cases.** For every unit and phase equilibrium of the open flowsheet: covered, partly covered (and by what it differs), or no evidence. | T1400 | The rule is written down in `DECISIONS.md` and uses stated facts only (same components, same method, inside the range). No score and no percentage of trust. On the flowsheets of the Validation Center their own case is found; a flowsheet with a component that no case has says "no evidence". | done (Claude Duet, D901): `engine/opd_engine/evidence/match.py` |
| T1402 | **Extrapolation and origin of parameters.** For the solved flowsheet: which correlations and pair parameters are used outside their range, by how much, and which are estimated or missing. | – | Extends *Data quality* instead of repeating it. Every line names the parameter, its source, its range and the value that was used. Checked on flowsheets with known gaps. | done (Claude Duet, D902): `engine/opd_engine/evidence/origins.py`, *Analysis → Data quality* |
| T1403 | **Error statistics of the cases.** Number of points, mean absolute error, root mean square error, bias and largest deviation, per quantity, method and kind of evidence. | T1400 | Calculated from the run of the cases, not stored by hand. Kinds of evidence are never pooled; relative errors only where the reference is not near zero. Two groups are recalculated independently in a test. | done (Claude Duet, D903): `engine/opd_engine/evidence/errors.py`, *Validation Center*, `opd benchmark` |
| T1404 | **Evidence panel in the results.** A list for the solved flowsheet: balances, ranges, parameters, published cases, gaps. Each line opens what is behind it. | T1401, T1402, T1403 | English, Turkish and phone. "No evidence" is shown as clearly as evidence. Agreement with another simulator is never called proof of accuracy. | done (Claude Duet, D904): *Results → Evidence*, `web/src/evidence/` |
| T1405 | **Evidence in the report.** The same list in the PDF and Word report, with references. | T1404 | The numbers in the report and on the screen are the same; the limits of the evidence are printed with it. | done (Claude Duet, D905): `web/src/report/evidence.ts` |
| T1406 | **Evidence over time, and its gaps.** Keep the errors of each release and show how they changed; list the combinations in the examples that no case covers. | T1401, T1403 | A change of an error between two releases is visible with both values. The gap list is generated. A new case is added only where an open source has the inputs; the others stay on the list. | done (Claude Duet, D906): `validation/releases/`, *Validation Center*, `docs/EVIDENCE_GAPS.md` |

#### How a number was calculated

Module 2. Steps for the units exist (T130, T312, T318); costs, solvers and streams are missing. A step shows what the engine did and is never rebuilt for display.

| ID | Task | Depends | Acceptance criteria | Status |
|---|---|---|---|---|
| T1407 | **Steps of costs and economics.** Equipment price, utilities, annual cost, NPV: equation, inputs, result, source. | – | Every step comes from the executed calculation; a test changes an input and sees the step change with it. The sum of the steps is the number shown. | done (Claude Duet, D916) |
| T1408 | **Steps of the iterative solvers.** Recycles, columns and optimiser: starting values, number of passes, tolerance, last residuals, and why it stopped. | – | The values are those of the run, for converged and failed runs. The time of a solve grows by less than 5 % on the solve-time tests. | done (Claude Duet, D917) |
| T1409 | **Steps of stream properties.** Enthalpy, density, heat capacity, K-values and phase split of a stream. | – | At least one step per property and per family of methods; the numbers agree with the stream table. | done (Claude Duet, D918) |
| T1410 | **From a result to its calculation.** An information button beside a result opens the step that produced it. | T1407, T1408, T1409 | Works in stream table, unit results and costs, by keyboard and on a phone. A result without a step says so. | done (Claude Duet, D919) |
| T1411 | **Limits, alternatives and evidence at the step.** At each step: range of use, other methods the app offers for it, and the published cases. | T1410, T1401 | Limits come from the source of the equation, with its reference; where none is known it says so. | done (Claude Duet, D920) |

#### Leaving out unsuitable property methods

Module 3. Elimination, not automatic choice: without measurements no rule knows whether NRTL or UNIQUAC is right. The user's choice is never changed (T101 stays as it is).

| ID | Task | Depends | Acceptance criteria | Status |
|---|---|---|---|---|
| T1412 | **What each property method can do.** One data file: phases, kinds of components, pressure range, parameters needed, known limits, each with its source. | – | Covers every method the app offers. The suggestion (T101) and the comparison (T199) read it, and their answers for the examples stay the same or the difference is explained. | done (Claude Duet, D932) |
| T1413 | **Parameters a method would have.** For the components of the flowsheet and every candidate method: which pairs have parameters, from where, in which range. | T1412 | Agrees with what the engine uses when it solves with that method; missing pairs are listed by name. | done (Claude Duet, D933) |
| T1414 | **Phase behaviour under each candidate.** Look for azeotropes and second liquids at the flowsheet's conditions with each candidate, and show where the methods disagree. | T1412 | Uses the existing search (`synthesis/screening.py`, `liquid_stability.py`, `ternary.py`), imported and not copied. Within a stated time budget; an unfinished search is reported as unfinished. | done (Claude Duet, D934) |
| T1415 | **Elimination with reasons.** Methods that cannot describe the mixture are left out, each with its reason; the rest are shown without an order of merit. | T1413, T1414 | Every elimination names a fact and its source. When nothing suitable remains, or nothing can be said, it says so. No confidence number. | done (Claude Duet, D935) |
| T1416 | **Method screen on the Thermodynamics page.** Candidates side by side: parameters, phase behaviour, reasons, evidence. The user chooses. | T1415, T1401 | Nothing changes without a click, and undo restores it. English, Turkish, phone. | done (Claude Duet, D941) |
| T1417 | **Check on known mixtures.** At least 20 mixtures whose azeotrope or second liquid is published. | T1415 | The wrong methods are left out and no method that describes the measurement within its tolerance is. Failures are listed in `docs/VALIDATION.md`, not tuned away. | done (Claude Duet, D936, D943) |

#### Comparing methods over a whole process

Module 4. Extends T199, T313 and T317. A difference between methods does not say which one is right.

| ID | Task | Depends | Acceptance criteria | Status |
|---|---|---|---|---|
| T1418 | **All suitable methods at once.** Solve copies of the flowsheet with every method that was not left out; progress, stop, results kept. | T1415 | The original is untouched. Stopping keeps what is finished. A failed solve is shown as failed, with its reason. The same input is not solved twice. | done (Claude Duet, D937) |
| T1419 | **Where the difference begins.** Find the unit at which two methods part, by solving each unit with the same inlets. | T1418 | On a flowsheet with a known cause that unit is named. Duties are compared as differences of enthalpy, so that different zero points do not count. | done (Claude Duet, D938) |
| T1420 | **What the difference costs.** Sizes, utilities and annual cost per method, on one basis. | T1418 | Uses `costing.py` and `utilities.py` as they are. Same prices, year and hours for all methods. | done (Claude Duet, D939) |
| T1421 | **Decisions that depend on the method.** Stages, purity, phases, equipment size and cost: which of them change with the method and which do not. | T1419, T1420 | The threshold for "changes" is stated for each quantity. Where the methods agree this is not presented as accuracy. | done (Claude Duet, D940) |
| T1422 | **Comparison with measurements, and report.** Where a published case covers the point, show each method's error; export the comparison. | T1421, T1401 | An order by accuracy appears only for quantities with independent measurements, and names them. | done (Claude Duet, D942) |

#### Advice on a running flowsheet

Module 5. Rules find candidates, the calculation decides. No language model, no guaranteed improvement.

| ID | Task | Depends | Acceptance criteria | Status |
|---|---|---|---|---|
| T1423 | **Register of rules.** One versioned data file: condition, values used, reason, source, range of use, drawback, the calculation that checks it. | – | Every rule has a source or is marked as our own heuristic. The same flowsheet gives the same advice. A rule without a check calculation is refused by a test. | done (Claude Duet, D907): `engine/opd_engine/advice/rules.py` |
| T1424 | **Try the advice.** Apply a change to a copy, solve it again and compare energy, cost, emissions and payback. | T1423 | Estimate and calculated value are labelled differently. If the copy does not solve or a product specification is lost, that is the answer. The copy opens as an editable flowsheet; the original is untouched. | done (Claude Duet, D908): `advice/compare.py`, `runtime.try_advice`; the button that opens the copy comes with the screen (T1430) |
| T1425 | **Rules for heat recovery.** Hot outlets that could heat a feed; heating and cooling across the pinch. | T1424 | Uses the existing pinch and network tools. The saving is confirmed by solving the changed flowsheet, with exchanger area and its cost. | done (Claude Duet, D909): rules `cooler_and_heater`, `hot_product`; `advice/heat.py` |
| T1426 | **Rules for columns.** Reflux, feed stage, stages and pressure against the utility that is used. | T1424 | Each piece of advice is confirmed at the same purity and recovery as before. | done (Claude Duet, D910): rules `reflux_high`, `few_stages`, `feed_stage`, `cold_condenser`, `high_pressure`; `advice/columns.py` |
| T1427 | **Rules for pressure.** Throttling after a pump or compressor, stages with intercooling, expander instead of valve. | T1424 | Power before and after comes from the solved units. | done (Claude Duet): rules `throttled_pressure`, `hot_compressor`, `valve_with_power`; `advice/pressure.py` |
| T1428 | **Rules for utilities and unnecessary steps.** Hotter steam than needed, heating followed by cooling, units without effect. | T1424 | A unit that is needed for start-up or control cannot be recognised; the advice says so. | done (Claude Duet, D911): rules `one_utility_level`, `heated_then_cooled`, `no_effect`; `advice/steps.py` |
| T1429 | **Rules for recycles, balances and data.** Slow recycles, build-up of a component, open balances, missing or extrapolated parameters. | T1423, T1402 | Uses `diagnostics.py`; no second diagnosis is written. | done (Claude Duet, D912): rules `slow_recycle`, `build_up`, `open_balance`, `uncertain_pair`; `advice/loops.py`, `advice/facts.py` |
| T1430 | **Advice screen and report.** List with reason, estimate, *Calculate* and result; sort by calculated benefit. | T1425, T1426, T1427, T1428, T1429 | English, Turkish, phone. Advice not yet calculated stands apart from calculated advice. The user can hide a rule. | done (Claude Duet, D913): *Results → Advice*, part *Advice* of the design report; `web/src/advice/` |
| T1431 | **Are the rules right?** For every rule at least three flowsheets where it must speak and three where it must stay silent. | T1425, T1426, T1427, T1428, T1429 | The share of advice that did not improve the flowsheet is published per rule. A rule that is wrong more often than right is removed. | done (Claude Duet, D914): `docs/ADVICE_RULES.md`, written by `engine/scripts/advice_check.py`; `uncertain_pair` was narrowed to liquids |

#### More languages

Module 10. Last on this side, one language after the other. Only this side touches the language system; new texts of the other side stay in English and Turkish and appear in English elsewhere until they are translated.

| ID | Task | Depends | Acceptance criteria | Status |
|---|---|---|---|---|
| T1432 | **Numbers that can be read two ways.** When a typed number such as 1,234 can mean two values, show at the field how it was read. | – | How numbers are read does not change, so no saved input changes its meaning. No hint for a number that has one reading. | done (Claude Duet, D921) |
| T1433 | **Tests of the languages.** Missing and unexpected texts, placeholders, formulas and units kept, overflow on a phone, PDF, Word and CSV, and the same results in every language. | – | A flowsheet solved in every language gives the same numbers and the same file. The tests run for each language that is added, without new test code. | done (Claude Duet, D922) |
| T1434 | **A third language without work for others.** One file per language, loaded only when chosen; a missing text appears in English and is counted. | T1433 | A pull request that adds texts in English and Turkish only stays green. The start of the site does not get slower. Shown to work with a test language. | done (Claude Duet, D923) |
| T1435 | **Glossary.** Terms of thermodynamics and equipment in every planned language, each with a source; symbols, formulas and units that stay as they are. | – | Used by a test: a protected term that was translated, or a glossary term translated differently, is reported. | done (Claude Duet, D924) |
| T1436 | **Spanish.** Texts of the app, by the glossary. | T1434, T1435 | All language tests pass, nothing missing. The language is marked "machine translation, not reviewed" in the menu until a person who knows the subject has read it. | done (Claude Duet, D925) |
| T1437 | **Brazilian Portuguese.** Texts of the app, by the glossary. | T1434, T1435 | All language tests pass, nothing missing. The language is marked "machine translation, not reviewed" in the menu until a person who knows the subject has read it. | done (Claude Duet, D925) |
| T1438 | **German.** Texts of the app, by the glossary. | T1434, T1435 | All language tests pass, nothing missing. The language is marked "machine translation, not reviewed" in the menu until a person who knows the subject has read it. | done (Claude Duet, D925) |
| T1439 | **French.** Texts of the app, by the glossary. | T1434, T1435 | All language tests pass, nothing missing. The language is marked "machine translation, not reviewed" in the menu until a person who knows the subject has read it. | done (Claude Duet, D925) |
| T1440 | **Italian.** Texts of the app, by the glossary. | T1434, T1435 | All language tests pass, nothing missing. The language is marked "machine translation, not reviewed" in the menu until a person who knows the subject has read it. | done (Claude Duet, D925) |
| T1441 | **Polish.** Texts of the app, by the glossary. | T1434, T1435 | All language tests pass, nothing missing. The language is marked "machine translation, not reviewed" in the menu until a person who knows the subject has read it. | done (Claude Duet, D925) |
| T1442 | **Dutch.** Texts of the app, by the glossary. | T1434, T1435 | All language tests pass, nothing missing. The language is marked "machine translation, not reviewed" in the menu until a person who knows the subject has read it. | done (Claude Duet, D925) |
| T1443 | **Indonesian.** Texts of the app, by the glossary. | T1434, T1435 | All language tests pass, nothing missing. The language is marked "machine translation, not reviewed" in the menu until a person who knows the subject has read it. | done (Claude Duet, D925) |
| T1444 | **Other scripts.** Fonts for Devanagari, Chinese, Japanese and Korean on the site and in PDF and Word, loaded only for these languages. | T1434 | No empty boxes in any of the three; licences recorded; other languages download nothing more. | done (Claude Duet, D926) |
| T1445 | **Hindi.** Texts of the app, by the glossary. | T1444 | All language tests pass, nothing missing. The language is marked "machine translation, not reviewed" in the menu until a person who knows the subject has read it. | done (Claude Duet, D925) |
| T1446 | **Simplified Chinese.** Texts of the app, by the glossary. | T1444 | All language tests pass, nothing missing. The language is marked "machine translation, not reviewed" in the menu until a person who knows the subject has read it. | done (Claude Duet, D925) |
| T1447 | **Japanese.** Texts of the app, by the glossary. | T1444 | All language tests pass, nothing missing. The language is marked "machine translation, not reviewed" in the menu until a person who knows the subject has read it. | done (Claude Duet, D925) |
| T1448 | **Korean.** Texts of the app, by the glossary. | T1444 | All language tests pass, nothing missing. The language is marked "machine translation, not reviewed" in the menu until a person who knows the subject has read it. | done (Claude Duet, D925) |
| T1449 | **Right to left.** Layout, tables, dialogs and reports from right to left; flowsheet, formulas and numbers stay left to right. | T1433, T1434 | Checked in the browser tests and in PDF and Word. | done (Claude Duet, D927) |
| T1450 | **Arabic.** Texts of the app, by the glossary. | T1449 | All language tests pass, nothing missing. The language is marked "machine translation, not reviewed" in the menu until a person who knows the subject has read it. | done (Claude Duet, D925) |
| T1451 | **User guide in the further languages.** Translate `docs/USER_GUIDE.md` for the languages that exist by then. | T1436, T1437, T1438, T1439, T1440, T1441, T1442, T1443, T1445, T1446, T1447, T1448, T1450 | Same sections and pictures as the English guide; marked as not reviewed until a person has read it. | done (Claude Duet, D928) |
| T1452 | **A flash that fails by chance.** A stream with a component left over by rounding (6e-17) did not flash at about one temperature in twelve. Found while a cooler was split for the advice (T1428). | – | The stream of the acetone stripper flashes at every temperature from 300 to 370 K, and the results stay the same. | done (Claude Duet) |
| T1453 | **Calculate in the advice, on the live site.** `npm run try-site -- --only advice` presses *Calculate* for every advice of every example, holds the screen against the answer of the engine, and opens and runs each changed copy. | T1430 | Every advice on the examples gives the result of the engine run outside the browser. | done (Claude Duet) |

### Track 2: optimisation, design, templates, 3D (ChatGPT, T1500–T1551)

#### Optimisation

Module 6. Extends the Study optimiser (T155, T294, T1370); no second optimiser.

| ID | Task | Depends | Acceptance criteria | Status |
|---|---|---|---|---|
| T1500 | **Stop, continue, budget.** For the optimiser, Pareto and uncertainty: progress, a limit of solves or time, stop between two solves, best result so far kept, continue later. | – | Stopping does not restart the engine and leaves the flowsheet as it was. Stopping and continuing gives the same result as one run. | done (ChatGPT, #402) |
| T1501 | **Which inputs to vary.** List the inputs of the flowsheet that can be varied, with physical limits and the size of their effect. | T1500 | Each limit has a reason (phase, material, range of the method) that is shown. The user picks; nothing is varied without that. | done (ChatGPT, #405) |
| T1502 | **Scaling and several starts.** Scale variables and constraints; start from several points. | T1500 | Same seed, same result. The answer is called the best found, never the optimum of all. On test problems with several optima the known best one is found, or the miss is reported. | done (ChatGPT, #417) |
| T1503 | **Check of an optimum.** Solve the result again from a cold start; margins of the constraints, variables at a limit, values outside the range of the method; conflicts when nothing is feasible. | T1500 | A result that does not reproduce is not shown as an optimum. Infeasible, not converged and out of budget are three different answers. | done (ChatGPT, #419) |
| T1504 | **More objectives.** Energy, utilities, emissions, waste, recovery, capacity, annual cost and NPV, ready to choose. | – | All come from the existing calculations (`costing.py`, `utilities.py`, `footprint.py`), imported and not copied. | done (ChatGPT, #420) |
| T1505 | **Equipment alternatives.** Replace a unit by another that does the same task (valve or expander, one or several stages, kinds of exchanger) and compare. | T1503, T1504 | Same duty and products in every alternative. Each opens as an editable flowsheet. Alternatives without a cost correlation say so. | done (ChatGPT, #421) |
| T1506 | **Optimisation under uncertainty.** For small flowsheets: the best design over the samples of T159I instead of at one point. | T1500, T1502 | Number of solves announced before the start. Shown on a case where the robust and the nominal design differ, checked by a full scan. | done (ChatGPT, #422) |
| T1507 | **Compare several good designs.** The good results side by side, with their constraints; save each as a project. | T1503, T1504 | English, Turkish, phone. A saved design opens and solves to the same numbers. | done (ChatGPT, #423) |
| T1508 | **Check against published optima.** At least three problems with complete published inputs, and full scans of small ones. | T1502, T1503 | Tolerances are justified in `DECISIONS.md` before the comparison. What is not reproduced is written down. | done (ChatGPT, #428). Beale missed D957. See validation/T1508.md |

#### Distillation sequences beyond three components

Module 8. **Gate G1 open (2026-12-28, maintainer, D976).** D970 EPB 118 is the basis. EPB 811 remains unresolved. T1511 through T1521 can proceed in dependency order. Each task needs its own published example to validate its results.

| ID | Task | Depends | Acceptance criteria | Status |
|---|---|---|---|---|
| T1509 | **Open set of sequence examples.** Sequence problems with complete inputs that anyone can solve again; at least one published example in which the indirect sequence wins. | – | Each value read in the original table. Inputs that a source lacks are named. If one of them reproduces a published ranking within limits fixed before, gate G1 is open. | blocked (ChatGPT, #429). System 2 fails D958. CET indirect winners lack column inputs. See validation/t1509. [Lin EPB 118](validation/t1377/LIN-2020.md) supplies a conditional indirect winner at common specifications under D970. EPB 811 and BPP remain partial. The maintainer opened G1 on 2026-12-28 on the EPB 118 result (D976). |
| T1510 | **Solve each separation once.** The same separation occurs in many sequences; keep its result. | – | Same numbers as without the store. 4 components need 10 solves instead of 15 columns, 5 need 20 instead of 56. The first ranking of T1374 is measured again against its target of 5 s. | partial (Duet since D1006, before ChatGPT, #430). Distinct inlet states require 13 and 40 solves. First ranking exceeded 5 s. See validation/t1510. D1074 reduced the first ranking from 93 to 81 solves (16.55 to 15.71 s), with identical results. The 5 s target is still missed. |
| T1511 | **Four components, rigorous.** Solve and compare the five sequences at equal purity and recovery. | gate G1, T1510 | All products on specification, balances closed, a reason for every candidate. Compared with a published four-component example. | partial (Duet since D1006, before ChatGPT). With the D979 rate correction all ten trees on two feeds match the purity within 5e-6 and meet the recovery minima. Recovery is not equal, it differs by up to 2.7e-3. The duties cannot be distinguished. One tree takes 70 to 155 s, so the 55 s budget in the app leaves trees unevaluated. The rigorous results remain not validated. The [D978 Ghadrdan shortcut comparison](validation/t1511/GHADRDAN.md) passes 9 of 20 values and misses the winner group and three of six source-distinguishable pairs. D1074 reduced isolated alcohol SEQ-1 from 90 to 47 solves (50.06 to 27.12 s), with identical results. The bounded alcohol fixture qualified 0 of 5. With D1077 all five alcohol trees qualify within 55 s; the hydrocarbon trees still do not. |
| T1512 | **Five components, within a budget.** 14 sequences; screening, order of work and stop. Six components stay at the screening. | T1511 | The best sequence of a full rigorous run is never left out on the test feeds. Time and memory measured on a computer and a phone. | partial (Duet since D1006, before ChatGPT). With D981 exact reuse all 28 trees on two feeds qualify offline, in half the time and with identical results. With D1077 a tree takes 16 to 42 s. Within the 55 s budget 2 of 14 alcohol trees and no hydrocarbon tree qualify, so the coverage test passes on the alcohols and fails on the hydrocarbons (validation/t1512). Phone and memory not measured. Not validated. |
| T1513 | **Pressure of every column.** Choose the pressure from the utilities at both ends, within the limits of the method. | T1511 | Shown on a mixture where the choice changes the ranking. Limits (vacuum, critical point, decomposition if known) are named. | partial (ChatGPT, D982): engine option and rigorous replay in `validation/t1513/`; no ranking reversal across the three prespecified feeds, not validated |
| T1514 | **Heat from one column to another.** Condenser of one column heats the reboiler of another. | T1513 | Balance closes over the pair; the temperature difference is kept everywhere; saving and extra cost against the same sequence without it. Compared with a published example. | partial (Duet since D1006, before ChatGPT, D983). Direct alkane replay closes with 2.687 MW recovered and an 11 K approach at both ends. Mtogo et al. table checks pass. Matched Aspen balances and sizing remain partial. Results are not validated. See [T1514](validation/t1514/README.md). Since D1008 the page offers the coupling and shows its result. |
| T1515 | **Several feeds and mixed products.** More than one feed; products that are mixtures instead of pure components. | T1511 | The simple case gives the same candidates as before. Balances over the whole sequence close. | partial (Duet since D1006, before ChatGPT). [D984 replay](validation/t1515/README.md) preserves the legacy case and closes both two-feed trains and the single mixed-product cut. Independent validation remains open. Since D1008 the page offers a second feed and mixed products. |
| T1516 | **Flash before the column.** A flash or a partial condenser where light gases are present. | T1511 | Only offered where the phase split supports it; compared with the sequence without it at the same products. | partial (ChatGPT, D985). The [engineering replay](validation/t1516/README.md) passes phase gating and the matched pentane train comparison. The propane baseline and an independent published comparison remain open. Results are not validated. |
| T1517 | **Absorber and stripper as alternatives.** For gases that a column could only separate with refrigeration. | T1516 | The solvent is given by the user. Recovered solvent and its losses are part of the comparison. | done (ChatGPT), engine request under D990 for two gas components. The user names the solvent; recovery, losses and make-up are in the comparison. Operating cost only, results not validated. No view in the app. See [the replay](validation/t1517/README.md). |
| T1518 | **Azeotropes: two pressures.** When the composition of the azeotrope moves with pressure, offer two columns at two pressures. | T1513 | Uses the azeotrope search of T1372. Compared with a published example; when the shift is too small it says so. | partial (ChatGPT, D991; not validated). Candidate: [Mtogo et al. (online 2022), Tables 1–4](https://doi.org/10.1021/acsomega.2c05959). Tables 1–2 give property packages and base column pressures, stages, feed/recycle trays, reflux and diameters. §2.1 gives feeds; exact feed temperature, Aspen interaction coefficients and complete stream/specification sets are missing. |
| T1519 | **Azeotropes: solvent or decanter.** Extractive distillation with a solvent that the user names; decanter where two liquids form. | T1518 | Residue curves show that the split is possible before anything is solved. Compared with the ethanol examples of the repository and one published design. | partial (ChatGPT, D1073). The app screens solvent and decanter requests before solving, shows products against limits, and opens the result. Both D994 requests replay. Results stay not validated pending published matched loop inputs. See [the replay](validation/t1519/README.md). |
| T1520 | **How firm is the ranking?** Vary prices, feed and method; show at which value the order turns, and the trade-off between cost and emissions. | T1511 | The turning points are calculated, not interpolated from two solves. No order inside the uncertainty (D772). | done (ChatGPT), engine request under D988. Price and hours turning points come from the solved duties, feed trials are solved rigorously, and no order is given inside the uncertainty. Results are not validated. No view in the app. See [the replay](validation/t1520/README.md). |
| T1521 | **Screen for more components.** Trees of up to 42 sequences, filter, comparison of selected ones. | T1512, T1514 | Readable on a phone. Every candidate can be opened and saved. Results without validation are marked. | done (ChatGPT, #478), D995. The app marks every sequence as not validated. See [the sequence screen guide](docs/SEQUENCE_SCREEN.md). |

#### Process templates

Module 7. For users, and as the building blocks of the design below. A process is only added when its inputs are published completely: fewer templates than named is an accepted result, and the row then says which are missing.

| ID | Task | Depends | Acceptance criteria | Status |
|---|---|---|---|---|
| T1522 | **Data of a template.** A file beside the OPD file: source, category, design variables, limits, assumptions, alternatives, state of validation. | – | The OPD format does not change, so every saved file stays readable. The existing examples get their data first. | done (ChatGPT, #431). D960 |
| T1523 | **Capacity and purity in, sized process out.** The user enters capacity, purity and a few design variables; the process is solved and sized. | T1522 | Works for the HDA template and one column. Outside the range of the template it refuses and says why. | done (ChatGPT, #432). Preliminary top sizing under D961 |
| T1524 | **Template library screen.** Category, search, source, limits, state of validation. | T1522 | Extends the design goals (T102). English, Turkish, phone. | done (ChatGPT, #433) |
| T1525 | **Petrochemical processes.** Up to 6, among them the existing HDA, cumene and ethane cracking. | T1522 | Each template: complete published inputs with reference, result against the published values with tolerances set before, limits, known gaps. Existing calculations only. | partial (ChatGPT, #434). Fixed-geometry Fogler point passes. HDA R-6 duty and D972 reactor gaps remain. Full matching HDA and cumene replays need source settings. See validation/T1525.md. |
| T1526 | **Separation processes.** Up to 5, among them the existing extractive and rigorous columns. | T1522 | Each template: complete published inputs with reference, result against the published values with tolerances set before, limits, known gaps. Existing calculations only. | partial (ChatGPT, #435). Gil duty now uses ethanol mass and passes. Preheated references need a separate point. Both original teaching columns still lack matched reference cases. See validation/T1526.md. |
| T1527 | **Energy systems.** Up to 4: steam cycle, heat recovery, gas turbine if the units allow it. | T1522 | Each template: complete published inputs with reference, result against the published values with tolerances set before, limits, known gaps. Existing calculations only. | partial (ChatGPT, #436). The published CMU whole steam cycle passes. The variable-property Brayton screen has six gaps against the cold-air source. See validation/T1527.md. |
| T1528 | **Hydrogen production.** Up to 3: steam reforming, shift, purification. | T1522 | Each template: complete published inputs with reference, result against the published values with tolerances set before, limits, known gaps. Existing calculations only. | partial (ChatGPT, #437). NETL still passes 18 of 19 D969 checks. The Deka equilibrium screen misses CO. Matched NETL shift stages, knock-out settings and PSA inputs remain open. See validation/T1528.md. |
| T1529 | **Carbon capture.** Up to 3: membranes (exists) and physical solvents. Amines only if T1281 is resumed; do not wait for it. | T1522 | Each template: complete published inputs with reference, result against the published values with tolerances set before, limits, known gaps. Existing calculations only. | partial (ChatGPT, #438). D1071 records two membrane and five gas-water gaps. CEMCAP lacks a complete membrane boundary. Selexol and Rectisol lack matched property and block inputs. See validation/T1529.md. |
| T1530 | **Chemical production.** Up to 5, among them the existing DME and MTBE; methanol, ammonia. | T1522 | Each template: complete published inputs with reference, result against the published values with tolerances set before, limits, known gaps. Existing calculations only. | partial (ChatGPT, #439). D1071 records six DME gaps and a published MTBE column outlet. The saved reactor lacks a matched outlet. Methanol and ammonia recycle inputs remain incomplete. See validation/T1530.md. |
| T1531 | **Refrigeration.** Up to 2 cycles. | T1522 | Each template: complete published inputs with reference, result against the published values with tolerances set before, limits, known gaps. Existing calculations only. | partial (ChatGPT). D1071 cold-room benchmark passes 11/11 and Purdue passes 13/13. The biomass case retains seven D967 gaps and needs the original REFPROP state calculation. See validation/T1531.md. |
| T1532 | **Water treatment.** Up to 2: reverse osmosis, evaporation. | T1522 | Each template: complete published inputs with reference, result against the published values with tolerances set before, limits, known gaps. Existing calculations only. | partial (ChatGPT). Evaporation passes 4/4 at unit level. D1071 records missing seawater feed inputs and incompatible transport settings for the alternate RO reference. See validation/T1532.md. |
| T1533 | **Keep the templates right.** Solve every template at its published point and at the ends of its range on each change. | T1523, T1525, T1526, T1527, T1528, T1529, T1530, T1531, T1532 | A template that no longer solves or leaves its tolerance fails the check. The time of the checks is stated. | done (ChatGPT), current library under D973. All 37 saved points solve. Eight documented open boundaries reject their input, 35 templates have no range and 24 measurements retain recorded gaps. See `validation/templates/README.md` for coverage and timing. Source work stays partial in its own rows. |

#### From a goal to a process

Module 8, further. Limited to the processes of the library: the program says what it cannot design. T1534 and T1537 are free of the gate; the others also need gate G1.

| ID | Task | Depends | Acceptance criteria | Status |
|---|---|---|---|---|
| T1534 | **Controlled changes of a flowsheet.** Insert, remove, replace or reconnect units by written rules; recognise the same structure twice. | T1505 | Every result is a valid flowsheet with closed connections; the rule that made it is stored. A limit on the number of candidates. | done (ChatGPT, D974). Validated OPD edits with provenance, exact port-aware structure comparison, and a reported cap of 32 distinct candidates. See `docs/FLOWSHEET_CHANGES.md`. |
| T1535 | **Recycle structure of a reaction.** For a given reaction and conversion: recycle, purge and the separation behind the reactor. | gate G1, T1534, T1511 | Follows a published procedure (Douglas). On HDA the known structure is among the candidates. | done (ChatGPT). D986 matches the direct HDA topology and Table 12.2-1 sharp balances. Physical separation performance remains not validated. |
| T1536 | **Heat recovery for a candidate.** Heat exchanger network for a generated process, with the existing synthesis (T253). | gate G1, T1535 | The network is solved inside the flowsheet, not only on paper; cost with and without it. | done (ChatGPT), engine request under D989. The network is solved inside the HDA flowsheet, with cost with and without it. Capital is incomplete, so there is no whole-plant cost verdict. Results are not validated. No view in the app. See [the replay](validation/t1536/README.md). |
| T1537 | **Compare routes to a product.** Processes of the library that make the same product, on one basis. | T1523, T1524 | Same capacity, purity, prices and year. Where the library has one route only, it says so. | done (ChatGPT), engine comparison and audited inventory under D975. No library product has two costed routes yet: every real pair is refused with its reason, and the successful path is shown on a synthetic pair. See `docs/PRODUCT_ROUTES.md`. |
| T1538 | **Design brief.** Product, capacity, purity, raw materials, hours, objective, limit of investment; answers which parts the library covers. | gate G1, T1537 | Missing or contradictory entries are named. Outside the covered processes nothing is generated. | done (ChatGPT), engine request under D987. Five example briefs behave as required, and nothing is generated. No library template has complete capital costs yet, so a brief with an investment limit is refused. Capacity and purity at the outlet are checked by a later solve. No form in the app. See `docs/DESIGN_BRIEF.md`. |
| T1539 | **One process family from brief to design.** Benzene from toluene: generate, solve, size, price, optimise, compare, explain. | gate G1, T1535, T1536, T1538 | The design is compared with the published one; differences are explained. Stop and budget work. Every candidate has a reason and opens as a project. | partial (Duet since D1006, before ChatGPT), engine request under D992. Both orders are generated, solved, sized and priced, compared with Douglas and CHEMCAD, and open as projects; stop and budget work. The purge search now converges on designs with rigorous columns, and the best point of both orders lies on its upper limit of 0.17. Open: capital is incomplete, results are not validated, no form in the app. See [the replay](validation/t1539/README.md). |
| T1540 | **What general design would need.** A written study: which steps carry over to a second family, which do not, cost in solves. | T1539 | Measured numbers from T1539, and a recommendation to the maintainer to go on or to stop. No code. | done (ChatGPT), D993. See [the study](docs/GENERAL_DESIGN.md). |

#### Ribbon and working with results

See [the baseline map](docs/RIBBON_MAP.md) and D997. All rows follow the input windows T1552 and T1553. Reuse the existing commands, forms and tests. Each row delivers one PR with its positive and failing-path checks. A scoped solve continues to use the existing engine models and requires its own published comparison before any validated claim (D976).

| ID | Task | Depends | Acceptance criteria | Status |
|---|---|---|---|---|
| T1560 | **[Ribbon][R02,R23] Share command execution and guards.** Register translated names, keys, target and availability for existing actions and use the same execution path from ribbon, menus, phone and keyboard. | T1552, T1553 | A writable object action runs once from each entry point. A target removed after the menu opened, a locked layer or a read-only document refuses the action with an accessible reason. Editing keys stay native in inputs. | done (ChatGPT), D1051. |
| T1561 | **[Ribbon][R03,R04,R14,R22] Extend the T170 shell and contextual routes.** Keep Run All and Next Input available, add group overflow and the seven wide shortcuts, and link to existing views and T1552/T1553 editors by capability. Wire new executors as their rows land. | T1560 | Wide, compact and phone layouts reach the same supported actions, and selecting FEED-2 in P&ID leaves the normal tab active. A missing selection, missing output or disappeared object explains the disabled action and leaves focus on a valid control. V01/V09/V10. | done (ChatGPT), D1052. |
| T1562 | **[Ribbon][R05,R06] Track run identity and preflight full solves.** Use physical revision, dependency freshness and document/run identity to control result publication. Expose Check Inputs and honest full-run status. | T1560 | A valid full solve routes to Streams, and changing a downstream duty stales the affected branch while display changes keep values fresh. Missing inputs link to the field. Duplicate requests and replies for a changed document/revision cannot publish, and failures retain the dated last success as history. V01/V02/V05. | done (ChatGPT), D1053. |
| T1563 | **[Ribbon][R07] Recalculate one supported unit.** Preview its boundaries and execute the selected unit through the adapter with a scoped trace. | T1561, T1562 | With fresh inlets the heater alone executes, matches a full solve at identical inputs within predeclared repository tolerances, and leaves other results correctly marked. A stale inlet or inseparable loop refuses the isolated run and names the cause or required expansion. V02/V04. | done (ChatGPT), D1054. PR #494. Software parity only. |
| T1564 | **[Ribbon][R08,R10,R11] Bind result views and output to one eligible run snapshot.** Connect drawer, inspector and Results by object and expose balance boundary, basis, sign, residual and available tolerance. | T1561, T1562, T1563 | The same current object and unit basis produce the same values in all views and exports. Mixed, stale or scoped results cannot produce a current plant balance/full report. A missing term or zero denominator has an explicit status. V04. | done (ChatGPT), D1055. PR #495. |
| T1565 | **[Ribbon][R09,R11] Build selected stream and unit tables.** Add eligible sources, property/phase/basis and object selection, sort/reorder/filter/transpose, saved view, precision, canvas links and headed TSV, with selection available to plot and export. | T1564 | A reopened view preserves order and basis, and TSV copies exactly the selected values with headings. An unavailable phase or stale row is explained and never copied as zero. V07. | done (ChatGPT), D1056. PR #496. |
| T1566 | **[Ribbon][R12] Export actual Excel workbooks and verify CSV parity.** Generate the documented sheets from the shared selection in the browser, retaining numeric types, scope, diagnostics and units. | T1564, T1565 | An independent reader opens the workbook and verifies full values, types, units, headers and scope in EN/TR and alternate unit sets. Duplicate/long sheet names and formula-like labels are safe, with missing, zero and negative values distinct. An ineligible scope refuses export. V07/V08. | done (ChatGPT), D1057. |
| T1567 | **[Ribbon][R13] Plot a selected table or engine profile.** Open one XY editor from the ribbon, table, unit and analysis where data is eligible. | T1565 | Real selected data and column profiles retain order and axis units and offer an equivalent table. Incompatible dimensions or missing sources show a reason, gaps interrupt the line and a singleton stays a point. V06. | done (ChatGPT), D1058. PR #499. |
| T1568 | **[Ribbon][R15] Preview and run group, upstream and downstream scopes.** Include the selected unit in directional scopes and check side feeds and indivisible dependencies. | T1563, T1564 | A valid group preview matches the execution trace and preserves independent results. A stale side feed or coupled loop refuses execution or offers explicit expanded scope before any solve. V03/V04. | partial (ChatGPT), D1059. Scope equivalence passes. Opaque equipment links have no reference solver. |
| T1569 | **[Ribbon][R16,R17] Control and diagnose the active solve.** Show actual order, messages and available convergence data, with real cancel/restart and separate result clearing and supported guess reset. Gate step/resume on true solver checkpoints. | T1562, T1563 | done (ChatGPT), D1062. |
| T1570 | **[Ribbon][R18,R19] Edit, retain and export plots.** Reuse supported profiles and analysis curves, add chart galleries and format/inspection controls, and save definitions separately from frozen series. Export images and full source data, with a report handoff. | T1566, T1567 | A chart can be reopened and exported with matching units/data even when display is downsampled. Incompatible axes, invalid log values or a deleted source produce an actionable refusal or remapping prompt. V06/V12. | done (ChatGPT), D1063. |
| T1571 | **[Ribbon][R20,R21] Preview and publish a scoped report.** Extend DesignReport with ordered sections, saved templates and one preview snapshot for PDF, DOCX, print and sheets, including selected streams and eligible charts. | T1564, T1565, T1570 | The same ordered sections, scope and values appear in preview and files, including a multipage EN/TR case. A stale selection requires refresh, and a partial snapshot cannot publish as a full plant report. V04/V07/V12. | done (ChatGPT) |
| T1572 | **[Ribbon][R22,R23] Complete workspace commands and discovery.** Add file lifecycle actions, missing canvas edits, command search, Help routes and quick-access/shortcut preferences using the existing surfaces, including QuickFind's layout reset. | T1561, T1571 | A command found by either language uses the same guard, a valid port-aware edit preserves connections, and layout reset preserves the process. Invalid ports, locked targets and forbidden edits are refused. Cancel on a dirty close keeps the document open. V10/V11. | done (ChatGPT), D1066. |
| T1573 | **[Ribbon][R24] Keep and compare run snapshots.** Reuse revisions/comparison for document-scoped, dated runs with pins and compatible A/B, delta and percent views. | T1564, T1565 | Reopening and comparing two compatible snapshots keeps the correct documents, scope, phase, component basis and units. Unmatched identities, incompatible bases and zero references explain why a delta or percentage is unavailable. V11. | done (ChatGPT, D1064) |
| T1574 | **[Ribbon][R25] Verify the release workflow.** Replay V01–V13 using existing CI checks where they fit. Record widths, zoom, touch, keyboard/screen reader, old files and same-device package, latency, export and memory measurements. | T1560–T1573 | Valid full and scoped workflows lead from calculation to chart, workbook and report at the specified widths. Missing sources, old responses and read-only edits are caught in the release checks. Record independent use or explicitly mark V13 pending. | partial (ChatGPT), D1078. V09 fixed in #512. V10 touch and V12 with workbook, chart and report pass with the browser engine. Pending: a real screen reader and V13, which need a person. |
| T1575 | **[Ribbon][R07] Run any standalone unit.** Extend the selected preview and adapter execution to all independently solvable units. | T1563, T1564, T1565 | Identical inputs match full results within D1060 limits. Coupled scopes and stale inlets name the cause. Preserve V02 and selected-output gates. | done (ChatGPT), D1060. Software equivalence. |
| T1576 | **Load Analysis texts with the Analysis page.** Derive shared startup keys at build time and load the remaining Analysis texts with the route in all 15 languages. | T1023, T1434 | Direct links, language changes and offline visits render translated text. A failed Analysis download can be retried. Startup and Analysis texts have separate gzip budgets. | done (ChatGPT), D1061. |
| T1577 | **Coursework problems solved and compared.** Typical undergraduate problems with published answers, faults repaired with a test each. No new features. | – | Source, inputs, limit set before, result and cause of each miss are recorded. | partial (ChatGPT), D1068. 17 of 19 pass, two misses explained in validation/T1577-a.md. |
| T1578 | **Coursework problems solved and compared.** Typical undergraduate problems with published answers, faults repaired with a test each. No new features. | – | Source, inputs, limit set before, result and cause of each miss are recorded. | partial (ChatGPT), D1069. 8 of 14 pass, misses explained in validation/T1578.md. Fixed conversion, psychrometry and evaporation open. |
| T1583 | **Dilute volatile solutes in water.** Acetone at 27 °C is about 2.3 times too volatile with the tabulated NRTL pair (T1578, case B04), and no message says so. Decide between a warning, a Henry recommendation and a better fitted pair. | T1578 | The absorber example of T1578 gives the published stage count within one stage, or the user is told why not. | open |
| T1579 | **The missing texts of 13 languages.** Translate the 232 texts that show in English. | T1434 | No text is missing in any language; placeholders, numbers, units and glossary pass the checks. | done (Gemini and Claude), D1075. Machine translation, not reviewed. |
| T1580 | **README and contributing guide as of today.** Verify current capabilities and validation limits, update the README and contributor instructions, add a pull request template and screenshot script, and propose updated newcomer issues. | - | README example and language counts have a regression test. Screenshots come from a script. | done (ChatGPT, pictures by Claude), D1076. |

#### Plant in three dimensions

Module 9. Passed from ChatGPT to Claude Duet on 28 December 2026 (D944); done in the order T1541–T1547, T1551, T1548–T1550. A concept drawing, marked as such on the screen and in every export: no layout, piping or safety design.

| ID | Task | Depends | Acceptance criteria | Status |
|---|---|---|---|---|
| T1541 | **Dimensions of the equipment.** Diameter, height, area and volume of every unit from the existing sizing. | – | Each dimension is marked calculated, entered or schematic. None is invented without the mark. | done (Claude, Duet, D945): `engine/opd_engine/plant_dimensions.py`; the table on the screen comes with T1542 |
| T1542 | **Viewer.** three.js (MIT), loaded only when the view is opened; camera, light, ground, scale. | – | The start of the site stays within its budget. Opening and closing ten times does not raise the memory. Without WebGL there is a message. | done (Claude, Duet, D946): Results → 3D plant, with the table of the dimensions |
| T1543 | **Vessels, columns, tanks, reactors.** Shapes drawn from the dimensions. | T1541, T1542 | Own geometry, no bought models. Dimensions on the screen agree with the table. | done (Claude, Duet, D947): `web/src/plant3d/vessels.ts` |
| T1544 | **Exchangers, pumps, compressors, the rest.** Shapes for all other units; a neutral shape for units without one. | T1541, T1542 | All kinds of units of the format are covered by a test. | done (Claude, Duet, D947): `web/src/plant3d/equipment.ts` |
| T1545 | **Placement.** Automatic arrangement along the flow; the user can move equipment. | T1543 | No overlaps on the examples. Same flowsheet, same arrangement. Positions stay with the project without changing the OPD format for older files. | done (Claude, Duet, D948): `web/src/plant3d/arrange.ts` |
| T1546 | **Pipes.** Routes between the nozzles, diameter from the pipe sizing where it exists. | T1545 | No pipe through equipment on the examples; pipes without a calculated diameter are marked. | done (Claude, Duet, D949): `web/src/plant3d/pipes.ts` |
| T1547 | **Move and inspect.** Orbit, walk, labels, selection with the results of the unit or stream. | T1544, T1545 | The same numbers as in the tables. Keyboard and touch. | done (Claude, Duet, D1000) |
| T1548 | **Colours and flow.** Temperature, pressure or flow as colour with a scale; moving flow. | T1546, T1547 | The scale names unit and limits. Movement can be switched off and follows the setting of the system. | done (Claude, Duet, D1002): `web/src/plant3d/colours.ts`, `flow.ts` |
| T1549 | **Look inside.** Sections, transparency, trays and tubes. | T1543, T1544 | The number of trays and tubes is the calculated one, otherwise marked as schematic. | done (Claude, Duet, D1003): `web/src/plant3d/inside.ts` |
| T1550 | **Export and arrangements.** glTF file; two arrangements side by side. | T1546 | The file opens in an independent viewer. The mark "concept, not for construction" is inside it. | done (Claude, Duet, D1004): `web/src/plant3d/gltf.ts` |
| T1551 | **Large plants and phones.** Measure 50, 100 and 200 units and a phone. | T1546, T1547 | Frame rate and memory are recorded with the device; below a stated limit the detail is reduced. | done (Claude, Duet, D1001): `docs/PLANT_3D_SPEED.md`; no real phone was measured |


#### Input windows

| ID | Task | Depends on | Done when | Status |
|---|---|---|---|---|
| T1454 | **One frame for every input window.** Three sections, the drawing with its streams, a line that says what is missing, "enter only one" groups, calculated values in grey below the inputs; movable, other sizes, full screen on a phone. | T1553 | Every equipment opens in the frame and the line leads to the missing input. | done (Claude, Duet, D1005): `web/src/flowsheet/window/` |
| T1455 | **Fluid equipment in the frame.** Mixer, splitter, component splitter, pump, compressor, expander, valve, pipe. | T1454 | Every required input stands in the first section. The engine splits by fractions only; a split by molar or mass flow is not offered. | done (Claude, Duet, D1005): `web/src/flowsheet/window/fluid.test.tsx` |
| T1456 | **Heat and flash in the frame.** Heater and cooler, two-stream exchanger with hot and cold sides, flash, three-phase flash, decanter. | T1454 | As T1455. The engine takes temperature, duty or vapour fraction; subcooling, superheat and temperature change are not offered. | done (Claude, Duet, D1005): `web/src/flowsheet/window/ExchangerInputs.tsx` |
| T1457 | **Columns in the frame.** Shortcut, detailed, absorber, stripper; the window says from where the stages are counted. | T1454 | As T1455. Condenser and reboiler show only the specifications that the engine has. | done (Claude, Duet, D1005): `web/src/flowsheet/window/ColumnInputs.tsx` |
| T1458 | **Reactors in the frame.** Conversion, equilibrium, Gibbs, CSTR, PFR; coefficients in a table. | T1454 | As T1455. | done (Claude, Duet, D1005): `web/src/flowsheet/window/CoefficientTable.tsx` |
| T1459 | **All other types and the last check.** One test opens every type of the catalogue. | T1455–T1458 | Required inputs in the first section, the line at the bottom is right; ethanol–water (feed, pump, mixer, heater, column) is built from the windows and solved in the browser test. | done (Claude, Duet, D1005): `web/src/flowsheet/window/everyType.test.tsx`, `engine/tests/test_window_inputs.py` |
| T1552 | **Feed window.** Edit feed conditions and choose components in a single table before connecting a line. | — | Enter the ethanol–water example from an empty sheet, connect it, and solve. | done (ChatGPT), D996. The example is entered on an empty sheet and solves in the browser test. |
| T1553 | **Input windows for the other equipment.** Bring specifications and connections into each unit's window. | T1552 | Fill the required inputs from the first tab of each equipment window. | done (ChatGPT), D998: first round, specifications and connections on the first tab. The second round (comparison with CHEMCAD's windows, status bar, sketch with stream names) belongs to Claude Duet, T1454 on. |
| T1554 | **Specifications the engine lacks.** Heater/cooler: subcooling, superheat and outlet-to-inlet temperature change. Splitter: specified outlet mass or molar flow. Ordinary pump: pressure ratio, specified shaft power, on/off and an NPSH-available calculation option. SCDS-style column: condenser subcooling, separate condenser drop and reflux/bottom pump pressures, and heat-transfer area and coefficient to surroundings. Audit the remaining types against maintainer-supplied windows. | T1553 | Identify matched source cases, implement supported modes and validate each against published data. | partial (Claude, Duet, D1007, before ChatGPT D1067). In the windows: heater subcooling, superheat and temperature change; splitter molar and mass flows; pump pressure ratio, shaft power, on/off and NPSH available; column condenser subcooling, condenser drop, pump pressures and heat loss. Open: no published example compared for these inputs, splitter flows with solids, audit of the remaining types. |
| T1555 | **Choose the property method from the components.** Follow the existing suggestion for new processes, show the reason, and allow manual selection. | T101, T1552, T1553 | Verify edits, undo, old files, draft, import and the ethanol–water browser workflow. | done (ChatGPT), D1050. |
| T1581 | **Time of the rigorous column solve.** Profile and speed up the stage and property paths. Recheck the existing column and sequence fixtures, including a second liquid phase. | D1074 | Same results under D1077, full stability checks of every final stage, and before/after wall times. | partial (ChatGPT), D1077. Isolated fixtures agree exactly, and all 28 five-component trees match the saved results. |
| T1582 | **Keep drawing labels clear of text, symbols and ports.** Measure shipped examples at fit, 50%, 69%, 100% and 150%. | D1079 | Zero visible text overlaps at those zooms. Select objects to reach hidden details. Record before and after counts. | done (ChatGPT). 423 to zero overlaps in 22 drawing replays, including solved HDA. |

## Archive: open tasks set aside (maintainer, 25 Dec 2026)

The maintainer put every open and blocked task aside to concentrate on what exists. **Do not start these**; they are resumed only when the maintainer asks. Nothing was deleted: number, text and reason are unchanged, and *From* names the section each row came from. To resume one, move its row back and set its status. Planned validation cases without a test keep their reasons in `docs/validation_case_plan.csv`.

### Started, not finished

| ID | Task | Depends / cases | From | Status |
|---|---|---|---|---|
| T1028 | **JOSS paper draft** (`paper.md`, `paper.bib`): need, features, validation results. Submission is the maintainer's decision. | T1017, T1021 | General gaps | draft done (Claude, D482): `paper/`; not submitted, open points for the maintainer in `paper/README.md` |
| T1281 | Amine absorber and regenerator on the flowsheet with Kent and Eisenberg's equilibria; needs components for the amines in a gas–liquid column. | T352 | Found while testing | half done, stopped at the maintainer's request (Claude): draft pull request [#354](https://github.com/open-processdesign/simulator/pull/354), branch `agent/T1281-amine`, not merged. What works and what is left: `PROGRESS.md` on that branch |

### Ready to start

| ID | Task | Depends / cases | From | Status |
|---|---|---|---|---|
| T1282 | Measured H₂S over MDEA (Jou, Mather and Otto 1982, 1993) to check and correct the constant of MDEA; no table with numbers could be opened. | T352 | Found while testing | todo, not started. Candidate source, reported, not checked: Skylogianni et al. 2020, "Hydrogen sulfide solubility in 50 wt% and 70 wt% aqueous methyldiethanolamine at temperatures from 283 to 393 K and total pressures from 500 to 10000 kPa", Fluid Phase Equilibria 511, 112498, Tables 8 and 9, reported as CC BY 4.0, [repository entry](https://ntnuopen.ntnu.no/ntnu-xmlui/handle/11250/2650436); the measurements contain methane |
| T1283 | Electrolyte NRTL at other temperatures and for mixtures: parameters over temperature from open measurements with `calc/electrolyte_fit.py`. | T346, T349 | Found while testing | todo, not started |
| T1273 | **Boiling and critical points without a second source.** With these constants Peng and Robinson's equation misses the boiling point by more than a factor of two in pressure, and the tables at hand disagree: 1,6-diisocyanatohexane (400, 486 or 528 K), 3-chlorophenyl isocyanate, 9,10-dihydrophenanthrene, 1,2-naphthalenediol, lactide, 1,6-hexanediol, succinic and glutaric acid, the zirconium halides, potassium iodide. Find measured values in open papers (ThermoML). | T372 | Found while testing | todo (data) |
| T1275 | **Film inside a vessel that is let down.** Free convection by Churchill and Chu follows Haque's nitrogen experiment only with viscosity and conductivity that leave out pressure; with values that agree with the reference equation within 1 % the gas comes out 4 K too cold on average (193 K; measured 188 at the bottom to 207 at the top). Compare with more experiments and choose the film for them; until then the tool keeps the old values. | T494, T374 | Found while testing | todo |
| T1347 | **Diffusion in liquids that are far from ideal.** The Vignes mean leaves out the thermodynamic factor: in the middle of alcohol or acetone with water it is 3 to 5 times the measured mutual diffusivity. Take the factor from the activity model of the flowsheet, or say when it is missing. | T198, T578 | Found while testing | todo |
| T1348 | **Mixed crystals of varying composition** on PITZER flowsheets (potassium with ammonium sulfate, for example). Needs open measurements of both phases. | T1341 | Found while testing | todo |
| T1349 | **Carbamate** on PITZER flowsheets, for solutions with much ammonia and CO₂. Today a warning says that it is left out. | T1340 | Found while testing | todo |

### Blocked: needs a source that can be opened, or an independent expert

| ID | Task | Depends / cases | From | Status |
|---|---|---|---|---|
| T212 | Packing constants chosen from a database instead of entered; hydraulics and mass-transfer height exist (T156, T159J). | T299 | Equipment and mechanical design | blocked: the table was removed (T1041, D404); entering the constants by hand still works |
| T258 | Impact categories other than climate change. Needs an open inventory database; the carbon footprint is T159I2. | T159I2, T308 | Energy and sustainability | blocked |
| T299 | Packing area, void fraction and packing factors. | – | Reference datasets | blocked: the Stichlmair constants had only an uploaded book page as source, so the table was removed (D404); needs a source that can be opened |
| T304 | Fouling resistances by service. | – | Reference datasets | blocked (data): one open measurement series (six records). Design tables belong to TEMA; reports and articles that repeat them have no open licence; the tables of gas-side values in JPL 83-74 could not be read. Needs an openly licensed source |
| T333 | Complete Hayden-OConnell vapor association, including flowsheet coupling and independently validated association data. | T191; PR #276 | Thermodynamic models | blocked (Duet, 25 December: the equations of Appendix A come out garbled in the text of the PDF and its host is closed to the session, so no constant could be read with certainty; no other open source found): not on the flowsheet yet. Openable source for the full correlation found: Appendix A (p. 45–48) of https://backend.orbit.dtu.dk/ws/files/162276269/Solubility_of_syngas_components_in_water_acetic_acid_and_alcohol_using_new_standard_fugacity_methodology.pdf; it has parameters only for a few components (acetic acid, CO2, CO, CH4, N2). NRTL parameters must be fitted with the same vapour, so the regression needs the option too |
| T421 | Extend plate exchanger rating to two-phase heat transfer and pressure losses. | T209 | Heat transfer and thermal equipment | partly done (Claude, 2026-12-24): boiling between plates; blocked: no readable source for condensation and two-phase friction between plates |
| T430 | Expand fouling resistance data with service conditions and applicability under existing task. | T304 | Heat transfer and thermal equipment | blocked with T304 |
| T492 | Assess DIERS-style reactive/multiphase relief model coverage and implement only with independent qualified review. | T159E | Process safety and operability | blocked: independent expert review required |
| T495 | Develop coupled dynamic relief-network analysis with independent safety review. | T205, T159F2 | Process safety and operability | blocked: independent expert review required |
| T500 | Extend reactive-system thermal-runaway assessment with independent data and qualified safety review. | T151, T159F2 | Process safety and operability | blocked: independent expert review required |
| T501 | Develop validated multiphase relief piping network calculations; require independent safety review. | T205, T159E | Process safety and operability | blocked: independent expert review required |
| T595 | Parity verification/coverage: Complete Hayden-OConnell vapor association, including flowsheet coupling and independently validated association data. | T333; VAL-TH-0593–VAL-TH-0604 (12) | Validation suites: Thermodynamic and physical properties | blocked by T333 |
| T716 | Parity verification/coverage: Expand random packing catalogue and integrate selection without duplicating the existing work. | T392; VAL-DS-0211–VAL-DS-0215 (5) | Validation suites: Distillation, mass transfer and batch separation | blocked: no case can run; the packing table was removed for want of a source that can be opened (D404), waits for T299 and T392 |
| T796 | Parity verification/coverage: Extend plate exchanger rating to two-phase heat transfer and pressure losses. | T421; VAL-HT-0209–VAL-HT-0216 (8) | Validation suites: Heat transfer and utilities | blocked: waits for T421 (condensation and two-phase friction between plates have no source yet); 2 of 8 cases linked |
| T995 | Parity verification/coverage: Assess DIERS-style reactive/multiphase relief model coverage and implement only with independent qualified review. | T492; VAL-ST-0337–VAL-ST-0344 (8) | Validation suites: Solver, stress/edge, safety and other engineering calculations | blocked: T492 waits for an independent expert review |
| T998 | Parity verification/coverage: Develop coupled dynamic relief-network analysis with independent safety review. | T495; VAL-ST-0361–VAL-ST-0368 (8) | Validation suites: Solver, stress/edge, safety and other engineering calculations | blocked: T495 waits for an independent expert review |
| T1003 | Parity verification/coverage: Extend reactive-system thermal-runaway assessment with independent data and qualified safety review. | T500; VAL-ST-0401–VAL-ST-0408 (8) | Validation suites: Solver, stress/edge, safety and other engineering calculations | blocked: T500 waits for an independent expert review |
| T1004 | Parity verification/coverage: Develop validated multiphase relief piping network calculations; require independent safety review. | T501; VAL-ST-0409–VAL-ST-0416 (8) | Validation suites: Solver, stress/edge, safety and other engineering calculations | blocked: T501 waits for an independent expert review |
| T1027C | **Hayden–O’Connell on a screen** (#276). The engine takes effective pair parameters, which users do not have. Needs the correlations from critical data and dipole moment, from a source that can be opened. | T191 | General gaps | blocked: source |
| T1360 | **Hydrate: sour natural gas, butanes and ethane-rich gas.** Compare methane with H₂S (Noaker and Katz 1954) and mixtures with butanes with measured points, and correct the constants for gas with much ethane (1.7 K low) or nitrogen (1.5 K low at 5 MPa). | T1302 | Found while testing | blocked (no openly readable table found). Candidate sources, reported, not checked, no reuse licence confirmed: Smith, Pack and Barifcani 2017, [doi 10.1016/j.jct.2017.08.013](https://doi.org/10.1016/j.jct.2017.08.013), Table 3 (methane with n-butane and isobutane); Bülbül 2007, METU thesis, Tables 8.1 and 8.2 (low H₂S, gauge pressures) |

### Without a number

- Demo video (from M2 / M3).
