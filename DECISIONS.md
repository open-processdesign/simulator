# DECISIONS

Format: ID · date · decision · why · status. Superseded decisions stay, marked `superseded by Dxxx`.

**D001 · 2026-11-13 · License: GPL-3.0 for code; CC BY 4.0 (planned) for data contributions.**
Compatible with DWSIM (GPL). Core stays open and free forever. — accepted

**D002 · 2026-11-13 · DWSIM is reached only through an engine adapter, as a separate service.**
Limits dependency on DWSIM (single main maintainer; main GitHub repo archived Aug 2026) and keeps a clean GPL boundary. Pin the DWSIM version; keep a copy of the source used. — accepted

**D003 · 2026-11-13 · Own engine-independent data format ("OPD flowsheet", JSON, `schema/flowsheet.schema.json`).**
Data, templates and libraries survive engine changes. Never store DWSIM files as the source of truth. — accepted

**D004 · 2026-11-13 · Strangler-fig replacement of the engine.**
Order: thermodynamics → simple units → reactors → columns. A new module runs in shadow mode next to DWSIM; switched on by a human only when |x_new − x_ref|/|x_ref| < ε on tests and real use. DWSIM stays as fallback. — accepted

**D005 · 2026-11-13 · Second adapter "reference" built on MIT-licensed `thermo`/`chemicals`.**
Gives tests and local development without DWSIM, de-risks the December demo if headless DWSIM is late, and is the seed of own modules. — accepted

**D006 · 2026-11-13 · Stack.**
Front-end: React + TypeScript + Vite, Tailwind CSS, shadcn/ui, React Flow (`@xyflow/react`), i18next.
Back-end: Python 3.12, FastAPI, Pydantic v2. Tests: Vitest, pytest. CI: GitHub Actions.
Why: widest contributor pool, all permissive/compatible licenses, scientific Python ecosystem next to the engine layer. — accepted

**D007 · 2026-11-13 · Internal units are SI** (K, Pa, mol/s, J/mol, mole fractions). Unit sets are a UI concern only. — accepted

**D008 · 2026-11-13 · Design system** (see `docs/DESIGN_SYSTEM.md`): warm light background, soft black text (#1F1D1A), single orange accent (#D9733B); fonts Geist (UI), Geist Mono (numbers), Source Serif 4 (headings), all SIL OFL. Colour only where it carries meaning. — accepted

**D009 · 2026-11-13 · Languages: English default, Turkish second.** All strings via `web/locales/*.json`; docs and code in English. — accepted

**D010 · 2026-11-13 · Agent workflow.** One developer agent, 3 nights/week (schedule superseded by D034), one task per night, lock rule with `[WIP]` draft PRs, protected `main`. Communication only through the repo. — accepted

**D011 · 2026-11-20 · No server for the December demo; the engine runs in the browser.**
The team is the maintainer + Claude; no server is available. The demo uses the `reference` adapter (MIT `thermo`) running in the browser via Pyodide, and is hosted for free on GitHub Pages. Own modules (recycle solver, shortcut column, …) are written from textbooks. Supersedes the M1 plan of DWSIM as the demo engine. — accepted (pending T03 spike)

**D012 · 2026-11-20 · DWSIM moves after the demo.**
DWSIM needs a server. Options, in order: free container hosting tier; a cheap small VPS; a sponsor/university server once the demo exists. The adapter interface (D002) keeps this a drop-in change. If T03 shows Pyodide is not viable, the same free container host runs the FastAPI + reference engine. — accepted

**D013 · 2026-11-21 · Reference adapter conventions (T04).**
Ports: feed `out`; product `in`; mixer `in*` → `out`; splitter `in` → any outlets; heater/valve `in` → `out`; flash `in` → `vapor`, `liquid`. Specs: heater one of temperature / duty / vapor_fraction (+ optional pressure or pressure_drop); valve pressure or pressure_drop (isenthalpic); flash pressure or pressure_drop + one of temperature / duty / vapor_fraction; splitter `split_<port>` fractions for all outlets but one; mixer adiabatic at the lowest inlet pressure unless `pressure` is given. Duty is heat added to the stream (W). Empty streams (flow 0, e.g. the vapour outlet of a subcooled flash) carry T and P only, no composition. Binary k_ij: user/literature values in the document first, then the ChemSep PR table shipped with `thermo`, otherwise 0 with a `missing_binary_parameter` warning. The full table is in the module docstring of `engine/opd_engine/adapters/reference.py`. — accepted

**D014 · 2026-11-21 · Pyodide spike result: the engine runs in the browser (confirms D011).**
`opd_engine` + `thermo` 0.6.1 run unchanged on Pyodide 314.0.8 (CPython 3.14) in a Web Worker; results equal native CPython (flash-drum y_benzene 0.62111 both).
Measured with local files (no network), headless Chrome: Python runtime 2.2 s, numpy/scipy/pandas/pydantic 2.6 s, thermo/chemicals/fluids install 1.7 s, engine import 2.8 s, warm-up solve 3.3 s → ready in ≈ 13 s; then a solve takes ≈ 15–30 ms. Node gives the same picture.
Download on first visit ≈ 67 MB (Pyodide core 13.5, compiled packages 23.9, PyPI wheels 29.3 of which `chemicals` alone is 22 MB); later visits come from the browser cache.
Decisions: (1) keep the in-browser engine for the demo, no server; (2) start loading the engine in the background as soon as the app opens and show progress; (3) a warm-up solve during boot hides `thermo`'s lazy data loading. Follow-ups (not blocking the demo): trim `chemicals` data to the components we offer, self-host wheels on GitHub Pages, Cache Storage for offline use. — accepted

**D015 · 2026-11-21 · Component search uses a static index built from `chemicals`; k_ij sources come from the engine.**
`engine/scripts/build_component_index.py` writes `web/src/data/components.json` (1347 components, 52 kB gzipped): every `chemicals` component with curated critical data (IUPAC, Matthews, CRC, PSRK), acentric factor, normal boiling point and the correlations the reference engine needs. Search is instant and works before the engine has loaded; a test checks index entries load in the engine. The binary-parameter table asks the engine (`runtime.binary_parameters`), so it shows exactly the k_ij the run will use: document value → ChemSep table → 0 ("missing"). The OPD document lives in one reducer (`web/src/state/flowsheet.ts`); the engine starts loading when the app opens (`EngineProvider`). — accepted

**D016 · 2026-11-21 · Flowsheet canvas conventions (T06).**
React Flow (`@xyflow/react` 13, MIT) renders the OPD document; the document stays the only state (reducer actions `add_unit`, `connect`, `set_spec`, …), React Flow only keeps view state (drag, selection, sizes). Unit ids `FEED-1`, `F-1`, `H-1`, … and stream ids `S1`, `S2`, …. Fixed ports per unit type from `web/src/flowsheet/catalog.ts` (mixer 3 inlets, splitter 3 outlets for now); a port takes one stream; outlet → inlet only. Feed conditions are edited on the feed's outgoing stream (as in the OPD example). Spec groups are exclusive choices (e.g. temperature / duty / vapour fraction). Inputs are SI only until unit sets (M2). Status dots come from the engine's `validate` (no calculation), refreshed 250 ms after each edit: grey = not checked, green = inputs complete, amber = missing input, red = error; each dot has a text label. Units the demo engine cannot solve yet are visible in the palette but disabled ("coming later"). — accepted

**D017 · 2026-11-21 · Run and results (T07).**
The Run button (top bar, Run step, Results step) sends the whole OPD document to the engine worker; the last result is kept in `RunProvider` with a fingerprint of the process data (document without `layout`/`results`). Any later edit marks the results stale (banner, canvas phase colours and stream table hidden) instead of silently showing old numbers. After a run: stream table (one column per stream: T, P, flow, vapour fraction, mole fractions), unit result cards, engine messages; each message, stream header and unit links to the canvas through a shared selection. Status dots: hollow green = inputs complete, filled green = solved. Streams coloured by phase after a run (vapour / liquid / two-phase tokens). Canvas selection is driven by click events, not React Flow's selection callback (avoids a feedback loop). — accepted

**D018 · 2026-11-21 · Recycle loops: automatic tear streams + bounded Wegstein (T08).**
The reference engine groups units into strongly connected components (Tarjan) and solves them in topological order. In each loop the tear streams are the back edges of a depth-first search from the loop's entry units (breaks every cycle; Westerberg et al., *Process Flowsheeting*, 1979). Tear variables: component flows, enthalpy flow, pressure. Convergence: bounded Wegstein, q ∈ [−5, 0], first two steps plain substitution (Wegstein 1958; Seider et al. 2009 §5.4); `recycle_method="direct"` available. Tolerance 1e-8 relative on flows, pressure and temperature; at most 200 iterations. Start value: the tear stream's own state if fully given, else an empty stream. Results report an info message (tear streams, iterations, method); non-convergence is an error on the first tear stream. A mixer's default pressure now ignores empty inlets (an empty stream has no physical pressure). User choice of tear streams and method in the UI: later. — accepted

**D019 · 2026-11-21 · Demo units and their models (T09).**
All twelve OPD unit types are now solved by the reference engine. Pump: W = F·V_L·ΔP/η with V_L from liquid-volume correlations (EOS liquid volumes are poor for water). Compressor: isentropic outlet from S(P₂) = S₁, W = F·(H_s − H₁)/η_s. Heat exchanger: two-stream counter-current energy balance, end approaches, LMTD and UA; a temperature cross is an error. Conversion reactor: reactions at fixed conversion of a key reactant applied in order, mass balance of each reaction checked, energy balance on a formation-enthalpy basis (H + Σ z ΔHf°, ideal gas at 298.15 K). Shortcut column: Fenske–Underwood–Gilliland (Molokanov) with Kirkbride feed stage, total condenser, constant relative volatilities from a flash of the feed at column pressure and vapour fraction 0.5 (simplification; noted in the UI). Defaults: pump/compressor efficiency 0.75. Two new examples: `benzene-toluene-column` and `hda-recycle-loop` (simplified HDA with gas recycle, purge and recycle compressor). — accepted

**D020 · 2026-11-21 · Files, examples and deployment (T10).**
Documents are saved and opened as OPD JSON files (`<process-name>.opd.json`, results not saved) from a File menu in the top bar; the last edited document is also kept as a draft in the browser (localStorage, best effort) and restored on the next visit. The example gallery is the repository's `examples/` folder, bundled at build time, so every example is also an engine test. The process name is editable in the top bar. The disclaimer stays visible in the footer. Deployment: `.github/workflows/pages.yml` builds and tests the web app and publishes it to GitHub Pages on every push to `main` (needs Pages source = GitHub Actions, see QUESTIONS Q6). — accepted

**D021 · 2026-11-21 · NRTL (T12).**
NRTL is the fourth property method (M1 scope): ideal gas + NRTL liquid (`thermo` GibbsExcessLiquid, K_i = γ_i Psat_i / P), τ_ij = b_ij / T. Parameters per pair: document values (`nrtl_b` directional i→j in K, `nrtl_alpha` symmetric) → ChemSep NRTL table shipped with `thermo` → ideal pair (b = 0, α = 0.3) with a `missing_binary_parameter` warning. Validated against experimental methanol–water VLE at 1 atm (T within 0.7 K, y within 0.02) and the ethanol–water azeotrope. The engine falls back to a bisection P–VF flash when `thermo` 0.6.1's two-phase P–VF solver fails (seen with activity models). The UI binary table shows b_ij, b_ji, α per pair with one source badge. Example: `methanol-water-column-nrtl`. — accepted

**D022 · 2026-11-21 · Unit sets in the UI (T13).**
Three sets: SI (K, Pa, mol/s, W), Metric (°C, bar, kmol/h, kW), English (°F, psia/psi, lbmol/h, Btu/h). Conversion lives only in `web/src/units/` (D007): every input (`QuantityField` takes the OPD name and an SI value) and every displayed result converts at the edge; documents, files and the engine stay SI. Differences (pressure drop, approach temperatures, LMTD) use difference conversions (no offset). NRTL b_ij stays in K (a model parameter, not a temperature). The choice is remembered per browser; SI is the default. — accepted

**D023 · 2026-11-21 · Rigorous column and a backward-compatible format addition (T15).**
New unit type `distillation_column` (added to the OPD 0.1 unit-type list; older files stay valid, so the format version is unchanged). Model: equilibrium stages, total condenser (stage 1) and partial reboiler (stage N), one feed, uniform pressure; specs number of stages, feed stage, reflux ratio, distillate rate. Solver: Wang–Henke bubble-point method with Holland's θ-method correction (Seader, Henley & Roper ch. 10); K-values from the selected property package's phase fugacities, so PR, SRK, Ideal and NRTL all work. Element-wise Wegstein on (T, V) was tried and rejected (diverged on NRTL). Typical: 15 iterations, ~0.6 s in Pyodide for 21 stages. Results report duties, top/bottom temperatures, reflux and boil-up flows and iterations; stage profiles are not yet stored in the document (results schema has no place for them — to decide with the profile chart). The shortcut column stays for quick design. — accepted

**D024 · 2026-11-21 · Profiles in the results (T16).**
`results.profiles` (optional, backward-compatible in OPD 0.1): per unit one axis (name, unit, values) and named series of equal length, all SI. Used now for column stage profiles (temperature, liquid/vapour flows, x_i, y_i) and later for PFR length profiles. The Results step draws profiles as small multiples (one y-axis per chart, never dual-axis), series colours in fixed component order from a validated categorical palette (`--opd-series-1…8`, light and dark), legend plus direct labels for ≤ 4 series, crosshair tooltip, and a table view as the accessible alternative. — accepted

**D025 · 2026-11-21 · Kinetic reactors (T17).**
New unit types `cstr` and `pfr` (backward-compatible additions to OPD 0.1). Rate laws are power law with Arrhenius temperature dependence, r_k = k0·exp(−Ea/RT)·Π C_i^n_i in mol/(m³·s), concentrations from the molar volume of the chosen reacting phase (`options.phase`, gas or liquid) given by the property package. CSTR: solved for the reaction extents with `scipy.optimize.root` from zero extent (for adiabatic CSTRs with multiple steady states this finds the low-conversion branch — noted). PFR: `solve_ivp` (LSODA) along the volume, with a 21-point length profile stored in `results.profiles`. Energy: temperature given (isothermal) or duty given (0 = adiabatic; spread evenly along a PFR), on the formation-enthalpy basis of the conversion reactor, so adiabatic results agree. Results: extents, duty, temperature, inlet space time. Example: `ethane-cracking-pfr` (kinetics after Fogler). — accepted

**D026 · 2026-11-21 · Equilibrium reactor (T18).**
New unit type `equilibrium_reactor` (backward-compatible OPD 0.1 addition): user-given reactions, gas-phase equilibrium Σν ln(yφP/P°) = ln K(T), with K(T) from `thermo` ideal-gas ΔHf°, ΔSf° and Cp integrals (no user K input yet). One reaction: bisection on the extent between the non-negativity bounds (always bracketed); several: Gauss–Seidel start + `least_squares`. Adiabatic: bracket outward from the inlet temperature, then Brent. Liquid-phase equilibrium and Gibbs minimisation without stoichiometry are left for later. Example: `water-gas-shift-equilibrium`. — accepted

**D027 · 2026-11-21 · UNIQUAC property package (T21).**
`UNIQUAC` added to the reference engine (modified Raoult: ideal gas, Psat, UNIQUAC liquid; Abrams & Prausnitz 1975). r and q come from UNIFAC group contributions in `thermo` (a component without UNIFAC groups gets a clear error). Binary parameters: directional `uniquac_b` (K) with τ_ij = exp(b_ij / T) in `thermo`'s sign convention, checked against methanol–water VLE (the opposite sign gives wrong results); order of precedence user value → ChemSep UNIQUAC table → 0 (ideal pair, `missing_binary_parameter` warning), same as NRTL (D020). The Thermodynamics page shows b_ij and b_ji per pair. — accepted

**D028 · 2026-11-21 · Zoned heat exchanger; pure-component streams in mixtures (T22).**
The heat exchanger is now analysed in zones: `options.zones` equal-duty zones (default 10, 1–100) plus a boundary at each side's bubble and dew point (at the side's mean pressure) when it falls inside; both sides are flashed at the boundaries with pressure linear in duty. Results: `ua` = Σ ΔQ_k/LMTD_k (was Q/LMTD of the end temperatures; unchanged within ~2 % without phase change), new `minimum_approach`, `mean_temperature_difference` = Q/UA and `zones`; `lmtd` stays the end-temperature value. A cross inside the exchanger is an error (`internal_temperature_cross`). Rating (UA or U·A): tabulated T–Q curves for the bracket, then exact secant steps so the reported UA equals the specification. T–Q curves go to `results.profiles` (axis `duty`).
Found on the way: `thermo` 0.6.1's mixture flasher fails for two-phase P–H flashes (and gives a wrong phase for P–VF with PR) when only one component is present. Such streams are now flashed with that component's own pure flasher and the phase compositions mapped back. — accepted

**D029 · 2026-11-21 · Liquid-phase equilibrium and user K correlations (T23).**
`equilibrium_reactor` takes `options.phase` = gas (default) or liquid. Liquid: Σν ln a_i = ln K_a with a_i = f_i/f_i° against the pure liquid at T, P, fugacities from the package's liquid model (x γ Psat for Ideal/NRTL/UNIQUAC, x φ P for PR/SRK). From formation data K_a = K_ig·Π(P°/f_i°)^ν (no Poynting correction). Each reaction may instead give `ln_k` = {a, b, c}: ln K = a + b/T + c ln T on the phase's standard state. A warning `equilibrium_phase_mismatch` flags an outlet in the other phase. Solver issue channel `__warnings__` added (last solve of a unit wins). Also: thermo's UNIQUAC divides by x_i, so absent components get a 1e-12 trace in UNIQUAC flashes. Formation data reproduce the MTBE literature K within |Δln K| ≈ 0.4; for design, the correlation from the literature should be used (example `mtbe-liquid-equilibrium`). — accepted

**D030 · 2026-11-21 · Shell-and-tube geometry by Kern's method (T24).**
`heat_exchanger` takes an optional `options.geometry` (SI numbers: tube OD/ID, length, count, passes 1 or even, pitch, layout triangular/square, shell ID, baffle spacing, tube side hot/cold, wall conductivity default 45 W/(m·K), fouling per side). Film coefficients at each side's mean temperature and pressure: tube side Dittus–Boelter (Re ≥ 10⁴), Gnielinski (2300–10⁴), Sieder–Tate laminar; shell side Kern (h = 0.36 k/De Re^0.55 Pr^1/3, Kern's De); friction f_s = 1.728 Re^-0.188, f_t = 0.014 + 1.056 Re^-0.42, return losses 0.9/1.6 velocity heads per pass; wall-viscosity corrections = 1. Liquid properties from `thermo`'s pure-component correlations (not the EOS, whose liquid density and Cp are poor for water), gas ρ and Cp from the package's gas phase. Without a thermal spec the exchanger is rated: zoned UA / F(end temperatures) = U·A (F for 1 shell / 2N passes, Bowman 1940), with U re-evaluated until it settles; with a spec, `overdesign` = U·A·F/UA_required − 1. Computed pressure drops replace unspecified ones (re-solved until they settle). Kern's method is single-phase: a phase change on a side gives a warning, not an error. Bell–Delaware is left for later. — accepted

**D031 · 2026-11-21 · Literature validation cases (T25, T26).**
Two published, freely available CHEMCAD-based stream tables by R. Turton (WVU design projects) are rebuilt as open-loop examples that start from a published stream and compare duties, temperatures, vapour fractions and flows: cumene Unit 800 (SRK; all checked quantities within 3 %) and DME Unit 200 (NRTL; reactor with PR within 2.6 K). Where the published case uses binary pairs the shipped database lacks (DME–methanol, DME–water), the deviation is recorded as a known gap rather than hidden by loose tolerances. Methanol synthesis was replaced by DME because no freely accessible stream table with complete data was found. — accepted

**D032 · 2026-11-21 · HDA plant template and solver robustness (T27).**
`hda-benzene-plant-template`: Turton's HDA topology and conditions with both recycles; the column is a FUG shortcut with key recoveries because a rigorous column specified by distillate rate has no steady state in a loop where all aromatics must leave overhead. Tear streams carry start estimates (stream states on non-feed streams are used as tear guesses). Robustness fixes found while building it: bubble/dew-point fallback by bisection on P–T flashes (thermo fails with dissolved H2/CH4), P–H fallback by bisection on T, round-off negative mole fractions clipped (FUG with α → ∞ for gases), Wegstein steps that would make a flow negative are replaced by a plain substitution step, flash failures of accelerated tear states become a `calculation_failed` issue instead of a crash, and a rigorous column inside a recycle loop limits D to 95 % of the feed while the loop converges (warning `column_distillate_limited` if still limited at the end). — accepted

**D033 · 2026-11-27 · HDA validation against the maintainer's CHEMCAD case (T29, Q8).**
New example `hda-chemcad-validation` keeps CHEMCAD's stream and equipment numbers so results can be compared line by line; the Turton-based `hda-benzene-plant-template` stays as a literature example. Only the stream table was available, so unit specifications are read from it (T, P, 75 % toluene conversion, 2 % benzene → biphenyl, 15 % purge, key recoveries) and pump/compressor efficiencies of 0.75 were confirmed against CHEMCAD's enthalpies; SRK was chosen because it reproduces the table better than PR (VALIDATION.md). Engine changes found on the way, all backward compatible: (1) `shortcut_column` takes optional `condenser_temperature` (distillate leaves at that T, possibly two-phase; reflux at the drum state) and `pressure_drop` (pressure = top, bottoms at P + ΔP, volatilities and q at the mean pressure); without a condenser temperature, a distillate with no bubble point gives the new issue `column_distillate_not_condensable` instead of a crash. (2) Components absent from a column feed no longer give NaN in Fenske/Underwood. (3) A single phase that `thermo` labels liquid while T is above its pseudo-critical temperature (Kay's rule) is reported as vapour (e.g. H2/CH4 after a compressor), as CHEMCAD does. Known gap: the bisection bubble-point fallback can return a spurious bubble point for liquids with several per cent dissolved H2/CH4 at low pressure; use a condenser temperature for such columns. — accepted

**D034 · 2026-11-30 · Manual sessions only (supersedes the schedule in D010).** The nightly scheduled developer task has been switched off since 21 Nov 2026; all work since then was done in sessions started by the maintainer. Agents work only when the maintainer starts a session. The rest of D010 (one task per session, `[WIP]` lock rule, protected `main`, communication through the repo) still applies. — accepted

**D035 · 2026-11-27 · HDA example with one reactor (T31).**
The maintainer's design drawing has a single HDA reactor; CHEMCAD needs two stoichiometric reactors in series (units 6 and 7) because each REAC unit takes one reaction. The OPD conversion reactor applies its reactions in order (D019), so one reactor with toluene HDA (75 % of toluene) followed by benzene → biphenyl (2 % of the benzene then present) gives exactly CHEMCAD's stream 9; stream 8 is dropped and CHEMCAD's two duties are compared as a sum. — accepted

**D036 · 2026-11-30 · DWSIM as a separate reference service, not a code base we port.** The old DWSIM repository (DanWBR/dwsim, v9) was archived on 11 Aug 2026, but development continues as DWSIM 10 (source: github.com/DanWBR/dwsim10; 10.3.0 released 24 Nov 2026). DWSIM 10 ships a headless "DWSIM MCP Server" (GPL-3) that exposes the engine over MCP (HTTP or stdio), with a multi-arch Docker image (amd64, arm64); stated requirements: 64-bit dual-core (quad-core recommended), 4 GB RAM (8 GB recommended). Decision: (1) run the DWSIM MCP Server unmodified as a separate GPL service in Docker, pinned to a tested version (upgrades are deliberate, after the validation suite passes); keep a fork/copy in the organization as insurance; attribution, and no "DWSIM" name or logo in our product; (2) the adapter talks to that service only through the adapter interface; the OPD format and UI stay engine-independent; (3) every unit and property method in our own engine is written from textbooks, papers or permissively licensed libraries (`thermo`, `chemicals`, and candidates such as BioSTEAM/Thermosteam, Cantera, CoolProp, `ht`, `fluids`), never translated from DWSIM source (AGENTS.md §5); (4) DWSIM is an answer key: the same flowsheet is solved by both engines in shadow mode and our module goes live per unit only when |x_new − x_ref| / |x_ref| < ε for the quantities in docs/VALIDATION.md; the maintainer decides each switch. Reasons: a black-box service gives a second, independent result and DWSIM's breadth without our maintaining a large .NET code base, and keeps our own modules free of GPL-derived code for the open-core plan. Risks: DWSIM still depends largely on one developer, and DWSIM itself now targets AI/MCP use (see the project summary's risk table); our difference stays the web UI, the validated library and the community. Host: Oracle Cloud Always Free Ampere A1 (2 OCPU / 12 GB, arm64) is the first candidate, GitHub Student Pack credits the fallback. — accepted

**D037 · 2026-12-02 · Alternate Claude and ChatGPT sessions with GitHub handoffs.** The maintainer assigns work and approves changes. ChatGPT takes `[handoff-ok]` tasks and explicit maintainer assignments; Claude leads architecture and engine-core work, including T90 and T91. Each agent reviews the other's PRs, works on its own branch, and respects the six-hour `[WIP]` lock. `TASKS.md` records ownership and `PROGRESS.md` records the next action and blockers so either agent can resume from GitHub. — accepted (merged with the maintainer's approval)

**D038 · 2026-12-04 · Three Superpowers skills for Claude Code.** The maintainer asked whether obra/superpowers (MIT skills library for coding agents) helps this repo. Only three of its skills fit our rules and are copied into `.claude/skills/`: systematic debugging, test-driven development and verification before completion; they reinforce AGENTS.md §5 (tests with every change, numbers from the engine). The full plugin is not installed: its session-start hook makes every session run brainstorming → written plan → subagent-driven development, which conflicts with one small task per session, no parallel agents (AGENTS.md §7), the repo files as the plan, and the limited token budget. Skills load only when they trigger, so the cost is small. ChatGPT is not affected. — accepted (merged with the maintainer's approval)

**D039 · 2026-12-04 · T90 result: DWSIM MCP Server runs on a GitHub runner.** The upstream image `ghcr.io/danwbr/dwsim-mcp:10.3.0` (pinned by digest, unmodified) runs on `ubuntu-latest` in the `dwsim-smoke` workflow: start-up to a healthy server about 3 min (mostly the image pull, 148 MB image), 58 tools, about 200 MB RAM after a solve, flash-drum solve 1.5 s. Flash drum (benzene–toluene, PR, 368.15 K, 1 atm) DWSIM vs. `reference`: vapour fraction 0.4500 vs. 0.4376 (2.8 %), phase mole fractions within 0.7 %; the difference is expected from the two PR implementations (k_ij, Psat/α functions) and is the kind of gap shadow comparison should report, not hide. Findings: property packages are named as in DWSIM ("Peng-Robinson (PR)", "Soave-Redlich-Kwong (SRK)"); stream compositions are given as mass fractions. Consequence: shadow comparison against DWSIM can run in CI on GitHub runners for free, without our own server; a permanent host (Oracle A1, `deploy/dwsim-mcp/`) is only needed when users run DWSIM from the web app (T91). — accepted (merged with the maintainer's approval)

**D040 · 2026-12-04 · DWSIM adapter, part 1 (T91).** `DwsimAdapter` translates an OPD document into calls to the DWSIM MCP server (D036) and maps stream results back; it implements the same adapter interface as `reference`, so OPD, API and UI stay engine-independent. Scope: acyclic flowsheets with feed, product, mixer, splitter (≤ 3 outlets; DWSIM's split ratios are positional, so the open outlet is connected last), heater (outlet T or vapour fraction, ΔP), valve, flash (T and P; DWSIM's vessel needs an energy stream for that) and pump; PR and SRK. Everything else is rejected before a solve with `unsupported_unit` / `unsupported_spec` / `unsupported_recycle`. Feed compositions go as mass fractions (molar masses from the formula); unit duties and pump power are energy balances over DWSIM's own stream enthalpies, so all numbers come from DWSIM. Shadow comparison on a GitHub runner (`engine/scripts/dwsim_shadow.py` in `dwsim-smoke`), PR, three cases: mixer → pump → splitter agrees to 1.5e-5 in T and 0.15 % in pump power; heater duty 0.3 %; flashes differ by 2–3 % in vapour flow at 95 °C and by 11 % in a flash close to the bubble point (vapour fraction 0.111 vs. 0.100), where small differences between the two PR implementations (k_ij, α function) are amplified. These are reported, not tuned away; acceptance limits per quantity go into docs/VALIDATION.md before any unit switches engines. — accepted (merged with the maintainer's approval)

**D041 · 2026-12-04 · Zenodo DOI for releases.** The maintainer asked for a citable DOI (academic plan: JOSS paper, education journals). Releases are archived through the GitHub–Zenodo integration; `.zenodo.json` sets the Zenodo record (creator and contact: Berkay Hepgülsün, GPL-3.0-only, keywords chemical engineering, process simulation, education) and `CITATION.cff` drives GitHub's "Cite this repository". Zenodo mints one concept DOI for all versions plus one DOI per release; the README badge uses the concept DOI so it always points to the latest version. — accepted

**D042 · 2026-12-04 · DWSIM adapter, part 2 so far (T92A–H) and UNIQUAC kept off.** ChatGPT extended the DWSIM adapter in eight stacked PRs (#56–#63): shadow runs now fail when either engine fails; compressor (outlet pressure or pressure rise, adiabatic efficiency; power from DWSIM's stream enthalpies, as for the pump); material recycle through native DWSIM `Recycle` units placed on the tear streams that `recycle.solve_plan` picks, so the OPD stream keeps the converged downstream values; heat exchanger with one thermal spec out of duty, hot or cold outlet temperature, UA (sent as U = UA, A = 1 m²) or U with area, plus pressure drops on both sides (geometry and zones are rejected); IDEAL (Raoult's Law) and NRTL. Claude's review kept UNIQUAC unmapped: on a methanol–water flash DWSIM gave 2.98 mol/s vapour against 8.64 mol/s in `reference`, whose UNIQUAC matches experimental VLE, so a UNIQUAC document is reported as `unsupported_thermo` and solved by `reference` until T92I explains the gap. Shadow differences stay reported, not tuned (D040). — accepted (merged with the maintainer's approval)

**D043 · 2026-12-04 · Equipment symbols (T103).** The canvas and palette draw our own SVG line-art symbols in ISO 10628 / P&ID shapes (`web/src/flowsheet/icons.tsx`) instead of generic icons. Each symbol lives in a 64 × 64 box; every port has a nozzle point on the outline and a pipe stub to the box edge, where the React Flow handle sits, so ports are at physical positions (flash vapour on top and liquid at the bottom, exchanger shell side top → bottom and tube side left → right, pump discharge at the top). Strokes use `currentColor`: soft black on the canvas, accent when selected, category colour in the palette; fills use `--opd-surface`, so the dark theme works without a second set. When a unit has a bottom port, its tag and label move beside the symbol so the pipe does not cross the text. Variants (condenser and reboiler types and so on) wait for the unit options that need them (T103b). — accepted (maintainer, 6 Dec 2026)

**D044 · 2026-12-04 · Canvas-first layout (T104).** The app opens on the flowsheet canvas (empty hash → `#/flowsheet`). The top bar holds the views Flowsheet · Components · Thermodynamics · Results (Components shows the count, Thermodynamics the property method) and the Run button; File was already there. The separate Run page is gone: its pre-run check (missing inputs, each linked to its unit or stream) sits collapsed in the strip under the canvas, where the stream table appears after a run; old `#/run` links open the canvas. An empty process shows a link to Components on the canvas. Unit specifications stay in the right-side panel (DESIGN_SYSTEM.md, no pop-ups); a pop-up at the unit is left as Q10. — accepted (maintainer, 6 Dec 2026)

**D045 · 2026-12-06 · DWSIM UNIQUAC directional records (T92I).** The pinned 10.3.0 source carries conflicting methanol–water and water–methanol entries in its bundled `uniquac.dat`. The exact ordered record wins per direction, so the activity-coefficient calculation combines incompatible interaction factors. The mixed records predict 3.05 mol/s vapour in a binary calculation using reference saturation pressures, compared with the 2.98 mol/s previously measured on DWSIM and 8.64 mol/s with a consistent Kojima–Kato pair. The pinned MCP thermodynamics tools can select the package but expose no interaction-parameter setter. Keep UNIQUAC on the reference engine until a pinned upstream image with consistent data passes an equivalent shadow case against the experimental reference. See [VALIDATION.md](docs/VALIDATION.md#methanolwater-flash-by-property-package). — accepted (merged with the maintainer's approval)

**D046 · 2026-12-06 · DWSIM flash and reactor mappings (T92J–P).** Recorded at Claude's review of ChatGPT's PRs #68–#74. (1) A flash with duty, vapour fraction or temperature with a pressure drop is built as native conditioning units in front of a plain vessel: a valve sets a specified pressure, then a heater or cooler applies the thermal spec, and the vessel splits the phases at the conditioned pressure and enthalpy; temperature with pressure keeps the direct vessel override. Duty is reported across the whole OPD flash. A specified pressure above the feed pressure would also go through that valve, which is not meant to raise pressure; this case is not shadow-tested yet. (2) A conversion reactor with a given duty reacts adiabatically and then applies the duty once to the combined products, because DWSIM would apply it at every reaction rank; with fixed conversions the final state is the same. (3) Gas-phase equilibrium supports one reaction (formation data or the OPD `ln_k` correlation); the correlation's constant is shifted by Δν·ln(1 bar / 1 atm) because DWSIM's gas fugacity quotient uses 1 atm. (4) Extents are rebuilt from DWSIM's solved component flows and the run fails if the component balance does not close. Shadow results on the pinned image: flash duty and vapour fraction within 0.3 %, conversion-reactor duties within 0.05 %, water-gas shift extent within 0.4 % and duty within 0.5 %. — accepted (merged with the maintainer's approval)

**D047 · 2026-12-06 · Unit input hints (T100).** Each unit's side panel starts with a short "How to specify it" box: the spec combinations that define the unit (from the catalogue's spec groups), and a fold-out with typical values, common mistakes and the textbooks they come from. Text is in the locale files (`hints.units.<type>`, EN/TR); `web/src/flowsheet/hints.ts` maps each unit to its sources. Typical values are design heuristics (e.g. Turton ch. 11: 10 °C minimum approach, R = 1.2–1.5 R_min), written as guidance; they never fill in a field and the engine still decides what is complete. Shown always rather than on demand because the audience is students setting up a unit for the first time; the fold-out keeps the panel short. — accepted (merged with the maintainer's approval)

**D048 · 2026-12-06 · Property-method suggestion (T101).** A rule-based suggestion on the Thermodynamics view, simplified from Carlson's decision tree (Chem. Eng. Prog. 92(10), 1996) to the methods the app has. Components are classed by formula (from the document or the component index by CAS): water, light gas (H₂, N₂, O₂, CO, CO₂, Ar, He, Ne, H₂S, CH₄, C₂H₆, C₂H₄), hydrocarbon (C and H only), electrolyte (charge or metal), otherwise polar. Polar or water with light gases → Peng–Robinson, because no Henry's-law option exists for dissolved gases in NRTL; polar liquids (or water without hydrocarbons) → NRTL, flagged above 10 bar (ideal-gas vapour); otherwise → Peng–Robinson. Warnings: electrolytes (no model), water with hydrocarbons (no three-phase flash yet), polar components on an EOS, missing binary parameters of the method in use. The suggestion never changes the document; the user applies it with a button. A test checks that the suggestion falls in the same family (EOS or activity model) as every validated example that does not use Raoult's law. — accepted (merged with the maintainer's approval)

**D049 · 2026-12-06 · Suggested design goals (T102).** Design goals are a thin layer over the bundled examples: `web/src/goals/goals.ts` lists each goal's example file and key specifications (unit spec or reaction conversion), and the locale files hold its title, goal and checks (EN/TR). The gallery sits on the empty canvas (no new top-bar item, no pop-up); opening a goal replaces the document like File → Examples. The goal card appears in the side panel when nothing is selected and the document's name matches the goal's example, so it disappears once the student renames the process. Key-spec values are read from the document, never stored with the goal; the reference numbers in the checks are the published values already recorded in docs/VALIDATION.md. HDA uses the Turton-based template (full plant with both recycles) rather than the CHEMCAD validation case, because it is the textbook design students know. — accepted (merged with the maintainer's approval)

**D050 · 2026-12-06 · Solution traces (T130).** The reference engine attaches an optional `results.traces[unit]` = {references, steps[]}; each step has a key (e.g. `flash.rachford_rice`), the quantities it used (SI) and an optional table (per component, stream or iteration). The document stays language-neutral: step titles and explanations are in `web/locales` (`trace.steps.<group>.<name>`), the equations in `web/src/results/traceCatalog.ts` (same in every language), sources under `trace.refs`. Every number is taken from the solve; the one recomputed item is the Rachford–Rice Newton iteration from β = 0.5 with the converged K-values, shown so students can follow it, and it reproduces the engine's vapour fraction (tested to 1e-9). `thermo`'s internal flash iterations are not exposed. First units: flash, heater/cooler, mixer, splitter; others show no trace until added. DWSIM results carry no traces. — accepted (maintainer approved the task, 6 Dec 2026)

**D051 · 2026-12-06 · Share by link (T133).** A link carries the whole OPD document (without results) in the URL fragment: `#share=1.<base64url(deflate-raw(JSON))>&mode=view|copy`. The fragment never reaches a server, so there is no storage, no account and no host cost; the leading `1.` versions the encoding. Browser `CompressionStream` does the DEFLATE (no new dependency). `view` opens read-only: edits are ignored at the document provider, the palette is hidden, nodes cannot be moved or connected, the side panel and the Components/Thermodynamics views are disabled, and the browser draft is not overwritten; *Make an editable copy* leaves read-only (asking first if the draft holds work). `copy` opens as the draft directly (same question). Links over 8000 characters get a note to send the file instead; the "stored file" option of the task is the existing *Save as file*. — accepted (maintainer approved the task, 6 Dec 2026)

**D052 · 2026-12-06 · Instructor mode (T131).** An assignment is an ordinary OPD document with an optional `assignment` block {title, instructions, inputs[], targets[]} (schema; the engine model accepts and ignores it). `inputs` lists what the student enters; those values are removed from the student file and everything else is locked (document-provider guard: only open specs/stream fields, moving units, labels and the name can change; palette, connections, components, property method and options are disabled). Targets never store the expected value: each keeps `salt`, `tolerance`, `scale` and a truncated SHA-256 of `salt:k`, with k = round(asinh(x/scale) / (tolerance/4)); a student's result passes if its bin is within ±4 bins, i.e. about ±tolerance, relative for |x| ≫ scale and absolute (tolerance·scale) near zero; scale is 1e-3 for fractions, 1e-6 mol/s for flows, 1 otherwise. This hides answers from someone reading the file but can be brute-forced, so it is documented as not a secure exam tool. Assignments are made from the last converged run on the Results view and handed out as a file or a T133 copy-link; the instructor keeps the original file. — accepted (maintainer approved the task, 6 Dec 2026)

**D053 · 2026-12-06 · Report export (T132).** One report model (`web/src/report/model.ts`) from the last run, in the current language and unit set, rendered two ways in the browser: (1) PDF through the browser's print dialog from a self-contained A4 HTML page in a hidden frame, so no PDF library is needed and text stays selectable; (2) Word via `docx` (MIT, 9.16.2), loaded only when used. The flowsheet figure is our own static SVG (same T103 symbols at the saved layout, elbow pipes with arrows, fixed light colours), turned into a PNG through a canvas for Word. Contents: name and description, date, property method, engine and version, status, disclaimer, components, figure, stream table, unit results, messages. — accepted (maintainer approved the task, 6 Dec 2026)

**D054 · 2026-12-06 · First-run tour (T134).** A docked card at the bottom right (not a modal, so the app stays usable; DESIGN_SYSTEM.md avoids pop-up windows) offers a five-step tour on `examples/flash-drum.opd.json`: canvas, Components, Thermodynamics, Run, Results. Each step opens its view and outlines its element through a `data-tour` attribute. Offered once per browser (`localStorage` key `opd.tour` = done or skipped) and only on an empty process that is not a shared link or an assignment; *File → Take the tour* restarts it. Loading the example asks first if the draft holds work. No tour library. — accepted (maintainer approved the task, 6 Dec 2026)

**D055 · 2026-12-06 · Sustainability (T136).** The core stays serverless and free; paid services are optional add-ons with an in-browser fallback (today only the DWSIM host for T93). Host plan: Oracle Always Free A1 first, Hetzner CAX11/CAX21 (€5.99/€10.49 a month excl. VAT and IPv4, Dec 2026) as paid fallback, about €0–130 a year. Funding: department support, GitHub Sponsors on the maintainer's personal account (Turkey is a supported region; personal sponsors pay no fee), grants later. `.github/FUNDING.yml` and a README section are added only after the maintainer's Sponsors profile is approved, so the Sponsor button never links to a missing page. Details and templates: `docs/SUSTAINABILITY.md`. — accepted (maintainer approved the task, 6 Dec 2026)

**D056 · 2026-12-06 · Symbol variants (T103b).** Variants are chosen from the unit's own data, never stored: `symbolKey(unit, results)` returns `type` or `type.variant`, and `VARIANTS` holds the extra drawings with the same ports as the base type. Now: (1) both column symbols draw the condenser, reflux drum and reboiler, because every column the engines solve has a total condenser and a partial reboiler (the distillate leaves the drum, the bottoms leave the reboiler; ports moved accordingly); the shortcut column keeps the dashed centre line, the rigorous one its trays; (2) a heater with a negative duty (specified, or from the last run) is drawn as a cooler, the exchanger circle with the heat arrow leaving it. Partial condenser, kettle/thermosiphon reboiler and fired heater variants wait until units have those options. The report figure uses the same variants. Amends D043. — accepted (maintainer approved the task, 6 Dec 2026)

**D057 · 2026-12-06 · Rigorous column feed stages (T115B).** The existing `in` and `feed_stage` are retained. Optional `in2` and `in3` take `feed_stage_in2` and `feed_stage_in3` in SI dimensionless units. Each active stream adds its component and enthalpy rates at its specified stage (2 to N − 1), and streams assigned to one stage are summed there. The Holland correction applies when all non-empty feeds enter the same stage. Without a column pressure spec, pressure still comes from the primary connection. — accepted (merged after Claude review, maintainer-requested 6 Dec 2026)

**D058 · 2026-12-06 · Group-contribution activity methods (T110).** Use the `thermo` UNIFAC and Dortmund databases (Dortmund 2016) with their respective subgroup models. Both use modified Raoult's law and ideal vapour, matching the other liquid activity packages at low pressure. The pinned `thermo` 0.6.1 PSRK class returns cubic phase roots but lacks implemented mixture fugacities. Keep the separate T110b task open for a validated PSRK flash implementation. See [thermo PSRK documentation](https://thermo.readthedocs.io/thermo.eos_mix.html#thermo.eos_mix.PSRK). — accepted (merged after Claude review, maintainer-requested 6 Dec 2026; renumbered from an unnumbered entry)

**D059 · 2026-12-07 · DWSIM Gibbs reactor (T92Q).** The OPD isothermal ideal-gas Gibbs unit requests vapour-phase minimization. The pinned MCP initializes its element matrix from an already specified positive-flow feed. Species with elements absent from that feed are excluded from the optimization. Native phase outlets are recombined and the OPD duty comes from the native energy stream. — accepted (merged after Claude review, maintainer-requested 7 Dec 2026)

**D060 · 2026-12-07 · Rigorous column side draws (T115C).** A connected liquid or vapour draw specifies its own interior stage and SI molar rate. Its composition and enthalpy are those of the withdrawn stage phase. Holland correction is disabled with side draws because the base correction accounts for two products. — accepted (merged after Claude review, maintainer-requested 7 Dec 2026)

**D061 · 2026-12-07 · Rigorous column reboiler options (T115E).** Kettle is the default equilibrium reboiler. The thermosiphon has a well-mixed liquid sump at the bottom-stage temperature and pressure; its equilibrium outlet returns vapour as boilup and liquid to that sump. An imposed molar vapour fraction determines the total circulation and liquid return. The equilibrium heat and separation balances use the net outlet flows. Hydraulic head, exchanger geometry and circulation sizing are outside this model. — accepted (merged after Claude review, maintainer-requested 7 Dec 2026)

**D062 · 2026-12-07 · Rigorous column design targets (T115F).** Use a bracketed one-dimensional search over the equilibrium-stage solution. A mole-purity target replaces the fixed reflux ratio. A component-recovery target replaces the fixed distillate rate and uses the selected component rate in all connected column feeds as its denominator. Targets apply to one main product at a time. Both endpoints must be feasible operating points and enclose the target. — accepted (merged after Claude review, maintainer-requested 7 Dec 2026)

**D063 · 2026-12-07 · Isothermal gas–liquid contactors (T116A).** The absorber and gas stripper share a countercurrent equilibrium cascade. Feed the liquid at the top stage and vapour at the bottom stage. Use a specified common temperature and a specified pressure or the lowest feed pressure. Each stage uses the selected property method's T–P split, and the solver iterates the upward component flows until the stage updates and overall balance close. Net isothermal duty is the external product enthalpy rate minus the feeds. Hydraulic sizing is separate. — accepted (merged after Claude review, maintainer-requested 7 Dec 2026)

**D064 · 2026-12-07 · Countercurrent liquid–liquid extraction (T116C).** Reuse the isothermal cascade with a two-liquid stability flash on each active stage. The heavier phase descends and the lighter phase rises. Algorithm checks density ordering of the feed and rejects stages outside the two-liquid region. — accepted (merged after Claude review, maintainer-requested 7 Dec 2026)

**2026-12-07 · Hosted DWSIM deferred.** The maintainer requested a serverless release. The browser engine remains the default and GitHub Actions continues to use DWSIM for reference validation. Remove T93 from the active plan. Revisit it when users need an interactive second solver or when a requested capability requires a host. This supersedes the post-demo hosting schedule in D012 and D055.

**D065 · 2026-12-07 · DWSIM rejects user binary parameters (T92S).** The DWSIM adapter used to warn and solve with DWSIM's own interaction parameters when the document carried user `binary_parameters`. A shadow comparison would then compare two engines on different inputs. The adapter now raises the `engine_ignores_binary_parameters` issue as an error and stops before creating a DWSIM flowsheet. Native mapping of user parameters stays open under T92. — accepted (merged after Claude review)

**D066 · 2026-12-23 · Workspace layout (T161–T165).** The workspace follows the layout patterns shared by commercial simulators (`docs/UI_STUDY.md`): command bar, palette and explorer on the left, case data in a bottom panel, inputs and results together on the right, status bar. Run no longer changes the view, except in an assignment. The arrangement (open tabs, values shown on the flowsheet, panel height) is kept in `localStorage` (`opd.workspace`) and never in the OPD file, because it belongs to the reader and not to the process. Layout patterns only; no icons, artwork or wording are taken from other products. — accepted (maintainer, 23 Dec 2026)

**D067 · 2026-12-23 · Equipment symbols: subtypes, styles and colours (T167).** Replaces the line symbols of T103. After the maintainer's corrections every unit type has several equipment subtypes with their own drawing (for example fixed, fluidised and multitubular beds; centrifugal, gear and piston pumps; cone-roof and spherical tanks for feeds and products). All are our own SVG drawings (`equipment.tsx`); no artwork is copied or traced. The subtype and an optional colour of a unit are stored in its `layout` entry (`symbol`, `color`), which the schema already allows, so old files open unchanged and the engine never sees them: choosing a drawing changes no result. Exceptions follow the calculation: heat direction, condenser and reboiler type. Subtypes keep every port on the same side and height. Five drawing styles were compared on the solved HDA flowsheet and at 32 px; hard-edged shading is the default because it separates the equipment families and subtypes well and keeps an impression of volume. The maintainer kept the three best styles (hard-edged, glossy, flat); the metallic and technical styles were dropped because their families look alike (smallest colour difference 7 and 5, against 15). Style and family colours are kept per browser; the report uses them too. Columns are taller than other units (112 instead of 64), so the ports of a column in an existing file sit lower than before. — accepted (maintainer, 23 Dec 2026)

**D068 · 2026-12-23 · Derived stream properties (T140A).** Solved streams carry derived properties next to T, P, flow and composition, flat under `results.streams[id]`, so study observers can use them. Each stream is flashed once after the flowsheet has converged, and the flash counts only if it reproduces the stream's enthalpy: temperature and pressure do not fix the phase of a pure stream on its saturation curve. Liquid density uses the liquid-volume correlations when every component is below its critical temperature, as the pump and exchanger models do, because cubic equations of state are poor there; otherwise it comes from the property method. Enthalpy and entropy keep the property method's reference state, so only differences are meaningful. Heat capacity and viscosity are given for single-phase streams only. A property that is unavailable is left out, never estimated. — accepted (maintainer approved T140–T159, 23 Dec 2026)

**D069 · 2026-12-23 · Balance check (T146).** After every converged run the reference engine closes the material and energy balances around each unit and around the whole flowsheet, from the reported streams, duties and powers rather than from the unit models. Enthalpies include the formation enthalpy, so one energy balance covers reactors too; heat and work are positive into the process, and an exchanger's duty is internal. Component balances report the amount formed by reaction. A unit or flowsheet whose mass error exceeds 0.01 % or energy error 0.1 % gets a warning, never a hidden correction. If a component lacks a formation enthalpy, the energy check is left out for reactors and for the flowsheet that contains them. — accepted (maintainer approved T140–T159, 23 Dec 2026)

**D070 · 2026-12-23 · Component splitter and yield reactor (T145A).** `component_splitter` takes `options.recoveries`: the fraction of each component's feed that leaves at `top`, 0 if not listed. Both products leave at one temperature and pressure, and the duty closes the energy balance; the model makes no claim that the split is possible. `yield_reactor` takes `options.yields`: kg of component per kg of feed for the whole outlet, unreacted feed included. The yields must add up to 1 within 1e-4 and are then normalised, so mass always closes. An element that is off by more than 1 % gives a warning, not an error, because lumped yield data rarely close exactly. Its energy balance uses formation enthalpies, as in the conversion reactor. — accepted (maintainer approved T140–T159, 23 Dec 2026)

**D071 · 2026-12-23 · Wilson and Henry's law (T147A).** `WILSON` is a property method with Λ_ij = exp(a_ij + b_ij/T) and the ChemSep table shipped with `thermo`. It is refused in units with two liquid phases, which the equation cannot describe. `thermo.henry_components` lists dissolved gases for NRTL and WILSON; other methods ignore the list. ln(H_ij/Pa) = a + b/T + c ln T + d T is averaged over the solvents that have constants. The solute's activity-model pairs are set to zero, so γ is 1 in a single solvent; in a strongly non-ideal solvent mixture this is approximate. UNIQUAC and UNIFAC are left out because their size terms would still act on the solute. A stream without solvent is an ideal gas. Database constants exist for water only. ChemSep comes first for its temperature range, but several of its entries are wrong by orders of magnitude (N2, H2, Ne, I2, isopentane), so an entry is used only if it agrees with Sander (2015) within a factor of 1.5 at 298.15 K. — accepted (maintainer approved T140–T159, 23 Dec 2026)

**D072 · 2026-12-23 · More rate laws (T148A).** Each kinetic reaction may add, all optional: `basis: partial_pressure` (Pa, gas only), `per: catalyst_mass`, a `reverse` rate, an `equilibrium` factor (1 − Q/K) and an `adsorption` denominator with an exponent. K comes from formation data or the reaction's own ln K, on the 1 bar ideal-gas standard state; for an equation of state this ignores fugacity coefficients, which the equilibrium reactor includes. `equilibrium` needs each reactant's order to be at least its stoichiometric number, so the reverse rate stays finite when that reactant runs out; other cases use `reverse`. If every rate is per catalyst mass, `catalyst_mass` alone sizes the reactor and is the profile axis; no space time is reported then. Pressure drop through the bed is not modelled. — accepted (maintainer approved T140–T159, 23 Dec 2026)

**D073 · 2026-12-23 · Phase diagram calculations (T143A).** `runtime.diagram(doc, request)` is a separate engine call that reads only components and the property method, so it works on drafts, uses the solver's own parameters, and stores nothing in the document. The P–T envelope is traced by Newton's method with a changing specified variable (Michelsen, 1980), which passes the critical point and covers retrograde regions; it is limited to PR and SRK. Binary diagrams assume one liquid; if the equilibrium vapour gets leaner as the liquid gets richer, the liquid is unstable, a warning says so and no azeotrope is reported. Curves have gaps where no equilibrium exists; nothing is extrapolated. — accepted (maintainer approved T140–T159, 23 Dec 2026)

**D074 · 2026-12-23 · McCabe–Thiele construction (T144A).** The construction is another `runtime.diagram` request. It takes compositions, feed enthalpy, pressure and reflux ratio from the solved column, so it illustrates a result and never replaces it. The operating lines are straight; the rigorous column's own stage compositions are returned beside them so that the difference stays visible. The equilibrium curve is interpolated through ln α. The minimum reflux covers feed and tangent pinches. It applies to binary feeds in rigorous and shortcut columns with one feed and no side draws. The stage count includes the reboiler, and a partial condenser. — accepted (maintainer approved T140–T159, 23 Dec 2026)

**D075 · 2026-12-23 · User-defined components (T149A).** A component may carry `user` properties instead of a CAS number. An entered value comes first, then the Joback method if groups are given, then a correlation (Lee–Kesler for ω, Zc from ω for Vc). `runtime.component_properties` returns each value with its source, so an estimate is never shown as data. Molar mass, boiling point, Tc and Pc must be entered or follow from the groups; without a formation enthalpy the component works everywhere except where the reactor needs it, which is then an error. Database binary parameters do not exist for such a component, so its pairs count as missing. UNIQUAC and UNIFAC refuse it because they need UNIFAC groups. — accepted (maintainer approved T140–T159, 23 Dec 2026)

**D076 · 2026-12-23 · VLE regression (T150A).** `runtime.regress(doc, request)` fits NRTL, Wilson or UNIQUAC b_ij and b_ji, or the k_ij of a cubic equation of state, to points of T, P, x and optionally y. The residuals are the relative error of the bubble pressure at the measured T and x, and the error in y, each scaled by 0.01; T–x data enter through the pressure as well. α of NRTL and a_ij of Wilson stay fixed and are saved with the fit, because they belong together. Several starting points guard against local minima. Parameters come back as document entries with source `regression`; nothing is saved without the user. A poor or undetermined fit gives a warning. — accepted (maintainer approved T140–T159, 23 Dec 2026)

**D077 · 2026-12-23 · Batch calculations (T151A).** Batch units are a separate call, `runtime.batch(doc, request)`, and not flowsheet units: the flowsheet is a steady state, and a batch in it would need schedules and hold-ups. They use the document's components and property method. The reactor takes the same rate laws as the CSTR and PFR. Its energy balance is on enthalpy at constant pressure and on internal energy for a gas at constant volume; a liquid keeps its charged volume and pressure. The distillation is Rayleigh's: one equilibrium stage, no reflux, constant pressure. The still's composition is integrated over ln(L₀/L), which is regular as the still runs dry. — accepted (maintainer approved T140–T159, 23 Dec 2026)

**D078 · 2026-12-23 · Utilities (T153A).** `runtime.utilities(doc, request)` works on the results of a solved document. A load gets the cheapest utility that keeps the approach at both ends of a countercurrent exchanger; vessels, reactors, condensers and reboilers count as being at their outlet temperature. Fired heat is used only where no steam is hot enough, because the furnace itself is not in the price. Duties of heat exchangers between process streams use no utility. Prices are those of the public West Virginia University design projects, in USD per GJ and of unstated year, so they compare cases and do not make a budget. CO₂ uses 56.1 kg/GJ for natural gas (IPCC 2006) and 473 g/kWh for electricity (world average 2024, Ember). Boiler, furnace, motor and refrigeration efficiencies are our assumptions, listed in `utilities.py`. Prices, factors and temperatures can be changed per request. — accepted (maintainer approved T140–T159, 23 Dec 2026)

**D079 · 2026-12-23 · Ternary diagrams (T152A).** Tie lines come from the activity model directly, by continuation from a binary edge, because separate flashes fail near the plait point. Regions that touch no edge are not found. Extraction stages follow Hunter and Nash and return a fractional last stage. Residue curves assume one liquid and an ideal vapour; where a pair forms two liquids the result carries a warning, and heteroazeotropes are left to T152C. The azeotropes found are checked with the topological relation of Doherty and Perkins, and a mismatch is reported. Cubic equations of state are not offered here: a bubble point takes milliseconds with them, and a map needs thousands. — accepted (maintainer approved T140–T159, 23 Dec 2026)

**D080 · 2026-12-23 · UNIQUAC alkanols (T152D, corrects D027).** The ChemSep UNIQUAC parameters are only valid with the r and q they were fitted with. For ethanol, 1- and 2-propanol and the butanols those are the values of the first UNIFAC paper's alcohol groups (ethanol 2.1055 and 1.972), not the later OH group used so far (2.5755 and 2.588). Evidence: against the ChemSep NRTL parameters of the same pairs, the median rms difference of ln γ fell from 0.20 to 0.03 for 56 ethanol pairs and from 0.13 to 0.01 for 39 1-propanol pairs; the ethanol–benzene azeotrope now agrees with experiment. The r and q values themselves were entered from memory of the literature and are supported by this fit, not yet by a page reference. Pairs that still differ by more than 0.2, such as triethylamine–water and diisopropyl ether–water, are used but carry the warning `uniquac_disagrees`. User-entered UNIQUAC parameters for these alkanols are now read with the new r and q, which is the DECHEMA convention. — accepted (maintainer approved T140–T159, 23 Dec 2026)

**D081 · 2026-12-23 · Equipment costs (T154A).** `runtime.costing(doc, request)` uses the module costing method of Turton et al., appendix A, in the engine, because every number must come from there; the two correlations of T119 stay in the app until T154B. Coefficients for pumps, compressors, exchangers, vessels, trays and materials were compared with a public implementation of the same tables (ChemEngDPpy). Those for fired heaters, electric drives, turbines and loose packing, and the tray quantity factor, were entered from memory and are not yet cross-checked. Sizes above a correlation's range become parallel items; below it the six-tenths rule is used and marked. A unit without a size is named and left out, never guessed. Heaters, coolers, condensers and reboilers get an area from their utility (T153A) and one heat transfer coefficient. — accepted (maintainer approved T140–T159, 23 Dec 2026)

**D082 · 2026-12-23 · Optimiser and formulas (T155A).** A study may hold `formulas` and one `optimize` block. Formulas are parsed to a syntax tree and only arithmetic and seven functions are evaluated, because flowsheet files are shared and must not run code. A formula with a destination writes an input and may read inputs only; the others are results. The optimiser goes around Set and Adjust and uses no derivatives, since a converged flowsheet has numerical noise: a scan and Brent's method for one input, COBYLA for two to five. It finds a local optimum; only the one-input case scans the whole range. Totals of utilities (T153A) and equipment (T154A) can be the objective, and an incomplete total is an error, not a low cost. A sensitivity table in the same study starts from the optimum. — accepted (maintainer approved T140–T159, 23 Dec 2026)

**D083 · 2026-12-23 · Column hydraulics (T156A).** `runtime.hydraulics(doc, request)` works on the stage profile of a solved rigorous column, one tray per equilibrium stage, with properties from the document's property method. Flooding uses the Lygeros–Magoulas form of Fair's chart, and weeping, pressure drop and downcomer backup follow Sinnott; packing uses Stichlmair, Bravo and Fair from `fluids`, with the packing constants given by the user. The tray coefficients were entered from memory, because the open sources found show the equations only as images; they must be checked with the books before T156B shows them. The flooding equation gives 7 % less than the chart reading in one published example, which is on the safe side. The weep constant K2 is one number instead of a chart. The simple diameter in `column_internals` stays as it is, so existing files give the same results. The column pressure is not changed by the calculated pressure drop.

**D084 · 2026-12-23 · Evaporators (T157A).** `runtime.evaporator(request)` is a separate calculation and not a flowsheet unit. Typical feeds are sugar and salt solutions, whose solutes no property method here describes, so the user enters heat capacity and boiling-point rise as polynomials in the solute mass fraction. All effects have the same area. The balances are solved together, not by the textbooks' trial procedure, so results differ from printed ones by a few tenths of a percent. There is no heat of solution; that rules out concentrated caustic soda, for which enthalpy charts are needed. Vapour recompression is not included.

**D085 · 2026-12-23 · Guided lessons (T158A).** Lessons are data files in `lessons/`, apart from the app's locale files, so a teacher can add one without touching code. A step asks only for a direction: increase, decrease or no change. That tests understanding, needs no numeric answer key, and stays valid when the engine improves a digit. A test runs every step, so a lesson cannot teach something the simulator does not show.

**D086 · 2026-12-23 · Heteroazeotropes (T152C, extends D079).** At fixed pressure the boiling mixtures with two liquids form one family of tie lines. It is followed once per diagram, like the liquid–liquid tie lines but with the temperature as an unknown, and then interpolated; the curves inside the region need no flash. A heteroazeotrope is a vapour composition that lies on its own tie line. Azeotropes of a single liquid inside the region are dropped, because that liquid is not stable. The topological check now covers these maps too. Regions that touch no edge of the triangle are still not found. For water–ethanol–benzene, UNIFAC gives the known map: the ternary point is 0.9 K below the literature value. NRTL and UNIQUAC have no database parameters for water–benzene, so with them the user must enter or fit a pair, and the existing warning says so.

**D087 · 2026-12-23 · Analysis view (T143B, T152B, T156B, T157B).** Calculations that stand beside the flowsheet get one new view, Analysis, with a list of tools, the inputs of the chosen one and its answer. One view keeps the flowsheet and Results free of forms that most users need only sometimes, and later tools (batch, regression, utilities, costs) join the same list. The worker has one `calculate` message for all of them. Inputs and answers are not saved in the document.

**D088 · 2026-12-23 · Coefficients compared with open sources (corrects D080, D081, D083).** Coefficients that were entered from memory were compared with sources anyone can open; no book page was seen.
- UNIQUAC r and q (D080): ChemSep 8.32, shipped in `chemicals`, lists the same values for all six alkanols (rounded to two decimals for ethanol and the propanols).
- Equipment costs (D081): K1–K3 and size ranges of all ten items agree with the transcription of Turton's table A.1 in OpenPyTEA 3.2.3, except one error of ours: sieve trays start at 0.07 m², not 0.7 m². Trays of columns under about 0.94 m were scaled with the six-tenths rule and are now calculated directly. The tray quantity factor agrees with an NTNU student report except for 0.08516 there against 0.08561 here, less than 0.1 % in cost. Module factors 1.5 (electric drive) and 3.5 (turbine) were found in open code. Fired heater 2.13 and 2.81 and compressor 2.7 there against our 2.1, 2.8 and 2.8 are chart readings and stay.
- Not confirmed: module factors of stainless turbines (6.1), loose packing (4.1 and 7.1) and sieve trays (1.0 and 1.8; the NTNU report uses 1.33). These need Turton's table A.6 and figure A.19.
- Column hydraulics (D083): the flooding equation is the same in BioSTEAM, which cites Perry; the weep, crest, dry-tray, residual and downcomer equations agree with NPTEL course 103103027, module 7, and with Souza et al. (2022). The constant K2 of 30.6 is replaced by the fit of Ogboja and Kuye, 23.48 + 1.66 ln(depth in mm). Our text copy of Souza et al. shows a minus sign, but only plus gives the chart readings in NPTEL. The orifice coefficient now follows the hole area, and less than 10 % holes lowers the flooding limit, as in Perry. The condition of D083 for showing the hydraulics in the app is met.

— accepted (maintainer approved T140–T159, 23 Dec 2026)

**D089 · 2026-12-23 · Undo and copy on the flowsheet (T142A).** Undo keeps the last 100 whole documents in memory; unchanged parts are shared, so this is small. All edits of one event are one step. Opening another process starts a new history, so undo never leads from one file, or from an assignment, into another. Copied units keep their inputs, drawing and the streams between them, get new ids, and can be pasted into another process; feed fractions of components that process does not have are left out. Copies stay inside the app and do not use the system clipboard. Text fields keep the browser's own undo and copy. — accepted (maintainer approved T140–T159, 23 Dec 2026)

**Equipment interaction (PR #147).** Keep a fixed-height action row above the drawing so selection cannot move a unit between clicks. Reuse the right inspector and existing unit editors for double click. Only the short action list floats over the drawing.

**Responsive editor (PR #147).** Keep the drawing accessible below 1080 CSS pixels by opening one side panel at a time. Persist dimensions, snap, minimap and case docking separately from the process. Arrange changes coordinates only and participates in undo. Keep multiple simultaneous process documents out of the single-draft storage model.

**D095 · 2026-12-23 · Settings window, menus and ribbon (T169, T170; replaces the "no floating windows" part of D044).** The maintainer asked for right-click menus, for the settings of a unit on double click, and for a layout after CHEMCAD and Aspen Plus in our colours. The settings window shares its editors with the properties pane; while it is open the pane shows only the header, so there is one place to edit. Adding a unit after another connects it; adding one into a stream keeps the first half's number and conditions, and both are one undo step. The ribbon is outside the flowsheet and reaches it through `web/src/state/canvas.ts`. PR #147 is included; its small unit menu and its double click to the pane are replaced. — accepted (maintainer, 23 Dec 2026). Numbered D091 in PR #151.

**D090 · 2026-12-23 · All analysis tools share the approved Analysis layout.**
The maintainer approved the look of the Analysis view (D087) for the remaining tools too: list on the left, inputs in one card, results beside it. Regression data is pasted as rows in the user's display units, so it can come straight from a spreadsheet; decimal commas are accepted when columns are separated by tabs, semicolons or spaces. The batch reactor starts from the rate laws of the first CSTR or PFR of the flowsheet as a copy; editing them does not change the flowsheet. Fitted parameters replace the pair's entries of the same name and keep source `regression`. — accepted

**D110 · 2026-12-23 · Editors for the T140–T149 engine features.** *Feeds:* the file always holds mole fractions and molar flow; a mass basis exists only in the feed panel, like the unit sets, with the molar masses of the component list. While mass fractions are typed the mass flow is held and the molar flow follows, and the sum of the fractions is the same on both bases. The basis and the hidden rows of the stream table are kept per browser; CSV and reports always have every row. *Rate laws:* the extra terms stay closed until used, and a reactor whose rates are all per catalyst mass no longer asks for a volume. *Henry's law:* the suggestion for water with light gases up to 10 bar is now NRTL with Henry's law, because the engine has constants for these gases in water; outside water it stays with an equation of state. One edited constant stores all four as user values, since the engine replaces the whole correlation. *Own components:* the form shows the values the engine will use, each with its source, before the component is added. — accepted

**D091 · 2026-12-23 · Utilities and equipment cost are analysis tools; the economics section takes their totals (T153B, T154B).** They sit in the Analysis view instead of Results, because the maintainer approved that layout and they have inputs of their own. A button writes the yearly utility cost, or the purchase cost with its CEPCI and an installation multiplier (total module cost over purchase cost), to `economics`; nothing changes there without a click, and no new field is stored. The two app-side correlations of T119 are no longer offered; files that already use them keep working. — accepted

**D092 · 2026-12-23 · Studies are edited in the Analysis view and solved by an ordinary run (T141, T155B).** Four tools (sensitivity, design targets, formulas, optimisation) edit the `study` block of the file. Calculate stores the form in the flowsheet and starts the same run as the Run button, so there is one solver path and Results always belong to the stored study. An unfinished form is never stored, because the engine refuses it. Results of a flowsheet can be chosen only after it was run once: the list comes from what the engine returned, not from a second catalogue. In assignments and read-only copies the forms are locked. — accepted

**D113 · 2026-12-23 · Uncertainty is a calculation, not a part of the file (T159I1).** Inputs are independent, uniform or normal, and given by two limits; for a normal one they hold 95 % of the values, so no temperature difference has to be typed. Latin hypercube sampling with a fixed seed gives the same answer every time. Each sample solves the flowsheet with its Set, Adjust and formulas. Samples that fail are left out and counted; above half the answer is refused. Spearman rank correlation shows the influence, because results need not be linear. — accepted

**D093 · 2026-12-23 · Petroleum cuts are made in the Analysis view (T159A).** `runtime.assay(request)` wraps the T121 method: the app asks for a number of cuts, and the engine splits the range the curve covers into equal volumes. Nothing is extrapolated, so a curve that ends at 90 % gives cuts up to 90 %, and the covered volume is shown. All cuts share one specific gravity; per-cut values stay available in the engine and the command line. Adding cuts gives them free ids and can write their mole fractions to one feed. — accepted

**D114 · 2026-12-23 · Air cooler and fired heater are tools, not new units (T159D).** The heater unit already does the energy balance of the process side; what is missing is the equipment behind it, so both tools read a solved heater, like the relief valve reads a stream. The air cooler uses one standard high-fin tube and solves the air outlet temperature from chosen rows and face velocity, so no air temperature has to be guessed. The fired heater burns pure gases with a heat balance and no radiant-section model. Co-current flow is an option of the heat exchanger because it changes the temperature profile inside the unit. — accepted

**D111 · 2026-12-23 · Relief valves and storage tanks are sized for a stream of the solved flowsheet (T159E).** `runtime.safety` holds both. *Relief:* API 520 areas from `fluids` with the ideal-gas heat capacity ratio, the standard's own basis, and Z from the property method; conventional valves only, so no back-pressure capacity factor; steam uses the gas equation. A fire evaporates the whole mixture at the relieving pressure and the vapour leaves at the dew point; two-phase relief is reported, not calculated. *Tank:* API 650 one-foot method for the bottom course, 160 MPa design and 171 MPa test stress (A 36), and a roof choice from the vapour-pressure limits of 40 CFR 60.112b. Neither is a flowsheet unit: they do not change the balances. — accepted

**D115 · 2026-12-23 · Membrane and adsorption column are tools that read a stream (T159C).** Permeances and isotherms are not in any open database we can ship, so the user enters them and no permeances are guessed. The membrane is solved as a row of mixed cells for all three flow patterns, so they share one tested balance. The bed is solved along characteristics, which keeps a sharp front sharp; an upwind grid would smear it and give too short a breakthrough time. The isotherm uses the pressure at half loading instead of a constant in 1/Pa, so no new unit is needed. — accepted

**D116 · 2026-12-23 · Solids start as tools, not as a phase in the format (T159B).** Course problems on crystallisers, filters, dryers and cyclones give their own data (solubility, cake resistance, critical moisture, dust size) and need no flowsheet. A solid phase would change the stream model, every unit and the file format, so it is a task of its own (T159B2). Only the cyclone reads a stream, for the flow, density and viscosity of its gas. — accepted

**D112 · 2026-12-23 · A command line for the engine (T159K1).** `opd solve` and `opd check` call the same `runtime` functions as the app and use SI units, as the file does. `--set` changes only inputs that already have a value, so a spelling mistake cannot pass unnoticed. Messages show the issue code and its values; the translated texts stay in the app. Not published on PyPI: installation is from the repository. — accepted

**D094 · 2026-12-23 · Several open processes in tabs (T171, from PR #147).** Every tab keeps its own document, undo history, selection and run; only the visible one is on the page, and the engine is shared. The editable documents are kept in this browser under `opd.documents.v1`; the single draft of earlier versions is read once. Results, histories and read-only shares are not kept. Files, examples and share links open in a new tab, so nothing is replaced; an untouched blank tab makes way. Two browser windows do not coordinate: the last one to save wins. — accepted (maintainer, 23 Dec 2026)

**D117 · 2026-12-23 · Dynamics start with one control loop (T159F).** A process control course works with a transfer function, so the tool takes a gain, one or two time constants and a dead time instead of a flowsheet. Stability comes from the frequency response, not from looking at the curve. Tuning rules for one time constant get Skogestad's half rule when there are two. A dynamic flowsheet needs hold-ups in every unit and stays open as T159F2. — accepted

**D120 · 2026-12-23 · k_ij of the cubic equations of state (T180).** A pair without a value in the document takes ChemSep's Peng–Robinson entry, else an estimate from E-PPR78 groups at 298.15 K; what neither covers stays 0 with a warning. SRK had no table at all. It takes the same values, converted with the relation of Jaubert and Privat (2010), which makes both equations describe the same mixture.
- A ChemSep entry that differs from E-PPR78 by more than 0.15 is replaced. For nitrogen in n-octane its −0.40 makes the gas four times too soluble; most hydrogen pairs are as far off. The limit keeps all entries that solubility data confirm.
- `thermo` stores zeros where the authors of E-PPR78 published no parameter. Those pairs count as missing. Its parameters were compared with the table in Clapeyron.jl: at 298.15 K only the A values matter, and they agree for every group that has a single name there. For groups with several names (e.g. cyclic CH) that table holds A = 0, apparently a fault of its own, so these A values rest on `thermo` alone.
- A k_ij here does not depend on temperature. Far from 25 °C the estimate for water and hydrogen pairs is less reliable.
- The CHEMCAD cases (HDA, cumene) now state k_ij = 0 in the file, because that is what reproduces their stream tables.

— accepted (maintainer requested the databases, 23 Dec 2026)

**D118 · 2026-12-23 · The packed height comes from mass transfer after the column is solved (T159J).** The column keeps its ideal stages; the hydraulics tool turns each into a height with Onda's film coefficients and the slope of the equilibrium line. A full rate-based solver needs film equations for every component and stage, and its answer would still rest on the same correlation, so it stays open as T159J2. Diffusion coefficients are estimated (Fuller; Wilke–Chang with Vignes) for a light and a heavy component, because Onda's correlation is for one pair. Published distillation tests with 25 mm Pall rings gave about twice the calculated height for methanol and ethanol, so the tool asks for a margin and applies no hidden factor. — accepted

**D119 · 2026-12-23 · Life-cycle assessment is a carbon footprint without built-in feed data (T159I2).** Footprints of chemicals differ by route and country, and the largest database, ecoinvent, is licensed, so the user enters them and a feed without a value is named instead of counted as zero. Utilities use the CO₂ factors of the utilities tool (T153), burned streams the carbon they contain, vented CH₄ and N₂O the 100-year potentials of IPCC AR6. Products share the total by mass, or one product carries all. Heat from a burned stream is not credited, because the flowsheet does not say where it goes. — accepted

**D134 · 2026-12-23 · Solution check (T291, T296).** The degrees of freedom are counted from the messages of the solver's own input checks, not from a second table of rules, so the count and the solver cannot disagree. Missing and surplus inputs of one unit are both shown and do not cancel. The recycle iteration is recorded as it runs; a build-up is reported when a component grows by nearly the same amount in each of the last five passes. Set and Adjust studies are left out, because they solve the flowsheet many times. — accepted (maintainer's backlog; approved Analysis layout)

**D132 · 2026-12-23 · Validation Center (T315).** Benchmarks are data files in `validation/`, apart from the test code, so that the tests, the pull request summary and the app solve the same cases. The app stores no results: the user's browser calculates them, so the page cannot show better numbers than the engine gives.
- References stay in the units and digits of the source. A deviation is a difference for temperatures and fractions and relative for the rest.
- A value outside its limit fails the tests unless the case explains it as a known gap. An explained gap that closes fails too, so that the explanations stay true.
- Measured points are chosen by composition (next to x = 0.1, 0.3, 0.5, 0.7, 0.9), before the engine is run.
- Not covered: a change inside the limits is visible in the summaries but stops nothing. — accepted (maintainer's request, 23 Dec 2026)

**D121 · 2026-12-23 · Estimated parameters of NRTL, Wilson and UNIQUAC (T181).** A pair missing from the model's ChemSep table is no longer treated as ideal when something better is known. The parameters are fitted to ln γ of the pair from, in this order: another ChemSep table (NRTL, Wilson, UNIQUAC), modified UNIFAC (Dortmund), UNIFAC. All of it comes with `thermo`; nothing was copied from a proprietary bank. The three tables cover 738 pairs; about 396,000 pairs of the component index now have a value.
- Every estimate carries the source `estimated` and names its origin, and the run adds one note that lists the pairs. Database, literature and fitted values always come first.
- The fit uses one temperature, the mean of both boiling points, kept between 25 and 150 °C. b_ij is fitted, a_ij stays 0.
- A table more than 1.0 (rms ln γ) away from UNIFAC is not used as a target. ChemSep's UNIQUAC entry for acetaldehyde and water is one.
- A fit that misses its target by more than 0.5 (Wilson: 0.15) is dropped, so Wilson stays without parameters for pairs that form two liquids; it cannot describe them.
- Permanent gases have no groups and stay missing: they need Henry's law.

— accepted (maintainer requested the databases, 23 Dec 2026)

**D130 · 2026-12-23 · Dynamics keep the steady units and put the hold-up into streams (T159F2).** A dynamic model of every unit would be a second engine. Vessels are cut into chosen streams instead: what enters ends in a product, what leaves starts at a feed, and the steady solver solves the rest at every step. The outflow follows the content, so component and enthalpy flows are linear first-order lags with an exact step, mass and energy balance, and a recycle with a vessel needs no iteration. The price: units respond at once, and levels or tray hold-ups are not modelled. Controllers are PI and act once per step. Vessels and controllers belong to the calculation, not to the file. — accepted

**D122 · 2026-12-23 · Data files and a consistency test for the regression (T182).** A CSV or text file with a heading row fills the paste field of the regression view in the user's display units, so there is one input to check and correct. Columns are found by name in any order, with their units; an unknown unit, weight fractions included, is refused instead of guessed. Measured P and y are checked with the direct test of Van Ness (Pure Appl. Chem. 67 (1995) 859) and its index from 1 to 10. It uses no activity model, so a poor index points to the data and not to the property method. From index 6 the result carries a warning; the fit is still shown. The heat of mixing is neglected for data at constant pressure. — accepted (maintainer requested the import, 23 Dec 2026)

**D123 · 2026-12-23 · Henry's law constants (T183; extends D071).** Constants in water come from Sander's compilation of 2023 (version 5.0.0, CC BY 4.0) instead of the 2015 edition that `thermo` ships. The compilation recommends no value, so the table holds the median of the most reliable kind of value for each of 971 components; its predictions carry the source `estimated`.
- ChemSep's correlations still come first where they agree with Sander within a factor of 1.5, because they cover a wider temperature range.
- Strong acids (HCl, HBr, HI, HNO3) have no constant. They dissociate completely, so the constant of the molecule would mislead; they need an electrolyte model.
- In solvents other than water nothing existed. The constant is now estimated with Peng–Robinson and the k_ij of D120, as the limit of infinite dilution. For nitrogen in five solvents it is within 35 % of the measured solubility.

— accepted (maintainer requested the database, 23 Dec 2026)

**D124 · 2026-12-23 · Formation enthalpies and Gibbs energies (T184).** `chemicals` takes the first of several sources without comparing them. A comparison over the 1347 components of the index found 75 wrong enthalpies and 17 wrong entropies. Most come from its TRC table, which holds enthalpies at 0 K and not at 298.15 K; the rest are misprints and liquid values. `data/formation.py` replaces them with the value that other sources confirm.
- 409 components had no entropy, so no ΔGf and no equilibrium constant. They now have an estimate: Joback for chains and aromatic rings, else a correlation of the entropy with the structure (heavy atoms, rings, rotatable bonds, hydrogen, halogens), which meets 90 % of the known entropies within 28 J/(mol K).
- Joback enthalpies that `chemicals` already used without saying so now count as estimates.
- A reactor whose components rest on estimates gives a warning that names them. Inorganic compounds without data stay missing; nothing is guessed for them.

— accepted (maintainer requested the data, 23 Dec 2026)

**D125 · 2026-12-23 · Gaps of UNIFAC and Dortmund UNIFAC (T185).** The published interaction tables are incomplete, and `thermo` computed a missing interaction as zero without saying so. That touched 31 % of the component pairs of the index with groups. A mixture with a gap now takes all its interactions from UNIFAC 2.0 or modified UNIFAC 2.0 (Hayer et al., 2025, shipped with `thermo`), and a note names the groups.
- The two tables are not mixed. Six cases have a gap and measurements (ChemSep's NRTL table). The complete new table beats published values with only the gaps filled in all six (median rms of ln γ 0.09 against 0.22) and zeros in five of six (median 0.46). N-methylformamide and benzene stay poorly described (0.39).
- Mixtures without a gap keep the published table, so their results do not change.
- 72 and 68 substances get groups from their structure, because DDBST publishes none. Epoxides and anhydrides are left out: no group describes them.
- The estimates of D121 use the completed tables last.

— accepted (maintainer requested the data, 23 Dec 2026)

**D126 · 2026-12-23 · Property correlations (T186).** `thermo` takes the first correlation of a fixed list for each property. A check over the 1,347 components of the index showed which choices are wrong. The vapour pressure at the normal boiling point was more than 5 % off 1 atm for 335 components, and more than 20 % for 125.
- Data that contradict the boiling point give way to other data that meet it (19 components). Estimated vapour pressures use Ambrose–Walton through the boiling point (286). Data that end below the boiling point are joined with it and the critical point by one DIPPR 101 equation (59). 104 components stay more than 5 % off, because neither their data nor their boiling point can be shown to be wrong.
- Better estimates replace the default ones for organic compounds: Rowlinson–Poling for the liquid heat capacity (median error against data 2 % instead of 10 %), DIPPR 9B for the conductivity of gases (5 % instead of 11 %), Riedel for the heat of vaporization (1.6 % instead of 2.7 %).
- The estimated liquid viscosity (Letsou–Stiel) can be off by a factor of two at room temperature. No other open method was better overall, so it stays and the table marks it as an estimate.
- A document can carry its own equation per property (DIPPR 100–107, 114, 116, 127, Antoine, Wagner). The DIPPR database itself is proprietary and is not included.
- The Property data tool in the Analysis view shows the equation, source and range of every property.

— accepted (maintainer requested the data, 23 Dec 2026; the tool uses the approved Analysis layout)

**D133 · 2026-12-23 · User-written units run only from Python and the command line (T159K2).** A Python function replaces a unit of the flowsheet by its id: `simulate(doc, own_units=...)` or `opd solve --units FILE`. The caller names the code; an OPD file never holds or points to code, and the app cannot run it, so opening a shared file stays safe.
- The unit keeps an ordinary type in the file, which gives its drawing and ports. The file still opens in the app, where the engine's own model of that type is used.
- The engine flashes the outlets, checks the answer and warns when mass is not conserved. Without a duty or power from the function it reports the enthalpy difference as duty.
- Running such code in the browser would need a separate safety decision.

— accepted (maintainer approved T140–T159, 23 Dec 2026)

**D132 · 2026-12-23 · The rate-based column recalculates a solved column (T159J2).** It is a tool in the Analysis view and does not replace the unit's ideal stages in the flowsheet, so results and files stay as they are. Feed, reflux ratio, distillate rate and pressure are kept; the packing and its two heights decide the products.
- Transfer in both films follows Maxwell and Stefan with Onda's coefficients for every pair, as in Krishnamurthy and Taylor (1985). The unknowns are the compositions at the ends of the segments, second order in their length.
- Simplified: one temperature at every height (the liquid's bubble point), ideal liquid films, ideal condenser and reboiler, one feed, no side draws, random packing only. Trays need interfacial areas of froths and are left out.
- It rests on the same correlation as D118, so it is as optimistic: in distillation tests the measured height was about twice the calculated one. The tool says so.

— accepted (maintainer approved T140–T159, 23 Dec 2026)

**D127 · 2026-12-23 · Electrolytes: Pitzer's model with open parameters (T187).**
- Activity coefficients come from Pitzer's ion-interaction model in the form of Harvie, Møller and Weare, with reactions (acids, bases, ion pairs) and precipitation solved together by Newton's method.
- Parameters: PHREEQC's `pitzer.dat` (USGS, public domain) first, the Pitzer database of the Yucca Mountain Project (US Department of Energy) for ions that it lacks. The two are never averaged. The larger pyEQL collection was not used: its licence does not allow passing the data on.
- The second source takes the constants of salts such as KNO₃, NH₄Cl and KBr from heats of formation; they missed the measured solubility by up to a factor of two. For 17 salts the constant is fitted to handbook solubilities instead. A constant known only at 25 °C is used from 10 to 40 °C.
- Minerals that do not form in process times (dolomite, polyhalite …) show their saturation index but do not precipitate.
- The answer names ion pairs without parameters, parameters known only at 25 °C and concentrations beyond the fitted range.
- The tool stands beside the flowsheet. Streams with dissolved salts need a solid phase in the format first (T187B).

— accepted (maintainer requested the data, 23 Dec 2026; the tool uses the approved Analysis layout)

**D128 · 2026-12-23 · Conventions of the cash flow table (T241).** Cash flows fall at the end of each year, in constant money, before tax and financing. Construction takes years 0 to m−1 and operation the n years after it. Everything is discounted to year 0, the first year of construction.
- With one year of construction the NPV equals that of the browser (T119).
- Land is bought in year 0 and working capital is paid in the last year of construction. Both return in full in the last year of operation.

— proposed (ChatGPT and Claude, 23 Dec 2026)

**D129 · 2026-12-23 · Conventions of IRR, ROI and payback (T242).** All are before tax and come from the table of D128.
- The IRR is given only when it is unique: one sign change of the cash flows, or Norstrom's criterion on the cumulative flows. Otherwise the answer says `ambiguous` and gives no number.
- ROI is the average yearly profit, with the fixed capital less its salvage value (T243) written off evenly over the operating life, divided by fixed capital, working capital and land together. Turton divides by the fixed capital alone.
- Both paybacks count from the start of operation and recover the fixed capital only, because land and working capital return at the end.

— proposed (ChatGPT and Claude, 23 Dec 2026)

**D136 · 2026-12-23 · Stream exergy reference environment (T251).**
- The defaults are 298.15 K, 101325 Pa, NASA's dry-air composition including Ar, and 50% relative humidity. Water partial pressure follows IAPWS-IF97.
- A flash at the reference temperature and pressure supplies the enthalpy and entropy for physical exergy and fugacities for chemical exergy. The IDEAL liquid uses Raoult's law. IAPWS97 uses saturation pressure for liquid water, neglecting the pressure correction, and pressure for water vapour.
- Component chemical exergy uses those fugacities with the engine's 1 bar formation data and signed CHON balances against the reference gases. The stream value is the mole-fraction-weighted sum. T0 is limited to within 10 K of the 298.15 K formation data.
- Missing formation data, a required reference gas or a component fugacity leave chemical and total values unavailable while preserving physical exergy.

— proposed (ChatGPT, 23 Dec 2026)

**D138 · 2026-12-23 · Exergy balance boundaries and missing data (T252).**
- Use the utility selected by the utility analysis. Its logarithmic mean supply and return temperature assumes constant heat capacity for sensible heat. An override can set the temperature for a whole unit or for each duty.
- Shaft work crosses the process boundary in full. Exported work counts as product and exported heat exergy as loss. Material outlets default to products and can be designated as losses. Efficiency is product exergy divided by incoming exergy.
- Physical exergy gives destruction when a nonreacting unit preserves the molar rate of each distinct composition. Plant totals can use that basis when boundary chemical exergy is missing and every unit meets the same condition. Missing terms leave affected results unavailable.

— proposed (ChatGPT, 23 Dec 2026)

**D172 · 2026-12-23 · Phone layout (T172).** Phones get their own bar, foot and tools instead of a squeezed ribbon, with the same views, actions and settings behind them. A tap selects a unit and offers its actions, because a finger has neither a double click nor a right button. Tablets keep the ribbon with larger targets. — accepted (maintainer, 23 Dec 2026)

**D173 · 2026-12-23 · Offline use with an own service worker (T173).** A short worker without a library keeps the app's files, Pyodide and the wheels. Pages come from the network first, so a new version shows at once; everything with a version or hash in its address comes from the device first. Wheels are pinned by full address, so PyPI's index is not asked. Compiled Python is kept under a hash of the engine's source, because the wheels hold only source text: a later start took 13 s instead of 20 s on the test machine. This uses about 80 MB on the device. — accepted

**D137 · 2026-12-23 · Break-even conventions (T249).** Yearly accounting break-even writes off the full fixed capital evenly over the operating life. The full-capacity margin of safety uses the same production basis as its threshold.
- Project fixed-capital sensitivity holds the salvage and depreciation residual shares constant alongside the debt share. At zero initial capital, the input salvage stays fixed and depreciation residual is zero.
- After tax the threshold is searched between zero and the input value first, then above it up to about a million times. If the NPV is zero throughout, the threshold is reported as indeterminate.

— proposed (ChatGPT, 23 Dec 2026)

**D139 · 2026-12-23 · Capital cost transfer with entered location factors (T246).**
- World Bank ICP compares broad construction and machinery price baskets across countries. The survey scope differs from installed process-plant costs. [World Bank ICP price survey methodology](https://www.worldbank.org/en/brief/2025/02/27/icp2021-methodology-p)
- Callers supply factors on a common reference basis. The engine applies the target/origin ratio to the total, or weights component ratios by the origin cost shares. Currency conversion uses the entered rate.
- Duty and freight each apply to the adjusted imported value before either charge. The factors and estimate must exclude charges added by the calculation.

— proposed (ChatGPT, 23 Dec 2026)

**D142 · 2026-12-23 · HAZOP worksheet scope and review completion (T264).** Use the OPD object kind with its ID so streams and units can share an ID. The template uses a small guide-word table with equipment-specific prompts, and the worksheet accepts any combination of the supported parameters and guide words.

- Review completion requires a nonempty flowsheet, coverage of every node, review details on reviewed and closed rows, and no findings. A reviewed row may have open actions. An action is overdue only when its due date precedes the supplied date.
- Keep `risk_rating` available for T265 and use worksheet row IDs for the link.

— proposed (ChatGPT, 23 Dec 2026)

**D160 · 2026-12-23 · Alarm limit and snapshot conventions (T267).** Compare entered values using explicit SI units and the exact converged result key. The flow unit selects the molar, mass, or volumetric flow result. An absent result is recorded as missing.

- Allow equality at the design edges and between the normal endpoints. At a supplied alarm threshold the alarm trips. Design and normal boundaries are inclusive, and a negative margin marks an excursion past its threshold.
- Check whether the alarm's reset point reaches the nearest normal boundary on the same side. Priorities use the organisation's own labels, and unassigned alarms are counted separately.

— proposed (ChatGPT, 23 Dec 2026)

**D143 · 2026-12-23 · HAZOP risk matrix conventions (T265).** The lists define increasing severity, likelihood, and class rank. Every severity row contains one class ID per likelihood, and any adjacent decrease invalidates the matrix.

- Count before and after ratings separately, with row IDs and indexes for missing stages and findings. Compare after ratings against the inclusive tolerance only when the caller supplies a class.
- Flag a higher after class or a worsening coordinate with no improving coordinate at the same class. Report tolerance exceedances independently of worksheet review completion.
- The illustrative 5 by 5 matrix groups the sums of ranks 1 through 5 into 2–4, 5–7, and 8–10. Each organisation supplies its own matrix for use.

— proposed (ChatGPT, 23 Dec 2026)

**D135 · 2026-12-23 · Conventions of tax and financing (T244).** The rules are generic and the user gives the tax rate; no country's law is built in.
- Depreciation starts with operation. At the end the plant is sold, and the salvage value less the book value is taxed. Land and working capital return at cost, without tax.
- Losses are carried forward without limit by default. They can also give a refund in the same year or be dropped.
- The loan is a share of the fixed capital and is drawn with the spending. Interest is paid in cash, also during construction, and is deductible.
- There is no inflation, so interest and discount rates are real rates.

— proposed (ChatGPT and Claude, 23 Dec 2026)

**D144 · 2026-12-23 · Broyden and Newton for recycle loops (T290).** Both solve g(x) − x = 0 on all tear variables at once, in variables scaled by their starting size, because flows, enthalpy flows and pressures differ by up to ten orders of magnitude.
- Broyden uses the "good" update of the inverse Jacobian, starting from −I, so its first step is plain substitution and nothing has to be computed in advance. A step without new information starts again from −I.
- Newton takes one substitution step first, then a forward-difference Jacobian (relative step 10⁻⁶): one extra pass through the loop per tear variable. A singular Jacobian or a failed pass gives a substitution step. Its cost is counted in passes, which the converged message now reports beside the iterations.
- Any accelerated step that would make a flow negative is replaced by substitution, as with Wegstein.
- Wegstein stays the default. On the three HDA example loops it needed 10–14 passes, Broyden 11–13, Newton 16–32 (4 iterations) and direct substitution 53–75 (`engine/scripts/compare_recycle_methods.py`, also in every CI run). Broyden and Newton are offered in the solution check for loops where Wegstein stalls on strongly coupled streams.

**D145 · 2026-12-23 · PC-SAFT and CPA as property packages (T188).** Both are Helmholtz-energy equations of state written in `association_eos.py` from the papers, used through a `thermo` phase so that flashes, columns, diagrams, regression and the phase envelope work unchanged.
- Parameters: PC-SAFT from feos (MIT or Apache-2.0; 914 components, 6825 pairs; Gross & Sadowski 2001 and 2002, Gross & Vrabec 2006, Rehner & Gross 2020, Esper et al. 2023 and others), CPA from Clapeyron.jl (MIT; 23 bonding substances, Kontogeorgis and co-workers). Generated by `scripts/build_saft_parameters.py` with the source of every value; licences in the file header.
- Published k_ij are kept as they are, also where PC-SAFT is known to be poor (hexane in water about four orders of magnitude too low, acetic acid without dimers in the vapour). The user guide and the property-method hints point to CPA for those systems instead of changing published values.
- CPA uses one cross-bonding volume (0.4) for water with ethers, ketones, esters and nitriles. It was chosen on the seven mixtures in `test_saft.py`, so those tests do not check it independently.
- Speed: example flowsheets take 0.1–7 s with CPA and up to about 20 s with PC-SAFT natively; the browser is slower. The suggestion rules never pick either method by themselves.

— Claude, 23 Dec 2026

**D200 · 2026-12-23 · Safety records live in the flowsheet file (T264, T265, T267, T270).** The document has an optional `safety` object with the HAZOP rows, the risk matrix, the alarm rows, the relief and tank requests and the notes of the report.
- It is excluded from the run input, like `layout` and `economics`, so writing a cause does not make the results out of date.
- The file schema fixes the parts, not the fields of a row. The rows are checked by `hazop.py` and `alarms.py`, which name what is wrong; a second copy of those rules in the schema would drift.
- The app checks the record in the engine after every change. Dates are compared with the local date of the user.
- The app never fills in causes, consequences, safeguards, ratings or limits. The matrix starts from the engine's rank-sum example and says so until the user changes it.
- Every view and the printed record state that this is a check of the record, not a safety assessment.

— Claude, 23 Dec 2026

**D201 · 2026-12-23 · Class check without a server (T320).** Several assignments and a class are handled with files in the instructor's browser; there are no accounts and nothing is uploaded (D011).
- An assignment set is a JSON file `opd-assignment-set` 0.1 {title, assignments[]} whose entries are ordinary assignment documents. Opening it opens one tab for each.
- A student file belongs to the assignment with the same salted targets. The file name stands for the student, so no names are asked for or stored.
- Only the open inputs are taken from the student file and solved in the instructor's copy. A changed locked input is reported but cannot help, and targets edited in the student file are not used.
- The marks are the same checks within tolerance that the student sees; D052's limit stays: this is not a secure exam tool.

— Claude, 23 Dec 2026

**D202 · 2026-12-23 · P&ID mode (T271, T272).** The flowsheet view switches between PFD and P&ID; both draw the same document, so there is no second drawing to keep in step.
- Instruments and valves are stored in an optional `pid` block. Each belongs to a unit or a stream by its id and goes when that is deleted. The solver never reads the block, and a change in it does not make results stale.
- A tag is the measured variable, the function and the loop number (ISA-5.1 letters), so it cannot disagree with the symbol. Tags are unique; a control valve added from its controller takes the loop's number.
- Bubbles show the place (field, control room, behind the panel) and the shared display. Signals are drawn dashed, with no distinction between electric and pneumatic. All symbols are our own drawings.
- The value beside an instrument on a stream is the solved temperature, pressure or molar flow. Level and composition, and instruments on units, show no value.
- This is a teaching drawing without line numbers, pipe classes or interlocks; the panel says it is not for construction.

— Claude, 23 Dec 2026

**D203 · 2026-12-23 · Drawing files (T280).** The SVG figure of the report is the only source; PNG and DXF are made from it, so the three files cannot differ.
- The figure now routes pipes, valves and instruments with the same functions as the canvas. The report itself keeps the PFD.
- DXF is written as release R12 by our own short converter instead of a library: every CAD program reads R12, and the needed libraries would add weight for a few entity types. Curves become short straight pieces, fills are left out, and lines behind paper-coloured tags and bubbles are cut.
- Layers are PIPES, EQUIPMENT, INSTRUMENTS and TEXT. Units are the pixels of the drawing; a flowsheet has no scale.
- Values beside instruments are written only with current results. A PNG is four times the drawing size, at most 8000 pixels.

— Claude, 23 Dec 2026

**D207 · 2026-12-24 · The materials schedule is saved with the safety records (T284).** The rows are in `safety.materials`, beside the chemical records, so a new tag of a unit reaches them and undo works. A row is sent to the engine once it has a material and its three numbers; until then it is marked incomplete. The numbers start empty, not at the operating values, because a design value is a choice of the user.

**D206 · 2026-12-24 · Layers and notes belong to the flowsheet file (T277, T278).** They are saved in an optional block `drawing`, beside `pid`, so a shared file looks the same for everyone and undo works. The engine ignores the block, and a change to it does not make results old.
- Four fixed layers: equipment, pipes, instruments, notes. Own layers can follow when someone needs them.
- A hidden layer is left out of the report and the SVG, PNG and DXF files too, so that what is shown is what is printed.
- A dimension line carries text that the user writes. Nothing is measured, because a flowsheet is not to scale.
- A callout whose unit or stream is deleted becomes a plain note, so its text is not lost.

**D205 · 2026-12-24 · Chemical safety records belong to the flowsheet file (T261–T263).** Safety data sheets, GHS classes and pairs of components are saved under `safety.chemicals`, next to the HAZOP and alarm records, so they travel with the file and undo works.
- Sheets and classes refer to a chemical by CAS number, pairs by component ID.
- The app ships no classification and no compatibility data, and never opens or reads a sheet.
- An incomplete record is marked and not sent to the engine, because one wrong record would stop the whole check.
- A pair counts as reviewed only with a name and a date.

— Claude, 24 Dec 2026

**D204 · 2026-12-24 · One module each for water targets and green metrics (T256, T259).** Both existed twice after two sessions worked at the same time. `water.py` (D161) and `green_metrics.py` (D158) stay; `water_pinch.py` (D213) and `green.py` are deleted, and the two screens use the ones that stay.
- Water targets now also take fixed sources, fixed sinks and a regeneration. Both modules reproduce the first example of Wang and Smith (90 t/h against 112.5 t/h, pinch 100 ppm).
- Fresh water dirtier than an inlet limit has no reuse target now, where the old module gave one with a warning. The screen says so before the calculation.
- Green metrics gain the reaction mass efficiency, the carbon efficiency and the fates aqueous waste and left out.
- Counting only one component of a product stream as product is carried over from `green.py`: the rest of the stream is then waste.

— Claude, 24 Dec 2026

**D146 · 2026-12-23 · Pipe lines: data, fittings and two-phase flow (T302, T303, T204, T206).** One module, `piping.py`, serves the *Pipe* unit and the Pipe line tool of the Analysis view.
- Data come through `fluids` (MIT) with the originals named: steel pipe sizes of ASME B36.10M-2004 and B36.19M-2004, roughness of Idel'chik's handbook (117 surfaces), fittings of Hooper's 2-K and Darby's 3-K tables. Plastic pipe tables of `fluids` are left out until someone needs them.
- The line is marched in segments at constant enthalpy, with properties at the middle of each segment. A liquid that stays liquid needs one segment, so the earlier results of the *Pipe* unit do not change; a gas, a two-phase flow or a liquid that flashes uses 20.
- Two-phase flow uses Beggs and Brill by default, because it covers inclined lines and gives the static part itself; four other correlations of `fluids` can be chosen. The flow regime is the Taitel–Dukler map, reported for the inlet only.
- Fittings, entrance and exit losses use the inlet density and velocity, in two-phase flow the homogeneous mixture. A line whose pressure would fall to zero is stopped with an error instead of being extrapolated; choked flow is not modelled.
- API RP 14E's erosional velocity with C = 100 is a warning, not a limit.

— Claude, 23 Dec 2026

**D165 · 2026-12-23 · Build equipment traces from solver inputs and results (T312).** The reference adapter hands off exact SI quantities with `_TRACE` and builds each new equipment trace once after convergence, including in recycle flowsheets. Builders use the existing step, reference and table format. A builder exception or non-finite quantity discards that trace. Reactor energy summaries use formation enthalpies. The rigorous column reports converged stages and overall duties. — proposed (ChatGPT, 23 Dec 2026)

**D147 · 2026-12-23 · Pump curves and the operating point (T200, T201).** The Pump and system curve tool of the Analysis view takes a pump curve that the user enters or reads from a CSV file; no curves of real pumps are shipped until an open source for them is found (T300).
- Head, efficiency and NPSH required are interpolated with monotone cubic Hermite splines (Fritsch and Carlson 1980): the curve passes through every point and a falling curve does not wiggle. Nothing is extrapolated beyond the points, so a system that the curve cannot reach gives no operating point instead of a guessed one.
- Speed changes follow the affinity laws (Q ∝ n, H and NPSHr ∝ n², efficiency unchanged).
- The system curve is static head, the pressure difference of the two vessels and the friction of one discharge line (single-phase Darcy–Weisbach, `piping.py`). All crossings are searched; with more than one, the one at the highest flow is reported with a warning.
- NPSH available uses the bubble-point pressure of the stream as its vapour pressure. NPSHa below NPSHr is an error; a margin below 10 % or 0.6 m is a warning.

— Claude, 23 Dec 2026

**D148 · 2026-12-23 · Pipe networks and the economic diameter (T205, T207).** Two tools of the Analysis view for the liquid of a solved stream, taken as incompressible and isothermal.
- Networks are solved by the global gradient algorithm of Todini and Pilati (1988), Newton's method on pipe flows and free-node heads together, with the Colebrook friction factor and 2-K/3-K fittings at the current flow; the Jacobian treats f and K as constant, as in the original method. Nodes have an elevation and either a fixed pressure or a flow that leaves the network; a node that cannot reach a fixed pressure is an error. Pumps and valves inside the network are left for later.
- The economic diameter compares every steel size of one schedule: pumping energy plus the installed pipe cost C_ref·(D/D_ref)ⁿ annualized with the capital recovery factor. No cost values are built in, because they depend on material, place and year; the user enters them. If the cheapest size is at the end of the schedule, a warning says that the optimum may lie outside.

**D149 · 2026-12-23 · Taxes, loan and minimum selling price in the Cash flow tool (T243, T244, T248).** The engine functions `depreciation`, `after_tax` and `minimum_price` (D-entries of the economics work) reach the app through the existing Cash flow tool, not through new tools, because they share every input of the cash flow table.
- `runtime.cash_flow` takes two optional parts: `taxes` (the fields of `after_tax`) and `selling_price` (quantity, unit, other revenue, target rate and view). The answer adds `after_tax`, `depreciation` and `minimum_price`; an error in either part makes the whole answer an error, so the app never shows a table that ignores what was entered.
- The minimum price ignores the annual revenue and the discount rate of the table: it uses the target rate, and for the after-tax views the same taxes and loan. The equity discount rate is not part of it.
- MACRS offers only the six IRS lives and no residual value; declining balance shows its factor. A loan appears only when a debt share is entered.

**D150 · 2026-12-23 · Exergy analysis tool (T251, T252).** The stream exergy and exergy balance of `exergy.py` reach the app as one tool in the Utilities and cost group.
- `runtime.exergy` runs the balance and the stream exergy in one call and returns them under `exergy`, so the names `units`, `streams` and `totals` of other tools keep their meaning. The per-component chemical values stay in the engine; the app shows physical, chemical and total exergy per stream.
- The tool sends the environment (T₀, P₀, relative humidity), the utility approach, the fate of each outlet and only the boundary temperatures that were entered; every other duty uses the utility that the Utilities tool would choose.
- Units are listed by destroyed exergy, largest first, with their share of the total, because that is the question the analysis answers.

**D151 · 2026-12-23 · Plate heat exchanger (T209).** A tool of the Analysis view, not a flowsheet unit: it sizes a gasketed chevron-plate exchanger for a solved two-stream `heat_exchanger`, so the flowsheet keeps one exchanger model and the plate design can be compared with the shell-and-tube one.
- Martin (1996, 1999 form) for friction and heat transfer as coded in `fluids` and `ht`; ports cost 1.4 velocity heads; one pass, counter-current, channels split as evenly as possible.
- Sizing takes the fewest plates for which U·A reaches the zoned UA of the solved heat curves and both pressure drops stay under a limit (100 kPa by default). Without the limit the duty alone gives a few plates at absurd velocities and pressure drops.
- Phase change on either side is refused rather than treated with single-phase correlations. Warnings outside Re 200–10 000 (Martin's data) and channel velocities 0.1–1 m/s.
- Issue codes carry the side in their name (`…_hot`, `…_cold`) because issue parameters are shown untranslated.

**D152 · 2026-12-23 · Cooling tower (T216).** A stand-alone tool of the Analysis view for a counter-flow wet tower, because a tower serves many cooling-water users and needs no stream of the flowsheet.
- Moist air from ASHRAE Fundamentals ch. 1 (humidity ratio, enthalpy, wet-bulb relation) with IAPWS-IF97 saturation pressure, without the enhancement factor (0.4 % on the humidity at 20 °C).
- Merkel's method with constant c_p = 4.186 kJ/(kg·K), integrated by Simpson's rule on 200 intervals rather than CTI's four Chebyshev points, which are kept as a test.
- The air flow is given as a multiple of the least air (default 1.3, where the operating line touches the saturation curve) or as L/G.
- The air leaves saturated; evaporation is the gain in humidity. Blowdown E/(C − 1) − D is never negative and warns when drift alone is enough. An approach below 2.8 K (5 °F) warns.

**D153 · 2026-12-23 · Preliminary pressure vessel sizing (T218).** A stand-alone Analysis tool for a cylindrical vessel under internal pressure by ASME VIII Division 1: shell UG-27, heads UG-32 (2:1 ellipsoidal, ASME flanged and dished, hemispherical), minimum UG-16, hydrostatic test UG-99.
- The allowable stress is entered, not looked up: ASME II-D values belong to the code and the material data of T306 are not there yet. The help names one common value as an example.
- The corrosion allowance enlarges the radius in the formulas and is added to the thickness; plates are rounded up to a step (1 mm by default); the allowed working pressure comes from the rounded thickness by inverting the same formulas.
- Pressures above the thin-wall limits (0.385 SE, 0.665 SE for hemispheres) and vacuum are refused, not approximated. Every answer carries the sentence that a qualified engineer must review it; that is the "independent review" of the task, together with tests that check the formulas by hand and by inversion.

**D155 · 2026-12-23 · Control extensions of the dynamic flowsheet (T232–T238, part of T239).** The dynamic flowsheet of T159F2 keeps one controller model and grows optional parts instead of new controller types:
- Sensor (T236): dead time in whole steps, then a first-order filter; the controller sees the filtered, delayed value. Actuator (T235): a first-order lag and a rate limit between the controller's command and the input.
- Feedforward (T233): u += K_ff (d − d₀), added before the limits so anti-windup still holds. Cascade (T232): an outer PI loop with its own limits sets the inner setpoint; the inner loop then has no setpoint of its own.
- Split range (T234): the controller output becomes a signal from 0 to 1 and each input follows it linearly over its own share. The starting signal is the one that reproduces the starting inputs; inputs that match no single signal are refused.
- Ramps (T237): an input moves linearly, and the step integration stays exact because the inflow slope is taken from the end of each step and recomputed where a ramp ends.
- Response measures (T238): largest change, integral of the absolute error (from the setpoint where the result is controlled, otherwise from the end value), overshoot past the end value and settling within 2 % of the change after the last change ends.
- T239: the curves can be saved as CSV; live plotting during the run is left open because the worker answers only at the end.

**D157 · 2026-12-23 · Sieve tray layout (T211).** The tray answer of the hydraulics tool now gives the layout of one tray, after Sinnott, *Chemical Engineering Design*, ch. 11:
- Segmental downcomers of the chosen share of the section. The weir is the chord of that segment, (θ − sin θ)/2π = A_d/A_c, and the downcomer width is the segment's height, (D/2)(1 − cos θ/2).
- Active area A_c − 2A_d; a calming zone (default 50 mm) along each weir is not perforated. Holes sit on a triangular pitch, A_h/A_p = 0.907 (d_h/l_p)²; a pitch outside 2.5–5 hole diameters is a warning.
- Downcomer residence time A_d h_bc ρ_L / L_w, with h_bc the clear liquid backup of each stage; below 3 s is a warning.
- Hole count from the hole area and diameter, rounded down. Liquid load is the largest liquid volume flow per metre of weir.

— Claude, 23 Dec 2026

**D158 · 2026-12-23 · Green metrics (T259).** A new tool in the costs group, after `green.py`:
- Boundary: the flowsheet, gate to gate. Feeds are input; each outlet is product, waste or recycled (default waste, so a product has to be chosen). Recycled leaves the drawing and is neither product nor waste.
- E-factor (Sheldon 2007) is waste over product; the complete figure counts water, the simple one leaves it out (Roschangar, Sheldon and Senanayake 2015). Solvents are not told apart from other waste.
- PMI (ACS GCI Pharmaceutical Roundtable) is input over product, with and without water.
- With a product component, only that component of a product stream is product; the rest is waste.
- Atom economy (Trost 1991) of each product of every reaction written in a reactor's options; a reaction that does not balance in mass is a warning. An open mass balance at the boundary is a warning too.

— Claude, 23 Dec 2026

**D210 · 2026-12-23 · Bell–Delaware details and tube vibration (T208).** A shell-and-tube tool in the Analysis view (`shell_tube.py`), separate from the flowsheet unit:
- Leakage, bypass and window geometry from the shell, tube and baffle dimensions by Taborek's equations (HEDH §3.3.5). Defaults: shell–baffle clearance from TEMA RCB-4.3 and tube–baffle hole clearance from TEMA RCB-4.2 (both through `ht`), shell–bundle clearance 15 mm (fixed tubesheet).
- Heat transfer: Žukauskas ideal bank with J_c, J_l, J_b, J_r from `ht` (Bell's charts), equal baffle spacing. Pressure drop: Žukauskas ideal bank, Taborek's R_l and R_b, window and end zones; nozzles excluded.
- Vibration screening: pinned spans of one and two baffle spacings, hydrodynamic mass after Blevins, Connors' criterion (K = 3.0, damping ratio 1 % by default) with a warning above half the critical velocity, vortex shedding (St = 0.2) within 20 % of the natural frequency, and TEMA's maximum unsupported span. Gas acoustic resonance is not checked.
- The tool lists the values of the flowsheet exchanger's `bell` block, so the unit itself does not change.

— Claude, 23 Dec 2026

**D211 · 2026-12-23 · Vacuum systems (T215).** A Vacuum system tool in the Analysis view (`vacuum.py`):
- Air leakage by the four estimates in `fluids` (HEI 2633, Seider, Ryans and Croll, Coker after Worthington), all shown because they differ widely; the chosen one sets the load. Seider's first constant reads 0.0298 in the printed equation and 0.0289 in `fluids`' code; the code is used.
- Process gas is added; the gas can leave saturated with water at the suction temperature (IAPWS-95, Dalton's law).
- Pump-down at a constant speed with the air leak throughput, t = (V/S) ln((P0 − Q/S)/(P − Q/S)) (O'Hanlon); a warning when the speed cannot hold the pressure.
- Liquid jet pumps by the one-dimensional model of `fluids` (Karassik; ESDU 85032).
- Steam jet ejectors are not modelled: their motive steam needs vendor or HEI performance data, which are not open.

— Claude, 23 Dec 2026

**D212 · 2026-12-23 · Data reconciliation (T292).** A Data reconciliation tool in the Reliability group (`reconcile.py`):
- Variables are stream mass flows and the heat plus work each unit takes in. Every unit other than feeds and products gives a mass balance and, optionally, an energy balance with each stream's enthalpy per kg held at the last run, which keeps the problem linear. A unit with neither duty nor power in the run is adiabatic.
- Weighted least squares with unmeasured variables by Crowe's projection; reconciled values, their standard deviations, the global χ² test and the measurement test (Narasimhan and Jordache, 2000). Redundancy of measurements and observability of unmeasured variables are reported.
- Component balances and nonlinear (bilinear) reconciliation are not done.

— Claude, 23 Dec 2026

**D213 · 2026-12-23 · Water pinch (T256).** A Water pinch tool in the costs group (`water_pinch.py`): the limiting composite curve of Wang and Smith (1994) for fixed-load operations with one contaminant. The fresh water target is the largest cumulative load over (C − C_w) at the curve's concentrations, which also gives the pinch; waste water equals fresh water with no losses. The tool starts from their first example (90 t/h against 112.5 t/h, pinch 100 ppm), which the tests reproduce. Inputs are in kg/h and ppm on screen and SI in the engine. Regeneration, several contaminants and fixed-flow operations (water cascade analysis) are left for later.

— Claude, 23 Dec 2026

**D214 · 2026-12-23 · Binary diffusion coefficients (T198).** A Diffusion coefficients tool in the Mixture group (`diffusion.py`), from correlations only (measured data are T309):
- Gas: Fuller with the diffusion volumes already used for rate-based packing, and Chapman–Enskog with Neufeld's collision integral; Lennard-Jones parameters from Poling's table B-1 when listed (the other set in `chemicals`, Magalhães et al., gives very different values for CO2 and water and is not used), else from the critical point (Bird, Stewart and Lightfoot).
- Liquid: Wilke–Chang at infinite dilution both ways and Vignes' mean at the chosen fraction, with the pure solvent's viscosity at T; no liquid values above a critical temperature.
- Each method is shown with its range; warnings above 10 bar, for viscous solvents and outside the liquid range.
- Tests compare the gas values with measured air–water and CO2–N2 coefficients at 298 K (Cussler).

— Claude, 23 Dec 2026

**D215 · 2026-12-23 · Catalyst decay and replacement (T223, T229).** A Catalyst life tool in the Batch group (`catalyst.py`):
- Separable decay da/dt = −k_d aⁿ with closed forms for every order (Levenspiel ch. 21, Fogler ch. 10); k_d given directly or in Arrhenius form.
- Effect on the reactor: a first-order reaction in plug flow, X = 1 − exp(−a Da). The reactors of the flowsheet are not changed: activity is a property of the time on stream, which a steady-state run does not have.
- Replacement: the cycle that maximises the renewal-reward gain per unit time, [v F ∫X dt − C_cat − C_stop]/(t_c + t_s), bounded by the life to a minimum conversion when one is given.

**D154 · 2026-12-23 · Equipment datasheets (T219).** A print-ready page per unit, built in the browser from the last run like the report (D053), so it needs no engine work and always shows the numbers the user saw.
- Content: identification, operating conditions of every connected stream, entered specifications, calculated values, options (SI, as stored), basis and assumptions, and an empty revision block. Units are those of the current unit set and every number carries its unit.
- The assumptions are stated rather than hidden: steady state with the engine version, the property method, and that no design margin is added. The unit's own messages are listed with them.
- Only PDF through the print dialog for now; a Word file can follow the report's `docx` path if users ask for it.

**D156 · 2026-12-23 · Equipment and line lists (T281, T282).** Two sections of the Results view under a new Documents group, built in the browser from the last run.
- Operating values: for a unit, the lowest and highest temperature and the highest pressure of the streams around it, plus its duties (each one named, never added up) and power; for a line, the state of its stream.
- Design values: gauge pressure (1 + margin) × operating, but at least a fixed margin above it (10 % and 1 bar by default, in the range that design texts such as Sinnott's give), and temperature plus a margin (25 K). A vacuum is counted as zero gauge pressure. The margins are inputs, because they belong to company rules and the vessel code, not to the simulator.
- Lines are the streams; their pipe sizes come in when the line list is linked to pipe sizing (T302–T204 tools work on one line at a time).

— Claude, 23 Dec 2026

**D159 · 2026-12-23 · Equipment tags are unit ids (T273).** The tag of a unit is its id; no second name is stored.
- Renaming gives new ids all at once, so tags can be swapped. Stream ends, drawing positions, costed units and `{kind: "unit", id}` references in the study, safety (HAZOP nodes, alarm rows) and assignment blocks follow; stored results are dropped because they name the old ids.
- A tag must match the format's id pattern and be unique; in an assignment tags are locked.
- Renumbering: a prefix per unit type (the catalogue's by default), separator, first number and zero padding. Units are numbered per prefix in drawing order (rows of 80 px, then left to right) or in file order. Kept types (feeds and products by default) are untouched and their tags are skipped.
- The tool is in the Analysis view (Equipment group); a single unit is renamed from its properties.

— Claude, 23 Dec 2026

**D163 · 2026-12-23 · Waste analytical and reporting conventions (T268).** Use the solved bulk volume at stream conditions for concentrations and the caller's operating time for annual quantities. Compare caller-supplied maxima and retain the supplied waste type and classification text.

- Balance theoretical oxygen demand to CO2, H2O and NH3 for CHON organics. Use a formula-based organic carbon screen with caller overrides. Name missing formulas, ambiguous classifications and unavailable results.
- Report the mass-weighted higher heating value when the engine's component data cover the stream.

— proposed (ChatGPT, 23 Dec 2026)

**D164 · 2026-12-23 · Emissions inventory scope and factor bases (T269).** Vents and water outlets release their solved composition. Burned outlets assign carbon to CO2, hydrogen to water and sulfur to SO2. Use the same physical stream CO2 calculation as footprint and include the utility module's annual CO2 with any generation credits.

- User factors are additive. Each names its source reference and specifies a release rate or a factor per kilogram of stream throughput. Keep calculable releases in the totals and flag missing contributions.

— proposed (ChatGPT, 23 Dec 2026)

**D166 · 2026-12-23 · SDS revision identity and age (T261).** The caller supplies the reference date and age limit in calendar days. A sheet at the age limit is current for this report. The duplicate check uses CAS, supplier, product, language, jurisdiction, revision date and version. The link is metadata, so two links for the same revision are duplicates.

— proposed (ChatGPT, 23 Dec 2026)

**D167 · 2026-12-23 · GHS comparisons by jurisdiction (T262).** The module validates hazard statement and pictogram identifiers against the cited UN GHS and EU CLP references. Each jurisdiction keeps its entered records and sources. Differences are reported by hazard class. Combined statements are compared as their individual codes, and missing classes are flagged as differences in coverage. Classification records come from the caller.

— proposed (ChatGPT, 23 Dec 2026)

**D168 · 2026-12-23 · Compatibility evidence and review (T263).** Each distinct component pair appears in both orientations. Direct and group evidence is displayed together. Contradictory results are flagged without resolving the outcome. An outcome requires agreeing evidence with at least one reviewed record. Scoped checks use known positive mole fractions and report streams whose composition is missing.

— proposed (ChatGPT, 23 Dec 2026)

**D161 · 2026-12-23 · Water targeting assumptions (T256).**
- Use constant aqueous mass flows and a single contaminant. Fixed-flow sinks take water out of the balance. The once-through comparison feeds each demand separately with fresh water and discards the fixed sources.
- Regeneration minimizes fresh flow first and treated flow second. In the fixed-flow cascade, treatment draws from declared sources. With fixed loads, regeneration uses a common pool and assumes unrestricted blending and zero reject-water flow.

— proposed (ChatGPT, 23 Dec 2026)

**D171 · 2026-12-24 · Impeller data and motor output ratings (T214).**
- Use entered impeller power numbers or laminar constants. When both apply, use the entered Reynolds cutoff. Add impeller shaft loads, correct the design load for gearbox efficiency and reserve, and select the smallest entered mechanical motor rating that meets it. Report electrical demand separately using motor efficiency.

— proposed (ChatGPT, 24 Dec 2026)

**D181 · 2026-12-24 · Eley-Rideal rate constants and basis units (T222).**
- Fold the numerator adsorption contribution into the apparent Arrhenius constants. Hold these constants fixed for the power-law limit as denominator adsorption goes to zero. Competitive adsorption terms are linear in the chosen basis and optional unit labels are checked against its SI dimensions.

— proposed (ChatGPT, 24 Dec 2026)

**D175 · 2026-12-24 · Packed-bed properties and pellet effectiveness (T224).**
- Use constant entered mixture viscosity and molar heat capacity, with ideal-gas volumetric flow or constant-density liquid flow. Integrate normalized squared gas pressure to detect zero pressure. Use the analytical spherical factor only for the irreversible first-order concentration case with one consumed species; use a supplied factor for other rate laws.

— proposed (ChatGPT, 24 Dec 2026)

**D162 · 2026-12-23 · Material efficiency boundary and water accounting (T259).**
- Use selected feed streams and outlet fates to define the material boundary. The water-inclusive E-factor counts water fates and waste streams. The water-excluding E-factor also deducts water from mixed waste. Gross PMI includes all feed mass, so recovered outlets and the signed balance residual reconcile it with the water-inclusive E-factor.
- Report reaction mass efficiency for a single reaction when its designated product is absent from the feeds. Carbon efficiency uses carbon in the product outlets and all selected feeds.

— proposed (ChatGPT, 23 Dec 2026)

**D169 · 2026-12-23 · Fixed header states for steam networks and dispatch (T254, T255).** Header enthalpies come from IF97, with dry saturation available by pressure alone. A spray-equipped delivery uses an adiabatic water balance to reach the receiving state when the inlet enthalpy is higher. The model checks mass and energy at each header and reports incompatible state specifications.
- The deaerator uses a specified liquid outlet state. An entered fixed heat duty or direct injection from a selected header supplies heating. The feed, return and makeup balances stay linear. Liquid pumping work and line losses are neglected.
- HiGHS solves the dispatch over separate purchase and sale regions of grid exchange. This prices net power without simultaneous buying and selling, even when the sale price exceeds the purchase price.

— proposed (ChatGPT, 23 Dec 2026)

**D220 · 2026-12-23 · Finished work goes to the site without a further approval (T322).** The maintainer asked for this, with a skill that agents follow. It replaces the human approval of each merge in AGENTS.md §4 and the separate approval of visual changes.
- The site was already published on every merge. What was done by hand was joining `DECISIONS.md` and `PROGRESS.md`, deciding whether a pull request may merge, and checking that the site was built. `.claude/skills/ship-to-site/ship.py` does these three the same way for every agent.
- A pull request merges only with all checks green. If `main` changed code in the same top folder (`web`, `engine`, …) since the last sync, it is synced and tested again first, so that two green pull requests do not break `main` together; changes in different folders do not wait for each other.
- The agent that did the work merges it. A bot that merges by itself was not added: it would need write access for a workflow, and conflicts need an agent anyway.
- The web tests now also run in pull requests that change the engine or the examples, because the site contains both.
- Screenshots of visual changes are posted after the merge. A change that is not wanted is reverted.

— Claude, 23 Dec 2026

**D240 · 2026-12-24 · Compressor maps (T202, T203).** A Compressor map tool in the Equipment group (`compressor_map.py`), beside the pump curve and with the same way of entering points:
- Speed lines of inlet flow, polytropic head and polytropic efficiency. The first and last point of a line are its surge and choke limits, so no separate limit curves are asked for.
- Corrected flow and speed for another inlet gas at equal machine Mach number, s = √(ZRT/M ratio); the isentropic exponents are taken as equal, and the tool says so.
- Between two lines, head/N² and efficiency are interpolated at equal relative distance between surge and choke. This meets fan-law lines exactly. Nothing is extrapolated: outside the speeds or beyond choke there is no result.
- Below surge the machine is shown at the surge limit with the recycle it needs, taken as cooled to the inlet state.
- The discharge state follows the real-gas polytropic path of the polytropic compressor unit; the tests hold the two together.

**D241 · 2026-12-24 · Plant data pilot (T321).** A Plant data tool in the Reliability group (`plant_data.py`) that reads a file and compares it with the last run. It never writes to the document and contacts no plant system.
- A stamp with its own offset keeps it. The others take one fixed UTC offset that the user picks, not a named time zone: Pyodide has no time-zone database, and a named zone would still leave the repeated hour of autumn open. Records that step back in time are reported.
- Dates with slashes are never guessed: the order comes from a day above 12 or from the user.
- Averages are time-weighted, linear or held; intervals above five times the median are gaps, and the covered share is shown.
- A tag is not steady when its least-squares slope is significant (t test, 99 %) and the change over the window exceeds the scatter. Both are asked for, because long records make tiny slopes significant.
- Plant and model agree within twice the scatter of the readings; meter bias is not known here.

**D176 · 2026-12-24 · Interval transshipment for pinch synthesis (T253).** Port the T120 extraction and cascade from TypeScript. Use the LP for minimum utilities and the MILP for minimum stream pairs in each pinch region under a shared search budget. Accept a feasible incumbent at the limit, or the utility LP if needed, and report proof status and available lower bounds. Try a bounded series and constant-CP parallel layout first, optionally staging one pair in a small network. Fall back to interval banks and merge compatible neighbours. The independent audit checks approaches, stream heat capacities, duties and utilities. Report the realized count alongside the pair count and the connected-network N - 1 benchmark.

— proposed (ChatGPT, 24 Dec 2026)

**D177 · 2026-12-24 · Signed Sankey energy links and node balances (T260).** Recalculate from solved stream and unit results using T146 conventions. Retain the sign of stream enthalpy on the material path and direct utilities according to transfer direction. Use the native IF97 reference for steam. Scale residuals by the larger sum of absolute rates on either side of a node. Report a reacting component's net production because independent closure needs a separate reaction source term.

**D182 · 2026-12-24 · Kinetic estimation in concentration space (T293).**
- Integrate a single reaction extent for constant-volume batch or constant-volumetric-flow plug flow. Centre the fitted Arrhenius rate at the reciprocal mean inverse temperature, then transform the covariance to the reported parameters. Use a rank check before reporting marginal Student-t intervals.
- Assume ideal gas for partial pressures and equilibrium activities. Use declared equilibrium correlations and fixed reverse and adsorption parameters.

— proposed (ChatGPT, 24 Dec 2026)

**D183 · 2026-12-24 · Pareto front from solved Study trials (T294).**
- Use single-objective solves to scale augmented Tchebycheff scalarisations. Retain feasible non-dominated trials and define the knee as the point nearest the ideal in objective coordinates scaled by the sampled ideal-to-nadir ranges.
- Count adapter calls across all scalarisations, including Adjust work and failed calls. Reuse identical adapter inputs.

— proposed (ChatGPT, 24 Dec 2026)

**D184 · 2026-12-24 · Deterministic reference-engine study batches (T295).**
- Use spawn and pass seeds in the case. Omit optional wall-clock result timestamps from batch output so equivalent serial and parallel runs compare identically.
- Retry outstanding cases in fresh individual processes after a pool crash. Fall back to serial execution when the platform cannot start a pool.

**D189 · 2026-12-24 · Homogeneous GERG-2008 density roots (T190).**
- Use bracketed density inversion on the mechanically stable outer branches and compare their Gibbs energies at the overall composition. Report the density branch and flag near-equal Gibbs energies as possible coexistence.
- Mixture phase stability and phase splits require a flash with different phase compositions. The properties API reports that limitation with each calculated state.

**D185 · 2026-12-24 · PRSV saturation and fitting (T189).**
- Use the engine's critical data and PR binary parameters, with an optional symmetric matrix override for the comparison. Require each kappa1 from the caller and retain its correction above a reduced temperature of 0.7, as in thermo's default.
- Fit against entered log vapour pressures and report the linearized standard error from the residual variance and the sensitivity to kappa1.

— proposed (ChatGPT, 24 Dec 2026)

**D186 · 2026-12-24 · Quality continuation and critical locus (T196).**
- Trace specified molar quality from a pressure flash with a variable-specification corrector. Record the last verified point and stop near critical coalescence.
- Solve the Heidemann–Khalil conditions at fixed total volume using EOS fugacity derivatives and seed the composition sweep from both pure ends. Split the locus at failed roots and large jumps.

— proposed (ChatGPT, 24 Dec 2026)

**D242 · 2026-12-24 · Price records and index series (T245, T247).** A Prices and cost indexes tool in the costs group (`price_records.py`).
- Every record has a currency, a date (year, month or day) and a source; missing sources are listed, not refused.
- A price is exchanged at the rate of its own date, then escalated with the index in the currency of the result. Escalating first and exchanging at the target date is another convention with another answer, so both factors are shown.
- A series is read as the value of the same period, else the mean of the values inside it, else a line between neighbouring periods. It is never extrapolated.
- No index or price data are shipped: CEPCI is licensed. The user enters the values and the name of the index.
- Records are saved in their own file (`opd-price-records`), matched by stream name, so no change of the flowsheet format was needed while the drawing work changes it.

**D188 · 2026-12-24 · Molecular solid-liquid equilibrium (T194).**
- Use a pure subcooled-liquid standard state and bracket the log-activity equality for separate pure solids. Use the document's excess-Gibbs model when requested.
- Accept a constant liquid-minus-solid heat capacity difference. Omitting it neglects the correction. Report fusion temperature and enthalpy provenance independently.

— proposed (ChatGPT, 24 Dec 2026)

**D243 · 2026-12-24 · Linear systems and derivatives for the solvers (T287, T288).** No new dependency.
- `linear_systems.py` uses SuperLU of SciPy, which Pyodide already ships, with a dense LU for small systems. The rows and columns are scaled. A singular system is not solved approximately: the equations and unknowns that cannot be matched, or that lose rank, are named.
- `scripts/benchmark_linear_systems.py` measures both on block tridiagonal systems like those of a column. Sparse is faster from about 100 unknowns; at 1920 unknowns it took 6 ms against 67 ms on the machine used.
- `autodiff.py` is forward mode with sparse gradients: engineering equations have few variables each, and forward mode needs no graph. Every derivative can be checked against differences with `check`.
- CasADi or JAX were not taken: neither runs in Pyodide without its own build.

**D178 · 2026-12-24 · Bubbling-bed phase and weight balances (T225).**
- Use the Kunii–Levenspiel exchange closure with caller-supplied bubble diameter and parallel bubble and emulsion plug flows. Use Ergun at the entered minimum voidage and isolated-sphere terminal velocity as the model ceiling.
- Assume all solids are catalytic and confined to the emulsion. Report pressure drop from buoyant bed weight above the gas hydrostatic head.

— proposed (ChatGPT, 24 Dec 2026)

**D198 · 2026-12-24 · Tracer diffusion in helium (T309).** Use the original NBS chromatographic measurements at the authors' reference pressure. Keep the reported confidence half-width and identify the concentration as tracer because a numerical fraction was unavailable. Compare each measured state with the gas methods already in the engine and average signed relative deviations by method.

— proposed (ChatGPT, 24 Dec 2026)

**D179 · 2026-12-24 · Trickle-bed transfer and catalyst wetting (T226).**
- Use constant phase flows with dilute Henry-law transfer and an effective first-order surface sink. Wetting scales the liquid-solid coefficient and catalyst rate. Effectiveness scales only the catalyst rate.
- Report local series resistance shares on the liquid concentration basis. The flowing liquid may carry reactant between axial positions.

— proposed (ChatGPT, 24 Dec 2026)

**D196 · 2026-12-24 · Reversible esterification kinetics by catalyst mass (T297, T220).** The pilot uses Banchero and Gozzelino's Amberlyst-15 fit for lauric acid and methanol. Both directions retain their catalyst mass basis. The catalog records unreported bounds as null and withholds reactor export outside the published temperature interval.

— proposed (ChatGPT, 24 Dec 2026)

**D197 · 2026-12-24 · Fouling resistance at measured conditions (T304).** The first entry is Peng, Xu and Liang's untreated control, at its reported inlet temperature and calculated clean-bore velocity. The procedure and uncertainty analysis both give the flow rate in cubic metres per hour, which takes precedence over the unit printed in Table 1. The measurement is returned at off-condition queries for reference, with a warning and no applicable SI value.

**D193 · 2026-12-24 · Aqueous electrolyte NRTL reference and mixing (T197).**
- Use charge-weighted local cells and zero salt–salt energies. Average water-cell pair contributions by both charge fractions and ion cells by the counterion charge fractions. Subtract the first-order local contribution along each fixed-composition dilution path, then differentiate the entire excess Gibbs energy to preserve Gibbs–Duhem along changing salt ratios.
- Supply water-pair defaults from Chen and Evans (1986), Table 1, only at 298.15 K. The caller supplies every other water-pair interaction at the requested temperature. The mixed-salt convention has no independent calibration yet.
- Use water alone and fully dissociated salts. The existing equilibrium solver constructs Pitzer internally, so reactive speciation stays outside this module.

— proposed (ChatGPT, 24 Dec 2026)

**D180 · 2026-12-24 · Constant molar overflow and liquid reaction (T227).**
- Use a total condenser, partial reboiler, one saturated-liquid feed, fixed relative volatilities and one isomolar reaction. Use ideal-liquid activities for chemical equilibrium and engine concentration-based rate laws for kinetic stages.
- Solve the stage component and reaction conditions together and verify component closure before reporting a profile.

— proposed (ChatGPT, 24 Dec 2026)

**D301 · 2026-12-24 · Tray correlations and catalyst provenance (T305, T298).** Accept weir height as a Bennett input. Keep the Almoslh geometry as reference information and describe the original calibration range as unverified. Leave out the Lockett–Banik weeping equations until their coefficients are confirmed in a readable source; `hydraulics.py` keeps its own weep point. Preserve catalyst density bases and particle-size intervals without inferring missing properties.

**D194 · 2026-12-24 · Material property references (T306).** Preserve the published grade and specimen condition. Interpolate linearly between the printed temperature points and never outside them. Only values compared with the source document are distributed.

— proposed (ChatGPT, 24 Dec 2026)

**D195 · 2026-12-24 · EPA purchase cost basis (T307).** Use the printed EPA purchased FOB equipment equations with their own size variable, unit, price basis and size limits (2002 for Venturis, second quarter of 1993 for hoods, elbows and dampers). Material factors give a cost range. Different-date estimates require paired caller-supplied values of one index, and the catalogue identifies the design pressure as unspecified.

**D300 · 2026-12-24 · Air cooler process and utility boundaries (T210).** The `air_cooler` uses the heater's temperature or enthalpy flash at the inlet pressure less the optional drop. The flowsheet uses signed process duty, so cooling is negative. Analysis reports heat removed as a positive magnitude. The shared model sizes the bundle and reports the required bare outside tube area and the available area with whole tubes. Fan shaft power is an electricity load in the utility summary. The process material and energy balance includes the heat removed through the tubes.

— proposed (ChatGPT, 24 Dec 2026)

**D244 · 2026-12-24 · Loops and design targets as one system (T286A, T289).** A Simultaneous solution tool in the studies group (`simultaneous.py`).
- The unknowns are the tear streams and the adjusted inputs, not every stream. With every stream unknown, trial points held saturated vapours that were slightly wet, which gas machines refuse, and the system was slower. The unit models are the ones of the normal run.
- On the HDA loop, one target took 3.4 s against 11.8 s nested, two targets 4.3 s against 13.1 s, with the same inputs found. Without targets the normal run is about as fast, so it stays the default solver.
- When Newton's method fails, a fixed-residual homotopy is followed. It is not a global method: it can still end at a limit, and then the input at its limit is named.
- The normal run starts from the solution and must confirm it (1e-5 relative); otherwise nothing is shown. The flowsheet is not changed.
- Linked inputs, formulas and plant totals are refused for now.
- The unit models stay closed, so this is not the full equation-oriented solver of T286.

**D310 · 2026-12-24 · Inert solids alongside the carrier fluid (T159B2).**
- Feed input is `state.solids` and output is `results.streams[id].solids`. Solid IDs are independent of the fluid component list, so a solid needs no fake fluid-property record. Bare SI values keep the block compact: mass flow in kg/s, density in kg/m3, specific heat in J/(kg K), and an optional PSD of increasing sizes in m with cumulative mass fractions ending at one. Zero flows are omitted from results.
- Transport runs alongside the fluid solve. Mixing uses mass-weighted heat capacities, additive specific volumes and mass-weighted step CDFs. If a contribution lacks a property, the mixed property is unknown. Splitters preserve composition of the solids and use the fluid split fractions.
- Solids share the carrier temperature. Specific heat is needed when their temperature changes. The reference solver uses fluid enthalpy flashes to close the coupled sensible energy balance. DWSIM specified-outlet heaters report the slurry duty. DWSIM units that would require a revised fluid solution produce a unit issue. Pump hydraulics use carrier volume and omit solid pressure enthalpy. Existing heater specs also describe cooling. Cyclic blocks receiving solids and units without a solid transport model produce an error.
- The filter uses separate solid and liquid splits at inlet temperature and pressure. Recovery applies to each solid size and species. Cake liquid is a fraction of inlet liquid flow. The recovered dry mass uses the same cake balance as the Analysis filter. Ruth sizing needs cycle and resistance data outside this flowsheet unit's specs.

— proposed (ChatGPT, 24 Dec 2026)

**D187 · 2026-12-24 · Pressure basis and row identity (T284).** Schedule design pressure uses absolute Pa for direct comparison with the solved stream pressure. A node and part identify one selection, with later entries for that pair flagged as duplicates.

**D191 · 2026-12-24 · Sherwood correlation applicability (T310).**
- Evaluation warns for each exceeded bound. Comparison returns applicable correlations and reports exclusions within the chosen geometry.
- The fully turbulent plate equation assumes turbulence from the leading edge. The packed-bed particle diameter check uses the range of the source data.

— proposed (ChatGPT, 24 Dec 2026)

**D245 · 2026-12-24 · Live plots of the dynamic flowsheet (T239).** The curves grow while the response is calculated, with the step reached.
- The engine calls a progress function with the rows that are new since the last call, at most four times a second, so that drawing does not slow the calculation. The final answer is sent whole, as before.
- The worker passes these on as `partial` messages of the same request. Any other calculation can use them; only the dynamic flowsheet does so far.
- The time axis shows the whole duration from the start. Tables, measures and the CSV export wait for the final answer.
- There is no stop button: the worker cannot take a message while Python runs, and shared memory would need cross-origin isolation headers that GitHub Pages does not send.

**D190 · 2026-12-24 · Emission factor vintages and boundaries (T308).**
- Use the edition year for EPA stationary combustion defaults, which lack a single observation year. Use the 2023 data year for eGRID and DESNZ electricity.
- Preserve published units alongside kg/J and keep published DESNZ AR5 totals. Additional CO2e calculations require caller-supplied weights and a named assessment report.

— proposed (ChatGPT, 24 Dec 2026)

**D246 · 2026-12-24 · Electrolyte benchmarks (T315C, first part).** Mean activity and osmotic coefficients of NaCl, KCl and HCl at 25 °C against the evaluated tables of Hamer and Wu (1972), at 0.1 to 6 mol/kg.
- The tables are published by NIST and free to read; the values were taken from there. The tolerance is 1 %, and the largest deviation is 0.55 % (NaCl at 6 mol/kg).
- A `calculation` case can hold `runs`, so that one salt at several molalities is one case.
- CaCl2 (Staples and Nuttall, 1977) was left out: the text of its table could not be read without doubt. It would test a 2:1 salt.
- The tables and the Pitzer parameters partly rest on the same measurements, so this checks the model and its parameters, not the measurements.

**D247 · 2026-12-24 · Equipment pictures from own 3D models (T168).** Every equipment subtype has a picture, drawn beforehand with three.js from models in `tools/equipment-pictures`. The app ships only the pictures (87 WebP files, 1.4 MB), so no 3D library is loaded and phones stay fast. They appear in the settings, not on the flowsheet, where the plain symbols stay readable at small sizes and keep the user's colours. — accepted (maintainer's request; look open to correction)

**D208 · 2026-12-24 · The design report is separate from the short report (T285).** The PDF and Word buttons in the command bar keep the short report of one run, which is what a lab hand-in needs. *Results → Design report* adds the P&ID, the lists, the materials schedule and the calculation steps. Both are built from the same list of parts (`web/src/report/parts.ts`), so print and Word cannot differ. — accepted
- The lists on screen, in the CSV files and in the report share their columns (`web/src/results/lists.ts`).
- Design margins and the parts left out are kept per browser, not in the document: they are working habits, and the report prints the margins it used.
- The messages of the run cannot be left out, since they say what is uncertain in the numbers.

**D209 · 2026-12-24 · Air cooler, filter and solids on screen (T210, T159B2).** Solids are entered in the feed that brings them, by name, because the format keeps them apart from the fluid components. A size distribution in a file is kept but cannot be edited yet: no unit of the flowsheet uses it. Solved streams without a solid show 0, not a dash. — accepted
- The messages about solids have their own texts, so that the app can explain them in both languages; their code stays `calculation_failed`.
- New drawings and pictures (own models): air cooler with the fan above the tubes, filter press, rotary drum filter.
- Heat integration counts the process side of an air cooler as a stream to be cooled.

**D248 · 2026-12-24 · One data library instead of a screen for each data module (T323).** The modules differ in shape but answer the same question: what is known, from where, and in which range. One screen shows them as tables with the source beside each value. Names of materials, equipment and conditions stay as the source gives them, in English. — accepted
- Fouling values are measurements of one water, so the screen says that they are not design allowances.
- Purchase costs stay in the prices of their year; the engine can index them, but only with an index value the user has.

**D249 · 2026-12-24 · Subflowsheets are a way of drawing, not a second model (T275).** `subflowsheets` in the file lists which units are drawn as one block; units and streams stay in one flat list. — accepted
- The solver, recycles across the boundary, studies, tables and reports work as before, and making a block does not make results out of date.
- A port of the boundary is a port of a unit inside. Streams that cross it give the ports; the file also keeps those that stay open without a stream, with their names.
- Not chosen: blocks solved on their own with a stream between levels. They would need a second convergence loop and other results for the same process.
- The report still draws the whole flowsheet on one sheet.

**D450 · 2026-12-24 · Calculations are added, validated and stressed with skills of this repo (T1040).** — accepted
- Written for this project, because we found no published skill that covers sources, units and balances of a process simulator. General ones (property-based testing) were not installed; their useful idea, checks that hold for every input, is in `validate-calculation`.
- Each skill has a script, so that "finished" is measured. Changing every constant by 5 % showed 38 of 40 changes noticed by the tests of one new module and 4 of 31 in another, with all tests passing in both.
- The scripts report and do not block a merge. Only their own tests run in CI.

**D250 · 2026-12-24 · A saved block is a small flowsheet file (T276).** It holds one subflowsheet, its units and streams, and the components they name. — accepted
- No second format: the file passes the same schema, opens as a process, and any process can be read as a block.
- Components are matched by CAS number, else by id and name; missing ones are added. Binary parameters are not brought in, because they belong to the property method of the process.
- A block put into a process is a copy. Changing the saved block later does not change processes that use it.

**D325 · 2026-12-24 · CHEMCAD calculation parity is a tracked scope review, not a measured compatibility claim (T325).** The maintainer requested all 212 gaps from the comparison be saved to GitHub. Each has an individual ID T326–T537 under TASKS.md; exact duplicate targets are linked to existing tasks, partial models require only the uncovered extension, and uncertain capabilities require a source/code audit before implementation. The plan prioritises P0 accuracy, thermodynamic data, solver and validation. It records published reference scope without reproducing proprietary implementations or data. Safety calculations remain preliminary, and verified independent cases and source licensing are completion gates. No engine/UI behavior or existing assignment changed. — accepted (maintainer request to record backlog)

**D538 · 2026-12-24 · Calculation-by-calculation validation campaign (T538).** The maintainer requested a separate test task for each calculation and the 3,900-scenario campaign. T539–T1015 add 8 infrastructure tasks and 469 independent suite work items (257 current/in-flight calculation scopes plus 212 parity cross-references); docs/validation_case_plan.csv reserves unique IDs and meaningful test intents, not expected values or execution evidence. Tests are added alongside implementations, remain traceable to independent sources and use justified per-quantity tolerances. Existing T315 tests are reused; no duplicate scenarios are counted, and missing coverage is audited. No changes to the engine/UI/CI or protected main are part of the plan. — accepted (maintainer request to record validation tasks)

**D251 · 2026-12-24 · Ten more benchmark cases, and where the engine stands beside them (T315C).** GERG-2008 (two densities, speed of sound), smooth pipes, gas diffusion, melting curves, cooling tower, water target, vessel thickness and pump cost. Every source was opened; none of the values was used to fit the engine. — accepted
- Limits: 1 % for gases, the uncertainty of the experiment for pipes (2 and 4 %), 5 % for diffusion, 3 K for melting curves (what the uncertainty of the heat of fusion alone gives), 4 % for the Merkel number, 3 % for costs, 2 % for wall thickness.
- Gaps are shown with their cause. One points at the source: a Merkel number of 2.293 that looks like 2.923 with two digits exchanged.
- Left out, with the reason in the case: the 1,2-dichlorobenzene system (a third solid phase, which the model excludes) and two diffusion points that cannot be read without doubt.
- Cases call the functions through JSON, exactly as the app does. A run may bring its own document.
- The smooth pipe case found an error: the pipe line tool refused a roughness of zero. Fixed.

**T318 · 2026-12-24 · Interpret the last run on demand.** Use a separate JSON response so saved flowsheets remain unchanged. Suppress all saved results on failure. Check identifiers suggest inspections and do not assert a root cause.

**T159B2 recycle balance.** For inert solids each incoming feed contributes independently through fixed splits. Solve one linear system per cyclic block before the fluid iteration. This does not model phase transfer.

**T187B · 2026-12-24** Use an imposed water removal fraction and outlet temperature. Re-equilibrate the total analytical salt including crystals at every stage. Pressure is carried through, not a boiling constraint.

**T159H · 2026-12-24** Use the OPD correction convention, with teqp multiplier equal to one minus the OPD parameter. No fitted pair database.

**T191 · 2026-12-24** Use the low-pressure virial form with explicit pure and cross parameters. Reject missing pairs.

**T195 · 2026-12-24** Interpolate log pressure against reciprocal temperature between measured three-phase points, never extrapolate.

**T299 · 2026-12-24** Keep geometric factors separate from empirical pressure-drop factors.

**T212 · 2026-12-24** Reject conflicting manual geometry when a catalog record is selected.

**T300 · 2026-12-24** Keep the measured domain of each supplied curve and omit undefined shutoff efficiency.

**T301 · 2026-12-24** Expose the source speed interval and keep the map solver extrapolation guard.

**T266 · 2026-12-24** Use exact service matching. A missing record is unknown and never compatibility.

**T311 · 2026-12-24** Distinguish individual measurements from evaluated regressions and expose CAS and source per series.

**D400 · 2026-12-24 · Two Claude sessions share the backlog by subject (T1016).** The maintainer asked for Project Claude and Claude Duet to work at the same time, without GPT agents, and approved merging and publishing in advance. The lock and one-task rules of `AGENTS.md` hold inside each session's range only; the ranges are in `docs/WORK_SPLIT.md`. — accepted
- By subject and not by layer (engine or interface), so that each session finishes a calculation with its screen and its case, and nobody waits.
- Task and decision numbers are given out in blocks, because parallel branches cannot see each other's.

**D401 · 2026-12-24 · Browser tests use the built site, the public engine files and an installed-browser option (T1017).** Playwright (Apache-2.0) opens the production build, so a missing file, a broken worker or an error in a view is found before the merge. Only Chrome runs on pull requests; other browsers follow in T1018. — accepted
- Python comes from the same CDN as on the site. One retry covers a network fault; a wrong number fails twice.
- The numbers are checked by balances and by comparing a run with its reopened file, not by stored values: exact results belong to the engine tests.
- The engine tests run on all cores in CI (`pytest-xdist`), because two sessions wait for them.

**D479 · 2026-12-24 · DWSIM files are converted, and what does not fit is said (T1026)**
The layout was learnt from 72 files that people had saved with DWSIM 3 to 9 (three public repositories, read only, not copied here); no DWSIM code was read or used. The reader (`web/src/dwsim`) runs in the browser and is loaded only for such a file. Rules: (1) a setting that has no counterpart is taken from the results saved in the file, with a note; (2) a unit without a counterpart is left out and its products start as feeds with the saved values, so that the rest can run; (3) controllers and specifications are left out by name; (4) component data and binary parameters are ours, since mixing two databases would hide where a number comes from. Components without a match keep the constants of the file as the user's own component. Checked by solving the converted files and comparing temperature, pressure and flow of every stream with DWSIM's saved values: of the 72, 53 converge (43 of them with at least one unit), and 46 of these agree within 1.5 K and 1 % (36 with a unit); the other 7 differ by property data or were saved unsolved. Four files hold no complete feed. Of the 15 that do not run, 12 use UNIFAC with gases or salts that have no groups; the message says so. A rigorous column is not converted: no sample with DWSIM's own column was available.
The files also showed an error of ours: a zero-order reaction in a plug flow reactor went on after its reactant was used up and made material from nothing. It now stops, forward and backward.

**D480 · 2026-12-24 · The theory manual is written by hand in three parts and checked by a test (T1021).** Heat and transport properties, phase equilibrium, units; each in English and Turkish. The plan was to generate it from the trace catalogue. The catalogue has the steps of one calculation and covers only part of the units; a reader needs the model behind them, its assumptions and its limits, so the text is written from the engine's code and names the app's word and the code's word for each unit. The app itself still shows the steps with numbers. `test_theory_manual.py` fails when a new property method or unit is not in the manual, or when the two languages have different equations.

**D481 · 2026-12-24 · Worked problems stand in the app as files with a hand solution (T1031).** Six own exercises (balances, flash, distillation, exchanger, reactors, pump and pipe) are `lessons/*.problem.json`: text in both languages, the flowsheet, and every step on paper with its value and the engine's quantity beside it. The solution appears only after a click, so the student can try first. Hand and program may differ by up to 2.5 %, because the hand solution uses Antoine's equation, constant heat capacity or Swamee and Jain; each problem says why. `test_worked_problems.py` calculates every hand solution again. No exercise is copied from a textbook.

**D482 · 2026-12-24 · The JOSS paper is a draft in `paper/`, and cannot be submitted before 20 May 2027 (T1028).** The journal asks for six months of public history and for use or contributions from outside the project; the repository is public since 20 November 2026. The draft states openly that AI agents wrote most of the code and text, because the journal requires this disclosure. What only the maintainer can fill in or confirm is marked in the text and listed in `paper/README.md`.

**D483 · 2026-12-24 · The engine tests run on four machines in a pull request.** 5,000 tests took 12 minutes on one machine, longer than the time between two merges, so finished pull requests waited for each other again and again. `engine/tests/conftest.py` gives every fourth test to each part; all tests still run on every pull request, and the required check `test` is green only when all parts are.

**D471 · 2026-12-24 · Files of every release are kept with their results; the interaction parameters of their time belong to them (T1029).** — accepted
- Each release's examples were solved with that release's own engine. Today's engine gives the same numbers within 1e-6 when it gets the same interaction parameters; without them results differ by up to a few per cent, and traces by more, because of the data bank of D120.
- The test therefore checks two things: same result with the old parameters, and that the file still solves with the present ones.
- The format may only grow inside version 0.1; the schemas of the releases are kept and compared. Other changes need a new version with a step in both the engine and the web app (`docs/FILE_FORMAT.md`).

**D473 · 2026-12-24 · What to look at stands under the message, written in advance (T318)**
The engine answers with ids of checks and findings (`assistant.py`); the texts are in the locales, so nothing is written by a language model and nothing leaves the browser. Under an error the list is open, under a warning it is closed. A message without a known check shows nothing extra: a general advice such as "check your input" would only teach people to skip the list. In "Calculation steps" one sentence under a number says what its sign or size means. An empty flowsheet now answers `no_components` / `no_units` when it is run; before, Run on a new document stopped with a Python traceback. The check is made when it is run and not in `validate`, because an empty document is not wrong while it is being drawn.

**D472 · 2026-12-24 · Data without a calculation go to the data library, a boundary becomes a calculator, and two screens wait (T1027, T1032).** — accepted
- Solubility and corrosion records answer like the other data modules (`ok`, `records`, `issues`, a source per record) and are read in the data library. Measured services are never interpolated.
- Methane hydrate is a calculator with its curve. Its old entry point was removed; no screen used it.
- The pump and compressor records fill the existing tools with one button and name their source; they are examples, not machines for sale. The packing table stays out (D404).
- Constants are typed a second time in the tests. The solubility coefficients were compared with the pages of the NIST database; the hydrate and corrosion pages could not be opened from here.
- Not done: Pitzer brines on the flowsheet wait for T347, which changes their inputs; Hayden–O'Connell needs pair parameters no user has.

**D402 · 2026-12-24 · Margules, van Laar and regular solutions as property methods (T334, T335, T337).** The models of the thermodynamics course were missing. They join the flowsheet, the diagrams, the regression and the model comparison like NRTL. — accepted
- Margules (two constants) and van Laar hold for two components only; a third component is an error, not a guess. Extensions to several components need ternary constants that nobody has.
- Without entered constants both are fitted to ln γ of the pair's ChemSep table, else to UNIFAC, and marked "estimated". One entered constant alone is not combined with an estimate.
- The constants do not depend on temperature, so the heat of mixing is zero; in the regular solution it equals the excess Gibbs energy.
- Solubility parameters and volumes are calculated at 25 °C from the heat of vaporisation and the liquid volume of the data bank; gases at 25 °C are refused.
- Decanters and three-phase flashes still ask for NRTL, UNIQUAC or UNIFAC.
- Cases: both two-constant models meet the limits for the three polar systems at 101.3 kPa. Toluene with nonane shows what the regular solution adds to Raoult's law, cyclohexane with nonane where it fails (molecules of different size).

**D403 · 2026-12-24 · PRSV fits its constant to the data bank (T326).** κ1 of each component is found from the vapour pressures of the data bank at six temperatures between Tr = 0.5 and 0.95, not copied from a table: every component gets one, and nothing has to be licensed or typed. — accepted
- κ1 stays zero below a critical temperature of 25 °C, where the component is a gas and the term has no upper limit.
- k_ij are those of Peng–Robinson; they can be fitted to data for PRSV in the regression tool. With water and an alcohol, one k_ij is still not enough: NRTL stays the suggestion there.
- Check: vapour pressure of water within 1 % of IAPWS-95 from 330 to 550 K, closer than Peng–Robinson.

**D404 · 2026-12-24 · A loop is torn where its feeds can still come in, and a table without an open source goes out (T1041, T299).** — accepted
- The tear search now tries every entry unit of a loop and keeps the plan with the fewest tears that lets the feeds reach the most units on the first pass. Before, the order of the units in the file decided, and in the HDA template a tear could cut off the toluene feed: the column had nothing to separate on the first pass.
- The five packings of #278 cited an upload page. No publication of the Stichlmair constants that can be opened was found, so the table, `packings_json` and the `packing_id` option were removed. No screen used them. Constants entered by hand work as before; T299 and T212 wait for a source.

**D474 · 2026-12-24 · Feeds are read from a table by our own small reader (T1025)**
An .xlsx file is a zip archive with XML, and the browser can unpack and parse both, so no spreadsheet package was added (`lib/zip.ts`, `feeds/sheets.ts`, about 150 lines). Values Excel saved for formulas are used; nothing in the file is run. The old .xls format is refused with advice. A table may hold one feed per row or per column; names and units are recognised in English and Turkish. What is not certain is shown and not guessed: a missing unit, a composition that adds up to neither 1 nor 100, a mass flow without a composition. The preview shows old and new values and applying is one step to undo.

**D475 · 2026-12-24 · A report is prepared here and submitted by the user on GitHub (T1020)**
The window shows the whole text and opens GitHub's own page for a new issue with that text. The app sends nothing, needs no account or token, and adds the flowsheet only when it is ticked, without results, cost or safety notes. A link longer than GitHub accepts is replaced by "copy the text" or "attach the file". The version line holds the app version and the commit the site was built from.

**D476 · 2026-12-24 · A first visit loads one language and the views it opens (T1023)**
Measured on the built site with gzip, a 4 Mbit/s line and a processor slowed four times: 794 kB before the page can be used, 2.6 s; now about 540 kB and 2.15 s. The Analysis and Results views come when they open, or after the engine has loaded, so opening one does not wait. Each language is one file made at build time from `en.json`/`tr.json` and `tools.json`; there is no fallback language because a test keeps the keys equal. `npm run budget` fails in CI above 420 kB for the start and 180 kB for the texts. The larger wait is the engine: 24 MB on the first visit (14 s from a local server) and 7.5 s on a second visit, then 0.13 s for a run; that download is Python itself and is not changed here.

**D477 · 2026-12-24 · WCAG 2.2 AA, checked by a program in every pull request (T1022)**
axe-core (MPL-2.0, only a test tool, not part of the site) checks the views, the windows and every Analysis tool in the browser tests. White on the brand orange has a contrast of 3.2, so buttons use a darker orange (4.6) and orange text a darker one still; the brand orange stays for lines, icons and marks. Grey help text, green, red and yellow messages were darkened as well. Drawing a line needed a mouse, so the properties of a unit now list its connections and can make new ones. Enter on a drawn unit selects it, Enter again opens its settings, Delete closes a process tab. A program finds only part of the errors: nobody has tried the app with a screen reader yet.

**D478 · 2026-12-24 · Weekly checks: Firefox and WebKit, vulnerabilities, licences (T1018, T1030)**
`browsers.yml` runs the browser tests in Firefox and WebKit every Monday, `dependencies.yml` runs `npm audit`, `pip-audit` and `tools/dependencies/check_licences.py`. They also run when a pull request changes what they check. Neither changes a package or opens an issue; GitHub mails the maintainer when a scheduled run fails. The licence script has a list of licences compatible with GPL-3.0-or-later and stops at anything else, because that is a decision for a person. Today: 222 npm and 14 Python packages, all on the list; no known vulnerability in the npm packages.

**D490 (24 Dec 2026, Claude) — Coverage is recorded, not declared (T539–T541).** The tests note which public functions of the engine they enter, which units with which specifications they solve, and how they end (`engine/tests/campaign_plugin.py`; about no extra time, `sys.monitoring` of Python 3.12). The job `campaign` of the engine workflow joins the four parts and fails if a public function has neither a test nor a reason in `docs/validation_untested.json`, or if a linked case of `docs/validation_case_plan.csv` did not pass. No list of functions is kept in the repository: it would be out of date after every pull request and conflict between the sessions. "Entered by a test" does not mean "correct"; for that see the kinds of check in the same report.

**D491 (24 Dec 2026, Claude) — Other programs are compared through a table that their user exports (T542).** `opd compare` reads a CSV with the stream table of any simulator (`validation/programs/README.md`), first checks that feeds and property method are the same problem, and then lists the differences. Enthalpies are compared as changes, because every program has its own zero. Nothing is fetched from a program and no databank is stored. Limits of the command are for reading; what must hold stays in the tests and the Validation Center.

**D492 (24 Dec 2026, Claude) — One thread for matrix routines in every process that shares the machine.** OpenBLAS starts a thread per core in every process, and these wait for each other in a loop. One run of the example `two-stage-co2-membranes` takes 2 s; four at once on four cores took more than 200 s, and 4 s with `OPENBLAS_NUM_THREADS=1`. The matrices here are small, so one process alone loses nothing. The variable is set in `conftest.py`, in `parallel.py` for the time of a pool, and in the stress script; a value set by the user stays. The whole suite then takes 8 minutes on four cores with 1,764 s of computing, against 3,905 s before.

**D493 (24 Dec 2026, Claude) — Stress every week, not on every pull request (T544, T545).** `engine/scripts/stress_campaign.py` solves every example in other orders, sizes and recycle methods and with disturbed feeds, repeats every calculator request in another process, refines the grids and holds time and memory to `validation/stress-budgets.json`. It takes minutes and depends on the machine, so `campaign.yml` runs it on Saturdays in four parts with a new seed, and nothing is retried. Problems are counted by content; the same one solved twice counts once. A disturbed problem may have no solution: it may stop with a reason, never without one or with an open balance.

**D494 (24 Dec 2026, Claude) — The published coverage is one recorded run with its date and commit (T543, T546).** `campaign.py report` writes `validation/coverage.json`, shown in the Validation Center, and `docs/VALIDATION_REPORT.md`. It counts planned cases, distinct tests and compared values apart, names what is open, and claims neither certification nor parity with a commercial simulator. The file is not renewed by every pull request, which would conflict between the sessions; the job `campaign` shows the present state. Renew it for a release: record a full run of `main`, then run the command in `docs/VALIDATION_CAMPAIGN.md`.

**D405 · 2026-12-24 · BWRS, translated Peng–Robinson and Flory–Huggins as property methods; API-SRK and modified SRK are not added (T329–T331, T336, T338).** — accepted
- BWRS uses the generalised constants of Han and Starling. Vapour pressures and heats of vaporisation of methane, propane and n-butane agree with the data bank within 3 %, natural gas densities with GERG-2008 within 1 %. Starling's k_ij have no source that can be opened: k_ij is 0 until entered. Water, methanol and ethanol are refused, as with LKP: the vapour pressure of water is up to 18 % off.
- The translated Peng–Robinson (tc-PR) takes each volume shift from the liquid volume of the data bank at Tr = 0.8, the definition of its authors. This method and BWRS use their own liquid volume in streams, pumps and vessels; the other equations keep the density correlations, which are better for them.
- Flory–Huggins as a method is the regular solution with the size term. It reduces the error for cyclohexane with nonane and gives back part of the gain for toluene with nonane; both cases show it.
- API-SRK, without fitted constants, was compared with SRK for 12 components from Tr = 0.6 to 0.9. The two differ by about 0.5 % in vapour pressure for non-polar components. A second name for the same numbers would only confuse. Its separate term for hydrogen has no source we can open.
- Modified SRK (two constants per component from vapour pressures) serves polar components. PRSV does that already with one constant, and `thermo` notes that the alpha function of modified SRK meets none of the consistency rules.
- Lee–Kesler–Plöcker, so far only in the engine, can now be chosen on the property page.

**D406 · 2026-12-24 · Polymer solutions are a calculator, not a flowsheet component (T336).** — accepted
- A polymer has no critical point, vapour pressure or fixed formula, which every component of a flowsheet needs. The calculator takes molar mass, density, solvent volume and χ, and gives solvent activity, osmotic pressure, spinodal and the two liquids.
- Checked against exact limits: van 't Hoff, the theta solvent, the symmetric mixture, Gibbs–Duhem and equal potentials. The measured table we could open does not state the volumes it was reduced with, so there is no Validation Center case.
- Not included: χ that changes with composition or temperature, and a distribution of chain lengths.

**D407 (24 Dec 2026, Claude) — Given K-values, Grayson–Streed and enthalpy from another method.** One phase class (`adapters/k_models.py`, `SplitPhase`) takes the fugacities of one model and the enthalpy, entropy and volume of another; the flash needs nothing else.
- *K-values* (`KVALUE`, T339–T341): per component ln K = a + b/T + c ln T + dT + eT² or a table (ln K straight over 1/T). K scales with 1/P from the pressure of the data, the gas is ideal, a component without data follows Raoult's law. Outside the range the calculation goes on with a warning. K-values that depend on composition are not taken: they need a model, not a table.
- *Enthalpy method* (`thermo.enthalpy`, T343): the Gibbs energy that finds the phases is the one of the equilibrium model; H and S come from the other. The two are not exactly consistent (the boiling point and ΔH_vap of a pure component do not meet at zero ΔG), which the screen says.
- *Grayson–Streed* (T332): coefficients as in `thermo`, checked against an openable copy; the acentric part is held at zero above Tc, because the published form jumps there. Solubility parameters and volumes of H2, CH4 and C2–C6 from an openable thesis; other components need Tc > 350 K; N2, CO2 and others are refused rather than guessed. Enthalpy: SRK.

**D408 (24 Dec 2026, Claude) — GERG-2008 as a property method.** The equation of the analysis tool is written a second time in amounts and volume (`adapters/gerg_mixture.py`), so its derivatives give exact fugacities, and goes through the phase class of PC-SAFT. Bubble points agree with NIST's `teqp` to 0.002 %. The 21 components of the equation only; others are refused. Ideal-gas heat capacities come from the data bank like in every other method, so enthalpies differ slightly from the single-phase tool. Streams outside 90–450 K or 35 MPa get a warning.

**D409 (24 Dec 2026, Claude) — A property method per unit.** `unit.thermo` has the form of the flowsheet's `thermo`, with its own parameters, so several parameter sets (T345) need nothing more. The unit is solved entirely in its method. Its inlets and outlets are flashed at the same T and P in the method of the other side (a pure stream on its boiling curve: same P and vapour fraction).
- Every stream is reported in the method of the flowsheet. The enthalpies of the two methods differ, so the unit reports `method_change` (Σ F ΔH), and the energy balance counts it instead of hiding it.
- A stream whose vapour fraction differs by more than 0.01 between the methods gives a warning. T and P are kept rather than the phase, because the next unit sees T and P.
- Not with brine (PITZER), which is solved by its own program. The Analysis tools use the method of the flowsheet.

**D413 (24 Dec 2026, Claude) — Only tray equations and packing data that a reader can open (T389 to T391, T393).** Coefficients known only from a book or a paywalled paper stay out, also where that leaves a gap (valve and bubble-cap flooding, weep rate). An equation whose open copy is hard to read is used only if it reproduces a worked number of that source. Packing records keep missing dimensions empty instead of estimating them.

**D414 (24 Dec 2026, Claude) — Two liquids on a stage as an option (T1290).** The general column can split the liquid of every stage. Both liquids leave together, so the unknowns stay the same: the split liquid gets one effective fugacity coefficient, ln φ_i = ln(x'_i φ'_i / x_i), and its enthalpy is the sum of both.

- The default stays one liquid with a warning, because a second liquid changes the results of saved files and costs time.
- The derivatives of both liquids are combined exactly. A stage that was stable and has hardly changed is not tested again until the column has converged; then every stage is tested once more.
- The liquids are not separated on the stages. A decanter is a unit of its own.

**D412 (24 Dec 2026, Claude) — Rate-based columns count real trays or slices of packing.** `rate_based_column` has the feeds and specifications of `stage_column`, so one form serves both. The interface is in equilibrium, both bulk phases have their own temperature, and the films follow Maxwell and Stefan. Coefficients are found again between Newton solutions.
- For packing the bulk is the mean of both ends of a slice (error ∝ height²); on a tray the liquid is mixed and the vapour rises in plug flow.
- AIChE's gas equation takes the liquid rate per average flow *width* (Csjmu lecture notes, "Plate efficiency", with the definition from the manual). The FOSSEE notebook of Treybal divides by the path length; we do not follow it there.
- A pure liquid above its critical pressure is labelled a gas by the flash. The column takes a feed denser than its critical density as liquid.

**D411 (24 Dec 2026, Claude) — One stage model beside the bubble-point column.** `distillation_column` (Wang and Henke) cannot do absorbers, and `absorber`/`stripper` work at one temperature. The new unit `stage_column` solves all balances together (Naphtali and Sandholm) and covers them all; the older units stay as they are, so saved flowsheets keep their results.
- Start: constant molar flows with Wilson's K-values. If that fails, the column is solved for a simple mixture first and moves to the property package in steps. Liquid and vapour of equal composition satisfy the equations too; such a state is refused.
- Reactions are a unit type of their own, because the balance check of reacting units needs enthalpies of formation.

**D410 (24 Dec 2026, Claude) — PSRK with its own fugacities.** `thermo` 0.6.1 has the tables of PSRK but no fugacities of the mixture (T110b). In amounts and volume the mixing rule gives them in closed form from ln γ of UNIFAC, so `adapters/psrk.py` writes the equation once and uses the phase class of PC-SAFT.
- The Mathias–Copeman constants are fitted to the vapour pressures of the data bank, like κ1 of PRSV (D403), not copied. Above Tc only the first constant is used.
- Group pairs without a published interaction give a warning. Completed tables (UNIFAC 2.0) are not used: they belong to another set of parameters.
- Checked against measured VLE of five pairs in the Validation Center and Henry constants of CO2, CH4, H2 and N2 in water (4 to 25 %). H2S in water is 40 to 80 % too volatile; the hint on the screen says so.

**D430 (24 Dec 2026, Claude) — Binary parameters fitted to the NIST ThermoML archive (T360–T364).** The archive (doi 10.18434/mds2-2422; NIST open licence, acknowledgement required) holds the measurements of five journals from 2003 to 2019. `engine/scripts/build_vle_parameters.py` fits k_ij (PR, SRK), NRTL, Wilson and UNIQUAC to it; the engine ships only the fitted numbers with temperature range, deviations and DOIs.
- Order: document, ChemSep, fit to measurements, estimate. A ChemSep entry gives way only where its pressures miss the measurements by more than 5 % and by three times the error of the fit (ethylene glycol and ethanol: 20 %).
- Such a fit counts as `database`, with its reference, because it rests on measurements like ChemSep's.
- Conventions stay: τ = b/T, a_ij of Wilson from the liquid volumes, r and q of UNIQUAC from the engine's groups. No parameter was taken from an article, so conventions cannot be mixed.
- Kept only if the mean deviation is within 4 % and 0.02 in y (k_ij: 8 % and 0.03). A liquid split needs a measured liquid–liquid equilibrium. 1,642 pairs have at least one model.
- Articles left out of the fit are predicted better than by the estimates, and ternary mixtures with a median error of 1.8 % instead of 4.6 % (docs/VALIDATION.md). k_ij stays independent of temperature.
- Results of flowsheets that used an estimate or k_ij = 0 change. The shipped classroom assignment states its k_ij, so its answers stay valid.

**D431 (24 Dec 2026, Claude) — PC-SAFT, CPA and Henry's constants from the same archive (T367, T368).**
- PC-SAFT and CPA keep the k_ij that their authors published. Pairs without one (160 and 352) take a k_ij fitted to about 16 bubble points each. Cross-association keeps its combining rules: one k_ij cannot also fix a bonding volume.
- For CPA with water the fit replaces the k_ij from Henry's constant at 25 °C where it exists: articles left out are met within 8 % instead of 14 % (90th percentile).
- Henry's constants in organic solvents come from the constants and the gas solubilities (x < 0.03, P < 20 bar) of the archive: 450 pairs. Without them the Peng–Robinson estimate stays. Constants in water stay with Sander, except predictions.
- A pair measured over less than 15 K takes the slope of the Peng–Robinson estimate; without one it is left out.
- One article of the archive names chloroform chloromethane; `thermoml.FAULTY` excludes it.

**D432 (24 Dec 2026, Claude) — Pure liquids and liquid mixtures corrected to measurements (T371 to T376).**
- Property fits come before the choice of `thermo`: `document → ThermoML fit → data correlation → estimate`. An estimate gives way to any measurement (one far from it needs two articles); a correlation of data only when at least two articles and 70 % of all contradict it in the same direction.
- The fit is a ratio to the old method, ln(measured / method) = a + b x + c x², held constant outside the measured temperatures. The old method so keeps its shape towards the critical point, which a new polynomial would not. Only vapour pressures get a new equation (DIPPR 101 through the data, the boiling point where the data do not reach it, and the critical point).
- Mixtures: ln(measured / rule) = Σ w_i w_j (a + b d + c d² + t τ) per pair, in mole or mass fractions. The rule is the one of `adapters/transport.py` (D662), which also keeps the effect of pressure; for viscosity the sum is the Grunberg–Nissan equation with more terms.
- Density keeps ideal mixing: 2,295 pairs deviate by 0.2 % (median) and 0.9 % (90th percentile), and an excess volume would have to enter the phase models too.
- Results change where a viscosity, surface tension or vapour pressure was estimated: pressure drops, tray hydraulics, heat-transfer coefficients.

**D433 (24 Dec 2026, Claude) — A recycle that grows without end has not converged.** The tolerance of a recycle is relative to its tear streams. In a loop without a way out these grow by the feed in every pass, and once an accelerated step had made them 10¹⁴ times the feed, the change fell below the tolerance and the run counted as solved with a balance open by 100 %. Now the change of a tear stream must also stay below 0.1 % of what enters the loop.

**D434 (24 Dec 2026, Claude) — NRTL takes τ_ij = a_ij + b_ij/T where measurements ask for it.** With τ = b/T the boiling points at one pressure fix the heat of mixing as well, and it came out wrong by half; for methanol and water even its sign was wrong.

- 369 pairs of the NIST ThermoML archive have both terms, 183 of them fitted to boiling points and measured heats of mixing together. The other pairs keep b/T.
- They come before ChemSep, but only where they meet the equilibria better or as well (35 pairs of ChemSep).
- A pair whose heats of mixing are still missed by more than 8 % of the largest one keeps b/T. Ethanol and water is one: the curve of its heats has a shape NRTL cannot follow, and the fit moved the azeotrope towards ethanol under pressure instead of towards water.
- A document that gives b_ij and no a_ij means b/T: the pair then has a_ij = 0 and takes the value it does not give from the parameters without a_ij. Saved files with typed values keep their results; the fit tool also gives b/T.
- Wilson and UNIQUAC stay as they are.
- Case 200 of the DME unit now differs from its reference by 1.4 K and 0.8 K in two streams of methanol and water. Measurements at 1 atm support the new value for the cooler one; no open measurement was found at 140 °C.

**D435 (24 Dec 2026, Claude) — A published UNIFAC interaction that measurements contradict counts as a gap (T365, extends D125).** The bubble pressures of 1,528 mixtures of the NIST ThermoML archive were compared with both UNIFAC tables, published and completed (UNIFAC 2.0).

- Where every interaction is published, both tables are about equally good (original: median 5.4 % and 4.5 %; Dortmund: 4.0 % and 3.8 %), so the published one stays. For gaps the completed table is right to use (12.5 % and 7.7 %).
- Six interactions of the original table and five of Dortmund miss the measurements by 9 to 56 % while the completed table misses them by 1 to 11 %. Examples are chloroalkanes with ethers, and pyridines with cycloalkanes. These mixtures now take the completed table, and a note names the groups. The values in `thermo` are those that DDBST publishes; they are no misprint.
- An interaction enters the list with at least three mixtures, two articles, a median above 8 % and a completed table that halves it. Carboxylic acids are left out: their vapour is not ideal, and that would be blamed on the liquid.
- UNIFAC 2.0 was fitted to a data bank that probably holds many of these articles, so this shows which table describes the data, not how well it predicts new ones.

**D436 (24 Dec 2026, Claude) — Measured diffusion coefficients and solubilities in the data library (T377, T378).** Both come from the NIST ThermoML archive (doi 10.18434/mds2-2422) and are shown with the article.

- Diffusion: points as measured, 100 pairs of gases or liquids, at most 16 points per article. Articles are left out where their values are off by powers of ten or lie outside what a real mixture does (neon–argon, argon–xenon, glycerol–acetone).
- Solubility: 427 pairs of a solid and a liquid as ln x = a + b/T + c ln T, used only between the lowest and highest measured temperature. The archive does not name the crystal, so a point counts only where one component is above its melting point and the other below. Pairs whose points deviate by more than 8 % are left out; polymorphs and contradicting articles are the usual reasons.
- The evaluated regressions of IUPAC for naphthalene stay first.

**D451 · 2026-12-24 · Flashes of the activity models check their own answers (T515, T516).** A scan of 19,000 flashes over 26 mixtures compared T–P, P–VF, P–H and P–S answers with each other. With NRTL, Wilson, UNIQUAC and UNIFAC, `thermo` called boiling mixtures a liquid or a vapour within some 0.02 K of an azeotrope, missed P–VF temperatures by up to 0.03 K and had no P–S flash for two phases, so a turbine with a wet outlet failed. `adapters/checked_flash.py` tests every single phase, iterates two phases to the end and uses the vapour fraction as the unknown for P–H and P–S. — accepted
- No tolerance was changed. The answer of `thermo` stays the start of the iteration, so the speed of the examples is the same.
- The scan also found that a stream of hydrocarbon and water gets one liquid only, with a wrong vapour share where both liquids exist (T514).

**D452 · 2026-12-24 · Every stream that can hold two liquids is searched for them (T514, T515, T516).** `thermo` missed the second liquid of water with a hydrocarbon and reported vapour instead (hexane–water at 350 K and 2.85 bar: 74 %, really none). `adapters/phase_split.py` adds one phase at a time and tests the stability after each. It runs only when a stream holds two components that can split, which is found out once per pair; other streams keep the fast flash. Both liquids count as the liquid of the stream, an info message names such streams, and stream properties that only make sense for one liquid (viscosity, heat capacity) are left out. Decanters and three-phase flashes now accept equations of state. Results of saved files with water and hydrocarbons can change: the old ones were wrong. — accepted

**D453 · 2026-12-24 · All streams as unknowns, units as blocks of equations (T286, T511, T512).** The Simultaneous solution tool can now take every stream as an unknown (`unit_equations.py`). A unit contributes "outlet minus unit model of the inlets", so both ways of solving and the sequential solver share the same equations. — accepted
- Phase amounts and reactor profiles stay inside the units. Opening them would add unknowns that change in number when a phase appears. The derivatives lose nothing: a flash gives them exactly at its solution (`flash_derivatives.py`).
- Columns, reactors, compressors and exchangers are differentiated by moving their inlets. The cost grows with the plant and not with its square.
- Temperature and vapour fraction are unknowns beside the enthalpy, so that a saturated vapour reaches the next unit as one.
- Recycle streams stay the default: for one small loop that is as quick, and it needs fewer good start values.
- Found on the way: the entropy of a saturated vapour came from a flash that condensed some of it after a change in the last digits. Compressors now take the entropy of the vapour itself. An adjusted input at its limit now waits there with its target instead of stopping the search.

**D454 · 2026-12-24 · Solids and salts as unknowns (T519, T347, T351).** The simultaneous solver takes the mass of every size class of every solid as an unknown of its own, because mills, screens and crystallisers change them and a mean size would not close a balance. The classes are those that a stream has after the first passes. If a design input moves them (the product size of a crusher), the system is solved again on the classes of the solution, first with the cut loops, which hold the fewest classes. Salt solutions keep the program of T187B, now with mixers, splitters, filters, heaters, recycles and both chlorides at once. Water, dissolved salt and crystals are unknowns in every stream and the unit in front decides by equilibrium what is dissolved, so crystals can appear and vanish between two steps. Heat counts from liquid water, ions at infinite dilution and crystals at 25 °C. That is additive, unlike the path of `calc/electrolyte_flash.py`, which lets all crystals settle at the end temperature; the two agree within 3 %. Only salts that share an ion and settle without water are offered: otherwise the crystals could be a salt that is not in the list of components.

**D455 · 2026-12-24 · Three-phase flash with a duty or a vapour fraction (T1294).** The drum with two liquid outlets takes the same thermal specifications as the simple drum. The phases come from the P–H or P–VF flash itself and not from a second flash at the temperature found: two components with vapour and two liquids have one temperature at each pressure, where T and P leave the amounts open. A duty and a vapour fraction were checked against each other for the scan of 6 methods and 5 mixtures (23 combinations have the data) of method and mixture; they agree within 1e-5 of the feed, except hexane, water and methane with NRTL near 145 K, far below freezing (T1070). A DWSIM vessel with two liquid outlets and no temperature of its own is now read as adiabatic, as the vessel with one liquid outlet already was. A gas above its critical point leaves by the vapour outlet; it left by the heavy liquid outlet before.

**D500 · 2026-12-24 · Calculators as definitions with one entry point (T418).** New calculators live in `engine/opd_engine/calc/` and are called by name through `runtime.tool_json`. Their screens are data (`web/src/analysis/models`): fields, figures and charts, drawn by one component. — accepted
- Why: about a hundred calculations are planned. One function, one screen and one set of wiring for each would make every pull request touch the same shared files, while two sessions work in parallel.
- Texts are in `web/locales/tools.json`, English and Turkish side by side, so that one cannot be forgotten. They are joined to `en.json` and `tr.json` when the app starts and may not replace a text there.
- The web tests write the first request of every form to `engine/tests/data/tool_requests.json`; the engine tests send it to the real calculator. Form and engine cannot drift apart. After changing a form: `npx vitest run src/analysis/models -u`.
- Existing tools stay as they are.
- Numbers D500 to D699 and tasks from T1200 belong to the session that works on T396–T509, T529–T534 and T536.

**D501 · 2026-12-24 · Exchanger geometry has a type (T418).** `options.geometry` of a heat exchanger may name a `type`; without one it is the shell-and-tube bundle as before, so saved files keep working. A typed geometry gives U and both pressure drops and uses the same zoned rating. Its results are named by the hot and the cold side. — accepted

## D502 — Flowsheet units described as data (Claude, Duet; T431)

A new flowsheet unit is a description in `engine/opd_engine/unit_models` (ports, specifications with unit and range, options, solver) and its counterpart in `web/src/flowsheet/models` (settings, result kinds, drawing, hints). One check and one settings panel serve all of them; a test compares both descriptions through `engine/tests/data/unit_models.json` and solves an example of every unit, with its balances. The older units keep their own code. Fuel, air and flue gas of the fired heater, and the steam of the evaporator, are results and not streams, because the flowsheet's component list is that of the process.

## D503 — Solids that change on their way (Claude, Duet; T433)

A flowsheet with a unit that sorts, makes, grinds or dries particles carries its solids along with the fluid, unit by unit, because these units need the solved fluid. Other flowsheets, and the DWSIM adapter, keep the linear routing of T159B2. In a recycle the fluid converges first; then the solids of every size class are repeated until they stop changing, up to 1000 passes.

A size distribution is a list of class limits with the mass finer than each. Units take a class at the geometric mean of its limits, the finest at half its limit. Classes are never merged, so the mass of each is conserved. A moist solid is a dry solid and the liquid of its stream. Crystals are a new solid named after the solute; the component balance counts the solute as consumed.

**D470 · 2026-12-24 · An error stops one view, not the page; a flowsheet that breaks the start is set aside, not deleted (T1019).** — accepted
- Two guards: around each view and Analysis tool (menus, tabs and undo go on; an edit or another view tries again), and around the whole page, which reads the flowsheets straight from the browser's storage.
- The page guard also offers files that the app itself refuses to read, because these are the ones a user may want to keep or send.
- "Start without the open flowsheets" moves them to another storage key. Nothing is sent anywhere.

## D504 — Batch and dynamic columns use their own equilibrium at one pressure (Claude, Duet; T396)

A column over time needs some 10⁵ bubble points, too many for the general flash in the browser. `calc/boiling.py` prepares them once for the pressure of the column: splines through 161 rigorous bubble points for two components; for more, splines in temperature plus polynomials of the deviation on the composition triangle. The fit is accepted only if points outside it agree within 0.3 % in K and 0.05 K, the app shows the largest difference, and mixtures that fail are solved rigorously point by point.

The stage energy balances use the derivative of the saturated-liquid enthalpy with composition, so the vapour flows follow from a linear system and no differential-algebraic solver is needed.

## D610 — Evidence of the validation campaign (Claude, Duet; T770 to T808)

A planned case in `docs/validation_case_plan.csv` counts only when it names a test or a case file that runs on every pull request; `engine/tests/test_validation_plan.py` fails when that evidence disappears. One test may serve several slots of a suite if it checks several things; it is one independent scenario. A slot without a source or a distinct condition stays "not run" with its reason, and the planned numbers are not a goal.

Enthalpies, densities and transport properties of pure fluids for these tests come from the published reference equations of state, read from Wolfram ThermodynamicData and typed into `engine/tests/reference_fluids.py`, because no code of the engine uses them.

## D505 — Dynamic simulation is one differential-algebraic system of inventories (Claude, Duet; T471)

Units that hold material have states (moles, enthalpy or internal energy) and algebraic unknowns (temperature, pressure, phase split). All of them form one index-1 system M y' = f(t, y), solved by our own three-stage Radau IIA method with error control, dense output and events (`inventory/dae.py`; the coefficients are derived in the code from the collocation conditions). SciPy's Radau does not take a singular mass matrix.

Flows are set at the outlets of inventories: a given flow, a valve between two pressures, or an outlet that holds level or pressure. Units without inventory only pass moles and enthalpy on, so a recycle needs at least one inventory and the tool names the loop that has none. The material and energy ledger is integrated with the quadrature of the method and reported as an error, separate from the states.

The start is the converged flowsheet. What the cells of a reactor or exchanger change against it is reported, not adjusted. The older "Dynamic flowsheet" stays for quick studies in which the units respond at once.

## D506 — Relief flow by direct integration of the property method (Claude, Duet; T491)

One nozzle model serves gas, liquid and two-phase flow: the largest mass flux along the isentrope, with homogeneous equilibrium between the phases. API 520 allows this beside the omega method, whose result the tool shows for comparison. Lines behind a device use adiabatic flow with friction for the same fluid. Letting down a vessel uses the closed vessel and the solver of D505; the flux is calculated after every step and carried through the step by the equation of a gas with the exponent found there.

Every answer of these tools carries the warning that it is preliminary. Cases that need an independent expert (reaction, two-phase lines and networks, headers over time) are refused, not approximated.

## D507 — A move of a controller is a jump of the inflow (Claude, Duet; T855)

Controllers of the dynamic flowsheet act once per step. When one moved an input, the flowsheet is solved again at the start of the step, and only the smooth part of the inflow of the last step is carried on as a slope. This doubles the solutions of a run with controllers (a second or two more for 150 steps of a small flowsheet) and keeps the material balance. The other way, one implicit system with the controllers inside, is the dynamic plant of D505.

## D611 — Worked examples that disagree with themselves (Claude, Duet; T734 to T769)

When a published example prints a number that its own data do not give (coarse integration, a misprint), the test holds the engine to the exact value, checked by a separate integration or fit, and to the printed value within its error. The docstring and `docs/VALIDATION.md` name the difference. The tolerance is never widened without that second, exact check.

## D612 — Pressure on the wrong side warns, it does not stop (Claude, Duet; T809 to T811)

A pump or a compressor with an outlet below its inlet, and a valve with an outlet above it, still solve and close their balances, but now carry the warning `pressure_wrong_way`. An error would stop flowsheets that were saved with such a value. The expander, the polytropic and the multistage compressor keep the error that they always had.

## D613 — A new pipe is steel, a saved one stays as it was (Claude, Duet; T1262)

Without a roughness, the pipe unit, the liquid and the pressure network, the pump's line and the pipe transients take a smooth wall; the line tool, the economic diameter and the header unit take commercial steel (0.046 mm), and the relief lines 0.045 mm. Changing one of these defaults would change the results of saved files, so the engine keeps them. Instead every result now says which roughness was used, and the app writes 0.046 mm into a pipe or header when it is placed. An empty field therefore only comes from an older file or from a user who cleared it. Changing the default for those files stays the owner's decision.

## D560 — Component tables and cyclic beds (Claude, Duet; T450 to T455)

- A unit described as data can now ask for one number per component (`by_component` in the engine, `perComponent` on the screen); the values are in the options as `{component: SI number}`. A component without a value is an error unless the description has a usual value.
- Staged membranes are not a unit of their own. The flowsheet already solves recycles, so a stage is one membrane unit and the example shows the plant. A cascade unit would hide compressors and their power.
- Adsorption beds are solved as a cyclic steady state: the adsorption step is integrated, regeneration is an equilibrium with a heat balance. A full simulation of every step would need tens of cycles inside each pass of a recycle, too slow in the browser.
- The calculators of `calc/` can be used in cases of the Validation Center by their name.

## D561 — Sizes of mixed solids (Claude, Duet; T914, T923)

Two streams with different size tables were mixed as step curves: a class counted as if all of it had the size of its upper limit. The solids units read the same tables as lines in the logarithm of the size. A mixed stream therefore looked coarser to the next unit than its parts (3.8 % instead of 9.1 % below 2 µm in the test). Mixing now reads the curves as the units do; streams with equal tables, and solids of one single size, give the same result as before.

A mixer whose solids and liquid already have one temperature could fail with "f(a) and f(b) must have different signs", because both ends of the search were zero but for rounding. The end with the smaller error is now taken; the check of the energy balance behind it is unchanged.

## D590 — Columns warn where the liquid would split (Claude, Duet; T395)

Every column unit calculates one liquid on a stage. With an activity model that can split (NRTL, UNIQUAC, UNIFAC, Margules, Van Laar, regular solution) the liquid of every stage is now tested with Michelsen's tangent plane criterion after the column has converged, and `column_two_liquids` names the stages. It is a warning and not an error: saved files keep their results, and a split near the condenser often leaves the rest of the column usable. A three-phase column is a task of its own (T1290).

## D591 — Published columns with an unknown number of ideal stages (Claude, Duet; T526, T527)

Field tests give trays, not stages. The cases take one ideal stage for three trays of an oil absorber and one for each tray of a large light-hydrocarbon splitter, and say so. The stage number is not adjusted until the products agree; what depends on it is marked as a known gap with its cause.

## D660 — Liquid enthalpy from liquid data (Claude, Duet; T1260)

With activity coefficients, the enthalpy of a liquid followed from the vapour pressure and an ideal gas (Gibbs–Helmholtz). That is consistent, but it puts the non-ideality of the vapour into the heat capacity of the liquid: 9 % too little heat for water between 300 and 400 K. The liquid now takes its measured heat capacity, and one heat of vaporization, at the normal boiling point. The price is a small difference between fugacities and enthalpies, 0.2 % of the heat of vaporization of water at 25 °C and 4 % at 150 °C; the fugacities alone decide which phase is stable.

- Where the heat of vaporization and the vapour pressure differ by more than 10 %, the vapour pressure decides, as before. This keeps carboxylic acids as single molecules in the vapour, which the heats of reaction rely on.
- Henry solutes, and components without a usable heat capacity of the liquid, keep the older equation.
- Heats of liquids in saved files change with IDEAL, NRTL, Wilson, UNIQUAC, UNIFAC, Margules, van Laar, regular solutions, Flory–Huggins and own K-values: water about +10 %, organic liquids +2 to +15 %, heats of vaporization at 1 atm −1 to −6 %. The files stay readable. An option for the older values would keep a known error alive.
- Cubic equations stay as they are. A correction would break the relation between their enthalpies and fugacities, on which compressors and flashes under pressure rest. The app names the error where a stream is liquid water and points to the enthalpy of the ideal package.

## D661 — Phase of a multiparameter equation (Claude, Duet; T1261)

`thermo` names a single phase from derivatives of the pressure. Cold water hardly expands, and that test calls it a gas. GERG-2008 now names the phase from the reduced density, and calls everything above the reducing temperature a gas, as the engine already does for single phases. A gas root counts only if the pressure rises with density all the way from zero.

## D680 — Gas treating with the published engineering models (Claude, Duet; T352 to T354, T356, T357)

- Amines use Kent and Eisenberg's model, sour water the SWEQ model of the EPA. Both take apparent equilibrium constants instead of activity coefficients. Newer models (electrolyte NRTL, Pitzer) are better, but need tables of parameters that could not be opened; the answers say how far the simple ones are off.
- The constant of MDEA was fitted here to five measured pressures, in the form Kent and Eisenberg used. The true dissociation constant (Posey) was tried first and gave loadings up to 25 % low.
- TEG uses its own two-component Peng–Robinson equation inside the tool, because the published interaction parameter belongs to the constants of that paper, not to those of our data base.
- Solids are found from equal fugacities with the property method of the flowsheet. Dry ice needs an equation of state; other solids work with the common activity models too. A result with solids stays on the Analysis page for now (T1280).

## D681 — Heats of salt solutions from the same model as their solubility (Claude, Duet; T346, T348 to T350)

- The heat of crystallisation, dilution and reaction is the temperature derivative of the Gibbs energy of the Pitzer model, not a table of heats. Heat and solubility then belong to one Gibbs energy; the price is a heat of solution of KCl 6 % above the measured one.
- Electrolyte NRTL keeps the published numbers of Chen and Evans for NaCl and KCl and gets our own fits to Hamer and Wu for 15 more. Tables with fitted parameters of others could not be opened; a fit to open measurements can be repeated with the tool.
- The brine unit of the flowsheet stays as it is: its duties are T347. It can take `calc/electrolyte_flash.py`.

## D640 — An extrapolated stream may not stop a run (Claude, Duet; T518)

Wegstein's and Broyden's methods extrapolate the component flows, the enthalpy flow and the pressure of a tear stream. The result need not exist, or a unit can refuse it, although nothing is wrong with the flowsheet. The run then goes back to what the units gave in the last pass, forgets the points of the extrapolation and goes on with a plain step. Only a stream that the plant itself produced can end a run. The temperature of an extrapolated stream is first sought near the last one (secant method, a few P–T flashes), which halves the flash work of large loops; the general P–H flash follows where that fails.

## D641 — Wegstein first, then Broyden (Claude, Duet; T518)

Wegstein looks at each variable alone. It is the quickest method for one loop and slow where loops feed each other (96 passes for five coupled loops, Broyden 37). A loop that is still open after 25 iterations goes on with Broyden, but only if its changes are getting smaller: in a loop without a way out for a component Broyden would jump to an end that does not exist, and the diagnosis "component builds up" would be lost. Every example converges in fewer than 25 iterations with Wegstein, so their results come about as before.

## D642 — Two loops without an answer say so (Claude, Duet; T518, T960)

- A tear stream that returns at a pressure lower by the same amount in every pass has no steady state. The error `recycle_pressure_falls` names the stream; before, only the unit that got no pressure in the end was named.
- Newton's method accepted a loop from which nothing can leave: from a Jacobian that was singular but for round-off it stepped to a recycle so large that the feed was within the tolerance. Pivots below 1e-8 of a difference Jacobian now count as zero.

## D643 — Several steady states (Claude, Duet; T517)

- An adiabatic or cooled stirred tank with one reaction is searched for all its steady states; inside a recycle this happens once, after the loop has converged, and changes no result. If there are more, the unit warns with their temperatures. The run keeps showing the cold one, as before; the option `steady_state: "hot"` chooses the burning one. A feed that lights by itself, which the solver could not solve, is now found by the same search.
- For loops the simultaneous solution has a search from other temperatures of the tear streams. It is an option because it costs several solutions.

## D644 — The optimiser says what is missing (Claude, Duet; T520)

When no point meets the constraints, the message names each limit that the closest point breaks and by how much. When the direct search is still moving at its end, a method with slopes (SLSQP) goes on from there; problems that had come to rest take the same steps as before.

## D662 — One place for transport properties (Claude, Duet; T374 to T376)

`adapters/transport.py` wraps the mixture models of `thermo` in the correlations package, so streams, exchangers, lines, columns and relief tools read the same values and none needs a change of its own. Pressure acts on gases through the density of Peng and Robinson's equation, whatever the property method, and on liquid volumes from 10 bar on; below, liquid volumes of saved files stay as they were. Viscosities, conductivities and what follows from them (film coefficients, pressure drops) change slightly in saved files, by the amounts in `docs/VALIDATION.md`. In the kept files of two plants under pressure the density of liquids moved by up to 0.7 % and the viscosity of gases by up to 15 %; flows, temperatures and duties stayed the same (`TRANSPORT` in `test_saved_files.py`).

Water keeps its low-pressure viscosity under pressure because Lucas' equation, made for ordinary liquids, moves it the wrong way. The surface tension of water with alcohols, acids and ketones uses Tamura's equation; two open papers print it, and the ethanol data confirm its constant and its units.

## D663 — Audit of constants and heat capacities (Claude, Duet; T372, T373)

`thermo` takes the first value of a fixed list of tables. An audit of the 1,347 components of the index looked for values that cannot be right: a liquid with less heat capacity than its gas, Pc·Vc/(R·Tc) far from 0.27, a critical temperature below 1.2 times the boiling point, a vapour pressure from Peng and Robinson's equation that is not near 1 atm at the boiling point. A correction was made only where another table or measured vapour pressures give the value; the rest is T1273.

Liquids without both carbon and hydrogen take Rowlinson and Poling's estimate instead of Dadgostar and Shaw's, which was made for organic liquids: against data of 33 such liquids the median error falls from 57 % to 2 %. If the value measured at 298.15 K is more than 25 % away it is used as a constant. Corrected constants enter `thermo` where it looks them up (`adapters/correlations.py`), so every property follows. Results of saved files with these components change.

## D592 — Which of two dense phases is the gas (Claude, Duet; T521, T1293)

Above the critical pressure `thermo` can call both phases of a flash liquids. The outlets of a drum are "vapour" and "liquid", so one of them must be chosen. A phase above its pseudo-critical temperature (Kay's rule) is a gas; the engine already uses this rule for a single supercritical phase. If one of the two phases meets it, that phase is the vapour outlet: dense CO₂ over water at 50 °C leaves at the top, as in an absorber or a separator. If none does (liquid CO₂ over water at 25 °C), both liquids leave through the liquid outlet with the composition of the feed and a warning points to the decanter. Results where one phase was missing change; all others stay.

## D593 — A drum says when its liquid would split (Claude, Duet; T523, T1294)

The flash drum calculates one liquid. With activity models that can split, the liquid is now tested like that of the columns (D590), and `flash_one_liquid` says that the temperature and the vapour can be wrong. It is a warning, so files keep their results. The Validation Center compares boiling points of two liquids with a small search of its own (`"liquids": 2` in a bubble case): both liquids boil at one temperature, so the liquid is split, the water-rich part is boiled alone, and the split is repeated at that temperature.

## D760 — DWSIM is compared with on every pull request, from a record (Claude, Duet; T945 to T947, T952)

The `dwsim-smoke` workflow starts DWSIM itself and runs only when the adapter changes, so a change of the engine was not compared with it. `engine/tests/data/dwsim_shadow.json` keeps what DWSIM 10.3.0 printed for the 27 cases of `scripts/dwsim_shadow.py` (run 51510166640, five digits), and `test_val_plants.py` holds the engine against it. The record holds numbers of a run, no code and no data of DWSIM. Whoever changes a case of the script has to renew the record from a new run.

## D720 — Reference programs for the property methods (Claude, Duet; T588–T607)

The tests of the equations of state compare with numbers from CoolProp 8.1.0 (reference equations of the pure fluids) and NIST's `teqp` 0.23.2 (GERG-2008, Lee–Kesler–Plöcker). The numbers stand in the tests with the program and version; neither program is installed in CI or used by the engine. Cubic equations, PSRK's mixing rule, Grayson–Streed and the two-constant activity models are written out a second time in the tests.

Two results of Lee–Kesler–Plöcker are wrong and stay visible as known gaps with a limit that must not grow (T1310, T1311). They are not fixed here: the first needs another form of the equation, the second parameters whose source is not at hand.

## D700 — Coefficient of the D86 conversion from 90 to 100 % (Claude, Duet; T581)

The module cites Riazi's Table 3.7 for constants in kelvin (the book was not opened for this check). Five of the six coefficients are those of the API method converted from °F, the last (0.1403) is not: 0.11798 for °F gives 0.1740. Two other sources (Fahim et al. 2010, Table 3.3; Jechura, Colorado School of Mines, with a worked example) have 0.11798, so 0.1740 is used. Only assays with points above 90 % change: their end point rises, by 20 K for a gasoline. Documents keep the cuts that were made before.

## D495 — A second fit of Fair's entrainment chart (Claude; T714)

The fit of Ogboja and Kuye (1990) is up to 36 % off the chart it describes between 60 and 80 % of flooding (Souza, Bagajewicz and Costa, Ind. Eng. Chem. Res. 64 (2025) 2256, table 13). Their own fit follows the chart within 3 % and is offered beside it as `souza_2025`. It exists only from 30 to 90 % of flooding, so other values are refused instead of extrapolated. The older fit stays, because saved requests name it. The distance between the two fits agrees with the published error at all nine shares of flooding, which checks both transcriptions.

## D496 — Solids in the search for phases, and dry ice below 154 K (Claude; T358)

`solid_flash` found the solids one after the other around a flash with one liquid. Solids are now a ceiling for the potential of their component in the search for vapour and two liquids (`adapters/phase_split.py`, `with_solids`), so all phases come out of one convex problem. The flash of the streams uses the same code without a ceiling and gives the same results; a phase that turns from liquid to gas while it settles is now named again, and a liquid of large molecules under pressure is told from a gas by its critical volume. The equation for the sublimation pressure of CO₂ ends at 154 K; below, the polynomial of Fray and Schmitt (2009) continues it, because liquefied natural gas is colder than that. The k_ij of methane and CO₂ was left alone although 0.12 fits the solubilities of dry ice better: it would change every flowsheet with these two.

## D497 — Several steady states of columns and of tanks with several reactions (Claude; T1230)

- **Columns.** The search follows the curve of one specification with the arc length as parameter (`column_states.py`), so it passes the turning points where Newton's method fails. Every crossing of the wanted value is solved again by the column itself. It is an option (`steady_state`: `first`, `cold`, `hot`), because it costs several solutions and most columns have one state; results of saved files do not change. The states are ordered by the mean temperature of the stages, as the tanks are by theirs. The middle one can be read in the warning but not shown: such a state is unstable in most columns. Inside a recycle only the first pass searches; the others start from its profile and stay in its state.
- **Mass of the reflux** is a new specification of the columns. Real columns control mass or volume, and even an ideal mixture can then have several states.
- **Start from heat.** Columns given by the heat of the reboiler or the boil-up now have one more start: the distillate is moved until the heat fits.
- **Tanks.** With several reactions the search goes over the temperature instead of the extent, because the mole balances have one unknown per reaction but the energy balance has one in all. The coldest and hottest possible temperatures come from a linear programme over the extents.

## D498 — Loops start where the user gives values, and columns in a loop from their last pass (Claude; T1033)

- **Tear streams.** If the user gave a full state for inner streams of a loop, these streams are the tears, when they open the loop and are not more than the program would need itself. Before, the values were ignored if the program cut the loop elsewhere, and a column downstream could start without a feed.
- **Columns.** From the second pass on, a stage column starts from its profile of the pass before. If Newton's method fails from there, the feeds go from the old to the new ones in steps, so that the column does not jump to another steady state. If that fails too, the usual starts follow.
- **Last start of a column.** It is solved for an easy specification and then follows the curve of the wanted one by arc length (`column_states.follow`). This replaces the search by distillate rate of D497: near a sharp front the rate of a product says nothing about where the front is.

## D740 — Heat capacity of hot gases (Claude, Duet; T621, T1320)

The first choice of `thermo` for about 100 common gases is a polynomial from the reference equation of state. It ends between 300 and 825 K for most of them, and `thermo` goes on along its last slope. At 1000 K ethylene was 17 % too high, butadiene 27 %, acetylene 45 %, methane 3 %, benzene 4 %; heats of cracking, reforming and combustion and equilibrium constants followed. Above its last temperature the polynomial is now joined to TRC's or Shomate's equation, whichever is closer there, and for dimethyl ether to NASA's coefficients. Below the join nothing changes, and the enthalpy has no step.

Results of hot flowsheets change: nine kept files are listed in `test_saved_files.CORRECTED`. Two comparisons with CHEMCAD became known gaps with their cause (`validation/hda-chemcad.case.json`, `validation/dme-reactor.case.json`); for the HDA reactor NASA's data confirm the new value within 0.2 %. The two tests that repeated these comparisons now compare with NASA's data; no limit was widened.

## D741 — Polar parameters in Brokaw's equation (Claude, Duet; T622, T1324)

`thermo` passes the molecular diameters (about 3.8 Å) where Brokaw's equation needs the dimensionless polar parameter δ, which is zero for non-polar gases. Mixtures came out too viscous: nitrogen with carbon dioxide 4 %, hydrogen with carbon dioxide 12 %. `adapters/transport.py` calls the equation itself with δ from dipole moment, boiling point and liquid volume. The result follows the values printed in NASA TN D-4496.

## D742 — Critical point of a phase envelope (Claude, Duet; T638, T1322)

The point where the dew and the bubble curve meet was read from a straight line between two traced points, up to 0.9 K and 1.2 % off. It is now a cubic with the slopes at both points; the critical conditions of Heidemann and Khalil, solved elsewhere in the engine, agree within 0.05 K.

## D701 — Density of liquids between 0.9 Tc and the critical point (Claude, Duet; T1300)

The density correlations end at 0.9 Tc and were extrapolated: water 21 % too heavy at 640 K. Above the end the density now follows ρc + (ρ0 − ρc)·((Tc − T)/(Tc − T0))^β, with β from the slope of the correlation at its end. The volume of the equation of state was the alternative; cubic equations are 6 to 20 % off there.

## D721 — Lee–Kesler–Plöcker in reduced temperature and pressure, with its pair parameters (Claude, Duet; T1310, T1311)

Both fluids are taken at one Tr and Pr, as Lee and Kesler wrote it, no longer at one reduced volume as in `teqp`. Where one fluid has no liquid or gas at that state, its isotherm goes on from the spinodal with constant volume, which keeps ln φ, V and H consistent. The tests against `teqp` are gone with the form that they tested; the equation of 1975 written a second time takes their place. κij: the published table, read from ThermoPack (Apache-2.0, attribution in `data/lkp_pairs.py`); its value for propane with nonane does not fit its neighbours and is left out. Hydrocarbons outside the table get an estimate from the trend of the table with Tc·Vc, marked as such. Hydrogen uses effective constants (43.6 K, 20.5 bar, ω = 0). They were not read in a source; they are kept because GERG-2008 and measured solubilities lead to nearly the same values (44.2 K, 20.6 bar).

## D722 — Bubble and dew points are tested for equilibrium (Claude, Duet; T1295)

For the equations of state that `thermo` does not know, its answer at given T and vapour fraction 0 or 1 is accepted only if Σ K x = 1. Otherwise successive substitution follows the line from low pressure, and an error says that the mixture is above its critical point.

## D743 — Own Wilson parameters for ethanol and water (Claude, Duet; T1323)

ChemSep's set comes from one pressure and has the wrong slope with temperature. A fit of all four constants to 50 measured points from 13 to 101 kPa replaces it. A file with own values for the pair keeps the table against which they were entered.

## D790 — Five pairs whose only measurements are contradicted (Claude; T608, T610 to T612)

Activity coefficients at infinite dilution from other laboratories differ by a factor of 3 to 20 from what the fitted parameters of five pairs give (list `CONTRADICTED` in `engine/scripts/thermoml.py`, comparison `check_activity.py`). The articles behind them are left out, and the pairs go back to estimates. A pair counts as contradicted if every method misses by more than a factor of 2 after an allowance of 25 kJ/mol for the distance in temperature. That rule was written after the comparison; the gap between the five (1.16 to 1.39) and all others (below 0.51) is why it was not made finer. All other parameters are unchanged.

## D791 — No Henry's constant from data near the critical point of the solvent (Claude; T616)

Points above 0.85 Tc of the solvent are left out. There the solvent expands, ln H turns, and an extrapolation to room temperature was wrong by a factor of 5 for propane and butane in methanol.

## D792 — IUPAC evaluations replace single articles in the Henry table (Claude; T616)

For 13 pairs the Solubility Data Series gives an equation or value from all measurements known then. It takes the place of the points of the archive. Only the numbers of the equations are taken, with the volume as reference; pages were checked by eye because the scans read badly.

## D793 — The HDA example no longer sets the k_ij of hydrogen to zero (Claude; T537)

The file had zero for every pair "because that reproduces the stream table". For hydrogen it does not: its amount in the light ends was up to 72 % off. With the engine's k_ij for benzene (fitted to measurements) and toluene (E-PPR78) it is within 7 %, and two known gaps of the Validation Center are gone. The k_ij of methane stays zero, although measurements contradict it, because CHEMCAD's table is met only so. Files that users saved keep their own values.

## D800 — Published rate laws keep their negative orders and energies (Claude; T297, T220)

Laws from articles lump adsorption steps into the rate constant: methanol synthesis has an activation energy of −36.7 kJ/mol, steam reforming a power of −2.5 of the hydrogen pressure. Rewriting them would change the source, so CSTR, PFR and packed beds take negative orders and energies. Such a law has no finite value where that substance is absent; the reactor then refuses the feed (`order_needs_component`) instead of starting from an invented trace. While a recycle iterates the check waits, because the loop may bring the substance. With an equilibrium factor a reactant may have an order below its stoichiometric number, as long as one reactant has a positive order. The library holds the numbers as printed and converts units in one place. Only articles under CC BY are used; a methanation law under CC BY-NC was left out.

## D801 — Equations of metal properties are stored as points (Claude; T306)

NIST prints fits of up to nine coefficients. They are evaluated at round temperatures inside their range, so that every record has the same form and nobody extrapolates a polynomial. Expansion is given as the mean coefficient from 293 K, the number a designer uses. Values that only one garbled scan supports were left out: other alloys of the 1961 paper, tensile strengths of NASA TN D-7532 and the expansion of structural steel. The stiffness of structural steel stops at 400 °C, where two NIST models still agree within 5 %.

## D802 — DWSIM results are cases of their own kind (Claude; T315C)

Eight results of DWSIM 10.3.0 that this project ran itself are in the Validation Center as `simulator` cases, with the same binary parameters on both sides. They show agreement of two programs; the source line says so. The run is linked; no DWSIM code or data was copied.

## D761 — The reflux of the shortcut column is liquid (Claude, Duet; T1292)

With `condenser_temperature` the reflux had the state of the distillate; with a vapour distillate the duties were close to zero. The reflux is now the liquid of the drum, or the liquid in equilibrium with the distillate at its dew point. The benzene column of the HDA plant, whose distillate carries some gas, changes by 0.15 %.

## D762 — The end of a full vessel is located (Claude, Duet; T1271)

The share filled is an event of the integrator like the other limits; the run ends at the moment the vessel is full, whatever the accuracy.

## D830 — One density of liquids (Claude; T1071)

Streams, pumps and exchangers took liquid volumes from correlations below every critical temperature, because cubic equations of state are poor there. Pipes, line manifolds, pressure networks, the pump and network tools, valve and vessel sizing, column hydraulics, batch and liquid reactors and the order of two liquids in an extractor took the equation itself: 850 instead of 997 kg/m³ for water at 25 °C with Peng–Robinson. All now use `_Thermo.liquid_molar_volume`. The price is that volume and fugacity of a cubic equation no longer belong to one function in these units; that was already so in the stream table. TCPR, BWRS, GERG-2008 and IAPWS-IF97 keep their own volumes.

## D831 — Logarithmic mean in a slice of packing (Claude; T1071)

With the mean of both ends as bulk, a slice of more than about two transfer units needs a negative outlet, so high slices and very pure products did not converge. A component that a phase loses now counts with the logarithmic mean, which is exact for an exponential profile and never negative; one that it takes up keeps the arithmetic mean, because its inlet may be zero. Value and slope agree where both ends are equal, so the error still falls with the square of the slice. A share that follows from the transfer units of the film alone was tried and rejected: beside a changing interface it understates the separation of a distillation many times.

## D820 — Gas over a salt solution is ideal and holds steam, CO₂ and NH₃ (Claude; T1340)

Solution, crystals and gas are brought to equilibrium with Pitzer's activities and the Henry constants that belong to the same tables (PHREEQC), not those of `henry.py`. The gas is ideal: at 5 bar CO₂ is some 3 % away from that, and a warning says so above. The unknown is the volume of the gas, because the pressure then has one root. A gas leaves only if its component is in the list; otherwise a warning names it.

## D821 — Ammonia gets interaction terms from a second source (Claude; T1340)

The tables of PHREEQC have none for ammonia with itself, and the pressure over strong ammonia water came out up to 55 % too low. The terms of Clegg and Brimblecombe (1989), as listed by Marion et al. (Icarus 220 (2012) 932), bring 19 measured points within 10 %.

## D822 — Double salts are components, and count in water as the salts they are made of (Claude; T1341)

A crystal of carnallite is one component of the stream; dissolved it is KCl and MgCl₂. The cost of writing a solution with a double salt is a little higher than with its parts, so it appears only as a crystal. Only salts whose constant and heat both have an open source were taken.

## D823 — Syngenite takes another constant than PHREEQC (Claude; T1341)

PHREEQC gives log K = −6.43 at 25 °C; ColdChem −7.47, Thermoddem −7.44 and Cemdata −7.20 agree with each other. ColdChem's equation is used; it gives 4.1 % K₂SO₄ beside gypsum at 40 °C where a patent reports about 4 %.

## D824 — A step past neutralisation is read as the opposite reagent (Claude; T1342)

With every stream as an unknown, a step of the solver can give a negative flow of acid. Cutting it to zero lost ions and stopped the solution. Such a stream is now rewritten with the same ions first (less acid is more base). Streams without negative flows stay untouched, because a gas beside a solution must not be written as dissolved.

## D810 — Gases in water follow IAPWS (Claude; T1346)

Tests over the whole temperature range showed Henry's constants in water up to 22 times too high at 200 °C, because fits near room temperature were extrapolated. For the 14 gases of the IAPWS guideline G7-04 its equation comes first (built by `scripts/build_henry_iapws.py`, own fit of the form the engine uses, within 0.22 %); Sander's compilation and ChemSep serve the rest. The limit of the PSRK test for nitrogen at 25 °C went from 25 to 26 %, because its reference value changed.

## D811 — Pairs without a table follow PC-SAFT before UNIFAC (Claude; T1345)

The k_ij of Rehner, Bardow and Gross were in the engine for PC-SAFT only, though they carry measurements of some 6,800 pairs. An activity model without a table for a pair is now fitted to the liquid of PC-SAFT with that k_ij, and a cubic equation without ChemSep or E-PPR78 takes the k_ij whose liquid is nearest, instead of zero. Against measurements at infinite dilution that no fit had seen, the median error in ln γ falls from 0.31 to 0.20. Pairs with water keep UNIFAC (or zero): there PC-SAFT was worse, up to a factor of 90. Two pairs whose boiling points D790 found contradicted are left out too. The source stays "estimated", because the parameters of the chosen model were not fitted to measurements themselves. Results of flowsheets with estimated pairs change; values saved in a file do not.

## D812 — A warning 50 K outside the measurements of a pair (Claude; T1345)

The limit is where the typical error of γ passes 10 % (figures in `docs/VALIDATION.md`). It counts only for streams whose composition follows from an equilibrium, and only for parameters fitted by this project, whose temperatures are known. A cold liquid feed gives none: nothing separates there. The warning does not change a result.

## D780 — Salts, acids and bases are components; the ions follow (Claude; T359)

PITZER flowsheets take water with the salts, acids and bases of a list, and a stream keeps them as its components. The solution, its pH and all species are calculated from them. One solution can be written with several sets of components (HCl and NaOH, or NaCl and water), so every solution is written in one way: the set of flows that costs least, where free acids and bases cost most and salts least. Neutralisation and precipitation then show in the flows, streams can be added and compared, and both solvers can use them as unknowns. A crystal that could form but is not in the list stops the calculation with its name; leaving it out silently would give a supersaturated solution. Balances of a unit show what a reaction made beside what is missing.

## D781 — Heats of crystals come from tables of enthalpies of formation (Claude; T359)

Before, the heat of solution came from the slope of the solubility constant, which was 6 % off for KCl. It now comes from the enthalpies of formation of crystal and ions (CRC Handbook; hydrates from U.S. Geological Survey Bulletin 2131). Where the tables have no value the slope is still used and the result says that it is an estimate. The solubility constants follow their own data over temperature; both agree within 1 to 2.5 kJ/mol for the salts that have both.

## D782 — A second liquid in cold mixtures (Claude; T1070)

Nitrogen and similar gases can form a liquid of their own only near or below their critical temperature. The search for two liquids tried its pairs at 280 K and above and never saw them, so cold mixtures with ammonia or ethane lacked a phase. Such pairs are now tried at 0.6 and 0.85 of the lower critical temperature, and count only below 1.05 of it: warm natural gas keeps the fast flash. A phase with one volume root counts as gas only if it can also be compressed; cold liquid at 100 bar has a P V/RT like a gas. This replaces the critical volume of D496 as the criterion: it also holds for liquids of large molecules, and dense hydrogen stays a gas. A flash at a given vapour fraction whose phases do not add up to the mixture is rejected and solved again with flashes at given temperature. The vapour fraction can be the same over 50 K where one component is all liquid and the rest all gas; the flash may then return any of these temperatures.

## D840 — Frozen components leave a drum by an outlet of their own (Claude; T1301)

The freeze-out drum solves gas, up to two liquids and pure solids (`calc/solid_flash.py`) at a given pressure and temperature or duty, and has an outlet for the solid. That stream is marked as frozen: its enthalpy, entropy and density are those of the solid. Only a product or a heater accepts it, since no other unit has an equation for a solid of a component; everything else is refused with a message instead of being calculated as a liquid. Other units keep the warning `stream_freezes`. Mixed crystals and frost on walls are left out.

## D841 — Hydrate beside ice, and no refit to the new measurements (Claude; T1302)

Below the point where water would freeze, the activity of the water is that of ice, from the heat of fusion, the heat capacities and the volumes; the Langmuir constants stay those of NeqSim. About ninety measured points were added. The largest differences (gas with 70 % ethane 1.7 K low, much nitrogen at 5 MPa 1.5 K low) are written down as gaps and not fitted away: the data are few and come from one laboratory per system.

## D763 — Every stream is asked whether it freezes (Claude, Duet; T1280)

After the flowsheet has converged each stream is tested with the fugacities of `calc/solid_flash.py`; a component whose solid would form gives a warning with its streams. The result itself does not change. Methods without fugacities of a liquid or with salts of their own (KVALUE, GRAYSON, IAPWS97, PITZER) are left out, and so are components without melting point or heat of fusion. A separate outlet for the solid is T1301.

## D764 — Hydrate of gas mixtures (Claude, Duet; T355)

Van der Waals and Platteeuw with the Langmuir constants and lattice data that NeqSim ships (Apache-2.0), SRK for the gas and Henry's constants for the gas in the water. Pressures agree within 4 % with measurements for methane (273 to 293 K) and carbon dioxide, and within 7 % for carbon dioxide with 10 % methane up to 282.6 K; at 285 K, close to the point where the gas condenses, the model is 20 % high. The nitrogen mixtures of the same article (Energies 11 (2018) 1984) were measured in a closed vessel with excess water, where the gas differs from the feed that is printed; they are not used as a reference. The table for pure methane (T195) stays.

## D765 — One place for an equation, the choices stay with the caller (Claude, Duet; T1330)

Gnielinski, Petukhov's friction factor and Ergun are in `flow_correlations.py`; the callers import them. What differs between the callers is not the equation but its use, and that was left as it is, because the results must not change:

- shell and tube: from Re 2300 to 10⁴ with the friction of a smooth wall, laminar flow below, Dittus–Boelter above;
- double pipe: smooth wall, from Re 4000, linear to the laminar value at 2300;
- reboiler tubes: from Re 3000 with the friction of the rough wall, Nu = 4.36 below.

So one fluid in one tube gets different coefficients: at Pr 5 the default roughness of the reboiler (0.046 mm in a 21 mm tube) gives 2 % more than the smooth wall at Re 5000 and 10 % more at 20 000. The equation was made for smooth walls. Whether the three should agree changes results and is the maintainer's decision.

## D766 — The liquid film of the reboiler is that of a smooth wall (maintainer; written by Claude, Duet; T1331)

Decided by the maintainer on 26 December 2026 on the finding in D765: in the tubes of thermosiphon and forced-circulation reboilers Gnielinski takes Petukhov's friction factor, as in the two exchangers. The equation was made for smooth walls. The pressure drop keeps the roughness, and the three lower limits of Re stay as they are.

The liquid part of the tube now takes more of the length, and the start of boiling is located to one step only. With 40 steps the duty of the test case was then 1.04 % from that with 160, over the 1 % the test allows. The tolerance stays; the tubes are divided into 80 steps instead.

## D702 — The browser unpacks the Python packages (Claude, Duet; T1304)

Pyodide's `loadPackage` and micropip unpack with Python, after Python has started, and load every extension module of a package. The worker now reads the wheels itself with the zip reader of the app (`lib/zip.ts`) and writes the files into Python's file system before the first import. Versions and checksums still come from `pyodide-lock.json`. Pyodide does not know these packages as loaded, so `pyodide.loadPackage` must not be mixed in for the same ones. Tests, type stubs and headers of the packages are left out.

## D703 — Compiled Python is made once, when the site is built (Claude, Duet; T1305)

The wheels hold source text, so every first visit compiled about 900 files, 4 to 6 s on the machines measured. The build now does it with the same Pyodide and ships the result (12 MB). To keep the first download from growing, the largest table of `chemicals` (names of 70,000 rarer substances, 12 MB) is split off. The library reads it only when the smaller tables do not know a name; the worker then fetches it while Python waits, and otherwise it is stored after the start for use without a network. If it cannot be fetched, the calculation fails with an error instead of answering "not found". File names change with the versions of the packages and the text of the engine, so a new version of the site fetches only the 1 MB of the engine again. A build without a network still works, without the pack; CI refuses that.

## D704 — SciPy follows after the start (Claude, Duet; T1306, T1307)

SciPy is the largest package, 14 MB, and was two thirds of the import time of the engine. `thermo`, `chemicals` and `fluids` import it only inside functions, so the engine now does the same, and `tests/test_start.py` keeps it that way. The worker reports the engine as ready without SciPy, downloads it when the other packages have arrived, and imports its common modules one by one so that a calculation asked for meanwhile goes in between. If something imports SciPy before its files are there, a finder in `sys.meta_path` fetches the wheel while Python waits: slower once, never a wrong answer or a missing module.

## D723 — Faster only where no bit changes (Claude, Duet; T1313, T1314)

The maintainer asked for shorter solution times without other results. Two ways were possible: better starting values and fewer iterations, which move the last digits of every answer, or the same operations with less around them. The second was taken. `adapters/quick_phases.py` repeats the arithmetic of `thermo` for ln φ of Peng–Robinson, Soave–Redlich–Kwong, NRTL and UNIFAC in its order, without the derivatives, enthalpies and objects that nobody asks for at a trial composition; other models go on through `thermo`. The two-liquid search and the salt equilibria do short sums on plain numbers where that is exact, and leave products of matrices, logarithms and exponentials to numpy as before.

The price: these functions depend on how `thermo` 0.6.1 calculates. `test_quick_phases.py` compares them bit by bit with the installed version, so an update of `thermo` that changes its arithmetic fails there first. Times and what was left out: `docs/SOLVE_TIMES.md`.

## D744 — CoolProp is not added to the engine (maintainer; written by Claude, Duet; T1325)

Decided by the maintainer on 26 December 2026 after a trial on a branch that was not merged (#365). It would make every start of the site about 5 s longer and take 50 MiB more memory and 10.4 MB more download, while the accuracy gained matters for refrigerants only: the gases have GERG-2008 and water has IF97. 24 tests with 174 cases use its numbers as an independent reference and would no longer be one. CoolProp may be used for reference values in tests, written down as numbers; the engine must not import it, and it must not be installed beside it, because `thermo` then uses it unasked. Measurements and the list of tests: `docs/COOLPROP_TRIAL.md`.

## D745 — Liquids under pressure above 0.95 Tc by Lee and Kesler (Claude, Duet; T1326)

COSTALD's equation for pressure was dropped at 0.95 Tc, because it runs away near 0.985 Tc, and the liquid kept the density of the boiling liquid at every pressure: up to 39 % too light against measurements. Now the ratio of volumes is COSTALD's at 0.95 Tc times what the equation of Lee and Kesler adds between 0.95 Tc and T, at the same distance from the vapour pressure. It uses only an equation the engine has and no fitted constant, and nothing below 0.95 Tc changes.

Tried and rejected: COSTALD itself further up (fails from 0.97 Tc); the ratio of Peng–Robinson (up to 40 % off close to Tc); both fluids of Lee and Kesler at one reduced pressure (one of them is then a gas for polar and heavy components, and the density falls with rising pressure); an additional correction to the volume of the boiling liquid that fades with pressure (1.9 instead of 2.5 % on average, for a constant that would have to be fitted). Errors of COSTALD just below 0.95 Tc carry over: water stays 7 to 12 % too light at 10 Pc; use IAPWS97.

## D767 — A run with missing inputs is not a run that did not converge (Claude, Duet; T1333)

A new user who pressed Run too early read "Not converged" and looked for a numerical problem. When the engine refuses a flowsheet because an input, a connection or an outlet is missing, the state now says "Inputs missing"; "Not converged" stays for calculations that were tried. *Next input* and the count of missing inputs put the cursor into the first empty field that would do. A unit added by click takes the next free place instead of an offset of 24 px, and the view does not move to the first unit of an empty sheet, which made it jump away from where it was dropped. The way to specify that was chosen without a value (temperature, duty) is kept for the visit only: the file format has no place for a specification without a value.

Not changed, because it is a choice of the maintainer: the component search knows English names only, and the settings window opens on what is special to the equipment (T169).

## D768 — The trial of the site runs on GitHub, by hand (Claude, Duet; T1332)

`web/scripts/try-site.mjs` uses the published site as a visitor does and reads the engine's answers with every digit from the messages between page and worker. It is not part of the checks of a pull request: it takes about ten minutes of machine time, depends on the network, and tries what is live, not what a branch changes. `e2e/` stays the check of a change. The workflow is started by hand and accepts a commit to compare with; it builds that commit itself, so no stored numbers have to be kept up to date. A number that moved is listed but does not fail the run, because a correction moves numbers on purpose; an error on the screen or in the console does.

A tool of the Analysis page is tried with its own starting values. Where these are empty because the app has no sensible value (prices, measurements, limits), the script notes the reason and enters nothing.

## D705 — Turkish component names beside the English index (maintainer's request; written by Claude, Duet; T1308)

The maintainer asked for Turkish names in the component search. They are a table of their own, `web/src/data/turkish_names.json`, by CAS number, and not part of `components.json`, which a script builds from `chemicals`. The Components page fetches the table when it opens, so the start of the site does not grow; until it is there, or if it cannot be fetched, the English search works as before.

Only the lists of the Components page show the Turkish name, with the English one beside it. A component is added with the English name as before, because its id is made from the name and streams, reactions and parameters refer to that id; a file made in Turkish is the same as one made in English.

The search levels I, İ, ı and i, the other accents, capitals, spaces, hyphens and the spellings *hekzan* and *heksan*. A name that was typed in full comes first. A test checks that every English name still finds the same component first.

Every name has a source that gives it for that CAS number (`docs/TURKISH_NAMES.md`): Turkish regulations, the safety cards of ILO and WHO, a ministry's catalogue, and for everyday names two product lists. Names without one are listed there and left out.

## D706 — The settings window opens on the inputs while one is missing (maintainer's decision; written by Claude, Duet; T1309)

The settings window opened on what is special to the equipment (T169), so a new drum showed vessel sizing while its pressure was still empty. The maintainer decided: while a required input is missing it opens on *Inputs* with the cursor in the first empty one, and otherwise as before.

What is missing is what the engine says. In the seconds before it is ready, the form answers with its own required groups. The tab is chosen once, when the window opens, so entering the last value does not turn the page. An input that stands on *Special settings* only (vessel sizing that was switched on, the bed of a packed bed reactor) keeps the window there, with the cursor in it. An outlet that is not connected is not an input and changes nothing.

The cursor opens the keyboard on phones and tablets, so on a small or touch screen the field is only scrolled into view.

## D850 — Product limits and integer inputs in Study (T1370)

A stream observer uses `mole_fraction.<component id>` or `recovery.<component id>` in its field. Both use fractions. Recovery divides component molar flow by its total in all external feed streams of the same trial. This excludes internal recycles. A zero denominator has no recovery.

Set `integer: true` on a bounded variable with integral endpoints. StudyRunner evaluates whole settings and caches duplicates. With only discrete variables and at most 256 combinations it checks the full grid. Larger or mixed searches sample the existing bounded optimiser and cannot certify infeasibility. The cap bounds the cost of enumeration at roughly the existing two COBYLA passes. Only an entirely solved grid can return `infeasible` within those bounds. Other failures distinguish `no_solved_trial` from `no_feasible_trial` in the issue reason.

## T1377 exploratory runs, before comparison
Patil and Jadhav Tables 1 and 3 (pp. 1626, 1629). Fix printed stage counts, feed stages, reflux and distillate rates exactly. Include both end stages, use constant pressure and OPD PR defaults. Carry saturated intercolumn liquid and close bottoms by difference. Flag flow discrepancies beyond 0.005 kmol/h per printed stream (half the last digit). Require computed balance closure within 1e-5 kmol/h, well below print precision. Report signed relative errors for duties, flag 2% for investigation (below half the reported sequence gap, far above duty rounding of at most 0.05 kW and allowing property differences). This is a screening threshold, not an uncertainty bound. Check purity against targets without relaxing them. No ranking inference.
Emtir Table 3 (p. 35): screen only for sign of total reboiler difference, requiring direct lower at every point by more than 10000 kJ/h (combined half-last-digit rounding). Use actual trays times assumed overall efficiencies 0.45 and 0.55 rounded to nearest, plus end stages. Feed at 40%, 50%, 60% of tray stack, independent by column. Use available activity packages with documented parameters. Require converged, comparable products before attributing a ranking. Missing data or failed runs leave ranking unverified.

## D851 — Prospective T1377 comparison protocol

Freeze this decision on main before any formal comparison. The exploratory outputs in #387 were already known. This is a reproducibility check on a known case, never a blind test or retrospective acceptance of that run. No limit may be widened after comparison. Record each discrepancy even if totals cancel.

**Patil and Jadhav, System 1 only** (Table 1, p. 1626 and Table 3, p. 1629). Compare the four conventional columns with Aspen Plus. Fix the tabulated feed, composition, condition, pressure, property model, condenser type, stage counts, feed stages, reflux ratios and distillate rates exactly. The count includes both ends. Use saturated liquid transfer, zero pressure drop and the engine's unmodified PR pair table. Record the actual pair sources. A different stage convention or pressure profile is a separate sensitivity case. Do not adjust specifications to fit the duties.

- For each signed condenser and reboiler duty and each printed sequence reboiler total, require matching sign and absolute error no greater than **0.02 × absolute published duty plus half the last printed digit**, in kW. Apply separately to every value. This retains the original investigation threshold within the repository's 0.5–4% simulator range (validation/README.md). Same EOS and fixed flows warrant a tighter bound than 4%. Different property banks, unreported interaction parameters, enthalpy correlations and pressure profile preclude assuming identical properties. In particular, at fixed distillate the overhead vapour scales with 1 + reflux ratio. Rounding a one-decimal ratio of 5.1 alone allows 0.05/6.1 relative variation. The 2% is an engineering comparison limit, not a statistical uncertainty.
- Keep stages and feed stages integral, zero difference. Fixed reflux and flows must equal the printed inputs (SI round-trip error only). Compare derived bottoms separately to the printed numbers, allowing 0.005 kmol/h per two-decimal output at those fixed inputs. Flag nonclosure instead of forcing both outlets. Numerical stream closure must be within 0.00001 kmol/h, well below printed resolution. Neither the heat check nor the balance check can override the other.
- Compare unrounded mole fractions directly to the published minimums. Report achieved purities and component recoveries separately. There are no published achieved values to fit. No ranking test here, and no experimental claim.

**Emtir et al. (2003), Table 3, p. 35, ranking only.** Keep the original exploratory sensitivity grid and fixed reflux ratios. Both sequences must converge and reach all three 0.99 purity targets at comparable recovery before interpreting the direction. Require the same strict ordering throughout the grid with a gap above 10,000 kJ/h, the sum of two half-digits at the table's resolution. This only guards against display rounding. Missing feed trays, tray efficiency and UNIQUAC parameters cannot be resolved by rounding. An incomplete grid, unequal separation or reversal leaves the ranking unverified. Do not rerun the exploratory grid or use it as validation. A future matched comparison requires documented recovery specifications.

## D769 — What the parts of the sequence prototype exchange (Claude, Duet; T1371)

`synthesis/contract.py` holds one structure, `Comparison`, that every part takes and returns: the problem, all candidates, and for each of them the screening, the rigorous solution, the cost and the verdict. The models refuse what the maintainer's criteria rule out, so no part can break them by accident: a number without a source, an elimination without a reason and its numbers, a candidate rejected because its solution did not converge, costs without their common basis, a rigorous result for four components or more. Reasons are codes with names; the numbers behind them are separate figures, and the texts come from templates in the report. Invented test data are marked `fixture`, so that the app can refuse to show them as a result.

A candidate is a flowsheet with shortcut columns, not a drawing: it opens, solves and saves by itself, and the rigorous part replaces the columns in a copy. The key recoveries come from the targets. Every pair of neighbours is split once in every sequence, so the same allowed losses give the same products in all of them; purity and recovery share them equally between the two splits of a component. Only the keys are counted, which leaves the products up to 0.002 short in the tests; the solution at equal purity (T1373) closes that.

All columns start at one pressure and at 1.2 times the minimum reflux. Both are inputs of the request and stay editable.

## D772 — When two sequences cannot be distinguished (Claude, Duet; T1375)

A sequence is rejected for its cost only if it costs more than the cheapest one by more than the uncertainty of the difference, √(u² + u_best²). Otherwise both are accepted and the report says that they cannot be distinguished; there is no score and no ranking inside that group. The formula is that of uncorrelated uncertainties (JCGM 100:2008, eq. 10). All candidates use the same prices and cost correlations, so a part of their errors is common and cancels in a difference. The rule therefore errs towards "cannot be distinguished". If T1374 can separate the common part, it should leave it out of `uncertainty`, and the rule gets sharper without a change here.

A verdict comes from what is stored and never from a missing result: not converged, not solved, not costed and four components or more give `undecided`, with the reason, and the report names these candidates beside the best one, because a better one may be among them. A candidate that the screening left out but that was solved all the same is judged by its solution.

## D773 — The engine reports codes, the app writes the sentences (Claude, Duet; T1375)

`synthesis/report.py` returns codes, names and figures with numbered sources, as the engine does for its issues. The sentences are templates in `web/locales/tools.json`, English and Turkish side by side, and `web/src/report/sequences.ts` fills them in the units of the user. This keeps every visible text in one place (AGENTS.md §5) and the engine free of languages. A test compares the codes and the names inside each template with `REASONS` and `NOTES`, so a new reason without its two sentences fails.

## D770 — What the shortcut screening may leave out (Claude, Duet; T1372)

A sequence is left out only when the sum of its reboiler duties, by the shortcut columns, is more than 30 % above the lowest one. The duty stands for the energy cost and, through the vapour flow, for the size of the columns; costs come with T1374. The limit is not a tolerance of the method but a margin: over the feeds of `scripts/build_screening_feeds.py` the shortcut and the rigorous ratio of two sequences never differed by half as much (`docs/VALIDATION.md`), and the other half is left for the difference between duty and cost. When T1374 gives costs, the check is repeated with them. *Done: D771 changed the measure from the duty to the cost of the utilities.*

An estimate counts only while the method's assumptions hold: relative volatility of the keys nearly constant between the ends of the column (a factor of 1.5), above 1.1, and products within 0.01 of their targets. Otherwise the candidate is kept, and it does not serve as the best one either, so a doubtful number can neither eliminate nor be eliminated.

Azeotropes and second liquids are looked for in every pair over the whole composition range, not only at the feed, because a sequence makes every pair somewhere. Where the boiling liquid of a pair cannot be calculated (a component above its critical pressure), nothing is said to be absent: the screening is not possible and everything is kept. Azeotropes of three components are searched for with activity models only; with equations of state and for four or more components they are not, and the docstring says so.

A list of components that does not follow the volatility is an error and not an azeotrope, because every sequence would be built on the wrong order.

## D771 — Screening by the cost of the utilities, and dissolved gas in the hydraulics (Claude, Duet; T1372, T1374)

**Screening.** D770 left 15 of its 30 % for the difference between duty and cost. The costs of T1374 show that this is not enough: between two sequences the ratio of the duties and that of the annual costs differ by up to 31 %, and for butane, isopentane and pentane at 0.1/0.1/0.8 the sequence with the lower duty costs 18 % more. The reason is the condenser: one sequence needs refrigerated water where the other gets by with cooling water, and cold costs more than low-pressure steam. No sequence of the test feeds was left out wrongly, but the margin was used up. The measure is now the yearly cost of the utilities of the shortcut columns, with the default prices of `utilities.py`. It follows the annual cost within 6 %. The limit of 30 % stays. If no utility fits a duty, the candidate is kept.

**Dissolved gas.** A component near or above its critical temperature has no surface tension, so a millionth of propane in a hot pentane bottom stopped the tray sizing, and with it the cost of every sequence of propane, butane and pentane. `hydraulics.py` now leaves such components out of the surface tension while they are not more than 10 % of the liquid (mole fraction). The error is small, because the flooding velocity goes with the surface tension to the power 0.2: 10 % of a component without any surface tension lowers it by about 20 %, the velocity by 4 % and the diameter by 2 %. Above 10 % there is still no answer. A component that lacks data far below its critical temperature is not left out.

## D852 — Compare the same ternary products (T1373)

Use the adjacent key losses from D769 for both trees. Reserve one part in a thousand of each allowed loss for numerical closure. The losses determine a common flow and mole fraction for each product. These design purities can exceed the requested minima when another product or a recovery is limiting. Use the existing rigorous purity specification to solve the reflux of each column for its outside product. Initial stage counts are rounded up from the shortcut with an added total condenser and a central feed stage. The reflux bracket is 0.6 to 2.5 times the estimate. If screening has no estimate, 30 stages and a reflux centre of 2 are starting choices only.

The middle cut is independent evidence. Carryover between the two outside products can displace middle component. Correct the second cut once by its component balance if recovery permits and solve again. Require every purity within 0.000005 absolute of the common design (five times the column root check, at most 0.00001 between sequences). Do not relax the user's minima. Apply the engine mass and energy tolerances to the whole flowsheet and each column. Any remaining mismatch is unresolved.

Only a material bound proves infeasibility at fixed product rates. If a component enters at F mol/s and its product leaves at P mol/s, purity cannot exceed F/P and recovery cannot exceed P/F. The evidence labelled reached in that case is an upper bound, identified by its source. An unbracketed root or a failed iteration never eliminates a sequence.

## D853 — A common costing basis and interruptible neighbourhood (T1374)

Call `cost_and_search(evaluate(screen(generate(doc, request))), operating_hours=..., capital_charge=..., relative_uncertainty=..., budget=..., stop=...)` in synthesis.evaluate after importing the generator and screen. Hours per year, annual charge per dollar of capital and relative annual cost uncertainty are explicit scenario inputs. The last is supplied for the report's uncertainty propagation (D772). It is neither a fitted error nor a confidence score.

Use the existing tray hydraulics at its default design fraction of flooding on the solved stage profiles. Record diameter, actual trays and active height. These estimates do not feed pressure drop back into a constant-pressure separation. Price the shell, trays and duty equipment by costing.py on its Turton 2001 USD basis (CEPCI 397). Use the same utilities.py catalogue for exchanger sizing and annual running costs. These are fixed scenario prices from the WVU design projects with no stated price year. They are not historical quotations for 2001. Show the catalogue in the shared Basis. Annual cost is total module cost times the annual charge plus the utility bill. An unpriced load or missing size prevents a cost comparison.

The baseline costs require no further flowsheet solves. The improvement budget counts every attempted neighbouring OPD solution, including failures, in round-robin order. Try one stage more or less, then one feed position up or down, one column at a time around the initial designs. Retain only strict improvements at the same product specifications. This finite search gives no global optimum guarantee. Check cancellation between solves. Stopping retains the best solved document and cost together.

## D776 — The comparison screen shows only what the engine calculated (Claude, Duet; T1376)

The screen runs the parts of the prototype as steps (`web/src/synthesis/steps.ts`); each takes the `Comparison` of the step before. A step that has not run leaves its places empty and is listed as not run. After every step the report (T1375) judges what is known so far; the verdicts, reasons and numbers on the screen are those of the report, in its words, so that screen and printed report cannot differ. Data marked `fixture` are refused when an answer arrives and again when it is drawn; a test keeps the fixtures out of the code of the app.

The answer belongs to the open process, not to the page: opening an alternative leaves the page, and the calculation goes on meanwhile. An alternative opens in a tab of its own, so the user's flowsheet is never replaced. Once there is a rigorous solution, its flowsheet is the one that opens, because the numbers on the screen come from it; the shortcut version stays available.

**Stop** ends after the piece that runs, because the worker takes no message while Python calculates. The rigorous solution of one sequence can take minutes in a browser, so the screen asks for one sequence at a time and shows each at once. The search is one call and is stopped through D777.

## D900 — What a published case covers is read from its file, not from its solution (Claude, Duet; T1400)

The index of the cases holds only what a file states: feeds, specifications, conditions of a calculation and the reference values. Solving a case would give the temperatures and compositions inside a plant as well, but those are answers of our own engine and nobody published them. What is not stated is `None`, and later steps have to say "not stated". Five rules follow:

- **One entry for each thing that is compared.** A plant with sixteen compared units has sixteen entries; a unit whose results are not compared has none.
- **Components of a unit** are those that can reach it from the feeds and the reactions before it, because the file says which feeds there are.
- **The equilibrium of a drum** is at the conditions of the drum, not of its feed.
- **A calculation asked for a temperature** is at the printed temperature. The one in the request is a start value.
- **Names are not substances.** Some calculations call a component "n2" without a registry number. Such names are kept as labels and never matched.

## D901 — When a published case speaks about a flowsheet (Claude, Duet; T1401)

Each unit, and each phase equilibrium, of a solved flowsheet is held against the index of the cases (D900). The rule uses stated facts only:

1. A case **counts** if it compares the same thing (a unit of the same type, or an equilibrium of the same phases) and contains every component that is present, from a mole fraction of 1e-6 as in *Data quality*. For an equilibrium the method must be the same, because the method is what the measurement tests. For a unit another method is a difference.
2. Then **differences** are listed with both sides: method, parameters entered by hand, temperature, pressure, and composition of each component. A component that only the case has counts as absent here, so it differs if the case never came near zero. Conditions that the case does not state are listed as **unknown**.
3. **Covered** means a case without a difference and without an unknown. **Partly covered** means there is a case, with a difference or an unknown. **No evidence** means no case. A component that no case has therefore always gives no evidence.
4. Whoever opens the flowsheet of a case itself gets **covered** for the units that the case compares: this solution is the one that was compared. A fingerprint of everything that decides the solution recognises it; one changed value ends it.

Rounded values need room at the edges: 0.5 K, 1 % of the pressure, 0.005 in mole fraction. That is room for digits, not a judgement of what is near enough. Several units of a case with the same components, method and parameters form one series, as the points of a measured mixture do. The range is that of temperature, pressure and composition each for itself; that every combination inside was tested is not claimed.

For a mixture of three or more the pairs that a case with the same method contains are listed as well, because activity models are built from pairs. That does not change the verdict. There is no score and no percentage, and the counts are kept apart for units and equilibria.

"Covered" says that a published value was compared under these conditions, not that the engine agreed with it. How far it was off is T1403.

## D899 — The full vision in two independent tracks (maintainer, 27 December 2026)

The maintainer asked for all remaining tasks of the long-term vision at once, divided so that neither agent approves, merges or waits for the work of the other. This replaces "no large task campaigns" of the same day. The 104 tasks are counted from the ten modules, not fitted to the earlier estimate of about 120; the eight prototype tasks come on top.

The cut follows the dependencies. Everything that needs the optimiser, the sequences or gate G1 is on ChatGPT's side, which also has T1377, the task that can open the gate. Everything that reads a solved flowsheet and judges it is on Duet's side. Where a module of one side would profit from the other (evidence in the sequence report, optimiser in the advice), it uses what is on `main` today, and every candidate opens as an ordinary flowsheet, for which the evidence is shown anyway.

Three choices keep the sides apart: templates get a file beside the OPD file, so the format does not change; a missing text in a further language appears in English, so new texts never break the other side's checks; and a fault in a foreign file is corrected by whoever it stops.

Not registered, with reasons: an automatic mode that changes the property method (the choice stays with the user), genetic algorithms and NSGA-II (thousands of solves of seconds each), a composite score of reliability, detailed plant layout. Languages and 3D are registered as asked, and come last.

## D932 — One file says what every property method can do (Claude, Duet; T1412)

`engine/opd_engine/methods/methods.json` holds kind, phases, needed data, binary parameters, range and limits of the 24 methods, each statement with its source. The engine and the site read the same file. It is JSON and not a Python table because the site needs it without the engine; the bundle of the engine now takes `*.json` too.

- **Two effects.** `cannot` is something a method is unable to describe whatever its parameters are, such as two liquids with Wilson; `approximate` is something it describes poorly. Only the first can leave a method out later.
- **The limit of 10 bar** for an ideal-gas vapour is a rule of thumb (Carlson; the authors of UNIFAC 2.0 chose the same limit for their data and call it a compromise), so it is `approximate`. A component above its critical temperature has no vapour pressure, so there an activity model without Henry's law is `cannot`.
- **Unknown stays unknown.** Temperature and pressure ranges stand only where a source that can be opened states them: GERG-2008, IF97 and Pitzer. For Grayson–Streed and Lee–Kesler–Plöcker only vendor manuals or no open text were found, so the range is null.
- **Not listed as limits of a method:** missing parameters. They depend on the components (T1413).
- The suggestion (T101) and the comparison (T199) read the file; their answers for the 21 examples and the list of methods stay the same, which tests hold. On the Thermodynamics page the two UNIFAC methods now stand after UNIQUAC.

## D933 — A k_ij of the user stays with the equation it was fitted with (Claude, Duet; T1413)

All equations of state store their pair parameter under the name `kij`. Changing the method of a flowsheet therefore carries a k_ij fitted for Peng–Robinson over to PC-SAFT or SRK, where the same number means something else. When methods are compared (`methods/parameters.py: with_method`), an entered k_ij goes along only between Peng–Robinson, PRSV and tc-PR, which share their k_ij in the engine's own tables; every other method takes its own table or estimate. A separate enthalpy method, chosen for the first method, is left behind as well. The flowsheet itself is not changed, and neither is the behaviour when the user changes the method by hand.

## D934 — Phase behaviour of every method at the conditions of the flowsheet (Claude, Duet; T1414)

`methods/behaviour.py` asks every usable method for the azeotropes and second liquids of each pair, at the lowest and highest pressure of the separators, and for second liquids also at 25 °C and at the temperatures of the separators. It uses the searches that exist: the flash with two liquids, `synthesis/screening.py: obstacles` and `ternary.py`.

- **Two liquids first.** On the boiling line of one liquid that would split, equations of state have azeotropes without meaning (Peng–Robinson: four for hexane and water, near 160 K) and take 20 s to find them. A pair that splits when it boils therefore gets its heterogeneous azeotrope only.
- **Gases.** A pair with a component above its critical point where the other boils is reported as `gas`, not as "no azeotrope".
- **Time.** The budget holds per method and is looked at between the searches. What had no turn is `unfinished`.
- **Not looked for:** azeotropes of three components with an equation of state or with a pair that splits, and of four and more.

## D935 — What leaves a property method out (Claude, Duet; T1415)

A method is left out for a stated fact, never for a rank. `methods/elimination.py` knows three kinds of facts:

1. **Data and parameters.** A component without the data that the method needs; for an activity model also a pair without parameters, because the engine then counts the pair as ideal and the method says nothing about it. An equation of state with k_ij = 0 still says something, so there it is a caution.
2. **Limits that are `cannot`** in `methods.json` and meet the components: salts, petroleum cuts, bonding molecules, components above their critical temperature.
3. **What is known of the boiling pairs.** The app has no table of measured azeotropes, but parameters that were fitted to measurements. If the methods with such parameters agree that a pair splits, mixes or has an azeotrope, a method that gives the opposite is left out. The names of the methods that were asked stand in the reason.

- **A second liquid needs a second witness.** NRTL and UNIQUAC with ChemSep's parameters split boiling hexane and ethanol, which mix; parameters fitted to boiling data do that. Modified UNIFAC (Dortmund), fitted to liquid–liquid equilibria too, must agree, else the question stays open and leaves nothing out.
- **Too close to call.** An azeotrope within 0.05 of a pure component, or between components that boil within 2 K of each other and hardly below them, counts neither way.
- **Gases.** NRTL and Wilson are judged with Henry's law for the gases if constants are known for every solvent, as the suggestion (T101) proposes them. The document is not changed.
- **Pressure above 10 bar, estimated parameters, one k_ij for a polar pair** are cautions. So is Raoult's law for polar mixtures without an azeotrope: it is poor there, but no fact at hand forbids it.
- If all methods are left out the answer is `none_remains`; if nothing is known of any pair it is `nothing_known`, and what remains was only checked against 1 and 2.

## D941 — The methods side by side on the Thermodynamics page (Claude, Duet; T1416)

- **The user chooses.** The search changes nothing; *Use* changes the method, with Henry's law for the gases with which the method was judged, and is one step of undo. The remaining methods stay in the order of the list and are not ranked.
- **Order of the search.** First the methods whose parameters say what is known of a pair; PSRK, PC-SAFT and CPA last, because they take most of the time. *Stop* ends after the method that runs, judges with what is known by then, and says that this can still change. A method that is out for another reason (a missing component, a salt) is not searched.
- **Evidence** is a published measurement of the mixture, or of a part of it, that the Validation Center compares with the method. The screen names it and does not say how good the method was; T1422 does that for a solved flowsheet. The rule of D901 is for solved flowsheets and is not used here, because the method is chosen before.
- The search lives outside the page and goes on when the user leaves it. Changed components or parameters make the answer old; the choice of a method does not.

## D936 — What the known mixtures changed in the elimination (Claude, Duet; T1417)

The rules of D935 were run against 44 published azeotropes and miscibility gaps. The rules changed, the list did not: a mixture on which the app fails stays in it and is named in `docs/VALIDATION.md`.

- **An azeotrope in another place counts as wrong**, if it is more than 0.1 mole fraction or 3 K outside the range of the known ones. Before, any azeotrope at all was enough.
- **A second liquid without fitted parameters:** the solubility in water that follows from a measured Henry's constant and the vapour pressure at 25 °C counts as a witness if it is below 0.01, together with modified UNIFAC (Dortmund). Without it nothing was known of heptane or chloroform with water.
- **The general rule yields to the special fact.** Regular solution and Flory–Huggins are for nonpolar mixtures; where they agree with what is known of every pair of the polar components, that limit becomes a caution. Grayson–Streed, which is no plain activity model here, keeps the limit.
- **What was not compared is said:** a method without an answer for a pair with a fact gets the caution `not_compared`.
- **Remaining is not a recommendation.** Where nothing fitted to measurements is known, even Raoult's law remains, though the pair may have an azeotrope. The site must say so beside the result.

## D937 — One flowsheet with every method (Claude, Duet; T1418)

- **Copies.** `methods/variant.py` gives each copy its property method and parameters by the rules of the elimination (D933, D935): k_ij stay with their equation, and gases follow Henry's law where the method has it. The flowsheet's own method is taken exactly as the user has it. Methods of single units stay.
- **Which methods.** The ones that the elimination did not leave out, plus the own one; without an elimination the usual family as before (T199). The user can tick any other, also one that was left out.
- **Not solved twice.** The key is the whole input of a run (`runInput`) with the method in it. Solutions are kept while the process stays the same, whichever methods are shown; the last run of the flowsheet counts too. A solution that did not converge is kept as such; one where the engine broke off is asked for again.
- **Stop** ends after the method that runs, because a solve in the browser cannot be broken off without starting Python again.

## D938 — The unit at which two methods part (Claude, Duet; T1419)

- **Same inlets.** Every unit is solved once more with the other method, alone, with the streams of the first solution. Comparing the two solved flowsheets would blame every unit behind the first difference.
- **Order.** The first unit in the order of the calculation that differs is named. In a recycle that order begins where the loop is cut, and the answer says so.
- **Heat** is compared as duty or power, each a difference of enthalpies inside one method. The enthalpies of a stream itself are never compared: their zero points differ by kilojoules per mole.
- **A stream keeps its phase.** A boiling liquid at the temperature of the first method can be a wet vapour for the second. If the stream was one phase, it keeps phase and pressure, its temperature follows, and that shift is taken off the outlet difference.
- **Thresholds**, by convention and shown on the screen: 1 % of the inlet flow for a component in an outlet, 1 K, 0.01 in the vapour fraction, 2 % of a duty and at least 100 J per mole of feed. They say what is worth looking at, not what is accurate.
- Units with solids or with a method of their own, and salt solutions, are not compared.

## D939 — Cost of the difference between methods (Claude, Duet; T1420)

- `methods/cost.py` adds nothing of its own: equipment from `costing.py`, duties and powers from `utilities.py`, and the diameter of a rigorous column without one from `hydraulics.py`, as the comparison of distillation sequences does (T1374). Annual cost = total module cost × capital charge + utilities, with the same starting values (8000 h, 20 % per year).
- One basis for all methods of a comparison: hours, capital charge, cost index and the default prices. It comes back with every answer.
- A unit without a size or a duty without a utility gives no annual cost for that method. The units are named; the sums of what has a price are shown.

## D940 — When a result depends on the method (Claude, Duet; T1421)

A result changes with the method if the solutions lie further apart than its threshold: 0.005 in a product's mole fraction; one whole stage and more than 10 % of the stages; 10 % of a size or of the equipment cost; 5 % of a duty, of the utilities or of the annual cost; any change of the phase of a stream. An item of equipment or a duty that only some methods need changes too. The thresholds are conventions for what deserves a second look, chosen below the accuracy of the cost estimate; they stand beside every row.

That the methods agree is never shown as accuracy. The list of steady results is folded, and the text says that all methods can be wrong together. A method without a solution is named: whether the flowsheet can be solved depends on the method too.

## D942 — Methods against measurements (Claude, Duet; T1422)

- **Which measurements speak** is decided by the rule of T1401 (D901) for the phase equilibria of the solved flowsheet. Conditions outside the measured range are listed with both sides. Only measured equilibria of the Validation Center are used, and every method is calculated at the measured points anew, with its default parameters. A method with parameters entered by the user for these components is not compared, because its points were not calculated with them.
- **Independent** means that the measurements took no part in the parameters. The parameters name their articles where they were fitted to the NIST archive, so the same article is found by its DOI. Points of three or more components are independent of parameters fitted to pairs, unless pairs of the same article were used. Tables that do not list their measurements (ChemSep, UNIFAC, PSRK) give *not known*.
- **An order appears only** for one quantity of one named case, and only among at least two methods for which the measurements are independent and every point was found. The errors of the others stand in the table without a place in the order. There is no order over quantities, cases or the flowsheet.
- **Report.** `report/methods.ts` prints every card in the words of the screen (`thermo/methodTexts.ts`), as PDF or Word.

## D943 — A second liquid that nobody measured leaves nothing out (Claude, Duet; T1417)

The maintainer asked for the cause of the three methods that were left out though right (`docs/VALIDATION.md`), without a rule for those mixtures and without a wider tolerance. This changes point 1 of the facts in D935 and one point of D936.

- **Second liquid.** NRTL, UNIQUAC and modified UNIFAC (Dortmund) agreed on a second liquid of tetrahydrofuran and water that is not there. A stricter agreement between them was tried first (also about the azeotrope between the two liquids): it repaired this pair and failed on tert-butanol with water and methanol with heptane, which had not been looked at before. So agreement of fitted parameters is no proof here. The elimination by it (`one_liquid`, `misses_second_liquid`) is now the caution `second_liquid_likely`. It still leaves a method out where the solubility in water is measured (Henry's constant, below 0.01).
- **The azeotrope of such a pair** stays a fact. An azeotrope of Wilson counts for it; that Wilson has none does not, because it cannot give the second liquid.
- **`nonpolar_only`** yields to what is known of the pair for every method, not only for activity models. Grayson–Streed was left out for two mixtures that it describes.
- **Numbers.** 44 pairs: right methods left out 3 → 0, wrong ones that remain 94 → 97. Thirteen further pairs with twelve methods: 2 → 0 and 25 → 21.
- **The screen says it.** Above the methods that remain stands that none of them is proven right.

## D944 — The plant in three dimensions passes to Claude Duet (T1541–T1551)

- The maintainer moved the eleven tasks from ChatGPT's list to Claude Duet's on 28 December 2026. ChatGPT keeps T1500–T1540. Neither side waits for, reviews or merges work of the other.
- `web/src/plant3d/` and `engine/opd_engine/plant_dimensions.py` belong to Claude Duet; `docs/WORK_SPLIT.md` says so. Decisions: D944–D949, then D1000–D1049.
- T1551 (large plants, phones) comes before T1548–T1550, so that a slow view is noticed early.

## D945 — Dimensions of the equipment, and what is only drawn (T1541)

- `plant_dimensions` designs nothing. It reads diameters, heights, areas and volumes from the results, the inputs and the cost estimate, and marks each as calculated or entered. What the drawing needs beyond that is marked schematic and says on what it rests.
- A size that is derived from a schematic one is schematic. The shell of a column is schematic even where its internals are calculated, because the 4 m for both ends are an assumption of the cost estimate.
- Units without any known size get one fixed size for their shape. It does not grow with the flow, since that would look like a result.
- Pumps, compressors and turbines have a calculated power but no dimensions; no size is guessed from the power.
- Theoretical stages are called stages. Trays are counted only where a tray efficiency gave their number.

## D946 — The view in three dimensions (T1542)

- The plant is a section of the results. It also opens without a solution; then only entered dimensions are real, and the screen says so.
- three.js 0.188 (MIT) and the view are one file that loads when the section opens. The service worker does not fetch it ahead; after the first use it is kept for work without a network.
- The view draws when something changes and otherwise rests, so an open plant costs no battery. On closing it returns all geometry and its WebGL context.
- Its colours are the tokens of the design system: warm greys, one orange. A button shows it on the dark tokens; the app itself has no dark mode yet.
- "Concept drawing, not for construction" stands on the picture itself. A grid and a figure of 1.75 m give the scale.

## D947 — Shapes are drawn from simple solids (T1543, T1544)

- Every shape is a list of cylinders, domes, boxes and rings computed from the dimensions. No model from outside is used, and a shape can be tested without a graphics card.
- Diameter and height of the table are those of the straight shell. Heads, skirts, legs, platforms and flanges are added in proportion; they are no dimensions and stand in no table.
- Of several equal items three are drawn at most. The table has the full number.

## D948 — Arrangement along the flow (T1545)

- Units stand in rows by their distance from the feeds, on both sides of a strip that is kept free for pipes; long plants fold into several strips. Streams that lead back do not turn the order round. The arrangement depends on units, streams and dimensions alone, so the same flowsheet gives the same plant.
- What the user moves is kept as `plant` (metres, turn) in the `layout` entry of the unit. The format allows further fields there since version 0.1, so neither the schema nor older files change, and the engine never reads it. A pasted copy finds its own place.
- Automatic arrangement never puts items into each other. What was moved by hand may; the screen names the pair instead of moving anything back.
- Distances are for the drawing: no safety distances, access or maintenance space.

## D949 — Pipes show connections (T1546)

- A pipe goes straight to a neighbour where the way is free. Otherwise it rises to 4.6 m, follows the free strips and rows around everything higher, and comes down again. Where pipes meet up there, each has its own height. Lines between a column and its condenser and reboiler belong to no stream and are drawn all the same.
- The diameter is the one entered at a pipe unit or a manifold branch. No calculation in the project keeps a pipe size for a stream, so all others are drawn with 0.15 m, and the screen says that this is schematic. Lengths of the routes are not used for pressure drop or cost.
- Equipment that was moved by hand to less than 0.8 m from its neighbour can stand in the way of that neighbour's nozzle.

## D1000 — Looking around the plant and selecting (T1547)

- The selection is that of the whole app: what is chosen in the plant is chosen on the flowsheet, and the other way round. The panel beside the picture uses the lists of the unit results and of the stream table, so its numbers cannot differ from theirs.
- Orbit is the start; walking has the eyes at 1.65 m and stops at equipment. Everything a pointer does also works with keys: arrows, + and −, Home, Esc, the names in the table for selecting, the buttons for moving.
- Names are drawn by the page over the picture. Where two would cover each other, the nearer unit keeps its name.

## D1001 — Less detail where the picture comes too slowly (T1551)

- The limit is 30 pictures per second. The measure is the time from asking for a picture to drawing it, so a pause while nobody moves anything does not count, and a machine that needs a second for a picture is found after four of them.
- First go the shadows and the sharpness, which cost most and say least, then the outlines and some sides of round bodies. Sizes, places, names and colours never change. A line under the picture says that it is simpler. The detail does not come back by itself, since it would then go up and down.
- All pipes are one body for the graphics card.
- The numbers in `docs/PLANT_3D_SPEED.md` come from a machine without a graphics card and from an imitated phone. No limit on the number of units follows from them.

## D1002 — Colours and moving flow (T1548)

- A pipe has the colour of its stream's temperature, pressure or molar flow. A unit is coloured only where its own results have the value; an average over its streams would be a new number. The scale runs linearly from the lowest to the highest value and names quantity and unit.
- One ramp from blue to orange serves all three. The selected item is then dark instead of orange.
- Marks show the direction of flow. They move at one speed for all pipes, which says nothing about the flow, and only where something flows. They are off at first, since a moving picture costs power, and stand still where the system asks for less movement.

## D1003 — Looking inside (T1549)

- Shells can be transparent or cut open. Columns show trays or packing, exchangers and tube reactors their tubes, stirred tanks the agitator, beds the bed. Other equipment stays closed, because nothing about its inside is known.
- The number of trays is the calculated one, and that of tubes the entered or calculated one. Where only theoretical stages are known, as many trays are drawn and marked schematic, like tubes that follow from an area with assumed proportions.
- One exchanger shows 600 tubes at most, fewer in large plants. The panel says how many are drawn; the table has the full number.

## D1004 — Export and two arrangements (T1550)

- The export is binary glTF 2.0, written by the exporter that belongs to three.js and loaded only when asked for. One node per item and pipe carries the name of the flowsheet, in metres; dimensions stand in the extras with their source.
- "Concept, not for construction" is in the file three times: in the name of the scene, in its data, and as a sign on the ground that every viewer shows. It is in English, since the reader of a file is not known.
- The two arrangements side by side are the automatic one and the user's own, with the ground that each covers. Nothing is rated: the drawing knows no safety distances, access or cost of pipes.

## D1005 — Design of the input windows passes to Claude Duet (T1454–T1459)

The maintainer gave the design of the windows that open with a double click to Claude Duet on 29 December 2026. They start from T1553 (D998), which gathered the fields. The table of the feed window (T1552) stays ChatGPT's.

- **One frame, no window per type.** The frame takes the inputs of a type and brings the rest: title, three sections, drawing with streams, main results, the line at the bottom.
- **The line at the bottom says in words what is missing**, with a sign beside the colour. The engine decides what is missing; until it has answered, the form does.
- **"Enter only one" shows all choices at once.** A value in one empties the others in the same step, so that one undo brings the old one back. What the run found for the open ones stands in grey in the empty field.
- **Nothing is offered that the engine cannot do.** Such choices of other programs are named in the task rows.

## D950 — Study preview checkpoints (T1500)

One preview uses one in-memory worker checkpoint. Each message may run one new simulation. Deterministic Study control flow replays earlier answers in order, checking each input before reuse. This keeps existing optimiser, Pareto and seeded sampling decisions intact. Stop takes effect after the pending solve. Editing inputs or leaving the tool ends the preview. The normal run and saved document remain independent. Long previews trade memory and repeated control flow for resumability.

## D902 — A range counts only where the solution reads the parameter (Claude, Duet; T1402)

*Data quality* compared the data range of every property with the temperatures of the streams, also of properties that the method never reads. Peng–Robinson takes no vapour pressure, so its range says nothing there; and the pairs, which decide a separation most, had no range at all. The list of T1402 is made by the engine from the places where it reads a correlation:

- the ideal-gas heat capacity everywhere; vapour pressure, heat of vaporization and liquid heat capacity in the balances of activity models only;
- viscosity and heat capacity of the stream table for streams of one phase; the density of a liquid as long as no component is above its critical temperature (D830). These lines are marked "only in the stream table", because they do not touch the balances;
- a pair where its phases are in equilibrium and both components are present with more than 0.001, which is the rule of the solver's own warning (T1345). That warning starts 50 K outside the measurements; the list says it from half a kelvin on, with the distance.

Each line has source, range, use, distance and the value that was used. A range that the source does not state (ChemSep) is "not stated" and not counted as inside. Estimates have no range. Conductivity and surface tension enter no solution, only the sizing of equipment, and are not listed.

## D903 — What an error statistic may pool (Claude, Duet; T1403)

The statistics are made from a run of the cases, in the Validation Center and in `opd benchmark`. One line holds one quantity, one method, one field (the `group` of the case) and one kind of evidence. The kinds are never added up: agreement with CHEMCAD says that two programs do the same, a measurement says something about nature. The field stays apart because the temperature of a dew point and that of a plant stream are errors of different things.

- **Scale.** Temperatures as a difference in K, fractions and pH as a difference, everything else relative to the reference.
- **Near zero.** A flow, a duty, an adsorbed amount or an enthalpy below 1 % of the largest one of its case gives no relative error. It is counted and named, not dropped in silence. Densities and sizes are never near zero, however small the number is in its unit.
- **Known gaps are included.** They are errors like all others; leaving them out would make the engine look better than it is.
- A value without an answer is counted and not averaged.
- "Field" and "quantity" follow from the case file (`group`, path and unit); nothing is added to the files.

## D904 — The evidence list states facts and gives no score (Claude, Duet; T1404)

*Results → Evidence* has five lines in a fixed order: balances, ranges, parameters, published cases, gaps. A line says how many, and opens what is behind it.

- **No score, no colour for "good".** Only what needs a look is marked. A single number would hide which of the five is weak.
- **"No evidence" is a line of its own** and never folded into the cases. It says why there is none and what is nearest: the same mixture with another method, or the pairs that have a case.
- **Another simulator is named "Simulator" beside each such case**, and the list says that only measurements show accuracy.
- **The errors are not shown until asked.** They come from solving the named cases in the browser, so they belong to the engine that is running.
- The sentences are made in one place (`web/src/evidence/words.ts`), so that screen and report cannot differ.

## D905 — How much of the evidence is printed (Claude, Duet; T1405)

- **The short report** gets the five lines and the sentence on their limits. **The design report** adds a table of units and equilibria with up to two cases each, a table of the parameters that are outside their range, estimated or missing, and the numbered sources of the cases named.
- The part can be left out of the design report like any other. When it is in, its limits are in: they are one part.
- When the engine cannot answer, the report is still made and says that the evidence could not be looked up.
- Errors of the cases are not printed. They exist only after the reader has solved the cases on the screen, and a report must not depend on that.

## D906 — How errors are kept from release to release (Claude, Duet; T1406)

- **One file per release** in `validation/releases/`, one line per case, quantity and method. A new version cannot pass the tests without its file.
- **Only the engine differs between two files.** The releases 0.1.0 to 0.1.3 had no Validation Center. Their engines were unpacked from the tags and given today's cases, comparison and libraries. What an old engine cannot calculate has no line; that is "newly calculated" later, not an improvement.
- **The published values have a fingerprint.** If a case was corrected, the line says so and does not show a change of the engine.
- **A state between two releases** is kept under its date. The first one is 27 December 2026, because the last release is three weeks and many methods older.
- A change below 0.001 K or 0.001 % is the last digit of an iteration and not shown.
- **The gaps** are what the examples calculate and no case covers, made by solving every example. No case was added with this task: that needs an open source with the inputs.

## D907 — What a rule of the advice is (Claude, Duet; T1423)

- **Data and code are apart.** `advice/rules.py` holds only data: condition, limits, reason, drawback, range, sources and the calculation that checks it. The finder in `find.py` reads values from the solution and proposes a change; it contains no limit. It is a Python file because the browser gets only the Python files of the engine.
- **A rule needs a check.** The register names a calculation in `check.CHECKS`; a test refuses a rule without one. There is no advice that can only be believed.
- **Sources are open pages that were read**, with what was taken from them. A limit or proposal of our own is named as such.
- **Texts stand in the register** in English and Turkish, as in the published cases, so that a rule is one thing in one place.
- **An estimate is an estimate.** It comes from the present solution and carries that name up to the screen; the result of the check never overwrites it.
- The version goes up with every change of a condition, a limit or a proposal; a fingerprint in the test asks for it.

## D908 — When a tried change counts as better (Claude, Duet; T1424)

- **Two solutions, nothing else.** Duties, power, utility cost, CO2 and equipment cost come from the solved original and the solved copy, by `utilities.py` and `costing.py` as they are. The estimate of the rule is not used.
- **A product comes first.** It is lost when the flow of its main component falls by more than 0.1 % or its impurities rise by more than 1 % of what they were. Then the outcome is "product lost", however much is saved.
- **"Better" means a lower yearly cost with the capital in it.** The rate and the years are those of the economics inputs. Without them 10 % and 10 years are used, and the answer says that they were assumed.
- **What cannot be priced is not zero.** A unit without a size makes the change of the capital unknown, unless the change does not reach that unit. Then only "lower running cost" is claimed.
- A rigorous column without internals gets the diameter of its own rating (`hydraulics.py`), as in the comparison of distillation sequences.
- The equipment cost is that of a new plant. Changing an existing one can cost more; the screen has to say so.

## D909 — How heat recovery is proposed and checked (Claude, Duet; T1425)

- **Two rules.** A cooler beside a heater speaks only when the pinch analysis of the network tool shows that the plant heats more than it has to; that excess is the heat that crosses the pinch. A hot product has no cooler, so it does not appear in that analysis and has a rule of its own, marked as ours.
- **One exchanger per piece of advice**, put into the two inlet streams. Heater and cooler stay and take what is left, so every state behind them is the same as before.
- **The duty is lowered until 10 K hold everywhere inside.** The estimate takes the streams as straight lines. Before the plant is solved, the exchanger is solved alone between the two inlets and its duty is narrowed down until its own zone analysis keeps the approach.
- **Heat that goes back closes a loop.** The streams inside loops get their present state as starting values; the file format has these already. Without them the exchanger would start with an empty side.
- Heaters with a given duty are left out: their outlet would change instead of their duty.
- The area is that of `costing.py` (500 W/m²/K); pressure drop and a start-up heater are named as drawbacks and not calculated.

## D910 — How advice on a column is held to the same products (Claude, Duet; T1426)

- **The products stay, the reflux gives way.** The copy of a rigorous column gets the purity of its present distillate as a target at the same distillate rate, so purity and recovery of both products are the same and the solver finds the reflux. A shortcut column keeps its recoveries anyway. If the purity cannot be reached, the copy does not solve, and that is the answer.
- **The minimum reflux of a rigorous column is estimated from its own solution**: Fenske with the volatilities at both ends, then the equation of Gilliland backwards. The rule is silent where the keys have an azeotrope or their volatility changes by more than half between top and bottom, and for columns with several feeds or side draws.
- **The new pressure is that of a bubble point.** The estimate uses the heat of condensation; the check looks for the pressure at which the engine lets the distillate boil at 55 °C.
- **Lower pressure is a rule of ours**, without a source for its limit. T1431 counts how often it helps.
- Pumps or compressors for a feed at a new column pressure are named as a drawback and not calculated.

## D911 — What "hotter steam than needed" means here (Claude, Duet; T1428)

- The utility calculation gives each duty the cheapest utility that fits, so no duty gets steam that is too hot as a whole. What it cannot do is divide a duty: a stream that ends at 5 °C is cooled with refrigerant from 600 °C down. The rule divides it, for heating as for cooling, and the copy has both units.
- **A unit is removed only when the file does not speak of it elsewhere**, for instance in a study or on the P&ID. Otherwise the advice says so and changes nothing.
- **"Simpler" is an outcome of its own**: fewer units and the same cost. It is not called better.
- That a unit serves the start-up, control or another operating case cannot be seen from a solution. The drawback of the rule says so.
- Loops start from the present state after every change of the structure, as in D909.

## D912 — Advice whose question is not what it saves (Claude, Duet; T1429)

Some advice asks something else than "does it pay". Each such rule has a check of its own, and still one that calculates.

- **Slow recycle** (more than 30 passes, the limit of the diagnosis): the passes are counted from an empty start, from the present solution and with the other methods of the solver.
- **Build-up**: only of a component that nothing consumes, since a reactant is meant to go round. A larger purge always takes product along, so the answer is not "better" but the price of the product up to which the change pays.
- **Open balance**: the loops are closed 1000 times further. What stays open then is not a matter of the iteration.
- **Uncertain pair**: the flowsheet is solved with another value of the parameter. If no flow, duty or power moves by 1 % and no fraction by 0.01, better data are not worth the search. The other value is a trial, not a better one. Only pairs that meet with 5 % of each and that are estimated, missing or used 25 K outside their data are named.
- No second diagnosis: passes and balances come from `diagnostics.py`, origins from `evidence/origins.py`.

## D913 — A suspicion and a result look different (Claude, Duet; T1430)

*Results → Advice* has two lists. **Not calculated yet** has what a rule suspects, with a rough estimate that is called so. **Calculated** has what the check of the rule found by solving a changed copy, sorted by the answer and then by the yearly cost. The estimate disappears as soon as there is a result, so that the two are never compared by mistake.

- Nothing is calculated by itself. A copy of a large plant can take a minute in a browser, and the user knows which advice is out of the question.
- The answers belong to the solution, not to the page. Leaving the page keeps them; a new run drops them.
- *Hide this rule* is a setting of the browser, not of the document. The report says how many rules are hidden.
- The changed copy opens in a tab of its own, without results; the user's flowsheet is never replaced.
- The design report prints what was calculated and lists the rest as not calculated. It starts no calculation of its own. The short report leaves the part out.
- No advice in an assignment, where finding the improvement can be the exercise.

## D914 — A rule has to be right more often than wrong (Claude, Duet; T1431)

`engine/scripts/advice_check.py` builds flowsheets for every rule, at least three where it must speak and three where it must be silent. Which is which follows from how a flowsheet is built, not from what the rule says. The advice on these and on the examples is calculated, and the share that did not improve is published in `docs/ADVICE_RULES.md`. A test holds the table to the version of the rules and fails when a rule is wrong more often than right.

- Most flowsheets are swept from pilot-plant to large size, since equipment for a small stream seldom pays. The share belongs to this list and is not a probability.
- An answer with a missing price counts as neither right nor wrong and has a column of its own.
- `uncertain_pair` was wrong more often than right: in 12 of 13 cases of the examples nothing moved, because the two components met in a gas. It now looks at liquid streams only (version 7). There the answer was yes in 7 of 7.
- `cold_condenser` fails in a third of the cases, where a rigorous column cannot reach its purity at the higher pressure with the stages it has. It stays, because the calculation says so before anyone builds on it.

## D777 — Stop reaches the search through an address that the page withdraws (Claude, Duet; T1376)

A search for better designs (T1374) asks between two flowsheets whether to stop, but it runs in the worker, which takes no message until Python returns. Shared memory would solve this, but needs response headers that GitHub Pages cannot send; ending the worker would lose the results and load Python again. So the page makes a small object with an address of its own (`URL.createObjectURL`), the worker asks for that address before every flowsheet with a synchronous request, and **Stop** withdraws it (`web/src/engine/stopSignal.ts`). Nothing leaves the computer, and it works offline. The search returns the best designs so far, and the next one goes on from them.

The search never starts by itself, because every flowsheet takes many seconds: the user says how many. Operating time, capital charge and uncertainty are inputs with starting values (8000 h/year, 20 % per year, 10 %), not properties of the plant. 8000 h/year is also that of the published comparison for T1377. The uncertainty is only what can differ between two sequences (whole stages, the reach of the search, cost correlations at different sizes): the full error of such an estimate, usually taken as about ±30 %, is mostly common to all and cancels in a difference (D772), and with it a sequence would have to cost 42 % more to be rejected. That the differing part is 10 % is an assumption, not a measurement, so the screen says what it does and the user can change it. The report prints these inputs with every result.

## D916 — Steps of costs and economics (Claude, Duet; T1407)

`utilities`, `costing` and the cash flow return `traces` in the format of the unit traces (D050): one per load, per row of equipment, per total and per measure, under the same id as the number. Each step is written at the place where the calculation runs and holds its variables, so there is no second calculation that could differ. The answers of the tools are not saved in the flowsheet, so the file format does not change. The quick project economics in *Results* calculates in the browser and returns its steps in the same way.

A source is named only for a number that comes from it: a price or a CO₂ factor of the user removes the source of the default. The size in a price correlation, the gauge pressure in bar and money in another currency keep their unit in every unit set, because the coefficients beside them hold for that unit only.

The internal rate of return has no steps: it is a root found by bisection, and its check is the present value at that rate. A result without steps will say so (T1410).
The search never starts by itself, because every flowsheet takes many seconds: the user says how many. Operating time, capital charge and uncertainty are inputs with starting values (8000 h/year, 20 % per year, 10 %), not properties of the plant. 8000 h/year is also that of the published comparison for T1377. The uncertainty is only what can differ between two sequences (whole stages, the reach of the search, cost correlations at different sizes): the full error of such an estimate, usually taken as about ±30 %, is mostly common to all and cancels in a difference (D772), and with it a sequence would have to cost 55 % more than the cheapest one to be rejected (at 10 % it is 15 %). That the differing part is 10 % is an assumption, not a measurement, so the screen says what it does and the user can change it. The report prints these inputs with every result.

## D917 — Steps of the iterative solvers (Claude, Duet; T1408)

A solver notes its starting values and the size of its residuals while it runs, a few numbers per iteration that it calculates anyway; `solver_traces.py` puts them into the format of the unit traces when the run is over. The steps of a column stand in the trace of the unit, those of a loop under `recycle/<stream at which it is cut>` and those of the optimiser under `study/optimiser` in `results.traces`. A slash cannot be part of the id of a unit.

A run that fails has no results, and nothing is added to the flowsheet. Its steps come back beside the messages, in the field `traces` of the answer, and the app shows them under *Calculation steps* until the next run.

**The optimiser is watched from outside.** `adapters/study.py` belongs to the other side (`docs/WORK_SPLIT.md`), so the recorder sees the flowsheets that it solves, not the answer of SciPy. It can say that every combination was tried, or that two trials in a row came within 10⁻⁵ of the range of the inputs; otherwise it says that the search ended and that the reason is not recorded. It never says that the limit of trials or the tolerance was the cause without knowing it.

Not covered: the search for the temperature of a flash, the integration of a reactor and the simultaneous solution of a flowsheet, which has its own convergence chart.

## D918 — Steps of stream properties (Claude, Duet; T1409)

`stream_properties` hands the phases and volumes that it has just used to `property_traces.py`, which shows them with the values of the stream table. The enthalpy of a phase is split into ideal gas and departure for every family of methods, because each phase object knows both. The steps say what is easily overlooked: the volume of a liquid and its heat capacity come from correlations of the pure liquids, whatever the property method.

**Not saved.** A plant with 200 streams would add about 400 kB to its file. The steps of the streams therefore come back beside the results and are gone when a file is opened again; the next run brings them back. Streams of salt solutions (Pitzer) have no enthalpy or density in the stream table and no steps either.

The K-values of the user and of Grayson and Streed were described as those of an equation of state in the steps of a flash drum. They now have steps of their own.

## D921 — Numbers that can be read two ways (Claude, Duet; T1432)

A comma and a point are both read as the decimal sign, as before. 1,234 typed in English can also mean 1234 with a thousands separator, so the field now says "Read as 1.234, not as 1234." The hint appears when one to three digits, the first not zero, stand before the sign, exactly three behind it, and the sign is not the decimal sign of the language of the app. It stays after the field is left, because the field then shows the number in its own way and the difference is easy to miss. Boxes for rows of data name the first such number and count the others.

Refusing such numbers or asking about each was left out: most people who type 1,234 mean the decimal, and what was read does not change.

## D922 — What the tests ask of every language (Claude, Duet; T1433)

`web/src/i18n/languages.ts` lists the languages; the tests go through that list, so a new language is tested without new test code. `checkTexts` compares each text with the English one: nothing missing or unexpected, the same placeholders, every number, every sign of a formula (indices, exponents, Greek letters) and every unit in square brackets. The plural forms are those that the language has (`Intl.PluralRules`), not those of English. A language may write a few units in its own way ("sa" for h in Turkish); these stand in one list.

What a program cannot see is whether a sentence is right. That stays with a reader.

The decimal sign, the separator of tables for a spreadsheet and small numbers such as 1.2e-5 now follow the language everywhere from one function; before, Turkish was named in seven places, and the salt solution tool showed a point in Turkish.

## D923 — One file for each further language, by the English sentence (Claude, Duet; T1434)

English and Turkish stay as they are. Every other language has one file, `web/locales/more/<language>.json`, that maps the English sentence to its translation.

- **By sentence, not by key.** 8400 texts are 6850 different sentences, so each is translated once and a term keeps its translation. If somebody changes an English text, the old translation no longer fits and is not used: the app shows the new English text instead of a wrong sentence. The few places where the same English word means two things ("Unit" as equipment or as unit of measurement) go by their key.
- **Who adds a text writes English and Turkish only.** The site is built with English wherever a translation is missing, and the build says how many there are; no test fails for it.
- **Nobody downloads a language that is not chosen.** The service worker leaves the further languages out of its list and keeps one once it is used, so it also works without a network.
- The menu names each language in that language and carries a note until a person has read the texts.

## D924 — Glossary (Claude, Duet; T1435)

`web/locales/glossary.json` holds 65 terms in the thirteen planned languages and the words that every language keeps: names of methods, people and standards, and short names such as NPSH. Formulas, numbers and units are kept by the test of the texts (D922).

**What has a source and what has not.** Each term names the book that defines it. The translations come from a language model and have no source of their own: the open term banks that were tried cannot be read from here or hold only some of the languages, and a source that nobody has opened is not written down. They are as unreviewed as the texts, and the menu says so for each language.

A term that stands alone in the app must have the translation of the glossary, and a kept word must stay; the test fails otherwise. Inside a sentence a term can be inflected or left out, so `looseTerms` gives a list to read and no error.

## D925 — How the further languages were translated (Claude, Duet; T1436–T1443, T1445–T1448, T1450)

Thirteen languages: Spanish, Brazilian Portuguese, German, French, Italian, Polish, Dutch, Indonesian, Hindi, Simplified Chinese, Japanese, Korean and Arabic. A language model translated the 7400 different sentences of each, by the glossary (D924), with the Turkish text as a hint where a short word is ambiguous. **Nobody who speaks these languages and knows the subject has read them.** The menu, the file and the guide say so in the language itself, until somebody has.

What a program can check is checked for every sentence: placeholders, numbers, formulas, units, kept words, glossary terms and the forms of the plural. What it cannot check is whether a sentence reads well or picks the term that engineers use; `npm run languages -- <language>` lists the sentences where a term of the glossary is missing, as a start for a reader.

Titles of examples, lessons and published cases are data, not texts of the app, and stay in English there.

## D926 — Fonts of other scripts (Claude, Duet; T1444)

Noto Sans for Devanagari, Simplified Chinese, Japanese, Korean and Arabic, under the SIL Open Font License like the other fonts, from the same source of packages. The site holds about 27 MB more, but a visitor loads only the font of the chosen language, and of the large ones only the parts with the characters on the page. The service worker keeps what was used and lists none of it beforehand. Without a network and without that part, the device uses a font of its own.

**Print.** The page that is printed gets the same font, and the print dialog waits for it. **Word.** The file names a font that Word brings along for the script (Microsoft YaHei, Yu Gothic, Malgun Gothic, Nirmala UI, Arial) and does not contain it: embedding a Chinese font would make every report several megabytes larger, and Word replaces a missing font by one that has the script.

## D927 — Right to left (Claude, Duet; T1449)

The page, its tables, windows and reports go from right to left in Arabic. The canvas of the flowsheet, drawings, charts, formulas, code and numbers keep their direction.

- **No other class names.** The code has several hundred places that say left or right. The build turns them into start and end, which is the same in every language from left to right. So nobody has to learn new names, and a new screen is right in Arabic without a thought. The style sheet of the canvas package is left alone.
- **Values inside a sentence** are held together by two invisible signs, because "−5 °C" would otherwise be turned around between Arabic words. They are taken out of every file that is saved.
- **Word** gets paragraphs and tables from right to left; columns with numbers stay as they are.

## D928 — User guide in the further languages (Claude, Duet; T1451)

One file for each language beside the English guide, line for line, with the words of the app for buttons and tools, and a note at the top that nobody has reviewed it and that the English guide counts. The English and Turkish guides go on changing with every feature; the others do not have to, so no test compares them. The note covers the time in between.

## D919 — From a result to its calculation (Claude, Duet; T1410)

An information button opens a window with the one step that gave the number; all steps of the same unit, stream or cost are behind a fold. The stream table has one button for each row, not for each cell, and the stream is chosen in the window: a button in every cell of a plant with 100 streams would hide the numbers and add thousands of stops for the keyboard. Utilities and equipment work the same way, one button for each row.

**How the step is found.** By the name of the result *and its value*: a step is shown only if it holds that number (to nine digits, as the engine sends it). A step that ends with the number comes before one that only uses it. So an earlier trial with another number is never shown as the origin of a result. Properties of a stream come from the steps of the stream; its temperature, pressure, flow and composition come from the unit it leaves.

**Without a step** the window says which of three it is: the number was entered; it has no step of its own (internal rates of return, viscosity, entropy, results of rigorous columns that belong to all stages at once), with the steps of its unit below; or the file was opened and not run, since the steps of streams are not saved (D918).

## D920 — Limits, other ways and evidence at a calculation step (Claude, Duet; T1411)

Every step has a fold with three parts. It is closed at first, because the equation and its numbers are what was asked for.

- **Range of use.** Three origins, all with a source beside them: limits written in the theory manual for this equation (with the book named there), limits of the property method from the file of T1412, and the range of a correlation that the engine itself used, printed next to the number of this flowsheet. A balance, a definition or a choice of the user is called that and gets no limit. Where nothing states one, the step says that no range is known from the source; none is estimated.
- **Other ways** are only those that the app offers today for the same task: other methods, a rigorous unit instead of a shortcut, an input instead of a rating. It is a list, not a recommendation; which one suits is the subject of T1413–T1422.
- **Published cases** are those of the evidence list (T1401, D901) for the unit whose step it is. A case is compared with a unit or its phase equilibrium, never with one equation, so all steps of a unit show the same cases. Steps of costs, streams and solvers have no such comparison and say so. After a change of the flowsheet the cases are hidden until the next run, since they were matched to the old conditions.

The table that joins steps with limits is `web/src/results/stepLimits.ts`. A test fails when a step has no rule or a rule fits no step, so a new step cannot arrive without this question being answered.

## D951 — Seeded local searches in the Study preview (T1502)

Keep the original scan and its scaling. The additional starts use a local seeded generator on the unit box. Each input uses its bound span, each constraint its largest absolute bound (one if zero), and the objective its existing scan scale. Retain all feasible trials in the shared search cache. Exhaustive integer searches need no additional starts. Limit interactive starts to 32 to bound repeated work per request. A preview reports the best point found and does not change saved Study settings.

## D952 — Recheck the selected Study point (T1503)

Use the existing final solve on the input document stripped of results, outside the optimiser's trial cache. A deterministic replay must return the same finite objective and raw constraint values exactly. Reject any mismatch. Report signed distances from the limits in original SI units. This does not change feasibility tolerances. Only a completely solved exhaustive search can establish infeasibility. Other searches report missed constraints at the closest trial, a convergence failure or an unfinished search. Read property correlation ranges at the repeated point, leaving unavailable ranges explicit.

## D953 — Scope of the additional Study objectives (T1504)

Capacity counts the annual mass of all product outlets on the footprint report's operating basis. Missing feed carbon factors do not enter that mass. Utility emissions remain explicitly scoped to utilities. A selected waste outlet is evaluated as mixed waste by the waste report. Neither selection changes outlet classifications. Total utility demand sums utility consumption in watts.

The Study NPV is a before-tax comparison with fixed annual revenue. Use USD, whole operating years and discount rate from Economics. Each trial supplies total module capital and annual utility costs to the cash flow calculation. Do not add a separate annual OPEX input that could already include the same utilities. The label and help state the limited scope. Missing economic inputs or incomplete costs prevent a value.

## D954 — Match equipment service before comparing costs (T1505)

Solve two independent editable documents without an active Study. For pressure equipment, use the original outlet pressure and a separate trim heater or cooler to match temperature. Report shaft power, intercooling and trim duties separately. For exchangers use the original duty and pressure drops. Flow arrangements compare required UA, not installed area. Plate geometry must supply sufficient area with the entered plate count and angle and model defaults elsewhere.

Compare inlet, outlet and process boundary temperature, pressure, molar flow, vapour fraction and mole fractions and exchanger duty. Relative 1e-7 and absolute 1e-9 in engine units are numerical identity checks for two solves with the same model, not validation tolerances. Reject a mismatch. A missing equipment correlation cannot contribute a zero capital cost.

## D955 — Sampled Study comparison (T1506)

Enumerate one design input on an evenly spaced grid for a small flowsheet. Use the same seeded T159I Latin hypercube at each point. Report the best nominal point and the best arithmetic mean among designs satisfying every sampled constraint. Neither is a guarantee beyond the grid or draws. A failed simulation ends the comparison. Never average a reduced sample.

Limit the interactive grid to 256 simulations including one nominal run per design, consistent with the existing exhaustive Study grid size. Exclude Adjust because it would make the count unpredictable. Each worker step runs one simulation and retains completed rows. The current design is eligible only after its last sample.

## D957 — Published objective checks for Study (T1508)

Before running the comparisons, freeze the cases and acceptance criteria. Use Jamil and Yang, [A Literature Survey of Benchmark Functions for Global Optimization Problems](https://arxiv.org/pdf/1308.4008), Beale (p. 7, function 10), Booth (p. 9, function 20) and three-hump camel (p. 10, function 29). Use the printed boxes, zero objectives and minimisers. Exercise Study with four starts, seed zero and the same initial point (−1, 1) in each box. Check both coordinates after a cold replay. These dimensionless analytic tests assess the optimiser and formula evaluation only.

Require absolute error at most 0.001 per coordinate and 0.000001 in objective, together. Relative error is undefined at zero. A thousandth resolves three decimal places on these unit-scale variables and is well above a normalised COBYLA final radius of 0.000001 mapped across even the widest box (20). The squared threshold independently checks residuals at that scale for quadratic behaviour near a minimum. Record every miss, including a low objective at the wrong coordinates. Require exact replay under T1503.

Separately enumerate both endpoints and every half-unit for Beale and whole unit for Booth and camel. These are the coarsest uniform subdivisions of one unit containing the printed solutions. Require exact grid minima and coordinates since all three evaluate exactly to zero at binary-representable grid points. The scans check finite grids only.

## D958 — Prospective System 2 replay (T1509)

Patil and Jadhav (2016), Table 1 p. 1626 and Table 4 pp. 1629–1630. Freeze before solving. Keep D851 unchanged. For System 2 use the same fixed-input conventions, PR defaults, saturated liquid transfer and zero pressure drop. Require the printed stage numbers, feeds, reflux and distillate rates, allowing only floating-point conversion. Require column closure within 0.00001 kmol/h and derived bottoms within half the last printed digit. Check each signed duty and each sequence reboiler total separately for the correct sign and absolute error within 2% of the printed magnitude plus half its last printed digit. The same simulator comparison and printed-resolution rationale as D851 applies.

Require both designs to meet every printed purity minimum without rounding. Report component recoveries. An ordering counts only if all checks pass, the published and calculated gaps exceed the sum of the half-digits of the printed totals and their signs agree, and common product recoveries are documented and met. Fixed rates alone do not establish equivalent separation. Missing recovery specifications bar a G1 claim. CET 76 Tables 3–4 supply rankings only and cannot fill missing inputs here.

## D956 — Freeze and compare Study projects (T1507)

An opt-in preview keeps up to three distinct feasible input tuples ordered by the selected objective. Exact tuples avoid arbitrary similarity thresholds. Adjacent trials may represent the same local minimum. Reuse the best point's final verification and spend additional budget on fresh solves of the other candidates. Drop any candidate failing exact observation replay. Project copies preserve formulas, Set and Adjust and omit optimisation, sensitivity and saved results. This holds the selected inputs fixed when the project is opened again.

## D959 — Reuse identical shortcut inputs only (T1510)

Within one screening call, reuse the shortcut result for the same generated column options, specifications and complete inlet state, including composition, enthalpy and vapour fraction. Use exact equality. Limit this path to unmodified generated four- and five-component trees. Retain ordinary simulation for edited cases and diagnostics. No reuse across property packages or requests.

An interval and a split alone identify 10 or 20 cuts, but upstream non-key distribution changes the stream that reaches them. Reusing a result on that basis would change reported duties. Keep the existing separation model and describe the count shortfall in validation/t1510.

## D960 — Template sidecars (T1522)

Pair each examples/*.opd.json with a versioned *.template.json by basename. The OPD reader and format stay unchanged. Store input references and units, never a second copy of their values. A null limits field permits only the saved point. An interval must include its source and the saved input. No range is inferred from one successful solve.

The source points to the description in the original document. The assumptions fix composition, topology and property package. Alternatives are related examples with their own assumptions. The reference_cases state means that named repository validation cases use that exact example. It makes no claim about other conditions, whole-plant validity or agreement. Without a linked case the state is unverified.

<a id="D961"></a>
## D961 — Preliminary sizing for two shortcut templates (T1523)

Capacity means fresh S1 mol/s. Keep the feed ratios and compositions. Scale all fresh flow rates and recycle initial estimates together. Support positive capacity up to the saved base point and reflux factors above one up to the saved factor. These are software limits chosen to avoid extrapolation above the saved load or reflux factor. Heavy-key recovery must be strictly between zero and one as required by the shortcut model. The lower flow and reflux bounds, and both recovery bounds, are open. A failed solve or unmet minimum benzene mole fraction yields no project. The user chooses the recovery. The purity is a requirement checked on the solved distillate.

Report theoretical stages and reboiler duty from the solved shortcut. With a total condenser, approximate the overhead vapour flow as distillate times (1 + reflux ratio). Use the ideal gas law at column pressure and distillate temperature, R = 8.31446261815324 J/(mol K) from the exact SI constants k and N_A ([BIPM](https://www.bipm.org/en/measurement-units/si-defining-constants)). Top area equals that volume rate divided by the user's positive velocity. This is a circular top-section estimate only. No tray flooding, pressure profile or mechanical sizing is implied.

## D962 — Energy template checks (T1527)

Keep the original rankine-turbine benchmark limits for turbine power and exit quality and the dwsim-exchanger-ua case limits for heat recovery. Check the turbine separately and at the inlet of an ideal Rankine cycle using the same steam stream, expansion and exit pressure. Close the cycle thermodynamically at the boiler outlet with saturated liquid leaving the condenser, ideal pump and no additional pressure losses. These are explicit teaching assumptions. No source for whole-cycle efficiency is claimed. Require the exit temperature, pressure and flow to match the specified inlet and the heat and shaft balance to close within 1e-5 relative to boiler duty, using the existing plant balance scale. This is an internal check only.

## D963 — Chemical production replay (T1530)

Use the unchanged DME, ammonia-equilibrium and methanol-packed-bed case limits at 0c08d2e. For the methanol flowsheet conversion keep the same relative 2% outlet molar flow criterion as the standalone model. Use the printed case feed, reactions, bed and cooling data. The ideal-gas flowsheet computes heat and transport properties instead of fixing them. Report any difference without refitting. For MTBE check the activity quotient with the existing 1e-6 relative criterion from test_liquid_equilibrium.py. This checks the supplied correlation internally. It cannot establish independent agreement with an experimental outlet.

## D964 - Prospective Selexol replay (T1529)

For a future matched-input replay, require CO2 and H2 mass rates in A7–A8 streams 4–7 within 2% of each printed value plus half its last digit. The relative limit scales with load and the half-digit allowance covers rounding. Require CO2 recovery, (stream 6 + stream 7 CO2 mass rate) / stream 1 CO2 mass rate, within 0.2 percentage points of the mass-derived reference to check overall separation on a common scale. Use kg/h and exclude the disputed kmol/h totals pending confirmation.

## D965 - Prospective Nieminen methanol checks (T1530)

Use the S1 gas-phase and S2 2-butanol cases as independent Aspen Plus references only at documented unit boundaries. Use the more precise source entry for the same quantity where consistent. Compare kg/h and signed kW on matching bases. Mass rates must agree within 2% relative plus half the last printed digit, temperature within 1 K plus half the last digit, and a resolved calculated pressure drop within 5% relative plus the two pressure rounding allowances. Vapour fraction must agree within 0.02 plus half the last digit when a decimal fraction is available. Integer phase labels are categorical. Methanol purity and per-pass CO2 conversion must agree within 0.5 percentage points plus half the last digit. Duty must agree within 4% relative plus half the last digit. The relative bounds scale with load, the temperature and phase limits follow the repository's usual state checks, and the duty bound accounts for energy sensitivity within its standard simulator comparison range. The purity and conversion bound compares the same composition metric directly.

Keep conflicting references and missing settings as gaps. Exclude imposed values from pass counts. Apply the same limits to explicitly labelled alternate-method runs, and keep the matched replay partial. See validation/T1530.md for unit boundaries and the commit checkpoint.

## D966 - Nieminen alternate-method unit screens (T1530)

Use SRK for the high-pressure packed bed and Peng–Robinson for FLASH3. Use the printed component mass rows to build each independent feed because the rounded molar rows disagree with them. The D965 limits apply unchanged. The source precision does not resolve the reactor pressure drop or reconcile the S1 mass-derived CO2 conversion with §3.1. S2 stream 33 methanol remains disputed. Keep these validation-only cases out of the template library.

<a id="D967"></a>
## D967 - Prospective refrigeration cycle checks (T1531)

Replay the Purdue valve example and the Nakaravarayut–Prasartkaew refrigerant loop at their published pressures, outlet conditions, flow and isentropic efficiency. Use PRSV for both before seeing any results, following the existing refrigerant valve benchmark (T631). Label these alternate-method comparisons against CoolProp and REFPROP respectively. Use pressure and temperature pairs for the paper's superheated and subcooled endpoints because its saturation temperatures are approximate. Compare compressor work delivered to the refrigerant.

For each calculated temperature use 1 K at saturation and 3 K at compressor discharge (including the isentropic discharge where reported), plus half the last printed digit. The saturation limit follows `validation/README.md`. The larger compressor limit accounts for the entropy and enthalpy flashes, and the paper's reported temperature uncertainty of ±1.5 K is within it. Use 0.02 absolute plus half the last digit for calculated two-phase quality, following the repository's vapour-fraction limit. For enthalpy rises and drops, heat duties and compressor power, use 4% relative plus rounding. Use 4.8% for the paper's evaporator duty to reflect its stated calorimetric uncertainty. The 4% limit is the upper end of the repository's normal simulator duty range. Compare enthalpy differences on a mass basis and add the half-digit allowances of both endpoints. For COP, use 8% relative plus rounding for Purdue, allowing for uncertainty in both numerator and denominator. For the paper use its published ±0.23 absolute COP allowance, inclusive of rounding.

Exclude imposed values and unreported outputs from the literature pass count. Preserve any discrepancies and unresolved results as gaps. Require return-state temperature within 0.01 K and relative pressure, molar-flow and first-law closure within 1e-5, with the energy residual scaled by evaporator duty. These are internal checks for the cut loop, following the energy balance scale in D962. See `validation/T1531.md` for source values and file plan.

<a id="D968"></a>
## D968 - Prospective water treatment checks (T1532)

Use El-Dessouky and Ettouney, Chapter 2, Example 1, for sizing the single effect at its published product concentration. Use the book's bulk seawater heat capacity and boiling-point elevation with IAPWS-IF97 steam. Convert the saturation temperatures to pressures using IAPWS-IF97. Require evaporator area, steam mass flow and heat input within 2% relative plus half the last printed digit. Require steam economy within 0.02 kg distillate/kg steam plus half the last printed digit. The thermal limits allow for the different steam properties and the book's intermediate rounding. The economy limit allows for the uncertainty of the same steam flow when expressed as a ratio. Use the book's published duty and document its intermediate rounding. Exclude imposed states and the mass split fixed by the concentration target from the independent check count.

Keep the Al-Obaidi first-pass reverse osmosis replay partial pending a consistent measured operating point, measured outlet salinities and documented transport parameters for the actual feed. For a future matched point, use 2% relative plus rounding on permeate and concentrate volume rates, 0.5 percentage points plus rounding on volumetric recovery and apparent salt rejection, and 5% relative plus rounding on a calculated and independently reported pressure drop. These limits allow for the measured flow and ratio scatter in Table 4 and the sensitivity of friction predictions. Compare recovery and rejection on the source's volume and concentration bases. Exclude input pressures and drops from pass counts. Use half the last printed digit for each direct reading and propagate the separate allowances for derived references. Require relative internal total and solute mass closure within 1e-7, scaled by their respective feed rates. Require evaporator first-law closure within 1e-5 of steam duty. These are numerical checks distinct from literature acceptance. See `validation/T1532.md` for the audited numbers and file plan.

<a id="D969"></a>
## D969 - Prospective NETL Case 1 hydrogen checks (T1528)

Use Exhibit 3-4 stream 7 as the isolated reformer feed, stream 8 temperature and pressure, and the one primary reforming reaction from §3.4.1 in an ideal-gas equilibrium reactor. Use a Peng–Robinson flash at stream 10 temperature and pressure for the conditional knock-out screen. Derive its wet feed by applying the documented aggregate shift conversion to stream 9 using shift stoichiometry. Keep condensate mass from Exhibit 3-12 and stream 10 gas water fraction as partition targets. Treat these as alternate-method screens against an Aspen Plus design. Keep the Aspen replay, stage-wise shift and predictive PSA partial pending the missing inputs in `validation/T1528.md`.

Require total and nonzero component flow within 2% relative plus rounding, within the usual simulator flow range, with an absolute rounding bound for published zeros when modelled and resolvable. Require calculated methane or CO conversion and independently predicted H₂ recovery within 0.5 percentage points plus rounding to check the per-pass ratios directly. Require independently predicted PSA H₂ purity within 0.02 percentage points plus rounding, matching the scale of the reported impurity. Require knock-out gas water mole fraction within 0.0005 absolute plus rounding to allow for water VLE sensitivity while resolving the reported moisture. Use 0.02 absolute plus rounding for independently referenced vapour fraction, 1 K plus rounding for calculated temperature, and 5% relative plus rounding for independently referenced calculated pressure drop. These bounds follow repository phase and temperature guidance and scale the pressure allowance with the loss. Use half the last printed digit for each underlying reading and propagate rounding through derived references.

Exclude imposed inputs, outputs determined by imposed conversions or splitter recoveries, fitted values and unresolved references from independent check counts. Report internal mass and applicable element or component closure separately, within 1e-7 relative to the corresponding inlet rates. Require a matching thermal boundary before comparing duties. Record cases and templates after the maintainer's commit checkpoint.

## D970 - Prospective Lin sequence ranking (T1377)

Revised before any solve or model-to-source comparison. The published reflux settings came from purity design specifications. Making those reflux settings mandatory with different NRTL parameters confounds specification feasibility with model agreement. The scored replay now predicts reflux at common product specifications, and reports the ranking and quantity agreement separately.

Freeze this protocol before solving. Use EPB 118 and 811, the two published conventional direct/indirect pairs with opposite TAC ordering. Defer BPP 118 and 811 because their published product splits differ and their Aspen PR interactions are unconfirmed. Require each reconciled stream to agree with the source within 0.01 kmol/h plus half the last meaningful source digit. That bounds the reconciliation at about 0.04% of the smallest product. Use the full workbook precision and log source rate residuals. The record of sources, regressions and gaps is in [validation/t1377/LIN-2020.md](validation/t1377/LIN-2020.md).

Use a total condenser and kettle reboiler included in the reported stage count, consistent with the prior OPD replays and an Aspen-style stage indexing assumption. Keep reported feed indices. The tray-only sensitivity uses N + 2 and FS + 1 and is unscored. Use reported pressures as absolute top pressures and add 0.0068 atm between adjacent stages. Fix the saturated fresh feed at its receiving tray pressure and preserve computed intercolumn flow, composition and enthalpy through the receiving pressure flash. Use the bundled, cited ThermoML-based EPB NRTL pairs in both orders without refitting. The original Aspen properties, end-stage numbering and feed conditioning remain unconfirmed.

Impose common final A and C rates from the direct first distillate and indirect first bottoms, with B by balance. Each column has one distillate rate and one outside product purity specification. The direct train targets A in column 1 distillate and C in column 2 bottoms. The indirect train targets C in column 1 bottoms and A in column 2 distillate. Solve each reflux by a scalar root around the existing pressure-profile column. Use a target of 0.990001 with residual at most 5e-7 absolute to give the 0.990000 minimum numerical headroom. Predict both middle product purities independently. Require all six unrounded purities to meet the common 0.990000 minimum and verify the recoveries implied by the common rates as detailed in the validation protocol. Fixed published reflux is an unscored diagnostic.

For ranking eligibility, check stage and feed indices exactly, pressures within 0.01 Pa and imposed molar rates within 1e-5 kmol/h. Require total and each component molar closure within 1e-5 kmol/h and relative energy closure within 0.001 under the engine convention. Use the supplement formulas and fixed utility services with predicted duties and temperatures, published shell geometry, 8,000 hours/year and three-year capital annualisation. This is a conditional replay with published vessel sizing.

Report quantity agreement separately for each reflux ratio at 10%, each signed duty and same-service total at 4%, each end temperature at 1 K, and each column capital and operating cost and sequence TAC at 4%, all plus rounding. A duty sign reversal, invalid utility approach or nonfinite or nonpositive cost blocks a ranking verdict. Investigate before making a ranking claim if any reflux differs by more than 50%, any duty or cost by more than 15%, or any end temperature by more than 5 K, each plus rounding. These wider thresholds flag operation or cost discrepancies large enough to compromise the fixed design or utility basis. Rounding allowances are half the last meaningful source digit and add for sums.

A case reproduces the ordering when both sequences converge, meet the shared inputs, balances and product specifications above, and clear the investigation thresholds. The predicted and published direct-minus-indirect TAC gaps must have the same sign and both magnitudes must strictly exceed 4% of the sum of the two published TACs plus their combined rounding allowance. That margin protects the ordering against opposite cost errors at the quantity agreement limit. Require EPB 118 and 811 to pass separately for the two-direction claim. Record all quantity gaps. Keep the exact Aspen replay partial. Stop at the maintainer's commit checkpoint before any solve. G1 remains closed pending the maintainer's decision.

<a id="D971"></a>
## D971 - Prospective Rossetti ammonia unit checks (T1530)

Keep the six-bed Aspen Plus loop partial. Use Rossetti et al. Table 4 for local
boundaries and Table 5 for the 402-to-0 °C separation duty, with the block-name
discrepancy documented in [the source audit](validation/T1530.md#rossetti-et-al-2023-ammonia-loop-source-audit).
Use the reference adapter's SRK with its default interaction data, no parameter
fitting or method selection based on agreement. Preserve the printed SPURGO
methane mass fraction of 0.01193 alongside the documented correction of 0.1193.
Report the irreconcilable printed mass totals separately.

Use the following absolute error bounds for the conditional TP flash. Apply
source allowances as half the last meaningful printed digit, propagated through
products, sums and quotients. Report all deviations at the saved point.

| Output | Limit | Reason |
|---|---|---|
| Liquid and combined vapour mass rates | 2% of reference plus rounding | Uses the prior T1530 flow limit and scales with each phase flow. |
| Liquid NH3 mass fraction | 0.005 absolute plus rounding | Carries forward the 0.5 percentage-point product-purity limit. |
| Liquid H2, N2, CH4 and H2O mass rates | 5% of each reference plus propagated rate and fraction rounding | Screens dissolved gases and trace water at 199.91 bar, where cubic mixing and phase partition can matter. These are engineering comparison limits for an alternate property method. |
| Overall molar vapour fraction | 0.02 absolute plus rounding | Uses the existing phase-split limit and the Table 4 phase molar rates. |
| Signed separation duty | 4% of absolute reference plus 0.0005 Gcal/h equivalent | Uses the prior limit for property-sensitive duties, with heat removal negative and the full 402-to-0 °C boundary. |

Report vapour and liquid phase-rate complements, the phase-split ratio and
the composition and component-rate values together. Count only independent
outputs. One basis is liquid total, liquid NH3 purity and three liquid impurity
rates (H2, N2, CH4). The water rate, combined vapour total and vapour fraction
are derived from that basis and the fixed feed, and get descriptive error
checks. Duty uses a separate energy-property check. Imposed temperature,
pressure and feed are excluded. A difference outside a limit is a gap.

Audit the printed source balances using only propagated print precision.
For a later engine balance check at a fixed boundary use residuals of at most
1e-6 of each conserved inlet total for mass, N and H atoms, CH4 and H2O,
with an absolute floor of 1e-9 kg/h or kmol/h on the respective basis. This
tests numerical conservation and does not enlarge the source rounding
allowance. Use bed equilibrium at each published outlet T and P only as an
unscored thermodynamic diagnostic. A fixed-conversion replay or a purge
derived from the same outlet rates adds no independent material checks.
Stop after the source audit and this decision until the maintainer commits.

## D972 - Prospective WVU Unit 800 checks (T1525)

Use the base point in Richard Turton's WVU *Cumene Production - Change in
Reactor Conditions*, Appendices 1 and 2. Preserve the printed stream values.
For source balances allow half the last printed place per term (0.005 kmol/h
or 5 kg/h). Propagate those intervals through molecular weights, formulas and
stoichiometry. Read dashes as zero for bookkeeping and leave their detection
limits unspecified. For future numerical conservation tests use 1e-6 of each
conserved inlet total, with a floor of 1e-9 in kg/h or kmol/h on its own basis.

| Candidate comparison at the published point | Limit | Reason |
| --- | --- | --- |
| E-803 and E-805 heat removed, from the cooling-water side | 7% relative to the magnitude of the printed duty | Two temperatures rounded to whole degrees can give up to 1 K error on a 15 K rise. The remaining allowance covers the flow, pressure and duty rounding. Use IAPWS-IF97 for liquid water at the Table 2 inlet and outlet T and P. |
| V-802 liquid propylene and propane rates, once the source property settings are available | 4% of each printed rate plus 0.005 kmol/h | Both are minor liquid constituents sensitive to partitioning. Use the upper end of the repository's standard simulator-flow tolerance and one half-digit for rounding. |

The two cooling-water checks are isolated utility balances. They establish
agreement between the utility table and the reported condenser duties. Use
Stream 8 composition and component rates with 90 °C and 175 kPa imposed for
any future isolated flash comparison. Keep the flash partial pending the
property method and binary settings. Report complementary vapour rates and
phase totals as dependent quantities. Carry out mixer material balances with
the printed inlet component rates. Defer mixer temperatures until the
enthalpy and inlet pressure-conditioning inputs are known. Keep the
Stream 3 discrepancy, matched reactor model, columns and closed recycle partial.
The existing open-loop replay adds no new comparisons in this task. No
operating range follows from a single point under D960.

### R-801 cooled packed-bed comparison

Use Stream 7 and the printed kinetics as inputs. Table 1 gives 350 °C at
both ends. Table 2 and Appendix 2 describe steam generation, and the printed
duty implies a wall-area-weighted mean gas temperature of about 377 °C for
constant 254 °C coolant and uniform U. The isothermal conversion is a
diagnostic. The shell temperature profile and original thermodynamic model
are unavailable, so the cooled calculation is conditional.

Use the reported 6.50 m³ for catalyst inventory, distributed uniformly over
the 6 m length of the 234 parallel tubes. Use the printed U and 342 m² as a
pair and distribute their product uniformly. The U area basis is unspecified.
Use the published bulk density once to convert per-catalyst-mass rates to
bed-volume rates, with no voidage multiplier or additional effectiveness
factor. Use identical flow per tube, ideal-gas concentrations, constant
254 °C boiling coolant and a linear pressure profile between 3,075 and
3,025 kPa. Use existing gas-phase formation enthalpies and temperature-dependent
ideal-gas heat capacities for all five species. Compute each reaction
enthalpy at local T from stoichiometry and sensible increments from 298.15 K.
Keep outlet temperature and heat removed free. The current packed-bed API
supports cooling but cannot impose a linear pressure profile or use this
variable-property balance. A standalone validation calculation can reuse
the existing rate laws and property data without changing the packed-bed API
or inventing Ergun inputs. No calibration to Stream 8 or the reported duty.

| R-801 quantity | Published reference | Limit | Reason |
| --- | --- | --- | --- |
| Propylene conversion | (107.89 − 8.86) / 107.89 | 2 percentage points absolute | Allows a modest difference for the ideal-gas and shell-side approximations while checking overall reaction progress. |
| Cumene outlet | 94.39 kmol/h | 4% relative plus 0.005 kmol/h | Uses the upper standard flow limit and the print allowance for the main product. |
| p-DIPB outlet | 2.79 kmol/h | 10% relative plus 0.005 kmol/h | The lower-flow side product is especially sensitive to the hot spot through its higher activation energy. |
| Outlet temperature | 350 °C | 5 K absolute | Covers a modest thermal-model difference with uniform U and the constant boiling-temperature approximation. |
| Heat removed | 9,840 MJ/h | 7% relative | Screens the integrated wall heat against the published duty with the same relative limit as the other utility duties, allowing for the simplified shell-side boundary. |

The standalone calculation tests the source data and the property data. It is
no evidence for the simulator's own bed model. Run the same bed once more with
the existing packed-bed entry point and judge it by the same limits in its own
column. Its fixed inputs are constant pressure at the 3,050 kPa midpoint, the
same UA per length and constant 254 °C coolant, and constant heat capacity
and reaction enthalpies taken from the same property data at 377 °C and the
Stream 7 composition. That temperature comes from the reported duty, U and
area. Report both runs, also when only one meets a limit.

Use conversion and p-DIPB rate as the two independent material coordinates.
Cumene follows from those extents and the feed by stoichiometry. Outlet
temperature is the independent thermal coordinate. Compare the integrated
wall duty to the separately reported duty as an energy consistency check.
For fixed inlet and outlet states and extents the first law determines the
duty, so count three independent comparisons and show all five deviations.

Report the unscored peak temperature and axial location, area-weighted mean
temperature, and changes in the five results for one-at-a-time perturbations:
the 6.4028 m³ tube volume, inlet temperature ±1 K, coolant temperature ±1 K,
and UA ±5%. Use tighter integration to verify the peak and heat integral
and retain any failed or sharply sensitive run in the record. Stop before
any solve until the maintainer commits this amendment. See
[the audit and validation plan](validation/T1525.md).

<a id="D973"></a>
## D973 - Template regression replay (T1533)

Use the saved OPD point and each distinct lower and upper endpoint listed
in its D960 sidecar. Move one input at a time, leaving the others at the
saved point. For D961 capacity, S1 and S3 describe the same load change in
HDA. Scale every saved stream flow, including recycle initial estimates,
together, as the sizing tool does. Deduplicate identical input points.
Probe the exact open D961 boundaries and report their actual outcomes.
A documented open boundary that rejects the input remains an open-boundary
finding. Only a recorded rejection at that exact input with the same error
is accepted by CI. A supported point that fails to solve blocks CI.
Null limits give only the saved point and count as no published range.

A solve requires convergence, returned stream and unit results, and no
engine errors. Use the existing flowsheet benchmark and its absolute or
relative limits, units and references at the saved point, including any
explicit alternate package in a linked case. Apply reference limits only
at their documented inputs. Endpoints without matching references carry
convergence checks only. Unverified points remain unverified.

An out-of-limit result remains a gap only when the existing case marks that
specific measurement and the corresponding checked-in replay records its
deviation for the same reference, unit and tolerance. Its absolute
deviation may not grow, apart from floating-point noise at relative
1e-9 (absolute floor 1e-12). Missing values, new misses and larger misses
fail CI. A recorded gap contributes zero passes. The benchmark's existing
closed-gap rule still requires removal of a resolved case note.

Reuse the Validation Center report job's benchmark answers. Budget up to
one additional minute for template coverage and report its elapsed time
on each run. The scheduled campaign's disturbed points serve a separate
purpose and are not substituted for these exact points.

<a id="D974"></a>
## D974 - Controlled flowsheet changes (T1534)

- Insert a heater, valve or expander with caller-supplied SI specs on a
  stream between two units. The original stream becomes the inlet and keeps its state.
  A new stream connects the new outlet to the old destination.
- Remove one of those inline units if it has one distinct inlet and outlet
  and the outlet has no saved state. Keep the inlet and connect it to the old
  outlet's destination. Refuse a bypass that would create a self-loop.
- Replace a valve/expander or a single-/multistage compressor using the T1505
  pairs and caller-supplied SI specs. Both equipment types use the same
  inlet and outlet roles, so the connections stay in place.
- Reconnect two distinct outlets of the same unit by exchanging their
  destinations. Both ports remain occupied and the unit-to-unit links stay
  the same. Stream identities and states stay with the source ports.

Validate every candidate with the reference adapter's input checks. Keep
provenance beside the ordinary OPD document, with the caller's parent ID,
rule, target and arguments. Discard stale results. Refuse populated
sections that may carry references to the edited equipment or streams
(studies, assignments, safety, P&ID, drawing, subflowsheets and economics).

Structure is the directed graph of unit types and port roles at both ends
of each stream, including port occupancy. Mixer inlets share one role,
including unnumbered and nonconsecutively numbered ports. Simple splitter
outlets share one role because all carry the inlet state, with flow split
determined by specs. Line manifold inlets feed one header and its outlets
are parallel lines distinguished by their specs. Multistream exchanger
passages of the same hot or cold family can move as inlet/outlet pairs.
The hot and cold families, component splitter top and bottom, and column
products and staged feeds keep distinct roles. IDs, names, layout, order,
specs, options, stream states and thermodynamics do not count.

Use joint color refinement to prune exact backtracking over graph vertices.
Check directed, port-labeled adjacency and edge multiplicities under the
mapping. The search has factorial worst-case growth in the number of
vertices, including exchanger passages. Cap each comparison at 50,000
attempted vertex assignments. A comparison that exhausts the budget raises
`StructureComparisonLimit`. Batch generation reports
`structure_comparison_limit` for the undecided proposal and leaves it out.
Existing reference validation rejects two streams on a single physical port.

Keep up to 32 distinct changed structures per batch in proposal order.
Callers can lower the cap. Report rejected and duplicate proposals, including
proposals structurally equal to the parent. Once the cap is reached, report
the count of any remaining proposals as unprocessed.
<a id="D975"></a>
## D975 - Product route comparison basis (T1537)

Inventory the complete raw-feed-to-product flowsheets. Count the Patil
direct and indirect fractionation sequences as distinct routes from a mixed
aromatics feed to benzene, toluene and p-xylene. Benzene also has toluene
hydrodealkylation (HDA). The Turton teaching design is the HDA representative
because it carries the D961 operating range. The CHEMCAD reconstruction is
another model of the same route. Acetone, 1-butanol, carbon dioxide, sodium
bicarbonate, sodium chloride and sodium sulfate decahydrate each have one
complete route. Standalone unit examples, unfinished synthesis trains and
extractive columns without solvent recovery are outside the route boundary.
Only designated products count. Side streams, utilities and waste streams
do not count as separate product routes.

Match a caller-specified rate of the target component at the product outlet
in mol/s and a minimum outlet mole fraction, with the same operating hours
per year for all routes. Accept a positive rate within 1e-6 relative of the
target, a numerical matching limit. Apply the purity minimum directly.
For Pitzer filter cakes, include crystals and entrained liquor in the
outlet mole balance. Convert crystal kg/s to mol/s with the same component
molar masses used by the brine adapter. Apply a raw feed's kg price to its
whole mass flow, including any separately reported solids.
Use the D960 saved point unless the sidecar supports the change. Apply D961
to HDA by scaling fresh feeds and tear estimates together. Convert product
capacity to the fresh-feed scale with the solved base yield, keep all other
specifications fixed, and verify the actual scaled product rate by solving
again. Require every fresh-feed rate to stay within its documented range.

The boundary covers fresh feeds, on-site process equipment and purchased
utilities up to the designated product outlet, including closed recycles.
Use one caller-sourced USD price per kg of each named raw feed grade and one
USD/J tariff per used purchased utility, already on the common cost year.
Use the utility selection and temperature assumptions of the existing
module costing catalogue, and apply the supplied tariffs to those assigned
loads. Use the caller-sourced cost index for that year in the existing
module estimator. Report total module capital and annual feed and purchased
utility costs. No sales, by-product or export credits, disposal charges,
labour, maintenance, financing, or annualized capital are included.
Material prices share a feed grade only when the route inventory identifies
the same feed basis. A missing price is never set to zero. An explicit
sourced zero is a stated price.

Rows are comparable when both reach the common throughput and purity on a
closed, supported flowsheet and have a complete price and equipment basis.
Keep refused rows with reason codes and omit cost totals for them. Refuse
unsupported points, missed throughput or purity, unclosed loops or unsolved
flowsheets, missing prices, infeasible utility assignments and missing
equipment costs. Feed, product, ideal mixing and splitting nodes carry no
equipment estimate. Other process units require a cost, including valves.
Capital is a conceptual Class 5 screening estimate. Feed and utility sums
are screening estimates on simulated flows and caller prices. Preserve
costing warnings, including size extrapolation. No estimate accuracy band
or plant economics validation is implied.

## D976 - Maintainer opens G1 on EPB 118 (2026-12-28)

Berkay opened G1 on the conditional D970 EPB 118 result. EPB 811
remains unresolved. In the last indirect column the paper's ethanol /
1-propanol relative volatility of 2.022 gives minimum reflux near 0.91,
while the paper prints 0.635. The 1-propanol / 1-butanol discrepancy
comes from the bundled NRTL pair. The authors' parameters are needed.
See [the Lin replay](validation/t1377/LIN-2020.md#property-sensitivity-after-the-scored-run-unscored).
Keep new results marked not validated until validated against each task's
own published example.

## D977 - Common product basis and solve limits for four components (T1511)

Order components A to D from light to heavy. Use one feed, property method,
column pressure and set of caller-supplied molar purity and recovery minima for
all five trees. Allocate the adjacent impurity transfers once with T1373
`key_losses`, multiplied by 0.999 as in the ternary plan. For each product
its own molar rate is the feed component rate less both outgoing transfers.
Its total rate adds both incoming transfers. Planned purity is own rate over
product rate, and planned recovery is own rate over fresh-feed component rate.
Use the common planned values for all four products. Test every outlet against
the caller's minima and within 5e-6 absolute of both its common purity and
recovery. The maximum spread between qualifying rows is therefore 1e-5 in
each quantity. Use the engine's existing ternary acceptance rule for ternaries.

For each column, specify (1) the sum of planned product molar rates on the
distillate side and (2) a mole fraction, adjusting reflux with the existing
T1373 purity target. When the distillate is a single final product, target
its final purity. Otherwise, when bottoms is a single final product, target
its final purity. In AB/CD, target the B mole fraction in AB from the planned
component allocation into A and B. For any initial trial without a published
design, initialize stages and reflux from the T1510 shortcut screen as in T1373.
At fixed column designs the three reflux targets do not guarantee all four
final purities. Exact common product rates already follow from the three
distillate rates. Use remaining stage or feed-stage choices for a bounded
correction where needed. Assess all four products from solved outlet states.

Use relative total mass closure of 1e-4 of inlet mass and relative energy
closure of 1e-3 of the largest energy term per the existing engine convention.
Assess both per unit and over the train. For each component, require the
absolute molar residual to be at most the larger of 1e-9 mol/s and 1e-4 of
that component's inlet rate at the column or train boundary. Compare summed
reboiler duties only for qualifying rows.
Report all five rows, each with targets met, a physical screen reason, a
column/solver failure, an outlet specification or balance mismatch, or a
budget stop. Report failed checks with achieved and required values when
available. A material-bound proof applies only to the specified design.
Use the T1510 store to reuse exact shortcut states. A shortcut cost
elimination alone cannot skip a T1511 rigorous trial.

Allow one initial flowsheet attempt per tree before retries, at most two
correction trials per tree and 15 flowsheet attempts overall. This budgets
up to 45 rigorous column target searches, including failed trials. Count
internal reflux evaluations and record elapsed time. Stop starting attempts
after 55 s elapsed. A stage solve already in progress can overrun this
cooperative deadline, so use interruptible execution or a 60 s external
timeout for replay scripts. Record untouched rows as budget stops where
applicable. These limits are prospective, with performance still to be
measured.

The [source audit](validation/t1511/SOURCES.md) found no complete published
case. No reference scoring limits apply yet. When a complete original is
available, record limits based on its reported precision, model settings and
ranking gaps before replay. Until then all four-component results are
not validated.

Offline runs (added after the first run): the replay script may give each
tree its own process and 240 s in place of the 55 s interactive budget. The
rounds, attempts per tree and acceptance limits stay unchanged.

## D978 - Prospective minimum-boilup check against Ghadrdan Table 1 (T1511)

Compare the five simple trains in Fig. 1 by topology. Use the same equimolar
alcohols, saturated-liquid fresh feed, and 95% component recovery basis.
Use Underwood minimum vapor flow, with saturated-liquid column feeds and
constant molar overflow on the shortcut basis. For each cut, use
`V_min = (R_min + 1) D`, with that column's own distillate flow `D`.
Divide each minimum rate and their sum by the original train feed.
Include no finite-reflux factor,
energy duty, cost, or Kaibel result. Do not substitute a per-column key
recovery for a final recovery. If the publication does not specify the
allocation of impurities, use the D977 adjacent transfer allocation with
each interior component's 5% loss split equally between its neighbours and
each end component's loss assigned to its sole neighbour. Use this
allocation without the numerical margin for the shortcut check only.
Treat any unreported pressure or volatility settings as an explicit
model assumption. Use the cited bundled NRTL fits at 101325 Pa if the
published volatility basis cannot be recovered. The comparison is then
conditional on that basis.

For each of the 15 column values and five train totals, allow 5% of its
printed normalized value plus 0.00005 for final-digit rounding. The
relative term is a prospective model allowance for using representative
constant volatilities and a documented allocation of non-key leakage.
It is not a confidence interval. Also require specified final recovery
and material closure on the common shortcut allocation. The order is
reproduced within resolution only if every value passes, the winner
group matches, and every pair distinguishable in the source keeps the
same order and remains distinguishable in the replay. For both sets, use
D772's root-sum-square rule with the above allowances for each train as
the absolute bands. Pairs within that combined band have no required
order. Report whether the raw order also agrees.

For the separate unvalidated D977 rigorous demonstrations, compare
qualifying reboiler totals using the same D772 rule with a deliberately
conservative 30% screening band per total (D770). This is a reporting
assumption for the engineering run. It does not validate a duty or
provide a calibrated uncertainty. Fewer than two qualifying rows give
no pairwise ranking.

## D979 - Correct floating four-component purity by product rate (T1511)

Written after the D977 runs and before any D979 run. Replace stage changes
with the D852 first-order material-balance correction shared with the
ternary evaluator. Change the distillate rate of the column that produces
the floating product, while holding its companion purity specification.
For a purity miss of either sign, the floating rate changes by its current
rate times its signed purity error divided by the planned floating purity
plus the observed companion purity minus one. Reverse the delta when the
floating product is bottoms. If two independent terminal cuts miss, apply
both corrections in the same retry. An off-target fixed product remains
an assessment failure. Skip unphysical rate changes and corrections
without a complete, balanced solve. Recheck all outlets after each retry.

Use D852's comparison basis of matched purity and recovery at or above
the requested minimum. Holding the common planned recovery within 5e-6
would effectively fix the product rate that this correction needs to move.
Report actual recovery and deviation from the common plan for every
product on each measured row, and the per-component range across measured
rows. The resulting basis is matched purity with recovery minima.
Keep the 5e-6 absolute purity limit, all caller minima, all D977 balance
limits, three rounds, 15 attempts and the existing time budget. A matched
published finite-stage reference is still required for validation.

## D980 - Five-component rigorous engineering trials (T1512)

Prospective basis. Use two engineering feeds, with no published five-component
benchmark implied:

- Hydrocarbons use `engine/tests/test_sequences.py::case(5)`, also used by
  T1510. Equimolar isobutane, n-butane, isopentane, n-pentane and n-hexane
  at 100 mol/s and 500000 Pa, saturated liquid, with the bundled PR model.
  Minimum molar purity is 0.98 and recovery is 0.97 for each product.
- Alcohols extend the four equimolar normal alcohols in the T1511 source
  audit (Ghadrdan et al., 2011, Table 1) by adding 1-pentanol and making
  all five fractions 0.2. Use saturated liquid at 100 mol/s and 101325 Pa,
  Dortmund UNIFAC (Weidlich and Gmehling, 1987, as implemented in the
  reference adapter), and 0.95 minimum molar purity and recovery. These
  five-component inputs and the property method are engineering choices.

Apply the D977 common adjacent-transfer plan including its 0.999 margin
to all five products and use the same feed, property method and pressure
in every tree. Set each distillate rate to the sum of its planned product
rates. Target the singleton distillate's purity when present, otherwise
the singleton bottoms' purity when present. If both outlets are groups,
target the light key in the distillate group: divide its own planned
product component rate plus its planned transfer into its lighter
neighbour's product by that group's rate. Use the existing stage and
reflux starts and the D979 terminal rate correction. Check every product
against both minima and within 5e-6 absolute of planned purity, with D977
mass, component and energy closure limits. Record actual recoveries and
deviations from plan. An unmatched fixed purity or an unreachable target
remains a partial result for this engineering design.

For five components, try reliable kept shortcut scores in increasing
order, then inconclusive rows in generation order, then cost-eliminated
rows in increasing score order. Ties keep generation order. Cost alone
cannot exclude a rigorous candidate. A physical screen halt blocks all
trials. Try every eligible tree once before corrections, with at most
three rounds, 15 total flowsheet attempts and 55 s to start a trial.
An in-flight solve may finish after the deadline. Keep every row in the
output. Unattempted budget stops have zero attempts and the budget reason,
with blank rigorous duties and products. Six components stay at screening.

The offline reference attempts all 14 trees, independently with three
rounds and a 240 s cooperative allowance per tree. Rank only qualifying
common-purity rows by summed reboiler duty. Retain the minimum and every
row whose difference from it is within the quadrature of 30% of each
total (D978). A budget run passes coverage only if it rigorously
qualifies at least one member of that full-run group. Report group size
and all missed members. When all are indistinguishable, this tests that
the budget qualified a representative, with no claim that the raw
minimum was recovered. Incomplete full-run qualification leaves
coverage inconclusive. Report time and memory on a computer and a phone
when measured. All results remain not validated.

## D981 - Exact reuse and timing for five-component column targets (T1512)

Freeze this comparison before measuring. Use the first D980 screening row
on each feed (hydrocarbon SEQ-8 and alcohol SEQ-6). Run one tree at a time
with one native numerical thread and the same 240 s allowance and three
rounds. Exclude imports and screening. Record wall time, fixed-reflux
column solve calls, flowsheet attempts, and whether the first attempt
returns before 55 s. Compare before and after on the same machine.

Exact reuse requires identical reported statuses, reasons, attempts,
product and balance figures, duties, reflux, and solved stream and stage
profiles. Exclude timestamps and timing counters. Reuse only successful
column target searches with identical full inlet states, thermodynamic
method and parameters, and column specifications, options and ports,
within one evaluation. A rate correction invalidates its changed cut and
any downstream cut whose actual inlet changes. Preserve the target bracket,
Brent evaluations and trace, the balance criteria and the D980 schedule.

If a separate warm-start trial is needed, retain the cold fallback and
require the same qualifying statuses and balance checks, duties and
reflux within 1e-5 relative, stream and stage mole fractions within 1e-7
absolute, and every D980 product and balance limit. Compare against the
cold solver before enabling warm starts. Record timing separately for
warm and cold trials. Ordinary flowsheets keep the cold path. Time and
memory in the desktop and phone app remain separate measurements.


## D982 - Utility-based column pressure candidates (T1513)

Prospective rule, recorded before screening or solving any comparison.
An optional request `pressure_selection: {}` uses the generated shortcut
columns in feed-to-product order. The input `pressure` remains the common
pressure in fixed mode and a trial pressure in utility mode. Use planned
distillate and bottoms compositions from the common adjacent-transfer
allocation (D977, including its numerical margin). Use bubble pressures
at the limiting temperatures of the three cooling services and three steam
levels as trial boundaries. Include atmospheric pressure, the submitted
common pressure, the supplied decomposition temperature boundary when
available, and arithmetic midpoints between successive in-range boundaries.
Use the request's property method. An unavailable boundary flash adds no trial.

The condenser uses cooling water, refrigerated water or refrigeration.
The reboiler uses LP, MP or HP steam. Use the temperatures and prices in
`utilities.default_utilities` (WVU design-project utility basis) and the
10 K default minimum approach in `utilities._calculate` at both ends.
Use the isothermal column-duty convention and tests of `utilities._fits`.
Exclude fired heat. At each trial solve the existing shortcut with the
actual upstream shortcut inlet. Use its outlet temperatures and duties to
find the cheapest eligible service at each end. Minimize their combined
utility bill locally, breaking exact ties by lower pressure. Carry the winning
outlet states downstream. This finite greedy search covers local candidates.

Exclude pressures below 101325 Pa (no vacuum equipment) and at or above
the lowest pure-component critical pressure in the feed (conservative
bound of the binary boiling screen). Require a successful two-phase
shortcut and the existing azeotrope, relative order and second-liquid
checks at each selected pressure. Exclude a trial with absent eligible
utilities, invalid equilibrium, or an endpoint at or above a caller-supplied
decomposition temperature. Recheck that limit over the rigorous stage
profile and check both utilities with actual rigorous outlet temperatures.
When decomposition data are absent, report the limit as unknown. Leave a
train with an unqualified cut unresolved. Treat columns as constant-pressure
with the existing inlet enthalpy convention. Pressure-transfer hardware,
power and capital, vacuum operation, pressure drop and heat integration are
outside the objective.

Rank annual condenser plus reboiler utility cost on the same WVU basis
at 8000 h/year in both modes. Hold feed and targets fixed. Apply the
existing common-plan rigorous assessment, 5e-6 absolute purity match,
caller purity and recovery minima, and existing flow and energy closure
limits. Attempt both topologies in both modes even if shortcut cost would
eliminate one. Apply D772 with 10% per annual bill (D777's paired-cost
assumption). Report raw order. Require an opposite order with signed cost
differences outside the combined bands in both modes for a demonstrated
ranking change. A missing qualified row leaves the comparison unresolved.

Start with equimolar n-pentane / n-hexane / n-heptane, saturated liquid,
101325 Pa, 100 mol/s, PR, and 0.98 minimum molar purity and recovery.
This places the light product near the cooling-water boundary while
keeping both cuts in a simple homologous series. If needed, try equimolar
propane / n-pentane / n-hexane at 500000 Pa (different cooling services)
and the first screening fixture, equimolar benzene / toluene / p-xylene
at 101325 Pa (warmer reboilers). Both use the same saturated-liquid basis,
throughput, PR and targets. These are engineering inputs. No sourced
decomposition temperature is specified for these feeds. All results
remain not validated under D976.

## D983 - Condenser-to-reboiler heat recovery (T1514)

Prospective limits, fixed before calculations. Opt in with
`heat_integration` on a rigorous ternary sequence. Either total condenser
may supply the other column's reboiler, one direction per run. Default to
the second condenser supplying the first reboiler. Solve the same sequence
without the link as the baseline, preserving the feed, stages, feed stages,
property method and common purity and recovery targets. Use the requested
pressures or D982 utility-selected baseline. Assess each ternary topology
independently of the original shortcut cost elimination.

First check the solved baseline temperatures. If the approach is too small,
hold the receiving pressure fixed and try raising the donor pressure. Use the
solved donor distillate composition and bubble pressures at the receiving
bottoms temperature plus the 10 K minimum and trial margins of 1 and 5 K,
in that order. Reuse D982's atmospheric floor, strict lowest pure critical
pressure ceiling, phase and binary equilibrium checks, decomposition limit
(when supplied) and eligible steam and cooling utilities. Require a valid
rigorous re-solve at the new pressure, with the D982 and existing ternary
product and balance checks. Use the first qualified point. This is a bounded
screen, with no pressure optimum or proof of infeasibility.

Use the utility model's isothermal column duties. Require at least 10 K at
both ends and throughout this constant-temperature exchanger. Use the solved
distillate and bottoms temperatures and the smaller of available condenser
heat and required reboiler heat. A utility cooler rejects the unused heat
or a steam heater supplies the deficit. Verify both duty splits and the
equal and opposite transfer to 1e-9 relative or 1e-6 W absolute. Recheck
the two-column boundary with external heat and the existing 1e-3 relative
energy and 1e-4 mass limits. Apply the D977 component limit of max(1e-9 mol/s,
1e-4 times inlet component molar flow). Keep the existing 5e-6 common purity
match and the requested recovery minima.

Price remaining external duties with the WVU catalogue. Use existing
`hydraulics` and `costing._Costing` column shell, tray and utility exchanger
correlations on each solved design, using the actual column pressures and
trim loads. Size the linked exchanger by Q/(U times the temperature
difference) with the costing default U of 500 W/(m² K). Use the existing
fixed-tube-sheet bare-module and pressure correlations at the higher side
pressure and the standard total-module factor. Report the exchanger and
the column shell cost changes separately from the net capital increment.
Use the same USD basis (CEPCI 397) and 8000 hours/year on both sides.
Use D772 combined uncertainty with the D777 10% scenario on each utility
bill, and optionally annualize capital at the caller's charge. Scope is a
steady-state duty allocation with constant pressures and isenthalpic
inlet adjustments. Pressure-transfer equipment, work and capital, piping,
control, exchanger rating and hydraulics, pressure drop, fouling,
temperature glide and dynamic operability are outside the estimate.

Demonstrate the direct D982 equimolar n-pentane / n-hexane / n-heptane case
at 100 mol/s, saturated liquid, 101325 Pa fresh feed, PR, 0.98 minimum molar
purity and recovery, with the D982 utility-selected baseline. Decomposition
temperature is unknown. Use the second condenser to heat the first kettle.

For Mtogo et al. (online 2022, DOI 10.1021/acsomega.2c05959), use only
Tables 1–4. Check the Table 3 differences within 0.015 K (three separately
rounded temperatures at 0.01 K precision) and apply the 10 K endpoint
screen. For Table 4 calculate the percentage reduction from the two
published external-heating totals and allow 0.15 percentage points for
rounding at the printed precision. Their difference is a net change in
external heating. It does not establish the intercolumn duty when the
design changes. Check duty or area independently only if all required
values are present in the tables. Missing inputs remain partial. All
results are not validated under D976.
## D984 - Several feeds and mixed products (T1515)

Prospective basis and limits. Accept `feeds` in place of `feed`. One entry
uses the existing single-feed path. For several feeds, place each original
stream on an ordinary OPD mixer inlet. Use the reference mixer's adiabatic
enthalpy balance and pressure-enthalpy flash at the lowest inlet pressure.
Use external inlet component molar flows to plan the splits. A component may
be absent from an individual feed and must be present in the total. Each
feed must supply pressure, molar flow, composition and either temperature
or vapour fraction. Default column pressure is the lowest inlet pressure.
Column-specific feed placement and pressure-transfer equipment are outside
this baseline.

Accept `product_groups` in place of `targets`. Groups partition the ordered
components into at least two nonempty contiguous groups, lightest first.
Total molar purity is the sum of member mole fractions in the product.
Recovery is the sum of their product molar flows divided by their total
external inlet molar flows. Optional inclusive per-member composition ranges
refer to mole fractions of the entire product stream. Ranges are checks on
the solved streams. The synthesis does not adjust the blend to reach a
range. All singleton groups without ranges use the legacy representation.

Enumerate the existing simple binary trees over whole groups. Only the
neighbouring components across each boundary are keys. Use the existing
adjacent-transfer plan on group totals, capped at the boundary for mixed
groups by the key's own feed flow times the group's allocated recovery
loss fraction. Rigorous planned transfers retain the D977 factor 0.999.
Keep every eligible new-option candidate through screening because the
original cost exclusion band was calibrated on the legacy basis. Keep the
existing equal-purity procedure for pure products. For two groups with at
least one singleton, use the existing finite-stage target solver with the
singleton purity and the planned total distillate rate. Check both group
purities against the plan within 5e-6 absolute, both recovery and purity
minima as submitted, and all requested range endpoints. Other grouped
designs are screened and left outside rigorous scope. Use fixed column
pressures with the new options. D982 pressure selection and D983 heat
integration are outside this step.

Check mass and energy closure at the entire boundary and every unit using
the existing 1e-4 and 1e-3 relative limits. Check every component at the
entire boundary, the mixer and each column within max(1e-9 mol/s,
1e-4 times that component's inlet flow). Count only external feeds and
final products at the overall boundary.

Engineering demonstrations reuse the D982 n-pentane / n-hexane / n-heptane
PR basis, 101325 Pa, 100 mol/s total, and 0.98 purity and recovery minima.
For the two-feed run use two 50 mol/s saturated liquids with mole fractions
(1/2, 1/3, 1/6) and (1/6, 1/3, 1/2) to preserve the equimolar combined
material basis while exercising the mixer. Check both ternary trees. For
the grouped run use one equimolar saturated liquid and products n-pentane
and (n-hexane, n-heptane), each of the blend's members between 0.45 and
0.55 of its total stream. Check the one admissible cut. These inputs are
specified engineering cases. No matched independent reference is supplied.
Keep validation partial and all new results marked not validated.

## D991 - Binary pressure-swing design and comparison (T1518)

Recorded before calculation. Reuse the T1372 binary boiling and liquid
stability search at two caller-supplied pressures. Scope is two positive
feed fractions, one homogeneous azeotrope of the same minimum- or
maximum-boiling type at each pressure, and NRTL, UNIQUAC or Wilson with
documented pair data. Refuse estimated or missing pair data, Henry
components, a second liquid, absent or multiple roots, or an unresolved
boiling check. Confirm each T1372 root against its boiling K values and
classify its type by the signs on the two sides. A failed check is unresolved.
The Wilson ethanol-water fit is a screen within its recorded range, with
extrapolation identified when used beyond it.

Use 10 kPa to 1 MPa absolute inclusive and strictly below both pure critical
pressures. These bounds cover the designs investigated by Mtogo et al.
and limit the screen to roughly a 10 atm pressure span. Require at least
0.05 absolute mole-fraction movement (five percentage points), following
the preliminary practical guideline in Pressure selection for non-reactive
and reactive pressure-swing distillation (2018),
https://www.sciencedirect.com/science/article/pii/S025527011830429X.
Report the signed shift on the first component basis. The limit is a
screening margin and carries no economic or utility guarantee (D772, D982).

Define x as mole fraction of the first component. For a common minimum
purity p above 0.5, the planned products are x = 1-p and p. Allocate them
by the global binary lever rule. For each column order, use the
azeotropes a1 and a2 as estimates of the intercolumn and recycle
composition. The second column balance gives R = B2*(x2-a1)/(a1-a2),
with B2 the second external product rate and x2 its planned fraction.
The intercolumn rate is B2+R. Keep orders with positive rates, each
inlet and product on its column's required side, and the product
beyond the mixed inlet away from the azeotrope. Use the order with the
smaller estimated recycle, breaking a tie by feeding the lower pressure.
The azeotrope limit is a circulation estimate. Report solved circulation
and compositions separately.

Use two constant-pressure rigorous OPD columns with total condensers,
explicit transfer and recycle connections, and the recycle state seeded
at the second-pressure azeotrope. A minimum azeotrope circulates the
distillates and uses fixed transfer and recycle rates as the distillate
specs. A maximum azeotrope circulates the bottoms and fixes the two
external distillate rates. Its total circulation is set by the seed
because the two fixed withdrawals sum to the fresh feed. Stage counts,
feed trays and reflux ratios are caller inputs. Use the D982
intercolumn enthalpy convention. Pressure transfer equipment, utility
sizing, heat integration (D983), pressure drop, optimization and control
design are outside this request. Accept when each product meets the
requested molar purity and recovery, allowing 5e-6 absolute numerical
error, stays on its proper branch and its total rate matches its design
within max(1e-9 mol/s, 1e-4 of design rate). Check each component at both
columns and overall to max(1e-9 mol/s, 1e-4 of entering component flow).
Use the adapter relative mass and energy limits, 1e-4 and 1e-3, at each
unit and overall. Separate a converged specification miss from a
numerical failure.

Compare with Mtogo et al. (online 2022), doi:10.1021/acsomega.2c05959,
section 2.1 and Tables 1-4. For the acetone-methanol nonintegrated design,
compare the azeotropic compositions within 0.02 absolute each, shift
within 0.02 absolute and temperatures within 3 K. Compare pressure,
topology, end-stage conventions, trays and property method on the
same basis. For a matched replay require product purity within 0.002
absolute and product, recycle and transfer rates, reflux and summed
reboiler heat within 5% relative to their respective published values.
Table 3 and the integrated values in Table 4 belong to a different
design. Source omissions stay open. Bundled parameters and a selected
engineering feed temperature are allowed for a separately labelled
demonstration. Results stay not validated until the matched comparison
passes (D976).

Implementation clarification before the first column solve. The endpoint
balance gives the limiting circulation at the azeotropes. A positive
finite-stage approach consumes part of the shift, so use a caller
circulation factor greater than one (engineering default 1.2) on that
limiting recycle to set the OPD rates or seed. Report both figures.

Use direct substitution for the maximum-boiling loop so the specified
product withdrawals preserve the seeded total circulation on every pass.
The adapter stage numbering excludes the condenser and reboiler from
eligible inlet trays.
## D988 - Turning points and cost versus utility CO2 (T1520)

Prospective rules, recorded before calculation. Use a separate request on a
solved comparison of stand-alone trains at common product specifications.
Keep the original comparison and verdicts. Report annual utility cost by
default, or add the saved annual capital charge on a costed comparison with
its common USD sizing basis. Use the WVU ethylbenzene utility schedule
from `utilities.default_utilities` (USD, source year unstated). The dated
stream price tool ships no prices. Scenario overrides share the WVU basis.

Vary one delivered service tariff at a time in USD/J, from zero up to
1e-6 USD/J, at fixed solved duties and base service assignments. Solve the
difference of the affine bills for equality and substitute back into both
bills. For hours use the same affine method with fixed capital, from zero
to 8784 h/year. Use 8000 h/year unless specified or inherited. Report
coincident bills, constant differences or equality outside the range
explicitly. An equality outside the physical range is diagnostic only.

For one fresh feed, vary molar flow and keep composition, inlet state
specification, stages, feed stages and pressures. Scale the saved distillate
rates by the flow ratio. Solve rigorously at every trial with the existing
common purity, recovery and balance limits. Reassign utilities at the
trial temperatures using base catalogue prices. Bisect a sign-changing
endpoint bracket with at most 24 trial comparisons, counting endpoints,
a 0.01 mol/s bracket tolerance and a 1 USD/year gap tolerance. Same-sign
endpoints mean no bracketed crossing over the sampled range. Paired or
tangent crossings can be missed. A failed trial, exhausted budget or
discontinuity without a small gap leaves the search unresolved. Test
discrete property methods at the saved design and feed with explicit OPD
thermo records. Report point results without a method turning point.

Use D772 pointwise with D777's 10% per bill unless explicitly changed.
A gap within or equal to the root-sum-square band is indistinguishable.
Show the band intervals for affine sweeps and band values at feed and
method trials. A cost equality alone does not establish a distinguishable
reversal. A candidate is dominated only if another costs distinguishably
less and emits no more. Show unresolved coverage and omit candidates with
missing cost or emissions from the frontier.

Count utility CO2 in kg/year with the factors in
`engine/opd_engine/utilities.py`: IPCC 2006 Guidelines, vol. 2, table 2.2
natural gas on LHV (85% boiler, 90% fired heater), Ember Global Electricity
Review 2025 world 2024 electricity, and the existing refrigeration model
(40 C rejection, 60% of Carnot). Cooling-water pumps and fans are omitted
under the catalogue's zero-factor assumption. A missing required factor
leaves emissions unavailable. No regional grid, lifecycle or process
emissions are inferred.

Replay D982 fixed-pressure pentane/hexane/heptane at 100 mol/s with PR
and SRK and a feed bracket of 90 to 110 mol/s. Check LP steam and cooling
water separately over 0 to 100 USD/GJ on WVU tariffs and with an explicitly
hypothetical cooling-water tariff of 20 USD/GJ. Use a 1 USD/year residual
limit for the independent fixed-service utility bill substitution. These
are engineering scenarios. A matched published comparison of turning
prices, flow and emissions is missing. Keep the task partial and the
results marked not validated.
## D985 - Adiabatic feed flash before a direct ternary train (T1516)

Prospective engineering rule. Opt in with "feed_flash": {} for one feed,
three singleton products, and fixed column pressure at the feed pressure.
Use the existing adiabatic flash with zero specified duty, followed by the
direct A/BC, B/C train. The liquid enters the first column. The vapour
bypasses it and mixes adiabatically with its overhead at the same pressure.
This mixture is the light product. The indirect train has no first-column
overhead dedicated to A and gets no bypass. Partial condensation is outside
this option. There is no pressure transfer or discarded stream.

Offer only for a converged vapour-liquid split with no second-liquid warning,
vapour fraction in the inclusive interval [0.01, 0.99], and vapour mole
fraction of the first component at least 1.25 times its fresh-feed fraction.
These are engineering choices to require phases of material size and a
light-enriched bypass. The first component is the ordered light key, with
no component-name whitelist. After the equilibrium gate, the bypass must
leave a positive column distillate rate and a required distillate light
fraction strictly between zero and one. Subtract the bypass total and
light-component flows from the baseline product total and light flows.
Keep both baseline columns' stages, feed stages and pressures and the
second column's rates and purity specification. Reuse the normal
finite-stage solve and bounded reflux search. A numerical failure is
unresolved and a flow bound rules out only this routing at the matched cut.

Check each unit and the external boundary at 1e-4 relative total mass and
molar flow and 1e-3 relative energy (existing mass/energy checks plus molar
closure). Check each component at max(1e-9 mol/s, 1e-4 of its incoming molar
flow). Both solutions must pass the original minima on fresh feed and the
existing 5e-6 planned-purity tolerance. Also require pairwise purity and
recovery within 1e-5 absolute (D852 purity convention, extended to recovery
as an engineering choice). Withhold the economic comparison if these fail.

Use the existing utility catalogue and 10 K approach for 8000 h/year,
excluding fired heat, and the standard hydraulic sizes and module costing
at its base CEPCI. Size the flash with the existing vertical separator
rating. Use engineering inputs of 0.07 m/s Souders-Brown factor, 300 s
liquid retention, 3 height-to-diameter ratio and 0.5 liquid level fraction.
Require a priced vessel to report complete equipment cost. Report utility
and module capital separately. D772 applies to the annual utility bill
with the D777 scenario of 10% uncertainty on each bill in quadrature.
Report the absolute bill difference, its uncertainty and verdict. Do not
infer a total economic winner. The estimate excludes annualized capital,
delivery of the final product at a specified temperature or phase, piping,
pressure drop, controls, utilities outside the catalogue and operability.

Engineering replay: equimolar propane / n-pentane / n-hexane, 100 mol/s,
500000 Pa, PR, 0.95 minimum molar purity and recovery for each product.
Use a fresh-feed vapour fraction of 0.02 for the offer and 0 for refusal.
Solve the direct train with and without the flash and report the indirect
candidate's disposition. These inputs are engineering choices. A matched
published feed, column settings, product slate and duties in both modes
are needed for independent validation.

Follow-up replay fixed before running the additional case: the propane
feed passed the phase gate but the reference baseline failed with negative
stage flow at its first column. Retain that result. Also replay the D984
equimolar n-pentane / n-hexane / n-heptane feed at 101325 Pa, 100 mol/s,
PR and 0.98 minimum purity and recovery, with fresh-feed vapour fraction
0.02. This exercises the same routing and checks on the available light
vapour of a lower-pressure ternary. Keep all gate, product and balance
limits. Compare the shortcut-seeded finite-stage designs without widening
the reflux brackets or changing the baseline stage counts.

The 0.98 pentane case closes its baseline, but the bypass alone carries
more impurity than the whole planned pentane product. Retain that refusal
as a material-bound check. Also run the same 0.02 feed for a distinct
engineering product slate with 0.90 purity and recovery minima. Use the
same gates and closure limits. Compare both trains only within that
slate, with no comparison of their costs to the 0.98 slate.

Routing revision before the next solve. The 0.90 bypass gave on-target
pentane and heptane purities, but hexane mole fraction was 0.905738780
against the common plan of 0.900100000. The bypass also transfers heavy
components directly to the light product. Replace the proposed bypass
with separate first-column feeds: liquid at the original feed tray and
vapour one tray above it. Keep the original column and product IDs, stage
counts, fixed pressures, purity targets and baseline rate design. Apply
the usual ternary rate correction for the middle product when needed.
Keep the phase gate and all balance, product matching and economic limits.
Limit the option to the direct train. Replay the original propane offer
and refusal and the 0.98 pentane slate as specified above. The rejected
bypass trials are historical engineering results and are not part of the
shipped option. The material bound specific to the bypass is retired.

Numerical retry after the split-feed 0.98 replay failed in the first
column with the shortcut-derived reflux bracket. Keep that bracket as
the first attempt. If T-1 returns a numerical failure without products,
retry first with the intersection of the original bracket and +/- 5%
of the baseline solved reflux ratio, then with +/- 10%. Use the first
attempt that returns solved streams. This bounded retry avoids a failed
bracket endpoint; it changes neither the target nor the acceptance
tolerance.

The vapour feed must be on an internal tray. Refuse the split-feed
configuration if the original liquid feed is on stage 1 or 2, since stage 1 is the total condenser.

## D990 - Refrigerated column versus solvent absorption and regeneration (T1517)

Prospective engineering rule, set before calculations. Expose a separate opt-in
engine request for one binary molecular gas feed and two products. The user
identifies the light component and supplies the fresh TP feed and property
package, solvent identity (a distinct pure component with a CAS number),
stripper bottoms circulation and fresh make-up rates, lean and rich inlet
temperatures, absorber and stripper equilibrium stages and pressures, and
stripper feed stage and reflux ratio. The ordinary column uses a total
condenser and needs fixed pressure, stages, feed stage, distillate molar rate,
light mole fraction and a bounded reflux search. Neither pressure is optimized.
Require at least 0.99 vapour fraction in the fresh feed at its submitted pressure
and keep both column pressures at or below the feed pressure.

Check the ordinary column first. Offer only when its positive cooling load
fits refrigerated water or refrigeration and cooling water fails, from the
default D982 catalogue at 10 K minimum approach. Report the actual utility
level and temperature. A missing load or unmatched service is unresolved.
Ordinary cooling water is a refusal. Do not infer that no higher-pressure
ordinary design exists.

Use the existing adiabatic absorber with gas at its bottom and lean liquid at
its top. Pump rich liquid to a higher-pressure stripper and heat or cool it to
the specified inlet temperature. Use a refluxed partial condenser and kettle
reboiler. Cool the recovered liquid, reduce its pressure with a valve, and
mix it with fresh solvent. The tear guess uses pure solvent at the submitted
stripper bottoms rate. No purge, reactive absorption, second liquid,
different fresh feeds, arbitrary product routing or solvent selection.
Refuse solutions with a phase or duty sign incompatible with that topology,
including nonliquid solvent feeds to the absorber or pump. Report unresolved
solves without a cost verdict and retain engine diagnostics.

Use the absorber overhead for the light product and the stripper overhead for
the heavy product. Compare each on full-stream mole fraction and key recovery
relative to identical fresh feed, counting solvent as impurity. Require both
routes to meet the submitted product minima, and match each product's purity,
recovery and relative total molar rate within 0.005. Product delivery phase,
temperature and pressure are outside the comparison. Report product solvent
losses separately and returned solvent rate and recovery from stripper feed.
Require overall and unit mass and energy closure using engine limits of 1e-4
and 1e-3 relative, and overall component closure within max(1e-7 mol/s,
1e-4 times each external inlet component rate), including make-up versus both
losses. Verify the circulation setpoint within the same relative molar limit
and withhold cost for open balances.

Price every duty and pump power using the same utility catalogue and 8000 h/year
by default (user may override time). Exclude fired heat. Add the annual
make-up bill using the user-specified USD/mol, with explicit zero allowed.
Missing price or utility coverage means no verdict. Apply D772 in quadrature
to the complete operating bills with the D777 10% scenario default, or the
user's uncertainty. This is operating cost only, with capital, product
delivery and operability outside its scope. The results stay not validated
until a matched published comparison of products, solvent flows and utilities
passes. Existing standalone acetone/water and oil absorber evidence does not
supply such a pair. The engineering replay uses PR light hydrocarbons and a
heavy hydrocarbon solvent, along with a fixed-pressure water-cooled refusal.
The pressure constraint on the fresh gas applies to the ordinary column and
the absorber. The rich liquid pump raises the absorber bottoms pressure to
the stripper's independently supplied higher pressure.
## D986 - Reaction recycle structure (T1535)

- Use Douglas (1985), DOI 10.1002/aic.690310302, for the hierarchy.
  Wiley exposed the abstract but denied the PDF. Read Douglas (1988),
  *Conceptual Design of Chemical Processes*, §§5.1–5.2, 6.1–6.2 and 7.1,
  Fig. 12.2-5 and Table 12.2-1 in a copy found online. Apply levels 2–4 to continuous vapor/liquid screening.
- Input/output (§5.1, Example 5.1-2): take two fresh feeds with explicit
  SI states, one light reactant plus optional inert light impurities and
  one pure condensable reactant. Supply components in normal boiling
  order with light flags (Douglas uses propylene as the breakpoint),
  roles and value flags, thermo, and one or two ordered, balanced,
  fixed-conversion reactions. Retain the light impurity and bleed the
  gas when a light waste/impurity accompanies the valuable light
  reactant. Reject a valuable light by-product requiring its own recovery.
  Take out heavy by-product. Recycling a reversible by-product is a
  Douglas alternative, but requires a reversible model or net equilibrium
  specification to prevent accumulation; flag it as outside this screen.
- Recycle (§6.1, Example 6.1-2): group adjacent same-destination components
  by phase. Support one gas recycle and up to one liquid recycle to a
  single reactor. Recycle the valuable condensable reactant if conversion
  is incomplete. Require fresh light reactant to exceed the stoichiometric
  demand of full conversion of fresh condensable reactant, conservatively
  ignoring generation in the secondary reaction. Purge fraction, reactor
  and separator conditions and pressure restoration efficiencies are
  inputs (§§5.2, 6.2). No optimised ratio or purge set point is inferred.
- Separation (§7.1 and Fig. 12.2-5): for the specified cooled V/L case,
  put a flash behind the reactor, bleed the vapor and recover residual
  light ends from its liquid, then use contiguous boiling-order splits
  to route products and return unconverted liquid reactant. Use OPD
  component splitters for the assumed sharp liquid cuts. Offer a separate
  perfect-split phase-separation option for the Douglas hand-balance
  approximation. At most two candidates, direct then indirect with three
  condensable destinations, one with two destinations. No vapor recovery
  beyond the bleed, equipment sizing, azeotropes, solvent selection,
  co-product purification or additional reactor/loop architectures.
- Verify the physical direct candidate with T1534 same_structure against
  an independent OPD transcription of Fig. 12.2-5 at this scope, with
  pressure/thermal conditioning made explicit and stabilizer and towers
  represented as separation blocks. Solve it using the repo CHEMCAD feed,
  conversion, purge and pressure/temperature inputs. Require a converged
  recycle, nonzero gas and liquid phase splits and both return flows,
  the stated conversions, boundary mass and C/H residuals at most 1e-5
  relative to fresh input, and each boundary component residual after
  accounting for reaction at most 1e-5 of total fresh molar flow.
- Separately compare the sharp candidate with Example 5.2-1 and Table
  12.2-1. Normalize the source rates to one unit of fresh toluene (the
  engine uses 1 mol/s). Use the table fresh H2 and CH4 rates, 0.75
  conversion, S = 0.9694 (secondary benzene conversion 1 - S under sharp
  separation), and the methane purge / (purge + recycle) ratio as the
  specified splitter fraction. Require benzene, diphenyl, purge H2 and
  purge CH4 to agree within 0.15 in printed table flow units before
  normalization, allowing the accumulated rounding of rates printed to
  one decimal. Also report the overall molar flow with reaction and
  the same balance limits. Apply no table tolerance to the separate SRK
  flash candidate, whose purge carries aromatics and whose basis differs.
  This comparison covers the sharp material balance and HDA topology.
  Leave physical separations and numerical operating performance not
  validated pending a matched independent benchmark.
<a id="D987"></a>
## D987 - Versioned design brief and coverage gate (T1538)

The version `"1"` request requires an exact library product ID, capacity
(positive finite mol/s of that component at the outlet), purity (minimum
whole-outlet mole fraction in (0, 1]), a nonempty list of distinct available
fresh-feed grade IDs from D975, an objective, and an explicit investment
limit (positive finite amount or null for uncapped). Operating hours must
be finite and in (0, 8784] h/year. The only operating default is 8000 h/year
from the price-record engine. No unit, material, cost or objective is inferred.
An optional positive finite annual product amount in mol/year must match
capacity × operating hours × 3600 within the D975 relative tolerance of 1e-6.

Objectives are `meet_specifications`, `minimize_capital_cost` (total
module capital) and `minimize_operating_cost` (annual purchased feed and
utility charges, D975 boundary). For a monetary objective or ceiling the
caller supplies `cost_basis` with explicit USD and a whole year in
[1900, 2200]. Capital and a ceiling require a positive sourced cost index on
the module estimator scale. Operating cost requires sourced finite
nonnegative prices in USD/kg of whole fresh feed and USD/J of purchased
utility on that same year. A feed price is required for each feed of an
eligible route. At least one utility tariff is required at intake, and the
actual assigned purchased utility IDs must be checked after a template
solve. An explicit sourced zero price is allowed. The ceiling is in the
same USD and year, on total module capital. Supplying prices also requires
an explicit basis. No currency conversion, index,
or tariff fallback applies.

Missing fields, invalid types/ranges, annual production disagreement,
duplicate or unused feed grades, and incomplete route feed sets are named.
Missing cost basis, index and prices are named by field. An available feed
pool can support several alternatives, but each eligible route needs its
entire feed set. Retain the product's other catalog rows with their reasons.

Coverage levels are `template_with_cost` (documented support across the
D975 equipment boundary), `template_without_cost` (incomplete or
unaudited capital coverage), `chemistry_only` (an explicitly cataloged
reaction example without a complete route), and `not_covered`. Report the
template's source, saved-only or bounded fresh-feed inputs, outlet capacity
and purity coverage, cost gaps and reference status. A feed envelope is
never a product envelope. Absent exact outlet evidence, defer capacity and
purity checks to a solve of the existing template at an allowed point.
Brief results are not validated. Linked comparisons describe their own
scope only.

The brief returns data and route IDs for screening. It never solves, sizes,
prices, generates a flowsheet or delegates to synthesis. A complete brief
on a usable template can proceed to checking its specifications when the
objective and ceiling permit it. Unknown products, chemistry-only processes,
unavailable templates, incompatible feeds and blocked economic requirements
refuse handoff. A downstream design may proceed only after it passes the
template limits and outlet targets, plus any required price and capital checks.

## D989 - Solved heat recovery for a candidate (T1536)

- Start from a converged reference OPD candidate after the material recycles.
  Connected fixed-temperature heater blocks, including cooling with a negative
  duty, supply the process loads above 1 W. Use their solved temperature spans and
  enthalpy duties for the T253 secant heat-capacity screen. A phase change over
  a temperature span is included in the duty. The exchanger solve uses P-H
  flashes and phase boundaries. Report nonzero isothermal loads as outside
  this screen because a temperature trim cannot restore vapor quality there.
  Reactor, column and other heat duties stay external. Preserve the original
  heater pressure change at the trim and assume zero exchanger pressure drop.
- Use 10 K by default for countercurrent process exchange, the existing T253
  screening default. This is a design assumption subject to sensitivity.
  Verify at both ends, along a duty grid and at bubble and dew boundaries with
  the reference exchanger's zoned profile. Require at least the requested
  approach to within 0.01 K. The grid is a numerical check.
- Write matches as fixed-duty, two-sided OPD heat exchangers in stream order.
  Parallel matches over a common temperature interval use flow fractions
  from the constant-CP path and recombine at that interval's outlet. Keep
  utility legs and the original terminal temperature trim. Refuse overlapping
  partial spans that cannot be represented as consecutive series or parallel
  banks and report all omitted matches. Try the whole network first, then
  subsets in descending recovered duty within the six-match exhaustive
  search limit. For a single infeasible match, also screen successively halved
  duties through one eighth of the proposal. Refine the first passing duty
  against the nearest failed duty with up to eight bisections. Report the
  unconverted duty. This is a bounded search on the proposed topology.
- Seed new recycles from the converged candidate. Recalculate the entire
  flowsheet and compare original heater outlets and all product streams.
  Require temperature within 0.05 K, pressure within 1 Pa, phase fraction
  within 1e-5 and component rates within 1e-5 mol/s plus 1e-6 relative.
  Require relative mass and energy residuals no greater than 1e-4 and 1e-3
  per unit and overall, and each overall reaction-adjusted component residual
  no greater than 1e-5 mol/s. Refuse failed solves, reversed utility trims
  above 1 W, missing required states, open balances and changed products.
- Use a common utility catalogue and operating time, CEPCI, material basis
  and assumed U for both sides of the comparison. Area is zoned UA/U.
  Report utility bills, installed bare-module capital and utility plus
  annualized bare-module capital. Show partial totals and equipment gaps
  where capital is missing. The caller supplies operating time, capital
  charge and relative annual cost uncertainty. Use D772's root-sum-square
  uncertainty of the difference. An incomplete plant basis gives no cost
  verdict. Independent matched network data are required for validation.

## D992 - Bounded benzene design study (T1539)

HDA only. Validate the brief with D987, generate both D986 recycle orders
using the saved CHEMCAD fresh grades, SRK, conversions, pressures and
temperatures, then solve each order. Keep the ideal stabilizer and state
its missing duty and capital. Replace each sharp aromatic cut at 2 bar,
with the saved CHEMCAD 0.1 bar drop for Fenske–Underwood–Gilliland and
99.5% key recoveries as design assumptions. Use the FUG reflux,
distillate rate and rounded stage design to seed constant-pressure MESH
at 2 bar. Use hydraulic tray sizing when a MESH column converges. If a
replacement fails, retain the last solved project and identify the
remaining sharp or shortcut cut, missing shell and tray costs and any
missing thermal costs. Retain each failed trial with its OPD input and reason.

Scale both fresh streams together, preserving compositions and their
ratio. The capacity target is benzene component mol/s within 0.5% of
the brief. Minimum purity applies to the whole outlet and must be met
as entered. Correct the feed scale once using the solved outlet rate,
then recheck after a cut or network change. Limit the scaled feeds
to the Turton template's recorded upper limits for each grade. Use a
1e-5 relative material and energy closure limit for eligible trials.

Try D989 heat recovery on fixed-temperature conditioning legs. Use a
10 K requested approach, the existing 0.01 K numerical allowance and
D989 endpoint checks. Retain utilities on a failed network. Try the
full pinch match and, for a single match, 95% and 50% of its duty in
that order. The Study optimiser varies gas purge from 0.13 to 0.17 for
each eligible order, with the flow correction and outlet checks above.
The demonstrated brief asks to meet specifications. Its secondary
objective is partial annual utility cost plus a 0.20/year charge on
priced bare-module capital, at 8,000 h/year in the replay, with the
default USD utility catalogue, CEPCI 397 and U = 500 W/(m² K).
Use brief operating hours if supplied. Refuse custom prices, investment
ceilings and operating/capital objectives in this version rather than
substituting the screening basis for them.

Default budget is 24 reference adapter calls and 100 seconds across
all orders and stages, including failed calls. Check the time and stop
callback before each solve and between stages. An in-flight solve may
finish, with its result retained. Report counts and elapsed wall time
per step and candidate, preserving the feasible incumbent on stop.
Projects are ordinary OPD documents. Every attempted or skipped order
has a reason. Apply D772 to each order with combined uncertainty
sqrt(u² + u_best²), using 10% of annual cost as the screening input.
Unsolved or incomplete cost means undecided even when a lowest partial
estimate can be shown. Equal uncertainty groups have no cost ranking.

Compare with Douglas Fig. 12.2-5 and Table 12.2-1 on the fresh-toluene
basis, preserving the printed table basis and the T1535 limit of 0.15
printed flow units per outlet component and total. Explain physical
versus sharp splits, conversion/selectivity, and fresh gas and purge
differences. Compare with the supplied CHEMCAD SRK table at the same
fresh-feed basis using flow ratios, holding the recorded 0.5% flow and
5e-4 absolute product purity limits. Turton chapter 1 provides topology
context because its adiabatic single reaction and fresh-feed basis differ.
Keep the study not validated pending a matched published physical design
with independent column, heat recovery, equipment and cost data.

Replay implementation notes. Warm-start heat recovery from the latest
solved states. Cap each warm-started MESH recycle trial at four recycle
iterations. Reserve up to three solves per order for heat recovery and
split the remaining search allowance between feasible orders. Run the
purge search before heat integration and recheck the retained flowsheet
when the heat network is installed.

T1539 correction. Before coupling the columns, solve each MESH column
with its own converged shortcut inlet at 2 bar. Try reflux ratios
1.25, 1.10, 1.00, 1.50 and 2.50, in that order, at the rounded FUG
stage count, limited to 40, less five stages, with the feed stage scaled
proportionally and clamped to the internal stages. If none qualifies,
try the full bounded stage count. The practical reflux floor is 1.0. Use the first
converged seed meeting the brief purity at the benzene-producing cut.
Require at least 0.98 light-key mole fraction in other distillates
when they are the toluene return. For intermediate overheads carrying
both benzene and toluene require 0.98 combined mole fraction.
Standalone solves have a ten-attempt cap per cut and count against the
common solve and wall-time budget, with their own counters and stop
checks. Warm-start the coupled loop from the seed outlets and allow
up to twelve recycle iterations for rigorous projects. Check the
coupled product against the original brief, then size and price,
search purge, and integrate heat on the retained design. Keep the
last feasible shortcut project and exact rejection reason when
a rigorous trial fails. Reserve time for subsequent stages by
checking the common deadline before every solve and between recycle
passes. Use the existing Wegstein recycle method for a rigorous project
with a 1e-7 recycle tolerance and the
original D992 closure criteria still apply. Run heat recovery before
the local purge trial on rigorous projects so the verified network
survives a budget stop during that trial.
Complete each order's purge and heat checks before starting the next
order's column ladder. On rigorous projects budget one local purge
trial first, 0.0005 below the incumbent within the original limits.
The indirect order uses the same ladder and refinement rules.
Use the benzene seed's product flow for the initial capacity scale
correction when it predicts a miss. The coupled simulation still
checks the brief on its own product stream. Prefer a representative
with more hydraulically sized columns, then a lower partial cost.
Keep the converged shortcut tear guesses for initial conditioning.
For one match on a rigorous project, try 95% first to reserve time
for the purge check. The same D989 approach and endpoint checks apply.

## D994 - Residue-curve screening of solvent and decanter designs (T1519)

Recorded before calculation. Use a caller-supplied common pressure from
10 kPa to 1 MPa absolute, below all pure critical pressures. Require a binary
fresh TP or saturated liquid feed with positive SI molar rate and fractions.
The caller names the overhead key (extractive) or light-phase key (decanter)
and sets common minimum molar purity and recovery for both external products.
Extractive inputs also name a third component as the heavy solvent, its
circulation seed, pure make-up rate and temperature, stages, feed and solvent
trays, reflux and first distillate rate. Decanter inputs include temperature,
stripping column stages and boilup ratios. Use the submitted column settings
once. There is no automatic reflux ladder or search.

For extractive separation require a homogeneous binary minimum azeotrope
between the specified pure-key product limits. Reuse the ternary residue
map at the mixed feed and on the other-key/solvent recovery edge. Require
consistent topology, no boiling liquid split or additional azeotrope, and
the solvent as stable node for both probes. Require the overhead key to be
enriched in the local vapor at the blend and at the solvent-loaded binary
azeotropic ratio. These are screening conditions for a heavy solvent with
separate feed trays. The batch curve does not predict finite-reflux
extractive performance or a product beyond a binary azeotrope.

For a binary decanter the isobaric residue equation is dx/dtau = x-y.
Locate the heterogeneous minimum at the common boiling tie line. Require
drift away from the azeotrope towards each pure bottoms along its branch,
and a two-liquid split of the cooled azeotrope and seeded mixed inlet
with the liquids in distinct residue regions. Verify light-phase key
assignment using phase density. Refuse unsupported topologies, missing
or estimated pair data, Henry solutes, or unresolved equilibrium.

For extractive, mix pure make-up and recovery bottoms, feed the mix above
the fresh feed tray and send extractive bottoms to the recovery column.
Withdraw the other product overhead at F + M - D. The solvent recycle
total is fixed by the tear seed and fixed external withdrawals. Report
solvent in each product, total loss in mol/s and fraction of solvent sent
to the extractive column, and make-up minus loss. For decanter, combine
and cool both column tops, mix with fresh feed and decant, route the
liquids to separate reboiled columns and take the key products as bottoms.
Seed the combined overhead recycle with the azeotrope and a fresh-feed
rate times the larger of one and the smaller boilup ratio.

Product purity includes solvent and recovery uses fresh component feed.
Allow 5e-6 absolute error in fractions. Check each component at every unit
and overall to max(1e-9 mol/s, 1e-4 of entering component flow) and relative
mass and energy to 1e-4 and 1e-3. Verify actual decanter phase assignment.
Return a reason and screen evidence before generating a candidate.
Distinguish screen refusals, numerical failure and specification misses.
D982 utility selection and D772 economic verdicts are outside scope.

Compare with the saved ethanol/ethylene glycol unit and butanol/water
decanter flowsheet on their own bases. Patil direct and indirect are PR
benzene/toluene/p-xylene and are scope controls. Use repository-transcribed
Benyahia, Benyounes and Shen (2014), tables 1 and 2, for an isolated glycerol
column comparison. Use the existing case limits of 0.005 absolute purity
about 0.9954 and 4% relative duty about 62571.1 kJ/kmol fresh feed, at 25
stages, 0.44 mol glycerol/mol binary feed and reflux 1.6. The source
distillate rate and solvent inlet temperature are missing. The repository
illustrative assumptions do not establish a matched benchmark. Full-loop
recovery settings, make-up, solvent loss and matched product rates are
also open. Keep results not validated while those inputs are missing.

Implementation details for D994. The solvent-temperature setting is applied
to the recovered solvent before mixing with pure make-up. The prospective
balance limits are unchanged. In the engineering demonstration a 0.0001
mol/s make-up trial missed the absolute solvent-balance criterion by
2.8e-9 mol/s. Use 0.001 mol/s for the illustrative dose, with no change to
column settings. The binary screen samples 25 intervals on each homogeneous
branch and applies constant vapor composition between the boiling tie-line
ends. Compare the two bubble temperatures to 1e-4 K and the vapor
fractions to 5e-6 before using the common boiling vapor. The first
extractive probes use a nominal pure-solvent blend based on the seeded
circulation and make-up. Actual recycle composition is reported by the
flowsheet solve.

## D995 - Distillation sequence browser (T1521)

List all candidates from the engine report in report order, including
rejections and budget stops. The standard binary trees yield 2, 5, 14
and 42 candidates for three through six components. Preserve the engine's
ordering and verdicts. Filter by verdict, first split, text in candidate
reasons, and evidence (all, rigorously solved, or validated only). Combine
filters, show the number of matches and the total, and keep selections
when a filter hides them. A rigorous solve alone cannot establish
validation. The current contract has no positive, per-candidate published
comparison result, so mark each candidate and show zero validated matches.

Compare up to three selected candidates in report order, side by side when
space permits and stacked on a phone. Keep the familiar detailed cards for
up to five candidates. Larger sets use a compact list with the sequence,
verdict, validation, actions and expandable evidence. Mount drawings and
numerical detail only when expanded or compared. Keep documents supplied
with the engine response and use the existing open and save paths, including
for rejected candidates. Open and save prefer the rigorous document when
present, with the shortcut still available to open from details. Use the
existing language chunks and design tokens. No engine budget or calculation
changes. Exercise the display with a synthetic six-component fixture and
the real browser at phone width. Published validation is outside the scope
of the fixture and remains open.
<a id="D993"></a>
## D993 - Bounded transfer study for general design (T1540)

Use the recorded T1539 timings and the saved acetone absorber-stripper route
to assess reuse. The measured cost is 19 adapter calls in 407 seconds, with
164 seconds in rigorous column loops and 202 seconds in failed purge trials.
Retain the D992 verdict of partial and not validated. Recommend one bounded
template-based pilot conditional on matched references, with reliable rigorous
solves and complete relevant cost coverage before extending the scope. Stop at
template screening if the evidence or agreed runtime gate cannot be met. See
[the study](docs/GENERAL_DESIGN.md).

## D997 - Ribbon inventory and delivery order

The first pass inventories R01–R25 and the Section 4 commands at main
`e0bf85405d439792c07e1f94f0a9f36305dc8d75`. The
[map](docs/RIBBON_MAP.md) records existing behavior, gaps and test evidence.
Use TASKS.md as the sole queue. Keep completed tasks and reuse T170/T172
for the shell, T169/T165 and T1552/T1553 for input destinations, T146 for
balances, T14/T1025 for CSV and workbook-reading evidence, T132/T285 for
reports, T316/T317 for revisions/comparison, and T1017/T1022–T1024/T1029
for release checks. The current instructions assign this pass to ChatGPT
with an English handoff. They supersede the spec's Claude assignment and
Turkish handoff. This run uses the supplied GitHub snapshot and leaves all
Git and GitHub operations to the maintainer. Later implementation follows
AGENTS.md and WORK_SPLIT.md file ownership, with isolated, tested changes
when a shared or engine-owned path must change. T1541–T1551 and plant 3D
are outside this delivery.

After T1552 and T1553 land, start T1560. Next are the shell and full-run
provenance (T1561/T1562), then selected solve, scoped results and shared
tables (T1563–T1565). Deliver Excel and selection-to-XY (T1566/T1567)
before extending to group/directional solve and run controls
(T1568/T1569). Follow with chart exports, reports, workspace commands and
run history (T1570–T1573), then the release matrix (T1574). Verify the
relevant V cases as each feature lands. Bind every consumer to its run
and physical revision, use engine values in SI internally, and keep
display unit conversions at the boundary. Keep full, scoped and
historical output visibly distinct. Set limits and comparison rules
before any calculation. G1 is open under D976. Numerical equivalence
checks do not establish published validation. Keep results not validated
until the task's own published comparison passes, and keep source gaps
partial with the missing inputs or reference named.

The scope is browser-only, using current engine operations and the
minimum adapter and worker changes needed for scoped execution and
reliable output. New thermodynamic models, equipment, correlations,
competitor artwork, new services and accounts are outside scope. Retain
backward-compatible OPD files, the educational/preliminary-design notice,
the token-based T170 shell, and English/Turkish locale parity in UI work.

Open choices for the maintainer, with recommendations and working defaults.

- **Tab order and chrome.** Recommend the spec's task-oriented tab order
  within the current soft-black T170 chrome. Default to that chrome and
  prototype grouping and overflow with existing tokens. A grey tab
  strip or theme change stays out of the queue.
- **Step, resume and restart semantics.** Recommend real stop and restart
  first, with honest progress and explicit guess reset only where the
  adapter supports it. Default to gated Step/Resume until the solver can
  checkpoint and invalidate correctly. An inseparable scope defaults to
  refusal with a named, opt-in expansion.
- **Workbook charts and dependency.** Recommend a typed OOXML workbook
  with chart data and clearly identified embedded images first. Default
  to that scope and browser-only lazy loading. Native editable Excel
  charts are a follow-up choice. A new kind of licence requires the
  maintainer's approval under the existing shipping rules.
- **Retention.** Recommend browser-local, bounded automatic history and
  explicit pins with deletion, with no automatic snapshot embedding in
  OPD files. Default to that storage policy and document identity.
  Cross-device portability needs a separate choice.
- **Independent use.** Recommend a fresh user try the V13 workflow once
  scoped solve and both exports are available. Default to V13 pending
  until an independent session can be observed.
<a id="D996"></a>
## D996 - Feed input window (T1552)

Keep disconnected feed inputs in unit options and move them to the outlet
stream when connected. Move them back on disconnection. The existing OPD
schema and engine still receive SI stream state. The name edits the feed label.
Components are shared across the process. Removing a row removes its amount
from this feed and keeps the component available to the process.

Accept one of temperature and vapour fraction. Temperature and absolute
pressure must be positive in SI. Flow must be non-negative. Each fraction
must be between 0 and 1. The sum must be within 0.000001 of 1, matching the
engine. Normalisation is explicit. Mass units use the selected components'
molar masses. Flash uses the existing engine and a temporary feed-to-product
document with the current property method. Its result is local to the window.

For the functional check, enter 25 °C, 1 atm, 1000 kmol/h, ethanol 0.1 and
water 0.9 before connecting. The input state must survive connection and
reopening. The solve must converge and return the specified temperature,
pressure, flow and composition within the precision of the displayed digits.
The case checks the workflow and unit conversions. No matched published
thermodynamic output was supplied, so preview properties remain not validated.

<a id="D998"></a>
## D998 - Equipment input windows (T1553)

Open the specifications first. Use the feed window's table and the saved
OPD fields. For mutually exclusive specifications, entering a value replaces
the previous value in one undoable edit. Clearing a value leaves the group
empty. Use the engine's existing defaults and checks, and preserve locked
assignment inputs. Display current results after the connections. Keep curves,
geometry and other data needed by a selected solver mode accessible from
its window.

The functional replay uses Peng–Robinson, a 25 °C, 1 atm feed of
1000 kmol/h with mole fractions 0.1 ethanol and 0.9 water, a 1.1 atm pump
with efficiency 1, a 70 °C heater and a shortcut column at 1 atm. Specify
ethanol and water as the light and heavy keys, recoveries of 0.95 and
0.999, respectively, and a reflux factor of 1.5. The shortcut method does
not see the azeotrope, so this distillate (about 99 mol% ethanol) is not a
real separation at 1 atm; the case only tests the windows.
Accept a converged flowsheet with the four equipment windows used,
the entered pressures and heater temperature within 1 Pa and 0.01 K,
and outlet molar flows closing to within 0.01 mol/s of the feed. This
exercises form routing and conversion. It is not a published comparison
of the calculated equipment or separation results.

<a id="D1050"></a>
## D1050 - Automatic property method (T1555)

New user-created processes follow the existing T101 recommendation whenever
the component list or highest entered absolute pressure changes. Use the
stream states, detached feed states and absolute-pressure equipment specs
in pascals. Apply the package and suggested Henry components in the same
history edit. With no recommendation, retain the current package. Show
the existing recommendation and binary-parameter warnings.

A manual package choice clears automatic mode. The Thermodynamics page
can turn it back on. Store optional `drawing.auto_thermo: true` in the
browser-only drawing record. Older site versions read the selected package
from the same place and the engine ignores the drawing record.
Documents without the marker retain their saved method.
Opening a file retains the saved package, and assignments keep their
method locked. Resolve the method synchronously before the run receives
the edited document.

The functional checks expect NRTL for ethanol and water, Peng-Robinson
for benzene and toluene, and the existing Henry recommendation for water
and hydrogen at 101,325 Pa. At 1,500,000 Pa the water and hydrogen case
must switch to Peng-Robinson and retain its pressure-related warning.
For the ethanol and water browser run, check convergence and compare the
stream with the entered 298.15 K, 101,325 Pa, 1,000 kmol/h and mole
fractions 0.1 and 0.9 to the displayed precision. These checks verify
selection, editing and file compatibility. Calculated properties are
not validated against a published reference by this task.

## D1051 - Shared workspace command execution

Use stable IDs and translated names in the workspace command registry.
Each entry declares its shortcut keys, target kind, availability reason
and executor. The controls retain their existing layout and hand the
executor target IDs. The canvas keeps the current document and handlers
available so an open menu can check its original targets again. Execute
only after the availability check and announce refusals in a polite
live region. Keep native editing keys in text fields and dialogs.
Derive existing shortcut hints from the same bindings.

Reuse the current clipboard, history, object windows, view controls and
export paths. T1561 owns new routes and context capabilities. T1562 owns
Run preflight and the shared Run route. T1572 owns file lifecycle and
workspace discovery expansion.

## D1052 - Ribbon tabs and contextual routes

Keep the T170 title and tab strips, the fixed Run and Next Input positions,
and the T172 phone bar. The existing ribbon-height token is 60 px.
Display tabs in the specified order whenever they
have an existing destination. The Home shortcut group contains Run selected,
Create chart and Excel as disabled entries until T1563, T1567 and T1566.
The existing Run button starts the whole flowsheet. The Report shortcut
opens the existing design report for current converged results.

Desktop and phone use the same command bindings and eligibility reasons.
Keep the user's normal tab when a selection appears. Resolve context
against the live document, open the current input or result editor as the
object permits, and restore the normal tab and focus when the context
disappears. Next Input opens the existing settings window in P&ID, where
the side inspector displays drawing controls. Use roving keyboard focus
in the tab list and one menu button per folded group.

Measure the gzip budget after the production build with the existing
420 kB startup and 180 kB locale limits. Aim for 410 kB startup or less.
Load inactive dialogs, panels, menus and the full example list on demand.
Keep the five startup examples used by the design goals and tour. Record
browser coverage at 1440, 1024 and 390 CSS px separately from the unit tests.

## D1053 - Full run identity, freshness and input checks

One document session can publish one full-run reply at a time. The record
holds the document and physical revision, request ID, full scope, start and
finish times, property method, SI basis and outcome. Replacing the document,
editing physical inputs during a run or discarding the run revokes the
request. Discard withdraws publication immediately. A new request can queue
on the shared worker. Interrupting a calculation in Python belongs to T1569.

Component, global method and study edits mark the whole model. Local edits
follow material and energy dependencies and recycle loops. Follow known
stream and unit references in options and couple both sides of an adjustment.
If a study dependency cannot be resolved, mark the full result stale.
Document names, display labels, layout, layers, notes and display settings
carry no physical revision. P&ID annotations do not participate in a solve.
Use the dated last success for history and gate full balances and outputs on
a current full result.

Check Inputs and Run share the existing adapter validation. Errors block
the solve. The functional check uses a feed, pump, heater and product. Its
acceptance rule is that a heater duty edit marks the heater, product and
heater outlet stale while the pump and its outlet remain fresh. A full
replay must converge at both entered duties, report each duty within 1 W
and reproduce the identical pump results. This is a software check without
a published comparison.

## D1054 - Single heater boundary (T1563)

Use the last successful full solve in this document for the inlet, including
its molar enthalpy and vapor fraction. Refuse stale upstream inputs, loops,
studies, a local heater method, solids and zero flow. Use the existing
reference adapter calculation once. Compare the reported execution list,
outlet and trace with the preview before publishing. Display one scoped
overlay over the full run, retaining the original freshness of other
objects. A later selected run always starts from that full run. A scoped
result never enables a plant balance or full export.

## D1055 - Eligible results and balance basis (T1564)

Use the live attempt and the exact successful response together. The drawer
and Results may display dated history. The inspector and drawing may also
use individual fresh values after a partial edit or a selected run. Only a
current full response may provide a plant balance or report. Check the
source, unit set and language again before releasing an asynchronous file.

The reference adapter's existing warning tolerances travel alongside the
JSON response and stay outside OPD. Show signed relative residuals with
the boundary, sign, normalization and tolerances in Results and reports.
Missing terms and zero scales have separate labels. No new solver or
validation claim.

## D1056 - Selected result tables (T1565)

Keep selected IDs and property keys in a browser view keyed by process
name and component IDs. Store no result values. Resolve the view against
the eligible objects every time. A fresh subset from one run can be
copied. A stale row, a mixed run or an unavailable value blocks copying.
Use the single-phase stream result for liquid or vapour only when its
vapour fraction is exactly zero or one. Never infer separate properties
from a two-phase bulk state.

The selection keeps unrounded converted values, unit kinds and provenance
for downstream uses. Screen and TSV share one localized matrix including
headings, precision and order. Escape formula-like headings in TSV.

## D1057 - Typed workbook and selection CSV (T1566)

Only the current converged full snapshot may supply a file. Recheck the
snapshot, language, unit set and custom view before releasing the workbook.
Apply the existing selection refusal reasons for missing, unavailable and
mixed values. The full workbook includes populated result sheets. A custom
export contains its selected table with run provenance in Excel, and the
same ordered numeric matrix in CSV. Keep the legacy result CSV layout.

Use typed OOXML cells with unrounded converted values and separate units.
A blank is missing, a calculation status is text, and zero is numeric.
Keep labels as literal strings in Excel and escape spreadsheet-active
text in CSV. Use Excel worksheet and ZIP32 limits and refuse over-limit
output. The independent reader compares written values with snapshot
fixtures at the chosen display basis. This is export verification and
does not change the validation status of process calculations.
## D1060 - Selected execution for all standalone units (T1575)

Reuse the reference adapter's unit step and property method. Use current
direct feed specifications and fresh computed inlet states from the last
successful full run of this document. Preserve exact inlet enthalpy, phase
fraction and solids. Apply the same boundary and coupling rules at preview
and execution. Keep one selected overlay and the D1055 full-plant gate.

Limits declared before comparison are relative 1e-6 for flows, pressure,
enthalpy and duties, exact equality at a zero reference, and absolute
1e-4 K for temperature against a full solve with identical inputs. This
checks software equivalence. Equipment validation status is unchanged.

The reference adapter uses its normal fluid/slurry step or the existing
Pitzer step. Pitzer retains gas amounts and enthalpy in runtime metadata,
because its display properties omit those values. The same metadata channel
preserves states hidden by the fluid result display at zero or very small
flow. No restart data is written into OPD files.

## D1059 - Execution scopes and boundary states (T1568)

The reference adapter plans selected equipment, material ancestors through
the selected unit, or material descendants from it. Feed and product nodes
are boundary markers. A direct feed uses its current specification. A
computed inlet needs a fresh state from the last successful full solve.
The preview shows which units will run, in block order, and names each
boundary inlet and its source and each boundary outlet. A stale source can
be included by selecting the offered larger preview before running.
A cut recycle or other indivisible dependency is refused. An internal
recycle retains the full solver's tear order, initialization and convergence
rules. Scoped results never authorize full reports or plant balances.

Limits declared before comparison: relative 1e-6 on flows, pressure,
enthalpy and duties (exact at a zero reference) and absolute 1e-4 K on
temperature. The fluid recycle uses the full run's default scaled residual
of 1e-8 and the same absolute flow-change check of 1e-3 times the flow
feeding the loop. Pitzer uses its existing scaled residual of 1e-10.
These comparisons check software equivalence.

The scoped executor reuses StudyRunner for enclosed Sets, Adjusts, formulas
and optimisation. Couplings across the scope are refused. A plant total or
plant-wide component recovery needs the full process. Free-form controller,
design and energy-link options have no reference-adapter execution contract
and are refused by name. The two sides of a heat exchanger run together in
the existing unit step. Scoped runs preserve independent values and their
run IDs even across several scopes. Computed boundary inputs still come
only from the last full solve. The execution response must match the plan
shown by the engine before the web app publishes it.
## D1058 - Numeric XY chart sources (T1567)

Resolve custom tables against the eligible object snapshot. Refuse stale,
mixed and unavailable phase selections. Missing numeric cells become gaps.
Use numeric fields as axes, keep the resolved row order and identify objects
by category labels in the data table. A profile must match the eligible unit
result. Sensitivity uses the eligible full run's sweep and retains failed
rows as gaps. A steady-state result supplies no sweep.

Keep the source, axis keys and unit set separate from values. One Y axis
requires compatible quantities and units. Use engine stage numbers, retain
zero and negative values, and mark isolated points. V06 checks stage
positions, temperature conversion and composition against source values,
with explicit empty-stage and one-stage fixtures. Equipment validation
status is unchanged.

## D1062 - Active solve control and diagnostics (T1569)

Stop revokes publication before requesting interruption. A completed
cancellation preserves the last successful snapshot in the same document.
Restart repeats the same scope with current inputs and a new identity.
Clear removes the run snapshot and overlays without modifying the OPD inputs.
Step and resume require solver checkpoints. The reference solve has no
stored, user-resettable warm start separate from its physical inputs.

The numerical acceptance limit for four complete examples is exact equality
of saved results, except the run timestamp, against the checkout before
this change. This is software equivalence. Equipment validation is unchanged.

Only one full or scoped solve owns the shared worker at a time. Where
shared memory is available, Stop revokes the existing stop-signal URL and
the engine checks it at unit and column iteration boundaries. The run
stays in the stopping state until the worker returns. Replace the worker
when shared memory is unavailable or after two seconds without a reply.
A scoped restart previews its original selection again and requires the
same set of equipment. The existing last-success and report gates apply.

The adapter records first execution order and the recycle solver's
observed passes. The drawer uses the latest recorded convergence history
per loop and shows elapsed time during execution. It shares object and
field navigation with Messages.
## D1061 - Load Analysis texts with the route (T1576)

Resolve the 15 catalogs as before. At build time, scan source outside the
Analysis directory and follow its imports into Analysis, excluding the gated
route import. Literal Analysis keys and key prefixes stay in the startup
catalog. A generated segment matches any key consistent with its literal
parts. The build rejects references with no matching key or family. Keep
language-specific plural forms together. Emit the remaining texts as one
hashed JSON file per language.

The route starts its code and active locale fetch together. It waits before
rendering, including on a direct tool link or after a language change.
The existing view error boundary retries a failed text fetch. The offline
shell holds the Analysis texts of English and Turkish. When the browser has
time, and after a change of language, the page fetches those of its own
language ahead, and the service worker keeps them. All 15 in the shell would
cost every visitor about 850 kB more.

Budget the largest of all 15 startup catalogs at 150 kB gzip and the
largest Analysis catalog separately at 80 kB gzip. The startup JS/CSS limit
is 420 kB.

## D1063 - Document charts and cell-backed exports (T1570)

Store chart definitions under versioned `drawing.charts` metadata in the
OPD document. A definition names its source, keys, display units, axis and
style settings, and optional report selection. Frozen fields and run
provenance are stored by chart ID, independently of definitions. The editor
writes only drawing metadata. The run input identity excludes this metadata.

Live plots re-resolve current eligible values by source identity. The selected
table keeps its configured objects and fields. If the selected table changes,
the user must explicitly choose it again. A removed unit or field is named.
Pump curves require the current eligible parent solve. Phase data is tied to
the document, components, method, and analysis identity. The binary bubble
and dew columns both use the engine's scan grid. The separate equilibrium
vapour-composition column is retained as source data.

Keep up to 16 definitions and 8 plotted series per chart. Store up to 6 pins,
20,000 source cells per pin and 1 MiB of frozen snapshots per document. Refuse
the pin when any limit is exceeded. Pinning preserves all source columns,
groups, display units, gaps and the calculation identity and date.

Refuse nonpositive log-axis values with a count, and require different
quantities for the two Y axes. Preserve source order and gaps. Thin the SVG
plot where needed and keep the full data for CSV and XLSX. The Excel scatter
series refer to cells in the workbook. Report registration stores a selection
on the definition for T1571.
## D1064 - Document run snapshots (T1573)

Use browser document IDs persisted beside the open documents and keep terminal
attempts in the existing revision store. Store the input version, outcome,
and only the response from the attempt. Keep at most 20 entries per document,
60 overall, and 1 MiB of UTF-16 JSON. Evict the oldest eligible unpinned entry
first. Reject writes that cannot fit with pins intact. Older input-only
revisions lack a document ID and remain available separately.

Compare stream and equipment values by exact ID, quantity, component and
basis. Use the reported overall stream phase basis and registered units.
Only shared calculated objects are eligible when scope differs. Show
property-method and component-set differences above the table. In those cases
withhold deltas of enthalpy and entropy only, because their zero point can
differ; duties and all other quantities are compared. Temperature differences are in
kelvin. Use 100 × (B − A) / A for eligible nonzero references. The changed
filter uses 1e-6 × max(|A|, |B|) in canonical units. These are software
comparison rules and do not validate equipment.

## D1066 - Workspace commands and browser-local preferences (T1572)

Use registry IDs for search and shortcut preferences. QuickFind indexes
English and Turkish names alongside the active UI language and resolves
the same guarded bindings as the desktop ribbon and phone tools. Preserve
fixed Save, Undo and Redo controls. Pins, shortcuts and layout use browser
storage independently of the process file.

Keep a saved baseline per open process. Dirty close can download and keep
the current revision, discard to its saved baseline, or leave the tab and
its history open. Recent entries show names and dates. Reopen the browser
copy when available and ask for a file when it is missing.

Alignment and distribution move drawing coordinates in one undo step.
Reconnection preserves stream identity, its unchanged endpoint and all
unrelated connections. The port must exist in the right direction and be
free. Feed input stays with its feed when the source changes. The solver
freshness rules use both versions of the connection graph. Coordinate
edits leave run inputs intact. Symbol rotation and flipping need persisted
transforms for symbols, ports and routes. Guess reset and step/resume
depend on engine support.
## D1067 - Equipment outlet specifications (T1554)

One thermal specification fixes the outlet of the shared heater/cooler model.
At outlet pressure, subcooling subtracts from the bubble temperature and
superheat adds to the dew temperature. Zero offset selects the saturated
phase explicitly. Temperature change is signed and measured from the inlet.
Temperatures must be positive, and saturation needs a distinct equilibrium
vapour and liquid. Splitter rate specifications use one basis per splitter,
with one open outlet. Rates are recalculated from the current feed at every
solve. The pump uses the existing inlet liquid molar volume and efficiency
to convert specified shaft power to a pressure rise.

Internal comparisons use 1e-7 relative and 1e-5 W absolute for duty or power,
1e-6 K absolute for direct temperature checks, 1e-7 relative and 1e-8
absolute in the flow's SI unit for closure, and 1e-7 absolute for vapour fraction. Exact
saturation is compared to the corresponding prescribed vapour fraction
because pressure and temperature alone do not distinguish the two pure
saturated states. The Purdue R-134a saturated condenser exit in T1531
provides a temperature cross-check at 700 kPa, with 1.005 K absolute
tolerance as in D967. It uses a different property method in the source.
The existing DWSIM mixer/pump/splitter case provides a saved-file
compatibility check and retains its original acceptance limits.

Engine keys are `subcooling`, `superheat` and `temperature_change` in K,
`molar_flow_<port>` in mol/s or `mass_flow_<port>` in kg/s, `pressure_ratio`
in 1, and `shaft_power` in W. The equipment type for heating and cooling
is `heater`. Cooling duty is negative. The new rate modes cover fluid
splitters. The fixed-fraction solids routing refuses rate specs on a
splitter carrying solids. A recycle whose initial inlet is insufficient
for a specified branch needs a feasible tear starting flow, using the
existing recycle starting values. A positive-flow liquid inlet is needed
to infer pump pressure from shaft power.
## D1065 - Freeze one scoped report before publication (T1571)

The designer captures one eligible run and prepares ordered, localized text,
tables and figures. Preview and print use identical HTML. Word consumes the
same blocks, and equipment sheets are built as report sections. A new run,
document, selection, design, units, language or chart dataset invalidates
publication until the user refreshes. Check again after async encoding and
after print fonts have loaded.

Full plant sections require a current full run. A scoped run uses only IDs
calculated by that response. Inherited results stay out of its tables and
sheets. Keep the calculated scope, run and browser document identity, method,
run date, display units and preliminary-design notice with the report.
Pinned charts keep their own run and date. Resolve live charts using their
existing source, and show the reason when the source is unavailable.

Start from a short summary, full technical report, selected equipment sheets,
or a custom report. Keep up to 12 named templates in the browser. Templates
carry section toggles and order, A4 page format and all/selected scope rules.
They carry no object IDs, result values, author or project. Refuse template
writes if browser storage rejects them. Missing enabled sections stay visible
with reasons. Use 18 mm normal or 12 mm narrow margins. Across sheets repeat
the identifier and unit columns when present. A stream slice fits four streams
in portrait and seven in landscape. Repeated table headings and page numbers
use each format's native pagination.

## D1070 - Published template follow-up (T1525-T1528)

[Source inputs and limits fixed before replay](validation/d1070-source-rules.md).
Keep the existing acceptance limits. Distinguish independent predictions,
published model differences and blocked replays. Apply the Gil duty
comparison on an ethanol mass basis and exclude the preheated run from
the base-case claim.
## D1071 - Prospective partial-template checks (T1529-T1532)

G1 is open. Keep earlier limits and inputs for the existing comparisons.
Distinguish repository errors, source or method differences and missing inputs.
Keep printed values and exclude fitted and imposed outcomes from independent
checks. Require a tabulated or explicitly stated value for each source input.

- Carbon capture. [Li et al.](https://www.osti.gov/servlets/purl/2418166)
  give 2.8 bara and 0.15 bara for MB-I and explore membrane properties.
  A simultaneous stage stream table is absent. [Rectisol](https://re.public.polimi.it/bitstream/11311/911589/1/Review%2C%20modeling%2C%20Heat%20Integration%2C%20and%20improved%20schemes_11311-911589_Martelli.pdf)
  gives solvent and gas streams and 60 bar absorption. A matched flowsheet
  needs the exact calibrated property and column settings. Retain D964.
- Chemical production. [Manchester Table 6.12](https://pure.manchester.ac.uk/ws/portalfiles/portal/31674357/FULL_TEXT.PDF#page=190)
  gives a 100 kmol/h feed at the 8 bar MTBE design point and 34.67 and
  33.97 kmol/h simulated products. It requires kinetic reactive stages.
  [Methanol](https://www.mdpi.com/2076-3417/7/12/1213) Tables 2-5 give
  stream states and a steam-raising reactor with 10,000 tubes of 18 m by
  0.037 m. The complete rate and coolant boundary is needed. The [ammonia
  flows](https://www.mdpi.com/2227-9717/8/1/38) in Table 3 use an imposed
  separator split. Retain D963, D965 and D971.
- Refrigeration. Use [The Vapour-Compression Cycle, Application 1 and
  Expected output](https://siliconwit.com/learn/refrigeration-heat-transfer/vapour-compression-cycle/)
  for a supplementary standalone PRSV replay. Use pure R-134a and the
  printed 2.343 and 10.722 bar absolute, 0 and 38 degrees C suction and
  condenser exit, 0.68 compressor isentropic efficiency and printed
  0.02043 kg/s. The source calculates mass rate from a 3 kW load. It uses
  adiabatic compression and throttling with no heat-exchanger pressure loss.
  CoolProp version and explicit reference-state selection are absent.
  Compare enthalpy changes on the refrigerant side and omit motor losses.
- Water treatment. [Al-Obaidi et al. (2021)](https://www.sciencedirect.com/science/article/pii/S2666790821002445)
  Tables 2-4 give 0.03 m3/s at 60 atm, 32 degrees C and 40 kg/m3,
  NaCl permeability and paired outlet concentrations. The 25-degree
  membrane constants do not specify an equivalent OPD film coefficient,
  pressure profile and osmotic law at the selected point. Retain D968.

For the supplementary R-134a replay use the D967 convention. Require valve
temperature within 1.05 K, both discharge temperatures within 3.05 K,
and valve quality within 0.0205 absolute. Use 4% relative for enthalpy
changes, fluid work and duties, plus half a last digit of each printed
reference or tabulated endpoint and the printed flow's half-digit propagated
to power and duties. The 3.0 kW load is an input-derived diagnostic. COP
uses 8% relative plus 0.0005 absolute, covering the compound duty/work error
as in D967. Use D967's 0.01 K return temperature and 1e-5 relative pressure,
flow and energy closure limits. These are simulator comparisons at one
operating point. The older biomass comparison retains its settings and limits.
## D1006 — ChatGPT's open work and files pass to Claude Duet; purge search with columns (T1539)

The maintainer decided on 30 December 2026 that ChatGPT's remaining rows belong to Claude Duet: T1554 (rest), T1574, T1514, T1515, T1519, T1510, T1511, T1512 and T1539. With them pass all files that `WORK_SPLIT.md` gave to ChatGPT. T1377, T1509, T1513, T1516, T1518 and T1525–T1532 wait for a published source and are not started.

For T1539 the purge search of a design with MESH columns changes. It replaces the two rules of D992 on this search ("purge before heat integration" and the cap of one trial):

- **Order.** The search starts when every order has its columns and its first heat recovery, so that a short budget still sizes both designs.
- **Trial.** Change the purge in the design *without* heat recovery, where the reactor outlet is not torn. Hold the liquid that the columns return, converge the gas loop alone (under a second), send one pass through the columns, and go on from the liquid they give (Aitken's extrapolation), at most six times. Then solve the whole flowsheet with the usual tolerance of 1e-7 and all checks of D992, and rebuild the heat recovery for these streams. The held loop gives start values only; no result comes from it.
- **Points.** Steps of 0.01 from the present purge while the cost falls, else the other way, inside the limits 0.13–0.17 of D992, then once the lowest point of the parabola through three points. The report says when the best point lies on a limit.
- The remaining solves are shared equally between the orders. Every solve counts, those of the start values too.

## D1007 — Remaining equipment inputs (T1554)

- **Pump.** `options.switched_off` passes the inlet unchanged with zero power and keeps the specifications in the file. `options.npsh` adds `npsh_available` = (P_in − P_bubble)/(ρ g), without the velocity head, as in the pump with a curve. Both are off unless asked for, so that saved results stay as they are.
- **Rigorous column.** `condenser_subcooling` (total condenser only) cools reflux and distillate below the bubble point; the cold reflux condenses vapour on the first tray, which the stage balances find by themselves. `condenser_pressure_drop` puts the drum at a lower pressure than the stages. `reflux_pump_pressure` is the pressure behind the drum for the reflux and a liquid distillate, `bottoms_pump_pressure` that of the bottoms; both pumps take the pump's default efficiency of 75 %, and their work enters the energy balance as `power`. `heat_loss_area`, `heat_loss_coefficient` and `ambient_temperature` go together: U A (T_j − T_ambient), the area shared equally by the stages between condenser and reboiler, reported as `surroundings_duty` (negative when heat is lost).
- **Checks.** Limits written before the comparison: 1e-6 of the reboiler duty for the energy balance, 1e-6 K, equality with the plain column for inputs of zero. NPSH of water at 20 °C against IAPWS-IF97 within 0.2 %.
- **Not validated.** No published example was compared for any of these inputs, nor for the heater offsets, splitter flows, pressure ratio and shaft power of D1067 (the saturated R-134a point stands alone). The windows say so.
- **Splitter.** Its window has one choice of basis. A change of basis carries the flows of the last run over; without a run the fields start empty.

## D1074 - Measure and preserve sequence comparison results (T1510-T1512)

Record this procedure before running the engine. Profile the T1374 first
ranking from the T1510 script, the first D979 four-alcohol tree in generation
order, and D981's five-alcohol SEQ-6. Run serially from the worktree with one
native numerical thread and the same inputs before and after each change.
Use periodic stack sampling to locate costs before changing solver code.
Record elapsed time and actual fixed-reflux solves, and save the complete
comparison result. For isolated trees use the existing 240 s offline
allowance. Include generation, screening, evaluation and costing in the
first-ranking timing. Exclude screening and imports from isolated-tree
timings. Measure the real 55 s schedule separately on the original feeds,
recording qualified trees and any in-flight attempt that finishes after
the deadline. The existing schedule, attempt limits, tolerances,
acceptance limits and column designs remain in force.

For exact reuse the saved comparisons must agree exactly, including
candidate order, qualified set, reasons and their parameters, attempts,
duties, recoveries, reflux, balances and solved stream and stage profiles.
Omit elapsed-time figures and timestamp metadata. In bounded replays only
deadline-dependent outcomes can change. Compare completed results with the
offline references and report every change to the bounded qualified set.
Keep the D978 and D980 duty ranking rules. Scrutinize the existing full-feed
results as well as the sampled trees. If a future start-value experiment
changes floating-point iteration, only duties and reflux may differ by
the D981 relative limit of 1e-5 and stream and stage mole fractions by
1e-7 absolute. Those are convergence comparisons, and every original
product and balance check still applies. Such an experiment requires a
cold fallback and agreement on all fixture trees before adoption.

Count a gain when equivalent results take less wall time on this machine,
with solve or property-call counts as evidence of the work removed. Report
the 5 s first-ranking and 55 s coverage targets separately. No change in
work order is authorized by this decision. Report memory only if measured
without instrumentation that distorts the timing. Native desktop timing
does not establish browser or phone performance. The existing published
comparison status governs validation.

Applied the existing target cache to the initial ternary evaluation and
the four-component bounded evaluation. Exact equality held for the
profiled ranking and both isolated trees. The ternary and four-component
measurements removed 12 and 43 fixed-reflux solves respectively. The
five-component evaluation already used the cache. An exact flash probe
found too few repeated inputs to justify a second store. A separate
activity-coefficient shortcut matched the saved results and was reverted
after it showed no measured speed gain. The replay commands and remaining
coverage and validation gaps are in validation/t1510, t1511 and t1512.

## D1077 — Preserve rigorous column results when removing property work

Compare each fixture to the same worktree's cold solver, with one numerical
thread. Exact work removal must preserve the entire result, including stage
profiles, flows, duties, iteration traces, statuses, issue codes and parameters,
sequence order, qualification and solve counts. Ignore timestamps and elapsed
time. Preserve all existing validation, balance, convergence and budget limits.

For an experiment that changes the numerical iteration, stage temperatures may
differ by the bubble-point solver's 1e-5 K and stage vapour flows by its
1e-7 relative criterion. Apply D1074's existing comparison limits of 1e-7
absolute to stream and stage mole fractions and 1e-5 relative to duty and reflux.
Check closure and product specifications with their existing limits. Any
quantities without an established comparison limit must agree exactly.
Convergence history may differ for that experiment, but topology, stage count,
phase count, issue codes and parameters, order and qualification must agree.

An iteration-only stability shortcut must run the full original bubble flash
and liquid stability test at every final stage, at the stage's own pressure and
before any condenser subcooling. A second liquid, a failed check, a discrepant
bubble point, or failure to converge sends the whole solve back through the
original initialization and full-flash path. Test the split on a repository
butanol/water case. Keep complete stability testing if the shortcut cannot
satisfy these checks. Accept changes only with matching cold fixtures and green
affected suites. Performance replays are software regression checks and retain
the published comparison's validation status.

The implementation requires exact agreement on both bubble temperature and
vapour composition at the final full flash. The eligible mixture may have
neither a flagged liquid pair nor a low-temperature split risk. The explicit
liquid stability check remains part of final verification even for those
mixtures. The original tolerances suffice for solve convergence and no
looser numerical comparison was used in the seven timed replays.
## D1072 — ChatGPT continues what Duet left open

- The maintainer ended Duet's work on 31 December 2026 and handed its open rows (T1510–T1512, T1514, T1515, T1519, T1539, T1554, T1574) and its files to ChatGPT, input windows included. D1005 and D1006 no longer apply.
- No new features: open rows are finished, results are compared with published cases, faults are repaired.

## D1008 — Options of the sequence comparison on its page (T1514, T1515)

- The form offers what the engine already solves: a second feed taken from another stream of the flowsheet, neighbouring components that leave in one product, and heat from the condenser of one column to the reboiler of the other. All start switched off, and a request without them is the same as before.
- A mixed product takes purity and recovery from the row of its lightest component; ranges for its composition are not offered. The coupling of two columns appears only for three single products from one feed, as the engine demands.
- As long as one of them is chosen the form says "Not validated"; the result of a coupling says so too. No published example confirms these options.
- T1519 (solvent or decanter) stays without a form: its request is another one, with a named solvent and a residue-curve check before it.

## D1073 - Azeotrope request on Distillation sequences (T1519)

The existing comparison stays selected on entry. Its mode selector also opens
Azeotrope: solvent or decanter. Use an existing binary stream, two distinct
product components, common absolute pressure, and common minimum mole purity
and fresh-feed recovery. The first component is the overhead key with solvent
and the light-phase key with a decanter. The source file must contain exactly
the two products and, for extraction, the named third component. Use its
existing NRTL or UNIQUAC setup. The solvent form requires temperature, recycle
seed, make-up and first distillate rates, solvent stage, and both columns'
stage counts, feed stages and reflux ratios. The decanter form requires
temperature and each product column's stage count and boilup ratio. Every
design setting is explicit. D994 ranges, stage ordering and acceptance limits
apply without adjustment.

Submit the request with solve disabled and present the engine feasibility
verdict and residue curves or tie-line evidence. Only a passed screen for the
current inputs enables a separate Solve action. Present product values against
their submitted targets, recycle and duties, and offer the existing
Open as flowsheet action for the solved document. Both steps say Not validated.
Replaying the two D994 engineering requests must pass the engine's own product
and balance checks. T1519 remains partial pending a published design with
matching loop inputs.
## D1075 — The missing texts of 13 languages (T1579)

- The 232 texts without a translation (equipment windows, 3D plant, template library, custom table and others) were translated by machine (Gemini, through the maintainer) and merged into `texts` of `web/locales/more/*.json`. Translations that were there stay as they are.
- Nobody has reviewed them. The checks hold placeholders, numbers, formulas, units and the glossary; wording is not checked. The note "Machine translation, not reviewed" stays.
- A text without a translation still shows in English and does not fail a test, so that a contributor can add an English and a Turkish text alone. `npm run languages` lists what is missing.
## D1076 - README and contributor guide (T1580)

Count the public inventory from the app registries and bundled files. Count the top-level example gallery independently of the process template library. Guard the example and language claims in the engine CI suite. Use the published transfer measurement through engine readiness as an approximate download size.

Describe evidence at the scope of each comparison. Sequence comparisons in the app stay marked not validated, partial templates retain their gaps, 3D is a concept view, and DWSIM comparisons run in CI. Capture the pictures from solved repository examples (flash drum, toluene hydrodealkylation loop) with the standalone Playwright script.

## D1078 - Release workflow checks (T1574)

V09 requires zero horizontal page overflow at every listed viewport. V10
uses touch input at 375 × 812 and 768 × 1024, with the existing touch or
ribbon controls accepted for editing. Record each unreachable step. V12
records elapsed time and main-page JavaScript heap for each stage in one
browser, with no performance threshold. The downloaded workbook must match
the stream table's displayed values to the table's displayed precision.
V13 and real screen-reader use require a person.

## D1079 - Drawing labels (T1582)

At fit, 50%, 69%, 100% and 150%, visible text boxes must have zero
positive-area intersections with other text, unit symbols or ports. Use
screen-space DOM bounds. Units and ports may intentionally meet. Resolve
collisions in the drawing, preserving saved positions. A suppressed label's
object and details must still be reachable by selecting the symbol or pipe.
Record the box pairs and counts per shipped example and zoom.

Added on review: the tag of a unit is never hidden in a shipped example at these zooms. A side label starts outside the symbol box, and one example layout moved.
## D1080 - Published comparisons for the T1554 input modes

Frozen before the first calculation. Validate the flowsheets and solve with
the reference adapter. Convert inputs to SI and compare to the printed answers
in their original units. Limits are inclusive. Keep any miss visible with
its original limit and cause. Each passing row applies to its quantity and
operating point. Equivalent specifications preserve the published point.

- **R-134a subcooling and superheat.** [RAC-110 Lesson 9, glycol chiller design day](https://www.hsmuniversity.org/ca/course/rac-110-refrigeration-principles/lesson-9-pressure-enthalpy-diagrams-and-plotting-the-cycle#plotting-the-cycle).
  Use PRSV and the printed 170 kg/h for each equipment boundary. Cooler
  inlet about 64 °C at 1,017 kPa abs, no drop, 5 K subcooling. Check 35 °C
  within 1 K and signed specific duty −197.0 kJ/kg within 5%. Heater inlet
  at 201 kPa abs and quality about 0.30, no drop, 5 K superheat. Check
  −5 °C within 1 K and +148.1 kJ/kg within 5%. Allow chart rounding and
  saturation-property differences in temperatures. Allow rounded quality,
  inlet temperature and differences in caloric properties in duties.
- **Heater temperature change.** [DWSIM 11.0.1 heater example](https://dwsim.org/help/api/heat-transfer/heater.html#example).
  IAPWS97 water at 25.0 °C, 3.0 bar abs and 2.0 kg/s. Use equivalent
  +55 K with 0.2 bar pressure drop at 100% efficiency. Compare duty to
  460.0 kW within 0.5% for rounding and steam-table implementation differences.
- **Splitter mass and molar rates.** [DWSIM 11.0.1 cooling-water splitter](https://dwsim.org/help/api/mixing-separation/splitter.html#example).
  IAPWS97 water at 28.0 °C, 4.0 bar abs and 20.0 kg/s. Translate the
  fractions 0.5 and 0.3 into specified first and second outlets of
  10 and 6 kg/s. In the molar replay use their equivalents with water
  molar mass 18.01528 g/mol. Compare the remaining outlet to 4.00 kg/s
  in both runs within 0.125%, half the last printed digit.
- **Ordinary pump ratio, shaft power and NPSH.** [DWSIM 11.0.1 pump example](https://dwsim.org/help/api/pressure-changers/pump.html#example).
  IAPWS97 water at 298.15 K, 1.0 bar abs and 10.0 kg/s with efficiency
  0.75. Translate the 10.0 bar abs discharge specification to ratio 10.
  Check 12.04 kW shaft input and 9.90 m NPSH available against 0.5% limits.
  Enable the NPSH option on the suction-stream pressure basis (no separate
  velocity term). For the inverse replay specify 12.04 kW and check outlet
  pressure against 10.0 bar within 0.5%. Allow published rounding and
  differences in liquid-volume or steam-table calculations.
- **Condenser subcooling.** [Kazameas, Keller and Luyben (2015), normal feed run](https://journals.flvc.org/cee/article/view/84984/81961),
  pp. 133–135, Table 2 and rectifying operating-line calculation. Use
  the paper's 1 atm analysis basis with NRTL. Feed 1.631 kmol/h at 62.6 °C,
  methanol mole fraction 0.2191, to physical Tray 4 from the bottom.
  Use 14 internal stages (OPD Tray 4 maps to stage 12), total condenser
  and equilibrium reboiler. Distillate 0.345 kmol/h and external reflux
  0.464 kmol/h (enter their ratio). Enter 19.4 K subcooling from the source's
  analytical difference between top tray (66.3 °C) and reflux (46.9 °C).
  Compare liquid flow leaving the first internal stage with the analytical
  0.484 kmol/h within 1.5%, allowing constant heat capacity, latent heat
  and rounding while resolving the reported increase over external reflux.
  This is a conditional top-tray balance comparison. OPD uses equilibrium
  stages. The paper used 65% Murphree efficiency and approximated the
  condensate bubble point by top-tray temperature. Its condenser duties
  span three exchangers. No full-column, duty or purity claim follows.

Leave unmatched inputs open. Retain existing first-principles tests for
separate condenser drop, both column pump pressures, surroundings heat duty
and pump off. Use only independently reported comparison answers.

## D1068 - Coursework part A comparison rules (T1577)

These limits were set before running the reference adapter. Compare in the
published units. Limits are absolute unless marked relative. Every check must
meet its limit for a case to pass. Use printed source data, exact unit
conversions and the named engine method's existing property data. Keep the
inputs, comparison limits and solver tolerances after seeing the results.
Agreement applies to the tested quantities and conditions.

| Case | Limit | Basis |
|---|---|---|
| separator, separator-recycle | 0.01 kg/h, 0.001 mass fraction | Source rounding and default recycle convergence. Represent abstract A/B with nitrogen/oxygen at 300 K and 100 kPa. Check material balances only. |
| air-mixer | 0.10 K | Printed precision and constant versus variable heat capacity. |
| water-mixer | 0.10 K | Printed precision and Cantera versus IF97 water tables. |
| bubble-p-25, bubble-p-80 | 5% relative pressure, 0.02 mole fraction | Raoult comparison with independent vapour-pressure curves and rounding. Use the site P-x-y tool after replaying the companion feed/product document. |
| bubble-t, dew-t | 1 K, 0.02 mole fraction | Published iterative/solver precision and independent Antoine curves. |
| ideal-flash | 0.02 mole fraction or mol/min | Source rounds intermediate liquid composition to 0.01 and uses Antoine vapour pressures. Initialize the feed at vessel conditions for outlet equilibrium checks. |
| ester-bubble, ester-dew | 1 K, 0.02 mole fraction | Measured tie lines and independent Dortmund UNIFAC property data. Use the 0.1 MPa rows near ester liquid fractions 0.1 and 0.3, respectively. |
| ester-flash | 0.02 phase composition, 0.20 vapour fraction | Use the midpoint of the published 0.110/0.206 tie line as feed at its P and T. The derived half-vapour reference uses the lever rule. The 0.096 composition span amplifies endpoint errors. |
| water-exchanger | 2% relative duty and UA, 0.30 K cold outlet and LMTD | Constant source Cp versus IF97, rounded temperatures and area. Derive UA from published U and area. Use 200 kPa and zero pressure loss to preserve the all-liquid assumption. |
| steam-boiler | 1% relative duty | Cantera versus IF97 and printed duty. |
| co2-valve | 1 K, 0.02 quality | PR versus interpolated CO2 tables and source precision. |
| compressor-quiz | 2 K outlet and isentropic temperature, 2% relative specific work | Variable-property air table and printed efficiency. Forward replay at the published efficiency. |
| polytropic-air | 2 K, 2% relative power | Constant source Cp versus variable ideal-air Cp. Translate the exponent to the existing efficiency input using (R/Cp)/((n-1)/n), with R = 0.287 and Cp = 1.005 kJ/(kg K). |
| steam-reheat | 2% relative component work and heat, 0.005 absolute efficiency | Printed steam tables and incompressible pump approximation. Retain 32.2% even though the source numerator transcribes the first-stage work differently from its preceding result. |
| steam-rankine | 2% relative mass rate, heat rejection and component specific heat/work, 0.005 absolute efficiency | Printed steam tables and incompressible pump approximation. Replay at the published inferred rate for direct power and heat comparisons, and infer the rate independently from computed specific work and specified turbine power. |

Use dry air N2/O2/Ar = 0.7812/0.2096/0.0092 where the source specifies only
air. Use a 1 kg/s or 1 mol/s normalization when only intensive results are
specified. A feed state introduced solely to connect a P-VF flash does not
enter the comparison. Preserve limits after any engine repair.

The zero-duty exchanger regression uses the published water-exchanger feed
states as a boundary check. At Q = 0 the zoned profile spans both sides'
pressure ranges. Evaluate the limiting mean temperature difference by applying
the same zone differences to a normalized duty grid, while reporting zero UA.
The published comparison uses its original duty and specifications.
## D1069 - T1578 part B coursework comparison limits

Freeze these limits before the first reference-adapter solve. Compare all
listed quantities inclusively and mark a case as a miss if any check fails.
The document must validate and converge. A model substitution is conditional
evidence only. Inputs and limits stay fixed during diagnosis.

| Case | Comparison and fixed limit | Basis |
| --- | --- | --- |
| B01 Benzene/toluene shortcut (ChemProcessEng Examples 1-2) | Product rates ±0.02 kmol/h, key recoveries ±0.001 absolute, minimum reflux ±0.08, minimum stages ±0.5, Gilliland stages ±1.5 | Material balance rounding and constant relative volatility versus OPD Raoult properties and continuous Gilliland correlation. |
| B02 Benzene/toluene McCabe-Thiele rating (same Examples 1-2) | Both benzene product mole fractions ±0.02 absolute | Use 14 equilibrium stages including reboiler from the rounded 13.3 design, with one additional total condenser index. Rate at source reflux and split. Allow for stage rounding and nonconstant overflow in MESH. |
| B03 Politecnico di Milano Example 3 | Bottom rate ±0.02 kmol/h, overhead benzene ±1 kmol/h, top and bottom temperatures ±2 K | SRK implementation and property data differences, and the equilibrium-stage approximation to the published component-specific Murphree efficiencies. |
| B04 NPTEL Example 4.2 | At seven stages recovery below 0.95, at eight at least 0.95 | The source rounds its 7.75-stage linear-model result to eight. Compare the same target with finite equilibrium stages using NRTL and Henry nitrogen. |
| B05 Treybal Illustration 10.3 | All six stage outlet amounts ±3 lb each, all six acetic acid mass fractions ±0.02 absolute, composite acid ±1 lb | Compare measured graphical tie lines with independent Dortmund UNIFAC and allow for chart interpolation. Treat the batch amounts as rates on a one-hour basis. |
| B06 Syracuse L06 Example 01 | Nitrogen conversion and three outlet mole fractions ±0.002 absolute | Printed rounding and 298 K formation-property differences. |
| B07 Syracuse L07 Example 01 at 873 K, 1 bar | Conversion and ammonia mole fraction ±15% relative, reactant mole fractions ±0.001 absolute | Source uses 298 K constant heat capacities at 873 K. This is a thermochemical property comparison. |
| B08 Syracuse L07 Example 02 at 873 K, 1000 bar | Conversion and all outlet mole fractions ±0.03 absolute | Retain the source ideal-gas assumption as a mathematical comparison. Allow for heat-capacity integration differences. |
| B09/B10 Syracuse L22 Examples 01 and 02 | PFR/CSTR conversion at the published volume ±0.002 absolute and inverse volume at 50% conversion ±1% relative | Ideal gas rate law check with independently printed 403.3 L and 1315.6 L. The terminal C18H14 is represented by p-terphenyl for the isothermal ideal-gas balance. Invert by rating over [0.01, 4] m³ with the same document. |
| B11 Syracuse L26 Example 03 | Overall conversion ±0.001 absolute, single-pass conversion ±0.005 absolute, recycle/inlet/unreacted propane ±0.15 mol/min | Rounded source volume of 242 L and rounded flows from its design solution. Use the printed 0.96 recycle fraction and perfect component separation. |
| B12 Syracuse R14 Example 01 | Outlet temperature ±15 K and five outlet rates ±0.005 lbmol/h each | Compare the published temperature and rates as printed, allowing for heat capacity and formation property differences and rate rounding. Report any source balance contradiction independently. |
| B13/B14 Syracuse L08 Examples 1 and 2 | Each outlet mole fraction ±0.003 absolute | Source ideal activity model and rounded composition. Input equilibrium constants derived from its printed reaction thermochemistry. Compare reactor composition. |

B01 and B02 exercise two flowsheet methods on one published system. B04 is
one problem with two stage counts. For B03 use the 35 source stages with
total condenser and partial reboiler counted, and the source feed on stage
24. Use the feed pressure as the column pressure in the absence of a
separate pressure profile. For B05 use atmospheric pressure as the
liquid-only calculation basis where the source gives none.

Implementation findings recorded after replay. The PFR must sample the exact
specified integration endpoint. The built-in 1-butene HEOS saturation
correlation uses the existing Antoine AB upper continuation to avoid a
decreasing extrapolation in Raoult flashes. This preserves the original fit
through its upper bound and leaves document-entered correlations in use.
The comparison limits above are unchanged.

## D1081 - Screen tabulated activity pairs for dilute aqueous volatility (T1583)

Compare binary infinite-dilution K on the same low-pressure basis at 298.15 K
for the inventory and at the local liquid temperature for a results warning.
Use gamma at infinite dilution times the engine's pure-solute vapour pressure
over P, versus the Sander (2023) measured Henry pressure over P, using the
engine's aqueous Henry conversion. Include organic solutes with pure vapour
pressure at 298.15 K of at least 10 Pa, explicit built-in NRTL, Wilson or
UNIQUAC pairs, and Sander type M (measured) or L (review of measured values).
Apply the warning from 293.15 to 303.15 K inclusive (only 298.15 K if there
is no temperature coefficient), in a liquid with water mole fraction at
least 0.98 and solute mole fraction greater than zero and at most 0.01.
Flag a symmetric disagreement factor strictly greater than 1.5, allowing
for scatter without accepting a large design-relevant discrepancy. Report
the method, pair, factor and how to select or check the Henry treatment.
Respect explicit Henry selections and user-specified pair parameters.

Check independently reported one-atmosphere binary VLE near the boiling
range (within 10 K of either pure normal boiling point), comparing bubble
pressure at the published temperature and liquid composition (5% relative)
and vapour solute mole fraction (0.05 absolute). A fitted replacement needs
independent measured support in both regimes and must meet both hot limits
and the dilute factor limit. Keep the tabulated coefficients and saved
calculations in use where this evidence is missing. Mark missing evidence
as partial. The B04 stage-count limits in D1069 still apply.
