# CHEMCAD calculation parity backlog (T325)

Maintainer-requested 24 Dec 2026. The individual work items are in [TASKS.md → CHEMCAD calculation parity backlog](../TASKS.md#chemcad-calculation-parity-backlog-maintainer-requested-24-dec-2026). IDs T326–T537 map one-to-one to the 212 numbered entries of the maintainer's requested gap review (review item n = task number - 325). This is a planning snapshot, not a release specification or a measured parity percentage.

## Scope and status

- 63 new calculation work items, 71 extensions to partial implementations, 30 audit-first checks, 16 data expansion items, 17 independent validation items and 15 linked entries. A linked entry is tracked against its original task: do not start a second implementation. Individual completion is evidenced with the relevant code, tests and merged PRs.
- An audit-first entry is explicitly uncertain. Inspect current main, engine, schema, runtime, UI, tests and open PRs before adding anything. If already implemented, link the evidence and mark done; if partially implemented, record the exact missing sub-scope.
- The review compares OPD to the public CHEMCAD product guides, not proprietary code. Some entries are useful engineering extensions rather than verified one-to-one CHEMCAD features. Do not copy proprietary algorithms, data, UI assets or exact interface designs.
- Current main has many modules in Analysis but not necessarily as flowsheet units. An analysis calculator does not count as integrated rating or dynamic capability. Preserve the existing model and add the missing connection only.
- Respect source licensing, existing engine independence, browser support and the contributor/PR rules. Do not reopen DWSIM adapter work closed by the maintainer without a specific supported API and an independent regression case. PSRK remains linked to the existing blocker.
- Open PRs #271, #273–#283 were inspected at planning time. In particular #273 covers an initial solids recycle subset, #274 a limited Pitzer flowsheet approach, #275 LKP, #276 HOC, #277 methane hydrate, #278–#279 packing, #280–#281 illustrative pump/compressor curves, #282 corrosion, #283 solid solubility, and #271 further benchmark cases. Re-check their current merge status before implementation. Do not mark these items complete just because a PR exists.

## Priority

| Priority | Work | Rationale |
|---|---|---|
| P0 | Thermodynamic models, electrolyte/special systems, physical data, full solver and independent validation | Core accuracy, robust convergence and independently defensible results. |
| P1 | Integrated separation, reactors, thermal equipment, solids, pressure networks, economics | Extend existing calculation coverage into practical closed flowsheets. |
| P2 | Batch operations and dynamic high-fidelity models | Requires consistent unit inventories, robust time integration and event handling. |
| P3 | Membranes/adsorption, specialised safety and operability | Scope depends on source coverage and qualified review. |

Priorities do not override the maintainer's explicit assignment or existing dependency/ownership rules. Split any large entry before implementing it, per AGENTS.md. Engine scope belongs to the engine contributor; UI integration should be a separate coordinated handoff if required by the existing architecture.

## Definition of done for each row

1. Audit existing code and pending PRs. Scope the gap and provide independently usable published equations/data with licence, units, assumptions and valid conditions.
2. Implement only the missing behavior in engine-independent OPD contracts. Use SI internally. Preserve existing examples and file compatibility; validate input conditions and missing parameters; never invent values.
3. Add model-level tests (analytical solution or independent reference), conservation/residual checks where applicable, edge/error cases and regression tests. Establish justified acceptance tolerances before benchmarking; keep failures visible.
4. For flowsheet work, test actual stream/unit coupling, mass/energy closure, property/recycle compatibility, runtime/schema and UI translation if applicable. For separate calculators, clearly describe the scope and limitations rather than implying full integration.
5. For data, preserve measured/estimated/user distinction, primary source locator, units, licence and validity; fail or warn outside supported ranges. Do not distribute licensed vendor/CEPCI or proprietary databases without permission.
6. For validation, record source/fixture version, exact independent inputs and outputs, justified tolerances and known gaps in the Validation Center; do not tune a model only to agree with another simulator.
7. For safety/pressure equipment, retain preliminary design/education warnings, require independent qualified review and relevant standards before industrial use; do not present results as certified. A missing source or unsafe extrapolation is a blocker.
8. Record actual tests, PR and blockers in PROGRESS.md; update task status only after evidence. Do not bypass checks or deploy any work as part of this documentation update.

## Reference basis

- OPD: [TASKS.md](../TASKS.md), [PROGRESS.md](../PROGRESS.md), [user guide](USER_GUIDE.md) and [validation](VALIDATION.md).
- [Datacor CHEMCAD capabilities](https://www.datacor.com/products/chemcad/capabilities) — high-level comparison.
- [CHEMCAD user guide](https://chemstations.com/hubfs/Datacor-Chemstations/PDF/CHEMCAD_User_Guide.pdf) — module scope, UnitOps matrix, thermodynamic choices and high-fidelity concepts; older public guide, not exhaustive for current versions.
- Model-specific primary literature and independent experimental datasets must be selected and checked for each implementation task. This backlog is not proof of accuracy, completeness or equivalence.
