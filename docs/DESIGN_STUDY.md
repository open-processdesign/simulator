# Benzene design study

Submit an HDA [design brief](DESIGN_BRIEF.md) to generate the benzene-first
and biphenyl-first designs. Both use the supplied CHEMCAD feed grades and
reaction specifications. They return vapor and toluene to the reactor
and purge light impurities. Capacity means benzene component flow and is
checked within 0.5% of target. Purity applies to the entire product outlet.

The study tries shortcut and rigorous columns for the aromatic cuts. See
`cuts` and `separation_gaps` for the retained model in each position.
Shortcut columns include reflux, stage estimates and thermal duties.
Rigorous columns also use the tray hydraulics calculator for shell and
tray sizing. The stabilizer uses an ideal light-ends split and its duties
and capital remain open. Each rigorous column first uses a standalone
reflux and stage ladder on its shortcut feed. The qualifying solutions
seed a coupled loop with up to twelve recycle iterations.

The Study optimiser varies purge within 0.13–0.17. On a rigorous project
the study verifies heat recovery first and then attempts one local
purge trial. Shortcut projects use purge search before heat recovery.
Cost is partial annual utilities plus the annual charge on priced bare-module
capital. The WVU utility tariffs have an unstated year. Material prices,
investment limits and full operating-cost or capital optimisation are
outside this request. Every order has its own cost verdict. D772 leaves
the verdict undecided when equipment or utilities are missing.

Solves, elapsed seconds, reasons and project documents are returned for
each order. The study checks the stop callback and elapsed time between
solves and between rigorous recycle passes. An active pass can finish
after the time limit.
The returned `best_so_far` favors the order with more sized columns,
then the lower partial estimate. See coverage gaps before comparing orders.

The browser lacks a study request form, progress and stop controls, a
side-by-side design and evidence view, and an action to open a returned
candidate. See the [engine request](engine-requests.md#benzene-design-study-t1539)
and [published comparison](../validation/t1539/README.md).
