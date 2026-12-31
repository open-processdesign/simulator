# PROGRESS

Append one entry per session, newest at the bottom. Keep it short.

Template:
```

## YYYY-MM-DD — <agent> — <task id>
- Done:
- Tests:
- PR:
- Next / blockers:
```

---

## 2026-11-13 — Claude (setup session) — T00
- Done: repo skeleton; AGENTS.md with lock rule; ROADMAP (Phase 1, M0–M3); TASKS (T01–T12 for the December demo); DECISIONS D001–D010; design system + tokens; OPD flowsheet schema v0.1 + flash-drum example; engine adapter interface (Python); EN/TR locale seeds; GPL-3.0 license.
- Tests: `engine/tests` — example validates against schema; adapter registry smoke test.
- PR: initial commit on `main` (repo was empty).
- Next: nightly developer agent starts 21 Nov with T01. 16–20 Nov: no automated work (exam week).
- Blockers: headless DWSIM on Linux unverified (T08, needs server). Open questions in QUESTIONS.md.

## 2026-11-20 — Claude (maintainer session) — T02 + plan change
- Done: PR #1 (no-server plan, D011/D012) merged; `main` protected by a ruleset (PR required, no force push/deletion). T02: `opd_engine/models.py` (Pydantic v2 models mirroring the schema, `load()`, `to_dict()`, `check_references()` returning user-facing `Issue`s); new issue keys in EN/TR locales.
- Tests: 23 passed (round-trip example ⇄ model ⇄ JSON Schema; structural errors rejected by both; cross-reference issues).
- PR: #2.
- Next: T01 tonight (web scaffold), then T03 (in-browser engine spike).

## 2026-11-21 — Claude (maintainer-requested session) — T01
- Done: `web/` scaffold — Vite 8 + React 19 + TS + Tailwind v4 (tokens from `design/tokens.css` via `@theme`) + shadcn/ui setup (`components.json`, `cn`, themed Button). Self-hosted fonts (Fontsource: Geist, Geist Mono, Source Serif 4). i18next with EN/TR + language switch (remembered in localStorage). App shell: top bar, 5-step workflow nav (hash routing), empty step pages, disclaimer footer. Web CI (`.github/workflows/web.yml`).
- Tests: Vitest 5 passed (steps, navigation, Turkish switch, hash parsing, EN/TR key parity); `npm run build` OK.
- PR: #3.
- Note: the 21 Nov night run did nothing — the scheduled task had no GitHub repo attached. Fixed for this session; the scheduled task must be recreated with the repo attached.
- Next: T03 (in-browser engine spike), building on T02 (PR #2).

## 2026-11-21 — Claude (maintainer-requested session) — T04
- Done: `engine/opd_engine/adapters/reference.py` — sequential-modular solver on MIT `thermo` (0.6.1): feed, product, mixer, splitter, heater, valve, flash (PT, PQ, P-VF); IDEAL (Raoult), PR, SRK; k_ij from document → ChemSep table → 0 with warning; validation issues for missing/conflicting/non-SI specs, ports, recycle (until T08), unknown CAS, thermo failures. Registered as engine `reference`. 14 new issue messages in EN/TR. Engine CI now installs `thermo`.
- Tests: 46 passed. Checks: flash-drum balances; IDEAL flash vs. Raoult + Antoine (Felder & Rousseau, Table B.4) hand calculation; PR/SRK pure-component boiling points vs. NIST WebBook; heater T ⇄ duty round trip; isenthalpic valve; mixer/splitter balances; adiabatic flash; user k_ij; issue codes all translated; result document valid against the JSON Schema.
- PR: #4 (based on PR #2).
- Next: T03 (Pyodide spike: run this adapter in the browser).

## 2026-11-21 — Claude (maintainer-requested session) — T03
- Done: `opd_engine/runtime.py` (JSON in/out entry point shared by browser and future service). `web/src/engine/`: Pyodide bootstrap, Web Worker, promise client; `engine-test.html` developer page (progress, load timings, stream table, EN/TR). Build-time overrides for self-hosting (`VITE_PYODIDE_URL`, `VITE_WHEELS`). Node measurement test (`npm run spike:engine`, opt-in). Branch also merges T01 (the page needs the web app).
- Tests: engine 48 passed; web 5 passed + spike passed under Node; end-to-end in headless Chrome: ready in 12.6 s, example solved in 27 ms, same numbers as native.
- Result: D014 — browser engine is viable (≈ 13 s boot + ≈ 67 MB first download).
- PR: #5 (based on PR #4).
- Next: T05 (Components + Thermodynamics pages) or T06 (canvas).

## 2026-11-21 — Claude (maintainer-requested session) — T05
- Done: Components page (search by name/synonym/CAS/formula over a 1347-component index built from `chemicals`; add/remove; molar mass and Tb shown). Thermodynamics page (IDEAL / PR / SRK; NRTL shown as "coming later"; k_ij table with source badges database / user / missing → 0, editable with decimal comma, reset to database). OPD document reducer + provider; engine starts at app open with a status chip in the top bar; `runtime.binary_parameters` in the engine and worker protocol. EN/TR strings.
- Tests: engine 50 passed; web 20 passed; end-to-end in Chrome with the real engine (methane–CO2 k_ij 0.0978 from ChemSep shown as Database, benzene–toluene as Missing).
- PR: #6 (based on PR #5).
- Next: T06 (flowsheet canvas).

## 2026-11-21 — Claude (maintainer-requested session) — T06
- Done: Flowsheet step — palette by category (drag or click; unsupported units disabled), React Flow canvas with unit nodes (category icon, id, label, status dot, port handles), streams by connecting outlet → inlet, delete with Delete/Backspace, positions saved in `layout`. Side panel: label, exclusive spec groups (flash, heater, valve, mixer), splitter fractions, feed conditions (T or VF, P, flow, composition with normalize), stream info, translated engine issues. Engine `validate` entry point + worker message; `useIssues` hook. EN/TR strings.
- Tests: engine 51 passed; web 30 passed (editing reducer, palette, side panel, issues). End-to-end in Chrome with the real engine: feed → flash → two products drawn by mouse, specs entered, all status dots green.
- PR: #7 (based on PR #6).
- Next: T07 (Run + Results).

## 2026-11-21 — Claude (maintainer-requested session) — T07
- Done: Run button (top bar + Run + Results steps), Run step (counts, property method, what is missing with links), Results step (status, stale warning, messages, stream table, unit results), stream table under the canvas after a run, phase-coloured streams, solved status dots, shared selection so results/messages jump to the unit or stream on the canvas. EN/TR strings.
- Tests: web 33 passed (run → table/units/messages, stale after edit, failed run with links, run page). End-to-end in Chrome with the real engine: flash drum drawn by mouse and run in 32–40 ms; numbers equal native CPython (S2 x_benzene 0.6211, S3 0.4057, F-1 duty 1 653 369 W).
- PR: #8 (based on PR #7).
- Next: T08 (recycle loops) or T10 (save/load + deploy).

## 2026-11-21 — Claude (maintainer-requested session) — T08
- Done: `engine/opd_engine/adapters/recycle.py` (solve plan with strongly connected components and DFS tear streams; bounded Wegstein / substitution accelerator) wired into the reference adapter; convergence and non-convergence messages (EN/TR). `supports_recycle` is now true.
- Tests: engine 60 passed — plan for simple, nested and self loops; mixer–splitter loop vs. analytic R = rF/(1 − r) (r = 0.5, 0.9); Wegstein ≥ 3× fewer iterations than substitution (20 vs. 160); flash loop with liquid recycle closes component balances and matches the once-through duties; starting estimate used; non-convergence reported on the tear stream. Web 33 passed; engine still loads in Pyodide.
- PR: #9 (based on PR #8).
- Next: T09 (more units) and T10 (save/load + deploy).

## 2026-11-21 — Claude (maintainer-requested session) — T09
- Done: pump, compressor, heat exchanger, conversion reactor and shortcut column (FUG) in the reference engine with validation and EN/TR messages; all units enabled in the palette; side-panel editors for reactions (stoichiometry, key, conversion) and column keys; results show the engine's units. Examples `benzene-toluene-column.opd.json` and `hda-recycle-loop.opd.json`.
- Tests: engine 75 passed — pump power vs. ṁΔP/(ρη) for water; compressor vs. ideal-gas isentropic relation (N2, 1→3 bar); exchanger duty from both sides, LMTD/UA, temperature cross; HDA heat of reaction vs. formation enthalpies (−42 kJ/mol); shortcut column vs. closed-form binary Fenske and Underwood; all examples solve. Web 35 passed; all examples also solve in Pyodide.
- PR: #10 (based on PR #9).
- Next: T10 (save/load, example gallery, deploy).

## 2026-11-21 — Claude (maintainer-requested session) — T10
- Done: File menu (New, Open…, Save as file, Examples), editable process name, browser draft restored on reload, example gallery from `examples/` (flash drum, benzene–toluene column, HDA recycle loop), GitHub Pages workflow (test + build + deploy on push to main). EN/TR strings.
- Tests: web 41 passed (parsing, file names incl. Turkish letters, draft, gallery, open/save via the menu, bad file message). End-to-end in Chrome: HDA example opened from the menu, run in < 1 s (recycle converged in 10 iterations), Turkish UI with decimal commas, draft kept after reload.
- PR: #11 (based on PR #10). Maintainer action: Q6 (turn on Pages).
- Next: T11 (demo check, README with link and screenshots) after the PRs are merged and Pages is on.

## 2026-11-21 — Claude (maintainer-requested session) — merge + T11
- Merged PRs #2–#11 into `main` (maintainer's request), in order with merge commits; T01–T10 marked done. Turned on GitHub Pages (Source: GitHub Actions) through the maintainer's browser session; the `pages` workflow published the demo at https://open-processdesign.github.io/simulator/. Nightly scheduled task switched off (maintainer's request).
- T11 demo check: on the live site (real jsDelivr + PyPI downloads) the engine loaded and all three examples solved (flash drum 10 ms, column 40 ms, HDA loop < 1 s). End-to-end in Turkish in headless Chrome: flash drum drawn with the mouse, values typed with decimal commas, solved; same numbers as English. No blockers found.
- README: live link, how to try it, units list, screenshots, updated architecture, developer commands. ARCHITECTURE.md: note on the browser engine.
- PR: #12.
- Next (M2): rigorous units, unit sets, validation suite; see ROADMAP.md.

## 2026-11-21 — Claude (maintainer-requested session) — T12
- Done: NRTL property method in the reference engine (ChemSep NRTL parameters, user overrides, ideal fallback with warning), robust P–VF flash fallback, NRTL binary table in the UI (b_ij, b_ji, α), example `methanol-water-column-nrtl.opd.json`. EN/TR strings.
- Tests: engine 86 passed (methanol–water vs. experiment at 4 points; NRTL beats Raoult; ethanol–water azeotrope; parameter sources; τ = 0 equals Raoult). Web 42 passed. All examples solve in Pyodide.
- PR: #13 (based on PR #12).

## 2026-11-21 — Claude (maintainer-requested session) — T13
- Done: unit-set selector in the top bar (SI / Metric / English); all inputs, the stream table, unit results and component boiling points convert; storage stays SI. Top bar compacted (visually hidden labels) so it fits at 1366 px.
- Tests: web 48 passed (round trips and textbook factors, kind mapping, metric input stored as SI, psi display, metric stream table). E2E in Chrome: NRTL methanol–water example in metric units.
- PR: #14 (based on PR #13).

## 2026-11-21 — Claude (maintainer-requested session) — T14
- Done: "Export CSV" on the Results step: stream table + unit results in the current unit set, UTF-8 BOM, `,`/`.` in English and `;`/`,` in Turkish (Excel defaults), file `<process>-results.csv`; hidden when results are stale.
- Tests: web 50 passed (metric values, Turkish separators, quoting).
- PR: #15 (based on PR #14).

## 2026-11-21 — Claude (maintainer-requested session) — T15
- Done: `engine/opd_engine/adapters/column.py` (bubble-point method + θ-method), `distillation_column` unit in engine, schema, models and UI (palette, spec groups, unit-set kinds, EN/TR), example `benzene-toluene-rigorous-column.opd.json`.
- Tests: engine 94 passed — MESH residuals on every stage (component balances, y = Kx with K recomputed, summations, enthalpy balances) and overall balances; rigorous column reproduces the FUG design within a few percent (recovery, x_D, condenser duty); more reflux → purer distillate; NRTL methanol–water column; input errors. Web 50 passed; all examples solve in Pyodide (rigorous column 0.6 s).
- PR: #16 (based on PR #15).

## 2026-11-21 — Claude (maintainer-requested session) — T16
- Done: `results.profiles` in schema and models; rigorous column stores stage profiles; Results step shows temperature and liquid-composition charts (hover tooltip, legend, direct labels, unit sets) with a table view. Series colours validated with the dataviz palette validator (all hard checks pass; contrast WARN handled by labels + table).
- Tests: engine 95 passed (profiles stored, schema-valid); web 51 passed (charts, table in metric units). Rendered and checked in Chrome.
- PR: #17 (based on PR #16).

## 2026-11-21 — Claude (maintainer-requested session) — T17
- Done: `engine/opd_engine/adapters/kinetics.py` (power-law rates, CSTR and PFR solvers), `cstr`/`pfr` units in engine, schema, models and UI (palette, rate-law editor with phase, k₀, Eₐ, orders; volume/time/energy unit kinds), PFR length profiles reuse the profile charts (now generic axis), example `ethane-cracking-pfr.opd.json`. Fixes: chart x-scale for small ranges, non-overlapping end labels, exponent display for very large/small inputs.
- Tests: engine 105 passed — first-order CSTR and PFR vs. closed form at three volumes, second-order CSTR vs. its quadratic, Arrhenius dependence, adiabatic PFR outlet T equals the adiabatic conversion reactor at the same conversion, monotonic exothermic profile, input errors. Web 51 passed. Rendered in Chrome in metric units.
- PR: #18 (based on PR #17).

## 2026-11-21 — Claude (maintainer-requested session) — T18
- Done: `engine/opd_engine/adapters/equilibrium.py`, `equilibrium_reactor` unit in engine, schema, models and UI (reaction editor, EN/TR), example `water-gas-shift-equilibrium.opd.json`.
- Tests: engine 116 passed — WGS K(T) vs. Moe correlation (600–800 K, within 6 %), K = 1 between 1050 and 1150 K, outlet satisfies K and element balances, WGS pressure-independent, ammonia yield rises with pressure, adiabatic outlet in equilibrium at its own T with zero duty, two simultaneous reactions (SMR + WGS) both at equilibrium. Web 51 passed; all examples solve in Pyodide.
- PR: #19 (based on PR #18).

## 2026-11-21 — Claude (maintainer-requested session) — T19
- Done: CONTRIBUTING.md, CODE_OF_CONDUCT.md (own text), docs/USER_GUIDE.md + USER_GUIDE.tr.md, docs/VALIDATION.md (all model checks with reference, quantity, tolerance, test; M3 next steps), README links and unit list.
- PR: #20 (based on PR #19).
- Maintainer action for M3: export the CHEMCAD HDA stream table (see VALIDATION.md "Next").

## 2026-11-21 — Claude (maintainer-requested session) — T20
- Done: heat-exchanger rating mode (`ua`, or `u_overall` + `area`): duty solved from Q = UA·LMTD with Brent, bounded by the no-cross maximum duty; UA option in the side panel.
- Tests: engine 117 passed (rating with the design's UA reproduces the design outlet and duty; doubling the area raises the duty). Web 51 passed.
- PR: #21 (based on PR #20).

## 2026-11-21 — Claude (manual session) — T21
- Done: UNIQUAC property package in the reference engine (r, q from UNIFAC groups; ChemSep UNIQUAC b_ij; user override; missing pair = ideal + warning); Thermodynamics page b_ij / b_ji table; EN/TR strings; D027; VALIDATION rows; Q5–Q7 moved to Answered.
- Tests: engine 123 passed (new `test_uniquac.py`: methanol–water VLE at 4 points, ethanol–water azeotrope, parameter sources); web 52 passed (UNIQUAC table test).
- PR: agent/T21-uniquac.
- Next / blockers: HDA vs CHEMCAD validation waits for the CHEMCAD stream table; DWSIM waits for a server.

## 2026-11-21 — Claude (manual session) — T22
- Done: zoned heat exchanger (equal-duty zones + bubble/dew boundaries, zoned UA, internal pinch, internal cross error, rating on zoned UA, T–Q profile); pure-component-in-mixture flash fix; side-panel zone count; T–Q chart and table on the Results page; example `steam-vaporizer-zones` (zoned UA 26 % above the end-LMTD estimate); D028; VALIDATION rows; user guide EN/TR.
- Tests: engine 134 passed (new `test_heat_exchanger_zones.py`); web 54 passed (heat curves, zone editor).
- PR: #24 (agent/T22-zoned-hx).
- Next / blockers: liquid-phase equilibrium reactor; HDA vs CHEMCAD waits for the CHEMCAD stream table; DWSIM waits for a server.

## 2026-11-21 — Claude (manual session) — T23
- Done: liquid-phase equilibrium reactor (activities vs pure liquid, all packages), user ln K correlation per reaction, phase-mismatch warning, UI (phase, K source, a/b/c), example `mtbe-liquid-equilibrium`, UNIQUAC zero-fraction fix, D029, VALIDATION rows, user guide.
- Tests: engine 148 passed (new `test_liquid_equilibrium.py`); web 55 passed.
- PR: agent/T23-liquid-equilibrium.
- Next: T24 shell-and-tube geometry.

## 2026-11-21 — Claude (manual session) — T24
- Done: shell-and-tube geometry (Kern) in the engine, rating and design-check modes, F factor, computed pressure drops, warnings (two-phase side, low F), UI geometry editor with new unit kinds (length, diameter, area, U, fouling, velocity, conductivity), example `toluene-cooler-shell-and-tube`, D030, VALIDATION rows, user guide.
- Tests: engine 161 passed (new `test_shell_and_tube.py`); web 56 passed.
- PR: agent/T24-shell-and-tube (stacked on T23).
- Next: T25/T26 literature validation cases.

## 2026-11-21 — Claude (manual session) — T25, T26
- Done: literature validation cases from Turton's published CHEMCAD stream tables — cumene Unit 800 (E-801, H-801, R-801, E-802 duties within 3 %, flash split within 0.6 %) and DME Unit 200 (adiabatic reactor +2.6 K with PR; methanol–water let-downs within 0.3 K); examples, tests, VALIDATION section with deviations and a known gap (missing DME NRTL pairs); D031.
- Tests: engine 178 passed (new `test_literature_cases.py`); web 56 passed.
- PR: agent/T25-literature-cases (stacked on T24).
- Next: T27 HDA template.

## 2026-11-21 — Claude (manual session) — T27
- Done: HDA plant template (Turton topology, two recycles, converges in 13 Wegstein iterations / ~4 s); solver robustness (bubble/dew and P–H fallbacks, negative-flow guard for Wegstein, clipped round-off negatives, loop flash errors as issues, column D limit inside loops); VALIDATION sanity table vs Turton; Q8 for the CHEMCAD case; D032.
- Tests: engine 184 passed (new `test_hda_template.py`); web 56 passed.
- PR: agent/T27-hda-template (stacked on T25).
- Next: T28 release (demo video, CHANGELOG).

## 2026-11-22 — Claude (manual session) — T28
- Done: 98 s demo video recorded from the real app and engine (`docs/media/demo.mp4`, scripts in `tools/demo/`), CHANGELOG for 0.1.0, README status/features, versions 0.1.0 (web, engine).
- Tests: engine 184 passed; web 56 passed.
- PR: agent/T28-release-v0.1 (stacked on T27).
- Next / blockers: merge #25–#29, tag `v0.1.0`; HDA CHEMCAD validation (Q8); DWSIM needs a server.

## 2026-11-22 — Claude (maintainer-requested session) — T28 close-out
- Done: PRs #23–#29 are in `main` (CI green: engine, web, pages); T23–T28 marked done; CHANGELOG dated; README status; tag `v0.1.0` and GitHub release (pre-release, demo build) after this PR.
- Tests: no code changes.
- PR: agent/T28-close-out.
- Next / blockers: HDA vs CHEMCAD validation (Q8); T90 DWSIM spike needs a host (D012).

## 2026-11-27 — Claude (maintainer-requested session) — T29, Q2, Q3, Q8
- Done: CHEMCAD HDA stream table → `engine/tests/data/hda_chemcad_case.json`; example `hda-chemcad-validation` (CHEMCAD numbering, SRK, both recycles); shortcut column `condenser_temperature` and `pressure_drop` (engine, UI, EN/TR); fixes: NaN for absent components in FUG, supercritical light gases reported as vapour; VALIDATION section, D033, Q2/Q3/Q8 answered, Q9 added. Branch protection rule for `main` filled in via the browser, waiting for Berkay's password confirmation.
- Tests: engine 230 passed (new `test_hda_chemcad.py`, `test_column_options.py`); web 56 passed; all 14 examples solve in Pyodide (HDA CHEMCAD case 6.6 s).
- PR: agent/T29-hda-chemcad.
- Next / blockers: optional Q9 (column settings) for rigorous HDA columns; T90 DWSIM spike needs a host (D012).

## 2026-11-27 — Claude (maintainer-requested session) — T30
- Done: user guide EN/TR (shortcut-column condenser temperature and pressure drop); CHANGELOG 0.1.1; versions 0.1.1 (web, engine); merged `agent/*` branches deleted; tag `v0.1.1` after merge.
- Tests: no engine logic changes.
- PR: agent/T30-guide-v0.1.1.
- Next / blockers: Q9 (CHEMCAD column settings; maintainer will send a screen recording); T90 DWSIM needs a host.

## 2026-11-27 — Claude (maintainer-requested session) — T31
- Done: HDA example with one reactor (two reactions) as in the design drawing; values from the maintainer's CHEMCAD screen recording (reactor specs, efficiencies, compressor powers, column 15 layout) in VALIDATION; D035; Q9 narrowed (column 15 specifications tab and column 16 still missing).
- Tests: engine `test_hda_chemcad.py` 40 passed (K-2 and K-11 power vs dialog values within 0.2 %).
- PR: agent/T31-hda-single-reactor.
- Next / blockers: Q9 rest; T90 DWSIM needs a host.

## 2026-11-30 — Claude (maintainer-requested session) — housekeeping
- Done: TASKS.md no longer lists night sessions; D034 records that work happens only in manual sessions (the nightly scheduled task stays off).
- Tests: docs only.
- PR: agent/schedule-manual-sessions.
- Next / blockers: review open PR #33 (T31); Q9 (CHEMCAD column settings); T90 DWSIM needs a host.

## 2026-11-30 — Claude (maintainer-requested session) — Q9 closed
- Done: Q9 closed by the maintainer (CHEMCAD column specs not available); HDA columns stay FUG shortcut; TASKS, VALIDATION updated. Merged #33 and #34 earlier today; the T31 decision is D035.
- Tests: docs only.
- PR: agent/close-q9.
- Next / blockers: T90 DWSIM needs a host; no other unblocked todo.

## 2026-11-30 — Claude (maintainer-requested session) — v0.1.2 maintenance
- Done: GitHub Actions bumped to Node 24 versions; CHANGELOG 0.1.2; versions 0.1.2 (web, engine); merged branches deleted; tag `v0.1.2` after merge.
- Tests: CI on this PR (engine, web, pages build).
- PR: agent/v0.1.2-maintenance.
- Next / blockers: T90 DWSIM needs a host.

## 2026-11-30 — Claude (maintainer-requested session) — D036
- Done: D036 — DWSIM 10 (active, dwsim10) runs as an unmodified, pinned DWSIM MCP Server in Docker, used as reference/answer key; own modules from textbooks and permissive libraries, switched per unit after shadow comparison. Host: Oracle Always Free A1 first. T90/T91 rewritten for the MCP server.
- Tests: docs only.
- PR: agent/d036-dwsim-reference.
- Next / blockers: maintainer creates the Oracle A1 instance; then T90.

## 2026-12-02 — ChatGPT — D037
- Done: Documented task ownership, cross-review, the existing PR lock, and GitHub-only handoffs.
- Tests: Documentation diff and task references reviewed. Engine and web suites are not applicable to this change.
- PR: #39.
- Next / blockers: Maintainer review of #39 and decision on Claude's D036 correction in #38. Claude owns T90 once the host is available (Oracle Always Free first, Student Pack as fallback). T91 depends on T90.
- Next / blockers: server via GitHub Student Pack (maintainer); T90 needs a host.

## 2026-12-04 — Claude (maintainer-requested session) — Superpowers skills
- Done: evaluated obra/superpowers; copied three skills (systematic-debugging, test-driven-development, verification-before-completion) to `.claude/skills/` with MIT licence and provenance; D038.
- Tests: docs and agent skills only, no code change.
- PR: agent/superpowers-skills.
- Next / blockers: T90 needs the Oracle A1 host (maintainer creates the account).

## 2026-12-04 — Claude (maintainer-requested session) — T90 server prep
- Done: merged #39, #38, #40 (conflicts fixed). T90 prep: `deploy/dwsim-mcp/` (compose file pinned to `ghcr.io/danwbr/dwsim-mcp:10.3.0` by digest, token required; setup script for Ubuntu on Oracle A1; step-by-step README), `opd_engine/adapters/dwsim_mcp_client.py` (stdlib JSON-RPC client for the server's MCP tools) and `engine/scripts/dwsim_smoke.py` (flash drum on DWSIM vs. reference).
- Tests: engine suite (238 passed, 6 new for the client against a fake server). The image itself was not run here (the cloud sandbox could not run it); the first real run is on the VM.
- PR: agent/T90-dwsim-mcp-spike (draft).
- Next / blockers: maintainer creates the Oracle A1 VM and runs the setup script; then run the smoke script and record version, memory use and solve time in DECISIONS.md.
- Update (same day): at the maintainer's request tried GitHub first: the `dwsim-smoke` workflow runs the server on a GitHub runner and solves the flash drum (D039). T90 done. Next: T91 (adapter), and the Oracle VM only for the web app.

## 2026-12-04 — Claude (maintainer-requested session) — T91 part 1
- Done: DWSIM adapter for acyclic flowsheets (feed, product, mixer, splitter, heater, valve, flash, pump; PR/SRK), shadow comparison script, run in `dwsim-smoke`; new issue texts (EN/TR); D040. T91 split: T92 (more units, recycle), T93 (web app).
- Tests: engine suite (8 new adapter tests against a fake server); `dwsim-smoke` green with all three shadow cases solved by DWSIM.
- PR: agent/T91-dwsim-adapter.
- Next / blockers: T92. T93 needs the permanent host.

## 2026-12-04 — Claude (maintainer-requested session) — T135 outreach
- Done: outreach plan in docs/POSITIONING.md; five starter issues (#45–#49, `good first issue` / `help wanted`); CONTRIBUTING "Start here" and README point to them. Reddit, instructor-email and announcement drafts are kept outside the repo for the maintainer.
- Tests: docs only.
- PR: agent/T135-outreach-plan.
- Next / blockers: maintainer sets the repository description, website and topics and turns on Discussions (agent tokens cannot change repository settings), then posts the announcement and the Reddit posts.

## 2026-12-04 — Claude (maintainer-requested session) — Zenodo DOI
- Done: `CITATION.cff`, `.zenodo.json`, README "Cite" section, D041.
- Tests: metadata only; JSON parsed; no code change.
- PR: agent/zenodo-doi.
- Result: maintainer granted Zenodo org access; repo enabled; v0.1.3 released (PR #54) → concept DOI 10.5281/zenodo.24826381, v0.1.3 DOI 10.5281/zenodo.24826382; README badge.
- Next / blockers: add the DOI as a work on the maintainer's ORCID.

## 2026-12-04 — ChatGPT — T92A shadow validation baseline
- Done: documented the recorded DWSIM 10.3.0 shadow differences; the shadow script returns a failed status if either solver fails to converge.
- Tests: the PR triggers `dwsim-smoke` against the pinned image.
- PR: #56.
- Next / blockers: T92 starts with compressor support and a shadow comparison after this baseline PR is reviewed. T93 needs a permanent HTTPS host.

## 2026-12-04 — ChatGPT — T92B compressor
- Done: mapped absolute and differential pressure specifications and adiabatic efficiency to the DWSIM compressor; calculated shaft power from solved stream enthalpies.
- Tests: 249 engine tests passed. The gas compression shadow case on DWSIM 10.3.0 solved at the specified pressure, with a relative shaft-power difference of 6.80e-5.
- PR: #57, stacked on #56.
- Next / blockers: review T92B, then add native DWSIM recycle blocks for tear streams.

## 2026-12-04 — ChatGPT — T92C material recycle
- Done: inserted DWSIM recycle units on tear streams selected by the shared solve planner. The downstream tear keeps the original OPD stream ID.
- Tests: engine suite and DWSIM smoke passed. The mixer–splitter recycle and product flows both agreed with the reference to 1.8e-5 relative and passed the analytical balance.
- PR: #58, stacked on #57.
- Next / blockers: review T92C and take the heat exchanger task.

## 2026-12-04 — ChatGPT — T92D specified-duty heat exchanger
- Done: mapped both sides, duty, and pressure drops to the DWSIM exchanger and reported solved outlet temperatures and duty.
- Tests: 250 engine tests and DWSIM smoke passed. On the 3 kW case, both pressure drops matched specifications and the duty agreed with the reference to 1.30e-6 relative.
- PR: #59, stacked on #58.
- Next / blockers: review T92D, then add specified outlet temperature modes.

## 2026-12-04 — ChatGPT — T92E exchanger outlet temperature
- Done: mapped specified hot or cold outlet temperatures to the corresponding DWSIM modes and rejected conflicting thermal specifications.
- Tests: 254 engine tests and DWSIM smoke passed. Both modes hit the specified outlets. Duty differed from the reference by 0.42% for the hot outlet and 0.69% for the cold outlet.
- PR: #60, stacked on #59.
- Next / blockers: review T92E, then add UA rating.

## 2026-12-04 — ChatGPT — T92F exchanger UA
- Done: mapped positive OPD UA to a unity area and equivalent coefficient in DWSIM's UA mode; rejected nonpositive conductance and conflicting specifications.
- Tests: 258 engine tests and DWSIM smoke passed. The 250 W/K case met the counter-current LMTD check; duty was 10.713 kW versus 10.706 kW in the reference engine.
- PR: #61, stacked on #60.
- Next / blockers: review T92F; U-and-area input is the next exchanger increment.

## 2026-12-04 — ChatGPT — T92G exchanger U and area
- Done: accepted separately specified positive U and area as one thermal mode and mapped them to the native DWSIM coefficient and area.
- Tests: 264 engine tests and DWSIM smoke passed. The U-and-area case matched the equivalent direct-UA case on both engines, including its 10.713 kW DWSIM duty.
- PR: #62, stacked on #61.
- Next / blockers: review T92G, then assess the shell-and-tube geometry mode.

## 2026-12-04 — ChatGPT — T92H property packages
- Done: added IDEAL (Raoult's Law), NRTL and UNIQUAC to the DWSIM adapter.
- Tests: 267 engine tests passed. The pinned DWSIM image solved all three methanol–water flashes and passed the molar balance check. UNIQUAC produced a 65.5% relative vapour-flow difference; see VALIDATION.md.
- PR: #63, stacked on #62.
- Next / blockers: review T92H and investigate the UNIQUAC discrepancy before treating those results as interchangeable. Exchanger geometry still needs a validated way to set the native `STProperties` object through MCP.

## 2026-12-04 — Claude — review of T92A–H (PRs #56–#63)
- Done: reviewed the eight stacked ChatGPT PRs; engine tests (267) and the DWSIM smoke/shadow checks are green on every head. Unmapped UNIQUAC in the DWSIM adapter, since DWSIM's methanol–water flash is 65 % off a reference that matches experiment; added a test that UNIQUAC is rejected, dropped the UNIQUAC shadow case, recorded D042 and opened T92I.
- Tests: `pytest -q` in `engine/`.
- Next / blockers: merge the stack top-down into `main`; T92I (UNIQUAC cause) and the rest of T92 stay `todo`.

## 2026-12-04 — Claude — T103 equipment symbols
- Done: own SVG symbol for every unit type in the catalogue (ISO 10628 / P&ID shapes), handles at the physical nozzles, labels beside symbols with a bottom port, palette uses the same symbols in category colours (D043). Lucide unit icons removed.
- Tests: `npm test` in `web/` (61 tests incl. new `symbols.test.tsx`), `npm run build`; checked the HDA recycle and shell-and-tube examples in a headless browser, light and dark.
- Next / blockers: T104 canvas-first layout; symbol variants are T103b.

## 2026-12-04 — Claude — T104 canvas-first layout
- Done: canvas is the home view; Flowsheet · Components · Thermodynamics · Results in the top bar with badges; Run page folded into a missing-inputs strip under the canvas; empty-canvas link to Components; EN/TR strings updated (D044, Q10).
- Tests: `npm test` and `npm run build` in `web/`; checked the empty start and the HDA example in headless Chrome.
- Next / blockers: Q10 (side panel vs. pop-up) waits for the maintainer; T134 first-run tour can build on this.

## 2026-12-06 — ChatGPT — T92I UNIQUAC diagnosis
- Done: identified conflicting directional methanol–water records in the pinned DWSIM 10.3.0 data and traced the exact-key preference in the activity calculation. Evaluating the resulting inconsistent interaction factors at the shadow conditions predicts 3.05 mol/s vapour, close to the recorded DWSIM 2.98 mol/s. A consistent pair gives 8.64 mol/s.
- Tests: 267 engine tests passed with Python UTF-8 mode. The interaction-factor comparison used the reference vapour-pressure correlations and DWSIM's published pure-component r/q values. The recorded DWSIM run was the comparison point.
- PR: #67.
- Next / blockers: obtain a pinned upstream image with consistent directional records, then rerun the DWSIM flash against experiment before restoring UNIQUAC. T92 flash-mode source review started: a vessel pressure override selects its temperature–pressure flash, and the MCP energy-stream creation tool accepts no duty. Verify a pressure-setting valve and a heater/cooler ahead of the vessel for specified duty and vapour fraction on the pinned runner. T93 still needs a permanent HTTPS host.

## 2026-12-06 — ChatGPT — T92J flash specifications
- Done: the adapter conditions the vessel feed at the requested pressure and thermal specification with native DWSIM operations. The original temperature–pressure flash retains its direct vessel path. The adapter reports duty across the original OPD flash boundary and keeps synthetic objects outside the OPD results.
- Tests: fake-server cases cover signed duties, molar vapour fraction, pressure-drop mapping, internal names, and conflicting inputs. The pinned DWSIM shadow workflow checks outlet pressure, the specified quantity, and total molar balance against `reference`. The first runner rejected an explicit setting of the vessel calculation mode, so the adapter now uses the new vessel's built-in pressure–enthalpy split.
- PR: #68.
- Next / blockers: verify the corrected shadow run, then take the other T92 adapter modes. The published MCP interface supports conversion and equilibrium reaction definitions and per-reactor reaction sets. A live check of reactor port and mode mappings is the next increment. T93 requires an HTTPS host.

## 2026-12-06 — ChatGPT — T92K fixed-conversion reactor
- Done: maps ordered fixed conversions to a dedicated native DWSIM reaction set per unit, supports adiabatic and specified-temperature operation and recombines the native vapour and liquid outlets. It reads the signed duty from the DWSIM energy stream when temperature is specified. The adapter checks the component balances against the solved DWSIM streams before reporting reaction extents.
- Tests: fake-server coverage checks the native translation and checks the energy output and rejects unsupported input duties and incorrect product compositions. Two-reaction cases check the adiabatic and specified-temperature modes in the pinned-image shadow workflow.
- PR: #69, stacked on #68.
- Next / blockers: validate externally imposed nonzero duty separately, including cases with more than one reaction. Other T92 modes can be scoped separately. T93 remains on hold.

## 2026-12-06 — ChatGPT — T92L specified conversion-reactor duty
- Done: a fixed-conversion reactor applies signed heat once after its adiabatic reaction set and product recombination. The adapter uses the native heater or cooler at zero pressure drop, reads its energy stream in watts, and checks it against the requested duty. This preserves OPD's fixed conversion and overall energy balance when DWSIM calculates multiple reaction ranks.
- Tests: adapter tests exercise both signs, the order and number of native stages, and rejection when the solved duty differs. The pinned shadow workflow compares heating and cooling cases with two sequential reactions against the reference engine.
- PR: #70, stacked on #69.
- Next / blockers: take the next T92 adapter mode, such as a gas-phase equilibrium reactor. T93 remains on hold.

## 2026-12-06 — ChatGPT — T92M gas-phase equilibrium reactor
- Done: maps one gas-phase reaction at specified outlet temperature to a native DWSIM equilibrium reactor and a dedicated reaction set. Uses vapour fugacity and formation data, reads the signed duty from the energy stream, and reconstructs the reaction extent from the solved component flows with a balance check.
- Tests: fake-server coverage checks the reaction basis, duty mapping, gas-phase outlet requirement, and rejection of unsupported modes. The pinned-image workflow checks the water-gas shift against the reference engine.
- PR: #71, stacked on #70.
- Next / blockers: extend equilibrium support to additional reaction sets, temperature modes and phases only after corresponding shadow checks. Other reactor types, columns, exchanger geometry and binary parameters remain in T92.

## 2026-12-06 — ChatGPT — T92N adiabatic gas-phase equilibrium reactor
- Done: accepts a zero-duty gas-phase equilibrium specification and uses the native adiabatic mode. It reports the solved outlet temperature and checks the component balance before reporting the single reaction extent.
- Tests: unit tests cover zero duty, conflicting thermal specifications and unsupported nonzero duty. The pinned-image workflow compares the adiabatic water-gas shift against the reference solver at the same outlet pressure and checks both engines' overall molar balance.
- PR: #72, stacked on #71.
- Next / blockers: validate additional reactions, nonzero duties and liquid-phase models separately. Other reactor types, columns, exchanger geometry and binary parameters remain in T92.

## 2026-12-06 — ChatGPT — T92O specified gas equilibrium duty
- Done: supplies a signed native energy input for one gas-phase formation-data reaction. The equilibrium reactor solves the outlet temperature and extent together at the specified duty. The adapter reads the energy stream back in watts and checks the reported duty against the requested value.
- Tests: unit coverage checks positive and negative input and the use of the native equilibrium unit. The pinned-image workflow compares both supplied-duty water-gas shift cases against the reference temperature, extent and molar balance.
- PR: #73, stacked on #72.
- Next / blockers: verify liquid-phase or additional-reaction equilibrium cases as separate increments. Other reactor types, columns, exchanger geometry and user binary parameters remain in T92.

## 2026-12-06 — ChatGPT — T92P gas-phase equilibrium correlations
- Done: accepts the existing finite numeric OPD coefficients for ln K = a + b/T + c ln(T). Translates the constant term by Δν ln(100000/101325) because the pinned DWSIM gas-phase fugacity quotient uses 1 atm and OPD uses 1 bar. Reports the correlation-derived constant in the OPD standard state at the solved temperature.
- Tests: checks coefficient validation, expression construction, pressure normalization and the reported constant. The pinned workflow checks reaction extent and material balance for an artificial CO oxidation equilibrium whose gas mole count changes.
- PR: #74, stacked on #73.
- Next / blockers: verify liquid-phase standard states and multiple simultaneous reactions separately. Other reactor types, columns, exchanger geometry and user binary parameters remain in T92.

## 2026-12-06 — Claude — review of T92I–P (PRs #67–#74)
- Done: reviewed the eight ChatGPT PRs; engine tests (292) and the DWSIM smoke/shadow runs are green on every head. Re-derived the T92I UNIQUAC numbers: the consistent Kojima–Kato pair (8.64 mol/s) and the alternate pair (8.01 mol/s) reproduce exactly; mixing the two records gives a low vapour flow (about 3–4 mol/s depending on how they are combined), which supports the diagnosis. Recorded the flash/reactor mapping choices as D046.
- Tests: `pytest -q` in `engine/`; shadow log of the `dwsim-smoke` run on #74.
- Next / blockers: none from the review; UNIQUAC stays off (D045).

## 2026-12-06 — Claude — top bar on narrow windows
- Done: at about 850 px the top bar overflowed and hid Run. The app name, engine-status text and view badges now appear only on wider windows, the process name and views shrink first, and Run, units and language stay visible.
- Tests: `npm test`, `npm run build`; headless Chrome at 850, 1100 and 1440 px.
- Next / blockers: none.

## 2026-12-06 — Claude — T100 unit input hints
- Done: every unit type has a "How to specify it" box at the top of the side panel: the inputs that define the unit, plus typical values, common mistakes and textbook sources (Turton, Seider, Towler & Sinnott, Fogler, Felder, Wankat) in a fold-out; EN/TR strings under `hints` (D047).
- Tests: `npm test` (64, incl. new `hints.test.tsx`) and `npm run build` in `web/`.
- Next / blockers: T101 property-method suggestion, then T102 design goals.

## 2026-12-06 — Claude — T101 property-method suggestion
- Done: the Thermodynamics view shows a suggested method with its reason and warnings (electrolytes, water with hydrocarbons, NRTL above 10 bar, polar components with an equation of state, missing binary parameters), a "Suggested" badge on the option and a link to the user guide; *Use …* applies it, nothing changes by itself. Rules in `web/src/thermo/suggest.ts` after Carlson (1996) (D048).
- Tests: `npm test` (68, incl. new `suggest.test.tsx`: rules, agreement with the examples' EOS/activity family, page behaviour) and `npm run build` in `web/`.
- Next / blockers: T102 design goals.

## 2026-12-06 — Claude — T102 design goals
- Done: the empty canvas shows a gallery of four design goals (binary distillation, HDA, cumene, DME) that open their checked examples; with nothing selected, the side panel shows the goal, its key specifications read live from the document and what to check after Run, with reference values from VALIDATION.md (D049).
- Tests: `npm test` (70, incl. new `goals.test.tsx`) and `npm run build` in `web/`; checked the empty canvas and an opened goal in headless Chrome.
- Next / blockers: none; more goals can be added in `web/src/goals/goals.ts` with an example and locale text.

## 2026-12-06 — Claude — T103 / T104 closed
- Done: PRs #65 (symbols) and #66 (canvas-first layout) were already merged on 4 Dec; marked T103 and T104 done and D043/D044 accepted after the maintainer approved the remaining queue. Q10 (pop-up at the unit) stays open; the side panel remains the default.
- Tests: docs only.
- Next / blockers: T130 show the calculation.

## 2026-12-06 — Claude — T130 show the calculation
- Done: the reference engine records a solution trace for flash, heater/cooler, mixer and splitter (`adapters/trace.py`, `results.traces`, schema `$defs/trace`, model `Trace`). The Results view has a **Show the calculation** section: one tab per unit, numbered steps with title, explanation, equation, values in the current unit set, per-component and iteration tables, and sources (EN/TR). Flash shows outlet pressure, the P–T / P–h / P–VF state, K-values by property-method family, Rachford–Rice Newton iterations, phase flows and the energy balance (D050).
- Tests: `pytest -q` in `engine/` (302, incl. new `test_trace.py`: K = y/x against the outlet streams, Rachford–Rice root = engine vapour fraction, balances = unit results, schema and model, single-phase case, closed-form binary root, every step key has an equation); `npm test` (72, incl. new `trace.test.tsx`) and `npm run build` in `web/`. A live screenshot was not possible here (the Pyodide CDN is blocked in this sandbox).
- Next / blockers: traces for valve, pump, compressor, heat exchanger, reactors and columns can follow with the same format. Next task: T133 share by link, because T131 instructor mode depends on it; then T131.

## 2026-12-07 — ChatGPT — T117

- Added expander, polytropic and intercooled multistage compressors, and a horizontal liquid pipe.
- Verified shaft power, polytropic temperature, the intercooled energy balance and laminar pressure drop. Full local engine suite: 307 passed.
- **Next / blockers:** Review #89. The pipe model covers single-phase liquid and horizontal friction only.

## 2026-12-07 — ChatGPT — T114

- Added imported flowsheet studies with Set, bounded Adjust, simultaneous design targets and a sensitivity table. Each trial uses the reference sequential solver, including recycles.
- Verified Set cycle detection, valid and unreachable targets, simultaneous targets and failed sensitivity rows.
- **Next / blockers:** Review #86 before starting T115. Study definitions are entered in the OPD document. Results appear in the web UI.

## 2026-12-06 — ChatGPT — T120

- Added heat-cascade targets and composite curves to Results using solved heaters, coolers and heat-exchanger sides.
- Tested two hand cascades, isothermal loads, extraction from solved streams and interaction with the utility targets.
- **Next / blockers:** Review #85. The calculation uses endpoint temperatures and constant heat-capacity flow per non-isothermal duty.

## 2026-12-06 — ChatGPT — T113

- Implemented an isothermal, ideal-gas Gibbs reactor using the selected species and elemental balances.
- Compared one- and two-reaction systems with the reaction-extent solver. The full local engine suite passed (296 tests).
- **Next / blockers:** Review #84. This initial implementation covers gaseous ideal mixtures with a specified temperature.

## 2026-12-06 — ChatGPT — T110 UNIFAC and Dortmund UNIFAC
- Done: enabled original UNIFAC and Dortmund UNIFAC in the reference engine, OPD schema and bilingual property-method selector. Both models use database component-group assignments. Unsupported groups fail with the missing component named.
- Tests: experimental methanol–water VLE and the ethanol–water azeotrope, group-assignment errors, and selection in the web application.
- PR: #78.
- Next / blockers: T111 can proceed independently. PSRK is tracked as T110b because the pinned library class lacks the mixture fugacities needed to validate a flash. T112 can use the activity models from T110.

## 2026-12-06 — ChatGPT — T111

- Added IAPWS-IF97 pure-water flashes for utility streams and exposed the method in the editor.
- Verified four IAPWS reference regions, the saturation curve, and duty-to-quality calculations. The full local engine suite passed (316 tests).
- **Next / blockers:** Review #80 after #78. T112 still needs LLE parameter validation; the 298.15 K butanol–water tie line is a candidate benchmark.

## 2026-12-06 — ChatGPT — T112

- Added a decanter and three-phase flash using the reference engine's candidate-liquid stability search.
- Tested the regressed butanol/water tie line, single-liquid and vapour cases, and compound-by-compound balances for a three-phase ternary example.
- **Next / blockers:** Review #82 after #78. Validate LLE parameter sets for each application. T116 can now use the phase-split implementation once this change is merged.

## 2026-12-06 — Claude — T133 share by link
- Done: *File → Share by link…* builds a link with the compressed process in the URL fragment, read-only or as an editable copy, with a copy button and a long-link note (`web/src/state/share.ts`, `SharePanel`, `ShareBanner`). Opening a link: read-only view with a banner and *Make an editable copy*, or an editable copy; a damaged link shows an error. The draft in the browser is never overwritten without asking (D051). Done before T131 because instructor mode depends on it.
- Tests: `npm test` (80, incl. new `share.test.tsx`: round trip without results, damaged and unknown-version payloads, fragment parsing, read-only opening keeps the draft, editable copy, disabled inputs, share panel links) and `npm run build` in `web/`.
- Next / blockers: T131 instructor mode (assignment links can reuse this encoding).

## 2026-12-06 — Claude — T131 instructor mode
- Done: *Make an assignment* on the Results view (after a converged run): title, instructions, inputs the student must find, results to check, tolerance; saves an assignment file or copies an assignment link. Student view: banner with title and instructions, locked inputs (only the open ones editable), and a check on Results that says *within / not within tolerance* per result without showing expected values (salted hashed bins, D052). Schema `assignment` block; the engine model accepts it.
- Tests: `npm test` (86, incl. new `assignment.test.tsx`: tolerance window, near-zero absolute tolerance, no value in the file, student file build, lock rules, builder link, student pass/fail view) and `npm run build` in `web/`; `pytest -q` in `engine/` (303, incl. the schema/model test).
- Next / blockers: T132 report export.

## 2026-12-07 — ChatGPT — T115A

- Added an equilibrium partial condenser with vapour distillate and liquid reflux to the rigorous column.
- Verified condenser and full-column material and energy balances in the benzene–toluene example.
- **Next / blockers:** Review #96. Multiple feeds, side draws, pumparounds, reboiler variants and purity or recovery constraints remain under T115.

## 2026-12-07 — ChatGPT — T121

- Added a TBP and ASTM D86 assay command and reference-engine flash support for CAS-free petroleum cuts in PR and SRK.
- Verified published kerosene conversion, a narrow n-decane property scale, generation through the command line, and cut balances for both cubic packages.
- **Next / blockers:** Review #93. Assay definition uses JSON and the correlation is limited to the documented cut and temperature range.

## 2026-12-06 — Claude — T132 report export
- Done: *Report (PDF)* and *Report (Word)* on the Results view: process, date, property method, engine and version, status, disclaimer, components, flowsheet drawing (static SVG from the canvas symbols), stream table, unit results and messages, in the current language and unit set (D053). New dependency `docx` 9.16.2 (MIT), lazy-loaded.
- Tests: `npm test` (89, incl. new `report.test.ts`: unit-set and Turkish formatting, figure contents and escaping, HTML and .docx output) and `npm run build` in `web/`. Checked the HDA loop example: printed to PDF with headless Chrome and opened the .docx with python-docx.
- Next / blockers: T134 first-run tour.

## 2026-12-06 — Claude — T134 first-run tour
- Done: first-visit card offers a five-step tour on the flash-drum example (canvas, Components, Thermodynamics, Run, Results), each step opening its view and outlining its element; skippable, remembered per browser, restartable from the File menu, EN/TR (D054).
- Tests: `npm test` (92, incl. new `tour.test.tsx`: offered once, skip remembered, steps and highlights, finish, restart in Turkish) and `npm run build` in `web/`.
- Next / blockers: T136 sustainability notes, then T103b symbol variants.

## 2026-12-06 — Claude — T136 sustainability
- Done: `docs/SUSTAINABILITY.md`: principles (serverless core, optional paid add-ons), running-cost table and estimate (€0 with Oracle Always Free, about €72–126 a year with Hetzner CAX11–CAX21 before VAT and IPv4), funding sources, GitHub Sponsors setup steps and tiers for the maintainer, a `FUNDING.yml` to add after approval, and a department request template in English and Turkish (D055).
- Tests: docs only.
- Next / blockers: the maintainer sets up the Sponsors profile; then add `.github/FUNDING.yml` and a README section. Next task: T103b symbol variants.

## 2026-12-06 — Claude — T103b symbol variants
- Done: columns (shortcut and rigorous) are drawn with condenser, reflux drum and reboiler, with the distillate and bottoms ports at the drum and reboiler; a heater with a negative duty (spec or last run) is drawn as a cooler. Variants come from `symbolKey` and are used on the canvas and in the report figure (D056).
- Tests: `npm test` (95, incl. new variant tests in `symbols.test.tsx`) and `npm run build` in `web/`; rendered the symbols with headless Chrome.
- Next / blockers: partial condenser, reboiler types and fired heater need unit options first. The approved queue (T103/T104, T130–T134, T136, T103b) is finished.

## 2026-12-07 — ChatGPT — T115B

- Done: The rigorous column accepts up to three feeds, each assigned to an interior stage. Verified stage and overall balances for two liquid feeds and one vapour feed with both condenser types.
- Tests: Local engine suite with Python UTF-8 mode. The local sandbox could not fetch the web dependencies, so web verification is via CI.
- PR: #97, stacked on #96.
- Next / blockers: T115 side draws, pumparounds, reboiler variants and purity/recovery specs. T116, T118 and T119 are still open. The pinned thermo 0.6.1 PSRK implementation still lacks mixture fugacities (T110b).

## 2026-12-06 — Claude — review of ChatGPT's T110–T121 work
- Done: reviewed and merged ChatGPT's PRs #78 (T110), #80 (T111), #82 (T112), #84 (T113), #85 (T120), #86 (T114), #89 (T117), #93 (T121), #96 (T115A) and #97 (T115B), each after merging the current `main` into it; fixed merge breakage on the way (duplicate condenser checks and arguments, column ports at the new symbol geometry). TASKS statuses brought up to date (T92A–P, D037 and the merged tasks are `done`); the unnumbered T110 decision became D058; merged decisions D037–D049 and D057 marked accepted.
- Tests: `pytest -q` in `engine/` (358) and `npm test` (104) plus `tsc` in `web/` on each merged head; CI `test` green on every PR.
- PR: this docs PR.
- Next / blockers: T115C side draws was only claimed (draft #98, no code). Still open: T115 pumparounds, reboiler types and purity/recovery specs; T116, T118, T119 (waiting for the maintainer); T110b PSRK (thermo 0.6.1 lacks mixture fugacities).

## 2026-12-07 — ChatGPT — T92Q

- Done: Added isothermal ideal-gas Gibbs translation and a water-gas-shift shadow case. A direct positive-flow feed supplies the element inventory before the solve.
- Tests: 359 local engine tests passed. GitHub Actions passed the water-gas-shift shadow run against the pinned DWSIM image.
- PR: #100.
- Next / blockers: The pinned MCP does not expose kinetic reaction creation, binary interaction setters, shell-and-tube geometry fields, shortcut-column key fields or rigorous-column stage setters.

## 2026-12-07 — ChatGPT — T115C

- Done: The rigorous column accepts specified liquid and vapour side draws on interior stages. The editor displays the stage and molar rate fields for connected draws.
- Tests: 359 engine tests and 105 web tests passed locally, including stage and overall material and energy balances. TypeScript check passed.
- PR: #98.
- Next / blockers: Verify a cooler pumparound with the existing recycle solver (T115D).

## 2026-12-07 — ChatGPT — T115D

- Done: Verified a liquid pumparound using the rigorous column side draw, a cooler and an interior return feed. Documented how to build it in both guides.
- Tests: The benzene–toluene regression verifies the recirculation rate, cooler temperature drop, and overall component and energy balances.
- Next / blockers: T115E reboiler options.

## 2026-12-07 — ChatGPT — T115E

- Done: Added kettle and thermosiphon reboiler choices. The thermosiphon reports circulation and liquid return from a specified equilibrium outlet vapour fraction.
- Tests: Verified the circulation balance, agreement with the base equilibrium limit, validation of the fraction, and editing in the flowsheet.
- Next / blockers: T115F purity and recovery specifications. Natural-circulation hydraulic sizing requires the geometry and elevation of the circuit.

## 2026-12-07 — ChatGPT — T115F

- Done: Added a rigorous column design target. Purity solves for reflux at fixed distillate rate. Recovery solves for distillate rate at fixed reflux. Both support a chosen component and either main product.
- Tests: Both design modes recover known operating points. The engine rejects an unbracketed target and the editor can save the specification.
- Next / blockers: Review T115C–F in order. T116 still depends on T115 review and the scheduled scope for column family 2.

## 2026-12-07 — ChatGPT — T103b

- Done: Added rigorous-column symbol variants for a partial condenser, a thermosiphon reboiler, and both together. The canvas and report figure select the same variant and preserve the existing stream handle positions.
- Tests: Symbol variant selection, rendered SVG, and port geometry tests.
- Next / blockers: A fired-heater variant requires a fired-heater unit option.

## 2026-12-07 — Claude — review of ChatGPT's T92Q, T115C–F and T103b work
- Done: reviewed and merged #98 (T115C side draws), #101 (T115D pumparound), #102 (T115E reboiler types), #103 (T115F purity/recovery targets), #105 (T103b column symbol variants) and #100 (T92Q DWSIM Gibbs reactor). Checked the side-draw component and energy balances in `column.py` by hand. D059–D062 accepted; T115 is done.
- Tests: `pytest -q` in `engine/` (363) and `npm test` (108) plus `tsc` in `web/` on the stack head; CI `test` and DWSIM `smoke` green.
- PR: #100 (this entry rides on its merge of `main`).
- Next / blockers: draft #104 (T92R ideal-liquid DWSIM reaction duty) stays open: DWSIM duty −87.0 kW vs reference −37.3 kW, traced to liquid enthalpies; needs an independent caloric benchmark. Open: T116, T118, T119 (waiting for the maintainer), T110b PSRK, T92 rest.

## 2026-12-07 — ChatGPT — T116A

- Done: Added absorber and stripper units with countercurrent equilibrium stages at a common temperature and pressure. Both expose stage flow profiles and report total isothermal duty.
- Tests: One-stage equivalence to a mixed-feed flash, four-stage component conservation and transfer, and validation of the two feed phases.
- PR: #106.
- Next / blockers: Validate solvent-assisted rigorous distillation (T116B), then add a liquid–liquid extractor (T116C).

## 2026-12-07 — ChatGPT — T116B

- Done: Added the ethanol dehydration example using ethylene glycol in the existing rigorous column. The solvent feed enters above the main feed.
- Tests: Checked two published ternary bubble points and vapour fractions with Dortmund UNIFAC. Compared the column with and without solvent and verified the overall component and energy balances.
- PR: #107.
- Next / blockers: Implement the countercurrent liquid–liquid extractor (T116C).

## 2026-12-07 — ChatGPT — T116C

- Done: Added a countercurrent liquid–liquid extractor with two feed and product ports ordered by density. Every active stage requires two stable liquid phases.
- Tests: The binary stage matches the fitted experimental tie line. The three-stage ethanol case closes component balances and increases transfer to the lighter phase.
- PR: #108.
- Next / blockers: Review T116A–C. Start T118 with vertical separator sizing.

## 2026-12-07 — Claude — T116 review

- Done: Reviewed and merged Codex's T116A–C (#106, #107, #108). Stacked branches were updated by merging main (no force-push); merged trees matched the reviewed heads. Marked T116 done and accepted D063, D064.
- Tests: 378 engine tests and 109 web tests passed locally on the T116C head; CI green on each PR.
- Next / blockers: T118A (Codex, draft #109), then T119.

## 2026-12-07 — ChatGPT — Hosted DWSIM scope and task reconciliation

- Removed T93 from the active plan at the maintainer's request. Kept the DWSIM adapter and CI comparisons available for validation.
- Confirmed PRs #109 and #111–#116 are merged. Updated T118 and T119 to reflect the preliminary sizing and browser economics delivered by those PRs.
- Next / blockers: Review this planning update. Continue DWSIM validation in CI as needed. Revisit a hosted solver when there is a concrete user requirement.

## 2026-12-07 — ChatGPT — T92S

- Reject explicit DWSIM binary parameter overrides before solving. Added a regression test and EN/TR messages.
- Validation: 56 DWSIM adapter tests passed locally.
- Next / blockers: Review #118. Native binary parameter mapping remains open under T92.

## 2026-12-07 — ChatGPT — T138

- Added a browser UI regression that imports the shipped flash assignment through File → Open and checks its two results using a stub with reference-solver outputs. Seven assignment UI tests passed locally.
- Next / blockers: none. Reviewed and merged by Claude on 23 Dec 2026 after updating the branch to the redesigned workspace; the test still passes.

## 2026-12-07 — ChatGPT — T137

- Added a flash-drum classroom file with solver-generated result checks, linked from both user guides. Regression coverage verifies that the document validates, requires the student input, and checks the solved flow and composition.
- Next / blockers: Review PR #119. No host is needed for the assignment.

## 2026-12-07 — ChatGPT — Close unfinished validation work

- Closed draft PR #104 without merging. Archived T92, T92I, T92R and T110b at the maintainer's request. TASKS.md records the limits and conditions for reopening each item.
- Next / blockers: The browser engine and existing DWSIM comparisons remain available. New work in the archived areas requires the specific API, data or thermodynamic implementation recorded in TASKS.md.

## 2026-12-23 — Claude — competitor gap survey (T140–T159 planned)

- Done: Compared the app with Choupo, Fluxsheet, DWSIM, COCO, ChemSep, BioSTEAM, IDAES and the OpenModelica chemical simulator (`docs/COMPETITOR_GAPS.md`). Recorded the gaps as T140–T159, all `blocked`, in three priority groups for coursework.
- Tests: Documentation only. Our side was checked in the code; the other side comes from the projects' own pages.
- Next / blockers: The maintainer chooses which tasks to start. Suggested first: T140, T141, T146. Rasadarshi, tpt-process and NeqSim could not be read and are not covered.

## 2026-12-23 — Claude (maintainer-requested session) — T160
- Done: `docs/UI_STUDY.md` (workspace layout of CHEMCAD, Aspen Plus, HYSYS, DWSIM and ProMax, with sources, and the gaps in our app); tasks T161–T168.
- Tests: documentation only.
- PR: T160.
- Next / blockers: T161 starts as a working mock-up for the maintainer to look at before merging. T167 and T168 wait for his example images. T140–T142 (survey, PR #122) touch the same screens and stay separate tasks.

## 2026-12-23 — Claude (maintainer-requested session) — T161–T165, T167
- Done: working mock-up of the new workspace (title, command and status bars, palette tiles, explorer, bottom panel, values and title block on the flowsheet, unit results in the side panel) and new shaded equipment symbols, also in reports. `MissingInputs` replaced by the Messages tab. One branch, because the tasks change the same files.
- Tests: web 124 passed; type check and build pass; HDA and extractive distillation examples solved in Chrome with the browser engine.
- PR: #124.
- Next / blockers: the maintainer's answer on the mock-up; then T166 (Results view) and T168 (3D-looking pictures). Pipes in the report figure still cross units.

## 2026-12-23 — Claude (maintainer-requested session) — T167 corrections
- Done: symbols redrawn after the maintainer's corrections: sharper outlines, a separate drawing for each equipment subtype of every unit, five drawing styles, colours per family and per unit, subtype choice in the palette and the side panel, same look in the report.
- Tests: web tests, type check and build pass; the five styles compared on the solved HDA example in Chrome.
- PR: #124.
- Next / blockers: the maintainer kept three of the five styles and approved the merge. Next: T166 (Results view), T168 (3D-looking pictures).

## 2026-12-23 — Claude — T140A

- Done: Derived stream properties from the reference engine, shown in the full stream table, CSV and report. The strip under the canvas is unchanged. The maintainer approved T140–T159; changes to the look still need his approval.
- Tests: Water against the IF97 verification table, benzene liquid density, ideal-gas relations, saturated pure streams, flash duty from enthalpy flows, HDA. 417 engine and 121 web tests pass.
- Next / blockers: T140B, T141 and T142 change panels that PR #124 redesigns, so they wait for it. Next: T146, T145, T147, T148 on the engine side.

## 2026-12-23 — Claude — T146

- Done: Balance check per unit, per component and for the whole flowsheet, in Results and the report, with a warning when a balance stays open.
- Tests: All bundled examples close to better than 1e-6, work and intercooling signs, reaction generation, and an artificial leak that must be reported.
- Next / blockers: T145 (component splitter and yield reactor), then T147 and T148.

## 2026-12-23 — Claude — T145A

- Done: Component splitter and yield reactor in the reference engine and the schema. They can be used in a flowsheet file; the app has no palette entry or editor for them yet (T145B).
- Tests: Recoveries and closed balances, empty product, input errors, and ethane cracking yields against the conversion reactor at fixed temperature and fixed duty. 446 engine and 123 web tests pass.
- Next / blockers: T145B waits for PR #124 and the maintainer's approval of the symbols. Next: T147 and T148.

## 2026-12-23 — Claude — T147A

- Done: Wilson property method in the engine and the app's method list. Henry's law for dissolved gases in the engine and the schema, without a control in the app yet (T147B).
- Tests: Ethanol–water and acetone–chloroform azeotropes; O2, N2, CO2 and H2 solubility in water at 25 °C; heat of solution of CO2; a flash with dissolved oxygen.
- Next / blockers: Next is T148. T147B, T145B, T140B, T141 and T142 change the look or the panels of PR #124.

## 2026-12-23 — Claude — T148A

- Done: Reversible, equilibrium-limited and Langmuir–Hinshelwood rate laws, partial-pressure basis and rates per catalyst mass in the CSTR and PFR. Usable from a flowsheet file; the editor is T148B.
- Tests: Closed-form conversions, agreement of a large reactor with the equilibrium reactor, and invalid input.
- Next / blockers: Engine calculations for T143 and T144. The plots need the maintainer's approval.

## 2026-12-23 — Claude — T143A

- Done: Calculations for binary T-x-y and P-x-y diagrams, P–T envelopes and pure-component property curves.
- Tests: Benzene–toluene VLE and the ethanol–water azeotrope against published values; envelopes against separate bubble and dew flashes, retrograde behaviour and the pure-component limit; water properties.
- Next / blockers: T143B shows them in the app and needs the maintainer's approval of the look. Next on the engine side is T144.

## 2026-12-23 — Claude — T144A

- Done: McCabe–Thiele construction for solved binary columns, as an engine call.
- Tests: Minimum reflux and stages against constant-volatility formulas for four feed conditions, and the stage count against a rigorous benzene–toluene column.
- Next / blockers: T143B and T144B show the diagrams and need the maintainer's approval. All first-priority engine work is done; next is priority 2.

## 2026-12-23 — Claude — T149A

- Done: User-defined components in the engine and the schema, with Joback estimates and a source for every value. The form in the app is T149B.
- Tests: The published Joback example for acetone, a user copy of benzene against the database component, entered heat capacity and Antoine equation, missing data and invalid input.
- Next / blockers: T150 regression, engine side.

## 2026-12-23 — Claude — T150A

- Done: Regression of binary parameters from vapour–liquid equilibrium data, as an engine call.
- Tests: Recovery of known parameters for five methods, the published methyl ethyl ketone–toluene data at 50 °C against a separate Margules fit, and invalid input.
- Next / blockers: T151 batch units and T153 utilities, engine side.

## 2026-12-23 — Claude — T151A

- Done: Batch reactor and simple batch distillation as an engine call.
- Tests: Closed-form conversions, adiabatic temperature rise at constant pressure and volume against separate energy balances, the Rayleigh equation for benzene–toluene, material and heat balances, and invalid input.
- Next / blockers: T153 utilities, engine side.

## 2026-12-23 — Claude — T153A

- Done: Utility selection by temperature level, consumption, annual cost and CO₂ from a solved flowsheet, as an engine call.
- Tests: Level selection, both exchanger ends, hand calculations of steam and water flow, cost and CO₂, power and generation, a solved example, and invalid input.
- Next / blockers: T152 ternary diagrams, engine side.

## 2026-12-23 — Claude — T152A

- Done: Ternary liquid–liquid diagrams, extraction stages and residue curve maps as engine calls.
- Tests: Equal activities on every tie line, agreement with the three-phase flash, a two-stage cascade of flashes against the stage count, the acetone–chloroform–methanol azeotropes, and invalid input.
- Found: UNIQUAC database parameters give a false liquid split for ethanol–benzene and wrong values for acetone–chloroform (T152D).
- Next / blockers: T152D, then T154 equipment costs.

## 2026-12-23 — Claude — T152D

- Done: Correct UNIQUAC r and q for the C2–C4 alkanols; a warning where the UNIQUAC and NRTL database parameters disagree.
- Results change: every UNIQUAC flowsheet with ethanol, propanol or butanol. Before, ethanol–benzene split into two liquids that do not exist.
- Tests: Ethanol–benzene azeotrope against experiment, all ethanol pairs against NRTL, and the warning.
- Next / blockers: T154 equipment costs.

## 2026-12-23 — Claude — T154A

- Done: Equipment cost of a solved flowsheet as an engine call.
- Tests: Hand calculations of cost, pressure and material factors, range limits, sizes from utilities, column shell and internals, a solved example, and invalid input.
- Next / blockers: Cross-check the four sets of coefficients named in D081 with the book. Then T156 column hydraulics.

## 2026-12-23 — Claude — T155A

- Done: Formulas and an optimiser in the study block.
- Tests: Formula values and refusals, optimum against the direct specification, bounds, constraints with a known two-input solution, utility cost as objective, and invalid studies.
- Next / blockers: T156 column hydraulics, engine side.

## 2026-12-23 — Claude — T156A

- Done: Tray and packing hydraulics of a solved column as an engine call.
- Tests: Hand calculation of one stage, sizing to the flooding target, flooding and weeping at the two ends of the diameter range, the published packing example, and invalid input.
- Next / blockers: Check the tray coefficients named in D083 with the books. Then T157 evaporators.

## 2026-12-23 — Claude — T157A

- Done: Single- and multiple-effect evaporators as an engine call.
- Tests: Two textbook problems (Geankoplis, single and triple effect), overall mass and energy balances, rating as the inverse of sizing, effect of the number of effects, and invalid input.
- Next / blockers: T158 guided lessons.

## 2026-12-23 — Claude — T158A

- Done: Six guided lessons as data files in English and Turkish.
- Tests: Every step runs on the engine and its answer is compared; both languages complete.
- Next / blockers: T158B needs the maintainer's approval of the look. T152C heteroazeotropes.

## 2026-12-23 — Claude — T152C

- Done: Residue curves and azeotropes with two boiling liquids.
- Tests: The water–ethanol–benzene map against literature, three-phase states checked directly, a region between two edges, and temperature rising along every curve.
- Next / blockers: The app screens (B tasks) need the maintainer's approval of the look.

## 2026-12-23 — Claude — Analysis view

- Done: New Analysis view with phase diagrams, residue curves, tray hydraulics and evaporators.
- Tests: Requests sent to the engine, missing inputs, engine errors and effect table; all four tools also run in a browser with the live engine.
- Next / blockers: The maintainer's approval of the look. Packing hydraulics and the other tools follow.

## 2026-12-23 — Claude — T152D, T154A, T156A source check

- Done: UNIQUAC, equipment cost and sieve tray coefficients compared with open sources (D088). Fixed the smallest sieve tray area; the weep constant, orifice coefficient and flooding limit now follow the tray geometry.
- Tests: Cost table against an open transcription, tray constants against an open worked example.
- Next / blockers: Module factors of trays, loose packing and stainless turbines need Turton's table A.6 and figure A.19.

## 2026-12-23 — Claude — T142A

- Done: Undo and redo (Ctrl+Z, Ctrl+Y or Ctrl+Shift+Z) for every edit, copy, paste and duplicate (Ctrl+C, V, D) of units, selection of several units with Ctrl+click. Moving several units together now saves the position of each.
- Tests: History and clipboard rules, the shortcuts in the app, and the same steps in Chromium.
- Next / blockers: T142B needs the maintainer's approval of the look.

## UI-EQUIPMENT (ChatGPT, PR #147)
- Compared simulator workspace patterns and mapped the requested controls in docs/EQUIPMENT_UI.md.
- Added a contextual strip, equipment menu and direct access to unit inputs. Tested with Vitest, TypeScript and Vite.
- Next / blockers: Maintainer review of the workspace before merge.

## Responsive workspace follow-up (ChatGPT, PR #147)
- Added collapsible sidebars, splitters, a movable case panel, diagnostics, a command palette, an equipment filter, snap, minimap, automatic placement and compact layouts. Updated all five views using the existing tokens.
- Tested the web source suite, TypeScript and Vite. Browser checks used a local build with external downloads blocked. The HDA example tested placement, not engine calculations.
- Next / blockers: Review before merge. Independent multi-document editing remains future work. A single saved draft still owns a process.

## 2026-12-23 — Claude — T169, T170

- Done: Right-click menus, settings window on double click, ribbon tabs, explorer with the views in every view, palette and properties on the right (D095). Includes PR #147. The drawing is now fitted when another process is opened or the view is reopened.
- Tests: Menu, window, ribbon and reducer tests; the solved HDA example in Chromium at 1440, 1280, 1024 and 390 px.
- Next / blockers: Maintainer's approval of the look.

## 2026-12-23 — Claude — T144B, T150B, T151B

- Done: McCabe–Thiele, VLE regression, batch reactor and batch distillation in the Analysis view, in the layout the maintainer approved (D090). Fitted parameters can be stored in the flowsheet with source `regression`.
- Tests: Reading pasted data, requests sent to the engine, stored parameters; all tools also run in Chromium with the live engine.
- Next / blockers: Packing hydraulics, liquid–liquid triangle, table view and CSV.

## 2026-12-23 — Claude — T143B, T152B, T156B

- Done: Phase envelope, liquid–liquid triangle with extraction stages and packing hydraulics in the Analysis view. Every analysis answer has its numbers as a table with a CSV download in the chosen language and units.
- Tests: Requests, table layout and CSV; the new tools also run in Chromium with the live engine.
- Next / blockers: Utilities and equipment cost tables (T153B, T154B).

## 2026-12-23 — Claude — T153B, T154B

- Done: Utilities and equipment cost in the Analysis view, with editable prices, a choice of utility per load and of material per unit. Both can be handed to the project economics (D091). Duties under 1 W no longer count as loads.
- Tests: Choice of utility, hand-over to the economics, mixed units in the CSV table; both tools also run in Chromium with the HDA example.
- Next / blockers: Study editor (T141) and optimiser (T155B).

## 2026-12-23 — Claude — T140B, T145B, T147B, T148B, T149B

- Done: Feeds in mole or mass, choice of stream-table rows, component splitter and yield reactor (palette, six drawings, inputs, hints), rate-law terms (partial pressure, catalyst mass, reverse, equilibrium, adsorption), dissolved gases with Henry constants, and a form for own components (D110).
- Fixed: Binary parameters of 1000 or more were shown with a thousands separator and marked as invalid.
- Tests: Each editor writes the fields the engine reads; form problems have codes; the group list equals the engine's. All of them also run in Chromium with the live engine.
- Next / blockers: The rest of T159; thermodynamic data (T159G, T159H) is in another thread.

## 2026-12-23 — Claude — T141, T155B

- Done: Sensitivity, design targets with linked inputs, formulas and optimisation can be set up in the Analysis view (D092), with charts, tables and CSV. The Thermodynamics warning about water and hydrocarbons now points to the three-phase flash.
- Tests: Choices offered, names in formulas, a sensitivity and a formula run through the app; sensitivity and optimisation also run in Chromium with the live engine.
- Next / blockers: Guided lessons in the app (T158B).

## 2026-12-23 — Claude — T158B

- Done: The six guided lessons run in the Analysis view: predict, check, compare, explain. They solve a copy of the example, so the open flowsheet is not touched.
- Tests: Every lesson changes an input that its example has; one step through the app. All 19 steps also run in Chromium with the live engine.
- Next / blockers: The unit and side-panel screens (T140B, T145B, T147B–T149B) wait for the workspace redesign.

## 2026-12-23 — Claude — T159I1

- Done: Uncertainty tool in the Analysis view and `opd_engine/uncertainty.py` (D113): spread, share of samples below each value, and which input matters.
- Tests: Strata, limits, rank correlation by hand, a proportional result, failed samples; in Chromium with the live engine 100 samples of the flash took 1.4 s.
- Next / blockers: T159I2 needs open emission data for feeds.

## 2026-12-23 — Claude — T159A

- Done: Petroleum cuts from an ASTM D86 or TBP curve in the Analysis view (D093), with chart, table, CSV and a button that adds the cuts and the feed composition to the flowsheet.
- Tests: Equal cuts over the covered range, a message for each kind of bad input, free ids for added cuts, one run through the app. Also run in Chromium with the live engine, up to a solved flash with the four cuts.
- Next / blockers: The unit and side-panel screens (T140B, T145B, T147B–T149B); the workspace redesign (#151) is merged.

## 2026-12-23 — Claude — T159D

- Done: `opd_engine/heat_equipment.py` with the tools Air cooler and Fired heater in the Analysis view (D114); `options.flow = "co_current"` for the heat exchanger. Rating near a pinch now brackets the root when the secant steps fail.
- Tests: GPSA bare-area ratio, LMTD and series resistances, heating values, flame temperature of methane, ε–NTU for parallel flow; both tools tried with the live engine in Chromium.
- Next / blockers: the app has no control for the flow direction yet (T159D2, needs look approval).

## 2026-12-23 — Claude — T159E

- Done: Relief valve and storage tank tools in the Analysis view, `opd_engine/safety.py` (D111).
- Tests: Gas and liquid areas against the nozzle and orifice equations, fire heat input, tank geometry and shell by hand.
- Next / blockers: T159B, C, D, F, I, J, K are open. Conventional valves only; two-phase relief is not calculated.

## 2026-12-23 — Claude — T159C

- Done: `opd_engine/separation.py` with the tools Membrane and Adsorption column in the Analysis view (D115).
- Tests: Geankoplis example 13.4-1, Rayleigh limit of cross flow, the exact linear solution of Anzelius, mass balance of the bed; both tools tried with the live engine on the HDA purge gas.
- Next / blockers: none; reverse osmosis would need osmotic pressure data.

## 2026-12-23 — Claude — T159B

- Done: `opd_engine/solids.py` with the tools Crystalliser, Filter, Dryer and Cyclone in a new group Solids of the Analysis view (D116).
- Tests: Geankoplis examples for the hydrate balance, filtration time, wet bulb and constant drying rate; balances, MSMPR nuclei and Lapple cut size by hand; all four tried with the live engine.
- Next / blockers: a solid phase in streams (T159B2) needs a format decision.

## 2026-12-23 — Claude — T159K1

- Done: Command line `opd solve` and `opd check` (D112), with changed inputs, results file and CSV; README section for the command line and Python.
- Tests: Table and file against the results, changed inputs, standard input, exit codes and messages.
- Next / blockers: T159K2, user-written units, needs a decision on running code from shared files.

## 2026-12-23 — Claude — T171

- Done: Process tabs, example library and restored drafts from PR #147 (ChatGPT), moved into the new layout (D094). An untouched blank tab is replaced and closes without a question.
- Tests: Separate history and results, restore, closing and reopening, read-only shares, import; three processes in Chromium with the live engine, copying a unit from one to another.
- Next / blockers: None.

## 2026-12-23 — Claude — T159F

- Done: `opd_engine/control.py` and the tool PID control loop in the Analysis view (D117): SIMC, Ziegler–Nichols (both), Cohen–Coon or own values; margins, overshoot, settling time, output limit without windup.
- Tests: tuning tables by hand, exact proportional response, SIMC margins (π and 61°), stability limit against the simulation; tried with the live engine.
- Next / blockers: T159F2 (dynamic flowsheet) is a large task of its own.

## 2026-12-23 — Claude — T159D2

- Done: The exchanger's settings have a choice for the flow direction (`options.flow`).
- Tests: Choice in the side panel; tried in Chromium.
- Next / blockers: None.

## 2026-12-23 — Claude — T180

- Done: k_ij for SRK and many more for Peng–Robinson (D120): ChemSep, then E-PPR78 group estimates for 334 components, converted for SRK. The Thermodynamics table marks estimates. Tasks T181–T188 added.
- Tests: Nitrogen solubility in five solvents, SRK against Peng–Robinson, gaps in the parameter table, sources in the rows.
- Next / blockers: T181.

## 2026-12-23 — Claude — T159J

- Done: `opd_engine/mass_transfer.py`; the hydraulics tool can take the height of a packing from mass transfer (D118).
- Tests: Film coefficients by hand, diffusion coefficients against measured ones, measured HETP of methanol and ethanol, height of the example column.
- Next / blockers: T159J2 (rate-based solver).

## 2026-12-23 — Claude — T159I2

- Done: `opd_engine/footprint.py` and the tool Carbon footprint in the Analysis view (D119).
- Tests: Burned and vented gases by hand, sharing between products, utilities of the HDA example; tried with the live engine.
- Next / blockers: None.

## 2026-12-23 — Claude — exchanger rating fix

- Done: Rating an exchanger with several tube passes could end at a duty of zero without a message, for some inputs. The root search is now bounded.
- Tests: Five flows that failed; 720 cases over flow, temperature and passes give a smooth duty.
- Next / blockers: None.

## 2026-12-23 — Claude — T181

- Done: Estimated NRTL, Wilson and UNIQUAC parameters for pairs without a table entry (D121), from the other ChemSep tables, Dortmund UNIFAC or UNIFAC. Marked in the Thermodynamics table and in one run note.
- Tests: Three published azeotropes with each model, our formulas against `thermo`, order of the sources, two liquids for benzene and water.
- Next / blockers: T182.

## 2026-12-23 — Claude — T159F2

- Done: `opd_engine/dynamics.py` and the tool Dynamic flowsheet in the Analysis view (D130).
- Tests: One and two lags against the exact solution, second order in the step, new steady state of the HDA recycle, a controller that returns to its setpoint; tried with the live engine.
- Next / blockers: None.

## 2026-12-23 — Claude — T182

- Done: CSV files for the regression view (columns by name, units, decimal commas) and the consistency test of Van Ness (D122).
- Tests: Headings, units, missing y, messages for bad files, the form filled from a file; published and generated data get index 1, a shifted y is found.
- Next / blockers: T183.

## 2026-12-23 — Claude — T183

- Done: Henry's law constants in water from Sander (2023), estimates for other solvents from Peng–Robinson (D123). Each value names its source.
- Tests: Seven gases in water, nitrogen in five solvents, the estimate against a flash, wrong ChemSep entries, strong acids.
- Next / blockers: T184. The panel that edits Henry components is T147B.

## 2026-12-23 — Claude — T159K2

- Done: Own unit operations as Python functions, from Python and with `opd solve --units` (D133), with `examples/own_units.py`.
- Tests: A split by hand, the recycle mixer against the engine's own, mass and energy checks, wrong answers, the command line.
- Next / blockers: None. T319 can link to it.

## 2026-12-23 — Claude — T159J2

- Done: `opd_engine/rate_column.py` and the tool Rate-based column in the Analysis view (D132).
- Tests: The same heights through HETP, balances at every height, order of the segments, feeds of all phases, three components, methanol and water in a tall column.
- Next / blockers: Trays and several feeds are not covered.

## 2026-12-23 — Claude — Handoff of the backend to ChatGPT

- Done: By the maintainer's decision of 23 Dec 2026, Claude works on the interface and ChatGPT on the backend. T159B2 (format and engine) and T159H are open for ChatGPT.
- Tests: None, documentation only.
- Next / blockers: T159B2 starts with a format decision: solids beside `mole_fractions` in a stream, with a size distribution for the cyclone and filter. The unit models exist in `solids.py`. Every new calculation needs `runtime.<name>_json`; a line here with its request and result is enough for Claude to build the screen.

## 2026-12-23 — Claude — T241, screen

- Done: The tool Cash flow by year in the Analysis view, on `economics.cash_flow`. It starts with the values of Project economics.
- Tests: Request and table in the app, the shares of capital, the JSON entry point; tried with the live engine.
- Next / blockers: Shows IRR, ROI and payback (T242) too. Tax and depreciation (T243, T244) can join the yearly table.

## 2026-12-23 — Claude — T189–T321

- Done: The maintainer's platform plan in TASKS.md and ROADMAP.md, from ChatGPT's PR #171. Rows that exist already are marked done or linked, and economics (T241–T250) is assigned to ChatGPT.
- Tests: Documentation only; unique IDs, and every "exists" was looked up in the code or in TASKS.md.
- PR #171 reconciliation: verified that #176 included all 133 IDs from T189 through T321 exactly once on main. Kept the reviewed statuses, dependencies and assignments.
- Next / blockers: T315A (Claude); T241 (ChatGPT).

## 2026-12-23 — Claude — T291, T296

- Done: `opd_engine/diagnostics.py` and the Solution check in the Analysis view (D134): degrees of freedom per unit, balance errors, residual of every recycle pass, passes still needed, components that build up. The backlog is split: ChatGPT the engine side, Claude the interface.
- Tests: Missing and surplus inputs, a closed purge, predicted against needed passes, rates by hand, a failing unit, the view.
- Next / blockers: T199 and T314 (views).

## 2026-12-23 — Claude — T199

- Done: Model comparison in the Analysis view: diagrams of a pair laid over each other, azeotropes and the largest distance from the flowsheet's own model, or the whole flowsheet solved with each model (streams, duties, largest difference). Interface only; it uses the existing engine calls.
- Tests: Differences by hand, a model without an answer, live runs of three examples.
- Next / blockers: T314.

## 2026-12-23 — Claude — T314

- Done: Data quality in the Analysis view: source of every property and pair parameter, what is estimated or missing first, and properties used outside the range of their data in the solved streams. Dissolved gases are not counted as a gap. Interface only.
- Tests: Weakest parameter of a pair, temperatures by phase, dissolved gas, the view, live run of the toluene loop.
- Next / blockers: T315C.

## 2026-12-23 — Claude — T315A, T315B

- Done: Validation Center (D132): `validation/` with 19 cases and 313 values, `opd_engine/benchmark.py`, `opd benchmark`, summary in the `engine` workflow, and the tool in the Analysis view. Stale DME numbers in `docs/VALIDATION.md` corrected.
- Tests: Deviations by hand, gaps that open and close, failing cases, command line, complete case files; all cases tried with the live engine in Chromium (6 s).
- Next / blockers: T315C (cases for electrolytes, reactors, hydraulics, costing); then T314 and T199.

## 2026-12-23 — Claude — T184

- Done: Formation data compared between seven sources; 75 enthalpies and 17 entropies corrected, about 410 missing entropies estimated (D124). Reactors warn if they use estimates.
- Tests: CH2 increments in homologous series, corrected entries against published values, untouched values, the warning.
- Next / blockers: T185.

## 2026-12-23 — Claude — T185

- Done: Missing UNIFAC interactions come from UNIFAC 2.0 instead of zero, 140 more group assignments (D125).
- Tests: Four cases with a gap against ChemSep's NRTL table, unchanged results without a gap, complete tables, groups by structure.
- Next / blockers: T186.

## 2026-12-23 — Claude — T166

- Done: The Results view shows one section at a time from a list beside it, in the layout of the Analysis view; a summary comes first and messages follow the numbers. Sections have their own address (`#/results/streams`).
- Tests: Sections from the list and from the address, a section kept over a new run, empty sections left out; the existing result tests go through the list.
- Next / blockers: none.

## 2026-12-23 — Claude — T186

- Done: Checked correlation choices for every component, own equations per property, Property data tool (D126).
- Tests: Vapour pressure at the boiling point, Perry's printed coefficients and values, unit factors, a flash with an entered equation, error messages, the tool.
- Next / blockers: T187.

## 2026-12-23 — Claude — T187

- Done: Pitzer's model with speciation and precipitation, 77 ion pairs, 60 salts, data of 24 ions, Electrolyte solution tool (D127).
- Tests: Activity coefficients of Robinson and Stokes, handbook solubilities, freezing and boiling points, a NIST pH buffer, the order of salts from evaporating seawater, Gibbs–Duhem, balances.
- Next / blockers: T188.

## 2026-12-23 — Claude → ChatGPT — T188 handoff

The maintainer split the work today: Claude takes the interface, ChatGPT the engine. T180–T187 are merged. T188 stops here, unfinished.

- State: PC-SAFT and CPA work as property packages on `agent/T188-saft-cpa`, draft PR #183. Its description lists what is left, the known limits and the checks. One test fails there: `test_registered_and_capabilities` needs the two new package names.
- Files: `engine/opd_engine/adapters/association_eos.py` (equations), `adapters/saft.py` (parameters and their source), `adapters/reference.py` (`_flash_energy`, `_flash_pure`), `scripts/build_saft_parameters.py` → `data/saft.py`, `tests/test_saft.py`.
- Open questions: whether to replace the published k_ij of water with hydrocarbons in PC-SAFT, which gives far too little hydrocarbon in water; whether browser speed is acceptable, which was not measured; the decision number (D128 and D129 are taken).
- T187B (electrolytes on the flowsheet) has not been started. It needs a solid phase in the format (T159B2). The model is in `adapters/pitzer.py` and `electrolytes.py`; `equilibrate` solves reactions and precipitation at fixed T.
- Data licences: the pyEQL database may not be redistributed. feos (MIT or Apache-2.0), Clapeyron.jl (MIT), PHREEQC `pitzer.dat` (public domain) and Sander 2023 (CC BY 4.0) may.

## 2026-12-23 — ChatGPT, reviewed by Claude — T241

- Done: `economics.cash_flow`: yearly table with construction shares, land, working capital, a production ramp and NPV (D128). Engine only; it is not in `runtime.py` or the app yet.
- Tests: The NPV of the browser tests (T119), a five-year project worked out by hand, bad input.
- Next / blockers: T242. Wire the module into `runtime.py` after T315, which is changing that file.

## 2026-12-23 — ChatGPT, reviewed by Claude — T242

- Done: `economics.profitability`: IRR, ROI, simple and discounted payback on the table of T241 (D129). Engine only.
- Tests: Cases with a closed solution, two construction years by hand, several sign changes, extreme sizes. Checked once against numpy's polynomial roots on 3,000 random projects.
- Next / blockers: T243.

## 2026-12-23 — ChatGPT, reviewed by Claude — T249

- Done: `economics.break_even` calculates yearly production thresholds and margins of safety, and five project-life thresholds before or after tax (D137).
- Tests: Yearly thresholds and all five before-tax thresholds by hand, zero NPV in both after-tax views, agreement with T248, statuses and invalid input. All 179 economics tests passed.
- Next / blockers: Claude handles the PR. Runtime and UI integration remain separate.

## 2026-12-23 — ChatGPT, reviewed by Claude — T250

- Done: `economics.compare` compares before-tax, project or equity scenarios at one discount rate and in one currency. It reports NPV and equivalent annual value rankings, differences from the base, incremental IRR and reversals between the IRR and NPV rankings.
- Tests: Crossover, unequal lives, elapsed construction, incremental IRR ambiguity, currency conversion, after-tax index rebasing and bad input.
- Next / blockers: Claude handles the PR. Runtime and UI integration remain separate.

## 2026-12-23 — ChatGPT, reviewed by Claude — T246

- Done: `location.location` transfers a capital estimate by total or component location factors, then applies exchange, duty and freight (D139).
- Tests: Hand calculations for aggregate and split factors, identity, reverse transfer, missing data and bad input. The economics and location suites passed all 208 tests.
- Next / blockers: Claude handles the PR. Plant location factors come from the caller.

## 2026-12-23 — ChatGPT, reviewed by Claude — T251

- Done: Added stream physical, chemical and total exergy to the engine with a configurable reference atmosphere (D136). Missing chemical data preserve the physical result and identify the affected components.
- Tests: 24 passed with the requested interpreter. Checked the dead state, pressure and heating, saturation, reference gases, methane combustion, a solved mixer, invalid inputs and strict JSON.
- Next / blockers: T252 can use the per-stream exergy rates. Runtime and app integration are outside T251.

## 2026-12-23 — ChatGPT, reviewed by Claude — T252

- Done: Added per-unit stream, work and heat exergy, destruction, and plant products, losses, efficiency and balance residual (D138).
- Tests: 40 passed with the requested interpreter. Checked independent ideal-gas calculations, Gouy-Stodola, a solved benzene-toluene column, incomplete results, invalid input and strict JSON.
- Next / blockers: Runtime and UI integration are outside T252. Nonzero duties without a utility match need an assignment or a boundary-temperature override.

## 2026-12-23 — ChatGPT, reviewed by Claude — T264

- Done: Blank HAZOP prompts for selected flowsheet nodes, worksheet findings, node coverage, and review and action status (D142).
- Tests: Hand-counted prompts, worksheet findings, coverage and completion, due-date boundaries, malformed input, and JSON output. 29 passed.
- Next / blockers: T265 can link risk ratings to worksheet row IDs. Engine integration is outside T264's file scope.

## 2026-12-23 — ChatGPT, reviewed by Claude — T267

- Done: Check entered design limits and alarm settings, count priorities, and compare converged values with the supplied thresholds (D160).
- Tests: Threshold equality, partial limits, signed margins, reset boundaries, unit and node checks, malformed input, and JSON output.
- Next / blockers: Runtime and UI integration are outside T267's scope.

## 2026-12-23 — ChatGPT, reviewed by Claude — T270

- Done: Assemble the HAZOP worksheet, risk matrix, alarms, and requested sizing into a structured review record with approval details and one list of open items.
- Tests: Complete and incomplete records, a tank volume checked by hand, action deduplication, issue propagation, and JSON output. The four focused suites passed 120 tests.
- Next / blockers: Runtime, screen, and export integration are outside T270's scope.

## 2026-12-23 — ChatGPT, reviewed by Claude — T265

- Done: HAZOP validates an organisation's risk matrix and classifies before and after ratings. The risk summary counts classes and cells and identifies missing ratings, ratings above tolerance, and worsening ratings (D143).
- Tests: The HAZOP suite passed 51 tests, including hand counts for a 3 by 2 matrix, monotonicity, tolerance, legacy calls, malformed inputs, and JSON output.
- Next / blockers: T270 can read the engine risk summary once its dependencies are ready. Runtime and UI integration are outside T265's scope.

## 2026-12-23 — Claude — T172, T173

- Done: Phone and tablet layout (D172); installable app that opens and calculates without internet (D173).
- Tests: Phone layout by role, service worker on a stand-in for the browser's caches, results from kept compiled files in Pyodide. In Chromium: placing, moving and connecting units by touch, all views at 390 × 844, 844 × 390 and 820 × 1180; a run and a Word report with every server stopped. Not tried on a real iPhone or in Safari.
- Next / blockers: Not tried on a real iPhone or in Safari.

## 2026-12-23 — ChatGPT, reviewed by Claude — T243

- Done: `economics.depreciation`: straight line, declining balance with a switch, sum of the years' digits and MACRS from its rule. `salvage_value` in the cash flow table and in ROI. Engine only.
- Tests: Each method by hand, MACRS against IRS Publication 946 table A-1 (5 and 7 years), balances of all methods, salvage by hand, bad input.
- Next / blockers: T244.

## 2026-12-23 — ChatGPT, reviewed by Claude — T244

- Done: `economics.after_tax`: tax with three loss rules, gain on sale and a loan, seen by the project and by the owners (D135). Engine only.
- Tests: Every column by hand, loss rules, loans with equal principal and annuity, equity and project NPV equal at the after-tax interest rate, bad input.
- Next / blockers: T248 and T249. T245 and T247 wait for T307.

## 2026-12-23 — ChatGPT, reviewed by Claude — T248

- Done: `economics.minimum_price`: the constant price that reaches a target return, before tax, for the project or for the owners. Engine only.
- Tests: By hand before and after tax with a carried loss, equity with a loan, agreement with the IRR of T242, prices that cannot be reached, bad input.
- Next / blockers: T249. A screen is needed for T241–T248.

## 2026-12-23 — Claude — T290

- Done: Broyden and Newton recycle methods beside Wegstein and direct substitution, a choice in the solution check, the number of loop passes in the converged message, and a comparison script that CI publishes (D144).
- Tests: Secant step in one variable, a coupled linear map within 2m Broyden steps, one Newton step on a linear map, pivoting and a singular matrix, the same flash loop with every method, few iterations on a slow loop.
- Next / blockers: step 6 of the order of work (T302, T303, T200, T201, T204–T206).

## 2026-12-23 — Claude — T302, T303, T204, T206

- Done: `piping.py` with steel pipe sizes, roughness and fitting tables; the *Pipe* unit for gas and two-phase flow with a rise and fittings; a Pipe line tool in the Analysis view (D146).
- Tests: ASME sizes, the 2-K and 3-K formulas by hand, a water line against Swamee–Jain and ρgΔz, an ideal-gas line against the isothermal line equation, an isenthalpic flashing line, Beggs–Brill against `fluids`, running out of pressure, the tool's request and answer in the app.
- Next / blockers: T200 and T201 (pump curves); T300 has no open data source yet, so curves are entered by the user.

## 2026-12-23 — Claude — T316

- Done: Version history in the Analysis view. A converged run keeps a version (the last 20 per process), the user keeps named ones; each can be compared with the present state, opened in a tab or restored. A restore first keeps the present state. Stored in the browser under the name of the process, so a renamed process starts a new list.
- Tests: Limits, full and damaged storage, a run kept and restored in the app, live run of the toluene loop.
- Next / blockers: T312 (engine part first), then the drawing tasks T271 on, which need the maintainer's approval of the look.

## 2026-12-23 — Claude — T317

- Done: Compare processes in the Analysis view: the open process beside another tab or a file. Lists every input that differs (components, property method, pair parameters, units, feeds, connections), then solves both and compares streams and unit results. Drawing and cost inputs are left out. Interface only.
- Tests: A reordered copy has no difference, each change is named once, a wrong file, the view, live run of the toluene loop.
- Next / blockers: T316.

## 2026-12-23 — Claude — T188

- Done: Finished the PC-SAFT and CPA branch handed over earlier today: merged main, listed both packages in the capability test, shortened the slow regression test, documented the limits and sources (D145) and both user guides.
- Tests: `test_saft.py` and `test_regression.py`; the full engine suite in CI.
- Next / blockers: T187B (electrolytes on the flowsheet) needs the solid phase of T159B2. Browser speed of PC-SAFT was not measured.

## 2026-12-23 — Claude — T228

- Done: Compare profiles in the Analysis view: kept versions of the process and other open processes are solved again and one quantity of one unit is drawn for up to five of them on common axes, with a CSV file.
- Tests: only versions with other inputs are offered, the chart follows unit and quantity, runs without the profile are named; live run of the ethane cracking reactor at three temperatures.
- Next / blockers: T239 waits for the control extensions (T232–T238) in review.

## 2026-12-23 — Claude — T320

- Done: Class check in the Analysis view: several assignments in one file for the students, and all student files checked at once with a table and a CSV file (D201). Accounts are left out because they need a server.
- Tests: only the open inputs count, a changed property method is reported, sets and damaged sets, a class of files in the view; live run on the flash drum assignment.
- Next / blockers: T312 and T318 wait for the engine part of T312.

## 2026-12-23 — Claude — T271, T272

- Done: P&ID mode on the flowsheet with instruments, controllers, alarms, relief valves and five kinds of valve, linked to units and streams (D202).
- Tests: tags, loops and links, deletion with a unit or stream, unchanged run input, places on pipes, adding and deleting in the view; live run in Chromium with the real engine on the flash drum.
- Next / blockers: the report and the drawing exports (T280) still show the PFD only; the instrument list is T283.

## 2026-12-23 — Claude — T280

- Done: *File → Drawing as a file* saves the PFD or the P&ID as SVG, PNG or DXF (D203). The report figure routes pipes like the canvas.
- Tests: `web/src/report/dxf.test.ts` (path commands, arcs, transforms, hidden lines, every example). In Chromium with the real engine all three files were saved; `ezdxf` read the DXF without errors or fixes.
- Next / blockers: not opened in AutoCAD itself. The exportable instrument list is T283.

## 2026-12-23 — Claude — T264, T265, T267, T270 (app)

- Done: Safety group in the Analysis view on the engine modules of the PC session: HAZOP worksheet with actions and review, editable risk matrix, limits and alarms beside the last run, safety report with its printed copy. The relief valve and tank tools can add their sizing to the report. The record is saved in the flowsheet file (D200).
- Tests: the example matrix equals the engine's, entries and ratings reach the document, limits in user units, the report's status and escaped print; a round trip of the record through the schema and the runtime; live run of the flash drum.
- Next / blockers: none.

## 2026-12-23 — Claude — fix after T188

- Done: main failed two tests on CI (Python 3.12) after the PC-SAFT merge. A pure-component P–H or P–S flash a round-off away from a saturated phase searched the single-phase branch, and the P–T flash at the boiling point returned the other phase. Values within 1e-9 of an edge now take that saturated phase, and a search that ends on the wrong phase falls back to it. The PC-SAFT and CPA k_ij recovery test, fitted to four points, now allows 1e-4.
- Tests: a new test nudges saturated water by ±1e-12 in H and S for both packages; it failed before the fix.
- Next / blockers: none.

## 2026-12-23 — Claude — T200, T201

- Done: `pumps.py` and the Pump and system curve tool: pump curves from entered points or a CSV file, affinity laws, system curve with static head, vessel pressures and a discharge line, the operating point, shaft power and NPSH (D147).
- Tests: interpolation through the points without overshoot, affinity laws, a crossing at a data point, line friction by hand with Swamee–Jain, NPSH available by hand, two crossings and none, bad curves; the tool's request in the app.
- Next / blockers: T205 (pipe networks), then T207. T300 needs an open source of pump curves.

## 2026-12-23 — Claude — T205, T207

- Done: `networks.py` with the Todini–Pilati network solver and the economic pipe diameter; Pipe network and Economic pipe diameter tools in the Analysis view (D148).
- Tests: series and parallel pipes by hand, a five-node network with a loop against an independent solver (bisection per pipe and fsolve on the node balances), continuity at every node, errors; the economic diameter by hand; the tools' requests in the app.
- Next / blockers: step 7 of the order of work (detailed equipment design, T208–T219) and the screens for the economics (T243–T248) and exergy (T251, T252) engine work.

## 2026-12-23 — ChatGPT, reviewed by Claude — T268

- Done: Characterise selected waste outlets with solved conditions, annualised flows, bulk composition, theoretical oxygen demand, organic carbon, available heating values and user limits (D163).
- Tests: 10 passed, including hand calculations for methanol and methylamine, mass balance, limit equality, missing data and JSON output.
- Next / blockers: Runtime and UI integration are outside this task's file scope.

## 2026-12-23 — ChatGPT, reviewed by Claude — T269

- Done: Inventory annual air and water releases from selected streams, utility CO2 and user-sourced emission factors (D164).
- Tests: 9 passed, including combustion products, water releases, utility and factor totals, physical CO2 agreement with footprint, missing data and JSON output. All 12 existing footprint tests passed.
- Next / blockers: Runtime and UI integration are outside this task's file scope.

## 2026-12-23 — ChatGPT, reviewed by Claude — T261, T262, T263

- Done: Match versioned SDS records by CAS and report age and missing sheets. Validate GHS codes and show differences by jurisdiction. Build a symmetric compatibility matrix with source and review details (D166–D168).
- Tests: The chemical safety suite passed 41 tests, including hand-checked CAS digits, leap-day ages, classification differences, pair counts, evidence conflicts, invalid input and JSON output.
- Next / blockers: Runtime and UI integration are outside this engine work. GHS classification rows require a sourced dataset or user input.

## 2026-12-23 — Claude — T243, T244, T248 (interface)

- Done: the Cash flow tool of the Analysis view now has optional taxes, depreciation and a loan, with after-tax and equity NPV, IRR, total tax and a table by year, and an optional minimum selling price for a target return (D149). The engine work was already merged.
- Tests: the runtime answer against `after_tax`, `depreciation` and `minimum_price` and a before-tax price by hand; bad tax and price inputs; the tool's request and results in the app.
- Next / blockers: the exergy screens (T251, T252), then step 7 of the order of work (T208–T219).

## 2026-12-23 — Claude — T251, T252 (interface)

- Done: Exergy analysis tool in the Analysis view: environment, outlet fates and boundary temperatures in; exergy in, products, losses, destruction, efficiency, the balance of each unit, heat transfers and stream exergy out (D150). The engine work was already merged.
- Tests: the runtime answer against `exergy_balance` and `exergy` on the solved benzene–toluene column and two bad requests; the tool's request and results in the app.
- Next / blockers: step 7 of the order of work (T208–T219).

## 2026-12-23 — Claude — T209

- Done: `plate_exchanger.py` and the Plate heat exchanger tool: number of chevron plates, area, U, over-design and the velocity, Reynolds number, film coefficient and pressure drops of both sides for a solved two-stream exchanger (D151).
- Tests: Martin's friction factor against the Darcy form of the 1996 paper, film coefficient and pressure drops by hand, channel split, the toluene cooler (same zoned UA as the solver, fewest plates, one plate fewer fails, fouling and a stricter limit need more plates), phase change refused, bad requests; the tool in the app.
- Next / blockers: T214 (agitator power), T215 (vacuum), T216 (cooling tower), T218 (pressure vessel).

## 2026-12-23 — Claude — T216

- Done: `cooling_tower.py` and the Cooling tower tool: air flow, Merkel number, outlet air, evaporation, drift, blowdown and make-up, with the operating line against the saturation curve (D152).
- Tests: saturated air against the ASHRAE table, wet bulb equal to dry bulb, heat and water balances, Merkel number against CTI's four-point Chebyshev sum and a fine integration, the least-air limit, cycles and warnings, bad requests; the tool in the app.
- Next / blockers: T214, T215, T218.

## 2026-12-23 — Claude — T218

- Done: `pressure_vessel.py` and the Pressure vessel tool: shell and head thickness, allowed working pressure, test pressure, empty mass and volume (D153).
- Tests: thicknesses by hand, the design pressure recovered by inverting the formulas for every head, head surfaces and volumes against handbook factors, minimum thickness, the radiography warning and refusals; the tool in the app.
- Next / blockers: T214 (agitator power), T215 (vacuum systems), T219 (datasheets).

## 2026-12-23 — Claude — T232–T238, part of T239

- Done: sensor lag and dead time, actuator lag and rate limit, feedforward, cascade and split range for the controllers of the dynamic flowsheet; ramped changes for start-up and shut-down; response measures; CSV export of the curves (D155).
- Tests: the measured value against a hand-made dead time and filter, feedforward exactly, the rate limit, a cascade holding the outlet temperature, a split range that opens the second heater only after the first is full, a ramp into a vessel against the analytic response, settling time and IAE of a first-order lag; the request in SI units and the response table and export in the app.
- Next / blockers: T239 live plots need progress events from the worker.

## 2026-12-23 — Claude — T211
- Done: tray layout in the hydraulics tool (areas, weir and downcomer chord, calming zone, triangular hole pitch, hole count, downcomer residence); two new warnings (D157).
- Tests: `engine/tests/test_hydraulics.py` (layout by hand and in the tray answer), `web/src/analysis/hydraulics.test.tsx`.
- PR: agent/T211-tray-layout.
- Next / blockers: none.

## 2026-12-23 — Claude — T259
- Done: green metrics tool: E-factor (complete and simple), PMI, mass yield, atom economy per reaction, boundary table (D158).
- Tests: `engine/tests/test_green.py` (by hand on the water-gas shift example), `web/src/analysis/green.test.tsx`.
- PR: agent/T259-green-metrics.
- Next / blockers: solvents are not told apart from other waste; that needs a solvent flag on components.

## 2026-12-23 — Claude — T208
- Done: `shell_tube.py` and the Shell-and-tube (Bell–Delaware) tool: leakage and bypass from geometry, J and R factors, pressure drop by zone, vibration screening, Bell inputs for the flowsheet unit (D210).
- Tests: `engine/tests/test_shell_tube.py` (geometry, corrections and pressure drop by hand on Sinnott's example 12.2 exchanger, vibration by hand, warnings, errors), `web/src/analysis/shellTube.test.tsx`.
- PR: agent/T208-shell-tube-details.
- Next / blockers: an open worked Bell–Delaware example with published h and ΔP would make a benchmark case (T315C).

## 2026-12-23 — Claude — T215
- Done: `vacuum.py` and the Vacuum system tool: air leakage by four estimates, process gas and water vapour load, pump-down time, liquid jet pumps (D211).
- Tests: `engine/tests/test_vacuum.py` (Ryans and Croll and Seider by hand, Dalton, pump-down by hand, the jet pump example of `fluids`), `web/src/analysis/vacuum.test.tsx`.
- PR: agent/T215-vacuum.
- Next / blockers: steam jet ejectors need open performance data. T214 (agitators) waits for a power-number table from a source we can cite and check.

## 2026-12-23 — Claude — T292
- Done: `reconcile.py` and the Data reconciliation tool: mass and energy balances, Crowe projection, global and measurement tests, redundancy and observability (D212).
- Tests: `engine/tests/test_reconcile.py` (one balance by hand, gross error, unmeasured flows, an energy balance adding redundancy, duties, a solved HDA loop measured exactly), `web/src/analysis/reconcile.test.tsx`.
- PR: agent/T292-reconciliation.
- Next / blockers: component balances (bilinear) would need an iterative solver.

## 2026-12-23 — Claude — T256
- Done: `water_pinch.py` and the Water pinch tool: limiting composite curve, fresh water target, pinch, regions of each operation (D213).
- Tests: `engine/tests/test_water_pinch.py` (Wang and Smith's example 1), `web/src/analysis/waterPinch.test.tsx`.
- PR: agent/T256-water-pinch.
- Next / blockers: water cascade analysis for fixed-flow sources and sinks.

## 2026-12-23 — Claude — T198
- Done: `diffusion.py` and the Diffusion coefficients tool: Fuller, Chapman–Enskog, Wilke–Chang, Vignes, with ranges and warnings (D214).
- Tests: `engine/tests/test_diffusion.py` (measured gas pairs, Chapman–Enskog by hand, Wilke–Chang and Vignes, warnings), `web/src/analysis/diffusion.test.tsx`.
- PR: agent/T198-diffusion.
- Next / blockers: measured diffusion data (T309).

## 2026-12-23 — Claude — T223, T229
- Done: `catalyst.py` and the Catalyst life tool: decay laws, conversion over time, life to a minimum conversion, best replacement cycle (D215).
- Tests: `engine/tests/test_catalyst.py` (decay law checked numerically for four orders, life by hand, Arrhenius, the optimum against nearby cycles, Simpson against quad), `web/src/analysis/catalyst.test.tsx`.
- PR: agent/T223-catalyst-life.
- Next / blockers: catalyst data (T298); decay inside the flowsheet reactors would need time on stream.

## 2026-12-23 — Claude — T219

- Done: equipment datasheets (D154): a Datasheets tool in the Report group prints one page per unit; each result card prints its own.
- Tests: the content of a flash drum's datasheet in metric units, options, assumptions and messages, escaping, one page per unit, Turkish; the button on a result card.
- Next / blockers: T214 (agitator power) and T215 (vacuum systems and ejectors) need sourced correlations; T208 and T211 extend existing models.

## 2026-12-23 — Claude — T281, T282

- Done: Equipment list and Line list in Results → Documents, with design margins and CSV export (D156).
- Tests: the design margins by hand, the rows of a flash drum and its three streams, both sections and the export in the app.
- Next / blockers: T283 (instrument list) needs instrument symbols (T272); T285 can then add these lists to the report.

## 2026-12-23 — Claude — T273
- Done: tag field in unit properties; Equipment tags tool with scheme, preview and renumbering; `retag` reducer action (D159).
- Tests: `web/src/state/tags.test.ts`, `web/src/state/tags.ui.test.tsx`.
- PR: agent/T273-tag-renumbering.
- Next / blockers: none.

## 2026-12-23 — ChatGPT, reviewed by Claude — T312 engine calculation traces

- Done (engine): Published calculation traces through `results.traces` for valve, pump, isentropic, polytropic and intercooled compression, isentropic expansion, exchanger, component splitter, decanter, three-phase flash, pipe, conversion and equilibrium reactors, CSTR, PFR, and shortcut and rigorous columns. Units bypassed for zero feed retain their existing result. The reference adapter has no polytropic expander.
- Tests: 295 passed. End-to-end schema and strict JSON validation and independent numeric checks for all covered unit types. Builder failures leave the solve intact. The existing T130 tests, model tests and equipment regressions pass.

- Timing: 24 alternating warm solves per mode, median wall time with/without the new trace builders. Steam vaporizer 79.74/79.42 ms (+0.41%), ethane-cracking PFR 22.04/20.94 ms (+5.27%), rigorous benzene–toluene column 312.81/301.03 ms (+3.91%). Mean time measured inside all new builders per enabled solve was 0.036, 0.032 and 0.061 ms, respectively. The no-builder runs preserved the existing T130 traces and the cost of capturing solver values. The paired runs returned identical engineering results. Wall-time differences exceeded direct trace-construction time and varied across runs.

### Interface handoff · trace catalog and locale entries

For the catalog, use the bare step key, equation and optional row kind below. For both locales, prefix the key with `trace.steps.` and use the first sentence for `.title` and the rest for `.text`. The existing trace viewer uses the key as a fallback title. Map the new SI units to display units, especially `m3/mol`, `J/mol/K`, `W/K`, `W/m2/K`, `m`, `m/s` and `kg/s`. The values called `approach_*` and `lmtd` represent temperature differences.

| Step key | Equation / rows | English | Turkish |
| --- | --- | --- | --- |
| `valve.isenthalpic` | `h_out = h_in` | Isenthalpic throttling. The adiabatic valve does no shaft work and neglects changes in kinetic and potential energy. | İzentalpik kısılma. Adyabatik vana mil işi yapmaz ve kinetik ve potansiyel enerji değişimleri ihmal edilir. |
| `machine.pressure_increase` | `P_out = P_in + ΔP` | Outlet pressure. Add the specified pressure rise to the inlet pressure. | Çıkış basıncı. Belirtilen basınç artışı giriş basıncına eklenir. |
| `pump.work` | `W = F V_L ΔP / η` | Pump shaft power. The liquid is treated as incompressible using its inlet molar volume. | Pompa mil gücü. Sıvı, girişteki molar hacmi kullanılarak sıkıştırılamaz kabul edilir. |
| `machine.enthalpy_rise` | `h_out = h_in + W/F` | Enthalpy rise. Shaft power raises the stream enthalpy before the outlet flash. | Entalpi artışı. Mil gücü, çıkış flaş hesabından önce akımın entalpisini yükseltir. |
| `machine.isentropic_state` | `s_s = s_in; (P_out, s_s) → (T_s, h_s)` | Isentropic reference state. Flash at the outlet pressure and inlet entropy. | İzentropik referans durumu. Çıkış basıncı ve giriş entropisinde flaş hesabı yapılır. |
| `machine.compression_work` | `Δh = (h_s − h_in)/η; h_out = h_in + Δh; W = F Δh` | Compression work. The isentropic efficiency sets the required shaft power and outlet enthalpy. | Sıkıştırma işi. İzentropik verim, gereken mil gücünü ve çıkış entalpisini belirler. |
| `machine.expansion_work` | `Δh = η(h_s − h_in); h_out = h_in + Δh; W = −F Δh` | Expansion work. The isentropic efficiency sets the enthalpy drop and recovered shaft power. | Genleşme işi. İzentropik verim, entalpi düşüşünü ve geri kazanılan mil gücünü belirler. |
| `machine.polytropic_state` | `dh/d ln(P/P_in) = P V(P, h)/η` | Differential polytropic compression. Integrate in log pressure at constant differential efficiency with gas molar volume from the property method. | Diferansiyel politropik sıkıştırma. Sabit diferansiyel verimle basıncın logaritmasına göre integral alınır ve gazın molar hacmi özellik yönteminden alınır. |
| `machine.polytropic_work` | `W = F(h_out − h_in)` | Polytropic shaft power. Use the integrated outlet enthalpy in the steady-flow energy balance. | Politropik mil gücü. Sürekli akış enerji dengesinde integralle bulunan çıkış entalpisi kullanılır. |
| `exchanger.hot_temperature` | `Q = F_h(h_hi − h_ho) = F_c(h_co − h_ci)` | Specified hot outlet temperature. The hot-side enthalpy loss sets the duty and the cold-side enthalpy gain. | Belirtilen sıcak taraf çıkış sıcaklığı. Sıcak tarafın entalpi kaybı, ısı yükünü ve soğuk tarafın entalpi artışını belirler. |
| `exchanger.cold_temperature` | `Q = F_c(h_co − h_ci) = F_h(h_hi − h_ho)` | Specified cold outlet temperature. The cold-side enthalpy gain sets the duty and the hot-side enthalpy loss. | Belirtilen soğuk taraf çıkış sıcaklığı. Soğuk tarafın entalpi artışı, ısı yükünü ve sıcak tarafın entalpi kaybını belirler. |
| `exchanger.specified_duty` | `h_ho = h_hi − Q/F_h; h_co = h_ci + Q/F_c` | Specified exchanger duty. Use the given heat transfer to fix the two outlet enthalpies. | Belirtilen eşanjör ısı yükü. Verilen ısı aktarımı iki çıkış entalpisini belirler. |
| `exchanger.ua_rating` | `UA_zones(Q) = UA_spec; h_ho = h_hi − Q/F_h; h_co = h_ci + Q/F_c` | Rating from specified conductance. Solve for the duty that matches the specified UA or the product of specified U and area. | Belirtilen ısıl iletkenlikle performans hesabı. Belirtilen UA değerini veya belirtilen U ve alanın çarpımını sağlayan ısı yükü bulunur. |
| `exchanger.geometry_rating` | `UA_zones(Q) = U A F_correct; h_ho = h_hi − Q/F_h; h_co = h_ci + Q/F_c` | Rating from exchanger geometry. Use film coefficients at mean temperatures, tube area and the flow correction in the duty solve. | Eşanjör geometrisiyle performans hesabı. Isı yükü hesabında ortalama sıcaklıklardaki film katsayıları, boru alanı ve akış düzeltmesi kullanılır. |
| `exchanger.lmtd_co_current` | `a = T_hi − T_ci; b = T_ho − T_co; LMTD = (a − b)/ln(a/b)` | Co-current terminal LMTD. Pair the two inlet temperatures and the two outlet temperatures. The equal-approach limit is their mean. | Paralel akışta uç sıcaklık farklarının logaritmik ortalaması. İki giriş ve iki çıkış sıcaklığı kendi aralarında eşleştirilir. Yaklaşım farkları eşit olduğunda ortalamaları kullanılır. |
| `exchanger.lmtd_counter_current` | `a = T_hi − T_co; b = T_ho − T_ci; LMTD = (a − b)/ln(a/b)` | Counter-current terminal LMTD. Pair each inlet temperature with the other stream's outlet temperature. The equal-approach limit is their mean. | Ters akışta uç sıcaklık farklarının logaritmik ortalaması. Her giriş sıcaklığı diğer akımın çıkış sıcaklığıyla eşleştirilir. Yaklaşım farkları eşit olduğunda ortalamaları kullanılır. |
| `exchanger.zoned_ua` | `UA = Σ_k ΔQ_k/LMTD_k; ΔT_mean = Q/UA` (iteration) | Zoned conductance. Evaluate the logarithmic mean temperature difference between consecutive heat-curve points. The grid includes internal bubble and dew boundaries when present. | Bölgelere ayrılmış ısıl iletkenlik. Isı eğrisinin ardışık noktaları arasındaki logaritmik ortalama sıcaklık farkı hesaplanır. Varsa iç kabarcık ve çiy noktası sınırları ızgaraya eklenir. |
| `separator.recoveries` | `n_top,i = r_i n_in,i; n_bottom,i = n_in,i − n_top,i` (component) | Component recovery split. Apply the specified top recovery to each feed component and flash each nonempty outlet at the common temperature and pressure. | Bileşen geri kazanımına göre ayırma. Beslemedeki her bileşene belirtilen üst ürün geri kazanımı uygulanır ve boş olmayan her çıkış ortak sıcaklık ve basınçta flaş hesabına alınır. |
| `separator.energy_balance` | `Q = Σ_j F_j h_j − F_in h_in` (stream) | Separator duty. Subtract the inlet enthalpy flow from the sum of the outlet enthalpy flows. | Ayırıcı ısı yükü. Çıkış entalpi debilerinin toplamından giriş entalpi debisi çıkarılır. |
| `separator.decanter` | `f_i^L1 = f_i^L2; F_j = β_j F_in` (stream) | Liquid phase equilibrium. The stability-tested flash allocates liquid phases to outlets by density, with a single liquid sent to the heavy outlet. | Sıvı faz dengesi. Kararlılık denetimli flaş hesabı sıvı fazları yoğunluklarına göre çıkışlara gönderir. Tek sıvı faz varsa ağır sıvı çıkışına gider. |
| `separator.three_phase` | `f_i^j = f_i^k; F_j = β_j F_in` (stream) | Vapour and liquid phase equilibrium. The stability-tested flash sends any vapour to the vapour outlet and sorts liquids by density. A single liquid goes to the heavy outlet. | Buhar ve sıvı faz dengesi. Kararlılık denetimli flaş hesabı oluşan buharı buhar çıkışına gönderir ve sıvıları yoğunluklarına göre sıralar. Tek sıvı faz ağır sıvı çıkışına gider. |
| `separator.pure_phase` | `(T, P, z) → β_j; F_j = β_j F_in` (stream) | Pure-component flash. The property package supplies the phase split at the specified temperature and pressure. | Saf bileşen flaş hesabı. Özellik yöntemi, belirtilen sıcaklık ve basınçta faz ayrımını belirler. |
| `pipe.isenthalpic_march` | `h(z) = h_in; P_(k+1) = P_k − ΔP_k` (iteration) | Isenthalpic pipe segments. Use Darcy-Weisbach for single-phase segments and the selected two-phase correlation where both phases occur. The multi-segment calculation uses midpoint properties when the midpoint pressure is positive. | İzentalpik boru kesimleri. Tek fazlı kesimlerde Darcy-Weisbach, iki fazın bulunduğu kesimlerde seçilen iki faz bağıntısı kullanılır. Orta nokta basıncı pozitifse çok kesimli hesapta orta nokta özellikleri kullanılır. |
| `pipe.pressure_balance` | `ΔP = P_in − P_out = ΔP_friction + ΔP_elevation + ΔP_fittings` | Total pressure drop. The elevation contribution is signed and fittings use the inlet density and velocity. | Toplam basınç düşüşü. Yükseklik katkısı işaretlidir ve bağlantı elemanlarının kayıpları giriş yoğunluğu ve hızıyla hesaplanır. |

For the trace references, use keys under `trace.refs.`. These describe the configured two-phase method, which applies only where both phases occur.

| Key | English | Turkish |
| --- | --- | --- |
| `pipe.Beggs-Brill` | Selected two-phase correlation: Beggs–Brill | Seçilen iki fazlı akış bağıntısı: Beggs–Brill |
| `pipe.Lockhart_Martinelli` | Selected two-phase correlation: Lockhart–Martinelli | Seçilen iki fazlı akış bağıntısı: Lockhart–Martinelli |
| `pipe.Friedel` | Selected two-phase correlation: Friedel | Seçilen iki fazlı akış bağıntısı: Friedel |
| `pipe.Muller_Steinhagen_Heck` | Selected two-phase correlation: Müller–Steinhagen–Heck | Seçilen iki fazlı akış bağıntısı: Müller–Steinhagen–Heck |
| `pipe.Chisholm` | Selected two-phase correlation: Chisholm | Seçilen iki fazlı akış bağıntısı: Chisholm |

Use the following keys under `trace.values.` for the new quantities and table columns.

| Key | English | Turkish |
| --- | --- | --- |
| `pressure_increase` | Pressure rise | Basınç artışı |
| `liquid_molar_volume` | Liquid molar volume | Sıvının molar hacmi |
| `efficiency` | Efficiency | Verim |
| `power` | Shaft power | Mil gücü |
| `entropy_in` | Inlet molar entropy | Giriş molar entropisi |
| `isentropic_temperature` | Isentropic outlet temperature | İzentropik çıkış sıcaklığı |
| `isentropic_enthalpy` | Isentropic outlet enthalpy | İzentropik çıkış entalpisi |
| `enthalpy_change` | Molar enthalpy change | Molar entalpi değişimi |
| `hot_inlet_temperature` | Hot inlet temperature | Sıcak taraf giriş sıcaklığı |
| `cold_inlet_temperature` | Cold inlet temperature | Soğuk taraf giriş sıcaklığı |
| `hot_outlet_temperature` | Hot outlet temperature | Sıcak taraf çıkış sıcaklığı |
| `cold_outlet_temperature` | Cold outlet temperature | Soğuk taraf çıkış sıcaklığı |
| `approach_inlet_end` | Approach at the inlet end | Giriş ucundaki sıcaklık farkı |
| `approach_outlet_end` | Approach at the outlet end | Çıkış ucundaki sıcaklık farkı |
| `approach_hot_end` | Approach at the hot end | Sıcak uçtaki sıcaklık farkı |
| `approach_cold_end` | Approach at the cold end | Soğuk uçtaki sıcaklık farkı |
| `lmtd` | Terminal logarithmic mean temperature difference | Uç sıcaklık farklarının logaritmik ortalaması |
| `hot_molar_flow` | Hot-side molar flow | Sıcak taraf molar debisi |
| `cold_molar_flow` | Cold-side molar flow | Soğuk taraf molar debisi |
| `hot_enthalpy_in` | Hot-side inlet molar enthalpy | Sıcak taraf giriş molar entalpisi |
| `hot_enthalpy_out` | Hot-side outlet molar enthalpy | Sıcak taraf çıkış molar entalpisi |
| `cold_enthalpy_in` | Cold-side inlet molar enthalpy | Soğuk taraf giriş molar entalpisi |
| `cold_enthalpy_out` | Cold-side outlet molar enthalpy | Soğuk taraf çıkış molar entalpisi |
| `hot_pressure` | Hot-side outlet pressure | Sıcak taraf çıkış basıncı |
| `cold_pressure` | Cold-side outlet pressure | Soğuk taraf çıkış basıncı |
| `area` | Heat-transfer area | Isı aktarım alanı |
| `u_overall` | Overall heat-transfer coefficient | Toplam ısı aktarım katsayısı |
| `f_correction` | Flow correction factor | Akış düzeltme katsayısı |
| `specified_ua` | Specified thermal conductance | Belirtilen ısıl iletkenlik |
| `specified_u` | Specified heat-transfer coefficient | Belirtilen ısı aktarım katsayısı |
| `specified_area` | Specified heat-transfer area | Belirtilen ısı aktarım alanı |
| `zones` | Number of zones | Bölge sayısı |
| `minimum_approach` | Minimum temperature approach | En küçük sıcaklık farkı |
| `mean_temperature_difference` | Effective mean temperature difference | Etkin ortalama sıcaklık farkı |
| `ua` | Zoned thermal conductance | Bölgelere ayrılmış ısıl iletkenlik |
| `Q` | Cumulative heat transfer | Birikimli ısı aktarımı |
| `T_hot` | Hot-side temperature | Sıcak taraf sıcaklığı |
| `T_cold` | Cold-side temperature | Soğuk taraf sıcaklığı |
| `top_flow` | Top molar flow | Üst ürün molar debisi |
| `bottom_flow` | Bottom molar flow | Alt ürün molar debisi |
| `recovery` | Top recovery | Üst ürün geri kazanımı |
| `feed` | Feed component flow | Besleme bileşen debisi |
| `top` | Top component flow | Üst ürün bileşen debisi |
| `bottom` | Bottom component flow | Alt ürün bileşen debisi |
| `enthalpy_rate_out` | Total outlet enthalpy flow | Toplam çıkış entalpi debisi |
| `F` | Molar flow | Molar debi |
| `h` | Molar enthalpy | Molar entalpi |
| `phase_fraction` | Molar phase fraction | Molar faz kesri |
| `length` | Pipe length | Boru uzunluğu |
| `diameter` | Inside diameter | İç çap |
| `roughness` | Wall roughness | Duvar pürüzlülüğü |
| `rise` | Elevation rise | Kot artışı |
| `mass_flow` | Mass flow | Kütlesel debi |
| `segments` | Number of pipe segments | Boru kesimi sayısı |
| `position` | Distance along the pipe | Boru boyunca mesafe |
| `mass_quality` | Vapour mass fraction | Buhar kütle kesri |
| `velocity` | Velocity | Hız |
| `friction` | Friction pressure drop | Sürtünme kaynaklı basınç düşüşü |
| `elevation` | Elevation pressure contribution | Kot farkının basınca katkısı |
| `fittings` | Fittings pressure drop | Bağlantı elemanlarının basınç düşüşü |
| `fittings_k` | Total fittings loss coefficient | Bağlantı elemanlarının toplam kayıp katsayısı |

Additional catalog entries use the same key prefix and title/text convention.

| Step key | Equation / rows | English | Turkish |
| --- | --- | --- | --- |
| `machine.intercooled_stages` | `P_j=P_in(P_out/P_in)^(j/N); h_j=h_in,j+(h_s,j−h_in,j)/η; W=Σ_j F(h_j−h_in,j); Q_cool=Σ_j F(h_j−h_cooled,j)` (iteration) | Intercooled compressor stages. Each equal-ratio stage uses a P-S reference state and the same efficiency. Between stages, the stream is cooled if it exceeds the target temperature. | Ara soğutmalı kompresör kademeleri. Eşit basınç oranlı her kademede P-S referans durumu ve aynı verim kullanılır. Akım hedef sıcaklığı aşarsa kademeler arasında soğutulur. |
| `reactor.conversion` | `ξ_j=X_j F_key,j/(−ν_key,j)` (iteration) | Specified reaction conversion. Apply the conversions in the order entered using the key flow entering each reaction. | Belirtilen tepkime dönüşümü. Dönüşümler giriş sırasına göre, her tepkimeye giren ana bileşen debisiyle uygulanır. |
| `reactor.equilibrium_gas` | `Σ_i ν_ij ln(f_i/P°)=ln K_j` (iteration) | Gas-phase chemical equilibrium. Use gas fugacities and either the entered equilibrium correlation or formation properties. One extent is bracketed, and multiple extents are solved together. | Gaz fazı kimyasal dengesi. Gaz fügasiteleri ile girilen denge bağıntısı veya oluşum özellikleri kullanılır. Tek tepkime ilerlemesi aralıkta aranır, birden fazla ilerleme birlikte çözülür. |
| `reactor.equilibrium_liquid` | `Σ_i ν_ij ln(f_i/f_i^pure)=ln K_j` (iteration) | Liquid-phase chemical equilibrium. Activities use the pure-liquid reference at the same temperature and pressure. One extent is bracketed, and multiple extents are solved together. | Sıvı faz kimyasal dengesi. Aktiviteler, aynı sıcaklık ve basınçtaki saf sıvı referansına göre hesaplanır. Tek tepkime ilerlemesi aralıkta aranır, birden fazla ilerleme birlikte çözülür. |
| `reactor.cstr_gas` | `ξ_j=V r_j,out` or `ξ_j=W_cat r_j,out` (iteration) | Gas-phase stirred tank. Solve the steady extent balances using rates at the well-mixed outlet state. Catalyst-based rates are scaled by the catalyst mass. | Gaz fazı karıştırmalı tank. Kararlı tepkime ilerleme dengeleri, tam karışmış çıkış durumundaki hızlarla çözülür. Katalizör bazlı hızlar katalizör kütlesiyle ölçeklenir. |
| `reactor.cstr_liquid` | `ξ_j=V r_j,out` or `ξ_j=W_cat r_j,out` (iteration) | Liquid-phase stirred tank. Solve the steady extent balances using rates at the well-mixed outlet state. Catalyst-based rates are scaled by the catalyst mass. | Sıvı faz karıştırmalı tank. Kararlı tepkime ilerleme dengeleri, tam karışmış çıkış durumundaki hızlarla çözülür. Katalizör bazlı hızlar katalizör kütlesiyle ölçeklenir. |
| `reactor.pfr_gas` | `dξ_j/ds=r_j; dF_i/ds=Σ_j ν_ij r_j` (iteration) | Gas-phase plug flow. LSODA integrates along volume or catalyst mass. For a given duty the heat is spread uniformly over that coordinate. The point count is the stored profile size. | Gaz fazı piston akış. LSODA, hacim veya katalizör kütlesi boyunca integral alır. Verilen ısı yükü bu koordinat boyunca düzgün dağıtılır. Nokta sayısı kaydedilen profilin boyutudur. |
| `reactor.pfr_liquid` | `dξ_j/ds=r_j; dF_i/ds=Σ_j ν_ij r_j` (iteration) | Liquid-phase plug flow. LSODA integrates along volume or catalyst mass. For a given duty the heat is spread uniformly over that coordinate. The point count is the stored profile size. | Sıvı faz piston akış. LSODA, hacim veya katalizör kütlesi boyunca integral alır. Verilen ısı yükü bu koordinat boyunca düzgün dağıtılır. Nokta sayısı kaydedilen profilin boyutudur. |
| `reactor.component_balance` | `F_i,out=F_i,in+Σ_j ν_ij ξ_j` (component) | Reactor component balance. Add the stoichiometric change from each completed reaction to the feed component flows. | Reaktör bileşen dengesi. Her tepkimenin stokiyometrik değişimi besleme bileşen debilerine eklenir. |
| `reactor.fixed_temperature` | `Q=Ḣ_out−Ḣ_in; Ḣ=F(h+Σ_i z_i ΔH°_f,i)` | Duty at specified temperature. Include formation enthalpies at the ideal-gas reference state of 298.15 K. | Belirtilen sıcaklıkta ısı yükü. 298,15 K ideal gaz referans durumundaki oluşum entalpileri hesaba katılır. |
| `reactor.specified_heat` | `Ḣ_out=Ḣ_in+Q; Ḣ=F(h+Σ_i z_i ΔH°_f,i)` | Energy balance with specified heat. Find the outlet state from the heat input and formation enthalpies. Zero specified heat gives the adiabatic case. | Belirtilen ısıyla enerji dengesi. Çıkış durumu, verilen ısı ve oluşum entalpilerinden bulunur. Belirtilen ısı sıfırsa işlem adyabatiktir. |
| `column.fenske` | `N_min=ln[(r_LK/(1−r_LK))(r_HK/(1−r_HK))]/ln α_LK` (component) | Minimum stages at total reflux. Estimate constant relative volatilities against the heavy key from a half-vapour flash at the mean column pressure. The table lists finite volatilities. | Tam reflükste en az kademe sayısı. Ağır ana bileşene göre sabit bağıl uçuculuklar, ortalama kolon basıncında buhar kesri 0,5 olan flaş hesabından bulunur. Tabloda sonlu uçuculuklar gösterilir. |
| `column.distribution` | `s_i=α_i^N_min (1−r_HK)/r_HK; d_i=f_i s_i/(1+s_i); b_i=f_i−d_i` (component) | Shortcut product split. Apply the Fenske distribution to each component. | Kestirme ürün dağılımı. Fenske dağılımı her bileşene uygulanır. |
| `column.underwood` | `Σ_i α_i z_i/(α_i−θ)=1−q; R_min=Σ_i α_i x_D,i/(α_i−θ)−1; R=factor R_min` (component) | Minimum and operating reflux. Use the root between the two keys and the liquid fraction after feed letdown. | En düşük ve işletme reflüks oranları. İki ana bileşen arasındaki kök ve besleme basıncı düşürüldükten sonraki sıvı kesri kullanılır. |
| `column.gilliland_kirkbride` | `X=(R−R_min)/(R+1); Y=1−exp[(1+54.4X)(X−1)/((11+117.2X)√X)]; N=(N_min+Y)/(1−Y); ρ=[(z_HK/z_LK)(x_B,LK/x_D,HK)² B/D]^0.206; N_feed=Nρ/(1+ρ)` | Shortcut stage estimate. Use Molokanov's form of Gilliland for total stages and Kirkbride for the feed-stage position. | Kestirme kademe tahmini. Toplam kademe sayısı için Gilliland bağıntısının Molokanov biçimi, besleme kademesinin yeri için Kirkbride bağıntısı kullanılır. |
| `column.shortcut_duties` | `Q_c=(R+1)D(h_D−h_dew); Q_r=D h_D+B h_B−F h_F−Q_c` | Shortcut condenser and reboiler duties. The reflux is returned at the distillate state. | Kestirme kondenser ve kaynatıcı ısı yükleri. Reflüks, distilat durumunda geri gönderilir. |
| `column.bubble_point_stages` | `y_i,j=K_i,j x_i,j; Σ_i y_i,j=1` (iteration) | Converged bubble-point stage profile. The table gives stage temperatures and internal flows at the common column pressure. | Yakınsamış kabarcık noktası kademe profili. Tablo, ortak kolon basıncındaki kademe sıcaklıklarını ve iç debileri gösterir. |
| `column.total_duties` | `ΣF_in=ΣF_out; Q_c=L_1 h_L,1+D h_L,1−V_2 h_V,2; Q_r=Σ_out F h−Σ_in F h−Q_c` (stream) | Total condenser and overall duties. The distillate is liquid. The overall energy balance includes all feeds and side draws. | Tam kondenser ve genel ısı yükleri. Distilat sıvıdır. Genel enerji dengesi tüm beslemeleri ve yan ürünleri içerir. |
| `column.partial_duties` | `ΣF_in=ΣF_out; Q_c=L_1 h_L,1+D h_V,1−V_2 h_V,2; Q_r=Σ_out F h−Σ_in F h−Q_c` (stream) | Partial condenser and overall duties. The distillate is vapour. The overall energy balance includes all feeds and side draws. | Kısmi kondenser ve genel ısı yükleri. Distilat buhardır. Genel enerji dengesi tüm beslemeleri ve yan ürünleri içerir. |

Additional quantities under `trace.values.`. Indexed columns `ν_1`, `ν_2`, etc. use the generic indexed label below.

| Key | English | Turkish |
| --- | --- | --- |
| `segment_pressure` | Pressure along the pipe | Boru boyunca basınç |
| `intercool_temperature` | Intercooler temperature target | Ara soğutucu sıcaklık hedefi |
| `intercooling_duty` | Heat removed by intercooling | Ara soğutmada çekilen ısı |
| `conversion` | Key-component conversion | Ana bileşen dönüşümü |
| `key_flow` | Key-component molar flow | Ana bileşen molar debisi |
| `stoich_consumption` | Key stoichiometric consumption coefficient | Ana bileşenin stokiyometrik tüketim katsayısı |
| `extent` | Reaction extent rate | Tepkime ilerleme hızı |
| `equilibrium_constant` | Chemical equilibrium constant | Kimyasal denge sabiti |
| `reactor_volume` | Reactor volume | Reaktör hacmi |
| `catalyst_mass` | Catalyst mass | Katalizör kütlesi |
| `space_time` | Space time | Hacimsel kalış süresi |
| `profile_points` | Stored profile points | Kaydedilen profil noktaları |
| `outlet_flow` | Outlet component flow | Çıkış bileşen debisi |
| `ν_i` (indexed) | Stoichiometric coefficient, reaction i | Stokiyometrik katsayı, tepkime i |
| `enthalpy_rate_in` | Inlet enthalpy flow including formation enthalpy | Oluşum entalpisi dahil giriş entalpi debisi |
| `light_key_recovery` | Light key recovery in distillate | Distilatta hafif ana bileşen geri kazanımı |
| `heavy_key_recovery` | Heavy key recovery in bottoms | Dip üründe ağır ana bileşen geri kazanımı |
| `relative_volatility` | Relative volatility to heavy key | Ağır ana bileşene göre bağıl uçuculuk |
| `minimum_stages` | Minimum stages | En az kademe sayısı |
| `mean_pressure` | Mean column pressure | Ortalama kolon basıncı |
| `distillate_flow` | Distillate molar flow | Distilat molar debisi |
| `bottoms_flow` | Bottoms molar flow | Dip ürün molar debisi |
| `liquid_fraction` | Feed liquid fraction | Besleme sıvı kesri |
| `theta` | Underwood root θ | Underwood kökü θ |
| `minimum_reflux_ratio` | Minimum reflux ratio | En düşük reflüks oranı |
| `reflux_ratio_factor` | Reflux ratio multiplier | Reflüks oranı çarpanı |
| `reflux_ratio` | Operating reflux ratio | İşletme reflüks oranı |
| `distillate_mole_fraction` | Distillate mole fraction | Distilat mol kesri |
| `X` | Gilliland reflux coordinate X | Gilliland reflüks koordinatı X |
| `Y` | Gilliland stage coordinate Y | Gilliland kademe koordinatı Y |
| `stage_ratio` | Kirkbride stage ratio | Kirkbride kademe oranı |
| `heavy_key_z` | Feed heavy-key mole fraction | Beslemede ağır ana bileşen mol kesri |
| `light_key_z` | Feed light-key mole fraction | Beslemede hafif ana bileşen mol kesri |
| `light_key_bottoms` | Bottoms light-key mole fraction | Dip üründe hafif ana bileşen mol kesri |
| `heavy_key_distillate` | Distillate heavy-key mole fraction | Distilatta ağır ana bileşen mol kesri |
| `stages` | Stage count | Kademe sayısı |
| `feed_stage` | Feed stage | Besleme kademesi |
| `distillate_enthalpy` | Distillate molar enthalpy | Distilat molar entalpisi |
| `bottoms_enthalpy` | Bottoms molar enthalpy | Dip ürün molar entalpisi |
| `dew_enthalpy` | Distillate dew-point molar enthalpy | Distilat çiy noktası molar entalpisi |
| `condenser_duty` | Condenser duty | Kondenser ısı yükü |
| `reboiler_duty` | Reboiler duty | Kaynatıcı ısı yükü |
| `iterations` | Solver iterations | Çözücü iterasyonları |
| `reflux_rate` | Reflux molar flow | Reflüks molar debisi |
| `boilup_rate` | Boilup molar flow | Kaynatıcı buhar molar debisi |
| `top_temperature` | Top-stage temperature | Üst kademe sıcaklığı |
| `bottom_temperature` | Bottom-stage temperature | Alt kademe sıcaklığı |
| `overhead_vapor_flow` | Vapour flow into condenser | Kondensere giren buhar debisi |
| `overhead_vapor_enthalpy` | Condenser inlet vapour molar enthalpy | Kondenser giriş buharının molar entalpisi |
| `reflux_enthalpy` | Reflux molar enthalpy | Reflüks molar entalpisi |
| `stage` | Stage number | Kademe numarası |
| `inlet_flow` | Inlet molar flow | Giriş molar debisi |
| `total_outlet_flow` | Outlet molar flow | Çıkış molar debisi |

Equation symbols use `P, T, h, F, Q, W` for pressure, temperature, molar enthalpy, molar flow, heat rate and shaft power. `η` is efficiency, `s_s` is isentropic molar entropy, `V_L` is liquid molar volume, `β` is a phase mole fraction, and `V(P,h)` is gas molar volume. In reactor equations `ξ` is molar extent rate, `ν` is signed stoichiometry, `r_j` is the reaction rate on the relevant volume or mass basis, `s` is volume or catalyst mass, `Ḣ` is enthalpy flow and `ΔH°_f` is standard formation enthalpy. In column equations `D,B,L,V` denote distillate, bottoms, internal liquid and internal vapour flows, `α` is relative volatility, `r_LK` is light-key top recovery, `r_HK` is heavy-key bottom recovery, `R` is reflux ratio and `q` is feed liquid fraction. The same symbols apply in both locales. Add display support for `m3`, `kg` and `s` alongside the units above.

- Next / blockers: The app needs the catalog and locale entries above, including display treatment for new units. The reference adapter would need a polytropic expander model before that mode could carry a trace.

## 2026-12-23 — ChatGPT, reviewed by Claude — T256

- Done: Added single-contaminant direct and regeneration reuse targets, the interval table, limiting composite points and once-through flows (D161).
- Tests: 12 passed with the requested interpreter. Checked the Wang and Smith example, contaminated fresh water, water and contaminant balances, fixed flows, invalid inputs and strict JSON.
- Next / blockers: Runtime and app integration are outside T256.

## 2026-12-24 — ChatGPT, reviewed by Claude — T214

- Done: Added agitator power, torque, tip speed, power density and motor sizing for several impellers on one shaft (D171).
- Tests: Checked two impellers and motor sizing by hand, laminar scaling, invalid inputs and strict JSON.
- Next / blockers: Impeller coefficients and motor ratings are supplied by the caller. Gassed power and app integration are outside this implementation.

## 2026-12-24 — ChatGPT, reviewed by Claude — T222

- Done: Added irreversible Eley-Rideal kinetics to the existing rate evaluator with competitive inhibitors and concentration or partial pressure bases (D181).
- Tests: Checked the rate and catalyst scaling by hand, a CSTR case, the power-law limit, invalid units and signs, and strict JSON. Existing T148 and kinetic-reactor tests passed.
- Next / blockers: The flowsheet schema already allows rate-law options, and the flowsheet check names a wrong Eley-Rideal option before solving. The reactor form of the app has no fields for this law yet.

## 2026-12-24 — ChatGPT, reviewed by Claude — T224

- Done: Added LSODA packed-bed profiles with Ergun pressure loss, reaction heat, wall exchange and pellet effectiveness (D175).
- Tests: Checked closed-form conversion and pressure profiles, the zero-pressure event, adiabatic and wall heat balances, the interior hot spot, effectiveness, input errors and strict JSON.
- Next / blockers: The model uses entered mixture properties, ideal-gas or incompressible-liquid flow, and a single phase. App integration is outside this implementation.

## 2026-12-23 — ChatGPT, reviewed by Claude — T259

- Done: Added atom economy, water-inclusive and water-excluding E-factors, gross PMI, boundary stream rates, the mass residual, and reaction mass and carbon efficiencies where available (D162).
- Tests: 9 passed with the requested interpreter. Checked methanol dehydration, benzene hydrogenation, the PMI identity, an open boundary, invalid inputs and strict JSON.
- Next / blockers: Runtime and app integration are outside T259.

## 2026-12-23 — ChatGPT, reviewed by Claude — T254, T255

- Done: Added IF97 steam header and condensate balances and least-cost dispatch in `steam_network.py`. Reports header and deaerator residuals, flows, enthalpies, shaft power, fuel and fresh water (D169).
- Tests: 54 passed across `test_steam_network.py`, `test_steam.py` and `test_utilities.py`. Cases include hand balances, isenthalpic throttling, turbine powers, flash recovery, deaerator heating, active limits, a grid of feasible dispatch points and infeasible inputs.
- Next / blockers: Claude review and PR. Runtime and interface integration remain separate.

## 2026-12-23 — Claude — T322

- Done: the `ship-to-site` skill with `ship.py` (`sync`, `check`, `list`, `merge`, `live`), AGENTS.md §4 and the decision behind it (D220). Web checks also run for engine and example changes.
- Tests: `test_ship.py` covers the merge rules, the joined logs in a real repository, the publish states and the agreement of the site paths with the workflows; it runs in the engine workflow.
- Next / blockers: none. The lock rule of AGENTS.md §2 was not applied, because the maintainer asked for this while other sessions were working.

## 2026-12-24 — Claude — T202, T203

- Done: `compressor_map.py` and the Compressor map tool: speed lines with surge and choke limits, corrected flow and speed, discharge at a speed or speed for a discharge pressure (D240).
- Tests: `engine/tests/test_compressor_map.py` (fan-law lines met between speeds, discharge state against the polytropic compressor unit for PR and IDEAL, inversion, corrected values by hand, surge, choke and map limits), `web/src/analysis/compressorMap.test.tsx`.
- PR: agent/T202-T203-compressor-maps.
- Next / blockers: the compressor units of the flowsheet do not read a map yet; reference maps are T301.

## 2026-12-24 — ChatGPT, reviewed by Claude — T225

- Done: Added the isothermal bubbling fluidised-bed model with Ergun minimum fluidisation, a terminal velocity ceiling, bubble-to-emulsion exchange, first-order conversion and pressure drop from buoyant bed weight (D178).
- Tests: 7 passed with the requested interpreter. Covered the hand calculation, exchange and rate limits, pressure drop, invalid inputs and strict JSON.
- Next / blockers: Flowsheet integration is outside this task.

## 2026-12-24 — ChatGPT, reviewed by Claude — T226

- Done: Added the gas and liquid plug-flow balances for co-current trickle flow with film transfer, catalyst wetting and effectiveness, resistance shares and a reactant balance (D179).
- Tests: 8 passed with the requested interpreter. Covered the hand calculation, transfer and wetting limits, the reactant balance, invalid inputs and strict JSON.
- Next / blockers: Flowsheet integration is outside this task.

## 2026-12-24 — ChatGPT, reviewed by Claude — T227

- Done: Added constant-molar-overflow reactive distillation with caller-supplied relative volatilities, liquid equilibrium or kinetics, and stage and overall component balances (D180).
- Tests: 11 passed with the requested interpreter. Covered the ordinary and reactive hand calculations, every stage balance, reaction and phase equilibrium, infeasibility, invalid inputs and strict JSON.
- Next / blockers: Flowsheet integration and an energy balance are outside this implementation.

## 2026-12-24 — ChatGPT, reviewed by Claude — T189

- Done: `prsv.py` compares pure and mixture saturation with PR and fits an optional compound-specific kappa1 with a standard error (D185).
- Tests: `engine/tests/test_prsv.py` checks the pressure equation and equal fugacities at zero kappa1, a synthetic fit, mixture saturation and invalid requests.
- Next / blockers: make PRSV selectable on the flowsheet and decide where to store its compound-specific parameters.

## 2026-12-24 — ChatGPT, reviewed by Claude — T196

- Done: `envelope_lines.py` traces residual-checked PR and SRK quality lines and the binary critical locus, with branch stop locations and reasons (D186).
- Tests: `engine/tests/test_envelope_lines.py` checks the bubble and dew starts, material and fugacity balances, near-critical convergence, pure critical limits and invalid requests.
- Next / blockers: expose the engine results in the envelope tool. The locus search can miss disconnected roots and does not certify global phase stability.

## 2026-12-24 — Claude — T321

- Done: `plant_data.py` and the Plant data tool: time stamps with offsets, tag mapping with plant units, time-weighted averages, bad readings, gaps, drift, and the comparison with the last run (D241).
- Tests: `engine/tests/test_plant_data.py` (stamps and slashed dates, clocks set back, averages by hand, gaps and coverage, drift against scatter, units equal to the app's list, unchanged document), `web/src/analysis/plantData.test.tsx`.
- PR: agent/T321-plant-data.
- Next / blockers: hand the averages over to Data reconciliation; adjusting model inputs to plant data is not part of the pilot.

## 2026-12-24 — ChatGPT, reviewed by Claude — T293

- Done: Fit single-reaction parameters to integrated isothermal batch or plug-flow concentration data. Return residuals, RMSE, Jacobian diagnostics and marginal 95% Student-t intervals (D182).
- Tests: Exact and noisy Arrhenius fits, the first-order log slope, depletion and reverse-rate balances, non-identifiability, validation and strict JSON.
- Next / blockers: Runtime and app integration are outside T293.

## 2026-12-24 — ChatGPT, reviewed by Claude — T294

- Done: Reused Study optimisation for two or three objectives, with a shared adapter-call limit that includes Adjust iterations (D183). For plots, each `points` entry contains SI `objectives` and `variables` quantity arrays aligned to the top-level descriptors. `ideal` and `nadir` are objective quantity arrays, and `knee` uses the same shape as a point. Failed trials and scalarisations include their reasons.
- Tests: Analytic two- and three-objective fronts, a reference-engine heater, non-dominance, the Adjust solve budget, validation and strict JSON.
- Next / blockers: Plotting and app integration belong to the interface.

## 2026-12-24 — ChatGPT, reviewed by Claude — T295

- Done: Run independent reference-engine cases using spawn, preserving case order and case-local uncertainty seeds. Isolate outstanding cases after a worker crash and fall back to serial execution when processes are unavailable (D184).
- Tests: Windows spawn, input ordering, abrupt worker exit, serial/parallel equality, fallback, validation and strict JSON. All 17 tests across T293–T295 passed in 18.27 s with the requested interpreter.
- Next / blockers: Runtime and app integration are outside T295.

## 2026-12-24 — Claude — T245, T247

- Done: `price_records.py` and the Prices and cost indexes tool: price records with currency, unit, date and source, exchange rates, an index series the user enters, yearly revenue and feed cost, and escalation of older estimates (D242).
- Tests: `engine/tests/test_price_records.py` (periods, series by period, mean and line, escalation and exchange by hand, amounts by unit), `web/src/analysis/priceRecords.test.tsx`.
- PR: agent/T245-T247-prices-indices.
- Next / blockers: records live in their own file, not in the flowsheet; storing them there needs a schema change.

## 2026-12-24 — ChatGPT, reviewed by Claude — T253

- Done: Added synthesis from explicit streams or solved T120 loads. The LP targets utilities and the MILP minimizes stream pairs within each pinch region. A bounded search lays out pairs in series or parallel, optionally staging one pair. The audited interval fallback merges compatible banks. A shared time budget permits a feasible MILP incumbent or utility-LP fallback, with available pair bounds reported (D176).
- Tests: 17 passed in 6.44 s. The review case fell from 13 to 5 exchangers at 67.5 kW heating and zero cooling. The seeded 16-stream case returned 282 audited exchangers in 4.66 s. Also covered a known series layout, a forced MILP timeout without an incumbent, and the original pinch and balance cases.
- Next / blockers: Claude handles branch and PR review. Runtime and interface integration remain for a separate task.

## 2026-12-24 — ChatGPT, reviewed by Claude — T260

- Done: Added mass, component mass and energy Sankey data. Nodes carry kind, throughput, signed residual and relative residual. Links carry ID, source, target, kind and signed SI rate. Heat and shaft work connect to utility nodes (D177).
- Tests: 39 passed across the Sankey, T146 balance and steam suites. Covered a solved recycle, hand-checked corrupted mass and energy balances, component sums, the IF97 datum, JSON and bad inputs.
- Next / blockers: Claude handles branch and PR review. The interface owns drawing and runtime integration.

## 2026-12-24 — ChatGPT, reviewed by Claude — T190 (GERG-2008)

- Done: 21-component homogeneous-fluid properties in `gerg2008.py`, with a separate coefficient module extracted from the NIST AGA8 reference.
- Tests: 12 passed with the requested interpreter. The NIST 400 K, 50 MPa case agrees with every published output to a relative difference below 1e-14, which is floating point round-off.
- Next / blockers: Runtime and interface integration. The result reports the density branch and exposes the limit on mixture phase stability.

## 2026-12-24 — Claude — T286A, T287, T288, T289

- Done: `linear_systems.py` (sparse and dense LU, named singular equations), `autodiff.py` (forward mode with checks), `simultaneous.py` and the Simultaneous solution tool: recycles and design targets as one Newton system, with homotopy (D243, D244).
- Tests: `engine/tests/test_autodiff_and_linear_systems.py`, `engine/tests/test_simultaneous.py` (same answers as the nested study with both methods, targets that do not react or cannot be reached, iteration limit), `web/src/analysis/simultaneous.test.tsx`. Benchmark: `engine/scripts/benchmark_linear_systems.py`.
- PR: agent/T286-T289-simultaneous-solver.
- Next / blockers: open the unit models (rest of T286), first flash, mixer and heater, with derivatives from `autodiff.py`; take linked inputs and formulas into the system.

## 2026-12-24 — Claude — runtime functions for the new engine modules

- Done: `runtime.py` has a function for each new module without one: `sankey`, `exchanger_network`, `pareto`, `kinetic_regression`, `waste`, `emissions`, `sds_links`, `ghs`, `compatibility`, `packed_bed`, `fluidised_bed`, `trickle_bed`, `reactive_distillation`, `steam_network`, `optimise_steam_network`, `agitator` and `parallel` (each with `_json` at the end). An example request and answer for each is in `docs/engine-requests.md`.
- Tests: `engine/tests/test_runtime_modules.py` sends every example, and an empty request, through JSON.
- Next: the screens. The `target` of an issue names the module, not a unit. `pareto` can take long, since it solves the flowsheet up to `max_solutions` times (500 by default). `parallel` runs one case after another in the browser. GERG-2008, PRSV, the envelope lines and the solid-liquid equilibrium follow after their pull requests are merged.

- Done: `runtime.py` has a function for each new module without one: `sankey`, `exchanger_network`, `pareto`, `kinetic_regression`, `waste`, `emissions`, `sds_links`, `ghs`, `compatibility`, `packed_bed`, `fluidised_bed`, `trickle_bed`, `reactive_distillation`, `steam_network`, `optimise_steam_network`, `agitator`, `parallel`, `solid_liquid`, `envelope_lines`, `prsv` and `gerg2008` (each with `_json` at the end). An example request and answer for each is in `docs/engine-requests.md`.
- Tests: `engine/tests/test_runtime_modules.py` sends every example, and an empty request, through JSON.
- Next: the screens. The `target` of an issue names the module, not a unit. `pareto` can take long, since it solves the flowsheet up to `max_solutions` times (500 by default). `parallel` runs one case after another in the browser.

## 2026-12-24 — Claude — T239

- Done: live curves and the step reached in the Dynamic flowsheet tool; progress events from the engine through the worker (`partial` messages, D245).
- Tests: `engine/tests/test_dynamics.py` (joined parts equal the whole, interval), `web/src/analysis/dynamics.test.tsx`; a Python function calling a page function was tried in Pyodide.
- PR: agent/T239-live-plots.
- Next / blockers: the same events can serve the optimiser and the uncertainty study, which also run long.

## 2026-12-24 — ChatGPT, reviewed by Claude — T194 molecular solid-liquid equilibrium

- Done: Added solubility curves, saturation temperatures and both binary liquidus branches with an ideal liquid or the document's activity model. Fusion data report their source per value.
- Tests: 12 passed in tests/test_solid_liquid.py.
- Next / blockers: Claude review and any runtime integration. T191 still needs a verified Hayden-O'Connell implementation or the complete published equations.

## 2026-12-24 — ChatGPT, reviewed by Claude — T308 emission factors

- Done: 125 attributed EPA and DESNZ factors with exact filters and SI conversion (`emission_factors.py`, D190).
- Tests: `engine/tests/test_emission_factors.py` (15 passed). The entered values were compared with the source documents.
- Next / blockers: runtime and screen. Upstream factors need a verified published table.

## 2026-12-24 — ChatGPT, reviewed by Claude — T310

- Done: mass_transfer_correlations.py lists and evaluates seven Sherwood correlations with applicability warnings and comparison by geometry (D191).
- Tests: engine/tests/test_mass_transfer_correlations.py (20 passed).
- Next / blockers: runtime and screen. T195 still needs a verified single-source model with temperature and pressure limits and experimental validation.

## 2026-12-24 — Claude — T315C (electrolytes)

- Done: three benchmark cases for electrolytes against the NIST tables of Hamer and Wu; `runs` in calculation cases (D246). They show in the Validation Center and in `opd benchmark`.
- Tests: `engine/tests/test_benchmark.py`.
- PR: agent/T315C-electrolyte-cases.
- Next / blockers: reactors, hydraulics, costing and DWSIM results; a 2:1 salt.

## 2026-12-24 — Claude — T312 (interface)

- Done: the 43 steps of the engine part have titles, texts, values and sources in both languages, and equations in `web/src/results/traceCatalog.ts`. New units of the numbers, whole counts and row names (stage, point, reaction, product) are shown properly.
- Tests: `web/src/results/trace.test.tsx` reads the engine's sources and fails if a step, value or column has no text. All examples were solved and every key was known; the PFR, exchanger and shortcut column were looked at in Chromium.
- Next / blockers: units with zero feed give no steps. T318 (explanations from these steps) can start.

## 2026-12-24 — Claude — T283

- Done: *Results → Instrument list* shows the instruments and valves of the P&ID by loop number: service, unit or stream, place, the valve or controller they work with, fail position and the solved value. CSV export. It is there without a run too.
- Tests: `web/src/results/documents.test.tsx`.
- Next / blockers: ranges, set points and models of instruments are not stored in the document.

## 2026-12-24 — Claude — T256, T259 (one module each)

- Done: the *Water pinch* and *Green metrics* tools use `water.py` and `green_metrics.py`; `water_pinch.py`, `green.py` and their tests are deleted (D204). Water pinch takes fixed sources, sinks and a regeneration. The repeated bullets of the user guides are joined.
- Tests: `test_water.py`, `test_green_metrics.py`, `waterPinch.test.tsx`, `green.test.tsx`; both tools run in Chromium with the real engine.
- Next / blockers: none.

## 2026-12-24 — Claude — T253, T260, T294 (interface)

- Done: three Analysis tools for engine modules of the PC session. *Sankey diagram*: mass, one component or energy, recycles drawn below, balance of every unit. *Heat exchanger network*: streams from a table or the solved flowsheet, grid diagram and exchanger list. *Several goals (Pareto)*: two or three goals, front, balanced point and CSV.
- Fixed: the last point of an envelope line (`envelope_lines.py`) could be 0.2 K off the critical point, depending on the processor, which failed a test on CI. The trace now stops a little earlier.
- The layouts are our own short code (`sankey.ts`, `networkGrid.ts`), no new library.
- Tests: `web/src/analysis/newScreens.test.tsx`; all three run in Chromium with the real engine.
- Next / blockers: a Pareto run cannot be stopped; it takes up to the given number of flowsheet runs. The other functions of `docs/engine-requests.md` have no screen yet.

## 2026-12-24 — ChatGPT, reviewed by Claude — T309 (first records)

- Done: 14 measured diffusion coefficients of argon, nitrogen, krypton and oxygen in helium, with the deviations of Fuller and Chapman-Enskog at the reported states (D198). All values were compared with the PubMed Central copy of the NBS paper.
- Tests: `test_diffusion_data.py` covers units, comparisons, filters, limits and JSON.
- Next / blockers: more pairs and a liquid pair. Two rows of the table were left out because the uncertainty or the temperature is ambiguous.

## 2026-12-24 — Claude — T214, T224, T225, T226, T227 (interface)

- done: five Analysis tools in a new section "Reactors": packed bed, fluidised bed, trickle bed, reactive distillation and agitator (`ReactorTools.tsx`). Catalyst life moved there from "Batch".
- limits of the screens: the packed bed takes one reaction (the engine takes several); reactive distillation takes one reaction with one equilibrium constant for a run of stages; the agitator picks from fixed motor sizes from 0.37 to 315 kW.
- checked: each tool in Chromium with the real engine and its starting values; `reactors.test.tsx`.
- next: screens for the steam network, kinetic fit, waste and emissions.

## 2026-12-24 — ChatGPT, reviewed by Claude — T297, T220 and T304

- Done: `kinetics_library.py` searches published rate laws and returns the reaction in the form the reactors take (D196). `fouling.py` searches measured fouling resistances (D197). First records: four reversible esterifications of fatty acids with methanol, and six measurements with calcium carbonate scaling water.
- Tests: `engine/tests/test_kinetics_library.py` and `engine/tests/test_fouling.py` (16 passed). The entered values were compared with the two papers.
- Next / blockers: more reactions and more services from sources with an open licence, then runtime and screen. The three rows stay in progress until then.

## 2026-12-24 — ChatGPT, reviewed by Claude — T197

- Done: aqueous electrolyte NRTL for fully dissociated single and mixed salts, with NaCl and KCl water-pair parameters from Chen and Evans (1986), Table 1 (D193).
- Tests: 12 passed in `engine/tests/test_electrolyte_nrtl.py`. Gibbs–Duhem residuals meet the 2e-12 absolute tolerance in log water activity. NaCl agrees with the engine Pitzer model within 4% for mean activity and osmotic coefficients at six points from 0.1 to 4 mol/kg.
- Next / blockers: runtime and screen. Coupling to chemical speciation needs an activity-model hook in the current Pitzer solver. Mixed-salt predictions need independent calibration.

## 2026-12-24 — Claude — T254, T255, T268, T269, T293 (interface)

- done: Analysis tools for the steam network (balance and lowest cost), kinetic fit, waste streams and emissions. `EditTable.tsx` (rows with a name, numbers and choices) and `fields.tsx` are shared by the new tools.
- limits of the screens: the steam network has no vents, flash drums or lower flow limits; the kinetic fit takes one irreversible power law and SI units; the emission factors of the engine (`factors`) have no input.
- checked: each tool in Chromium with the real engine (flash drum example); `steamReleases.test.tsx`, `kineticData.test.ts`.
- next: screens for chemical safety records, solid-liquid equilibrium, envelope lines, PRSV and GERG-2008.

## 2026-12-24 — ChatGPT, reviewed by Claude — T284

- Done: the materials selection schedule joins rows entered by the user with the solved service conditions of the unit or stream, with checks, runtime function and request example (D187). It gives no material recommendation.
- Tests: All 57 schedule and runtime module tests passed, including the JSON runtime case with a solved flowsheet.
- Next / blockers: screen. No material data is linked yet (T306, T266).

## 2026-12-24 — ChatGPT, reviewed by Claude — T306 (first records)

- Done: thermal conductivity of stainless steel 304, 316 and SRM 735 by temperature, with source and specimen condition (D194). All values were compared with the NBS reports.
- Tests: `test_material_properties.py` covers unit conversion, interpolation, limits, provenance, filters and JSON.
- Next / blockers: expansion, strength, specific heat and corrosion records (T266) are drafted on `agent/T306-T307-materials-costs` and wait for a comparison with their sources.

## 2026-12-24 — ChatGPT, reviewed by Claude — T307

- Done: EPA purchase-cost correlations cover packaged Venturis, hoods, elbows and dampers, with published size limits, equipment-specific SI units, Venturi material cost ranges and caller-supplied escalation indices (D195).
- Tests: `test_cost_correlations.py` covers cost calculations, units, escalation, range warnings, provenance, filters and JSON.
- Next / blockers: the source leaves design pressure unspecified for these correlations. Further equipment families and installed-cost correlations remain outside this catalogue.

## 2026-12-24 — Claude — T189, T190, T194, T196 (interface)

- done: Analysis tools for solid–liquid equilibrium, quality lines with the critical locus, natural gas (GERG-2008) and PRSV vapour pressures (`ThermoTools.tsx`). The left margin of `XYChart` now grows with long numbers, which were cut off for pressures in Pa.
- limits of the screens: solid–liquid takes two components (the engine takes more for solubility) and no heat capacity difference; PRSV shows pure components only, and the flowsheet cannot use it as a property method.
- checked: each tool in Chromium with the real engine; `thermoTools.test.tsx`.
- next: screens for safety data sheets, GHS and compatibility (T261–T263); their records need a place in the flowsheet file.

## 2026-12-24 — ChatGPT, reviewed by Claude — T210 (engine)

- Done: the reference adapter, model and schema accept `air_cooler` with ports `in` and `out`, exactly one of `temperature` and negative `duty`, and optional `pressure_drop`. Optional air specs are `air_temperature`, `process_coefficient`, `rows`, `passes`, `face_velocity`, `tube_length` and `fan_efficiency`.
- Results: signed process duty, outlet state and the shared Analysis model's air results, including `required_area`, `available_area` and `fan_power`. The latter enters the electricity utility summary. The process energy balance closes on the stream enthalpies and duty (D300).
- Checked: both spec modes, hand balance, direct Analysis comparison, bad inputs, utilities, schema and the old example round trip. The full engine suite passed 2,117 tests.
- Next / blockers: Claude to add the canvas catalogue entry, settings, symbols, labels and result translations in English and Turkish. The equipment list already includes the unit and duty; read `fan_power` for its power column. Check `hints.test.tsx` and `symbols.test.tsx` when adding the catalogue entry. The engine's `test_every_traced_step_has_an_equation_in_the_web_catalog` was left as-is and uses the existing heater trace steps. The existing Analysis model sizes a bundle and does not model fixed-bundle off-design operation. Capital costing still lacks a sourced air-cooler correlation.

## 2026-12-24 — Claude — T261, T262, T263 (interface)

- done: Analysis tools "Safety data sheets", "GHS classes" and "Chemical compatibility" (`ChemicalSafety.tsx`); records in `safety.chemicals` of the file and the schema (D205).
- limits of the screens: no reactive groups (the engine has them), and the records are not yet in the printed safety report.
- checked: each tool in Chromium with the real engine and a file with example records; `chemicalSafety.test.tsx`.
- next: T274–T278 (stream routing, subflowsheets, process blocks, drawing layers, notes), T284, T285, T318.

## 2026-12-24 — Claude — T274

- done: pipes go around equipment, numbers and names (`flowsheet/route.ts`); the flowsheet, the P&ID and the report figure use the same route. A pipe whose usual elbow is free keeps it. When names leave no way, a pipe crosses a name rather than equipment.
- limits: two pipes can share a line, and pipes cannot be bent by hand.
- checked: no pipe of the examples crosses equipment (`route.test.ts`); the canvas in Chromium.
- next: T277, T278.

## 2026-12-24 — ChatGPT, reviewed by Claude — T301, T300 (source screening)

- Done: screened compressor and pump reports. NASA TN D-7487 tabulates model predictions, NASA CR-120866 presents its stall boundary in figures, and the NASA HECC experimental archive tables could not be opened with the available web tools. The NASA high hub-tip ratio water-pump report gives performance in figures, NASA TN D-5484 presents sodium-pump suction results in figures at 10% head loss, and the EPA Rankine feed-pump report gives estimated inlet envelopes graphically.
- Tests: No tests run because no dataset or lookup module was added.
- Next / blockers: T301 needs readable experimental tables covering the speed lines and their stall or surge points. T300 needs tabulated flow, head, efficiency and NPSH at 3% head loss or inception for the same pump configuration.

## 2026-12-24 — ChatGPT, reviewed by Claude — T159B2 (engine part 1)

- Done: optional inert solid streams, pass-through balances, and an isothermal filter in the reference and DWSIM adapters (D310). Filter ports are `in`, `filtrate` and `cake`. Both specs use unit `1`: `solids_recovery` and `cake_liquid_fraction` (share of entering liquid to cake).
- Interface handoff: add feed editing for `state.solids[id]` (`mass_flow`, optional `density`, `specific_heat` and `psd` points with `size` and `passing`). Show the independent solids block in solved streams and `balance.solid_components` when present. Add the filter symbol, ports, specs and English/Turkish labels. Existing issue codes are reused. Slurry solves suppress carrier-only traces when the energy calculation is corrected.
- Tests: 238 passed across schema, models, reference and DWSIM adapters, own units, balances, and recycle and simultaneous solvers. All 15 example documents round-trip, and their reference results and issues match HEAD after removing timestamps.
- Next / blockers: Claude's UI work, then flowsheet crystalliser, dryer and cyclone. A solid-phase tear balance, coupled DWSIM solving, and positive-solids support in the experimental simultaneous solver are future work. Live DWSIM interoperability needs verification.

## 2026-12-24 — ChatGPT, reviewed by Claude — T305

- Done: five sieve-tray equations cover clear liquid height, dry and capillary pressure drops, effective froth height and downcomer backup. Bennett accepts an input weir height. EPA typical diameters remain available.
- Tests: Eleven passed, including a point outside the Almoslh rig.
- Left out: the Lockett–Banik weeping equations. Their coefficients could not be read in the source or in a second one; add them once they can.
- Next / blockers: Original Bennett calibration remains unverified. Additional tray-specific entrainment and flooding methods remain open. Runtime and screen.

## 2026-12-24 — ChatGPT, reviewed by Claude — T298

- Done: eight catalyst records cover hydrodechlorination, acetic acid autothermal reforming and carbon dioxide methanation. Unknown properties remain null.
- Tests: Seven passed, including SI conversions, provenance, filters and range checks.
- Next / blockers: The six new records lack reported bulk densities and single representative particle diameters. Runtime and screen.

## 2026-12-24 — Claude — T277, T278

- done: pane "Layers and notes" (`web/src/drawing`): hide and lock layers; notes, callouts and dimension lines on the flowsheet, the P&ID, the report figure and the drawing files (D206).
- limits: no own layers, colours or text sizes; on a phone the pane opens from the menu of the drawing or the search.
- checked: adding, dragging, locking, hiding and undo in Chromium; `drawing.test.tsx`; schema and model test.
- next: screen for the materials schedule (T284), then T285, T318, T275.

## 2026-12-24 — Claude — T284 (interface)

- done: Analysis tool "Materials schedule" (`MaterialSchedule.tsx`), rows in `safety.materials` (D207).
- limits: the schedule is not yet in the printed report (T285).
- checked: with the real engine in Chromium on the HDA example; `materialSchedule.test.tsx`.
- next: T285, T318, T275.

## 2026-12-24 — Claude — hand-over

The session that worked on the night of 23–24 December has stopped. None of its pull requests waits for work, and nothing of it runs or merges by itself.

- Merged: #233 (T202, T203 compressor maps), #234 (T321 plant data pilot), #235 (T245, T247 prices and indexes), #236 (T286A, T287, T288, T289 simultaneous solution), #237 (T239 live plots), #238 (T315C, electrolyte cases only), and the pull request with this note.
- Not touched, still open and behind `main`: #224, #229 and #230 (which contains both), #228 and #232 (which contains #228), and the branch `agent/T312-calculation-traces`. Sync them first (`ship.py sync`). Expect joins in `TASKS.md`, `AnalysisPage.tsx`, `bootstrap.ts`, the locale files and the user guides, where this session added its own lines.
- Half done: T286. Loops and design targets are solved together; the unit models are still closed. Start in `simultaneous.py`, with derivatives from `autodiff.py`. T315C still needs reactors, hydraulics, costing and DWSIM results with sources.
- Free now, and in none of the open pull requests: T197 (needs parameters with a source), T210 and T159B2 (change the file format), T284. T159H is the same work as T193.
- To decide: T256 exists twice, as `water.py` (#225) and `water_pinch.py` (#226); keep one.
- To tidy after the open pull requests are in: `TASKS.md` lists T248, T249 and T250 twice (the engine part of all three is done), and `docs/USER_GUIDE.md` and `docs/USER_GUIDE.tr.md` repeat several bullets of section 6.
- Decision numbers: D240–D246 are used. Take D247 or later, or the range of your own session.

## 2026-12-24 — Claude — T168

- Done: 87 pictures of real equipment, covering all 115 equipment subtypes (some share one), shown in the settings window and under Equipment drawing (D247). Models and renderer in `tools/equipment-pictures`.
- Tests: every subtype has a picture and every picture a model; the picture follows the choice and the pointer.
- Next / blockers: the maintainer may send videos; correct the models then.

## 2026-12-24 · T285 · Claude
- done: design report in Results → Documents, as PDF and Word: components, PFD, P&ID, streams, units, balance, equipment, line and instrument lists, materials schedule, calculation steps with equations and sources, messages. Parts can be left out.
- done: wide tables go on landscape pages, and a stream table with many streams is cut into several that repeat the first columns. This also helps the short report.
- checked: web tests, and a real run of the HDA example in Chromium with both files opened (12 pages as PDF, 11 as Word through LibreOffice). Not opened in Microsoft Word.
- limits: the safety dossier keeps its own report; costs are not in the design report yet.
- next: interface of the air cooler unit (T210), then the screen of T318.

## 2026-12-24 — ChatGPT, reviewed by Claude — Runtime functions for the data modules

- Done: `find_emission_factors_json`, `list_mass_transfer_correlations_json`, `evaluate_mass_transfer_correlation_json`, `compare_mass_transfer_correlations_json`, `electrolyte_nrtl_json`, `kinetics_library_json`, `fouling_json`, `diffusion_data_json`, `material_properties_json`, `cost_correlations_json`, `list_tray_correlations_json`, `list_tray_geometry_json`, `evaluate_tray_correlation_json`, `compare_tray_correlations_json`, `catalyst_data_json`.
- Tests: `test_runtime_modules.py` has one case per function. The issues of the tray and catalyst modules now carry `message_key`.
- Next / blockers: screens.

## 2026-12-24 · T210, T159B2 (screens) · Claude
- done: air cooler and filter in the palette with drawings, pictures, hints and settings; solids in the feed settings, stream table, CSV, reports and balance check.
- done: in Turkish, the tag and the name of a unit no longer have the same label.
- checked: web tests, engine tests of the solids, and a real run in Chromium: feed with calcite, filter, air cooler.
- limits: no size distribution on screen; the air cooler does not carry solids; no solids in recycles.
- next: the screen of T318 once its engine part exists (ChatGPT), or T275/T276.

## 2026-12-24 · T323 · Claude
- done: Analysis → Reliability → Data library, for the data modules wired in #262.
- fixed: a check that ran automatically kept the last answer when only the kind of calculation changed; its key now holds the name.
- checked: web tests, and all eight sets with the real engine in Chromium.
- limits: mass transfer correlations, tray equations and electrolyte NRTL need input forms and have no screen yet; a kinetic record cannot be sent to a reactor from here.
- next: T275 or those forms.

## 2026-12-24 · T275 · Claude
- done: subflowsheets: make, open, nest, copy, ungroup and delete blocks; named boundary ports; path above the drawing; list in the explorer; new units, notes and instruments go to the open sheet.
- checked: web tests, schema and model test, and the HDA example with two nested blocks in Chromium: the run gives results in the block and results stay valid after grouping.
- limits: the report draws one sheet with every unit; an instrument on a stream that crosses a boundary keeps one offset for both sheets.
- next: T276 (saved blocks that can be reused).

## 2026-12-24 · T276 · Claude
- done: save a subflowsheet as a block, add it from the palette by click or drag, save it to a file and read it back.
- checked: web tests, and in Chromium the reactor section of the HDA example saved and added to an empty process with its four components.
- limits: blocks live in one browser; copies do not follow later changes; binary parameters are not taken along.
- next: input forms for mass transfer correlations, tray equations and electrolyte NRTL, or the screen of T318 after its engine part.

## 2026-12-24 · T324 · Claude
- done: Analysis tools "Mass transfer coefficients" and "Sieve tray equations"; electrolyte NRTL beside the Pitzer results for NaCl and KCl at 25 °C.
- checked: web tests, and every surface and equation with the real engine in Chromium.
- limits: the tray equations carry a warning, because the ranges of the original papers are not confirmed; parameters of other salts cannot be entered for NRTL yet.
- next: the screen of T318 after its engine part (ChatGPT), T315C.

## 2026-12-24 — ChatGPT — T325
- Done: captured all 212 review items as T326–T537 in TASKS.md; documented scope, priorities, acceptance gates and related work in docs/CHEMCAD_PARITY.md. Cross-checked current main task records, user guide and open PRs. Linked 15 existing tasks rather than duplicating implementation; other scope items are new, partial, audit-first, data or validation.
- Tests: documentation-only; verified 212 unique contiguous task IDs, no collisions with the existing task list, complete one-to-one numbering, group counts and valid status labels. No engine, web or simulation tests run because no code changed.
- PR: #284.
- Next / blockers: retain ongoing original tasks; prioritize P0 thermodynamic/data/solver/validation gaps when assigned. Recheck stacked PRs #271 and #273–#283 before implementation. No pending maintainer decision for recording the backlog.

## 2026-12-24 — ChatGPT — T538
- Done: added T539–T1015 (8 infrastructure tasks, 257 existing/in-flight calculation-specific suites and 212 parity-specific verification/coverage suites) and docs/validation_case_plan.csv with 3,900 unique planned case IDs across the agreed 11 categories. Each suite points to the calculation and its allotted case IDs; no synthetic expected results. docs/VALIDATION_CAMPAIGN.md explains fixture/test requirements and coverage audit.
- Tests: documentation/plan only. Verified 477 unique contiguous new task IDs, 469 suite entries, every T326–T537 referenced once, 3,900 unique case IDs mapped to valid tasks, per-category totals and no collisions with T325 branch. No engine or web test suite executed; the CSV is not executable validation data.
- PR: #285, stacked on #284.
- Next / blockers: land #284 first, sync/retarget #285. Begin audit T539 and fixture schema T540; implement and validate calculations in parallel with their test suites. Independent reference data, authorized CHEMCAD outputs and qualified review may be required; retain not-run/blocked status until evidence is available.

## 2026-12-24 · T315C · Claude
- done: ten benchmark cases with 105 values (D251); the pipe line tool accepts a smooth pipe (roughness 0).
- checked: every case in the tests and with the real engine in Chromium.
- found: the Prandtl–Colebrook friction factor is 2 to 4 % low above Re = 10⁶; Fuller is 6 to 9 % low for krypton in helium. Both are shown as known gaps.
- next: cases for reactors, columns and trays, and DWSIM results; open worked examples with all inputs are hard to find.

## 2026-12-24 · T1040 · Claude · Skills for calculations
- Done: skills `add-calculation` (`check.py`), `validate-calculation` (`mutate.py`) and `stress-flowsheet` (`stress.py`), linked from AGENTS.md §5. Tried on the modules of `main`, on the 15 examples and on the new modules of the open PRs #274–#283.
- Found, not fixed: T1041 (order of units in the HDA template) and T1042 (missing text). In the new modules of #274–#283, `packing_data`, `hydrate`, `solubility_data` and `corrosion` have no screen and no request example; `methane_hydrate_json` and `solubility_data_json` do not answer with `ok` and `issues`; the packing table cites an upload page.
- Tests: the scripts have their own, run in the engine workflow.
- Next / blockers: #274–#283 were merged meanwhile; the points above still have to be fixed in their modules. IDs T326–T1015 are reserved by #284 and #285.

## 2026-12-24 · T318 engine · ChatGPT
- Added runtime.explain_json(run_json) for the existing simulate_json response. Render ordered steps through the trace catalog. Findings point into steps by index and quantity. Diagnostics pair the original issue with suggested checks.
- Checked 44 assistant and trace tests including a reference flash.
- Next / blockers: Claude UI and localization. Specific findings cover energy duty and flash phase only. Other steps retain their existing catalog explanations.

## 2026-12-24 · T159B2 · ChatGPT · Inert solids in recycle loops
- Solved fixed-split inert solid recycles, including mixed feed contributions. Reject singular or ill-conditioned systems. Checked all 28 flowsheet solids tests including a 75% recycle and a zero purge. No live DWSIM test.
- Next / blockers: crystalliser, dryer and cyclone need phase and outlet contracts.

## 2026-12-24 · T187B · ChatGPT · Pitzer brine evaporation and crystallisation on flowsheets
- Added PITZER with water and NaCl or KCl, feed, evaporator, crystallizer and product. 59 electrolyte and brine tests passed, plus 22 reference tests.
- Next / blockers: UI, multisalts, recycles and energy duties remain outside this package.

## 2026-12-24 · T159H · ChatGPT · Lee-Kesler-Plocker mixture equation
- Implemented LKP through the reference Helmholtz phases. 24 tests passed including the NIST teqp methane-nitrogen TREND check and a flowsheet flash.
- Next / blockers: UI and wider phase-equilibrium validation remain.

## 2026-12-24 · T191 · ChatGPT · Hayden-OConnell vapour fugacity
- Added hoc_json with pair contributions, mixture virial, compressibility and log fugacity coefficients. Two tests cover hand arithmetic, mixture consistency and missing pairs.
- Next / blockers: Requires effective pair inputs. No acid chemical theory, pair estimation or flowsheet coupling.

## 2026-12-24 · T195 · ChatGPT · Methane hydrate equilibrium boundary
- Added methane_hydrate_json for forward and inverse methane-water equilibrium interpolation. All 12 tests passed.
- Next / blockers: Pure water and methane only, 273.15 to 293.15 K, no plugging prediction.

## 2026-12-24 · T299 · ChatGPT · Packing geometry and Stichlmair coefficients
- Five sourced random packing records, SI geometry, geometric factor and three friction constants. Both catalog tests passed.
- Next / blockers: T212 connects the records. Vendor geometry and critical wetting tension require independent confirmation.

## 2026-12-24 · T212 · ChatGPT · Select packing by catalog identifier
- Added packing_id resolution in hydraulics and rate columns. 36 tests passed including manual equivalence and conflict handling.
- Next / blockers: Critical wetting tension remains a material input. UI selector pending.

## 2026-12-24 · T300 · ChatGPT · Source attributed pump curve data
- Added pump_catalog_json and curve_id selection for a 2900 rpm water example. Eleven tests passed including the published power check.
- Next / blockers: Illustrative curve only, no certified vendor data.

## 2026-12-24 · T301 · ChatGPT · Compressor maps and operating envelopes
- Added compressor_catalog_json and map_id with Equinor eCalc example lines and SI conversion. Eleven tests passed.
- Next / blockers: Endpoint limits are illustrative only. No certified surge line or trip settings.

## 2026-12-24 · T266 · ChatGPT · Condition-specific corrosion data
- Added corrosion_json with 21 general corrosion class records for three alloys in aerated aqueous sulfuric acid. Six tests passed.
- Next / blockers: No approval, local attack, mixtures or extrapolation. Confirm service conditions against the original source.

## 2026-12-24 · T311 · ChatGPT · Solubility by solvent and temperature
- Added solubility_data_json for naphthalene in four solvents. Three tests passed including an experimental benzene solution check.
- Next / blockers: Limited to the listed systems. No extrapolation or interpolation of discrete observations.

## 2026-12-24 · T1016 · Claude
- done: open pull requests #271 and #274–#285 reviewed, joined with `main` and merged; the engine parts by ChatGPT are marked done with "screen open". Work split and tasks T1017–T1031 recorded.
- checked while reviewing: coefficients of Lee–Kesler–Plöcker against the teqp source, the Hayden–O'Connell equations by hand, the brine and solids balances.
- next: T1017 (browser tests), then T1019, T1020, then the distillation, thermodynamics and solver ranges, coursework subjects first.

## 2026-12-24 · T1017 · Claude
- done: six browser tests with the real engine (column with save and reopen, recycle plant, second run after a change, all views in English and Turkish, phone width) and `browser.yml`; engine tests in parallel in CI.
- checked: all six passed locally in Chrome.
- found by another session: weak tests and one weak source in the data modules of #274–#283, now T1032.
- next: thermodynamic models T326–T345.

## 2026-12-24 · T334, T335, T337 · Claude
- done: Margules, van Laar and Scatchard–Hildebrand in the engine, the regression, the model comparison and the property method page; five validation cases extended or added.
- checked: equations against the textbook form, derivatives numerically, all engine and web tests.
- next: T336 (Flory–Huggins), then T326 (PRSV on the flowsheet).

## 2026-12-24 · T326 · Claude
- done: PRSV in the flowsheet, diagrams, envelope, regression and model comparison; κ1 fitted when the method is loaded (0.1 s per component, kept).
- checked: IAPWS-95 vapour pressures, Gibbs–Duhem, heat capacity against enthalpy, flash drum, CO₂–propane cases.
- next: T336 (Flory–Huggins), T338 (volume translation), then the audits T330, T331, T339–T345.

## 2026-12-24 · T1041, T1042 · Claude
- Done: recycle loops no longer depend on the order of the units in the file (HDA template: 8 of 8 orders solve, 4 of 8 before). The packing table with an upload page as its only source is out; T299 and T212 are blocked until there is a source that can be opened. `invalid_spec` replaced by a code that has a text.
- Next: T326–T345.

## 2026-12-24 · T1025, T1020 · Claude (project)

- File menu and feed editor: feeds from Excel, CSV or pasted cells, with a preview and a table to fill in (D474).
- File menu, unit results, engine errors and the crash screen: prepared report for GitHub (D475); issue templates for wrong results, bugs and ideas.
- Tests: units, decimal marks, both table directions, mass and mole flows with hand-calculated values, a real .xlsx file, the results file of this app read back; the link carries exactly the text shown. Both windows opened in Chrome with the real engine.

## 2026-12-24 · T1022, T1023 · Claude (project)

- Load: views and languages load when needed, budget in CI (D476).
- Accessibility: contrast, names, target sizes and keyboard; axe-core in the browser tests (D477).
- Open: a test with a real screen reader; the engine download.

## 2026-12-24 · T1018, T1030 · Claude (project)

- Weekly workflows for Firefox and WebKit and for packages (D478).

## 2026-12-24 · T329, T330, T331, T336, T338 · Claude
- Done: property methods BWRS, TCPR (translated Peng–Robinson) and FLORY, and LKP on the property page; audits of API-SRK and modified SRK (D405); calculator for polymer solutions in Analysis → Mixture (D406).
- Next: T332 and T339–T345.

## 2026-12-24 · T332, T339–T341, T343 · Claude
- Property methods "Your own K-values" and Grayson–Streed; a choice of method for enthalpy, entropy and volume beside every equilibrium method (D407).
- Next in this group: T342 (GERG-2008 on the flowsheet), T344/T345 (model and parameters per unit), then report to the coordinator.

## 2026-12-24 · T342 · Claude
- Property method GERG-2008 with phase equilibrium on the flowsheet, checked against `teqp` (D408). Next: T344/T345.

## 2026-12-24 · T379, T380, T381, T384, T385, T387 · Claude
- done: flowsheet unit "Column, rate-based" (`rate_stage.py`, `unit_models/rate_columns.py`): trays, random or structured packing with separate temperatures of vapour and liquid, Maxwell–Stefan films and heat transfer; absorber, stripper or distillation with up to three feeds.
- checked: published coefficients for a structured packing, equilibrium limit, Colburn's transfer units, wet-bulb temperature, the older rate-based tool, second order in the slice height. Also added to T382: Treybal's adiabatic absorber.
- limits: no published column with measured profiles compared; low-flux coefficients; sieve trays only.
- next in this group: T389 to T391 and T393 (sources first), then T395.

## 2026-12-24 · T382, T383, T386, T388, T394 · Claude
- done: flowsheet units "Column, general" and "Reactive distillation" (`stage_column.py`, `unit_models/stage_columns.py`): one Newton solver for absorber, stripper, reboiled absorber, refluxed stripper, distillation and reaction; Murphree efficiency; pressure from tray or packing hydraulics. Example "Acetone absorber and stripper with water recycle".
- checked: the bubble-point column, Kremser with Lewis's efficiency, the contact column, tray drop by hand, chemical equilibrium at large holdup; stress run with recycle.
- limits: with an equation of state a low Murphree efficiency can leave a vapour too cold to exist; the column then does not converge and says so. No published reactive or adiabatic case with complete data in an open source.
- next in this group: rate-based columns (T379 to T381, T384, T385, T387), then tray and packing correlations (T389 to T391, T393), then T395.

## 2026-12-24 · T344, T345 · Claude
- Property method and parameters per unit (D409), on the Thermodynamics page under "Applies to". With this the group T326–T345 is finished except what other tasks hold: T327 (PSRK mixture derivatives) and T333 (Hayden–O'Connell on the flowsheet).

## 2026-12-24 · T327 · Claude
- PSRK as a property method (D410); T110b and T192 closed with it. The group T326–T345 is done except T333 (Hayden–O'Connell on the flowsheet): the source and what it needs are in its row of TASKS.md.
- Next groups for Claude: distillation T379–T395, solver T510–T520, data T360–T378, electrolytes T346–T359.

## 2026-12-24 · T1029 · Claude (general gaps)
- done: files, results and schemas of 0.1.0 to 0.1.3 and of today; upgrade steps in the engine and the web app (none needed yet); a file of a newer version is named as such.
- checked: all 18 kept files reproduce their old results.
- with every release: run `engine/scripts/keep_saved_files.py`.
- next: the screens of T1027 and T318.

## 2026-12-24 · T1027, T1032 · Claude (general gaps)
- done: Analysis tool "Methane hydrate"; data library sets "Solubility of a solid" and "Corrosion in sulphuric acid"; published example curves in the pump and compressor tools; examples in `docs/engine-requests.md`.
- LKP was already on the property method page.
- checked: engine and web tests, all four screens opened with the real engine.
- next: T318 (explanations beside the messages), T1025.

## 2026-12-24 · T318 · Claude (project)

- Messages (bottom panel and Results summary) show "What to look at"; calculation steps show what the number means, in both languages (D473).
- Fixed on the way: Run on a new, empty document showed a Python traceback.
- Tests: every id the engine can send has a text in both locales; the closest end of an exchanger; the empty flowsheet; the screen with a scripted engine. Opened with the real engine in Chrome.

## 2026-12-24 · T418 · Claude (Duet)
- done: double-pipe exchanger, sizing and rating: Analysis tool and geometry type of the flowsheet's exchanger (D500, D501).
- checked: engine and web tests; the form's own requests answered by the real calculator. Not opened in a browser before the merge.
- limits: no fins, no phase change, one tube per pipe. The loss per hairpin is an assumption.
- status rows of T418 and later are updated in `TASKS.md` once #284 has brought them to `main`.
- next: T422 (plate geometry in the flowsheet), T423.

## 2026-12-24 · T422, T423 · Claude (Duet)
- done: the flowsheet's heat exchanger takes chevron plates or a Bell–Delaware bundle as its geometry. With the bundle, leakage and bypass now also correct the shell-side pressure drop; the older `bell` option corrects only the film coefficient and stays as it is.
- checked: against the separate calculators on the toluene cooler; web tests of the settings.
- limits: single phase; no vibration result on the flowsheet, only its warnings.
- next: T428, T429, T421 (condensing and boiling).

## 2026-12-24 · T428, T429, T421 (coefficients) · Claude (Duet)
- done: Analysis tool "Condensing and boiling": six services, eleven published methods from `ht`, local values along the quality, pressure drop, critical heat flux, heat balance of the quality change.
- checked: Incropera et al., examples 10.1, 10.3 and 10.4.
- open, T421: condensation between plates has no method in our libraries, and the two-phase friction between plates is an estimate. Needs a source with its equations; leave T421 open for these two parts.
- next: T425 to T427 (reboilers), which use these coefficients.

## 2026-12-24 · T425, T426, T427 · Claude (Duet)
- done: Analysis tool "Reboilers": kettle (pool boiling, bundle critical flux, entrainment), vertical thermosiphon (circulation from the pressure balance, coupled with the heat transfer along the tubes) and forced circulation (no rating mode existed; the pump's share is given).
- checked: Towler and Sinnott, example 12.11, for the kettle; balances and limits for the vertical types.
- open: no published circulation case with complete data, no critical flux in vertical tubes (both stated in the tool).
- next: T424 (air cooler with a fixed bundle), T431, T432, then T419, T420.

## 2026-12-24 · T419, T420, T424, T431, T432 · Claude (Duet)
- done: units described as data (D502); fired heater, multistream exchanger and multiple-effect evaporator on the flowsheet; the air cooler rates a bundle of given width.
- checked: LNG cold box of a published dual mixed refrigerant plant (U·A within 0.9 % and 6 %); balances of every unit.
- heat transfer (T418 to T432) is finished but for T421 (condensation between plates, two-phase friction between plates: no source yet) and T430 (linked).
- next: reactors, T407 to T414 and T417.

## 2026-12-24 · T407 to T411, T417 · Claude (Duet)
- done: packed bed, fluidised bed, trickle bed and gas–liquid reactor on the flowsheet, with the rate laws of the kinetic reactors, property-package properties, transfer limits and catalyst decay.
- checked: Levenspiel, examples 18.4, 22.1 and 24.6; the older calculators; exact limits.
- TASKS.md: status of my finished heat and reactor tasks brought up to date.
- next: T412, T413 (polymerization), T414 (several reactions).

## 2026-12-24 · T412, T413, T414 · Claude (Duet)
- done: Analysis tools "Polymerization" (free-radical and step growth, moments and distribution) and "Kinetics of several reactions" (scheme and data as text, weighted least squares, intervals, correlations, identifiability from the singular values).
- checked: exact limits, Mayo, Flory; the α-pinene benchmark.
- limits: no gel effect, no copolymers, no measured distribution to compare with.
- reactors (T407 to T417) are finished but for the linked T415 and T416. Next: hydraulics, T456 to T470.

## 2026-12-24 · T360 to T364 · Claude
- done: k_ij (PR, SRK), NRTL, Wilson and UNIQUAC parameters of 1,642 pairs, fitted to the NIST ThermoML archive; new Validation Center case ethanol, ethylene glycol and water.
- `engine/scripts/thermoml.py` reads the archive and joins it to points; use it for T365 to T378 too (densities, viscosities, Henry constants, solubility, diffusion, surface tension are all in it).
- checked: articles left out, 151 ternary data sets, the regression tool of the engine.
- Next / blockers: T366 (NRTL with a_ij), T367 (PC-SAFT, CPA), T368 (Henry), T365, T369 to T378. No blocker.

## 2026-12-24 · T367, T368 · Claude
- done: k_ij for 160 PC-SAFT and 352 CPA pairs, Henry's constants for 450 pairs, all from the ThermoML archive.
- checked: articles left out of the fit (CPA); an evaluation of nitrogen solubilities; Peng–Robinson with k_ij from other articles.
- Next / blockers: T366, T365, T369 to T378.

## 2026-12-24 · T371 to T376 · Claude
- Done: `scripts/build_property_fits.py` compares the pure liquids with the ThermoML measurements and corrects 469 properties (`data/property_fits.py`): 103 viscosities (Letsou–Stiel was wrong by a factor of 2 in the median), 229 densities, 62 heat capacities, 39 vapour pressures (N,N-dimethylacetamide was 80 % too high), 19 surface tensions, 11 conductivities, 6 heats of vaporisation. `scripts/build_mixture_fits.py` and `adapters/mixture_rules.py`: terms for 989 viscosity, 212 surface tension and 6 conductivity pairs, on top of the rules of `adapters/transport.py`; this also closes T1272. Binary parameters (T360) fitted again, because vapour pressures changed.
- Order to rebuild: `build_property_fits.py`, `build_mixture_fits.py` (10 s each), then `build_vle_parameters.py` (9 min).
- Open: gas viscosity and conductivity have almost no data in the archive; points above 1.1 MPa are skipped; mixture conductivity has 7 pairs only.
- T522: two more ternary cases in `validation/`. Next: T366 (temperature-dependent NRTL), T365, T377, T378.

## 2026-12-24 · T515, T516 (part 1) · Claude (solver)
- done: checked flash for the activity models (D451): azeotropes, P–VF to round-off, P–S with two phases; P–S fallback for the cubic equations.
- found: with PR and SRK, hexane–water at 350 K and 2.85 bar is reported 74 % vapour although it is two liquids; the three-phase units miss it too.
- next: T514, a stability search that finds the second liquid, first for the three-phase units, then for every stream.

## 2026-12-24 · T514, T515, T516 (part 2) · Claude (solver)
- done: search for two liquids in every stream (D452); three-phase energy and entropy flashes; decanter and three-phase flash with equations of state; the drum of T1294.
- open: T1070 (cryogenic mixtures). T1290 and T1294 are done (PR #335, D455).
- next: T286, T511, T512: all streams as unknowns.

## 2026-12-24 · T286, T511, T512 · Claude (solver)
- done: all streams as unknowns with exact derivatives of the simple units (D453); choice in the Simultaneous solution tool.
- open: exact derivatives for columns, reactors and compressors, if speed ever asks for them.
- next: T519, solids and salt solutions in the simultaneous solver.

## 2026-12-24 · T456, T457, T458, T463, T464 · Claude (Duet)
- done: Analysis tool "Pressure network": one Newton solver for liquid, compressible gas and two-phase lines with pumps, check valves and reverse flow.
- checked: Çengel example 8-8, the older liquid solver, `fluids`, step-by-step integration, closed solutions for pump arrangements.
- open: no published gas or two-phase network with complete data.
- next: T460 to T462, T467, T468 on the flowsheet; T459, T466; T465 needs a source.

## 2026-12-24 · T459 to T462, T465 to T468 · Claude (Duet)
- done: flowsheet units pump with curve, compressor with map, control valve (Kv) and header with lines; Analysis tools for pipe transients, flow meters and the steam-jet ejector. Units can now have tables of numbers (`tables` in `unit_models`, `RowsEditor` in the web app).
- checked: IEC 60534 examples 1 and 3, measured water hammer (Adelaide), Geankoplis 3.2-2, Chen and Sun (1997), exact limits and balances.
- hydraulics (T456 to T470) is finished but for the linked T469 and T470. Next: solids, T433 to T449.

## 2026-12-24 · T433, T435 to T449 · Claude (Duet)
- done: particle sizes in the feed editor and the stream table; solids carried with the fluid through units that sort, make, grind or dry them, in recycles too; 14 units of the new group Solids; filter cycle and area for the filter of the flowsheet.
- checked: worked examples of Coulson and Richardson, Geankoplis, the EPA cost manual and NPTEL; list and differences in `docs/VALIDATION.md`.
- open: pictures of the new equipment (they use the nearest existing ones); a published hydrocyclone case with every input.
- T434 is linked and stays with its owner.
- next: economics, T502 to T509.

## 2026-12-24 · T1290 · Claude (distillation)
- done: two liquids on the stages of the general column (option, share in the profile table, example with decanter); `two_liquids.py` splits a liquid, `stage_column.py` combines the derivatives.
- open: T1033, ProSim's dehydration column. With its published streams no dry steady state exists here; the closed flowsheet is the next step.
- group T379 to T395 is finished; the next group has its own thread.

## 2026-12-24 · T389 to T391, T393 · Claude (distillation)
- done: six more tray equations (Analysis, "Tray equations"), the set "Structured packings" in the data library, and the surface of a structured packing (gauze, steel, plastic) in the rate-based column.
- open: flooding and entrainment of valve and bubble-cap trays, weep rate, more corrugation sizes; all wait for a source that can be opened.
- next: T395. The columns assume one liquid; plan: an effective fugacity of the split liquid in `stage_column.py`.

## 2026-12-24 · T502 to T509 · Claude (Duet)
- done: open price data for 41 kinds of equipment (`data/netl_costs.py`), Analysis tools "Equipment price and installation", "Operating and maintenance cost" and "Economic uncertainty"; the flowsheet estimate prices crushers, mills, bag filters, dryers, evaporators, fired heaters and three reactor types; the plant total `economics.annualised_cost` for the optimiser.
- checked: the worked examples of the NETL report and of the EPA cost manual, exact moments, a cost scan; differences between sources in `docs/VALIDATION.md`.
- limits of earlier topics, also in `docs/VALIDATION.md`: no published gas or two-phase network with complete data (T457); IEC 60534 example 3 differs by 3 % because its pipe diameter differs from ours; polymerization has no gel effect, so conversions above 20 % in bulk come out too low (T412).
- open: prices of cyclones, precipitators, thickeners, screens, centrifuges, crystallisers, tunnel dryers and fluidised beds.
- next: batch, T396 to T406.

## 2026-12-24 · T1026 · Claude
- File → Open reads `.dwxmz` and `.dwxml` (`web/src/dwsim/read.ts`) and lists what to check (`DwsimSummary.tsx`); tests with a flowsheet written by hand (`sample.ts`).
- Engine: a zero-order step stops with its reactant (`adapters/kinetics.py`); before, only the balance warning told.
- Open: rigorous columns, rate laws with partial pressure or fugacity basis, several pipe sections of different diameter (kept as feeds with a note).

## 2026-12-24 · T1021 · Claude (general gaps)

- The theory manual is complete: `docs/THEORY_PHASE_EQUILIBRIUM.md` (all 24 property methods, flash, Henry's law) and `docs/THEORY_UNITS.md` (all 63 unit types, recycles), with Turkish versions and links between the parts.
- A test asks for an entry for every property method and unit type, so a new unit needs its lines in the manual.

## 2026-12-24 · T1031 · Claude (general gaps)

- *Analysis → Learn → Worked problems*: six course exercises, the solution by hand beside the program's result; each opens as a flowsheet.
- Largest difference between hand and program: 2 % (minimum reflux ratio and condenser duty).

## 2026-12-24 · T1028 · Claude (general gaps)

- Draft of the JOSS paper (`paper/paper.md`, `paper/paper.bib`), about 1,080 words; nothing submitted.

## 2026-12-24 · Pressure search · Claude (general gaps)

- A search for a pressure that does not exist could end with an error of `chemicals` instead of a `ValueError`, depending on the last digits of the processor; one test failed in one CI run. All failures of `thermo` in the search are a `ValueError` now.

## 2026-12-24 · Engine tests in four parts · Claude (general gaps)

- `.github/workflows/engine.yml`: the suite is split with `pytest --shard k/4`; no test was left out.

## 2026-12-24 · T1019 · Claude (general gaps)
- done: crash screen for a view, a tool and the whole page, with save, retry and reload (`web/src/components/CrashScreen.tsx`).
- checked: Vitest; `e2e/crash.spec.ts` in Chrome with a stored flowsheet that cannot be drawn.
- next: T1029 (file compatibility), then the screens of T1027 and T318.

## 2026-12-24 · T396 to T406 · Claude (Duet)
- done: Analysis tools "Batch rectifier" (stages with energy balances and liquid holdup, steps with ending conditions, changing reflux, purity control, cuts) and "Best batch cycle"; the batch reactor takes feeds, a withdrawal, a jacket or coil with coolant holdup and control, and a changing volume (`semibatch.py`).
- web: calculators can have stacked rows (one block per row, settings that show only where they apply), a component choice and charts of all components.
- checked: a published ethanol and water batch, the start-up of Fogler's reactor from the COMSOL library, exact limits and balances; `docs/VALIDATION.md`.
- limits: one liquid phase, uniform pressure, no heat of the metal in the column.
- next: dynamics, T471 to T490.

## 2026-12-24 · T770 to T808 (tests of heat transfer) · Claude (Duet, third session)
- done: 37 suites closed and 39 linked to their evidence in `docs/validation_case_plan.csv` (255 of 300 cases; the others have a reason); 130 new tests in `test_val_heat_streams.py` and `test_val_heat_equipment.py`; three new cases in the Validation Center.
- wrong results found and fixed: the water dew point of flue gas was 0.7 to 1.3 K low; the Bell–Delaware calculator stopped with zero clearances.
- found outside this range, not changed: T1260 (liquid enthalpy with activity models) and T1261 (GERG-2008 and liquid water).
- blocked: T796 waits for T421 (plates with two phases), T808 for T530 (measured exchanger).
- next: reactors, T734 to T769, then hydraulics, T809 to T849.

## 2026-12-24 · T471 to T490, T534 · Claude (Duet)
- done: Analysis tool "Dynamic plant with inventories" (`dynamic_plant.py`, package `inventory/`): own index-1 DAE solver with error control and events; vessels, tanks, reactors, exchangers and columns with material and energy inventories; valves driven by pressure, PID with derivative and back-calculation, cascades, dead time, conditions that switch or end the run. The start is the solved flowsheet.
- audit of the older "Dynamic flowsheet" (T484, T486, T487, T490): it keeps its PI controllers with a clamped integral, measurement delay and timed changes; units there respond at once. Its files stay valid; derivative action, conditions and inventories are in the new tool.
- checked: Skogestad's column A, exact solutions, the steady-state solver; `docs/VALIDATION.md`.
- limits: no reverse flow, one liquid phase, total condensers only.
- next: safety, T491 to T499 without the blocked T492 and T495.

## 2026-12-24 · T491, T493, T494, T496 to T499 · Claude (Duet)
- done: Analysis tools "Relief orifice for any fluid", "Relief valve with its lines", "Bursting disc", "Flare and vent header" and "Letting down a vessel" (`calc/expansion.py`, `calc/relief.py`, `calc/blowdown.py`).
- audit of the older relief tool (T497, T498): it takes the back pressure as given and a disc only as the factor 0.9; it stays for gas, liquid and fire cases, the new tools calculate the lines and the disc.
- blocked: T492, T495, T500 and T501, independent expert review required.
- checked: exact equations, a NASA table, makers' examples, a blowdown experiment; `docs/VALIDATION.md`.
- next: test tasks of these topics (campaign cases of T396 to T406, T471 to T499, T534).

## 2026-12-24 · T734 to T769 (tests of reactors) · Claude (Duet, third session)
- done: 35 of 36 suites closed (207 of 300 cases linked, the others have a reason); `test_val_reactors.py` with published examples of Fogler and Levenspiel, JANAF tables and measured ammonia equilibria; two new cases in the Validation Center.
- no wrong result was found in the reactors. Differences kept in `docs/VALIDATION.md`: ammonia 3 to 7 % low at 300 atm, the fluidised bed 17 % against 20 % calculated and 22 % measured.
- blocked: T769 waits for T529 (measured beds).
- next: hydraulics, T809 to T849.

## 2026-12-24 · T809 to T849 (tests of hydraulics) · Claude (Duet, third session)
- done: 39 of 41 suites closed (209 of 300 cases linked, the others have a reason); `test_val_hydraulics.py` with reference equations of state for machines and valves and published examples for turbine, intercooled compressor, gas line, loops and separator; two new cases in the Validation Center.
- found and fixed: the pipe unit stopped with liquid water and IF97; a pump or compressor that lowers the pressure and a valve that raises it now warn.
- found, not changed: T1262 (a roughness that is not given means smooth in some tools and steel in others), T1263 (IF97 in the hydraulic tools).
- blocked: T848 waits for T531 (measured machines), T849 for T532 (measured two-phase flow).
- the share of this session (T734 to T849) is complete except for the five suites that wait: T769, T796, T808, T848, T849.

## 2026-12-24 · T450 to T455, T667 to T672 · Claude (Duet, second thread)
- done: gas membrane, reverse osmosis and adsorption beds on the flowsheet; calculator "Adsorption of a mixture"; example of a two-stage CO₂ plant; units described as data can ask for one number per component.
- checked: Geankoplis (gas membranes and reverse osmosis), a CHEMCAD plant from a paper, a measured brackish-water plant, 16 measured gas mixtures on activated carbon. Six new cases in the Validation Center.
- open: no published adsorption cycle with every input; regeneration is taken as complete. Prices of membranes and adsorbents are not in the cost data.
- next: T529 to T533 and T536 (independent validation), then the solids and economics test tasks.

## 2026-12-24 — Claude (Duet, thread B) — T529 to T533, T536
- Done: packed and fluidised beds, exchangers, pump, compressor, two-phase line, cyclone, hydrocyclone and purchase prices compared with measurements and quotations that the engine was not built from; four new cases in the Validation Center (packed and fluidised beds can now be used in cases).
- Tests: `test_measured_equipment.py`; misses are asserted with their size, `docs/VALIDATION.md` lists them.
- Known gaps: Plitt's split for a dilute slurry, Lapple's fixed eight velocity heads, small vessels and compressors in Turton's prices.
- Next: T913 to T940, T885 to T912.

## 2026-12-24 — Claude (Duet, thread B) — T885–T912, T913–T940
- Done: the 300 cases VAL-SL and VAL-EC are linked to a test each; two new test files (`test_val_solids.py`, `test_val_economics.py`) fill what the audit found missing. Two faults found and fixed (D561): the sizes of mixed solids, and a mixer of solids and liquid at one temperature that did not converge.
- Tests: OpenStax and Excel examples for NPV, IRR and depreciation, IRS table A-1 for 3, 10, 15 and 20 years, plants and loans rebuilt by a second program; solids at second conditions against sums, linear equations and limits.
- Next / blockers: no measured case with all inputs was found for the bag filter, the precipitator, the thickener and the trickle bed.

## 2026-12-24 · T720 to T730, T864 to T884, T994 to T1004 (tests of batch, dynamics and relief) · Claude (Duet)
- done: 283 of 317 cases linked; `test_val_batch.py`, `test_val_dynamics.py`, `test_val_relief.py`.
- found and fixed: slow integration with absent components (exchanger example 88 s to 3 s), a tank that runs empty, dead-time lines in series, a wrong column title in the flare header tool.
- differences kept in `docs/VALIDATION.md`: flashing water 3 to 6 % below IAPWS-95 with Peng and Robinson's equation.
- blocked: T995, T998, T1003, T1004 wait for an independent expert, like T492, T495, T500, T501.
- the share of this session (T396 to T406, T471 to T501, T534 and their tests) is complete except for the blocked tasks.

## 2026-12-24 · T1262, T1263 · Claude (Duet, third session)
- done: water and steam of IF97 in the line, pump, network, economic diameter, tank and relief tools; every line result shows the roughness it used, new pipes and headers are placed with 0.046 mm (D613). Results of saved files do not change.
- changed: a vapour that is still dry in the throat of a relief nozzle takes the discharge coefficient 0.975 of a gas; before, wetness behind the throat was enough for 0.85.
- open: relief lines refuse steam that would be wet behind the device.
- done: T769, T808, T848 and T849 closed with the measurements of T529 to T532 (25 of 29 cases linked, the others have a reason).
- blocked: T796 waits for T421 (condensation and two-phase friction between plates). It is the only open row of T734 to T849.

## 2026-12-24 · T850 to T863 (tests of process control) · Claude (Duet)
- done: all 126 cases linked; `test_val_control.py` compares loops with the inverse Laplace transform and with published settings, margins and integrated errors.
- found and fixed (D507): controller moves entered the vessels as a slope, unlimited margins for very slow processes, coarse steps of the PID loop, rounded sensor dead times, meaningless overshoot of a value that returns.
- also: results show "Orifice area" without the hint for an empty field.
- checked on the site: relief orifice, relief valve with lines, bursting disc and letting down a vessel give the numbers of the engine here.

## 2026-12-24 · T395, T526 to T528, T676 to T712, T718, T719, T731 to T733 · Claude (Duet, thread F)
- done: five new cases in the Validation Center (two field tests of oil absorbers, a butane splitter with plant data, a CHEMCAD depropanizer, a decanter of an ethanol plant); measured heights of sheet packings; 184 of 215 planned column cases linked, the others have a reason.
- new: a warning where the liquid on a stage would split into two (`liquid_stability.py`, D590); cases can be written in °F and lbmol/h.
- open: T1290 (stages with two liquids), T1291 (wetted share of sheet packings), T1292 (duties of the shortcut column with a vapour distillate); T702 waits for T392 and T393, T713 to T717 for T389 to T393.

## 2026-12-24 · T1260, T1261, T1270 · Claude (Duet, thread D, interim shift)
- done: liquid enthalpy of the activity-coefficient packages from liquid data (`adapters/liquid_enthalpy.py`); GERG-2008 names liquid water a liquid and skips roots between the phases; an equation of state with the enthalpy of another method recognises a superheated vapour; P–S flashes of mixtures have a second way when `thermo` fails.
- results that change: heating and cooling of liquids with activity models, see D660.
- checked: reference equations of state, IF97, calorimetry in the NIST WebBook; `docs/VALIDATION.md`, one new case in the Validation Center.
- tests that held values of the older enthalpies now compare with independent ones: Fogler's propylene glycol reactor (its published 337 K uses a heat of reaction of −84.7 kJ/mol; tabulated formation enthalpies give −91.9 and 341 K), a dryer of Geankoplis, a toluene cooler. Six kept files are listed in `test_saved_files.CORRECTED`.
- the dynamic plant integrates with 3e-7 instead of 1e-6: its energy balance drifted by up to 2e-5 with few steps.
- found, not changed: T1271.
- known limits: ideal-gas vapour under pressure; pairs of acids in the vapour; PR and SRK with liquid water (named in the app).
- next: T371, T374 to T376.

## 2026-12-24 · T352, T353, T354, T356, T357 · Claude (Duet, thread E)
- done: Analysis tools "Amine gas sweetening", "Sour water", "Gas drying with glycol (TEG)" and "Freezing out: dry ice and other solids" (`calc/acid_gas.py`, `calc/glycol.py`, `calc/solid_flash.py`).
- checked: measurements for amines, TEG and frost points, printed output of two other programs; list, misses and gaps in `docs/VALIDATION.md`.
- not checked: H₂S over MDEA (T1282), dry ice from liquid methane, sour water against measurements.

## 2026-12-24 · T346, T348, T349, T350 · Claude (Duet, thread E)
- done: Analysis tools "Brine evaporator and crystalliser with heat" (`calc/electrolyte_flash.py`) and "Electrolyte parameters from measurements" (`calc/electrolyte_fit.py`); electrolyte NRTL for 15 more electrolytes (`data/hamer_wu.py`); speciation checked against pH standards.
- not done: T351 and T359. The heat of crystals exists in `calc/electrolyte_flash.py` (`Brine.heat`), but the flowsheet's brine unit does not use it; that belongs to T347.
- not checked: heats against calorimetry beyond the heats of solution of NaCl and KCl.

## 2026-12-24 · T513, T517, T518, T520, T535, T1024 and tests T941 to T944, T951, T957 to T973, T975, T1008, T1012, T1013, T1015 · Claude (Duet, thread G)
- done: plants of 48, 98 and 198 units with coupled recycles against exact balances; steadier and faster recycles (D640, D641); messages for loops without a steady state (D642); steady states of a stirred tank and of loops (D643); optimiser (D644); pipes are routed twice as fast and only near a moved unit.
- found and fixed: an extrapolated stream could end a run; Newton accepted a loop from which nothing leaves; a tank whose feed lights by itself did not solve; a target at its bound was reported as "no solution".
- tests: 170 of 217 planned cases of these suites are linked, the others have a reason.
- differences: Broyden needs 16 instead of 11 passes in the HDA template since the enthalpy flash changed in the last digits, Wegstein 11 instead of 14; the results are the same.
- open: T1230. T511, T512, T519 are untouched and stay with the project session (T286A).
- next / blockers: none.

## 2026-12-24 · T374, T375, T376 · Claude (Duet, thread D, interim shift)
- done: effect of pressure on density, viscosity and conductivity; mixing rules that give a pure component its own value; surface tension of water with alcohols, acids and ketones; viscosity of aqueous mixtures, which was missing.
- checked: 36 states of 17 fluids, air to 200 bar, measured surface tensions of ethanol and water; `docs/VALIDATION.md`.
- open: T1272 (viscosity of water with alcohols), measured conductivities of liquid mixtures.
- next: the data tasks T365, T367 to T370, T372, T373.

## 2026-12-24 · T366 · Claude (property data)
- found: NRTL with τ = b/T gave heats of mixing that were off by half; methanol and water released no heat but took it up.
- done: τ = a + b/T for 369 pairs, 183 of them fitted to measured heats of mixing too; a_ij and a_ji are columns of the parameter table (D434).
- open: the fit tool still fits b_ij only.
- next: T377, T378.

## 2026-12-24 · T377, T378 · Claude (property data)
- done: measured diffusion coefficients of 100 pairs and solubilities of 86 solids in the data library (Analysis), each with its article (D436).
- found: two articles of the archive give diffusion coefficients that are wrong by powers of ten.
- next / blockers: T360 to T378 are finished; T1273 (boiling points without a second source) is open.

## 2026-12-24 · T365 · Claude (property data)
- done: both UNIFAC tables compared with 1,528 measured mixtures; eleven published interactions that miss the measurements are replaced by those of UNIFAC 2.0, with a note (D435).
- open: groups for refrigerants, dissolved gases, furan, pyrrole and anhydrides do not exist in either table.

## 2026-12-24 · T371 · Claude (Duet, thread D, interim shift)
- found: the engine used entered property equations but could not fit one; only binary VLE and kinetics had a fit.
- done: `property_fit` on the Analysis page: ten equations, three kinds of weights, standard errors, intervals, band of the curve, checks for outliers and for a wrong shape.
- open: the constants are copied to *Property data* by hand; a button would save that.

## 2026-12-24 · T372, T373 · Claude (Duet, thread D, interim shift)
- found by an audit of the component index: liquid heat capacities 30 to 60 % too low for liquids without C and H together, phenol 4 times and phenanthrene 800 times too high, gas values of metal halides 2 to 4 times too high; Tc of phenanthrene 0.869 K, wrong Tc of diphenylamine and maleic acid; four boiling points measured in vacuum.
- done: corrected in one place, lists rebuilt with `build_correlation_methods.py`.
- open: T1273, constants for which the tables disagree.

## 2026-12-24 · T369, T370 · Claude (Duet, thread D, interim shift)
- done: `build_formation.py` uses measured enthalpies and entropies of the liquid (CRC, NIST WebBook) before Joback's estimate.
- found: the WebBook table of `chemicals` has −1,442 kJ/mol for liquid methyl palmitate, twice the right size; refused.
- open: T365, T367, T368 were not started. No open source with data that the engine lacks was opened for them.

## 2026-12-24 · T521, T523 to T525, T547 to T560, T627 to T652, T674, T675 · Claude (Duet, thread F)
- done: six new cases in the Validation Center (dew points of a natural gas, CO₂ and water to 17.5 MPa, a boiling pair of liquids, two natural gas densities, pH of the carbonate buffer); 457 of 696 planned cases of 59 suites (T547 to T586, T627 to T652, T674, T675) linked, the others have a reason. A suite with less than half of its cases linked stays todo (12 of these, and T691, T703, T705).
- found and fixed (T1293, D592): the dense gas of a flash above about 10 MPa was lost.
- new: drums warn when their liquid would split (D593); a bubble case can have `"liquids": 2`.
- open: T1294 (drum with two liquids), T1295 (PSRK above the critical point).
- next / blockers: T563, T565 to T567, T570 to T573, T582, T587 to T626 and T653 to T673 are not audited yet; those that rest on the heat capacity or duty of liquids should wait for T1260.

## 2026-12-24 · T945 to T950, T952 to T956, T974, T976 to T993 (tests of whole flowsheets, balances, environment, checks) · Claude (Duet, thread L)
- done: 230 of 240 planned cases linked; new `test_val_plants.py`, `test_val_balances.py`, `test_val_environment.py`, `web/e2e/native.spec.ts`; the engine is held against a record of DWSIM on every pull request (D760).
- found: no fault in the engine. Differences to DWSIM are listed in `docs/VALIDATION.md`.
- open: independent safety review of the relief tool (T978); T1005 is blocked by T286/T510.
- next / blockers: none.

## 2026-12-24 · T539 to T541 · Claude (test infrastructure)
- done: recorded coverage, a report of every planned case after each run, JSON Schema for the cases of the Validation Center, `pytest --suite T572`, `--suite VAL-TH-0001`, `--check negative`. How to use them: `docs/VALIDATION_CAMPAIGN.md`.
- record of 24 December: 981 public functions, all entered by a test or explained; 3,029 of 3,900 planned cases passed in the engine tests, 30 run with the web tests, 841 have no test. The 2,498 distinct links are the number to quote, because some cases share a test.
- found: one link to a test that no longer existed (VAL-ST-0448, now `[dense]`), 14 functions without a test (tested now in `test_val_remaining.py`), four functions that nothing called (`inventory/fluid.solve_temperature`, `particles.scaled`, `pitzer.Solution.osmotic_coefficient`, `pressure_equipment.pipe_friction`; removed), and test processes that blocked each other (D492): the suite computes less than half as long now.
- open: T1033, about 100 specifications that no solved test uses.
- next / blockers: T542, T545, then T543, T544, T546.

## 2026-12-24 · T542, T544, T545 · Claude (test infrastructure)
- done: `opd compare` against the stream table of another program, the stress campaign and its weekly workflow (`campaign.yml`), budgets for time and memory.
- checked: 182 runs of 135 distinct flowsheet problems and 33 repeated calculator requests, no defect; grids of the gas line and the rate-based column converge with orders 1.97 and 2.03 (theory 2); plants of 48, 98 and 198 units solve in 1.8, 2.2 and 4.5 s.
- found: against CHEMCAD the hydrogen dissolved in the light ends of the HDA plant is up to 72 % off, a trace flow; temperatures are within 1 K for 21 of 22 streams, enthalpy changes within 0.2 %.
- next / blockers: T546, T543. The weekly run needs no secret and no new permission.

## 2026-12-24 · T543, T546 · Claude (test infrastructure)
- done: the coverage of the campaign in the Validation Center, by category and calculation, and `docs/VALIDATION_REPORT.md`, both from one recorded run of `main` (468bf1b): 5,967 tests passed, 15 skipped; 3,029 of 3,900 planned cases passed, by 2,471 distinct tests.
- open, named in the report: 809 planned cases without a test, 32 that wait for an independent expert (T492, T495, T500, T501), 168 of 1,186 published values outside their limits with a stated cause.
- next / blockers: T1033; renew the report for the next release (`docs/VALIDATION_CAMPAIGN.md`).

## 2026-12-24 · T519, T347, T351, T1014 · Claude
- done: the simultaneous solver takes solids (mass of every size class) and salt solutions (water, dissolved salt, crystals) as unknowns, with design targets. PITZER flowsheets can hold mixers, splitters, filters, heaters and recycles, NaCl and KCl together, and give heat duties.
- found and fixed: the size classes that a design input moves; round-off in the vapour share of a stream; solids of units with a method of their own in the simultaneous solver.
- on the screen: property method "Salt solutions (Pitzer)", brine evaporator and brine crystalliser, a suggestion of the method for these components, example `salt-works-recycle`.
- not done: other salts (hydrates, salts without a common ion). Not tried with the engine in a browser; the screen was looked at without it.
- next / blockers: none.

## 2026-12-24 · T588 to T594, T596 to T607 · Claude (Duet, thread J)
- done: tests of the equations of state, activity models, given K-values, enthalpy and units of another method; 189 of 228 planned cases linked, the others have a reason.
- checked against: CoolProp and `teqp` (D720), worked examples 2.6 and 2.7 of Seader and Henley, measured mixtures in the Validation Center, a second calculation.
- found, not fixed: T1310 (vapour pressures of Lee–Kesler–Plöcker), T1311 (its pair parameters; methane and hydrogen dissolve far too little). Exactly at an azeotrope the flash at a given vapour fraction fails or gives another fraction; T515 (#308) repairs this for a given pressure, a given temperature should be tested there too.
- not checked: Grayson–Streed against measured K-values; T595 waits for T333.
- next / blockers: T1310, T1311.

## 2026-12-24 · T562, T563, T565 to T567, T570 to T573, T581 to T587 · Claude (Duet, thread H)
- done: 185 of 193 planned cases of these 16 suites linked to tests that run (was 16); the other 8 have a reason in `docs/validation_case_plan.csv`.
- found and corrected: the D86 conversion above 90 % (D700); "no fit found" for Wilson parameters of an ideal mixture although the data were met.
- found and left as known limits (`docs/VALIDATION.md`): heat capacity of steam with cubic equations and of liquids near the critical point, some cold liquids, viscosity of benzene with methylcyclohexane 15 % too high.
- open: T1300 (density of a liquid above 0.9 Tc).
- next / blockers: none.

## 2026-12-24 · T358, T665 · Claude
- done: gas, up to two liquids and several pure solids in one search (D496); ten planned cases linked (`test_val_four_phases.py`); two Validation Center cases; *Freezing out* shows the second liquid.
- found and fixed: the sublimation pressure of dry ice below 154 K; one solid at the end of its curve stopped the whole calculation; the heat asked for at a eutectic gave one end of the jump instead of the mixture.
- known differences: 20 to 60 % too much CO₂ in cold liquid methane with the k_ij of the data base.
- next / blockers: none.

## 2026-12-24 · T691, T702, T703, T705, T713 to T715, T717 · Claude
- done: 37 of 40 planned cases of extractive columns, strippers, tray limits and packings linked (`test_val_internals.py`); three Validation Center cases (ProSimPlus, Aspen Plus); a newer fit of the entrainment chart (D495).
- found and fixed: the hydraulics of a packing with nearly no liquid ended in an unexplained error.
- known differences: Onda's equations give 14 to 33 % more than the stripping measured by Gossett.
- open: T1033.
- next / blockers: no open source for a weep rate, valve and bubble-cap flooding, and pressure drop constants of structured packings.

## 2026-12-25 · T1230 · Claude
- done: search for several steady states of columns and of tanks with several reactions; mass of the reflux as a specification; one more start for columns given by heat (D497).
- checked: table 2 of Jacobsen and Skogestad (three states at one reflux), Fogler's example with five states, the turning point of an azeotropic column.
- open: states on a separate curve; no published reactive column with every input.
- next / blockers: T1033.

## 2026-12-25 · T1033 · Claude
- done: ProSim's plant that dries ethanol with cyclohexane is solved as a closed flowsheet with its published heat duties and is a case in the Validation Center (D498). The old statement that the published streams do not close was a wrong reading and is corrected.
- results that change: none at convergence; a loop with starting values for an inner stream is now cut there.
- renumbered: the row on specifications that no solved test uses had the same number and is T1071 now.
- not checked: the plant with *Two if they form* on all stages; loops of rate-based columns still start every pass anew.
- next / blockers: none.

## 2026-12-24 · T617 to T626, T637 to T639, T645, T651, T652, T1320 to T1322, T1324 · Claude (Duet, thread K)
- done: 156 of 191 planned cases of property data, phase diagrams, brines, component splitter and extraction linked; three new test files; references that the engine does not use (NASA TM-4513, NBS, NASA TN D-4496, Rogers and Pitzer).
- found and fixed: heat capacities of hot gases (D740), viscosity of gas mixtures (D741), critical point of an envelope (D742), a bubble point that failed at random on some processors (T1321).
- results that change: flowsheets above about 500 K (duties by up to 2.5 % in the kept files), viscosities of gas mixtures by up to 12 %.
- tests changed: the comparisons of the DME reactor outlet and the HDA reactor duty with CHEMCAD are now known gaps in their case files; the tests beside them compare with NASA's data.
- kept files: the corrected plants have new records in `saved_files/2026-12-24-2`, also for the comparison of the browser with Python; `keep_saved_files.py` makes them for files in `CORRECTED`.
- not done: T716 has no packing table (D404, T299); conductivity of liquid mixtures and surface tension of hydrocarbon mixtures have no open measurements.
- open: T1323.
- next / blockers: none.

## 2026-12-25 · T1271, T1292, T1295, T1300, T1310, T1311, T1323 · Claude (Duet)
- done: the seven wrong results found by the tests are corrected; decisions D701, D721, D722, D743, D761, D762.
- results that change: LKP throughout; shortcut columns with `condenser_temperature` and a partly vapour distillate (HDA benzene column +0.15 % in both duties); WILSON for ethanol and water; densities of liquids above 0.9 Tc.
- kept files: three plants have new records in `saved_files/2026-12-24-3`.
- not checked: hydrogen with LKP away from 303 K; WILSON for ethanol and water above 1 atm.
- next / blockers: T1280, T333/T595, T355/T662, then T1273, T1275, T1281, T1282, T1283.

## 2026-12-25 · T608 to T616, T673, T537 · Claude
- done: 114 of 118 planned cases of interaction parameters, Henry's constants and multicomponent equilibria linked, the other four have a reason; CHEMCAD, DWSIM and the engine against measurements (`docs/VALIDATION.md`).
- found and corrected: five pairs fitted to articles that other laboratories contradict (D790); Henry's constants of propane and the butanes in methanol, a factor of 5 (D791); 13 pairs from IUPAC evaluations (D792); hydrogen in the HDA comparison with CHEMCAD, 72 % off, now at most 7 % (D793).
- found: CHEMCAD's table of the HDA plant has a third more dissolved methane than measurements say.
- results that change: flowsheets with the five pairs, gases in the solvents of D791 and D792, the example `hda-chemcad-validation`.
- open: T1345; new CHEMCAD results need a person with a licence.

## 2026-12-25 · T315C, T315, T297, T220, T306, T142, T159B2, T309, T1027B · Claude
- done: the rows that were started and left open. Eleven new cases in the Validation Center (three reactors, eight DWSIM results), ten more published rate laws, *Published rate laws* in the settings of CSTR and PFR, 25 more records for metals; decisions D800–D802.
- found and fixed: the constant of a rate law always showed 1/s; the field now shows the unit that follows from the orders, the pressure or concentration and the catalyst.
- closed after a check in the code, because later work covers them: T142 (T142A, T142B), T159B2 (T433–T449, T519), T309 (T377), T1027B (T347).
- blocked: T304 and T430. Read and rejected: TEMA's table (proprietary) and the articles and reports that repeat it (Panchal and Rabas 1999, Awad 2011: no open licence), a refinery series whose sides and temperatures are not clear (Ibrahim 2012), phosphoric acid (Sci. Rep. 2022: its largest value contradicts its own range), JPL 83-74 (tables unreadable).
- known limit: an adiabatic CSTR with both methanol reactions does not converge from a cold start.
- not checked: the rate laws against measured conversions.
- next / blockers: none.

## 2026-12-25 · T1340, T1342, T1341 · Claude
- done: CO₂, NH₃ and steam leave salt solutions in valve, heater, flash drum and brine evaporator, also in recycles (D820, D821).
- done: pH targets converge with every stream as an unknown (D824); nine double salts as components (D822, D823).
- example `baking-soda-carbonation`: soda ash with CO₂, crystals of baking soda, mother liquor back.
- checked against: measured CO₂ and ammonia pressures (ThermoML), IAPWS, a USGS table of salt equilibria, a patent on syngenite.
- results that change: PITZER flowsheets with ammonia; syngenite; streams whose gas used to stay dissolved now have two phases.
- not checked: a measured plant. Weak: ammonia over strong alkali, CO₂ over strong brines at high pressure (figures in `docs/VALIDATION.md`).
- open: T1348 (mixed crystals of varying composition), T1349 (carbamate).
- next / blockers: none.

## 2026-12-25 · T1071 · Claude
- done: every optional specification of every unit is solved by a test (64 new tests); the inventory of the campaign covers the older units too and fails in CI when one is missing.
- found and corrected: liquid density of cubic equations in pipes, networks, pumps, valves, vessels, columns, extractors and liquid reactors (D830); high slices of packing in the rate-based column (D831); an outlet pressure for the air cooler, which the app offers and the engine refused.
- results that change: the units of D830 with PR, SRK and other cubic equations (for water 17 % in density and velocity); rate-based packed columns by less than the error of their slices.
- not checked: measured equipment. Three specifications are checked only for their direction (`docs/VALIDATION.md`).
- for T1275: measured let-downs with full traces are in the MIT-licensed HydDown repository (`validation/*.yml`, github.com/andr1976/HydDown): Haque I1, hydrogen of Byrnes, Reid and Ruccia (1964, three runs), air at 7.9 bar, hydrogen at 100 bar, natural gas at 120 bar. HydDown itself uses Nu = 0.13 Ra^⅓. Nothing is compared yet.
- next / blockers: none.

## 2026-12-25 · T1346, T1345 · Claude
- done: 211 planned cases of the validation campaign linked (230 new tests, the rest covered by tests that existed); open cases went from 611 to 399, each with its reason.
- found and corrected: gases in water above about 60 °C, nitrogen 7 times too high at 200 °C (D810).
- done: pairs without a table follow PC-SAFT with a published k_ij before UNIFAC or zero (D811); warning when a separation is more than 50 K outside the measurements of its parameters (D812).
- found: the boiling temperatures of the ternary article of `benzene-cyclohexane-chlorobenzene-1atm` do not belong to its pressure; its vapour compositions are met.
- results that change: dissolved gases in water; flowsheets with estimated pairs of NRTL, Wilson, UNIQUAC, Peng–Robinson and SRK.
- not checked: measurements of cyclohexane with chlorobenzene themselves (not open).
- open: T1347 (diffusion in liquids far from ideal); T595 and T716 as before.
- next / blockers: none.

## 2026-12-25 · T1301, T1302 · Claude

- Done: freeze-out drum with an outlet for dry ice and other pure solids (`unit_models/freeze_out.py`, D840); hydrate beside ice down to −83 °C and with the number of water molecules per gas molecule (`calc/gas_hydrate.py`, D841); three cases in the Validation Center.
- Results that change: none above 0 °C. Below, the hydrate tool answers instead of refusing.
- Not checked: no measured drum; hydrate of methane with H₂S and of butanes (T1360, no open table).
- Open: gas with much ethane or nitrogen comes out 1.5 to 1.7 K low.
- Next: T1281, T1283, T1282, T1273.
- Blockers: none.

## 2026-12-25 · Archive of open tasks · Claude

- Done: the maintainer set every open task aside to concentrate on what exists. The 29 open and blocked rows of `TASKS.md`, and the demo video, are in its last section, *Archive*, with number, text and reason. None was deleted.
- Half done: T1281 (amine plant), draft pull request #354, branch `agent/T1281-amine`; its last `PROGRESS.md` entry says what is left. It is not merged.
- For T1282 and T1360 the rows name articles that may hold the missing data. Nobody has opened them yet.
- Next: no new task until the maintainer asks.
- Blockers: none.

## 2026-12-25 · T1280 · Claude (Duet)
- done: the flowsheet warns when a component would freeze in a stream; dry ice agrees with four measured frost points within 2 K.
- open: T1301 (solid outlet).
- next / blockers: T333/T595, T355/T662, then T1273, T1275, T1281, T1282, T1283.

## 2026-12-25 · T359, T666, T654, T658, T1070 · Claude
- done: PITZER flowsheets take 38 salts, acids, bases and crystals with water; pH, ionic strength and species of every stream; neutralisation, precipitation and recycles with heat (D780, D781). Example `glauber-salt-neutralisation`, tried with the engine in a browser. All 32 planned cases of the three suites are linked.
- done: cold mixtures with nitrogen get their second liquid; a flash at a given vapour fraction at high pressure no longer returns phases that do not add up (D782).
- checked against: OIML and NIST buffers, IAPWS, CODATA, handbook solubilities, PHREEQC 3.
- results that change: heats of the salt works (KCl 6 %), cold streams with nitrogen below about 130 K.
- not checked: a measured plant. Open: T1340 (gases that leave), T1341 (double salts), T1342 (pH target with all streams as unknowns).
- next / blockers: none.

## 2026-12-25 · T355, T662 · Claude (Duet)
- done: *Hydrate of a gas mixture* on the Analysis page; 8 of 10 planned cases linked.
- blocked: T333 and T595, no readable source of the full Hayden–O'Connell correlation (reason in `TASKS.md`).
- open: T1302 (ice, measurements of more mixtures).
- next / blockers: T1273, T1275, T1281, T1282, T1283 are not begun; the Claude Duet credit of this round is nearly used up.
- end of Duet's round: every branch of it is in pull request #341, nothing half done is left elsewhere. The five tasks above, T1301 and T1302 are free for the project session.

## 2026-12-26 · T1330 · Claude (Duet)
- done: Gnielinski and Ergun are written once, in `engine/opd_engine/flow_correlations.py` (D765); six calculations use them.
- tests: `test_flow_correlations.py` holds 230 results recorded on main at 65f3a4d. After the change 212 are identical to the last bit, the others differ by at most 7.5e-14 relative (order of multiplication). All 11 mutated constants are noticed.
- results that change: none beyond rounding.
- found, not changed: the shell-and-tube, double-pipe and reboiler tools choose the friction factor and the lower limit of Gnielinski differently, so they disagree for the same tube (D765).
- next / blockers: none.

## 2026-12-26 · T1303 · Claude (Duet)
- done: `npm run load-time` measures first and second visit of a build or of the live site in Chromium, also with a slower line; the workflow *load time* compares a pull request with main. Numbers and the five slowest places: `docs/LOAD_TIME.md`.
- next / blockers: T1304 (unpack outside Python), T1305 (compiled files with the site).

## 2026-12-26 · T1331 · Claude (Duet)
- done: the liquid film in reboiler tubes takes the friction factor of a smooth wall; 80 steps instead of 40 along the tube (D766).
- results that change (52 tubes of 25 mm and 2.4 m, n-butane, roughness 0.046 mm unless given):

| Case | Duty before, kW | Film alone, kW | With 80 steps, kW | Change |
|---|---|---|---|---|
| Thermosiphon | 1171.9 | 1151.7 | 1159.7 | −1.0 % |
| Thermosiphon, liquid head 3.5 m | 1154.5 | 1144.1 | 1144.2 | −0.9 % |
| Thermosiphon, heating at 345 K | 241.8 | 235.0 | 236.2 | −2.3 % |
| Thermosiphon, roughness 0.5 mm | 1173.4 | 1161.8 | 1161.9 | −1.0 % |
| Forced, 20 kg/s | 1175.1 | 1167.1 | 1173.6 | −0.1 % |
| Forced, 60 kg/s | 1267.7 | 1264.6 | 1265.9 | −0.1 % |

  The film coefficient of the liquid itself falls by 10 % at Re 20 000 and by 30 % at Re 194 000 (21 mm tube). Circulation moves by less than 1 %.
- published example: the kettle of Towler and Sinnott 12.11 gives the same values as before. It is the only one there is, and a kettle has no flow in tubes, so it does not test this change. Against Dittus and Boelter the liquid film is now closer (8 to 15 % instead of 20 to 47 % above).
- not checked: a published thermosiphon with complete data, as before.
- next / blockers: none.

## 2026-12-26 · T1304 · Claude (Duet)
- done: the browser unpacks the packages while Python starts (`web/src/engine/wheels.ts`); all downloads start at once; extension modules are compiled when they are imported; micropip is gone.
- measured (GitHub runner, 3 runs, engine ready): first visit 16.0 → 15.3 s, second 9.9 → 9.4 s. Unpacking costs 0.6 s instead of 4 s, but loading the extension modules moved from there into the import. T1306 takes most of them out of the start.
- next / blockers: none.

## 2026-12-26 · T1305 · Claude (Duet)
- done: `npm run build` starts Pyodide in Node, imports the engine, and puts the compiled files into the site (`web/scripts/engine-pack.mjs`, about 25 s). The 12 MB table of names inside `chemicals` is a file of its own and is read only when a component is not in the smaller tables.
- removed: the browser's own store of compiled files (`bytecode.ts`, `bytecodeStore.ts`).
- measured (GitHub runner, 3 runs, engine ready): first visit 13.0 → 7.6 s, second 7.7 → 7.4 s.
- results: the same with and without the pack (`engine.spike.test.ts`).
- next / blockers: none.

## 2026-12-26 · T1306, T1307 · Claude (Duet)
- done: SciPy is imported in the functions that use it, so the start and a flash run without it (`tests/test_start.py`); the site downloads it after the engine is ready.
- measured (GitHub runner, 3 runs, engine ready, all of T1304–T1307): first visit 14.5 → 6.1 s, second 9.0 → 5.9 s, first at 50 Mbit/s 22.9 → 11.4 s; download until then 61 → 43 MB. More in `docs/LOAD_TIME.md`.
- results that change: none; the 21 examples are the same digit by digit.
- next / blockers: none.

## 2026-12-26 · T1312, T1313, T1314 · Claude (Duet)
- done: two scripts that measure how long flowsheets take to solve and compare every number of the answers with an earlier run (native Python, and Pyodide in Node); the search for further phases, the two-liquid search and the salt equilibria take a third to two thirds of the time in the flowsheets that needed more than 2 s in Pyodide (D723); the absorber with a stripper did not gain. Table and the five slowest places: `docs/SOLVE_TIMES.md`.
- results that change: none. The examples and two larger flowsheets are identical to the last bit, natively and in Pyodide.
- not checked: times in a browser window (Pyodide ran in Node); solution times of other tools than the flowsheet.
- next / blockers: none begun. Ideas that would move the last digits are listed in `docs/SOLVE_TIMES.md`.

## 2026-12-26 · T1325 · Claude (Duet)
- done: CoolProp 8.1.0 tried in the browser engine on a branch (#365, closed without merging). The maintainer decided not to add it (D744). Measurements, accuracy against 406 published points and the 24 tests that use it as a reference: `docs/COOLPROP_TRIAL.md`.
- results that change: none, documents only.
- found: liquids under pressure from 0.95 Tc up are up to 39 % too light in the engine; T1326 follows.
- next / blockers: none.

## 2026-12-26 · T1326 · Claude (Duet)
- done: a liquid under pressure above 0.95 Tc is compressed by corresponding states after Lee and Kesler, joined to COSTALD at 0.95 Tc (D745). Before, pressure was left out there.
- measured: 23 published points of R134a, R32 and propane were 5 to 39 % too light and are now within 4.3 %; 20 fluids against the reference equations 19 → 2.5 % on average. Tables in `docs/VALIDATION.md`.
- results that change: densities of liquids between 0.95 Tc and Tc above 10 bar and the vapour pressure, and what is calculated from them. Below 0.95 Tc none; the 21 examples are the same in every number.
- known limits: water, hydrogen and methanol up to 14 % at the highest pressures, carried over from COSTALD below 0.95 Tc.
- next / blockers: none.

## 2026-12-26 · T1333 · Claude (Duet)
- done: seven places where somebody who had never seen the app got stuck (D767), and the welcome card, which lay over the examples of the File menu on a phone.
- results that change: none; only texts and the drawing.
- for the maintainer: component names in Turkish; whether the settings window should open on the inputs while some are missing.
- next / blockers: none.

## 2026-12-26 · T1334 · Claude (Duet)
- done: two messages of the Analysis tools, found by the trial of the site: they start with a capital letter where there is no unit to name, and the solid–liquid tool says which methods it takes. The first step of the engine ("load Python runtime") has words in both languages too.
- results that change: none.
- next / blockers: none.

## 2026-12-26 · T1335 · Claude (Duet)
- done: the solid–liquid tool answered "solid_liquid: t min is outside the allowed range" when its lowest temperature lay above the melting point, which its default of 200 K does for toluene, ethanol and acetone. It now names the melting point to stay below, and a tool that names itself in a message does so with its title.
- results that change: none.
- next / blockers: none.

## 2026-12-26 · T1332 · Claude (Duet)
The whole live site tried in Chromium beside a build of 65f3a4d, the version before the optimisation round. Last run: https://github.com/open-processdesign/simulator/actions/runs/51994709511 (site at dd124f6, tolerance 1e-9 relative).
- **Examples:** 21 of 21 converge, every number is the same as before, no console error, no failed request. acetone-absorber-stripper, baking-soda-carbonation, benzene-toluene-column, benzene-toluene-rigorous-column, butanol-water-decanter, cumene-unit-800-validation, dme-unit-200-validation, ethane-cracking-pfr, ethanol-extractive-distillation, flash-drum, glauber-salt-neutralisation, hda-benzene-plant-template, hda-chemcad-validation, hda-recycle-loop, methanol-water-column-nrtl, mtbe-liquid-equilibrium, salt-works-recycle, steam-vaporizer-zones, toluene-cooler-shell-and-tube, two-stage-co2-membranes, water-gas-shift-equilibrium. The only warning is a missing binary parameter, twice, in acetone-absorber-stripper; it was there before too. Native Python gives no difference either, also for the two large flowsheets of the solve-time tests.
- **Reboilers, inputs as the form has them:** thermosiphon 1525.0 → 1506.4 kW (−1.2 %), forced 1616.0 → 1592.9 kW (−1.4 %), kettle 1497.4 kW unchanged. This is the known effect of #361 (smooth friction factor in Gnielinski, D766).
- **Analysis tools, default values:** 123 tools. 88 calculate, 4 refuse with a reason, 19 wait for the user's own values, 12 have nothing to calculate. All answers are the same as before; only the message of the solid–liquid tool changed (T1334, T1335). No console error, no NaN, no missing text; the published cases of the validation tool are within their limits.
  - refuse: batch_reactor (needs a charge), liquid (the pair forms one liquid), solid_liquid (the default 200 K is above a melting point, or the method is an equation of state), price_records (needs a price).
  - wait for values: regression, dynamic_plant, formulas, uncertainty, green, reconcile, prsv, membrane, sensitivity, optimiser, plant_data, economic_pipe, vessel, filter_cycle, dynamics, targets, pareto, cash_flow, waste.
  - nothing to calculate: material_schedule, hazards, film, alarms, compatibility, data_library, class_check, tray_equations, tags, revisions, sheets, safety_report.
- **Offline** (benzene-toluene-column): opens again and solves without a network, same numbers. **Phone**, 390 px (hda-recycle-loop): solves, all views and result sections fit. **Turkish and English** (benzene-toluene-rigorous-column): same numbers, no missing text on any tool page.
- **Faults found and fixed.** Seen fixed on the live site: "Not converged" for a run with missing inputs, *Next input* without effect, units added by click on top of each other, the welcome card over the File menu on a phone (T1333, #369), and the tool messages below. Covered by local tests only: the raw name "mole_fractions", the engine start steps without Turkish words, a chosen specification forgotten, −0.00 (T1333, #369). T1334 (#370): two tool messages. T1335 (#371): the solid–liquid message.
- **Script:** `npm run try-site`, or the workflow *try site* with the commit to compare with (web/README.md, D768). It now waits for what a tool asks by itself when it opens; before, a late answer was twice taken for that of the button and shown as a difference.
- **Not tried:** the 19 tools that need the user's own values, a real phone, browsers other than Chromium.
- **For the maintainer:** component names in Turkish in the search (a new feature); whether the settings window should open on the inputs while some are missing.
- next / blockers: none.

## 2026-12-26 · T1308 · Claude (Duet)
- done: 150 components are found by their Turkish names in both languages, whatever the capitals and Turkish letters; in Turkish the lists of the Components page show the Turkish name with the English one beside it (D705). Sources and the names left out: `docs/TURKISH_NAMES.md`.
- results that change: none; files keep English names and ids.
- next / blockers: none.

## 2026-12-26 · T1309 · Claude (Duet)
- done: the settings window of a unit opens on *Inputs* with the cursor in the first empty required input, and as before when nothing is missing (D706). *Next input* now also finds the shares of a splitter, the stages of a second feed and a side draw, and the mass flow of a feed.
- checked: all 64 kinds of unit, new and connected, with the messages of the real engine; the cursor goes to the first empty field wherever the engine names a single value.
- results that change: none.
- next / blockers: none.

## 2026-12-27 · T1370–T1377 · Claude
- done: the eight tasks of the distillation sequence prototype are registered with the maintainer's acceptance criteria, each with an issue (#375–#382). No code.
- results that change: none.
- next / blockers: the literature search of T1377 (#382) may start; T1370–T1376 wait for the HDA–CHEMCAD comparison and the usability trial.

## 2026-12-27 · T1377 part 1 · ChatGPT
- Checked the [original tables](docs/DISTILLATION_SEQUENCE_SOURCES.md) for #382, including both CABEQ papers. Emtir et al. (2003) report both designs and sequence duties, but the tables do not establish feed trays, thermal condition or property method.
- Verified table headings, units and page references against the PDFs. Documentation only.
- Next / blockers: Can the maintainer provide the missing design inputs for Emtir et al. or another complete primary source? Part 2 remains blocked.

## 2026-12-27 · T1377 part 1, review · Claude
- done: #384 reviewed; the values of Emtir et al. (2003), Table 3, agree. The text of the paper gives most of what the tables lack (UNIQUAC, saturated liquid feed, 8000 h/year, 10 years); feed trays and tray efficiency are still missing.
- results that change: none.
- next / blockers: the maintainer decides whether the paper serves as a check of the ranking only; part 2 stays blocked.

## 2026-12-27 · T1370 · ChatGPT
- Extended StudyRunner with stream composition and recovery observers and integral search variables (D850). Verified both limits on a benzene/toluene stage column and distinguished exhausted constraints from unsolved trials.
- Checked optimiser, validation, model, Study and stage column suites.
- Next / blockers: T1373 depends on the sequence and screening interfaces of T1371 and T1372.

## 2026-12-27 · T1377 exploratory report · ChatGPT
- Recorded both column sequences, original run logs and derived product purities and recoveries. No formal acceptance tolerance. Emtir was not rerun.
- Checked extraction of 74 sequence records from saved logs.
- Next / blockers: Ranking remains unverified at equal specifications. Formal validation still depends on T1373 and T1374.

## 2026-12-27 · T1377 comparison protocol · ChatGPT
- Recorded prospective limits and their basis in D851. Checked original Patil, CET 76 and Wang tables. All three indirect winners in CET 76 lack paired column settings. No formal calculation or Emtir rerun.
- Next / blockers: Merge D851 before comparison. Wait for T1373 and T1374. Emtir ranking remains unverified.

## 2026-12-27 · T1371 · Claude (Duet)
- done: `synthesis/sequences.py` lists every sequence of simple columns for 3 to 6 components, each as an editable flowsheet with shortcut columns; `synthesis/contract.py` holds the data that T1372 to T1376 exchange (D769). `runtime.distillation_sequences_json` gives both to the app; there is no screen yet.
- results that change: none.
- next / blockers: T1372 (screening). For T1373 and T1374: take a `Comparison`, fill `rigorous`, `cost`, `basis` and `search`, and add new reasons to `REASONS`.

## 2026-12-27 · T1375, prepared · Claude (Duet)
- done: `synthesis/report.py` gives every candidate a verdict with its reasons and builds the report, in which every number leads to its source (D772, D773); `web/src/report/sequences.ts` puts it into English and Turkish, for the screen, for printing and as a Word file. `runtime.sequence_report_json` gives both to the app; nothing on the site calls it yet.
- checked with invented comparisons only (`engine/tests/sequence_cases.py`, marked `fixture`): costlier, not distinguishable, not converged, out of reach, screened out, halted, stopped, not calculated, four components.
- results that change: none.
- next / blockers: T1375 stays open until T1373 and T1374 are on `main`. Then: run the report on a calculated comparison, add names for their quantities, cost items and issue codes to `sequence_report` in `web/locales/tools.json`, and check the criteria of #380 on it.

## 2026-12-27 · T1372 · Claude (Duet)
- done: `synthesis/screening.py` looks for azeotropes and second liquids, estimates every sequence with its shortcut columns and leaves out what is clearly worse; every candidate has its reason and numbers (D770). `runtime.screen_sequences_json` gives it to the app.
- results that change: none.
- not done: azeotropes of three components with an equation of state. The check of the limit against costs instead of duties waits for T1374.
- next / blockers: T1373 can start from `screen(generate(...))`: solve the candidates whose `screening.status` is `kept`, unless `halted` is set.

## 2026-12-27 · T1375, texts for the screening · Claude (Duet)
- done: the report has words for the assumptions, issues and quantities of the screening (T1372). Numbers for which a sentence has no place, such as the composition of an azeotrope, follow it by name, so none of the evidence is lost; tables name the column that a number belongs to.
- checked: reports of screened comparisons of benzene, toluene and p-xylene (one sequence left out), ethanol, water and propylene glycol (halted by the azeotrope) and four alkanes, read in English and Turkish.
- results that change: none.
- next / blockers: as in the entry above, T1373 and T1374.

## 2026-12-27 · T1373 · ChatGPT
- Added synthesis.evaluate.evaluate for screened ternary sequences. Kept original stream ids, generated ordinary rigorous OPD columns and checked every product, both column balances and the overall balance (D852).
- Checked editable replay, matched purities with different recoveries, impossible fixed cuts, failed solves, open balances and screening exclusions.
- Next / blockers: T1374 uses the solved documents to size, cost and improve designs on one basis. No published ranking inferred.

## 2026-12-27 · T1374 · ChatGPT
- Added synthesis.evaluate.cost_and_search for the solved comparison. Hydraulic sizing, equipment and utility costs use a single basis (D853). Search is optional and cancellable between trials. Failed moves consume budget without replacing the incumbent.
- Checked repeatability, charge and uncertainty arithmetic, missing data, budget exhaustion, cancellation and retention of results. For a reproducible timing run see [the measurement](validation/sequence-search.md).
- Next / blockers: The first complete engine ranking exceeded the 5 s target. Browser timing is unmeasured. Duet reviews after T1373. Emtir remains unverified.

## 2026-12-27 · T1376, part 1 · Claude (Duet)
- done: *Analysis → Studies → Distillation sequences* lists the sequences of T1371 side by side with the screening of T1372, in English and Turkish and at phone width; every one opens as a flowsheet in a tab of its own or is saved as a file (D776). Verdicts, reasons, costs and products come from the report (T1375), which can also be printed or saved as a Word file from here. They are tested with the invented comparisons of `engine/tests/sequence_cases.py`, which the app refuses to show.
- checked: a browser test opens both sequences of a ternary feed, solves them, saves them and gets the same numbers from the file in another browser.
- results that change: none.
- next / blockers: T1376 stays open until the real calculation is connected. To connect a step, add its call to `web/src/synthesis/steps.ts` and `web/src/engine/bootstrap.ts`. For T1373 and T1374: a call that takes a comparison and returns `{ok, comparison, issues}`, in pieces short enough to stop in between (D776).

## 2026-12-27 · T1372, screening checked with costs · Claude (Duet)
- done: the check of D770 repeated with the annual costs of T1374. The reboiler duty is not a safe measure where one sequence needs cold, so the screening compares the cost of the utilities (D771). The tray sizing no longer stops at a trace of a component above its critical temperature, so propane, butane and pentane get costs.
- checked: 25 ternary feeds with costs, 31 with duties; the best sequence is never left out, and the estimate follows the annual cost within 6 % (31 % with duties). Report texts in English and Turkish.
- results that change: the numbers and the outcome of the screening for mixtures that need cold; hydraulics of columns with up to 10 % of a component near or above its critical temperature (before: no answer).
- not done: the search of T1374 tries the neighbours of the first design only and does not go on from a better one (review in #396).
- next / blockers: report and screen can be connected to `cost_and_search`.

## 2026-12-27 · T1375 · Claude (Duet)
- done: names in both languages for the figures of T1373 and T1374 (balances, sizes, equipment, utilities, prices, uncertainty), very small numbers as powers of ten, and "at most" where the reached purity or recovery is the upper bound of the material balance (D852).
- checked: the whole chain of T1371 to T1374 on benzene, toluene and p-xylene at 1 atm, 98 % purity and 97 % recovery. Equal parts with an uncertainty of 0.5 % reject the indirect sequence for its cost, with 30 % the two cannot be distinguished; with 90 % benzene the screening leaves the indirect one out. No name without words in the three reports, English and Turkish.
- results that change: none.
- criteria of #380: every candidate of the calculated comparisons has its reason; every number in them leads to a source, and there is no score; "cannot be distinguished" follows from the uncertainty. A test runs the whole chain from the feed to the report (`test_sequence_report.py`). At 90 % p-xylene the indirect sequence wins, so the order is not fixed by the report.
- checked by hand, not in a test: on butane, isopentane and pentane and on pentane, hexane and heptane (`screening_feeds.json`) the rigorous solution of the indirect sequence does not converge; the report accepts the direct one, gives no verdict on the other and says that a better one is still possible there.
- not checked: a calculated case that cannot reach its targets; it is covered with invented numbers.
- next / blockers: none here. The site shows calculated verdicts when T1376 calls T1373 and T1374. `relative_uncertainty` decides between "rejected" and "cannot be distinguished" and is an input: it must hold only the errors that the candidates do not share (D772).

## 2026-12-27 · T1377 part 2 · ChatGPT
- Replayed Patil and Jadhav System 1 under D851, merged before the formal run. Added linked Validation Center cases and [reported every check](validation/t1377/FORMAL.md). All ten duty comparisons are within limits. Both indirect bottoms have published flow gaps. Both benzene purities miss their minimum.
- Checked the benchmark and T1377 suites. No engine changes, tolerance changes or Emtir rerun.
- Next / blockers: Keep #382 open for ranking. Emtir still lacks matched recovery specifications. No reversal was observed.

## 2026-12-27 · T1400 · Claude (Duet)
- done: `evidence_index` lists what every case of `validation/` covers: components, methods, kind of unit, temperature, pressure, composition and kind of evidence, read from the case files (D900).
- checked: every case file is in the index and every compared value is counted once (`test_evidence_ranges.py`). 96 cases give 209 entries in about 5 ms.
- results that change: none.
- not visible on the site yet; the panel is T1404.
- next / blockers: T1401 matches a solved flowsheet to this index.

## 2026-12-27 · T1401 · Claude (Duet)
- done: `evidence_match` gives for every unit and phase equilibrium of a solved flowsheet: covered, partly covered with the differences, or no evidence with the reason (D901).
- checked: the flowsheets of the Validation Center find their own case, unchanged and after a change; a component without a case gives no evidence; an ethanol–water drum inside the measured range is covered (`test_evidence_match.py`). Run by hand over all examples of the site: 1 to 3 ms each. Most units of the examples are partly covered or have no evidence, which is the state of the cases.
- results that change: none.
- not visible on the site yet; the panel is T1404.
- next / blockers: T1402 (ranges and origin of the parameters), T1403 (error statistics).

## 2026-12-27 · T1400–T1451, T1500–T1551 registered · Claude
- done: the remaining long-term vision as 104 tasks in two independent tracks (D899), with files, numbers and rules in `docs/WORK_SPLIT.md`. Documents only.
- results that change: none.
- next / blockers: Claude Duet goes on with T1400 after T1375 and T1376, ChatGPT with T1500 after T1377. Gate G1 is closed.

## 2026-12-27 · T1412 · Claude (Duet)
- done: one data file on what each of the 24 property methods can do, with a source for every statement (D932). The suggestion, the comparison, the Thermodynamics page and the engine read it.
- checked: the statements against the engine that applies the methods (vapour, number of liquids, names of the parameters, refused components, ranges; `test_methods_catalogue.py`). The suggestion for the 21 examples is the same as before.
- results that change: none. The two UNIFAC methods moved up in the list of methods.
- not known: ranges of Grayson–Streed and Lee–Kesler–Plöcker, for want of a source that can be opened.
- next / blockers: T1413.

## 2026-12-27 · T1413 · Claude (Duet)
- done: for the components of a flowsheet and every method, which data and binary parameters it would have: source, temperatures of the measurements, missing pairs and missing component data by name (`methods/parameters.py`, `runtime.method_parameters`). Entered k_ij stay with their equation (D933).
- checked: on nine mixtures and all 24 methods against the engine set up with that method: the same methods can be used, and the missing pairs are the ones the solver warns about.
- results that change: none.
- next / blockers: T1414. The screen comes with T1416.

## 2026-12-27 · T1414 · Claude (Duet)
- done: azeotropes and second liquids of every pair under each method at the conditions of the flowsheet, with a time budget, and the pairs about which the methods disagree (`methods/behaviour.py`, `runtime.method_behaviour`, D934).
- checked: the azeotropes against the T–x–y diagram of the same method; water with butanol, where Wilson finds an azeotrope and NRTL two liquids; gases, a time that is over, three components.
- seen: Peng–Robinson and SRK split ethanol and water into two liquids, for want of a k_ij; PC-SAFT and CPA miss their azeotrope.
- results that change: none.
- next / blockers: T1415. Published azeotropes are compared in T1417.

## 2026-12-27 · T1415 · Claude (Duet)
- done: property methods that cannot describe the mixture are left out, each with the fact and its source; the rest stay in the order of the list, with cautions and without a score (`methods/elimination.py`, `runtime.eliminate_methods`, D935). Gases follow Henry's law in the methods that have it.
- checked: water and butanol, ethanol and water, hexane and ethanol, benzene and toluene, gases in water, salts; five examples keep the method they are validated with. Published mixtures follow in T1417.
- results that change: none.
- next / blockers: T1416 needs T1401; T1417 can start.

## 2026-12-27 · T1416 · Claude (Duet)

- done: *Compare the methods for this mixture* on the Thermodynamics page: parameters, azeotropes and second liquids, reasons with their source and published measurements for every method, the left-out ones folded; *Use* and undo; progress and stop (`thermo/methodSearch.ts`, `MethodScreen.tsx`, `methods/evidence.py`, D941).
- tests: `methodScreen.test.tsx`, `test_method_evidence.py`; `web/e2e/methods.spec.ts` with the real engine, on a desktop and in Turkish on a phone.
- next / blockers: T1418.

## 2026-12-27 · T1417 · Claude (Duet)

- done: the elimination was run against 44 published azeotropes and second liquids. Rules added (D936): an azeotrope elsewhere counts as wrong, solubility in water as a witness, limits for nonpolar mixtures yield to agreement. Numbers and every failure by name in docs/VALIDATION.md.
- tests: `engine/tests/test_known_mixtures.py`; all methods with `python scripts/check_method_elimination.py`.
- next / blockers: T1416 needs T1401.

## 2026-12-27 · T1418 · Claude (Duet)

- done: *Model comparison* → *Whole flowsheet* solves copies with every method that was not left out; progress, stop, results kept outside the page, nothing solved twice, failures with their reason (`web/src/thermo/methodSolve.ts`, `MethodProcesses.tsx`, `runtime.method_variants`, D937).
- tests: `engine/tests/test_method_solutions.py`, `web/src/analysis/compare.test.tsx`.
- next / blockers: T1419.

## 2026-12-27 · T1419 · Claude (Duet)

- done: *Model comparison* names the unit at which another method parts from the flowsheet's own, by solving each unit with the same inlets (`methods/difference.py`, `MethodParting.tsx`, D938).
- checked: flash where Raoult's law parts from NRTL; heater where Peng–Robinson's heat of liquid water does; a decanter; a recycle of hydrocarbons where PR and SRK agree on every unit.
- next / blockers: T1420.

## 2026-12-27 · T1420 · Claude (Duet)

- done: sizes, utilities and annual cost of the solution with each method, side by side on one basis (`methods/cost.py`, `MethodCosts.tsx`, D939).
- checked: the sums against the cost, utility and hydraulics tools; hours, charge and index change only their part; a flowsheet with units without a size has no annual cost.
- next / blockers: T1421.

## 2026-12-27 · T1421 · Claude (Duet)

- done: stages, purity, phases, sizes, duties and costs under every solved method, each against a stated threshold: what changes with the method and what does not (`methods/decisions.py`, `MethodDecisions.tsx`, D940).
- checked: Raoult's law against NRTL and Wilson on methanol and water; PR, SRK and Raoult's law on benzene and toluene; one answer twice changes nothing.
- next / blockers: T1422 needs T1401.

## 2026-12-27 · T1422 · Claude (Duet)

- done: *Model comparison* shows the error of every method at published measurements that cover the flowsheet, orders by accuracy only where the measurements are independent of the parameters, and exports the whole comparison as PDF or Word (`methods/accuracy.py`, `MethodAccuracy.tsx`, `report/methods.ts`, D942).
- checked: errors against the Validation Center; a case whose article the parameters name is not independent; no case, own parameters and unusable methods are said.
- next / blockers: none in T1412–T1422.

## 2026-12-27 · T1500 · ChatGPT
- Added optional solve budgets, stop and continue to optimiser, Pareto and uncertainty previews (#402). No document writes.
- 69 engine and 7 interface tests passed. The three resumed heater studies matched uninterrupted runs. Checked English and Turkish layouts.
- Next / blockers: T1501 after merge. G1 remains closed under D851 (#400).

## 2026-12-27 · T1402 · Claude (Duet)
- done: `evidence_origins` lists every correlation and pair parameter that a solution uses with origin, source, range, use, distance outside the range and value (D902). *Data quality* shows it after a run and takes its "outside their range" from it.
- results that change: none in the solver. *Data quality* now counts pairs outside their measurements and leaves out properties that the method does not read, so its number "Outside their range" changes.
- checked: known gaps of the HDA plant (hydrogen–benzene measured at 303 K only), estimated and missing pairs, dissolved gases with and without Henry's law, entered correlations, columns, K-values, GERG-2008 (`test_evidence_origins.py`); the values are those of the property table.
- next / blockers: none.

## 2026-12-27 · T1403 · Claude (Duet)
- done: number of points, mean absolute error, root mean square error, bias and largest deviation per quantity, method, field and kind of evidence, from the run of the cases (D903). Shown in the Validation Center after a run and in the summary of `opd benchmark` in every pull request.
- checked: two groups recalculated without the runner (bubble pressures of propane and butane from the fugacities of Peng–Robinson, hydrate temperatures) agree to 1e-6; kinds of evidence are never pooled; no compared value is lost (`test_evidence_errors.py`). All 96 cases: 1669 values.
- results that change: none.
- next / blockers: T1404 puts T1401 to T1403 into the results.

## 2026-12-27 · T1404 · Claude (Duet)
- done: *Results → Evidence* lists balances, ranges, parameters, published cases and gaps of the solved flowsheet; each line opens what is behind it, and the named cases can be solved there to see the errors (D904).
- results that change: none.
- checked: `evidence.test.tsx` (sentences, links, failure), `e2e/evidence.spec.ts` (HDA example, Turkish, 390 px).
- next / blockers: T1405 prints the same list.

## 2026-12-27 · T1405 · Claude (Duet)
- done: part *Evidence* in both reports (PDF and Word): the sentences of the screen, their limits, and in the design report the cases, the parameters to look at and the numbered sources (D905).
- results that change: none.
- checked: `report/evidence.test.ts` compares the printed sentences with those of the screen in both languages.
- next / blockers: none.

## 2026-12-27 · T1406 · Claude (Duet)
- done: errors of all cases for releases 0.1.0 to 0.1.3 and today's state (`validation/releases/`, D906); the Validation Center and `opd benchmark` show each change with both values; `docs/EVIDENCE_GAPS.md` lists what the examples calculate and no case covers.
- found, 0.1.3 against today: 16 errors smaller, 7 larger, 224 newly calculated. Larger by more than a few percent: outlet temperature of `dwsim-adiabatic-shift` 0.35 → 1.17 K, `dme-reactor` 2.6 → 3.0 K, `dwsim-conversion-reactor` 0.21 → 0.24 K. The second is a known gap, the others are within their limits. The cause was not looked into.
- gaps: 25 of 42 phase equilibria and 39 of 99 units of the examples have no case.
- results that change: none.
- next / blockers: no new case was added; each needs an open source with its inputs.

## 2026-12-27 · T1423 · Claude (Duet)
- done: register of rules with its finders and checks (`engine/opd_engine/advice/`, D907), and a first rule: reflux of a shortcut column above 1.5 times the minimum.
- checked: `test_advice_rules.py`: every rule has source or "own", check, limits, both languages; same flowsheet, same advice; the estimated saving of the reflux rule against the solved copy.
- next / blockers: T1424 compares the copy with the original.

## 2026-12-27 · T1424 · Claude (Duet)
- done: `runtime.try_advice` changes a copy, solves it and compares duties, power, utility cost, CO2, equipment cost and payback; a copy that does not solve or loses a product says so (D908).
- checked: `test_advice_try.py` recalculates the figures from the two solutions; the original stays byte for byte; the copy passes the validation.
- next / blockers: the screen (T1430) opens the copy.

## 2026-12-27 · T1425 · Claude (Duet)
- done: rules for heat recovery between a cooler and a heater and from a hot product, with a new exchanger that is solved in the plant, its area and cost (D909).
- tried on the examples: 8 pieces of advice in 7 of the 21 flowsheets. All 8 copies solve and need less utility heat; 6 have a lower yearly cost, in 2 the plant has units without a price, so only the running cost is claimed.
- checked: `test_advice_heat.py`: pinch figures against the network tool, heat balance of heater, cooler and exchanger, silence once the advice is followed.
- known limit: a copy of a large plant with recycles takes 20 to 30 s natively, because the exchanger looks for bubble and dew points in each pass.

## 2026-12-27 · T1426 · Claude (Duet)
- done: five rules for columns: reflux, stages, feed stage, refrigerated condenser and high pressure (D910), each confirmed by a solved copy with the same products.
- checked: `test_advice_columns.py`: both products to four figures, the estimated minimum reflux against the engine with many stages, silence for a sound and for an extractive column, a purity that the new pressure cannot give.
- tried on the examples: only the pressure rule speaks (3 columns): lower yearly cost in one, lower running cost in one, no gain in one.
- next / blockers: T1427 to T1431.

## 2026-12-27 · T1427 · Claude (Duet)
- done: rules for pressure that a valve takes away again, for hot single-stage compressors and for gas valves that could drive an expander. Limits from Walas and a tip sheet of the U.S. Department of Energy.
- checked: `test_advice_pressure.py`: power before and after against hand calculations with an ideal gas and an incompressible liquid; the outlet pressure of the valve stays.
- tried on the examples: 4 pieces of advice; 3 lower the yearly cost, 1 does not: the hot gas of the HDA compressor goes to a furnace, which has to make up for the cooling.
- next / blockers: T1428.

## 2026-12-27 · T1452 · Claude (Duet)
- done: a flash at given temperature and pressure that fails with a component below 1e-10 is repeated with 1e-10 of it. `thermo` ran in a circle for the water of the acetone example at 12 of 140 temperatures.
- results that change: none; the repeat runs only where there was an error.
- checked: `test_trace_flash.py`.

## 2026-12-27 · T1428 · Claude (Duet)
- done: rules for a duty that one utility covers alone although a cheaper one could do a part, for heating followed by cooling, and for units without effect (D911).
- tried on the examples: 7 pieces of advice; 6 lower the cost, 1 makes the plant simpler (a valve of the HDA plant without a pressure drop). The effluent coolers of the HDA examples are given to refrigeration for their last 2 K; cooling water for the first part saves most of the cost.
- checked: `test_advice_steps.py`: saving by hand from duty and prices, state behind the units, references elsewhere in the file.
- next / blockers: needs T1452. T1429 next.

## 2026-12-27 · T1429 · Claude (Duet)
- done: rules for slow recycles, components that build up, open balances and uncertain pair parameters, each with a check of its own (D912).
- found: from its own solution the HDA loop closes in 1 pass instead of 40 to 163. In the examples most uncertain pairs do not matter; benzene–toluene does, for the columns.
- checked: `test_advice_loops.py`: passes against the diagnosis, turns of an inert against 1/purge, the price at which a purge pays by hand.
- next / blockers: T1430.

## 2026-12-27 · T1430 · Claude (Duet)
- done: *Results → Advice* with reason, change, rough estimate, *Calculate*, result, and the changed copy as a flowsheet; hidden rules; the same in the design report (D913). English and Turkish.
- checked: `advice.test.tsx`; every sentence has the values it needs (`test_advice_rules.py`); 23 pieces of advice of seven examples calculated: 13 better, 4 with lower running cost, 5 pairs that do not matter, 1 that does.
- next / blockers: `web/e2e/advice.spec.ts` runs in CI only. T1431.

## 2026-12-27 · T1431 · Claude (Duet)
- done: 17 rules on 156 built flowsheets and 21 examples; share of advice that did not improve per rule in `docs/ADVICE_RULES.md` (D914). `uncertain_pair` looks at liquids only.
- found: intercooling does not pay in front of a heater; a second heater does not pay for 10 mol/s of nitrogen; a propane column with few stages cannot be moved to cooling water.
- next / blockers: none.

## 2026-12-27 · T1376 · Claude (Duet)
- done: the comparison screen runs the whole calculation: rigorous solution of T1373 one sequence at a time, sizes and costs of T1374 with the user's operating time, capital charge and uncertainty, and a search for better designs that says how far it is and stops on request (D776, D777). `runtime.evaluate_sequences_json` and `runtime.cost_sequences_json` give them to the app.
- checked: a browser test solves and costs both sequences of pentane, hexane and octane, stops a search after one of eight runs, and gets the purity of the comparison from the saved file. A Python test solves every saved flowsheet again: same product purities and reboiler duties to 1e-9.
- results that change: none.
- known limits: at the default targets of 98 % a sequence can take minutes in the browser. Mixtures with a wide boiling range (pentane, heptane, nonane) stop at `column_not_converged` ("negative flow") at once; they get no verdict.

## 2026-12-27 · T1407 · Claude (Duet)
- done: *How these numbers were calculated* under the tables of utilities, equipment costs and cash flow and in the project economics: equation, inputs, result and source of each number, in English and Turkish (D916).
- checked: each step of a price recalculated by hand in a test; the sums of the steps are the totals shown, on a solved column; a changed coefficient, price, operating time and discount rate changes its step.
- results that change: none. The answers of `utilities`, `costing` and `cash_flow` have a new field `traces`.
- not done: steps for the internal rate of return, the depreciation schedule and the minimum selling price.
- next / blockers: T1408.

## 2026-12-27 · T1408 · Claude (Duet)
- done: steps of recycle loops (all four methods), of the bubble-point column with its search for a purity or recovery, of the columns solved all at once (general, reactive, rate-based) and of the optimiser: starting values, iterations, tolerance, last residuals and why it stopped (D917). A run without results shows them too.
- checked: the numbers are those of the run in converged and failed runs; the answers of the examples are unchanged; fifteen examples and a plant with five loops take 15.50 s together, against 15.55 s before (best of six runs each, in turns; one flowsheet alone varies by up to 20 % from run to run, so the profile was read too: the steps take less than 0.3 % of a solve).
- results that change: none. `results.traces` has entries for loops and the optimiser; the answer of a failed run has a new field `traces`.
- not done: why SciPy ended a search is not recorded, because `study.py` belongs to ChatGPT's track.
- next / blockers: T1409.

## 2026-12-27 · T1400 · Claude (Duet)
- done: `evidence_index` lists what every case of `validation/` covers: components, methods, kind of unit, temperature, pressure, composition and kind of evidence, read from the case files (D900).
- checked: every case file is in the index and every compared value is counted once (`test_evidence_ranges.py`). 96 cases give 209 entries in about 5 ms.
- results that change: none.
- not visible on the site yet; the panel is T1404.
- next / blockers: T1401 matches a solved flowsheet to this index.

## 2026-12-27 · T1401 · Claude (Duet)
- done: `evidence_match` gives for every unit and phase equilibrium of a solved flowsheet: covered, partly covered with the differences, or no evidence with the reason (D901).
- checked: the flowsheets of the Validation Center find their own case, unchanged and after a change; a component without a case gives no evidence; an ethanol–water drum inside the measured range is covered (`test_evidence_match.py`). Run by hand over all examples of the site: 1 to 3 ms each. Most units of the examples are partly covered or have no evidence, which is the state of the cases.
- results that change: none.
- not visible on the site yet; the panel is T1404.
- next / blockers: T1402 (ranges and origin of the parameters), T1403 (error statistics).

## 2026-12-27 · T1402 · Claude (Duet)
- done: `evidence_origins` lists every correlation and pair parameter that a solution uses with origin, source, range, use, distance outside the range and value (D902). *Data quality* shows it after a run and takes its "outside their range" from it.
- results that change: none in the solver. *Data quality* now counts pairs outside their measurements and leaves out properties that the method does not read, so its number "Outside their range" changes.
- checked: known gaps of the HDA plant (hydrogen–benzene measured at 303 K only), estimated and missing pairs, dissolved gases with and without Henry's law, entered correlations, columns, K-values, GERG-2008 (`test_evidence_origins.py`); the values are those of the property table.
- next / blockers: none.

## 2026-12-27 · T1403 · Claude (Duet)
- done: number of points, mean absolute error, root mean square error, bias and largest deviation per quantity, method, field and kind of evidence, from the run of the cases (D903). Shown in the Validation Center after a run and in the summary of `opd benchmark` in every pull request.
- checked: two groups recalculated without the runner (bubble pressures of propane and butane from the fugacities of Peng–Robinson, hydrate temperatures) agree to 1e-6; kinds of evidence are never pooled; no compared value is lost (`test_evidence_errors.py`). All 96 cases: 1669 values.
- results that change: none.
- next / blockers: T1404 puts T1401 to T1403 into the results.

## 2026-12-27 · T1404 · Claude (Duet)
- done: *Results → Evidence* lists balances, ranges, parameters, published cases and gaps of the solved flowsheet; each line opens what is behind it, and the named cases can be solved there to see the errors (D904).
- results that change: none.
- checked: `evidence.test.tsx` (sentences, links, failure), `e2e/evidence.spec.ts` (HDA example, Turkish, 390 px).
- next / blockers: T1405 prints the same list.

## 2026-12-27 · T1409 · Claude (Duet)
- done: *Calculation steps* shows for each stream its phases, K-values, molar mass, enthalpy, density and heat capacity, by family of methods (D918). A flash with K-values of the user or of Grayson and Streed no longer shows the equation of an equation of state.
- checked: the numbers of the steps are those of the stream table and add up, for ten combinations of methods, two liquids and steam.
- results that change: none. The answer of a run has the field `traces` for these steps; it is not saved with the flowsheet.
- not done: steps for entropy and viscosity; streams of salt solutions.
- next / blockers: T1410.

## 2026-12-27 · T1410 · Claude (Duet)
- done: an information button beside the results in the stream table, unit results (Results, side panel and settings window), utilities, equipment costs, cash flow and project economics opens the step that gave the number (D919).
- checked: tests by keyboard, for a chosen stream and for each case without a step; an end-to-end test with the real engine, by keyboard and at 390 px.
- results that change: none.
- not done: no button beside the figures of the other analysis tools, which have no steps.
- next / blockers: T1411 needs T1401.

## 2026-12-27 · T1432 · Claude (Duet)
- done: a hint at every number field, table cell and box for rows of data when a typed number has two readings (D921).
- checked: tests in both languages, for what gives a hint and what does not; the reading itself has the same test as before.
- results that change: none.
- not done: fields of type "number" (a few counts and tolerances), where the browser reads the number.
- next / blockers: T1433.

## 2026-12-27 · T1433 · Claude (Duet)
- done: tests for each language of the list: texts, placeholders, numbers, formulas and units; print, Word and table with the same numbers as in English; every view without an error and within the width of a phone; the flash drum solved in each language gives the same file (D922).
- checked: the test of the texts finds each kind of mistake that is put into it; Turkish passes with 8423 texts.
- results that change: none. In Turkish small numbers of the salt solution tool have a decimal comma.
- next / blockers: T1434.

## 2026-12-27 · T1434 · Claude (Duet)
- done: a further language is one file and one line in the list of languages; missing texts appear in English and are counted by the build (D923).
- checked: a site built with a nearly empty test language (8444 texts missing) passes the language tests; the start stays at 406 of 420 kB; the service worker lists only English and Turkish.
- results that change: none.
- next / blockers: T1435.

## 2026-12-27 · T1435 · Claude (Duet)
- done: a glossary with 65 terms in thirteen languages, the words that stay as they are, and the checks that use them (D924).
- checked: a kept word that was translated and a term translated in another way are reported in a test.
- results that change: none.
- known limits: the terms have a source for their meaning; the translations have none and wait for a person who knows the subject.
- next / blockers: T1436.

## 2026-12-27 · T1436–T1451 · Claude (Duet)
- done: thirteen further languages with the texts of the app (D925), fonts for their scripts on the site, in print and in Word (D926), Arabic from right to left (D927), and the user guide in each (D928).
- checked: no text missing and no mistake found by the tests of the texts; the fonts and the direction in the browser test, on the page and in the page that is printed; the Word file from right to left in a test. The start of the site stays within its limit, and a language that is not chosen loads nothing.
- results that change: none; the flash drum gives the same file in all fifteen languages.
- known limits: machine translations that nobody has reviewed. Titles of examples, lessons and published cases are English in the further languages.
- next / blockers: a reader for each language.

## 27 December 2026 — T1411: limits, other ways and evidence at the step (Claude, Duet)

A fold at every calculation step shows the range of use with its source, what else the app offers, and the published cases of the unit (D920). Costs send the range of their correlation with the step, so the app prints it beside the size that was used. The limits of the property methods come from the data file of T1412 and the cases from T1401; nothing is copied. The tests cover the choice of limits, a unit with a method of its own, a size outside its range, and the published cases.

## 2026-12-27 · T1501 · ChatGPT
- Filtered dependent inputs in the optimiser. Explained known physical bounds and left unsupported limits explicit. Users supply ranges and may request an endpoint comparison using Study sensitivity on a copy (#405).
- Eight Study tests passed, TypeScript passed, checked both layouts with the flash example. An endpoint difference measures a signed change over that interval only.
- Next / blockers: T1502 after merge. G1 remains closed.

## 2026-12-27 · T1502 · ChatGPT
- Seeded starts in the Study preview (#417). One start remains the default. Additional starts participate in the same solve budget.
- In the analytic two-well tests with seed 0 the known minimum is zero. One start missed it in both dimensions (loss 0.0001). Four starts gave 0 in one dimension and 1.42e-13 in two. Repeated paths and paused heater results matched. 64 engine and six web tests passed, plus TypeScript and English/Turkish layout checks.
- Next / blockers: T1503. G1 remains closed.

## 2026-12-27 · T1503 · ChatGPT
- Verify objective and constraints independently at the selected point. Show margins, active bounds and correlation range gaps. A budget stop leaves only a provisional trial (#419).
- Tested changed objective, changed constraint, failure on the repeat, failed trials, exhaustive conflicts and a heater above reported ranges. Nine Study UI tests passed. Checked the result panel in English and Turkish with calculated heater data.
- Next / blockers: T1504. G1 stays closed.

## 2026-12-28 · T1409–T1411, T1432–T1451 · Claude (Duet)
- done: the texts that came with T1505 in the thirteen further languages; the trial of the live site opens the calculation of results (part `steps`) and every further language (part `further`), with pictures.
- results that change: none.

## 2026-12-28 · T1450–T1451 · Claude (Duet)
- done: three small faults seen on the live site after the languages went out: the closed language list took about a fifth of the header, an English process name was cut at its start in Arabic, and the count of units and streams in the status bar read in the wrong order in Arabic.
- results that change: none.

## 2026-12-28 · T1417 · Claude (Duet)

- done: the three methods that were left out though right remain now. A second liquid that only fitted parameters give is a caution, and any method may show that it describes a polar pair (D943). The method screen says that a method in the list is not proven right, in all languages.
- results that change: Wilson is no longer left out for pairs such as 1-butanol and water. 44 known mixtures: 3 → 0 right methods left out, 94 → 97 wrong ones remain. Thirteen further pairs with twelve methods: 2 → 0 and 25 → 21.
- next / blockers: none.
## 2026-12-28 · T1453 · Claude (Duet)
- done: a part `advice` in the trial of the live site. It presses *Calculate* for every advice of every example, reads the table on the screen, and opens and runs each changed copy.
- checked on the live site (b4ac20c, run 52190040972): 24 pieces of advice in 8 examples, from 9 rules, and the three of cumene again in Turkish on a phone. No error. Outcome, yearly cost, running cost and payback are those of the engine outside the browser; one running cost of 2.6 million differs by 0.03 USD. Every changed copy that is offered solved again to the same streams.
- known limits: the other 13 examples have no advice. The further languages were not tried here.
- results that change: none.

## 2026-12-28 · T1541 · Claude (Duet)
- T1541–T1551 passed to Claude Duet (D944). New engine calculation `plant_dimensions`: shape and dimensions of all 64 kinds of units, each marked calculated, entered or schematic (D945). 75 tests.
- Next / blockers: T1542, the viewer. The dimensions are not on a screen before that.

## 2026-12-28 · T1542 · Claude (Duet)
- New section *3D plant* in the results: viewer on three.js, loaded on opening (589 kB, 150 kB compressed), and a table with the source of every dimension. Items are drawn as bare outlines in rows until T1543–T1545. Start of the site 416 of 420 kB, texts 176 of 180 kB.
- Tested with the real engine in `web/e2e/plant3d.spec.ts`: loading only when opened, ten times open and closed, and a picture that is not empty.
- Next / blockers: T1543. The texts are close to their limit; keep new ones short.

## 2026-12-28 · T1543 · Claude (Duet)
- Upright and lying vessels, columns with platforms, reactors, beds, stirred tanks, evaporators and crystallisers drawn from their dimensions (D947). Tests check the shell against the table, and that each shape stands on the ground within its place, from 16 mm to 45 m.
- Next / blockers: T1544, the other equipment.

## 2026-12-28 · T1544 · Claude (Duet)
- Shapes for exchangers, kettles, air coolers, fired heaters, machines, solids equipment, membranes and pipe fittings. A test reads the list of shapes from the engine: all 64 kinds of units have a drawing, the multi-stream exchanger the neutral box.
- Next / blockers: T1545, the arrangement along the flow.

## 2026-12-28 · T1545 · Claude (Duet)
- Automatic arrangement along the flow (D948), and moving and turning equipment by pointer or buttons, with undo. No overlaps on all 35 examples and templates and on made-up plants of 50 and 200 units (`examples.fixture.json` holds their dimensions from the engine).
- Next / blockers: T1546, pipes through the free strips.

## 2026-12-28 · T1546 · Claude (Duet)
- Every stream has a pipe between nozzles (D949). A test follows each pipe of the 35 examples and templates and of plants with 50 and 200 units: none goes through equipment.
- Next / blockers: T1547, walking and selecting.

## 2026-12-28 · T1547 · Claude (Duet)
- Names, selection with the results of the unit or stream, walking, keys, touch and full screen (D1000). Browser test with the real engine: click, keys, moving by pointer, walking.
- Next / blockers: T1551, large plants and phones, before T1548.

## 2026-12-28 · T1551 · Claude (Duet)
- Measured plants of 48, 98 and 198 units and an imitated phone; the detail goes down below 30 pictures per second (D1001). Numbers: `docs/PLANT_3D_SPEED.md`.
- The first measurement found that a very slow machine never got the simpler picture, since every gap over a second counted as a pause. Corrected.
- Checked again after two rows showed the simpler drawing slower: the count was wrong, not the drawing. Drawn picture by picture on the same turn, every step is faster (2.1 to 3.9 times from full to simplest); `web/scripts/plant-speed.mjs` holds that.
- Not measured: a real phone, a computer with a graphics card.
- Next / blockers: T1548, colours and flow.

## 2026-12-28 · T1548 · Claude (Duet)
- Colours for temperature, pressure and flow with a scale, and marks that move along the pipes (D1002).
- Found by the pictures of the site during an update: an open page asked for a file of the old version and showed the crash page. The 3D plant now says what is missing and offers to reload.
- Next / blockers: T1549, looking inside.

## 2026-12-28 · T1549 · Claude (Duet)
- Transparent and cut shells with trays, packing, tubes, beds and agitators (D1003).
- Next / blockers: T1550, export and two arrangements.

## 2026-12-28 · T1550 · Claude (Duet)
- glTF export and the automatic arrangement beside the user's own (D1004). The file of the CHEMCAD-validated HDA plant (1.9 MB) has no error or warning in the validator of Khronos and opens in trimesh, another program, with all 61 parts at the right size.
- State: T1541–T1551 are all done. Open: speed on a real phone and with a graphics card, and a look at the drawing by a person; the pictures of the job `plant pictures` could not be downloaded in this session.
- Next / blockers: none in Module 9.

## 2026-12-29 · T1454 · Claude (Duet)
- Common frame of the input windows in `web/src/flowsheet/window/` (D1005), with tests: what is missing in words, one of several inputs, streams on the drawing, going from the line to the field. No calculation changed. Every unit, feeds and products included, opens in it.
- Next / blockers: T1455, the fluid equipment.

## 2026-12-29 · T1455 · Claude (Duet)
- Splitter: one field for each outlet with the name of its stream, the open one shows the rest; a value for the open one opens another in the same step. Component splitter: what goes to the top and to the bottom side by side, "set all to 1 / 0". Pump, compressor, expander, valve, pipe and mixer needed nothing beyond the frame. The engine splits by fractions only (T1554 lists the flows).
- Next / blockers: T1456, heat and flash.

## 2026-12-29 · T1456 · Claude (Duet)
- Two-stream exchanger: hot and cold side next to each other under the names of their streams, one thermal value across both, U and A as one. Heater, flash, three-phase flash and decanter already stand in the order of the frame (pressure, then one thermal condition). Subcooling, superheat and temperature change need the engine first (T1554).
- Next / blockers: T1457, the columns.

## 2026-12-29 · T1457 · Claude (Duet)
- Shortcut column: light and heavy key next to each other with their recoveries. Column calculated stage by stage: condenser and reboiler each with type, mode and value; a purity takes the place of the reflux ratio, a recovery that of the distillate rate, as the engine does it. The window says that stages are counted from the top. A value shown in grey in its input no longer stands a second time under "Calculated", in every window (Berkay's wish).
- Next / blockers: T1458, the reactors.

## 2026-12-29 · T1458 · Claude (Duet)
- Reactors: coefficients (and orders, where there is a rate) in one table with a row for each component, and the reaction written out below it. "Adiabatic" beside temperature and duty; for the engine it is a duty of zero. A temperature profile and a utility with U along a PFR are not in the engine and not offered.
- Next / blockers: T1459, all other types and the last check.

## 2026-12-29 · T1459 · Claude (Duet)
- One test opens the window of all 64 types with the errors that the engine gives for an empty unit: each has its field in the first section, the line at the bottom names it, and a click leads there. The engine keeps that list true with a test of its own. Three types need another property method first; there the line opens that page. The browser test builds feed, pump, mixer, heater and column for ethanol and water from the windows and solves it.
- Next / blockers: none in the window tasks; T1554 lists what the engine would need for the choices of CHEMCAD that are not offered.

## 2026-12-27 · T1504 · ChatGPT
- Additional Study objective choices and basis labels (#420). Recovery and waste are selected per solved product outlet. NPV uses the scope in D953.
- Compared heating and cooling trials with the utility, costing, waste, footprint and cash flow reports. Tested missing financial inputs, currency and a power search. 68 Python and nine UI tests passed, plus TypeScript and EN/TR layouts.
- Next / blockers: T1505 needs T1503 and T1504. T1506 needs T1500 and T1502. G1 remains closed.

## 2026-12-27 · T1505 · ChatGPT
- Matched valve/expander, single/intercooled compressor and exchanger alternatives under Optimisation (#421). Results open as editable copies. D954 describes matching and limits.
- Eight engine tests passed, including rejected mismatches and reopening both variants. Eleven interface tests and TypeScript passed. Checked the plate form in English and Turkish.
- Next / blockers: T1506 is independent of this comparison. G1 stays closed.

## 2026-12-27 · T1506 · ChatGPT
- Sampled Study preview with an announced solve count and resumable steps (#422). See validation/T1506.md and D955.
- The independent 33-solve heater scan agreed at every point. The nominal and sampled settings differ, and a constraint moves the sampled choice. Tested failed scenarios, invalid budgets, input overlap and the count before starting. Checked English and Turkish forms.
- Next / blockers: T1507 after the two open Study tasks. G1 stays closed.

## 2026-12-28 · T1508 · ChatGPT
- Compared Study with three published optima after freezing D957 (#428). All finite scans and cold replays agreed. Continuous Beale missed the coordinate and objective limits. See validation/T1508.md.
- Next / blockers: T1509. G1 remains closed. These analytic functions give no evidence for distillation rankings.

## 2026-12-28 · T1509 · ChatGPT
- Added a reproducible System 2 replay and three published indirect winners (#429). Fixed D958 first. Both System 2 totals miss and the indirect train misses two purity targets.
- Next / blockers: T1510. Missing CET inputs recorded in QUESTIONS.md. G1 stays closed.

## 2026-12-27 · T1507 · ChatGPT
- Compare up to three verified designs with objective, inputs and constraint values. Open or download a separate editable OPD file for each (#423).
- Round-tripped heater projects through JSON and engine validation. Solving again reproduced objectives and constraints. Tested ranking in both directions and fewer feasible points. Inspected English and Turkish result tables at phone width.
- Next / blockers: T1508 requires prospective comparison limits. G1 stays closed.

## 2026-12-28 · T1510 · ChatGPT
- Reuse identical shortcut results within generated four- and five-component comparisons (#430, D959). 74 targeted tests passed. Exact screening figures and reasons match uncached runs.
- Next / blockers: distinct feed states prevent 10 and 20 solves. First ternary comparison took 20.751 s locally. G1 is closed so skip T1511–T1521 and continue with T1522.

## 2026-12-28 · T1522 · ChatGPT
- Added metadata beside all 21 OPD examples, with source pointers, categories, input references, limits, assumptions, alternatives and linked checks (#431, D960). The saved documents and OPD schema are unchanged.
- All 23 template tests pass. Next / blockers: T1523 requires explicit supported ranges. G1 stays closed.

## 2026-12-28 · T1523 · ChatGPT
- Added capacity, purity requirement, recovery, reflux factor and top velocity to two design goals (#432). Only a converged design meeting the requested purity opens. See D961 for scope.
- 25 engine and 6 web checks passed, including half-load and saved-point solutions for the HDA and benzene/toluene shortcuts. Checked English and Turkish at phone width.
- Next / blockers: T1524 template library. G1 remains closed.

## 2026-12-28 · T1524 · ChatGPT
- Search and filter templates from Design Goals (#433). The library displays source descriptions, case references and input limits alongside localised process names. Opening a template copies the document.
- Checked English and Turkish filtering, empty results, source display, opening and phone layouts. Next / blockers: T1525. G1 stays closed.

## 2026-12-28 · T1525 · ChatGPT
- Recorded scope and known gaps for five petrochemical examples (#434). Replayed 43 pre-existing checks. The HDA R-6 duty remains outside its 1% limit. 24 metadata tests passed.
- Next / blockers: T1526. Missing primary references tracked in QUESTIONS.md. G1 remains closed.

## 2026-12-28 · T1526 · ChatGPT
- Added two rigorous Patil designs and a two-solvent extractive column to the template library (#435). Verified each OPD against its reference document, with source details in validation/T1526.md.
- Next / blockers: T1527. Keep the two unmatched teaching examples unverified. G1 remains closed.

## 2026-12-28 · T1527 · ChatGPT
- Added a Rankine cycle, its turbine and a heat recovery example (#436). Five existing benchmark limits passed and the cycle closes under D962.
- Next / blockers: T1528. Missing whole-cycle reference checks are recorded in QUESTIONS.md. G1 remains closed.

## 2026-12-28 · T1528 · ChatGPT
- Added three hydrogen templates (#437). Six shift checks pass. The reforming quotient agrees with the original NBS table under the existing test limit. 31 Python tests passed.
- Next / blockers: T1529. No matched hydrogen purification benchmark. G1 remains closed.

## 2026-12-28 · T1529 · ChatGPT
- Replayed 26 fixed checks for two-stage membranes and CO₂–water equilibria (#438). Seven discrepancies remain visible. The library shows scope and gaps in source language. 35 Python and 6 web tests passed.
- Next / blockers: T1530. No complete physical solvent train reference. G1 stays closed.

## 2026-12-28 · T1530 · ChatGPT
- Added ammonia equilibrium and methanol packed-bed templates, checked MTBE activity balance and recorded DME gaps (#439). 37 Python tests passed. D963 was pushed before comparison.
- Next / blockers: T1531. The MTBE outlet lacks independent evidence. G1 remains closed.

## 2026-12-28 — T1529 Selexol source audit — ChatGPT

- Read Kenkel A7–A8, documented the molar-flow discrepancy and confirmed 12 equilibrium stages and PC-SAFT. Froze D964 before any simulator comparison.
- Next / blockers: T1529 remains partial pending the DEPG definition and PC-SAFT settings. Confirm the molar-flow convention before using the printed totals. Stop at the maintainer's commit checkpoint.

## 2026-12-28 · T1530 · ChatGPT

- Audited the Nieminen article and supplementary S1–S2 streams, recorded replay inputs and gaps, and fixed D965 before any simulation comparison.
- Added candidate reference notes to T1514 and T1518 after reading Mtogo Tables 1–4.
- Next / blockers: maintainer commit first. Gas-phase RPLUG and isolated flashes are candidates for an alternate-property-method check. The exact Aspen methods, RADFRAC feed trays/specifications and liquid-reactive equilibrium remain unresolved. Keep T1530 partial.

## 2026-12-28 — T1530 Nieminen replay — ChatGPT

- Ran the isolated S1 packed bed with alternate SRK and S2 FLASH3 with alternate Peng–Robinson. Under D965, 16 of 22 checks pass. RPLUG misses outlet temperature. FLASH3 misses both outlet totals, both CO2 rates and liquid methanol purity. The case, CSV and exclusions are linked from validation/T1530.md.
- 50 targeted Python tests passed with four workers. The chemical and Nieminen replay outputs match their recorded CSVs.
- Next / blockers: T1531 after the maintainer's commit checkpoint. The matched Nieminen replay stays partial pending the Aspen input deck or equivalent settings and clarification of the disputed references. G1 stays closed.

## 2026-12-28 - T1531 refrigeration sources and limits - ChatGPT

- Recorded Purdue's worked valve cycle and Nakaravarayut and Prasartkaew's Table 5 refrigerant loop in validation/T1531.md. D967 fixes comparison limits and the alternate property method before replay.
- Next / blockers: maintainer commit first. Build and replay the two candidate templates. The article's unreported valve quality and isentropic discharge temperature remain gaps. G1 stays closed.

## 2026-12-28 - T1531 refrigeration replay - ChatGPT

- Added two R-134a OPD templates, English and Turkish catalog text, and paired reference cases. Both PRSV loops close. Purdue passes 13 of 13. The biomass loop passes three of ten, with seven recorded gaps under D967.
- Replayed both cases and ran 87 affected Python tests with four workers. Template metadata paths now compare in POSIX form on Windows. The catalog contains 35 matching project and metadata pairs.
- Next / blockers: maintainer commit. The biomass comparison remains partial pending the Table 5 REFPROP details and missing state results. T1532 follows the checkpoint. G1 stays closed.

## 2026-12-28 - T1532 water treatment replay - ChatGPT

- Added the standalone El-Dessouky and Ettouney single-effect sizing case. All four literature checks pass the precommitted D968 limits. Recorded the IF97 superheat treatment and the source's steam-flow rounding in validation/T1532.md.
- Ran 50 affected Python tests with four workers, including the case schema and replay, the benchmark inventory checks, and the focused mass, salt and first-law closure test.
- Next / blockers: maintainer commit. The evaporator template needs a documented seawater composition and liquid-feed pressure. Reverse osmosis needs reconciled first-pass stream readings and matching transport data listed in QUESTIONS.md. G1 stays closed.

## 2026-12-28 - T1528 NETL Case 1 sources and limits - ChatGPT

- Audited the published reformer, shift, condensate and PSA boundaries. Recorded source balances, equilibrium diagnostics, missing inputs and prospective criteria in validation/T1528.md and D969.
- Next / blockers: maintainer commit first. Prepare isolated reforming and conditional knock-out cases after the checkpoint. Stage-wise shift and predictive PSA remain partial pending source settings.

## 2026-12-28 - T1528 NETL Case 1 replay - ChatGPT

- Added the isolated primary reformer and conditional water knock-out templates, localized catalog text and paired cases. Eighteen of 19 NETL checks pass D969. The flash gas water molar-flow gap is recorded. The catalog contains 37 template pairs and Validation Center has 101 cases.
- Replayed all 25 linked hydrogen rows and passed the targeted checks by direct Python invocation. The managed shell denied pytest creation of its system-temp base directory, blocking the four-worker run.
- Next / blockers: maintainer commit. Keep the matched replay, stage-wise shift and predictive PSA partial pending the source inputs in QUESTIONS.md.

## 2026-12-28 - T1377 Lin sources and limits - ChatGPT

- Read the original supplementary workbook and cost equations. Recorded EPB 118 and 811 as the matched replay candidates. BPP 118 and 811 remain partial because the published product rates differ and Aspen PR interactions are unconfirmed.
- Fixed D970 and the Lin validation protocol before any solve.
- Next / blockers: maintainer commit first. Replay the two EPB pairs under D970. The original thermodynamic parameters and stage-counting convention remain unresolved. G1 stays closed.

## 2026-12-28 - T1377 Lin ranking replay - ChatGPT

- Applied committed D970 to both EPB feeds. EPB 118 reproduces the conditional indirect TAC ranking. EPB 811 keeps the published cost ordering and meets the shared separation specifications, but remains unresolved at the investigation thresholds.
- Saved the replay, per-quantity CSV and fixed-reflux diagnostic. Ran 45 focused and template tests with four workers. The primary replay took about 190 s across both cases and runs outside the normal tests.
- Next / blockers: maintainer commit and G1 decision. Resolve the EPB 811 source settings in QUESTIONS.md. BPP remains partial pending matched rates and original PR interaction data.

## 2027-01-01 - T1530 Rossetti ammonia replay - ChatGPT

- Applied committed D971. The isolated SRK flash passes four of six independent checks, including duty. Dissolved N2 and CH4 remain gaps. All six published bed extents fall below their unscored SRK equilibrium extents.
- Recorded the comparison and actual binary parameters in validation/T1530.md. Four focused tests passed with four workers. The chemical template replay retained its six recorded DME gaps.
- Next / blockers: maintainer commit. Obtain Rossetti Table S7, Figure S1, per-bed catalyst loadings and matched Aspen settings before attempting a predictive loop.

## 2026-12-28 - T1525 Cumene Unit 800 source audit - ChatGPT

- Checked the existing transcription against the maintainer-supplied WVU original. Stream 3 fails component and atom closure. The reactor and loop share a smaller stoichiometric residual. The isothermal diagnostic gives 66.64% propylene conversion at 6.50 m³ with linear pressure versus 91.79% in Table 1. The table reports 350 °C only at the two endpoints.
- Recorded D972 and validation/T1525.md before an engine solve. The prior petrochemical checks were left at their recorded results.
- Next / blockers: maintainer commit first. Compare the E-803 and E-805 utility-side duties under D972. See the cooled R-801 amendment below.

## 2026-12-28 - T1525 Cooled R-801 limits - ChatGPT

- Checked the reported steam conditions, U, area and duty against the WVU PDF. With constant 254 °C coolant they imply a mean gas temperature near 377 °C. Retained the isothermal diagnostic and the printed rate laws. Amended D972 with a conditional nonisothermal model, comparison limits and unscored hot-spot sensitivities.
- Next / blockers: maintainer commit first. Run the conditional cooled-bed and condenser duty comparisons. The original property and shell-side settings are still needed for a matched reactor replay. No engine solve was run at this checkpoint.

## 2026-12-28 - T1525 Cooled R-801 comparison - ChatGPT

- Applied frozen D972 from e0837d8. Both cooled reactor runs miss conversion, p-DIPB and outlet temperature. Their cumene and heat-removal deviations are within limits. Both IF97 condenser utility checks pass. Recorded the tighter integration checks and all unscored perturbations in validation/T1525.md.
- Next / blockers: maintainer commit. The matched loop remains partial pending the source settings and corrected stream data listed in QUESTIONS.md.

## 2026-12-28 - T1533 Template regression check - ChatGPT

- Recorded D973 before the range run. The existing engine report reuses the
  Validation Center benchmark answers and checks uncovered saved points and
  distinct endpoints with the reference adapter. New or worsening misses block
  CI, and recorded misses contribute no passes.
- All 37 saved points solved. Both D961 cases rejected the same four open
  boundaries. Thirty-five templates have no range. The 18 linked cases
  produced 126 passes and 24 recorded gaps. The standalone replay passed
  in 27.56 s, and the full report passed with 18.67 s (0.31 min) added for
  the template check locally.
- The affected template tests passed with four workers (56 tests), including
  a deliberately broken flash and a growing-gap check.
- Next / blockers: maintainer commit. Existing source work remains partial.
  Finite endpoint references and explicit bound openness in sidecars remain
  open. See validation/templates/README.md and QUESTIONS.md.

## 2026-12-28 - T1534 Controlled flowsheet changes - ChatGPT

- Added four validated OPD edits with parent and rule provenance. D974 records
  the rule preconditions, exact port-aware structure comparison and reported
  cap of 32 distinct candidates. The rules support existing recycle flowsheets.
- Passed 160 focused tests with four workers in 22.18 s, including a solved
  chained edit and symmetric graphs with different connections. The template
  replay passed in 34.10 s with 37 saved points solved, 126 measurement passes,
  24 recorded gaps and eight documented open boundaries.
- Next / blockers — maintainer commit. T1535 and T1536 still depend on G1.

## 2026-12-28 - T1537 Product route comparison - ChatGPT

- Recorded D975 before comparing routes. The inventory has three benzene
  routes, two each for toluene and p-xylene, and six single-route products.
  HDA uses the D961 template. The two saved Patil designs yield different
  component rates and lack complete equipment estimates.
- Added a sourced common-basis engine table with refusal codes. The
  synthetic pair exercises successful costing at matched load and year.
  The filter-cake check covers crystals and entrained mother liquor.
- Passed 98 affected Python tests with four workers. The template replay
  solved 37 saved points, with 126 measurements within limits, 24 recorded
  gaps and eight documented open-boundary rejections.
- Next / blockers - maintainer commit. A costed comparison of library routes
  needs matched product rates and equipment sizing data. T1535 and T1536
  still depend on G1.

## 2026-12-28 - G1 and T1511 part 1 - ChatGPT

- Recorded the maintainer's opening of G1 on D970 EPB 118 in D976.
  EPB 811 remains unresolved pending the authors' parameters.
- Audited three open originals in validation/t1511/SOURCES.md.
  None gives a complete finite-stage comparison of the five simple trains.
  D977 fixes the common purity and recovery basis, the two specifications
  per column, candidate reasons, closure tolerances and the solve budget.
- Extended the common product plan to four components and tested closure
  with unequal feed component rates. The two ternary fixtures had identical
  product plans, statuses, product results and figures before and after the
  change. Passed 82 focused tests with four workers in 129.89 s. The template
  replay solved 37 saved points in 26.89 s, with 126 measurements within
  limits and 24 recorded gaps.
- Next / blockers - maintainer commit. Wire the bounded four-component
  rigorous matching in part 2. A matched published example is still needed
  for validation.

## 2026-12-28 - T1511 part 2, bounded rigorous runs - ChatGPT

- Wired the five four-component trees through the existing rigorous column
  design and assessment. Added D977 component closure and common recovery
  checks, round-robin attempts, and time and reason reporting. Four-component
  results carry the not-validated label.
- Claude replaced the first replay, whose line tracing and 10 s slices
  stopped every tree early. With 240 s per tree all ten trees solve and
  balance. None matches the common planned purity within 5e-6, so there is
  no ranking. All alcohol trees and two of five hydrocarbon trees meet the
  caller's minima. See validation/t1511/RIGOROUS.md.
- Recorded the prospective Ghadrdan Table 1 shortcut criteria in D978.
  All 129 affected tests passed in 133.76 s. After adding the explicit
  overall cap check, all three short four-component tests passed in 2.09 s.
  Both ternary fixtures matched their frozen numerical outputs exactly.
  The template replay passed in 20.90 s with 37 saved points solved,
  126 measurements within limits, 24 recorded gaps and eight documented
  open boundaries.
- Next / blockers - maintainer commit before running the Ghadrdan shortcut
  comparison. Finite-stage ranking remains pending completed D977 solves
  and an independent matched reference.

## 2026-12-28 - T1511 part 3, Ghadrdan Table 1 - ChatGPT

- Transcribed Table 1 on p. 1383 and replayed the five simple trains using
  the frozen D978 basis and the engine's adjacent-key Underwood calculation.
  All final recoveries and component balances close on the common plan.
- Nine of 20 boilup values pass. The raw order and winner group differ.
  Three of six source-distinguishable pairs become unresolved. Recorded
  an unscored volatility sensitivity and the effect of fixing the terminal
  B/C feeds in validation/t1511/GHADRDAN.md. One focused test passed.
- Next / blockers - maintainer commit. The source shortcut volatility and
  pressure settings and full impurity allocation remain open. The
  finite-stage runs still need common-purity solutions and an independent
  matched reference and remain not validated.

## 2026-12-28 - T1511 part 4, floating purity - ChatGPT

- Recorded D979 after the D977 runs and before testing the rate correction.
  Four-component trials now use the ternary material-balance formula to
  correct floating terminal-product purity. Independent missed cuts can
  be adjusted in one retry. Kept the common purity tolerance, recovery
  minima, balance limits and attempt budget.
- All 10 sequence evaluation tests passed with four workers in 52.87 s,
  including a solve-free check of both correction signs and two misses.
  The offline replay reports recovery deviations by row and per-component
  recovery spread across measured rows.
- Claude ran both feeds. All ten trees match the common purity after one
  correction and meet the minima. The duties cannot be distinguished.
- Next / blockers - one tree takes 70 to 155 s, more than the 55 s budget
  in the app. A matched finite-stage reference is still needed for
  validation.

## 2026-12-28 - T1512 part 1, five components within a budget - ChatGPT

- Recorded the D980 feeds, acceptance limits, scheduling order and duty-group
  coverage rule before any five-component rigorous solve. The shortcut screen
  kept all 14 trees on both engineering feeds.
- Extended the D979 design, assessment and budget loop to four-column trees.
  Six-component runs remain at screening. Added the resumable offline CSV
  replay and documented the duplicate reflux work and exact column reuse
  opportunities. No change to the column solver.
- Six focused tests passed with four workers. The solve-free comparison
  matched the previous plans and design documents exactly on 32 fixture
  feeds. The replay worker and coverage logic passed a no-solve smoke check.
- Claude ran both feeds. The full runs qualify 12 and 10 of 14 trees, the
  others ran out of time before their correction. Within the 55 s budget no
  tree qualifies on either feed. See validation/t1512/README.md.
- Next / blockers - shorten the runtime (exact reuse, corrected column only),
  then repeat. Memory and phone times and an independent matched reference
  remain open. Results are not validated.

## 2026-12-29 - T1512 part 2, exact column target reuse - ChatGPT

- Recorded D981 before timing the first screening choice on each feed.
  The five-component path reuses exact target evaluations and completed
  target profiles with identical inlet state, thermodynamics and column
  specifications. The reference adapter rebuilds balances and traces.
- Hydrocarbon SEQ-8 fell from 289.7 s and 124 solves to 139.8 s and 72.
  Alcohol SEQ-6 fell from 108.5 s and 114 solves to 50.2 s and 55.
  The complete rigorous results were identical on both trees.
- Trialled previous-profile starts with cold fallback. Both feeds exceeded
  the prospective stage mole fraction difference limit, so the trial
  was removed. See validation/t1512/README.md and measure.py.
- All 14 focused sequence and column target tests passed with four workers.
  The column test compares results and trace, confirms reuse across unit
  IDs, and checks that changing the target or leaving the scope solves again.
- Reran both feeds. All 28 trees qualify in the full runs, the 22 earlier
  ones with identical figures. The bounded runs qualify none, so D980
  coverage fails on both feeds.
- Next / blockers - a longer allowance or a faster column solver for five
  components. Desktop and phone measurements and independent validation
  remain open.

## 2026-12-29 - T1513, utility-selected column pressure - ChatGPT

- Recorded D982 before running any case. Added opt-in shortcut pressure
  selection using the existing utility catalogue and 10 K approach.
  Rigorous columns reuse the selected pressures and check the actual
  utilities and any documented decomposition limit.
- Pentane / hexane / heptane moved to cooling water on both trains. The
  direct train's annual utility advantage fell from USD 510,156 to
  USD 131,920, within the USD 185,291 D772 band. Its raw lead remained.
  The propane trains did not converge. The aromatics retained the
  fixed pressures and bills. All results are not validated.
- The 130 existing affected tests passed with four workers. All eight
  new tests passed after correcting the synthetic solved-point fixture.
  The template replay passed with 126 measurements within tolerance,
  24 recorded gaps and eight recorded open boundaries.
- Next / blockers - maintainer commit. T1513 is partial pending a ranking
  reversal at matched product specifications and an independent reference.
  The site has no controls for the engine option. See validation/t1513.

## 2026-12-29 - T1514, condenser-to-reboiler heat recovery - ChatGPT

- Recorded D983 before calculation. Opt-in ternary evaluation preserves the
  baseline and adds the single coupled alternative. The report includes
  donor pressure, exchanger endpoints, trim utilities, closure and cost.
- The direct D982 pentane / hexane / heptane sequence recovers 2.687 MW at
  11.000 K after raising T-2 from 101.325 to 299.944 kPa. The annual bill
  falls by USD 366,528 with a USD 152,036 scenario band. The estimated
  incremental total-module capital is USD 983,754.
- All 130 affected tests passed with four workers. The template replay
  passed with 126 measurements within tolerance, 24 recorded gaps and
  eight open boundaries. The engineering replay took under 27 seconds.
- Next / blockers - maintainer commit. T1514 stays partial and not
  validated. All four Mtogo et al. table arithmetic checks pass at the
  D983 limits. Matched Aspen inputs and individual exchange duties remain
  open. The Sequences interface has no link controls or linked-cost
  display. See validation/t1514.

## 2026-12-29 - T1515, several feeds and mixed products - ChatGPT

- Recorded D984 before calculation. Added optional adiabatic inlet mixing,
  ordered product groups, and range checks on the finite-stage products.
  Generated cuts stop at group boundaries. Both two-feed trains and the
  single blend cut pass their product specifications. The largest overall
  component and energy residuals are 1.42e-14 mol/s and 6.98e-9 W.
- Compared the legacy request with the parent commit in fresh processes.
  Generation, screening and the full SEQ-1 rigorous result matched exactly.
  The focused tests exercise the one-feed and singleton aliases, candidate
  cuts, composition misses and component imbalance.
- The four-worker sequence suite passed all 166 tests. The template replay
  passed with 126 measurements within tolerance, 24 recorded gaps and eight
  open boundaries. The engineering replay took about 57 seconds.
- Next / blockers - maintainer commit. T1515 remains partial and the results
  are not validated. A matched independent reference remains open, and the
  Sequences interface lacks multiple-feed and product-group controls and
  grouped results. See validation/t1515.

## 2026-12-29 - T1518, two-pressure azeotropes - ChatGPT

- Recorded D991 before calculating. The separate engine request reuses
  T1372, requires a five percentage-point shift and builds two rigorous
  OPD columns with a material-balance recycle estimate.
- Acetone / methanol at 100 and 1,000 kPa shifts 43.776 percentage
  points. Both engineering products reach 99.721% purity and recovery
  with a 16.157 mol/s recycle and a maximum overall component residual
  of 6.21e-8 mol/s. Ethanol / water shifts 0.324 percentage points and
  is declined. The maximum-boiling case exercises screening and topology.
- The Mtogo et al. endpoint comparison passes both temperature checks
  and the low-pressure composition. The high-pressure composition and
  shift miss D991 by differences of 0.03854 and 0.03024. The conditional
  replay returns 77.680% purity and 2.608 MW against 99.5% and 8.875 MW.
- All 27 focused pressure-swing and T1372 screening tests pass with two
  workers. The engineering and conditional replay completed. No templates
  changed.
- Next / blockers - maintainer commit. The task stays partial and not
  validated pending exact fresh-feed state, Aspen pair coefficients and
  matched stream and block inputs. The site still lacks pressure-swing
  request controls and recycle evidence. See validation/t1518.
## 2026-12-29 - T1520, sequence ranking robustness - ChatGPT

- Recorded D988 before calculations. Added a separate robustness request
  for solved comparisons with affine tariff and hours sensitivities,
  rigorous feed-flow trials, discrete thermo scenarios and a D772
  cost-versus-utility-CO2 frontier.
- Fixed-pressure alkane cooling water turns at USD 6.920910493/GJ. With
  cooling water at the hypothetical USD 20/GJ, LP steam turns at
  USD 71.891368752/GJ. Both fixed-assignment bill substitutions close
  within USD 4e-9/year. From 90 to 110 mol/s there is no bracketed
  feed turning point. PR and SRK both qualify. Under the hypothetical
  tariff both trains are non-dominated.
- Eight focused and runtime tests passed with two workers. The full replay
  took 132 seconds and is reproducible with the documented command.
- Next / blockers - maintainer commit. T1520 stays partial and the results
  are not validated. A matched published comparison remains open.
  The Sequences interface lacks the scenario controls and the turning
  point, uncertainty and frontier displays. See validation/t1520.
## 2026-12-29 - T1516, feed flash before the direct train - ChatGPT

- D985 fixes the phase screen and product, balance and cost limits. The
  opt-in adiabatic flash sends liquid to the original first-column feed
  tray and vapour one tray above it. The earlier bypass overran the
  light-product impurity allowance at the tight pentane slate.
- The matched pentane / hexane / heptane replay meets the common products
  within 1.31e-7 for purity and recovery. The largest overall component
  error with the flash is 8.74e-6 mol/s. The bill decreases by USD 256.44
  per year inside a USD 203,661.81 D772 band. Estimated module capital
  increases by USD 47,384.48.
- The saturated-liquid propane feed is refused. Its 2% vapour counterpart
  passes the phase gate, but its baseline first column fails with negative
  stage flow. Both outcomes are in the replay.
- The legacy generation and screening payloads match the pre-change
  payloads exactly. All 135 other affected regression tests passed, and
  all seven flash tests passed after fixing the routing test failure. The
  three-case Windows engineering replay passed.
- Next / blockers - maintainer commit. T1516 stays partial and results are
  not validated. A matched published case and a converged propane baseline
  remain open. The Sequences interface needs a flash control, paired
  evidence and a way to open the alternative flowsheet. See validation/t1516.

## 2026-12-29 - T1517, solvent absorption and regeneration - ChatGPT

- D990 sets the refrigeration gate, common product basis, closure and
  operating-cost limits. A separate opt-in request solves the ordinary
  column and the user-specified absorber, stripper and solvent recycle.
- Both propane / n-pentane routes match within 0.004323 in purity, 0.000309
  in recovery and 0.004702 in relative product rate. The absorber loop
  returns 19.92716 mol/s of n-decane and loses 0.14620035 mol/s. Its
  USD 1,726,914 annual operating bill includes USD 842,114 for make-up.
  The ordinary bill is USD 365,170, with a USD 176,510 D772 difference
  band. The 1.8 MPa case is refused at 329.585 K with cooling water.
- All 39 focused tests passed with two workers. The two-case replay
  passed in 13.8 seconds. No template changed.
- Next / blockers - maintainer commit. T1517 remains partial and not
  validated pending a published comparison with matched products, solvent
  balances and duties. The Sequences interface needs solvent and design
  inputs and paired results. See validation/t1517.
## 2026-12-29 - T1535, reaction recycle structure - ChatGPT

- Recorded D986 before calculation. Douglas's textbook was readable through
  a copy found online. Wiley's abstract was
  readable and its paper PDF was inaccessible.
- Added an engine request for two-recycle reaction structures with a vapor
  purge, explicit by-product exit and boiling-ordered liquid cuts. The
  direct physical HDA structure matches Fig. 12.2-5 at screening scope
  using T1534. Its 13-iteration solve returns 90.02047 mol/s gas and
  2.65629 mol/s liquid. The maximum component residual is 5.88e−8 mol/s.
- The separate sharp replay passes the Table 12.2-1 comparison. Its maximum
  boundary difference is 0.034 against the 0.15 table-unit limit. All 107
  focused tests passed with two workers. The saved templates were unchanged.
- Next / blockers - maintainer commit. T1536 can use the generated OPD
  documents. Quantitative physical separation performance remains not
  validated. The web interface lacks request, comparison and candidate
  import controls. See validation/t1535.
## 2026-12-29 - T1538, versioned design brief - ChatGPT

- Recorded D987 before running the brief. Added exact product and feed-grade
  matching, annual amount consistency, and explicit USD/year cost basis
  checks. The brief hands off eligible existing template IDs for specification
  checks and refuses unsupported cases.
- At 25 mol/s and 8000 h/year the HDA request implies 720,000,000 mol/year.
  Only HDA matches the toluene and hydrogen grades across three benzene routes.
  Acetone has one compatible template and incomplete capital costing.
  The contradictory, incomplete and outside-library briefs hand off zero
  routes. See validation/t1538.
- All 29 focused brief and route tests passed with two workers. The template
  replay passed with 126 measurements within tolerance, 24 recorded gaps
  and eight open boundaries.
- Next / blockers - maintainer commit and T1539 template checks. Outlet
  capacity and purity at the requested points and complete capital coverage
  remain open. Results are not validated. The browser has no brief form or
  coverage display.

## 2026-12-29 - T1536, heat recovery for a candidate - ChatGPT

- Recorded D989 before screening. Added the T253-to-OPD conversion, including
  countercurrent exchangers, series and parallel banks, utility trims and a
  bounded search for feasible retained duty. The reference solver checks the
  full flowsheet after integration and the comparison uses a common cost basis.
- The direct HDA trial rejects the 3.677 MW target at a 1.507 K internal
  approach. It retains 3.591 MW, 237.76 m² and a 10.062 K minimum approach.
  Heating and cooling are 280.40 and 475.69 kW. Maximum endpoint component
  change is 5.88e-8 mol/s. The original material recycle takes 13 iterations
  and the warm-started network takes one with the added thermal tear.
- Annual utilities fall from USD 1.427 million to USD 0.280 million. Priced
  capital falls from USD 1.808 million to USD 1.117 million. Partial annual
  totals are USD 1.789 million and USD 0.503 million, with USD 0.186 million
  per year combined uncertainty. All 75 focused tests passed with two
  workers. The saved templates were unchanged.
- Next / blockers - maintainer commit and T1539 handoff through
  `candidate_heat_recovery`. T1536 stays partial pending matched published
  HDA network data. The reactor, phase separator, stabilizer and liquid cuts
  need capital estimates for a plant verdict. The web interface lacks a
  recovery request, network import and comparison. See validation/t1536.

## 2026-12-29 - T1539, benzene design study - ChatGPT

- Recorded D992 before simulation. The study links the D987 brief, D986
  recycle orders, shortcut and rigorous column trials, hydraulic sizing,
  the Study purge optimiser, D989 heat recovery, utilities, and costing.
  Both orders and rejected trials can be opened as OPD projects.
- First version: 22 solves in 35-43 seconds with shortcut columns. Both
  rigorous attempts failed because the shortcut reflux was used as it was.
- Correction: each column is solved alone first, with a fixed ladder of
  reflux and stages (D992). Both orders now have sized and priced columns.
  Direct 7.8516 mol/s at 0.99523 and USD 860,020/year partial cost,
  indirect 7.8517 mol/s at 0.99745 and USD 1,073,796/year. Capital is
  incomplete, so D772 leaves both verdicts undecided.
- The default budget of 100 seconds covers the direct order. The full run
  takes 407 seconds and 19 solves. One solve stops before the capacity
  correction, a stop request after two solves keeps a feasible design.
- Five of seven supplied CHEMCAD flow comparisons passed. Biphenyl outlet,
  liquid recycle and product purity missed. All six Douglas sharp-balance
  rows missed, for the reasons in validation/t1539. Templates unchanged.
- The ChatGPT limit ended the run during the documents. Claude finished
  README, PROGRESS, TASKS and the long run, and added the replay options.
- Next / blockers - purge search on designs with rigorous columns
  (`recycle_not_converged`), column solver at higher reflux, T1540.
  Partial and not validated pending matched published column and heat
  recovery data and full capital coverage. The browser has no form for it.

## 2026-12-29 - T1519, extractive and decanter synthesis - ChatGPT

- Recorded D994 before calculation. Added the separate engine request,
  conservative residue and liquid-phase screens, two ordinary OPD
  recycles and post-solve product and balance checks.
- Ethanol/glycerol produced 0.993410 ethanol and 0.993338 water mole
  fractions. Solvent loss was 0.001000001 mol/s with an illustrative
  0.001 mol/s make-up. Butanol/water produced 0.999974 butanol and
  0.999924 water and reproduced the saved example within 1.7e-8 mol/s.
  The request refused a 380 K decanter before solving against a
  366.873 K heterogeneous azeotrope.
- The saved ethanol/ethylene glycol example gave 0.900941 ethanol
  overhead at its separate conditions. Both isolated Benyahia glycerol
  checks passed conditionally, with -0.001990 purity and -2.099% duty
  deviations. The Patil cases are hydrocarbon scope controls.
- All 59 focused tests and four replay commands passed. This includes
  the decanter at twice the feed rate with reversed component order.
  No saved templates were edited.
- Next / blockers - maintainer commit. T1519 stays partial and not
  validated pending published first-column distillate and solvent inlet
  temperature, and matched recovery, make-up, loss and product data.
  The browser lacks the request, decision display and candidate-opening
  controls. See validation/t1519.

## 2026-12-29 - T1521, distillation sequence screen - ChatGPT

- D995 fixes report order, filters, three selections, phone layout, and
  on-demand details for larger sets. Every listed candidate has open
  and save actions for its supplied document, including rejected rows.
  The validated filter has zero matches because the contract holds no
  per-candidate published validation result.
- The six-alkane engine smoke check returned 42 distinct sequences in
  9.7 s. First split counts were 14, 5, 4, 5 and 14 in light-to-heavy
  cut order. There were 40 undecided and 2 rejected rows, each with a
  document containing five shortcut columns and six components.
- Added a synthetic 42-tree fixture, component tests, and a 390 px
  Playwright case using the six-alkane feed. Checked all 15 new keys
  across all 15 locales for UTF-8, unique JSON keys and placeholders.
  Estimated gzip growth for the English and Turkish chunks was 191 and
  238 bytes, respectively. See docs/SEQUENCE_SCREEN.md.
- Next / blockers - CI must run the type check, Vitest, browser and
  production bundle checks. Node and the web dependencies were absent
  in this worktree. Published validation remains open. The form has no
  bounded trial settings or heat-integration inputs.
## 2026-12-29 - T1540, general design study - ChatGPT

- D993 records the transfer check from HDA to acetone recovery from air using
  the saved water absorber-stripper. The study maps reuse, family-specific
  changes and missing evidence from the brief through candidate export.
- The T1539 long replay took 19 solves and 407 seconds. Coupled rigorous
  columns used 164 seconds and failed purge trials used 202 seconds. Both
  sized HDA routes satisfy the brief and remain partial and not validated.
- Documentation only. Checked the worktree engine import, local references
  and document diff. No simulations or pytest runs.
- Next / blockers - maintainer handoff. Recommend one bounded pilot conditional
  on matched published data, with higher-reflux and purge convergence, full
  relevant cost coverage and browser brief, progress, comparison and project
  controls still open. See docs/GENERAL_DESIGN.md.

## 2026-12-29 - Ribbon specification first pass - ChatGPT

- Mapped the spec at `e0bf854` in docs/RIBBON_MAP.md. Across 25 packages,
  1 exists, 21 are partial and 3 are missing. No package is wholly in
  progress, blocked or out of scope. T1552/T1553 own input work that
  contributes to R06/R08/R14.
- Added 15 follow-up rows, T1560–T1574, behind the input windows. D997
  records scope, ordering, validation rules and maintainer choices.
- Inspected all 13 V cases against the test sources: 9 have partial
  coverage and 4 have no direct test. Verified the Python import points
  to this worktree. No application code, templates or tests changed.
  No simulations, pytest or browser tests ran in this document pass.
- Next / blockers - Land T1552 and T1553, then start T1560. Step/Resume
  needs true solver checkpoints, and V13 needs an independent trial.
  The maintainer handles Git and GitHub operations.
## 2026-12-29 - T1552, feed input window - ChatGPT

- D996 records the stream-state transfer, explicit normalisation, numeric
  limits and local feed flash. The window accepts both mole and mass
  fractions, independent of the total flow unit. Removing a row keeps the
  process component and reports use elsewhere. Instructor assignments keep
  their existing locked editing controls.
- Added component search (including `etanol` and `su`), a reusable input
  table, 18 strings in 15 locales, and instructions in both guides.
- The existing OPD 0.1 schema accepts the detached and connected example.
  The PR engine converged at 298.15 K, 101325 Pa and 277.7778 mol/s with
  ethanol 0.1 and water 0.9. It returned vapour fraction 0 and molar enthalpy
  -45334.6337 J/mol. These are functional results, with no matched published
  reference for the calculated properties.
- TypeScript and 109 focused Vitest tests passed. Playwright discovered the
  new empty-sheet-to-solve test. Saved templates are unchanged.
- Claude ran the browser test with the real engine (passed), looked at the
  window in Turkish, and adjusted its height, the calculated figures, the
  position of the search results and the units of the English set.
- Next / blockers - the windows of the other equipment (T1553).

## 2026-12-29 - Style sheet missing without a network - Claude

- The list of files kept for offline use left out the main style sheet, because
  it names the Noto Sans fonts (since T1444). The site could open without its
  style when the browser had dropped the file. Only sheets that declare such a
  font are left out now.
- The build stops when a file that index.html loads is not in the list.
## 2026-12-29 - T1553, equipment input windows - ChatGPT

- D998 puts solve inputs on the first tab, open connection rows below them,
  and current results last. Entering an alternative replaces the old value in
  one edit. Required blanks show what is missing. Sizing and rating holds the
  optional design editors, available profiles and engine equipment cost.
  Equipment drawing retains the symbol controls.
- Exercised all 64 catalogue types across pressure, mixing, thermal, separation,
  reaction, solids and the remaining models. Conditional model specifications
  stay with their modes. Rated machines and other models whose curves are
  solve inputs retain those data on the first tab. Heat exchanger geometry is
  under Sizing and rating. The operating U and area pair is editable on Inputs.
  Component search is available in the equipment that needs components.
- The local ethanol–water shortcut case converged in under 2 s with a
  111457.5 Pa pump discharge and a 343.15 K heater outlet. Molar flow closed
  to 277.77778 mol/s.
  The engine warned about missing binary parameters, the liquid-water heat
  correction and two liquid phases. The more demanding 12-stage trial ran
  beyond two minutes and was stopped. The workflow result is not validated.
- TypeScript, 156 focused Vitest tests, production build and budget passed.
  Gzipped startup and largest measured locale were 418/420 kB and 177/180 kB.
  Playwright discovered the browser test. Saved templates were not edited.
- Claude ran the browser tests with the real engine (11 passed) and gave the
  condenser temperature of a column its unit. The distillate of the test case
  is purer than the azeotrope, which the shortcut method does not see. With a
  water recovery of 0.98 the method finds no minimum reflux (Peng-Robinson
  without a binary parameter).
- Next / blockers - the second round belongs to Claude Duet (T1454 on).
  T1554 records the missing specification modes from the supplied examples
  and the remaining comparison work.

## 2026-12-29 - T1555, automatic property method - ChatGPT

- D1050 applies the existing T101 rule in the flowsheet edit. Automatic
  selection follows the components and highest entered absolute pressure,
  and shares the package and Henry option update with manual selection.
  The optional `drawing.auto_thermo` marker survives file and draft saves.
  The status bar and explorer link to the reason and existing warnings.
- Ethanol and water select NRTL. Benzene and toluene select Peng–Robinson.
  The functional NRTL feed replay converged at 298.15 K, 101325 Pa and
  277.7778 mol/s with mole fractions 0.1 ethanol and 0.9 water. The existing
  equipment-window case also converged with NRTL, giving 111457.5 Pa at
  the pump outlet and 343.15 K at the heater outlet. These results are
  not validated against published data.
- TypeScript, 192 Vitest tests, eight saved-schema checks, the production
  build and budget passed. The gzip budget was 414/420 kB at startup and
  177/180 kB for the measured locale texts. Saved templates and existing
  PR expectations required no changes.
- Claude ran ten browser tests with the real engine, with save and reopen: passed.

## 2026-12-29 - T1560, shared workspace commands - ChatGPT

- D1051 puts clipboard, deletion, object windows, grouping, context-menu
  insertion and notes, Save, history, Next Input, view controls, result
  dock and quick exports through one command executor. Menu targets are
  checked against the current document. The registry supplies shortcut
  hints, and the live region announces refused actions. Six new messages
  are available in all 15 languages.
- TypeScript and 137 focused Vitest tests passed. Coverage includes one
  Delete execution per surface, removal after menu open, a layer lock,
  a read-only document and native editing keys. Production build and
  gzip budgets passed at 417/420 kB startup and 177/180 kB locale texts.
- Claude ran the browser tests: 45 of 46 passed, the font test in print fails
  on the maintainer's PC without this change as well. Ctrl+K works from an
  input again.
- Next / blockers - T1561 adds ribbon
  routes, T1562 owns Run and T1572 expands file and discovery commands.

## 2026-12-29 - T1561, ribbon tabs and contextual tools - ChatGPT

- D1052 adds 11 normal tabs alongside File, plus the contextual tab
  when an object has supported tools. Run and Next Input stay fixed.
  The phone keeps its own bar and uses the same command bindings in More.
  P&ID selection preserves the active normal tab, and Next Input opens the
  feed editor when the P&ID inspector is showing drawing controls.
- The seven wide shortcuts expose four current routes and three disabled
  entries with reasons. The ribbon map lists the active groups and the
  later tasks that supply the deferred commands.
- Startup gzip moved from 417 to 407 kB against a 420 kB limit, and locale
  texts measure 177 kB against a 180 kB limit. Dialogs, menus, export code
  and the full example list load on demand. Eight new strings are included
  in all 15 languages.
- TypeScript, production build, bundle budget and 144 focused Vitest tests
  passed. Playwright collects three ribbon cases at 1440, 1024 and 390 CSS px.
- Claude ran the browser tests: passed. Two corrections: running a flowsheet
  no longer resets the open analysis tool, and only the groups that do not fit
  fold, the last ones first.
- Next / blockers - T1562 adds run preflight and identity. T1574
  covers the wider browser, zoom, touch and assistive-technology matrix.

## 2026-12-29 - T1562, full run identity and input checks - ChatGPT

- D1053 records the document, physical revision, request ID, full scope,
  time, property method, SI basis and state. Check Inputs shares the
  adapter preflight with Run and links errors to the existing editors.
  Two clicks send one solve. Stale or failed attempts leave the dated
  success available for display and block outputs requiring a current run.
- In the functional feed, pump, heater and product replay, both 100 and
  200 kW converged within 1 W of the entered duty. Pump power stayed at
  695.964 W and outlet pressure at 150,000 Pa. Heater outlet temperature
  went from 307.386 to 314.603 K. These results are not validated against
  a published comparison.
- TypeScript, production build and gzip budget passed at 409/420 kB
  startup and 178/180 kB locale text. The offline build omitted the
  optional engine pack. Playwright collected the five simulation tests.
- The full web run passed 1,151 tests and reported the 14 known Windows
  line-ending failures plus three fixtures that lacked components at
  preflight. After the fixture corrections, all 45 focused tests passed,
  including those three.
- Claude ran all web tests and 17 browser tests with the real engine: passed.
- Next / blockers - T1563 can use the
  run identity and freshness data for a selected unit. T1564 links the
  remaining result surfaces. T1569 owns interruption inside the solver.

## 2026-12-29 - T1563, selected heater - ChatGPT

- D1054 adds a boundary preview in Home and Simulation. Only the heater
  runs against the last full inlet. The scoped trace and outlet are new.
  Stale branches remain marked and full output requires another full run.
- V02/V04 software parity passed for the pump and heater case. No
  published validation. The HDA recycle and stale inlet refused isolation.
  26 engine tests passed. The shortcut column and HDA loop each solved
  ten disturbed cases before and after.
- 83 focused web tests passed across runs (one timeout passed on its
  isolated rerun). TypeScript, production build, gzip budgets (410/420,
  178/180 kB) and the new Chromium test with local Pyodide passed. Checked
  both the English and Turkish preview.
- Next / blockers - T1564 connects eligible results across surfaces.
  Single scope requires a flowing fluid without solids, the flowsheet
  property method and no study. Group execution belongs to T1568.

## 2026-12-29 - T1564, result snapshots and balance basis - ChatGPT

- D1055 supplies dated tables, fresh objects and eligible full output from
  one result source. Table links select the object and its results tab.
  Reports, datasheets and CSV recheck eligibility at use.
- The balance view and report state the boundary, basis and signs.
  The engine reports its warning tolerances outside OPD. A zero scale or
  missing term no longer reads as a closed balance.
- Passed 33 engine and 19 focused web tests including metric parity across
  drawer, inspector, results, report and CSV, mixed response rejection and
  stale export refusal. TypeScript, build and gzip budgets passed (408/420,
  178/180 kB). Checked EN and TR balance screens in Chromium.
- The wider web suite found two fixture responses without the result
  convergence flag. Both now match the reference response. All 72 tests
  in the equipment window and snapshot suites passed on rerun.
- Next / blockers - T1565 adds saved table selection. Historical tables
  remain for inspection only. Other adapters may omit tolerances.

## 2026-12-29 - T1565, selectable result tables - ChatGPT

- Added Results > Custom table with object and property pickers, manual
  order, filter, sort, transpose, phase, flow and composition basis,
  units, precision, canvas links and a locally saved layout.
- Tested restoration and exact headed TSV against a running shortcut
  column in Chromium. Verified EN and TR screens, a disabled copy for
  unavailable phases, and 26 passing focused web tests. TypeScript,
  production build and gzip limits passed (408/420 and 178/180 kB).
- Corrected the T1564 status left open after #495 was merged and published.
- Next / blockers - T1566 can use the unrounded table selection. Saved
  layouts are local to the browser and processes with the same name and
  component IDs share a layout. Two-phase splits need adapter data.

## 2026-12-30 - T1566, Excel and selected CSV - ChatGPT

- D1057 adds browser-written OOXML for current full snapshots on the
  desktop ribbon and phone. The custom table uses the same numeric
  matrix for Excel and CSV. The results CSV retains its layout.
- Openpyxl opened nine workbooks for V07/V08. The reader checked full
  numeric values, headers, units, scope, text and numeric types, blanks,
  zero, negatives, repaired worksheet names, filters and frozen headers
  in English and Turkish with SI and METRIC. The CSV reader matched the
  selected values. A snapshot test covered editing during workbook export.
- TypeScript, build and gzip limits passed at 410/420 kB for startup
  and 178/180 kB for texts. The workbook chunk is 5.6 kB gzip. The
  offline build could not fetch the engine pack. The full web suite
  had 1,163 passes and the 14 known failures in guides and rate units.
- Next / blockers - Playwright coverage for ribbon, phone and table
  downloads is ready for the maintainer run. Phase splits and price
  years require source data. T1570 owns chart sheets.
## 2026-12-30 - T1575, selected execution for standalone units - ChatGPT

- Replaced the heater-only executor with the reference adapter's ordinary
  fluid/slurry and Pitzer unit steps. The selected preview checks every
  boundary with the engine before allowing execution. Direct feeds use
  current inputs. A computed inlet takes its state from the last full run
  only when its upstream inputs still match. Refusals name the inlet and
  source, recycle, controller, design specification, formula, optimisation,
  or inseparable energy link. Feeds and products have no selected solve.
- Kept one overlay, including multiple outlets and local property methods.
  Ignored late replies and kept the full-plant balance/report gate and the
  selected table's single-source rule. Updated the command preview and
  translations in all 15 languages.
- D1060 comparison at identical inputs. Maximum errors were 0 K and zero
  relative in each row. Outlet flows are rounded here for readability.

| Unit | Example | Outlet flows (mol/s) |
| --- | --- | --- |
| Pump P-1 | Benzene-toluene column | 100 |
| Heater H-1 | Benzene-toluene column | 100 |
| Shortcut column T-1 | Benzene-toluene column | 40.400, 59.600 |
| Valve V-1 | DME unit 200 | 93.028 |
| Conversion reactor R-101 | DME unit 200 | 93.028 |
| Flash F-101 | Flash drum | 40.334, 59.666 |
| Two-stream exchanger E-101 | Toluene shell-and-tube cooler | 100, 700 |
| Mixer M-1 | Two-feed butanol-water decanter fixture | 200 |
| Decanter D-1 | Two-feed butanol-water decanter fixture | 165.193, 34.807 |
| Splitter SP-1 | HDA example with the recycle cut | 9.885, 39.541 |
| Pitzer splitter SP-1 | Salt works example with the recycle cut | 26.661, 2.962 |

- V02 executed only the heater after changing its duty. The outlet was
  314.883600 K at 150 kPa and 100 mol/s, with 200 kW duty. The independent
  zero-flow fixture passed through a splitter and mixer. All four full
  example results matched the pre-change captures exactly except for
  timestamps. Equipment validation status is unchanged.
- Passed all 104 affected engine tests, TypeScript and the production build.
  Web tests finished with 1,163 passes and the 14 known guide and rate-unit
  failures. Gzip budgets passed at 408/420 kB startup and 178.4/180 kB texts.
  The offline build used engine sources after the compiled pack fetch failed.
- Next / blockers - The maintainer runs the browser suite, including the new
  shortcut-column preview and report-gate check. Directional and group
  runs remain with T1568.

## 2026-12-30 - T1568, group and directional runs - ChatGPT

- D1059 adds Run group, Run upstream and Run downstream to Simulation on
  desktop and phone. The same reference adapter response provides the
  preview, including direct and computed inlet sources. Directional scopes
  include their selected unit. Execution must match the confirmed plan.
- V03 exercised two feed branches, a mixer and an independent train.
  The stale S5 from P2 caused a refusal before any unit step. The accepted
  larger plan ran P2, HEAT and MIX and outlet S6 carried 200 mol/s.
  A changed Set source on another branch also invalidates a computed inlet.
  Web state tests cover independent values, downstream staleness, mixed
  provenance, wrong trace rejection and dropped late replies.
- V04 checked the cut at HDA T-101 and ran its complete recycle scope.
  The simplified HDA and Pitzer salt works reused their full-run recycle
  iterations. Contained Set, Adjust, formula and optimisation studies
  also matched the full run.
- Against full solves at identical inputs, all listed cases had maximum
  temperature error 0 K and maximum relative error 0. Outlet flows below
  are in mol/s and rounded for display. Limits are in D1059.

| Example | Scope | Boundary outlet flows (mol/s) |
| --- | --- | --- |
| Benzene-toluene | Group and upstream | S3 100 |
| Benzene-toluene | Downstream | S4 40.400, S5 59.600 |
| DME Unit 200 | Group and upstream | S7 93.028 |
| DME Unit 200 | Downstream | S8 93.028 |
| Simplified HDA | Group, upstream and downstream | S8 49.425, S10 35.575 |
| HDA plant T-101 | Downstream | S15 28.716, S16 85.090 |
| Salt works | Upstream | S3 48.802, S6 1.626, S9 5.257 |

- Passed 133 affected engine tests. TypeScript, production build and budget
  passed at 411/420 kB startup and 179/180 kB texts. The offline build
  used engine sources after the compiled pack fetch failed. The full web
  suite had 1,166 passes, 1 skip and the 14 known CRLF failures in guides
  and rate units.
- Next / blockers - The maintainer runs the updated browser workflow.
  There is no T-102 in the supplied HDA examples. Opaque equipment links
  have no reference adapter solver and remain refused. This is software
  equivalence and carries no equipment validation claim.
## 2026-12-30 - ChatGPT - T1567

- D1058 adds one lazy XY editor to the desktop ribbon, phone More sheet,
  custom table, unit profile and context menu, and completed sensitivity
  results. Missing sources link to Results or Sensitivity. The editor uses
  eligible snapshots, keeps numeric order and units, refuses mixed runs or
  incompatible Y quantities, and draws gaps and isolated markers. The
  equivalent table and keyboard point reader use the same numeric values.
- The rigorous benzene-toluene example returned 21 stages for T-1. Stage 1
  was 367.053505 K (93.903505 Celsius), with liquid benzene fraction 0.972339.
  Stage 21 was 397.494642 K (124.344642 Celsius), with fraction 0.018441.
  V06 display coverage includes one stage and a missing temperature between
  populated stages. Equipment validation status is unchanged.
- TypeScript and production build passed. The full web suite had 1,166
  passes, one skip and the 14 known rate-unit and guide CRLF failures.
  Gzip budgets passed at 411/420 kB startup and 178.5/180 kB texts. The
  offline build used local engine sources after the pack fetch failed.
  UTF-8 checks passed for the changes and chart strings in all 15 languages.
- Next / blockers - Maintainer runs the two Playwright cases in
  `web/e2e/custom-table.spec.ts`. Chart storage, formats, galleries and
  output files remain in T1570.

## 2026-12-30 - T1569, active solve control and diagnostics - ChatGPT

- D1062 wires Stop, Restart and Clear results through the desktop and phone
  ribbon. Stop requests interruption through the existing stop signal on
  pages with shared memory. The worker is replaced when shared memory is
  unavailable or after two seconds without acknowledgement. Engine loading
  is visible during replacement. The cancelled run keeps the last good
  snapshot. Scope restart rechecks boundaries and clear preserves inputs.
- The lazy Diagnostics drawer shows actual unit order, wall and solver time,
  recorded recycle passes and residuals, effective method and tolerance.
  Its shared messages open the affected object and focus a named field when
  present. A failed computed recycle opens its tear stream. The equipment
  window currently exposes results for a computed stream. Step and Resume
  require checkpoints. Reset Start Values requires stored solver guesses.
- All four full solves matched the original saved results exactly, excluding
  timestamps. The rigorous benzene-toluene column ran 6 units, DME Unit 200
  ran 11, simplified HDA ran 11 and salt works ran 9. HDA's S11 reached
  5.8202792694e-9 after 10 passes. Salt works' S8 reached 1.6866723417e-16
  after 6 passes. Native rigorous-column cooperative cancellation returned
  8.19 to 26.22 ms after the signal in three trials.
- All 117 affected engine tests passed. The full web run had 1,170 passes,
  one skip, 14 known line-ending failures and one Diagnostics compatibility
  failure. The latter passed in the final 32-test focused replay. TypeScript,
  production build and budget passed at 413/420 kB startup and 179/180 kB
  texts. The offline build used the engine sources.
- V05 passed in the browser on the PC. The site has no shared memory there, so
  the worker is replaced: the run counted as stopped after 42 ms, and a new
  one could start after 5.0 s. Equipment validation status is unchanged.
- Run, the partial runs, Stop and Restart form the first group of the
  Simulation tab, so that they do not fold into a menu at 1440 pixels.
## 2026-12-30 - T1576, load Analysis texts with the route - ChatGPT

- D1061 partitions the existing catalogs for all 15 languages. The build
  retains keys and computed key families referenced outside the gated Analysis
  route, including shared modules, and rejects references with no match.
  Analysis waits for the current language on direct links and language
  changes. The offline list holds English and Turkish; a further language is
  fetched ahead and kept once used. Try again retries a
  failed fetch from the existing crash screen.
- Production text sizes are in kB gzip.

| Language | Startup before | Startup after | Analysis after |
| --- | ---: | ---: | ---: |
| English | 166.1 | 110.9 | 56.7 |
| Turkish | 178.6 | 119.3 | 61.1 |

- TypeScript, production build and all three budgets passed. Startup JS/CSS
  was 411.6/420 kB. The largest startup and Analysis catalogs were both
  Hindi, at 139.7/150 kB and 70.5/80 kB. Checked that the emitted pieces
  reconstruct the original catalogs. The offline build used engine sources after
  the compiled pack fetch failed.
- The full web suite had 1,185 passes, one skip, the 14 known rate-unit and
  guide line-ending failures, and one template-library wait that timed out.
  Both template-library cases passed when rerun on their own.
- The browser tests in `web/e2e/views.spec.ts` and `web/e2e/native.spec.ts`
  passed on the PC, except the Arabic print font, which fails there without
  this change too.

## 2026-12-30 - T1570, keep and export charts - ChatGPT

- D1063 stores chart definitions in the drawing metadata of the document. Old
  files open unchanged, and a saved chart does not make results stale. Live
  charts follow the current eligible run; pinned charts keep their own series
  with the run and its date. A removed source is named and is never replaced.
- The gallery lists the selected table, column and reactor profiles,
  sensitivity, pump curve and phase data, with the reason where one is
  unavailable. Titles, limits, log axes, points, grid, legend and a second Y
  axis can be set.
- Output as SVG, PNG, image on the clipboard, CSV and XLSX with a chart that
  refers to the cells. The full results workbook has a sheet with one column
  per stream.
- The exported workbook was opened in Microsoft Excel without repair: one
  series, one legend entry, cell references intact. The PNG was inspected.
- Web tests, build, budgets and the browser tests of charts, ribbon and
  simulation passed on the PC, except the 14 known line-ending failures. Start
  414.1/420 kB, startup texts 142.6/150 kB, Analysis texts 68.3/80 kB.
- Next / blockers - A chart selected for the report is only registered; T1571
  puts it into the report. The clipboard image was not tested in a browser.
## 2026-12-30 - T1573, browser run history - ChatGPT

- D1064 extends the revision store with browser document IDs, dated input
  versions, run IDs, scope, method, SI basis, engine version, wall duration
  and terminal status. Successful snapshots keep stream and equipment
  values from their own response. Failed and cancelled attempts are listed
  without values. Old input-only revisions are available separately.
- History and Compare runs open from Simulation and Results on desktop and
  phone. The store keeps up to 20 entries per document and 60 overall within
  1 MiB of UTF-16 JSON. Oldest eligible unpinned entries are removed first.
  Failed writes preserve saved entries and leave solving and file saving
  available. Single-entry payloads from the reference engine measured 8,870
  bytes for the flash drum (1 equipment and 3 stream results) and 14,770
  bytes for the rigorous column (3 equipment and 5 stream results).
- The comparison matches stable IDs on compatible quantity, phase, component,
  basis and units, and uses only the shared calculated scope. Temperature
  differences are in K. Zero references and temperatures in degrees carry
  an explanation in the percent cell. Changed only uses a 1e-6 relative
  threshold. CSV uses the selection encoder. No equipment validation claim.
- TypeScript, the production build and the size budgets passed. Gzip sizes
  were 413.5/420 kB for startup JS/CSS, 141.5/150 kB for the largest startup
  catalog and 69.3/80 kB for the largest Analysis catalog. All 15 languages
  passed the UTF-8 and translation coverage check.
- The full web suite had 1,197 passes, one skip and only the 14 known
  line-ending failures in `rateUnit.test.ts` and `guides.test.ts`.
- The browser tests of the simulation and the ribbon passed on the PC. Runs with
  different property methods are compared as well, except enthalpy and entropy.
- Next / blockers - Historical XLSX needs a selection exporter that accepts a
  historical source. Opening an OPD file separately creates a new browser
  document ID, while reloading a saved browser tab retains its ID.

## 2026-12-30 - T1572, workspace commands made findable - ChatGPT

- D1066: Ctrl+K searches all commands, equipment, streams and pages from every
  page, by English and Turkish names and synonyms at the same time. A hit shows
  its place, shortcut and the reason when it cannot run.
- File menu: recent documents, save as, make a copy, import, print, document
  information and close. Closing with changes asks save, discard or cancel.
- Drawing: cut, align, distribute and reconnect a stream to a free, valid
  port. Connections and identities stay, and each edit is one undo step.
- Quick access pins and own shortcuts are kept per browser. Reserved and
  conflicting combinations are refused with the reason.
- The search, preference and alignment modules were written by Gemini, the
  rest by ChatGPT. Claude corrected two accessibility faults of the File menu.
- Web tests, build, budgets (414.7/420, 143.4/150, 68.3/80 kB) and browser
  tests of ribbon, simulation, charts and accessibility passed on the PC,
  except the 14 known line-ending failures.
- Next / blockers - Rotate and flip need a field in the file format, port
  positions and routing. Resetting solver guesses, step and resume need engine
  support. Screen reader and touch use are left for T1574.
## 2026-12-30 - T1554, equipment specifications - ChatGPT

- G1 is open. Engine comparisons and source checks use the limits in D1067.
- Heater/cooler accepts subcooling, superheat or signed temperature change.
  Splitter accepts outlet molar or mass flow with one outlet taking the rest.
  Pump accepts pressure ratio or shaft power. Results and traces identify the mode.
- The final specification suite passed all 26 tests. The affected engine
  regression runs had 125 and 59 passes. Coverage includes
  temperature and duty equivalence, pure and mixed fluids, refusals, two
  recycle starting conditions, selected execution and the legacy DWSIM file.
  The recycle with a 20 mol/s fixed branch closed at 120 mol/s splitter
  inlet and 100 mol/s product. A pump ratio of 4 gave 405.3 kPa and
  4.270 kW on the benzene/toluene fixture with 70% efficiency.
- Purdue R-134a at 700 kPa gave 299.661 K with PRSV versus 299.860 K in the
  source, within the 1.005 K limit. The scope and remaining evidence gaps
  are in VALIDATION.md. The new modes stay not validated.
- TypeScript, the web build and size budgets passed. Gzip sizes were
  414.3/420 kB startup JS/CSS, 143.0/150 kB startup texts and 68.3/80 kB
  Analysis texts. The offline build packaged engine sources.
- Full Vitest run with two workers and a worktree temp directory had
  1,199 passes, one skip and only the 14 known failures in rateUnit.test.ts
  and guides.test.ts.
- Next / blockers - Duet-owned equipment windows need choice bindings,
  localized labels, unit kinds and browser coverage. Published comparisons
  for the remaining modes, carried-solids rate splitting, pump on/off and
  NPSH, SCDS items and the remaining equipment audit are open.
## 2026-12-30 - T1571, preview and publish a scoped report - ChatGPT

- D1065 freezes the selected run, scope, date, method and display units with
  one ordered set of localized blocks. Preview and print share the HTML, and
  Word and the equipment sheet section use those same blocks. Publication
  requires a current preview. Scoped reports include only the current
  response's calculated objects and suppress plant-level sections.
- Short summary, full technical report, selected equipment sheets and
  custom start sets share the section list. Twelve named templates per browser
  store ordering, section settings, page format and scope rules only. Missing
  sections and chart sources explain why. Pinned charts show their own runs and
  dates. Live charts follow their existing eligibility rules.
- The 25-stream fixture yielded seven portrait and four landscape slices
  with the two identifying columns repeated. HTML and Word XML matched in
  English and Turkish, including section order, converted numbers, a long
  label, chemical subscripts, repeated heads and A4 geometry. Tests also
  cover stale publication, scoped sheets, pinned and live charts, and a
  template's unavailable section. All 27 new report texts are covered in
  all 15 languages. The UTF-8 and character checks passed.
- TypeScript, production build and size budgets passed. Gzip sizes were
  415.3/420 kB startup, 143.3/150 kB maximum startup texts and
  68.3/80 kB maximum Analysis texts. The offline build used engine sources
  after the compiled pack fetch failed.
- Full web suite: 1,213 passed, one skipped and the 14 known Windows
  line-ending failures in rateUnit.test.ts and guides.test.ts.
- Claude ran the browser tests: chart to preview, Word, a PDF of 15 pages,
  phone and scoped run passed, and the PDF pages were looked at.
- The PDF command opens the design; the PDF comes from its preview. The font
  test of `e2e/views.spec.ts` follows that path.
- Correction by Claude: since T1568 the translations into 13 languages had been
  written outside `texts`, where the app does not read them, so new texts were
  shown in English. They were moved, and a test refuses such entries. 233 older
  texts (equipment windows, 3D plant, templates, custom table) have no
  translation yet and stay English.
- Next / blockers - Printing from Safari and Firefox was not tried. The
  end-to-end dense workflow timing and memory comparison remains T1574.

## 2026-12-31 - T1525-T1528 published template follow-up - ChatGPT

- D1070 froze source scope and limits before replay. Fogler's fixed-geometry
  point gives 362.753 versus 361.641 lbmol/h outlet ethane. The CMU
  Rankine cycle gives 1,323.58 versus 1,321.4 kJ/kg net work and 44.075%
  versus 44.0% efficiency. Gil's corrected ethanol-basis duty is 1,814.79
  versus 1,797 kJ/kg. All are within their limits.
- Brayton gives 29.570% efficiency versus 30.5% with six comparison gaps,
  including four equipment gaps in the replay. Deka's CO equilibrium
  fraction is 0.031283 versus 0.022. D969 moisture and D972 reactor gaps
  remain. Validation files record the source and model differences.
- On Windows with UTF-8 mode, all 58 targeted tests passed. All 40 saved
  points solved in the 23.58 s template replay. It found 126 passes, 29
  recorded gaps and zero failed reference measurements. Eight open
  boundaries refused their documented inputs.
- Next / blockers - Matched HDA and cumene settings, the original teaching
  column references, a matched gas turbine comparison, and NETL stage,
  VLE and PSA inputs remain open. The Validation Center case format lacks
  cross-equipment arithmetic and a compound mass-rate denominator.
## 2026-12-31 - T1529-T1532 partial template follow-up - ChatGPT

- D1071 fixed comparison scope and limits before the new solve. Rechecked
  phase-fraction and pressure bases, heat and work boundaries, and the
  provenance of mass rates and membrane coefficients. No confirmed engine
  defect warranted a calculation change.
- The standalone R-134a cold-room benchmark passes 11/11 against CoolProp.
  PRSV gives 67.879 degrees C compressor discharge, valve quality 0.30879
  and refrigeration COP 3.05005. Loop and valve closure pass. Purdue still
  passes 13/13 and the biomass study retains seven gaps.
- Added the CEMCAP and Rectisol source screens, the Manchester MTBE column
  outlet, alternative methanol and ammonia stream tables, and the
  Al-Obaidi seawater RO case with NaCl transport data. The source audits
  distinguish missing inputs, different model boundaries and published
  discrepancies. The single-effect evaporation check remains 4/4.
- The focused benchmark selection passed 16 tests. The affected suites
  passed 93 tests with PYTHONUTF8=1 for the Windows xdist workers. The
  template replay gate passed. Updated the validation coverage and four
  template sidecars.
- Next / blockers - Obtain the mixed membrane stream set and solvent
  model inputs, the matched kinetic and column/loop settings, the biomass
  REFPROP state calculation, and RO coefficients on the OPD model basis.
  Species-resolved evaporation needs feed speciation and absolute pressure.
## 2026-12-31 · T1539 · Claude (Duet)
- Took over ChatGPT's open rows and files (D1006). The purge search now works on designs with rigorous columns: both orders were tried at 0.15, 0.16 and 0.17, all trials met the limits of D992, and the partial annual cost fell from 860,020 to 845,808 USD (direct) and from 1,073,796 to 1,058,463 USD (indirect). The long replay finished in 424 s with 49 solves. Tests cover the start values and the steps of the search.
- The best point lies on the upper limit, no feed price is in the objective, and the results stay not validated.
- Next / blockers: capital of reactor, separator and stabilizer, and a form in the app, are still open in T1539. Next in line is the rest of T1554.

## 2026-12-31 · T1554 · Claude (Duet)
- The windows of heater, splitter, pump and rigorous column offer the inputs of D1067 and D1007, in 15 languages (13 of them machine translation). New in the engine: a pump that is switched off, NPSH available, and for the column condenser subcooling, its own pressure drop, both pump pressures and heat loss.
- Tested: energy and mass balances of the column with each input, equality for zero inputs, refusals, the windows, required inputs. Not tried: a published example for any of these inputs, and the look of the windows in a real browser.
- Next / blockers: published comparisons per input; splitter flows with solids are still refused; the other equipment types were not compared with the maintainer's windows. Next task: T1574.

## 2026-12-31 · T1574 · Claude (Duet)
- Checked V01–V13 against the tests. V03 was already covered in the engine, with two branches and a stale side feed. New browser tests measure V09 (five widths, phone in landscape, 125 % and 200 % zoom as sizes) and cover V11 (old file, two documents) and a first combined measurement for V12. The table in `docs/RIBBON_MAP.md` says what each row rests on.
- Fault found and left open: the flowsheet page scrolls 26 px sideways at 1080 px. The numbers of all sizes are in the log of the browser check (line `V09`); only 1920 and 1366 px are judged.
- Not done: V13 needs an independent user and is pending. V10 still lacks touch and a real screen reader. V12 leaves out workbook, charts and report. Safari and Firefox were not tried here.
- Next / blockers: V13 by the maintainer. The maintainer ended this round after T1574. T1514 and T1515 are written and tested locally on the branch `duet/T1515-sequence-options` (D1008, no pull request yet): rebase it on `main`, open the pull request, wait for the checks. T1519 needs its own request form and is not started; T1510–T1512 (speed of four and five components) are not started.

## 2026-12-31 - T1510, T1511, T1512 - ChatGPT

- D1074 froze the exact identity and timing procedure. Sampling attributed
  66% of the first ranking and 89% of each isolated alcohol tree to
  flashes. The existing exact target store now also scopes the first
  ternary ranking and the four-component comparison.
- The ranking used 81 instead of 93 solves (15.71 instead of 16.55 s).
  Isolated four-alcohol SEQ-1 used 47 instead of 90 solves (27.12 instead
  of 50.06 s). Both matched the complete saved results. Five-alcohol
  SEQ-6 still used 55 solves and also matched exactly. An activity
  shortcut showed no measured gain and was reverted.
- The bounded four-alcohol comparison returned three first attempts
  within 55 s with reuse and one before. Neither qualified a tree.
  The four-hydrocarbon bounded result matched exactly at 37 instead of
  46 solves and 68.88 instead of 103.90 s. Neither qualified a tree.
  The five-component bounded statuses, reasons and duties matched both
  saved feeds, with 0 of 14 qualified on each.
- Tests passed locally with two workers: 72 column and thermo plus 72
  focused sequence tests. Exact CSV comparison accepted the saved replay
  and rejected a modified duty. The wider sequence run was interrupted
  before its summary.
- Next / blockers - T1510 still misses 5 s and the bounded fixtures
  still give no rigorous comparison. Exact full-feed replay commands are
  in validation/t1511 and validation/t1512 for the maintainer to run.
  Published validation, phone timing and peak memory remain open.

## 2026-12-31 - T1581 - ChatGPT, checked by Claude

- D1077: the inner iteration of the rigorous column finds the bubble points
  without a stability test; every final stage then gets the full flash and a
  liquid stability test, and any disagreement repeats the solve in the old way.
  Mixtures that can form two liquids keep the full test throughout.
- All seven compared results are identical. Four alcohols, one tree: 31.5 to
  13.7 s; five alcohols: 46.1 to 16.3 s; first ranking: 14.7 to 13.6 s.
- Tested: whole engine suite on Windows, 8446 passed. One failure, the known
  local one in test_advice_heat.py.
- Full replay by Claude: all 28 five-component trees match the saved results.
  Within the 55 s of the app 5 of 5 four-alcohol trees and 2 of 14 five-alcohol
  trees now qualify (none before); no hydrocarbon tree does.
- Next / blockers: the first ranking still misses 5 s (T1510). Phone and
  memory are not measured.
- Next / blockers: V13 by the maintainer. Then the rows of section 2: T1514, T1515, T1519 (screens), T1510–T1512 (speed).

## 2026-12-31 · T1574 · Claude
- Corrected: the flowsheet page scrolled sideways at 1080 px. After a change of page the ribbon went on measuring the groups of the page before, because both pages had the same tab and the same number of groups, so it folded too few of them.
- Tested: the browser check of T1574 now judges all eight sizes instead of two; none scrolls sideways. It failed before the correction (20 px here, 26 px on GitHub).
- Next / blockers: V10 touch and V12 with workbook, charts and report; V13 and a real screen reader need a person.

## 2026-12-31 · T1514, T1515 · Claude (Duet)
- The page of the distillation sequences offers a second feed, mixed products and heat from column to column, with a note that they are not validated, in 15 languages. A coupling shows who heats whom, the heat passed on, the temperature difference and what cooling and heating is left (D1008).
- Tested: the requests that the form sends, the display, and each of the three requests once through all engine steps outside the browser (28, 5 and 72 s for the rigorous step). Not tried: the rigorous step of these options in a browser, where it takes longer, and where Stop acts only after it.
- Next / blockers: T1519 needs its own request form. T1510–T1512 (speed of four and five components) are not started.

## 2026-12-31 - ChatGPT - T1519
- Done: D1073 adds solvent and decanter requests to Distillation sequences. The form checks D994 inputs with no design defaults. It presents the equilibrium verdict before enabling Solve, shows the products against their limits, recycle and duties, and opens the result in a new document. Added 69 texts in all 15 languages.
- Tests: 11 engine tests passed in 18.88 s, including both form requests through the JSON runtime. The solvent replay reached minimum product purity 0.993338 and recovery 0.993410, with recycle 12.222222 mol/s. The decanter reached 0.999924 and 0.999887, with recycle 139.765899 mol/s. Both passed their D994 checks. The bundled native TypeScript compiler passed and the emitted request builder matched both JSON fixtures. Checked the locale keys, placeholders, numbers and symbols.
- PR: worktree changes for maintainer integration.
- Next / blockers: the shell lacks Node, npm and npx at the supplied path. Run Vitest, build and budget with Node, and run the new Playwright scenario at 375, 768 and 1366 px. The workflow stays partial and displays Not validated pending a published full-loop design with matched inputs.
## 2026-12-31 · T1579 · Claude, translations by Gemini
- 232 texts added in each of 13 languages; none is missing now. Corrected by hand: numbers and glossary terms in Arabic, a number in Japanese, texts shortened by the translation, two texts that had been left out (German, Italian).
- Tested: `npm run languages` reports no missing text and no mistake in any language; web tests of the texts, build and size budgets.
- Next / blockers: no speaker has read them. Texts added later need a translation again.
## 2026-12-31 - T1580 - ChatGPT

- Updated the README, contributor guide and pull request template under D1076. The app catalogs have 21 examples, 1,394 component entries, 30 unit types, 24 property methods, 125 Analysis tools, 15 languages and 37 process templates. There are 15 user guides and four report starting layouts. The documented transfer to engine readiness is 42.7 MB.
- The README count check passed both cases with two pytest workers. Package and citation versions agree at 0.1.3. The live deployment could not be inspected, and .zenodo.json has no version field.
- Claude took the three pictures with the script and added the section on how the app is built and the data licence line.
- Next / blockers - The new wording of the newcomer issues 45 to 49 is a proposal and is not published.

## 2026-12-31 - T1574, T1582 - ChatGPT

- D1079 measured 423 overlapping pairs before and zero after across 21 shipped
  drawings and a solved HDA loop at five zooms. At 69%, solved HDA went from
  14 pairs to zero. The canvas gives symbols and ports priority and suppresses
  labels that collide. Per-example counts are in docs/DRAWING_OVERLAPS.md.
- D1078 replayed V09 with zero horizontal overflow in 24 view and size
  combinations, including the 1080 px fix in #512. V11 passed. V10 passed the
  touch path at 375 × 812 and 768 × 1024. Both read 298.15 K.
- V12 generated XLSX, SVG and DOCX from one run. openpyxl matched 565 displayed
  numeric cells. Local export stages took 151, 974 and 3,367 ms respectively.
  Page heap samples and the validation method are in docs/RIBBON_MAP.md.
- Build passed. Startup and text budgets were 417.6/420 and 146.5/150 kB.
  The focused Vitest run had 45 passes and one phone Analysis failure. All
  four phone tests passed on a focused rerun.
- Next / blockers - The sandbox blocked browser network access. Edge replays
  used intercepted assets and native Python results. Run the checked-in
  Playwright specs with the browser engine for release timing and heap.
  V13 and a real screen reader still need a person.
- Claude ran the checked-in browser tests with the browser engine: 31 passed
  (drawing, touch, release, ribbon). On review the rule was tightened: unit
  tags are never hidden in a shipped example, side labels start outside the
  symbol box, and the decanter example's butanol product moved up.
## 2026-12-31 - T1554 - ChatGPT

- D1080 fixed source points and limits before solving. All 11 comparison rows
  passed in five cases. R-134a outlets were 34.7172 and -4.9505 °C. Water
  heater duty was 460.041 kW and both splitter modes left 4.0000 kg/s.
  Pump results were 12.03554 kW, 10.00334 bar and 9.90318 m. The Lehigh
  top-tray analytical comparison gave 0.485533 versus 0.484 kmol/h.
- Added the metre unit to the Validation Center and a public-path replay test.
  52 targeted tests passed with two workers. Regenerating the evidence gap
  list produced no change.
- Next / blockers - Find comparable published cases for separate condenser
  drop, both column pump pressures, column-only surroundings heat loss
  and pump off. Splitter flows with solids and the remaining equipment-window
  audit stay open. See validation/T1554.md.

## 2026-12-31 - T1577 part A, coursework problems (ChatGPT, D1068)

- Recorded D1068 comparison limits before replaying 19 OPD documents through
  the site's validate and simulate calls. Seventeen passed their listed
  checks. The benzene/toluene bubble temperature is 365.2245 K versus
  363.04 K with a 1 K limit. The textbook extrapolates its benzene Antoine
  fit. The polytropic air example needs efficiency above 1 to express its
  specified exponent in the existing adiabatic model. Both misses are
  retained in validation/T1577-a.md.
- Repaired the exchanger zero-duty divide-by-zero in the reference adapter.
  Four regression variants failed before the repair. Afterwards duty and UA
  were zero and the limiting temperature difference was 94 K. The published
  exchanger comparison still gives 162.2275 kW and 79.0665 K LMTD.
- Ran the coursework, exchanger zones, cocurrent exchanger and T09 unit
  tests with two workers. 49 passed and one expected source gap remained.
  All five disturbed water-exchanger stress runs solved.
- Next / blockers - Part A remains partial. Exact saturation flashes do not
  expose the incipient composition in the flowsheet results. Fixed-temperature
  bubble pressure uses Analysis, and the air compressor input accepts neither
  outlet temperature for the inverse quiz nor a process exponent. No site or
  template files were edited.
## 2026-12-31 - T1578 part B - ChatGPT

- D1069 fixed limits before solving 15 ordinary OPD documents through the
  browser's reference adapter entry points. Eight of 14 comparisons passed
  and six missed, covering 13 published problems. The recycle and purge
  case gave 95.0031% overall conversion, with 11.99252 mol/min propane
  recycled. All documents converged after the fixes.
- Fixed two engine faults with failing-before replay checks. The PFR
  inversion now returns 403.32164 L against 403.3 L. At 600 K, correcting
  1-butene's upper vapour-pressure extrapolation changed alkylation outlet
  vapour fraction from 0.535925 to 1.000000.
- 350 affected pytest cases passed with two workers. Stress checks for the
  PFR, recycle and hot equilibrium flowsheets passed all three perturbations
  each, plus their nominal checks.
- Next / blockers - Seek more published problems to reach the requested
  batch size, including fixed conversion, psychrometry and evaporation.
  The absorption, extraction, ammonia and adiabatic CSTR misses retain
  their original limits and causes in validation/T1578.md. The McCabe–Thiele
  page needs a solved column and the equipment inputs lack the source's
  stage-by-component efficiency matrix and empirical separation data.

## 2026-12-31 - T1583 - ChatGPT

- Fixed the dilute-aqueous results warning under D1081, with English and
  Turkish text. At 25 °C, 117 of 164 evaluable activity method–pair
  combinations differed from measured Henry volatility by more than 1.5×.
- All three acetone–water models met the atmospheric VLE limits at five
  points. All three triethylamine–water models missed three of four
  points. The coefficients and saved calculations were retained.
- B04 still gives 52.3148% and 52.4699% at seven and eight stages. Both
  ratings now report the 2.57× discrepancy. Explicit Henry selection
  gives 96.0000% and 97.0514%, leaving the original stage criterion a
  miss. The recycle teaching example and its template basis replayed.
- The two B04 warning regressions failed before the fix. All 175 affected
  tests passed with two workers, including the T1578 replay and scoped runs.
- Next / blockers - T1583 remains partial. Extending the hot comparison
  needs independently readable atmospheric T-x-y data for the other
  outliers, including cyclohexanol–water. The B04 comparison keeps its
  published limits and saved inputs.
