# Heat recovery for a solved candidate

Run a reference OPD candidate to convergence first. The recovery request
uses its fixed-temperature heater and cooler duties to build the T253 pinch
target. The pinch screen represents each temperature span with its average
heat-capacity flow, including any enthalpy change from vaporization or
condensation over that span. Positive heating duties are cold process
streams. Negative cooling duties are hot process streams.

The converter places countercurrent exchangers in series and uses splitters
and mixers for parallel branches over a common span. Utility blocks supply
the remaining duties. The original temperature trim retains its specification
and pressure change. The exchanger has zero modeled pressure drop. The
reference solver runs the entire modified flowsheet with initial recycle
states from the original solve. Every accepted match clears the requested
minimum approach at both ends, at 100 duty intervals and at available phase
boundaries. The verification also checks the original targets, products and
material and energy closure.

The full synthesis is tried first. Within the six-match limit, the converter
tries subsets in descending recovered duty. A single rejected match can be
reduced and refined. The report records omitted duties and causes. Overlapping
spans that cannot be wired as consecutive banks, isothermal duties needing
a quality target, solids, local heater property methods and heat sources
inside other equipment are outside the conversion scope.

Costing uses the same default utility catalogue, 10 K utility approach and
carbon-steel equipment basis in both cases. The process approach is a separate
setting. Process exchanger area comes from zoned UA and an assumed U. The
reported total is the annual utility bill plus the annual charge on priced
bare-module capital. When capital is incomplete the total is partial and
the D772 comparison stays undecided.

The web interface lacks a recovery request form, an action to open the
returned network and a view comparing the pinch, solved matches and costs.
See [the engine request](engine-requests.md#candidate-heat-recovery-t1536)
and [the direct HDA replay](../validation/t1536/README.md).
