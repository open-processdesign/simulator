# Calculation-by-calculation validation campaign (T538)

Maintainer request, 2026-12-24. This plan extends T315 and the open CHEMCAD parity backlog (#284, T325–T537). It does not run any simulation or assert that any planned case currently passes.

## Trackable tasks and target

- T538 documents the plan. T539–T546 are eight infrastructure and release-audit tasks.
- T547–T1015 are 469 suites, one per identified calculation/validation scope: 257 current/in-flight model or mode inventory entries and 212 one-to-one cross-references to every parity item. The current inventory is based on the task list and user guide, not an exhaustive source-code enumeration; T539 must reconcile it to every public engine/runtime function and spec mode. Add separate suites for any uncovered calculations. The precise model and fixture lists are verified during implementation.
- Each suite has individual cases in [validation_case_plan.csv](validation_case_plan.csv). The 3,900 IDs reserve distinct **planned slots**, not 3,900 completed fixtures. Each slot records the source task and type of check; the authoritative evidence is the linked actual executable test/fixture, not the planning CSV. No expected engineering results are invented.
- Parity audit/data/linkage cases and the 17 benchmark objectives use separate traceability rows. Reuse tests/independent datasets already in T315C and existing implementations. If two IDs would exercise the same calculation with identical inputs and expectations, reassign a slot to a genuinely distinct condition or leave it not run with a reason; do not manufacture a duplicate test. A fixture can support multiple suites via different meaningful checks, but count it as one independent scenario for the 3,900 target if conditions and model are identical.
- Counts allocate the agreed 3,900 target across the listed groups and are initial workload estimates. Coverage, independent references and justified tolerances take priority over hitting arbitrary counts; report extra cases, unavailable references and unfilled slots separately.

| Category | Test suites | Planned cases |
|---|---:|---:|
| Thermodynamic and physical properties | 82 | 1,000 |
| Phase equilibria and special separations | 47 | 500 |
| Distillation, mass transfer and batch separation | 58 | 300 |
| Reactors and kinetics | 36 | 300 |
| Heat transfer and utilities | 39 | 300 |
| Hydraulics and pressure equipment | 41 | 300 |
| Dynamic simulation and control | 35 | 300 |
| Economics | 28 | 150 |
| Solids handling | 28 | 150 |
| Integrated plant flowsheets | 12 | 100 |
| Solver, stress/edge, safety and other engineering calculations | 63 | 500 |
| **Total** | **469** | **3,900** |

## Each calculation gets its own test suite

Create named parametrized tests or fixtures with unique stable case IDs. Every implemented equation, mode, geometry, phase option, property method, parameter set or output quantity that can change a result needs coverage or an explicit reason that it cannot be tested. Tests for non-calculation UI are secondary to numeric engine validation. Treat model availability, supported range and safe handling of unsupported inputs as explicit test conditions.

Use independently established expected values and units. For each applicable suite:
1. **Unit/analytic:** verify intermediate and final quantities against analytic solutions or independently calculated, documented hand cases; verify sign, dimensional consistency, limiting behavior and exact invariants.
2. **Integration:** run actual unit/stream coupling, mass/component/element/energy closure, phase and pressure consistency, recycles, SI/metric/English equivalence and relevant runtime/schema contracts.
3. **Regression:** freeze only independently justified outputs; reproduce an existing failure before fixing it. Re-run passing tests and preserve legitimate known gaps rather than changing tolerances to make results green.
4. **Independent benchmark:** use a published experimental measurement, reference standard, published worked example or authorized output fixture under matching assumptions. Another simulator is a comparison, not experimental truth.
5. **Stress/edge:** valid extremes, phase transitions, zero or near-zero magnitudes, impossible specs, invalid data, missing parameters, conditioning, convergence and fail-safe diagnostics. Use published valid ranges, not arbitrary physically unsafe values.
6. **Experimental validation:** prefer independent measurements for physical property, equipment and process claims. Record conditions, measured uncertainty, reference provenance and exact model settings. Safety/pressure/relief work requires qualified independent review and applicable standards; all software remains preliminary engineering until independently approved.
7. For data catalog suites, verify exact sourced record, units, licence, validity, missing/estimated status and out-of-range behavior. A data row is not a numerical process benchmark by itself. Audit-first suites may reveal existing coverage or a blocker; do not implement unsupported methods just for a planned slot.

### Fixture and error contract

Every approved fixture has a unique case ID, model/spec mode, inputs/units, documented reference and version, expected quantities and tolerance (absolute near zero, relative when meaningful), uncertainty, applicability assumptions, test kind and result status. Store inputs/expected only when independently justified. For output x and nonzero reference r, report signed/absolute relative differences using (x-r)/r and |x-r|/|r|; for near-zero use absolute unit-aware error. For combined tolerance use |x-r| <= atol + rtol*|r| with atol and rtol justified before the run. Compare property reference states using differences or explicit conversion. Keep mass/energy residuals separate from accuracy claims. Do not define all cases as a universal 1% pass.

### Reference and execution workflow

1. Audit existing engine/tests, web tests, validation/ fixtures and T315C; cross-link case IDs and avoid duplicate execution or double-counting. If new code appears after this snapshot, add separate rows.
2. Source independent data from original open publications, textbooks where use is permitted, or user-authorized fixtures. Do not fetch proprietary CHEMCAD files or redistribute licensed data. CHEMCAD reference inputs/outputs must be supplied/authorized; no automated CHEMCAD installation or licence is assumed. DWSIM comparisons stay within existing supported adapter/API and licence boundaries; don't reopen closed tasks without authorization.
3. Run fast cases per PR and design a sharded slow campaign with runtime budgets, deterministic cases and seeds. Register failures/known gaps/not-run/blocked separately with evidence; never replace failed runs with success labels or disable checks.
4. Validation Center displays actual scenario status and per-quantity errors with source links. Show total planned vs. implemented vs. executed vs. passed with unique-case counting; preserve failed/cannot-run states. Run on native engine and representative browser fixtures where applicable.
5. Release report summarises coverage by calculation, confidence/limitations, experimental versus analytic/simulator cases, convergence and independent engineering review. No blanket CHEMCAD equivalence or certified industrial safety claims.

## Tools (T539–T546)

| Question | Answer |
|---|---|
| Which tests check this calculation? | in `engine/`: `pytest --suite T572`, or `--suite VAL-TH-0001` for one case |
| Only its refusals, balances, references or variations? | add `--check negative`, `balance`, `reference` or `variation`; the kind follows from the intent in the plan |
| Does every planned case still pass? | summary of the `engine` workflow, job `campaign`; locally `pytest -n auto --campaign-record /tmp/record`, then `python scripts/campaign.py cases /tmp/record` |
| What does no test touch? | the same record: `python scripts/campaign.py inventory /tmp/record` |
| Does it still hold away from the design point? | workflow `campaign`, every Saturday or by hand; locally `python scripts/stress_campaign.py --runs 5` (2 minutes) |
| Does it agree with another program? | `opd compare flowsheet.opd.json table.csv`; format in `validation/programs/README.md` |
| What did the last published run cover? | `VALIDATION_REPORT.md` and *Analysis → Validation Center* |

To renew the published report, in `engine/` on an unchanged `main`:

    pytest -n auto --campaign-record /tmp/record
    python scripts/campaign.py report /tmp/record --commit $(git rev-parse HEAD) --json ../validation/coverage.json > ../docs/VALIDATION_REPORT.md

`passed` means that the linked test passed in that run. `absent` means that the plan names a test that does not exist, `web` that the workflow of the web app runs it. Cases may share a test, so the reports also count distinct tests.

A new public function of the engine needs a test. If one makes no sense (a declaration that others fill in), give the reason in `docs/validation_untested.json`. A new specification of a unit needs a test that solves it; the same job names those without one.

The files of the Validation Center follow `schema/validation-case.schema.json`. Two fields are optional: `uncertainty`, if the source states one, and `source.rights` (`extract`, `open` or `supplied`). The same value compared twice at the same conditions is refused.

The browser is held to Python and to its own time limits by `web/e2e/native.spec.ts` and `web/e2e/large.spec.ts` on every pull request. Runs with another seed are new problems; the same problem solved again is not counted twice.

## Dependencies and task status

This PR is stacked on parity PR #284; land or retarget after #284 merges, sync with current main and resolve append-only registry conflicts by preserving both sets of work. Existing T315A–C remain active; this plan extends them instead of replacing or resetting their tests. Follow AGENTS.md and the existing shipping procedure; no site, engine, CI or app change is introduced by this documentation PR.
