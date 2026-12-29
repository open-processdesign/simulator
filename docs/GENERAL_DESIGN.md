# What general process design would need

T1540 / D993. This study uses the recorded T1539 replay and checks transfer
against one existing library route. G1 is open under D976. Each physical design
stays **not validated** until its own matched published comparison passes.
The limits below are from D987, D989 and D992. Proposed gates for further work
are identified separately. [T1539 results](../validation/t1539/README.md)

## From brief to result

The reusable workflow is to check library coverage, build candidates within it,
solve and verify them, size and price on a common basis, then return projects
with the evidence and the reasons for rejection. In the table, `study.py`
refers to the [HDA study implementation](../engine/opd_engine/design/study.py).

| Step | Reusable behavior | HDA inputs and choices | Implementation |
| --- | --- | --- | --- |
| 1. Check the brief | Require a product, component rate, whole-outlet purity, compatible feed grades, hours, objective and explicit investment limit or uncapped choice. Report coverage and defer outlet feasibility to a solve. | The study accepts the HDA route and the uncapped meet-specifications objective on its screening basis. The replay asks for 7.85 mol/s, 0.994 purity and 8,000 h/year. | `design_brief` in [design/brief.py](../engine/opd_engine/design/brief.py), `design_study` in study.py. |
| 2. Generate and solve the material structure | Write each permitted structure as OPD, use solved outlet rates to check capacity and purity, and keep a reason and project for each order. | Saved CHEMCAD grades and SRK states, fixed conversions, a high-pressure phase split, gas recycle with purge, liquid toluene recycle, ideal stabilizer, and benzene-first or biphenyl-first cuts. Scale both fresh feeds at a fixed ratio within their limits. Correct capacity once if needed, with a 0.5% rate tolerance and 1e-5 relative mass and energy closure limits. | `_hda_inputs`, `_scaled` and `_solve` in study.py, `generate_recycle_candidates` in [design/recycle.py](../engine/opd_engine/design/recycle.py). |
| 3. Improve the separation models | Use a suitable screening model where available. Test rigorous units on the screened inlet, use accepted outlets to initialize the coupled solve, and retain the last feasible project if replacement fails. | FUG aromatic cuts at 2 bar and 99.5% assumed key recoveries seed constant-pressure MESH. The reflux and stage ladder, cut purity targets and 12-pass recycle cap belong to this study. | `_columns`, `_seed_columns`, `_Budget.solve` and `_solve` in study.py. |
| 4. Size and price | Size from solved loads, assign utilities on a common basis, annualize priced capital, and expose missing equipment and utilities. | Tray hydraulics supply shell and tray dimensions for the two rigorous aromatic cuts per order. The screen uses the WVU utility catalogue, CEPCI 397 and a 0.20/year capital charge. Reactor, phase separator and stabilizer capital are missing. The ideal stabilizer also lacks duty. | `_price` in study.py, `hydraulics` in [hydraulics.py](../engine/opd_engine/hydraulics.py), `_economics` in [design/heat_recovery.py](../engine/opd_engine/design/heat_recovery.py). |
| 5. Recover heat | Screen eligible fixed-temperature conditioning duties, build the exchanger network, and re-solve with endpoint, approach and utility-trim checks. | The match uses the HDA preheater and cooler with a 10 K requested approach and assumed U of 500 W/(m² K). Column and reactor duties remain external to this screen. | `_recover` in study.py, `_legs`, `_build` and `_compare_states` in design/heat_recovery.py. |
| 6. Search operating settings | Use bounded trials, warm starts and a shared solve/time budget. Check constraints on every trial and keep the feasible incumbent on stop. | `StudyRunner` varies gas purge over 0.13–0.17 on shortcut projects. With rigorous columns, heat recovery runs first and the search gets one local trial per order. Both trials failed, leaving purge at 0.15. | `_optimise`, `_warm`, `_solve` and `_Budget.checkpoint` in study.py. |
| 7. Compare and explain | Compare against independent evidence on a matched basis with preset limits. Report feasibility, cost coverage and uncertainty separately. Export ordinary OPD projects with trial reasons. | Douglas uses a sharp-split balance on a fresh-toluene basis. CHEMCAD supplies a same-grade SRK stream table. Turton supplies topology context. D772 leaves the partial-cost verdicts undecided. | `_douglas` and `_finish` in study.py, `chemcad_comparison` and `main` in [validation/t1539/replay.py](../validation/t1539/replay.py). |

