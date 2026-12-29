# Design brief

The version 1 brief checks structured requirements against the complete
process routes in the library. A successful brief identifies existing
templates to check at the requested capacity and purity. Every result
includes the template's evidence scope. [Decision D987](../DECISIONS.md#D987)

Call `opd_engine.design.brief.design_brief(request)` with a dictionary or
`opd_engine.runtime.design_brief_json(request_json)` with a JSON string.
For an engine installed outside the repository, pass `examples=Path(...)`
to the dictionary entry point.

| Field | Contract |
| --- | --- |
| `version` | Required string `"1"` |
| `product` | Required exact product ID, such as `benzene`. Use the designated IDs in the [route inventory](PRODUCT_ROUTES.md). |
| `capacity` | Required positive finite flow of the target component in mol/s |
| `purity` | Required minimum whole-outlet mole fraction, greater than 0 and at most 1 |
| `raw_materials` | Required nonempty list of distinct available fresh-feed grade IDs. HDA uses `hda-toluene-feed` and `hda-hydrogen-feed`. |
| `operating_hours` | Greater than 0 and at most 8784 h/year, with the price-record default of 8000 h/year |
| `annual_amount` | Optional positive finite mol/year of the target component. The relative agreement limit with capacity × hours × 3600 is 1e-6. |
| `objective` | Required `meet_specifications`, `minimize_capital_cost` or `minimize_operating_cost` |
| `investment_limit` | Required positive finite total module capital limit in the stated currency and year, or explicit `null` for uncapped |
| `cost_basis` | Explicit `currency: "USD"` and integer `year` from 1900 through 2200 when a cost objective, ceiling or prices are supplied. A capital objective or ceiling also requires `cost_index: {"value": positive number, "source": reference}`. |
| `feed_prices`, `utility_prices` | Operating cost requires each eligible route's feed grades in USD/kg and tariffs in USD/J. Enter each as `{"value": nonnegative number, "source": reference}` on the cost basis year. The template check identifies the purchased utility IDs. |

`accepted` contains the fields that passed individual validation. Read
`missing` and `contradictions` for completeness and cross-field agreement.
Route rows name the required feeds, missing grades or feed prices, product
outlet, feed limits, outlet evidence, uncosted equipment, and validation
cases. The product's other routes remain listed even when their feed sets
are unavailable.

| Coverage | Meaning |
| --- | --- |
| `template_with_cost` | Complete template with audited coverage for the equipment cost method. Sizing, duties and any required prices still need checking at the requested point. |
| `template_without_cost` | Complete process template with missing or unaudited capital coverage |
| `chemistry_only` | An example covers reaction chemistry for the product |
| `not_covered` | No usable template or cataloged reaction example for the product |

`check_template_specifications` lists the only routes eligible for the
next step. The caller must preserve the allowed template inputs, check the
solved capacity and purity, and establish any required price or capital
limits before proceeding to design. Capacity and purity ranges are
`null` where outlet performance has yet to be established. A refusal
blocks the handoff. Brief validation status is `not_validated`.

The browser interface has no brief form, coverage table, or display for
the entry errors and template handoff.
