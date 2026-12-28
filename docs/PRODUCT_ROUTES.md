# Product route comparison

The engine compares complete material processes from their fresh-feed
boundary to a designated product outlet. For separations, the incoming
mixture is a raw feed. Different flowsheet models of the same process count
as one route. [D975](../DECISIONS.md#D975) defines the common basis.

| Product ID | Complete routes |
| --- | --- |
| `benzene` | Toluene hydrodealkylation (HDA), Patil direct fractionation, Patil indirect fractionation |
| `toluene` | Patil direct fractionation, Patil indirect fractionation |
| `p-xylene` | Patil direct fractionation, Patil indirect fractionation |
| `acetone` | Water absorption and stripping |
| `butanol` | Two-column dehydration with decanting |
| `co2` | Two-stage membrane capture with recycle |
| `nahco3` | Sodium carbonate carbonation and filtration |
| `nacl` | Brine evaporation and crystallization |
| `glauber` | Neutralization and crystallization of sodium sulfate decahydrate |

The HDA representative is the Turton teaching template with the D961 range.
The CHEMCAD reconstruction covers the same technology. The Patil sequences
make three designated products from one mixed-aromatics feed. Their sidecars
allow only their saved points, and their stage columns lack module costs.
Their simulated component rates differ for all three products at those
points. Direct and indirect benzene rates, for example, are 8.91139 and
9.11570 mol/s. The HDA template also has uncosted equipment. See the
[Patil reference scope](../validation/t1377/FORMAL.md).

Single-unit column, flash, and reactor exercises serve as unit examples.
The extractive ethanol columns stop at the solvent-rich bottoms. The
ammonia, cumene, DME, hydrogen, methanol and MTBE examples cover only
sections of the respective routes. Energy and refrigeration examples have
no designated material product.

## Python entry point

Import `compare_routes` and `route_inventory` from
`opd_engine.templates.routes`. Call `compare_routes(product, basis)` in the
repository. For installed engines, pass `examples=Path(...)` pointing to the
library's examples directory. `route_inventory()` lists route IDs and needs
no basis or simulation.

| Basis field | Meaning |
| --- | --- |
| `capacity` | Moles of the designated component at the outlet per second |
| `purity` | Minimum mole fraction of that component in the whole outlet stream |
| `operating_hours` | Hours per year at the requested capacity |
| `year` | Common USD cost year |
| `cost_index` | `{"value": index, "source": reference}` for that year, on the scale used by the existing module estimator |
| `feed_prices` | Map from each raw feed grade in the row's `feed_price_keys` to `{"value": price, "source": reference}` in USD/kg of feed at the selected year |
| `utility_prices` | Map from each purchased utility ID to a sourced price in USD/J at the selected year |

HDA scales fresh flows and recycle guesses together under D961, then solves
again and verifies throughput. Other library routes use their saved points.
Filter cake purity includes the crystals and entrained mother liquor.
Every successful cost row gives total module capital and annual feed and
purchased utility costs, with sources. Capital is a conceptual Class 5
estimate. The annual figures use simulated demands and the supplied prices.
The existing utility selection fixes physical assignments and uses the
supplied prices for the annual utility charge. A sourced zero price is
allowed. The common boundary excludes revenue, by-product credits, power
export credits, waste disposal, labour, maintenance and financing.

`no route` returns an empty table. `one route only` describes the inventory
even when that route has a refusal. `comparable` means at least two rows
passed the basis checks. `not comparable` means multiple routes exist and
fewer than two passed. Each refusal keeps its route and names the first
failed check. Codes include `outside_template_range`,
`capacity_not_reached`, `purity_not_reached`, `open_loop`,
`solve_failed`, `template_unavailable`, `product_rate_unavailable`, `missing_price`,
`feed_cost_unavailable`, `utility_unavailable` and `unit_without_cost`.

The tests use two synthetic water pressurization routes to check the
successful comparison path. They exercise one shared product capacity from
different saved loads, one cost index across both routes, a hand-calculated
annual feed charge and the refusal paths. The synthetic routes are test
fixtures.
