# Distillation sequence screening

Open **Analysis → Studies → Distillation sequences**. Use the feed from a stream
or enter it, set the product purity and recovery, then press **Compare**.
For three, four, five, and six components, the standard adjacent-cut trees
have 2, 5, 14, and 42 candidates respectively. The list follows the result
order from the engine and includes rejected candidates and candidates that
were skipped when the calculation stopped.

Filter by verdict, first split, words in the reasons, or result evidence.
The option counts refer to the whole result and the match count reflects
all active filters. For up to three candidates, check **Select for comparison**
and press **Compare selected**. Selections survive filtering. The comparison
stacks on a phone. In larger lists, **Sequence details** loads the drawing,
column splits, reasons, and figures for one candidate when expanded.

**Open as flowsheet** creates a separate editable case. **Save as file**
downloads the same flowsheet, including for a rejected candidate. Both
actions use the rigorous document when the engine provides one. The
shortcut version can still be opened from the candidate details.

**Rigorously solved only** uses the engine's solve status independently of
the verdict. **Validated only** has zero matches because the response
carries no evidence of a passing published comparison for an individual
candidate. Every candidate is marked **Not validated**. The screen uses
the engine's existing trial budget. The form does not expose the bounded
trial settings or heat-integration inputs.

The T1521 component fixture contains 42 synthetic trees, with no calculated
figures. A separate engine smoke check used an equimolar six-alkane feed from
pentane through decane, saturated liquid at 200 kPa, 100 mol/s, with PR and
0.98 purity and recovery targets. It returned 42 distinct trees in 9.7 s
on this desktop, with five shortcut columns and six components in every
document. The engine reported 40 undecided and 2 rejected candidates. The
smoke check used engineering inputs and supplies no published validation.