## What the solves cost

A solve is one reference adapter call, including failed calls. Each coupled
call can run several recycle passes, each re-solving the columns. The long
replay had a 590 s and 60-solve allowance. These are its recorded results.

| Step | Solves | Wall time, s | What drives the work |
| --- | ---: | ---: | --- |
| Brief and generation | 0 | 0.1 | Grade and coverage checks and OPD construction. |
| Material solve | 4 | 1.5 | Two sharp-cut orders, each with a capacity correction. |
| FUG shortcut | 2 | 1.5 | One flowsheet per order provides seed inlet states and cut settings. |
| Standalone columns | 7 | 21 | Two attempts for direct and five for indirect. The indirect benzene cut missed the purity target at three reflux settings. |
| Rigorous columns in the loop | 2 | 164 | Repeated column evaluations as the material recycles converge. |
| Sizing and pricing | 0 | 0.4 | Hydraulic and cost calculations on solved results. |
| Heat recovery | 2 | 17 | One exchanger-network verification solve per order. |
| Purge trials | 2 | 202 | Both integrated rigorous loops failed with `recycle_not_converged` at `Reactor-out`. |
| Comparison and reporting | 0 | below 0.1 | Normalize outputs and attach evidence and cost verdicts. |
| **Total** | **19** | **407** | **366 s in the two expensive steps, about 90% of elapsed time.** |

