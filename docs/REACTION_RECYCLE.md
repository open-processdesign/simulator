# Reaction recycle candidates

Give the engine a continuous vapor/liquid reaction case with one valuable light
reactant, one valuable condensable reactant, a condensable primary product and a
light impurity or by-product. The engine screens one or two ordered
fixed-conversion reactions. Mark components as light using the normal boiling
point of propylene as the boundary, and list them in normal boiling order.

Douglas's input/output rule retains the light impurity and gives it a way out
through a purge. The remaining vapor returns to the reactor, carrying valuable
unreacted light reactant. A separate liquid return carries the recovered
condensable reactant. Condensable by-product leaves through its own outlet.
Recycling a reversible by-product would require an equilibrium model that can
consume the returning material. Give the feed rates and purge fraction
explicitly. These determine the excess and circulation on the supplied basis.

The default design cools and flashes reactor effluent, sends dissolved lights
from the flash liquid to a light-ends outlet, and makes contiguous liquid cuts.
For three condensables it generates the direct and indirect cut orders. For two
it generates one candidate. The `sharp` phase-split option replaces vapor/liquid
equilibrium by a perfect component split for preliminary material balances.

Each candidate contains an ordinary OPD document with a reactor, conditioning
units, separator blocks, pressure restoration where required, and stream
connections for the two loops. The normal reference engine solves these
connections. The stabilizer and liquid cuts are specified-recovery blocks.
Use their results for material screening. Product specifications, distillation
feasibility, utility estimates for the separation train, and off-design behavior
need further checks. Cases that need another reactor or loop, pretreatment,
valuable light co-product recovery or other separator types are outside scope.

The web interface lacks a request form, a candidate comparison with decision
reasons, and an action to open a candidate on the flowsheet. See the
[engine request](engine-requests.md#reaction-recycle-candidates-t1535) and
[HDA verification](../validation/t1535/README.md).
