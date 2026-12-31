# Ribbon and working with results

Base `e0bf85405d439792c07e1f94f0a9f36305dc8d75` (main at handoff). States come from the implementation and test source at that revision. **Exists** means the requested behavior is present. **Partial** means a relevant path exists with a gap. In-progress input work is credited only for the controls it owns. Tests listed below were inspected, with no test run or browser session in this pass.

The [queue](../TASKS.md#ribbon-and-working-with-results) and [D997](../DECISIONS.md#d997---ribbon-inventory-and-delivery-order) govern the follow-up. T1552 (feed) and T1553 (other equipment) are on the maintainer's separate input-window branch and are prerequisites, not ribbon rows. The maintainer's supplied GitHub snapshot had PRs #479 (T1519) and #354 (stopped T1281), and issues #382 and #45–49. None owns a ribbon gap. #382 is validation evidence and #45/#49 concern contributions and feedback. GitHub history and the other worktrees were outside this audit.

## Packages

T1576 keeps Analysis labels used by the ribbon and Quick Find in the startup
catalog. The same rule covers other views, reports and equipment dialogs.
Use a literal `analysis.` prefix for shared keys, including keys with computed
segments such as `analysis.${tool}.title`. The build keeps matching keys and
checks that each reference resolves to an existing key or family. The Analysis
route waits for its own catalog on direct links and language changes.

Web paths below are relative to `web/src/` unless indicated. Existing task IDs identify behavior to reuse.

| ID | State | Evidence at base | Remaining difference | Task |
| --- | --- | --- | --- | --- |
| R01 | exists | This inventory, baseline code and tests | Inventory delivered by this pass. | D997 |
| R02 | done for the existing workspace shell | `web/src/lib/commands.ts`, `flowsheet/commands.test.tsx` | The ribbon, context menus, phone tools and keyboard use the same executors and live guards. A refusal is announced in the workspace live region. | T1560 |
| R03 | partial | T170/T172/T1561; `CommandBar.tsx`, `ribbonTools.ts`, `MoreSheet.tsx`, `ribbon.test.tsx`, `e2e/ribbon.spec.ts` | Fixed Run and Next Input, ordered workspace tabs, measured group folding and the phone More sheet. Browser replay and further width and accessibility checks remain. | T1561, T1574 |
| R04 | partial | T161/T170/T1561; `CommandBar.tsx`, `ribbonTools.ts`, `results/RunButton.tsx` | Home shows the seven wide shortcuts. Run, Streams, Unit results and Report have working destinations. Run selected opens the equipment boundary. Create chart and Excel show availability reasons. | T1561, T1563, T1566, T1567 |
| R05 | exists | `state/runIdentity.ts`, `state/RunProvider.tsx`; run identity and document tests | Full-run records bind replies to the document and physical revision. Dependency marks preserve unaffected branches. A dated last success remains visible when the current attempt fails. | T1562 |
| R06 | exists | `flowsheet/useIssues.ts`, `components/nextInput.ts`, `results/RunButton.tsx`; `workspace.test.tsx`, `web/e2e/simulation.spec.ts` | Check Inputs and Run share preflight. Messages open the affected editor, a valid full run opens Streams, and status reflects the active attempt and the freshness of the result. | T1562 |
| R07 | exists | T1563/T1575, scoped adapter, SelectedRun, selected-run tests | Preview and execute one unit through its existing solver step with named boundary and coupling checks. The full-run overlay follows D1054/D1055. | T1575 |
| R08 | partial | T163/T165/T166; `flowsheet/Dock.tsx`, `SidePanel.tsx`, `SettingsWindow.tsx`, `results/ResultsPage.tsx`; `results/results.test.tsx` | Views reuse table/cards in places, with different freshness gates. Use one eligible source and shared object links for drawer, inspector and Results. The existing input/result surfaces and T1552/T1553 are destinations. | T1564 |
| R09 | partial | T140B; `results/StreamRowChoice.tsx`, `StreamTable.tsx`, `UnitResults.tsx`; `results/streamProperties.test.tsx` | Row visibility and unit conversion exist. Add scoped object/property selection, order, saved layout, basis and precision controls, transpose, filtering and selection-to-output. | T1565 |
| R10 | partial | T146; `results/BalanceSection.tsx`, `balance.ts`; `results/balance.test.tsx`, `engine/tests/test_balance.py` | Full-flow balances and residuals already render. Add explicit boundary, basis, tolerance and incomplete-term handling, and prevent scoped or mixed-revision results from enabling plant balances/reports. | T1564 |
| R11 | partial | T14/T132/T285; `components/useExports.ts`, `report/model.ts`, `results/StreamTable.tsx`; `report/report.test.ts` | Export hooks share a current-run gate, but tables, CSV and reports assemble values separately. Use one immutable, unit- and scope-aware selection with freshness checked at use. | T1564, T1565 |
| R12 | implemented | T1566 Excel command on desktop and phone, typed OOXML in `results/xlsx.ts`, and the same selected matrix for Excel and CSV. `workbook.test.ts` and `read_workbook.py` cover V07/V08 in English and Turkish, SI and METRIC. | Uses current full snapshots. Custom exports preserve filter, order, transpose and units. The existing results CSV keeps its layout. Browser download coverage is in `e2e/custom-table.spec.ts`. Chart sheets are T1570. | T1566 |
| R13 | implemented | T1567, D1058; `results/ChartEditor.tsx`, `results/ChartEditor.test.tsx`, `e2e/custom-table.spec.ts` | The ribbon, phone, selected table, unit profile and sensitivity share a lazy numeric XY editor. V06 covers stage numbers, temperature and composition units, gaps and single points. Browser verification is pending. | T1570 for saved definitions, formats, galleries and exports |
| R14 | partial | T169/T170/T172/T1561; `ribbonTools.ts`, `FlowsheetPage.tsx`, `SettingsWindow.tsx`, `ribbon.test.tsx` | Unit, feed stream, calculated stream, group, block and P&ID instrument routes follow the object capabilities. Opens the T1552/T1553 editors, explains missing results and restores focus on selection loss. Output context follows the later table, plot and report tasks. | T1552, T1553, T1561, T1565, T1570, T1571 |
| R15 | partial | Engine previews and executes group and inclusive upstream/downstream scopes. Complete recycles and local studies use the full-run block and study solvers. Stale inlets name their source and offer an expanded preview. | Opaque equipment links are refused. HDA T-102 is absent from the examples. | T1568, D1059 |
| R16 | implemented | Simulation ribbon and phone More, `RunProvider.tsx`, engine worker | Stop withdraws publication and either interrupts the solver or replaces its worker. Restart repeats the last scope with current inputs. Clear drops run results and overlays. Step and resume require checkpoints. Reset is gated because the engine stores no user-resettable guesses. | T1569 |
| R17 | implemented | Lazy Solver drawer in `analysis/Diagnostics.tsx`, shared Messages list, engine runtime diagnostics | First execution order, elapsed time, tear streams, effective method and recorded passes, tolerance and residuals. No estimated progress. Issues open their unit or stream and focus a supplied field when available. | T1569 |
| R18 | implemented | T1570, D1063, `results/ChartEditor.test.tsx`, `e2e/custom-table.spec.ts` | The chart window lists selected tables, unit profiles, sensitivity, pump curves, binary phase diagrams and phase envelopes. It explains missing results, keeps series gaps, checks log values and Y dimensions, and preserves keyboard inspection when the drawing is thinned. | T1570 |
| R19 | partial | T1570, D1063, `results/workbook.test.ts`, `results/read_workbook.py`, `e2e/custom-table.spec.ts` | Definitions and separate pinned values travel in the OPD file. Export SVG, 2× PNG, browser image clipboard, full CSV and editable Excel scatter charts. The full workbook adds a stream matrix. Report selection is stored for T1571. Standalone plot PDF and desktop Excel verification remain open. | T1570, T1571 |
| R20 | implemented | `results/DesignReport.tsx`, `report/template.ts`, `report/scoped.tsx` | One ordered section list with keyboard buttons, four start sets and 12 browser-local templates. Missing sections show a reason. Preview captures a current run and requires refresh after a source or design change. | T1571 |
| R21 | implemented | `report/export.ts`, `report/render.ts`, `report/scoped.test.ts` | Preview, PDF/print, Word and selected equipment sheets use the same localized blocks. Register charts from the Plots tab. At 25 streams the fixture has seven portrait or four landscape table slices. The Chromium page count and phone checks await the maintainer's browser run. | T1571 |
| R22 | implemented; browser tests passed | `components/FileMenu.tsx`, `components/ribbonTools.ts`, `state/Documents.tsx`, `lib/commands.ts` | File lifecycle, Help routes, selection alignment and distribution, and stream reconnection have shared command paths. Symbol transforms and solver control remain dependencies. | T1572 |
| R23 | implemented; browser tests passed | `flowsheet/QuickFind.tsx`, `flowsheet/WorkspaceCommands.tsx`, `lib/commandSearch.ts`, `lib/commandPrefs.ts` | Bilingual command and object search, browser-local quick access and shortcut settings. | T1572 |
| R24 | implemented | D1064 extends `state/revisions.ts`, `analysis/Revisions.tsx` and `ProcessComparison.tsx` with document-scoped terminal snapshots, pins, names, read-only results and A/B, delta and percent columns. | Exact IDs and compatible quantities only. Scope, method, phase, component or unit conflicts and undefined percentages are labeled. CSV uses the comparison matrix. XLSX selection export requires a current full result. | T1573 |
| R25 | partial | T1017/T1022–T1024/T1029; `web/e2e/accessibility.spec.ts`, `large.spec.ts`, `views.spec.ts`, `web/src/opd/upgrade.test.ts` | Add the ribbon-specific release matrix and same-device performance measurements, with independent use recorded or pending. Keep feature checks with their owning tasks. | T1574 and V owners below |

Totals for R01-R25 in state order are **3 exists / 19 partial / 0 in progress / 3 missing / 0 blocked / 0 out of scope**.

## Section 4 commands

T1560 registers the existing shell routes with stable IDs in
`web/src/lib/commands.ts`. It covers edit and history actions, selection
windows, grouping, canvas menu insertion and notes, view controls, Quick Find,
Save, Next Input, the result dock and quick report exports. The existing shortcut hints
and keyboard bindings use the same entries.
The object reference captured at menu opening is resolved against the current
document at execution.

T1561 adds the following groups. The phone's More sheet shares the supported
routes. Its drawing bar retains direct selection controls. Run and Next Input
are fixed across desktop tabs. Run checks inputs before starting the full flowsheet.

| Tab | Groups and commands wired in T1561 |
| --- | --- |
| File | Existing file, feed import, drawing export, examples, share and support menu. |
| Home | Run selected | exists | Opens the selected equipment boundary and checks it before execution (T1575). |
| Simulation | Check Inputs and Discard run during an active request, plus Diagnostics, calculation steps and canvas Messages. Diagnostics opens the existing independent Analysis tool. |
| Flowsheet | PFD, P&ID, Arrange equipment and Select all units on the canvas. From another view the group opens the flowsheet. |
| Properties | Components, Thermodynamics, Property data and Phase diagram. |
| Results | Summary, Streams, Unit results, Balance, Equipment list, Economics and canvas Messages. The shortcut pair opens the dock on the drawing and the existing full sections elsewhere. |
| Plots | Existing Profiles, Phase diagram and Pump curve. |
| Analysis | Studies (Sensitivity, Targets, Optimiser, Uncertainty, Dynamics), mixture and process studies (Model comparison, Process comparison, Regression), and costs (Heat exchanger network, Cash flow). |
| Reports | Short summary, design report, templates, unit sheets, selected stream report, drawing, instrument list, preview, CSV, Excel, PDF, Word and print. |
| View | Stream overlays, Names, Symbols, Grid, Snap, Minimap, Fit, Layers, Reset workspace, Explorer, Dock, Units/properties and Focus mode where their panels exist. |
| Tools | Canvas Quick Find, Data library and Validation center. |
| Help | Lessons, Tour and Report an issue. |
| Selection | Settings, current results and drawing choices for units. Input settings for feed streams and results for streams. Open for blocks, inspection for P&ID instruments and valves, and applicable clipboard, group and delete actions. |

The design report shortcut opens the existing designer when the full run is
current and converged. Selected, group, upstream and downstream runs
preview the equipment boundary before execution. Excel (T1566) and Create chart (T1567) are pending. Later
commands land with shared eligible
result sources and balances (T1564), selectable tables (T1565), active solver controls (T1569), editable and saved
plots (T1570), scoped report preview and publication (T1571), file and drawing
edits and discovery (T1572), and comparison of saved runs (T1573). The command
inventory below maps the individual gaps.

An existing destination can satisfy a command even when it lives outside the ribbon. T1561 covers routing to existing destinations. IDs in this table identify additional behavior.

| Tab | Command | State | Current location or gap |
| --- | --- | --- | --- |
| File | New | exists | FileMenu opens a blank process through Documents. |
| File | Open example | exists | FileMenu example list and ExampleLibrary. |
| File | Open local | exists | FileMenu file picker → Documents import. |
| File | Recent documents | partial | Documents restores open drafts and the last closed draft. Add a recent list with reselect fallback (T1572). |
| File | Save | exists | TopBar/FileMenu download OPD JSON. |
| File | Save As | partial | Download uses the process name. Add explicit save under a new filename (T1572). |
| File | Make copy | partial | ShareBanner can copy a shared process. Add a copy action for a local draft (T1572). |
| File | Import | exists | FileMenu opens OPD/DWSIM and offers workbook/CSV feed import (T1025/T1026). |
| File | Export | exists | FileMenu drawing and share actions alongside CommandBar report and CSV actions. Workbook separately below. |
| File | Print | partial | PDF route prints report HTML. Route a File print action to the shared preview (T1571). |
| File | Document info | partial | ProcessName, StatusBar and Results Summary expose separate fields. Provide a single destination (T1572). |
| File | Close | partial | DocumentTabs confirm/cancel and retain last closed. Add explicit save/discard/cancel (T1572). |
| Home | Run | exists | RunButton starts full simulation. |
| Home | Next missing input | exists | CommandBar/PhoneBar → nextInput → selection and field focus. |
| Home | Cut | missing | Canvas has copy, paste and delete but no cut executor (T1572). |
| Home | Copy | exists | CommandBar/context/keyboard → canvas copy. |
| Home | Paste | exists | CommandBar/context/keyboard → canvas paste. |
| Home | Duplicate | exists | CommandBar/context/keyboard → canvas duplicate. |
| Home | Delete | exists | CommandBar/context/keyboard → canvas remove. |
| Home | Streams | exists | CommandBar opens Dock Streams. |
| Home | Unit results | exists | CommandBar opens Dock Units. |
| Home | Messages | exists | CommandBar opens Dock Messages. |
| Home | Create plot | missing | Existing profile views and dedicated analysis charts have no general creation action (T1567). |
| Home | Excel | missing | Feed workbook import only (T1566). |
| Home | Report | exists | CommandBar PDF/Word and Results report. |
| Simulation | Check Inputs | exists | Opens the Messages dock with the existing validation results and links to the affected editor (T1562). |
| Simulation | Run All | exists | Shared preflight, single-flight execution and revision-checked publication (T1562). |
| Simulation | Run selected unit | exists | Same command and preview as Home, including the phone ribbon. |
| Simulation | Run group | exists | Previews selected equipment, including units inside drawing blocks (T1568). |
| Simulation | Run upstream | exists | Previews equipment ancestors through the chosen unit (T1568). |
| Simulation | Run downstream | exists | Previews the chosen unit and all equipment descendants (T1568). |
| Simulation | Step / resume | blocked | The reference solver cannot suspend and resume from a checkpoint. Both commands show that reason. |
| Simulation | Stop | implemented | Poll the stop signal where shared memory is available. Replace the worker otherwise or after a two-second wait for acknowledgement. |
| Simulation | Restart | implemented | Repeat the last scope with current inputs and a new run identity. Check scoped boundaries again before execution. |
| Simulation | Clear results | implemented | Clear runtime results and overlays independently of inputs and guesses. |
| Simulation | Solve order | implemented | The Solver drawer lists units in the order they first ran, as reported by the engine. |
| Simulation | Recycles | implemented | The Solver drawer lists actual tear streams, methods and observed pass residuals. |
| Simulation | Convergence | implemented | The Solver drawer shows elapsed time, state, recorded iterations and residuals, and links to the issues. |
| Simulation | Solver settings | partial | The Solver drawer shows the effective recycle tolerance and limit. Analysis Diagnostics settings apply to its own check. |
| Simulation | History / Compare runs | implemented | Opens the lazy browser run history or saved-run comparison. The phone More sheet uses the same commands (T1573). |
| Flowsheet | PFD/P&ID | exists | FlowsheetPage drawing switch. |
| Flowsheet | Search unit gallery | exists | Palette search and canvas QuickFind. |
| Flowsheet | Connect / reconnect stream | partial | FlowsheetPage port connection and stream insertion paths. Add an explicit endpoint reattach path with port validation (T1572). |
| Flowsheet | Tag | exists | SidePanel object IDs, drawing tags and Analysis Tags. |
| Flowsheet | Annotation | exists | FlowsheetPage note actions and drawing NoteShapes. |
| Flowsheet | Select | exists | Canvas single/multi-selection and explorer selection (FlowsheetPage/NavPane). |
| Flowsheet | Align | missing | Automatic layout works on the drawing, without selected-object alignment (T1572). |
| Flowsheet | Distribute | missing | No selected-object spacing action (T1572). |
| Flowsheet | Rotate / flip | missing | No equipment orientation command preserving port attachments (T1572). |
| Flowsheet | Auto arrange | exists | FlowsheetPage and CommandBar View use arrange. |
| Flowsheet | Drawing export | exists | FileMenu/useDrawingExport → SVG, PNG, DXF. |
| Properties | Components | exists | ComponentsPage. |
| Properties | Property package | exists | ThermoPage and unit method settings. |
| Properties | Component parameters | exists | Analysis PropertyData and ThermoPage method parameters. |
| Properties | Interaction data | exists | ThermoPage binary parameter table and overrides. |
| Properties | Data source | exists | PropertyData, ThermoPage parameter provenance and Analysis Data Library. |
| Properties | Applicability | exists | Thermo MethodScreen and property/analysis data. |
| Properties | Phase inspection | exists | Analysis mixture phase diagram/envelope and stream phase display. |
| Results | Summary | exists | Results Summary. |
| Results | Streams | exists | Results and Dock StreamTable. |
| Results | Units | exists | Results and Dock UnitResultCards. |
| Results | Components | exists | StreamTable and SidePanel StreamResults composition and the Balance component table. |
| Results | Phases | exists | StreamTable and SidePanel StreamResults show phase data when supplied. |
| Results | Mass / energy balance | partial | BalanceSection shows plant, component and unit balances. Scoped gating and basis are in T1564. |
| Results | Sizing | exists | Unit results and DocumentsSection equipment list for available values. |
| Results | Utilities | exists | Results Economics and Analysis Utilities for supported data. |
| Results | Economics | exists | Results Economics and Analysis Costs/Cash Flow. |
| Results | Profile | exists | Results ProfileCharts for emitted profiles. General chart entry is in T1567. |
| Results | History / Compare runs | implemented | Opens the same dated, read-only snapshots and stable-ID comparison as Simulation, including on the phone (T1573). |
| Results | Messages | exists | Summary/IssueList and Dock Messages. |
| Results | Calculation trace | exists | Results TraceView, StepWindow and value-level links (T1410). |
| Plots | New XY | missing | XYChart draws supplied arrays. User-selected mapping is in T1567. |
| Plots | Plot selection | missing | No table selection to chart path (T1567). |
| Plots | Recent | exists | Open the document's saved charts in the gallery (T1570). |
| Plots | Profiles | exists | Results ProfileCharts and the common gallery (T1570). |
| Plots | Phase | exists | Analysis `phase` and `envelope` publish data and conditions to the gallery (T1570). |
| Plots | Equipment curve | exists | The gallery accepts the existing Analysis pump curve. Compressor maps retain their Analysis view. |
| Plots | Sensitivity | exists | The gallery uses an eligible sweep and keeps failed points as gaps (T1570). |
| Plots | Edit series | exists | The shared XY editor selects and formats series (T1570). |
| Plots | Show data | exists | The XY editor shows a paged numeric table and lets the user inspect points with the keyboard (T1570). |
| Plots | Save image / data | exists | The chart window exports standalone SVG, 2× PNG, clipboard image, CSV and editable XLSX. File actions appear on desktop and phone (T1570). |
| Analysis | Sensitivity | exists | AnalysisPage `sensitivity` → StudyTools. |
| Analysis | Target | exists | `targets` → StudyTools. |
| Analysis | Optimisation | exists | `optimiser` and `pareto`. |
| Analysis | Model comparison | exists | `compare` → ModelComparison. |
| Analysis | Process comparison | exists | `processes` → ProcessComparison. |
| Analysis | Regression | exists | `regression` and `kinetic_fit`. |
| Analysis | Uncertainty | exists | `uncertainty`. |
| Analysis | Dynamic studies | exists | `dynamics` and `dynamic_plant`. |
| Analysis | Energy | exists | `exchanger_network`, `exergy`, `utilities` and Results Heat. |
| Analysis | Economic analysis | exists | `costs` and `cash_flow`. |
| Reports | Quick report | implemented | Opens the short summary start set. |
| Reports | Design report | implemented | Opens the full technical report start set. |
| Reports | Templates | implemented | Opens browser-local template management. |
| Reports | Unit datasheets | implemented | Opens the equipment sheets start set with selected equipment. |
| Reports | Stream report | implemented | Opens the stream report with the selected streams. |
| Reports | Drawing | implemented | Opens the flowsheet and P&ID sections in the report designer. |
| Reports | Instrument list | implemented | Opens the instrument section when the process has P&ID objects. |
| Reports | Preview | implemented | Shows the frozen report markup, shared by the other report commands. |
| Reports | Excel | implemented | Typed XLSX through the Results workbook (T1566). |
| Reports | CSV | implemented | Results CSV via the existing spreadsheet command (T1566). |
| Reports | PDF | implemented | Opens the preview and Save as PDF through the print dialog. |
| Reports | Word | implemented | Opens the preview and Word publication from the same source. |
| Reports | Print | implemented | Opens the preview and print dialog with a last freshness check. |
| View | Explorer | exists | CommandBar View shows/hides NavPane. |
| View | Right pane | exists | View toggle and FlowsheetPage inspector/palette. |
| View | Results drawer | exists | View toggle and Dock. |
| View | Focus mode | exists | CommandBar/FlowsheetPage focus toggle. |
| View | Labels | exists | CommandBar names toggle. |
| View | Stream values | exists | View overlays and FlowsheetPage stream annotations. |
| View | Layers | exists | FlowsheetPage drawing tools, with layer settings. |
| View | Grid | exists | View grid toggle. |
| View | Snap | exists | View snap toggle. |
| View | Minimap | exists | View minimap toggle. |
| View | Zoom | exists | Canvas viewport and zoom indicator. |
| View | Fit | exists | View/FlowsheetPage fit. |
| View | Reset layout | exists | FlowsheetPage QuickFind resets workspace layout and exits focus mode. Route to this action from View (T1561/T1572). |
| Tools | Find command | partial | Canvas QuickFind has local commands and objects. Add workspace-wide, bilingual search (T1572). |
| Tools | Data Library | exists | Analysis `data_library`. |
| Tools | Validation Center | exists | Analysis `validation` (T315). |
| Tools | Unit set | exists | TopBar/PhoneBar unit-set selector. |
| Tools | Language | exists | TopBar/PhoneBar language selector. |
| Tools | Shortcut preferences | missing | Existing shortcuts and tooltips, no preferences (T1572). |
| Tools | Quick-access preferences | missing | TopBar Save/Undo/Redo are fixed (T1572). |
| Help | Context help | partial | SidePanel selection hints and calculation steps. Link from contextual commands and Help (T1561/T1572). |
| Help | Examples | exists | FileMenu and ExampleLibrary. |
| Help | Lessons | exists | Analysis `lessons` and `problems`. |
| Help | Method sources | exists | Theory manual (T1021), Thermo and trace references. |
| Help | Shortcuts | partial | Individual tooltips/context menu labels. Add one keyboard reference (T1572). |
| Help | Report an issue | exists | FileMenu → ReportWindow, with user-controlled submission (T1020). |
| Help | Version | partial | EngineStatus exposes engine version. Include app and engine version in the common information destination (T1572). |

### Section 4 interaction and selection details

- Quick access, File, tab/groups, toggles, tips and context menus are **partial**. TopBar has fixed Save/Undo/Redo. FileMenu handles Escape. CommandBar has tabs, named groups, pressed states and scroll overflow. Add shared launcher/split-button behavior, focus return, checked target, reasons and keyboard access. Collapsing, pinning and shortcut preferences go through T1561/T1572. Browser/system key combinations stay native.
- Gallery/live preview is **partial** for equipment and existing tools. Chart and report previews belong to T1570/T1571. Process tabs, right pane and Dock exist. Table/chart/report destinations and run-scoped status are **partial** (T1564/T1567/T1569/T1571). Use existing document isolation and browser-local preferences.
- Without a selection, the contextual tab is already omitted. Restore the last ordinary tab after selection loss (T1561). Feed/product and equipment-family context is **partial**. Keep feed conditions/basis in T1552 and supported input editors for columns, pressure equipment, heat equipment, reactors, separators/mixers and control/recycle/design specifications in T1553 and existing SidePanel/SettingsWindow. The ribbon links those editors to current results, profiles and sheets where the engine has them (T1561/T1564/T1567/T1571).
- Stream context is **partial**. Existing stream results include phases/composition when supplied. Add source/target and selected table/copy/compare routes. Energy streams omit composition. P&ID objects already have their own editor and Instrument List. Multi-selection has canvas edit commands but lacks the shared selection tab, group solve and selected-output actions. Output context for table/chart/report is **missing** as a ribbon target. Owners are T1561/T1564/T1565/T1568/T1570/T1571/T1573.
- Unsupported data stays unavailable with a reason. Examples include a time series from a scalar, shaft power for a valve, independent solve of a drawing-only object, and charts for a profile the engine did not emit.

## Visual differences

- The approved wide sizes already match at 1080 CSS px and up: 36/30/58 px for header, tabs and toolbar (124 px) and a 336 px default inspector. The separate document row is 32 px. The inspector is user-resizable (304–480 px). Preserve the existing compact override and phone breakpoints, including landscape below 480 px high and 960 px wide. Evidence: [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md), [tokens.css](../design/tokens.css), [studio.css](../web/src/studio.css), [useCompact.ts](../web/src/lib/useCompact.ts).
- The spec's grey tab strip differs from the soft-black T170 strip in the design system and CommandBar. The white toolbar and named light surfaces, orange roles, Geist typography, spacing and radii already match the tokens. Existing chrome also has a dark-theme override. Keep token-based chrome and the approved settings-window behavior. The design system allows a soft shadow for floating elements. The spec mentions only floating menus.
- The proposed tab order and collapsing groups differ from File/Home/View/context and scroll overflow. Treat tab/group behavior as a feature delta, keeping the explorer, right inspector, dock, phone bar and the non-auto-opening context tab.

## T1554 equipment specification handoff

The windows offer all inputs of D1067 since D1007: subcooling, superheat and
temperature change of the heater, molar and mass flows of the splitter,
pressure ratio and shaft power of the pump. The pump can be switched off and
rates its suction on request. The rigorous column takes condenser subcooling,
a pressure drop of its condenser, the pressures behind both pumps and a heat
loss. Each window says "Not validated" as long as such an input is used.
A missing input is now reported with all names that the window offers.

## V01–V13 test inventory

State after T1574 (31 December 2026). V03 and V11 cover their remaining cases.
V09 passes all eight viewport sizes after #512. V10 and V12 have browser
replays. Real screen-reader use and V13 remain pending.

| ID | Coverage | Owner |
| --- | --- | --- |
| V01 | Partial. `flowsheet/workspace.test.tsx` tests input focus and pre-run messages; `flowsheet/menu.test.tsx` tests feed focus; `pid/pid.test.tsx` exercises P&ID. The two-feed FEED-2 case and disabled-output explanation are absent. | T1561/T1562, T1574 replay |
| V02 | Engine coverage edits the heater duty and verifies the single execution trace and identical-input full results. The state tests cover pump freshness and stale answers. The browser spec covers heater and shortcut-column previews. | T1563/T1575, T1574 browser replay |
| V03 | Covered in the engine. `test_v03_stale_side_feed_prompts_explicit_expansion` runs two branches (HEAT–MIX and H3) with a stale side feed through P2: the preview names the stale stream, nothing is solved before confirmation, the expanded scope matches a full run and the other branch keeps its result. The browser test previews group and directional scopes on one branch only. | T1568, checked in T1574 |
| V04 | Simplified HDA and HDA T-101 replay complete recycles and reject a cut. T-102 is absent from the HDA examples. The report fixture verifies scope labels and excludes inherited stream results and the plant balance. Browser report-gate coverage awaits the maintainer run. | T1563/T1564/T1575, T1568/T1571/T1574 |
| V05 | State tests cover replacement during a run, late replies, repeated Stop, scoped cancellation and restart. The rigorous-column browser test captures cancellation and restart readiness. | T1569 browser replay |
| V06 | Partial. `results/profile.test.tsx` exercises column axes, table/units and rate-based/heat cases. Missing-stage breaks and single-point behavior need checks. | T1567 |
| V07 | T1571 compares converted preview and print tables with DOCX XML in English and Turkish. T1566 covers typed XLSX and selection CSV. T1573 verifies conversion before saved-run differences. Historical XLSX requires a shared export source. | T1566/T1571/T1573 |
| V08 | None for exported workbook edge cases; `feeds/feeds.test.tsx` is import coverage. | T1566 |
| V09 | `web/e2e/release.spec.ts` measures flowsheet, results and analysis at eight sizes including CSS viewport equivalents for 125% and 200% browser zoom. #512 fixed the stale ribbon group measurements that caused 26 px of overflow at 1080 px on GitHub. The replay measured 0 px across all 24 combinations and attaches a picture at each size. | T1574 |
| V10 | Keyboard and bilingual command coverage is in `web/e2e/ribbon.spec.ts`. `web/e2e/touch.spec.ts` used Chromium touch input at 375 × 812 and 768 × 1024. Both passed adding units, opening Settings through the selected unit's controls, entering and committing values, dragging a connection, panning, pinching, running and reading 298.15 K in the stream table. The replay on 31 December used the browser engine and emulated text entry. Real screen-reader use requires a person. | T1572/T1574 |
| V11 | `web/e2e/release.spec.ts` opens a file without layout, names and options, keeps every value on saving, holds it apart from a second document and runs it. `analysis/revisions.test.tsx`, `state/RunProvider.test.tsx` and `web/e2e/simulation.spec.ts` cover reload, revisions and the comparison of runs. | T1574 |
| V12 | `web/e2e/release.spec.ts` logs elapsed time and main-page JavaScript heap before and after each stage of one HDA pass. It downloads the workbook, creates and exports an SVG chart, adds the chart to the report preview and downloads the Word report. openpyxl compared all 565 displayed numeric stream cells with the workbook's Stream Matrix in the local replay. D1078 sets no timing or memory threshold. | T1574 |
| V13 | **Pending.** Nobody outside the project has done the task sequence. It needs a real, independent user; no test stands for it. | Maintainer |

One local V12 pass in Edge with the browser engine, after the calculation of
the HDA plant (times and point-in-time page heap, one computer, no limit):

| Stage | Time | Heap before / after |
| --- | ---: | ---: |
| First run with engine start | 7.9 s | 16.0 / 26.5 MB |
| Results page | 0.4 s | 26.5 / 18.1 MB |
| Analysis page | 0.4 s | 18.1 / 28.2 MB |
| Saved file | 0.4 s | 33.1 / 44.8 MB |
| Excel workbook | 0.1 s | 44.8 / 33.5 MB |
| Chart and SVG | 0.6 s | 37.3 / 20.3 MB |
| Report preview and Word file | 3.3 s | 20.3 / 23.4 MB |

The first run varied from 7.9 to 14.7 s in three passes. The engine works in a
worker, whose memory is not part of these readings.

## T1572 workspace command audit

| Area | Existing in the command map or workspace | Verified gap |
|---|---|---|
| File | New, file picker, examples, Save, DWSIM/feed import and drawing export have working destinations. | Register existing destinations, add dated browser recents, Save As, Make Copy, Print, document information and three-way dirty close. |
| Home and drawing | Copy, paste, duplicate, delete, undo, redo, select all, add/insert equipment, notes, auto arrange, layers and fit already work. | Cut, selection alignment and distribution, explicit guarded stream reconnection and shared contextual bindings. Rotate/flip require a saved symbol transform and transformed ports/routes. |
| View and discovery | Canvas-only find, fixed Save/Undo/Redo, fit and layout reset exist. | Workspace-wide bilingual search, command location and shortcuts, browser-local pins/order/reset and editable shortcuts. |
| Simulation | Full and scoped solves, cancel/restart, diagnostics and run history exist. | Main-solver guess reset and step/resume require engine support. Diagnostics settings do not configure the main solver. |
| Help | Lessons, tour, report issue, example library and a property data route exist. | Command access to examples, method sources, shortcuts and version. |
| Context | Equipment, streams and blank drawing already have target-aware menus. | Share the new guarded edits and add stream endpoint navigation. Selection-specific compare/export needs a defined result scope and is outside this delivery. |