The other steps account for about 41 s combined. The seconds per step come
from the step counters of that run, which the replay prints and `--output` saves.
The default 100 s request took 106 s and 11 solves,
leaving the indirect order at shortcut fidelity. The time check can overrun
by an active pass. A one-solve cap stopped before capacity correction and a
stop callback after two solves preserved the feasible sharp-cut project.
[Recorded budgets and replay instructions](../validation/t1539/README.md#budget-and-replay)

Both sized designs meet the brief. The direct route delivered 7.851595 mol/s
at 0.995229 and the indirect 7.851709 mol/s at 0.997453. Their partial annual
estimates were USD 860,020 and USD 1,073,796. The USD 213,776/year difference
exceeds the USD 137,574/year combined screening uncertainty, but the missing
capital and stabilizer duty leave the plant verdict undecided. In the
standalone direct first cut at 29 stages, reflux 1.385, 1.5, 2.0 and 2.5 hit
the 300-iteration limit, while 1.25 converged. This leaves higher reflux
unresolved on that feed. All six Douglas comparisons exceeded 0.15 printed
flow units on the sharp-split basis. CHEMCAD matched five of seven flows within
0.5%, with misses on the biphenyl outlet and liquid return. Its product purity
difference of 0.00103 exceeded the 0.0005 absolute limit. Matched column
specifications, dimensions and duties, heat recovery data and a common
capital basis remain open. [T1539 comparison](../validation/t1539/README.md)

## Transfer check: acetone recovery from acetone-laden air

The library has a fixed-point NRTL water absorber and refluxed stripper, with
a lean-water recycle. This family tests whether the workflow transfers to
nonreactive separation with a recycled solvent.
The T1538 brief for 1 mol/s and 0.95 purity finds one route matching
acetone-laden air and make-up water, with `template_without_cost` coverage.
Those targets still need an outlet check at the saved point.
[Template and streams](../examples/acetone-absorber-stripper.opd.json) ·
[Allowed template edits](../examples/acetone-absorber-stripper.template.json) ·
[T1538 replay](../validation/t1538/README.md)

| Step | Reuse, changes and new work for acetone |
| --- | --- |
| 1. Brief | Reuse `design_brief` and the [route mapping](../engine/opd_engine/templates/routes.py) to acetone at S8. Check the saved point first. Adjustable feed or unit settings need sourced bounds. The sidecar currently gives no finite edit envelopes. |
| 2. Material structure | Load the existing OPD and use the common feasibility and balance checks. Measure S8 acetone rate and whole-stream purity, S4 acetone slip and the water balance. Replace the two-feed proportional correction with family-specific gas load and water make-up constraints. Generating a second supported topology would require its own rules and data. |
| 3. Separation | Solve the existing NRTL adiabatic absorber C-1 and partial-condensing, reboiled stripper C-2. Reuse isolated-unit checks and warm starts if the loop struggles. The HDA sharp cuts and FUG ladder have no role in the saved route. Set constraints for solvent circulation and regeneration and check applicable equilibrium data. [Existing stage solver checks](../engine/tests/test_solver_traces.py) |
| 4. Sizing and pricing | Reuse common utility and annual cost accounting. Establish absorber and stripper hydraulic sizing and corresponding module costs, then audit coverage for the whole route, including make-up water. |
| 5. Heat recovery | Screen E-1 rich-water heating against E-2 lean-water cooling. Re-solve a proposed match and recheck solvent-loop and product endpoints. The reboiler and condenser remain external to the current heat screen. Feasible duty and area need a solve. |
| 6. Search | Reuse bounded evaluations and incumbent retention. Candidate controls include solvent circulation and stripper reflux. Require documented bounds, outlet and loss limits and a converged loop at each point. No HDA purge variable is needed. |
| 7. Evidence | Reuse OPD export, solve and rejection reports and common-basis comparison. Obtain a matched published case with feed states, stage and solvent settings, outlet rates and compositions, duties and sizing/cost basis. The sidecar is unverified and offers no second route to rank. [Evidence gaps](EVIDENCE_GAPS.md) |

A saved-point screen needs one baseline solve before any heat or operating
trial. A single trial that converges without retries would add one solve
(estimate). The separate T1313–T1314 timing record gives 0.84 s in native Python
and 1.50 s in Pyodide for the saved acetone example on its benchmark setup.
Those are single-example measurements. Search, difficult recycle points and
heat-network runtime remain unmeasured for this family. [Timing record](SOLVE_TIMES.md)

## Recommendation to the maintainer

**Go on with one bounded template-based pilot, conditional on obtaining the
reference data.** The brief, solve accounting, feasibility checks, cost
coverage and OPD output already have a reusable path. Candidate generation,
physical specifications and cost models still need family-specific evidence.
The HDA timings and incomplete cost basis make broader autonomous generation
and optimisation premature. Proposed order of work:

1. Secure matched HDA and acetone references and freeze the acceptance limits
   and runtime budget before running either case. Keep unavailable source
   values open.
2. Reproduce the higher-reflux HDA failures in isolation, then check warm-start
   convergence on a bounded rigorous purge search. Replay both orders and
   record column attempts and recycle passes as well as adapter calls.
3. Resolve the stabilizer duty and HDA capital gaps on one cost basis. Replay
   acetone at the saved point before adding any bounded solvent or reflux
   search. Require each reference comparison to pass before marking results
   validated and complete the stage-column costing before claiming a cost
   verdict.
4. Use the verified pilot to specify the browser brief form and coverage
   display, progress and stop controls, side-by-side results and evidence,
   and an action to open a returned OPD candidate. These controls are
   currently missing. [Current interface gaps](DESIGN_STUDY.md)

**Stop at template screening** if matched references or the required cost
basis cannot be obtained for the pilot, or if the rigorous trials still
cannot reliably finish within the agreed interactive budget after the focused
solver work. Use the current 100 s request as a proposed starting point for
that budget, with a measured stop delay and a feasible project retained.
Keep unsupported requests at coverage reporting and preserve the partial,
not-validated results for inspection.
