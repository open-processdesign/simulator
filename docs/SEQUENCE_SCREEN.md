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
the engine's existing trial budget. Under **Further options**, choose a
second stream, combine neighbouring components into one product, or couple
two columns thermally for three single products from one feed.

## Azeotrope separation

Choose **Azeotrope: solvent or decanter** in **Design method**. Select a
stream with two product components, a positive molar flow and pressure,
and either a temperature or a saturated-liquid specification. The file
must contain exactly the product pair for the decanter route, or the pair
and the named heavy solvent for the extractive route. Use the file's NRTL
or UNIQUAC method with supported pair data.

Choose the first product as the extractive overhead or as the product
from the light-liquid column. Enter the common absolute pressure
(10–1000 kPa, below the pure-component critical pressures) and the common
product limits (molar purity strictly between 0.5 and 1, and fresh-feed
recovery greater than 0 and at most 1).

- **Extractive distillation** requires the solvent temperature, initial
  recycle rate, fresh solvent rate (which may be zero), first distillate
  rate, and the solvent feed stage. Give each column a stage count
  (at least three, including condenser and reboiler), an interior feed
  stage, and a positive reflux ratio. Place the solvent inlet above the
  fresh feed, counting stages from the top.
- **Decanter** requires its temperature and each phase column's stage
  count (at least two, including the reboiler) and positive boilup ratio.

Press **Check feasibility** to see the residue curves or tie lines and
the engine's reason. A refusal ends the request there. After a pass,
**Solve split** checks stage performance at the entered settings. The
result shows product flows, purity and recovery alongside their limits,
recycle flow and signed heat duties. **Open as flowsheet** opens the
calculated case as a new document.

The design fields start blank. For a worked request, see the exact
[replay settings](../validation/t1519/form-requests.json) and their
[provenance and results](../validation/t1519/README.md). The extractive
replay draws the first column's stage count, feed locations and reflux
ratio from Benyahia, Benyounes and Shen (2014), Tables 1 and 2. The rest
of the loop uses engineering settings from the repository replay. The
decanter uses the saved [butanol/water example](../examples/butanol-water-decanter.opd.json).
Both are **Not validated**. No published design with matching full-loop
inputs is available for this comparison.

The T1521 component fixture contains 42 synthetic trees, with no calculated
figures. A separate engine smoke check used an equimolar six-alkane feed from
pentane through decane, saturated liquid at 200 kPa, 100 mol/s, with PR and
0.98 purity and recovery targets. It returned 42 distinct trees in 9.7 s
on this desktop, with five shortcut columns and six components in every
document. The engine reported 40 undecided and 2 rejected candidates. The
smoke check used engineering inputs and supplies no published validation.
