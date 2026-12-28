# Controlled flowsheet changes

Use `opd_engine.design.changes.apply_change(document, rule, target, parent=...,
arguments=...)` with an ordinary OPD document, including documents generated
by the distillation sequence tool. Pass the ID of the parent candidate as
`parent`. A successful call returns `document` and a separate `change`
record with the parent ID, rule, target and arguments. The source document
is unchanged and the candidate has no saved results. To chain edits, pass
the returned document and its assigned ID into the next call.

| Rule | Target ID | Arguments |
| --- | --- | --- |
| `insert` | Stream between two units | `type` of `heater`, `valve` or `expander` and its SI `specs`. The existing stream keeps its ID and state on the inlet side. The new unit and outlet stream get the first available numbered IDs. |
| `remove` | Inline heater, valve or expander | None. Bypass the unit on its inlet stream. Requires a distinct outlet without saved state and a bypass that does not form a self-loop. |
| `replace` | Unit in a T1505 replacement pair | SI `specs` for the other type in the pair. Valve and expander form one pair, and single- and multistage compressors the other. The port roles and IDs carry over, as does any unit thermodynamics override. |
| `reconnect` | Stream leaving a unit with at least two outlets | `other` is a different stream leaving the same unit. Exchange destinations and preserve all occupied ports and unit-to-unit links. |

Specs use the standard OPD quantity shape with `value` and `unit`. Each
edit passes the reference adapter's input validation, including required
ports and specs. The caller can then solve the result and check its service
or performance. Failures return an `error` code such as `unknown_target`,
`rule_not_applicable` or `invalid_candidate`. Validation failures can also
include existing engine issue codes in `issues`. The rules refuse documents
with populated study, assignment, safety, P&ID, drawing, subflowsheet or
economics sections because these can refer to the edited equipment or
streams.

`same_structure(left, right)` compares unit types, stream direction and
port roles. IDs, labels, layout, list order, specs, options, state and
thermodynamics do not affect it.

- All mixer inlets share a role, including `in` and numbered inlets with
  gaps. Each connected inlet still counts.
- All simple splitter outlets share a role. A specified split and the
  residual split both deliver the inlet state with a flow set by the
  specifications.
- Line manifold inlets share a header. Its outlets share the parallel line
  role, with individual line properties set by specs.
- Multistream exchanger passages can permute within their hot or cold
  family, with the inlet and outlet of each passage kept together. Hot and
  cold roles, column products and feed stages, and component splitter top
  and bottom stay distinct.

Joint color refinement narrows the possible matches. Backtracking checks
the full directed adjacency, port roles and number of links between each
pair of matched vertices. Existing OPD validation rejects a physical port
occupied by two streams. Worst-case search is factorial in graph vertices,
including the explicit exchanger passages. Each comparison can try up to
50,000 vertex assignments. Budget exhaustion raises
`StructureComparisonLimit`; batches record `structure_comparison_limit`
in `skipped` for the undecided proposal.

`generate_changes(document, proposals, parent=..., limit=32)` takes a
sequence of dictionaries with `rule`, `target` and optional `arguments`.
It retains the first candidate of each changed structure and reports
rejections and duplicates (including the parent structure) by zero-based
proposal index in `skipped`. The limit can be lowered to as little as one.
`limit_reached` reports whether the batch filled the limit and `unprocessed`
counts any requests left after that point.

See [D974](../DECISIONS.md#D974) for the decision record.
