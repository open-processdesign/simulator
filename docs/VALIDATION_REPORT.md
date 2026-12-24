# Coverage of the validation campaign

One recorded run of the test suite on 2026-12-24, commit `468bf1b745e03dfc4d10d97b5597a17570264155`, engine 0.1.3. Written by `engine/scripts/campaign.py report`; do not edit. The current state of `main` is in the summary of the `engine` workflow.

## What was run

- Tests of the engine: 5,967 passed, 15 skipped.
- Planned cases: 3,900. Passed: 3,029, by 2,471 distinct tests, because some cases share a test. Failed: 0. Tested in the web app: 30. Waiting for an expert: 32. Not run: 809.
- Public functions of the engine: 987, entered by a test: 977, without a test for a stated reason: 10.
- Validation Center: 71 cases with 1,186 values, 1,018 within their limits. Sources: experiment 37, textbook 15, standard 10, simulator 9.

## What it does not say

- It is not a certificate and no claim of parity with a commercial simulator. Comparisons with one cover the plants named in `validation/`.
- A passed case shows that the calculation is right at its conditions. Ranges and errors of the models are in `VALIDATION.md`.
- Relief, hazard and other safety calculations need the review of a qualified engineer before use; none has taken place.

## Planned cases by category

| Category | Planned | passed | failed | skipped | absent | web | blocked | not run |
|---|---|---|---|---|---|---|---|---|
| thermo | 1000 | 726 | 0 | 0 | 0 | 1 | 0 | 273 |
| phase | 500 | 308 | 0 | 0 | 0 | 0 | 0 | 192 |
| distillation | 300 | 239 | 0 | 0 | 0 | 0 | 0 | 61 |
| reactors | 300 | 212 | 0 | 0 | 0 | 0 | 0 | 88 |
| heat | 300 | 252 | 0 | 0 | 0 | 8 | 0 | 40 |
| hydraulics | 300 | 221 | 0 | 0 | 0 | 0 | 0 | 79 |
| dynamics | 300 | 297 | 0 | 0 | 0 | 1 | 0 | 2 |
| economics | 150 | 150 | 0 | 0 | 0 | 0 | 0 | 0 |
| solids | 150 | 150 | 0 | 0 | 0 | 0 | 0 | 0 |
| plants | 100 | 81 | 0 | 0 | 0 | 0 | 0 | 19 |
| stress | 500 | 393 | 0 | 0 | 0 | 20 | 32 | 55 |

## Planned cases by kind of check

| Kind of check | Planned | passed | failed | skipped | absent | web | blocked | not run |
|---|---|---|---|---|---|---|---|---|
| reference | 1398 | 1089 | 0 | 0 | 0 | 11 | 12 | 286 |
| balance | 302 | 242 | 0 | 0 | 0 | 4 | 3 | 53 |
| negative | 623 | 477 | 0 | 0 | 0 | 3 | 6 | 137 |
| variation | 1577 | 1221 | 0 | 0 | 0 | 12 | 11 | 333 |

## Open

Values of the Validation Center outside their limits, with their number and cause:

- `propane-butane-273k`, 16: Calculated pressures agree, but the measured vapour holds more butane than these pressures allow. At x = 0.543 its partial pressure would be 68.6 kPa, 46 % above Raoult's law, in a mixture that is almost ideal. The vapour analysis is the likely cause, not the model.
- `propane-butane-273k`, 3: Bubble pressure up to 9.23% too high. The vapour pressures of the pure components are already too high in this form of the equation (T1310); a pair parameter would only hide it.
- `propane-butane-273k`, 3: The largest absolute propane vapour mole fraction deviation is 0.0552. The pair correction is zero.
- `propane-butane-313k`, 1: One point lies just outside the limit (0.0202). The measured vapour is leaner in propane than both models say, as at 273.15 K but less.
- `propane-butane-313k`, 1: Bubble pressure up to 6.44% too high. The vapour pressures of the pure components are already too high in this form of the equation (T1310); a pair parameter would only hide it.
- `ethanol-water-1atm`, 1: One point: at x = 0.292 the vapour holds 0.03 less ethanol than measured. The method predicts from groups; nothing is fitted to the pair.
- `cyclohexane-nonane-1atm`, 4: Up to 2.3 K too low. The solubility parameters are nearly equal, and the theory leaves out the difference in molecular size, which lowers the activity here.
- `cyclohexane-nonane-1atm`, 3: Up to 0.06 too much cyclohexane in the vapour, for the same reason.
- `cyclohexane-nonane-1atm`, 3: Up to 0.04 too much cyclohexane in the vapour, less than with the regular solution (0.064), for the same reason.
- `cyclohexane-nonane-1atm`, 1: One point, 1.1 K at x = 0.501. The size term halves the error of the regular solution, which overstates the deviation of this pair.
- `toluene-nonane-1atm`, 1: One point: at x = 0.293 the vapour holds 0.04 more toluene than measured. The model has no parameter fitted to the pair.
- `toluene-nonane-1atm`, 4: Up to 1.6 K too high. The size term lowers both activities and so takes back part of the correction of the regular solution; without a constant fitted to the pair neither is exact.
- `toluene-nonane-1atm`, 1: One point, 0.024 at x = 0.293.
- `toluene-nonane-1atm`, 5: Raoult's law ignores the positive deviation of an aromatic with an alkane and boils up to 3 K too high; the regular solution corrects it.
- `ethanol-glycol-water-1atm`, 3: One point, at x(ethanol) = 0.078: the interactions of ethanol with water and with glycol, each right in its binary mixture, give an ethanol activity about 10 % too low when both solvents are present.
- `methanol-ethanol-water-1atm`, 25: The measurements scatter: NRTL with all six parameters fitted to the 110 points of this article still misses its vapour fractions by 0.018 on average, more than the engine does here (0.012 to 0.014).
- `ethanol-toluene-water-1atm`, 27: The archive has no vapour–liquid measurements of water with toluene; that pair is estimated. With all parameters fitted to this article NRTL reaches 0.012 on average, the engine 0.024.
- `heating-srk`, 2: Cubic equations of state give liquid water too large a heat capacity. Use IAPWS-IF97 for pure water; it agrees within 0.02 %.
- `hda-chemcad`, 2: Hydrogen and methane dissolved in the liquid. Their amount depends on the binary parameters of SRK, which CHEMCAD and this engine take from different tables.
- `hda-chemcad`, 1: CHEMCAD's heat of reaction is 1.1 % larger. NASA's formation enthalpies and heat capacities (TM-4513) give -1.377 MMBtu/h for the same outlet, within 0.2 % of this engine.
- `dme-unit-200`, 3: The methanol–DME and DME–water parameters are estimates from UNIFAC, because no open table has them. Enter fitted ones on the Thermodynamics page for better values.
- `dme-unit-200`, 1: The methanol–water parameters are fitted to 13 articles between 297 and 397 K and to the heat of mixing. The stream is warmer than these measurements.
- `dme-unit-200`, 1: Published measurements support the higher temperature: at 1 atm a liquid with 26.8 % methanol boils at 79.1 °C (Gmehling and Onken), which is about 81.5 °C at the pressure of this stream.
- `dme-reactor`, 1: 3.03 K hotter. The heat of reaction rests on formation enthalpies that sources give within 0.4 kJ per mole of dimethyl ether; with NASA's values (TM-4513) the outlet is 2 K colder.
- `gerg-co2-ch4-density`, 1: Near the critical region the density changes steeply: 0.005 more CO₂ in the gas, or 1 % more pressure, already changes it by about 3 %. Over all 271 points of the source the equation lies above the measurement by at most 7.6 %; the largest differences are at 0.6 to 0.9 CO₂.
- `pipe-friction-smooth`, 1: Laminar flow: the engine uses the exact solution 64/Re = 0.0632. The measured value lies 6 % above it.
- `pipe-friction-smooth`, 3: Above a Reynolds number of about 10⁶ the usual equation (Prandtl and Colebrook) runs slightly low. Its constants come from older experiments; the Princeton measurements lie 2 to 4 % above it.
- `gas-diffusion-helium`, 1: Fuller uses the same power of temperature, 1.75, everywhere. At 77 K this gives too little for nitrogen; Chapman–Enskog follows the molecular forces and is closer.
- `gas-diffusion-helium`, 4: Fuller describes each gas with one fitted volume. For krypton it gives 6 to 9 % too little at every temperature; Chapman–Enskog stays within 2 %.
- `naphthalene-dichlorobenzene`, 1: The curve takes an ideal liquid. Close to the eutectic more naphthalene dissolves than an ideal liquid allows, so the measured temperature is lower.
- `cooling-tower-merkel`, 1: The printed 2.293 does not fit the other rows: cooling from 45 instead of 50 °C saves only a small part of example 1 (3.083). It looks like 2.923 with two digits exchanged; the engine agrees with that within 0.2 %.
- `two-stage-co2-membranes`, 1: Small beside the CO₂ and sensitive to the pressures of the second stage, which the paper does not state.
- `two-stage-co2-membranes`, 1: The recycle depends on how completely the second stage strips the CO₂; its permeate pressure is not published.
- `adsorption-ch4-n2`, 5: The ideal adsorbed solution lets nitrogen displace too much methane here. At low pressure the measured methane is almost what pure methane would give at its partial pressure.
- `ammonia-oxidation-fluidised-bed`, 1: The model keeps all catalyst in the emulsion. With some of it in the bubbles and clouds the book reaches 0.20.
- `cyclones-measured`, 1: The app takes Lapple's eight velocity heads at every velocity; this cyclone had 6.6.
- `cyclones-measured`, 1: Lapple's equation has no influence of the dust. The other three dusts of the source were cut at 2.74, 3.75 and 3.60 µm.
- `cyclones-measured`, 2: Plitt's equation comes from smaller cyclones and denser slurries; for this one it gives too high a drop.
- `oil-absorber-232psia`, 3: The heavy end of the lean gas depends on how the lumped fractions and the oil are represented; the source gives only a molar mass for the oil, and the lean oil already brings some of these components.
- `oil-absorber-400psia`, 5: The oil is known only by its molar mass and is calculated as n-pentadecane, which dissolves light paraffins better than a real absorber oil with rings; the products of the test also differ from its feeds by up to 27 % for single components.
- `butane-splitter-74-trays`, 3: The 74 real trays separate better than 74 ideal stages: the vapour meets liquid that is not mixed across the large trays. The source finds an overall efficiency of 111 to 119 % with three property methods.
- `depropanizer-24-stages`, 1: Two thirds of the difference are the property data: the published bottoms boil at 425.6 K here, with this program's binary parameters for SRK. The rest comes from the split, which is 2 % less sharp.
- `natural-gas-dew-points`, 2: Below 1 MPa the measured dew points lie 2 to 4 K above every method tried here (Soave, Peng–Robinson, PC-SAFT), so the methods agree with each other more than with the measurement.
- `natural-gas-dew-points`, 3: The Soave equation with the binary parameters of the program closes the two-phase region too early near its highest pressure; no parameter was fitted to these points.
- `co2-water-high-pressure`, 5: PSRK puts too much water into the dense gas: its group parameters were fitted to low-pressure data. The associating CPA method is within about 10 % here but dissolves too much CO₂ in the water.
- `water-ethanol-hexane-vlle`, 8: Predicted from groups, nothing fitted. Where the water-rich liquid holds little ethanol, both UNIFAC methods give 0.02 to 0.03 too much water in the vapour.
- `water-ethanol-hexane-vlle`, 1: Predicted from groups, nothing fitted; the point with the least ethanol lies 1.05 K too high.

Calculations that wait for an independent expert:

- T995: Assess DIERS-style reactive/multiphase relief model coverage and implement only with independent qualified review
- T998: Develop coupled dynamic relief-network analysis with independent safety review
- T1003: Extend reactive-system thermal-runaway assessment with independent data and qualified safety review
- T1004: Develop validated multiphase relief piping network calculations; require independent safety review

Calculations without any passed case:

- T595: Complete Hayden-OConnell vapor association, including flowsheet coupling and independently validated association data
- T608: Extend measured/regressed Peng-Robinson BIPs with source, temperature and applicable range
- T609: Extend measured/regressed SRK BIPs with source, temperature and applicable range
- T610: Expand NRTL interaction parameter pairs and distinguish estimated values
- T611: Expand Wilson parameter pairs and applicable temperature ranges
- T612: Expand UNIQUAC parameter pairs and ensure consistent r/q conventions
- T613: Expand original and Dortmund UNIFAC groups and interactions with documented provenance
- T614: Expand temperature-dependent interaction parameters and document equation conventions
- T615: Expand validated PC-SAFT/CPA cross-interaction parameters, accounting for association limitations
- T616: Extend experimental Henry constants for nonaqueous solvents and temperature ranges
- T654: Integrate Pitzer evaporation/crystallisation and remaining duties, mixed salts and recycle support in the existing task
- T658: Couple electrolyte solid precipitation and solution equilibria to streams and duties
- T662: Extend gas hydrate equilibrium from the current limited methane-water benchmark to justified mixtures/ranges
- T665: Implement coupled vapor-liquid-liquid-solid equilibrium where supported by data
- T666: Couple pH, speciation and precipitation to flowsheet unit balances and recycles
- T667: Integrate gas membrane permeation and phase/material balances into flowsheet
- T668: Model staged membrane separation with coupled pressure and recycle cases
- T669: Implement reverse-osmosis membrane with water and solute transport and pressure work
- T670: Integrate adsorption column with flowsheet stream states
- T671: Audit competitive multicomponent adsorption and extend where unsupported
- T672: Model adsorbent regeneration and cyclic recovery with energy balances
- T673: Benchmark multicomponent VLE against independent experimental data
- T702: Packing catalog-to-hydraulic-calculation consistency
- T713: Expand tray-type-specific flooding correlations and verify validity ranges
- T714: Extend and validate entrainment correlations by tray type
- T715: Extend measured-calibrated weeping and dumping correlations; verify original coefficient sources
- T716: Expand random packing catalogue and integrate selection without duplicating the existing work
- T717: Expand structured packing geometry and hydraulic/mass-transfer catalogue
- T1005: Complete full equation-oriented flowsheet solver through the existing task, beyond simultaneous modular recycles and studies

Calculations whose passed cases include no independent reference by the wording of the plan (balances, refusals and variations only):

- T682: Multiple independent feed stages
- T683: Liquid and vapor stage side draws
- T684: Pumparound heat and mass balance
- T686: Thermosiphon reboiler circulation and duty
- T705: Add rate-based stripping with coupled transfer and nonisothermal balance
- T788: Composite and grand composite curves

Reasons given for cases that did not run:

- 275 × not run
- 83 × not run: no case of its own
- 52 × not run: no further independent reference or distinct condition; the other cases of this suite cover the model
- 32 × blocked: the calculation waits for an independent expert review
- 14 × not run: no further mode
- 13 × not run: no further independent reference or distinct condition; the other cases of this suite cover the calculation
- 9 × not run: no further independent reference
- 8 × not run: SI units only
- 5 × not run: the low and the high pressure are one test
- 5 × not run: no open measurement of a petroleum fraction with all inputs found
- 5 × not run: one operating point only
- 5 × not run: the packing table was removed because its only source cannot be opened (D404); waits for T299
- 5 × not run: algebraic model without a profile
- 5 × not run: closed formula
- 4 × not run: no boundary case of its own
- 4 × not run: API-SRK is not in the engine (D405)
- 4 × not run: modified SRK is not in the engine (D405)
- 4 × not run: no further boundary
- 4 × not run: no further open record
- 3 × not run: the equation has no pressure
- 3 × not run: tested together with the temperature
- 3 × not run: aqueous solutions at one pressure
- 3 × not run: a fit of coefficients has no phase that can vanish
- 3 × not run: no measured case with readable numbers was found
- 3 × not run: one measured system only
- 3 × not run: no open table of measured species found
- 3 × not run: one column only
- 3 × not run: an equilibrium reactor has no volume
- 3 × not run: the unit has a constant efficiency at any flow
- 3 × not run: a table has no balance
- 3 × not run: a CHEMCAD case or published table fixes one operating point; no second one is available
- 2 × not run: no low temperature case of its own
- 2 × not run: no high temperature case of its own
- 2 × not run: the derivatives are part of the limiting case
- 2 × not run: no limiting case of its own
- 2 × not run: no measured value away from 25 °C
- 2 × not run: one pressure only
- 2 × not run: no low pressure case of its own
- 2 × not run: saturation has no pressure of its own
- 2 × not run: a pure component has no composition
- 2 × not run: the activity model has no pressure
- 2 × not run: the same fixture as VAL-TH-0665
- 2 × not run: no further missing mode
- 2 × not run: no third independent reference
- 2 × not run: no duplicate to link
- 2 × not run: solids and liquids at one pressure
- 2 × not run: no measured stripper with all inputs found
- 2 × not run: one tray and one packing only
- 2 × not run: the integration is the one of T738
- 2 × not run: the balances are those of T736 and T738
- 2 × not run: matrix exponential, without steps
- 2 × not run: no published example with every cost was found
- 2 × not run: a record has no volume
- 2 × not run: a record has no steps
- 2 × not run: each record has one source
- 2 × not run: the page draws no separate grand composite curve; its values are the cascade
- 2 × not run: no second cold box with every stream and its property parameters was found
- 2 × not run: the reference values of the first case are the independent data
- 2 × not run: no published pair of pumps with complete data was found
- 2 × not run: one source
- 2 × not run: no second open table of measured drops with every input was found
- 2 × not run: no second published transient case with all its data could be opened
- 2 × not run: the example has no recycle loop
- 2 × not run: no iteration between units
- 2 × not run: algebraic formulas; there is nothing to repeat
- 2 × not run: no second reference
- 1 × not run: no case at the low end of the vapour pressure equations
- 1 × not run: no case at the high end of the vapour pressure equations
- 1 × not run: water has no composition
- 1 × not run: no measured high pressure case
- 1 × not run: water only
- 1 × not run: units are those of T570
- 1 × not run: no consistency relation known for the viscosity of a mixture
- 1 × not run: no measured mixture near its dew point
- 1 × not run: units are those of T572
- 1 × not run: consistency of each method is in T547 to T553 and T565
- 1 × not run: a pure component has no pair; asserted beside VAL-TH-0504
- 1 × not run: the same fixture as VAL-TH-0522
- 1 × not run: the ideal limit is part of VAL-TH-0549
- 1 × not run: API-SRK is not in the engine (D405): the variant has no modes of its own
- 1 × not run: modified SRK is not in the engine (D405): the variant has no modes of its own
- 1 × not run: code of the user stays in Python (D133)
- 1 × not run: no open table of published coefficients in this form
- 1 × not run: a dependence on pressure other than 1/P is not offered
- 1 × not run: a table over pressure is not offered
- 1 × not run: the same fixture as VAL-TH-0737
- 1 × not run: named sets that a user can switch between are not offered: a set belongs to a method of the flowsheet or of a unit
- 1 × not run: estimated and user values are tested once, in T617
- 1 × not run: no further limit of the input
- 1 × not run: the button that takes the constants over does not exist
- 1 × not run: no second set of certified values for a temperature equation found
- 1 × not run: a temperature above every equation is not reported
- 1 × not run: viscosity of water with alcohols is T1272
- 1 × not run: no openly readable table of measured conductivities of liquid mixtures found
- 1 × not run: no measured gas mixture other than air found in an open source
- 1 × not run: no second measured mixture in an open source found
- 1 × not run: no measured hydrocarbon mixture in an open source found
- 1 × not run: the repeated reference is linked in T575 and T576
- 1 × not run: T377 has not added other pairs yet
- 1 × not run: the calculated solubilities are linked in T643
- 1 × not run: T378 has not added other solutes yet
- 1 × not run: the gaps are part of the two cases
- 1 × not run: no measured letdown with all inputs found
- 1 × not run: the letdowns start 0.5 K below the bubble point
- 1 × not run: the end of two phases is tested at the cricondentherm and the cricondenbar
- 1 × not run: no measured quality lines found
- 1 × not run: one liquid; nothing to balance
- 1 × not run: the vapour pressure is compared with IAPWS-95 in the pressure case
- 1 × not run: methane only, T355
- 1 × not run: a boundary has no balance
- 1 × not run: given recoveries need no measurement
- 1 × not run: recoveries are the only specification
- 1 × not run: duties with a mostly vapour distillate, T1292
- 1 × not run: no published column with several feeds and all inputs found
- 1 × not run: no published column with side draws and all inputs found
- 1 × not run: no published pumparound with all inputs found
- 1 × not run: no measured circulation with all inputs found
- 1 × not run: the found reflux is given back in the second and third case
- 1 × not run: component balances are part of the second and third case
- 1 × not run: measured weeping waits for T391
- 1 × not run: measured pressure drops wait for T393
- 1 × not run: balances are part of the first case
- 1 × not run: no measured column with several feeds and all inputs found
- 1 × not run: no published reboiled absorber with all inputs found
- 1 × not run: no measured sieve tray with all inputs found
- 1 × not run: no measured efficiency with all inputs found
- 1 × not run: no measured ternary column with tabulated data found
- 1 × not run: no published reactive column with complete data found
- 1 × not run: stages with two liquids are not calculated, T1290
- 1 × not run: the conversion is given, so the outlet composition does not depend on temperature or pressure
- 1 × not run: the conversion is given; the model has no volume
- 1 × not run: no published yields with a complete feed and product analysis were found
- 1 × not run: the yields are given and do not depend on temperature or pressure
- 1 × not run: the model has no volume
- 1 × not run: the Arrhenius law is the same code as in the tubular reactor, T743
- 1 × not run: covered by the isothermal cases of T738; the energy balance has no other dependence on volume
- 1 × not run: invalid stoichiometry is the check of T734
- 1 × not run: a rate constant has no balance
- 1 × not run: a rate constant has no volume
- 1 × not run: the volume follows from the charge at constant pressure
- 1 × not run: temperature acts through the viscosity that the user gives
- 1 × not run: one power, no balance
- 1 × not run: no published example that can be opened gives every input
- 1 × not run: an activity has no balance
- 1 × not run: the height acts through the catalyst mass, checked in the first case
- 1 × not run: the model is isothermal; temperature acts through constants that the user gives
- 1 × not run: the length acts through the three transfer numbers, checked in the first case
- 1 × not run: the temperature acts through the decay rate, T750
- 1 × not run: one gain, no balance
- 1 × not run: a record of constants has no balance
- 1 × not run: a record has no balance
- 1 × not run: radial gradients and dispersion are outside the model
- 1 × not run: catalyst in bubbles and clouds, slugging and entrainment are outside the model
- 1 × not run: no further mode of the unit
- 1 × not run: wetting and transfer coefficients are given by the user; the bed is isothermal
- 1 × not run: one reaction of the form k C_A C_B, no resistance on the gas side
- 1 × not run: one reaction with film and pores; the pellet has the temperature of the fluid
- 1 × not run: temperature acts through the rate constants, T763
- 1 × not run: a batch of constant volume
- 1 × not run: irreversible steps of power law only; a reverse step is written as a reaction of its own
- 1 × not run: same fixtures as T756
- 1 × not run: same fixtures as T757
- 1 × not run: one activity for the whole bed; decay by poison in the feed that moves along the bed is outside the model
- 1 × not run: no published Bell–Delaware example with every clearance and property was found that can be opened
- 1 × not run: screening of one phase only; two-phase flow is outside the model
- 1 × not run: no published rating of a chevron plate pack with every input was found that can be opened
- 1 × not run: the open records are single experiments, not a table over geometry
- 1 × not run: the records are for liquid water only
- 1 × not run: no second open record that can be compared
- 1 × not run: more than three streams on a side are not supported
- 1 × not run: condensation between plates: no source with its equations
- 1 × not run: two-phase friction between plates is an estimate without a source
- 1 × not run: phase change between plates is refused in the flowsheet (T421)
- 1 × not run: the flowsheet gives no vibration result
- 1 × not run: no measured cooler with its bundle and weather was found
- 1 × not run: no recirculation inside the kettle in the model
- 1 × not run: no published circulation rate with complete data; no critical flux in vertical tubes
- 1 × not run: no published forced-circulation case with complete data
- 1 × not run: no method for condensation with inert gas or in enhanced tubes
- 1 × not run: critical flux inside tubes is not modelled
- 1 × not run: no radiant and convection sections, no dissociation
- 1 × not run: crystallising and vapour recompression are not modelled
- 1 × not run: both open records are at one operating point
- 1 × not run: no third open record with the geometry was found
- 1 × not run: the balance is that of T811
- 1 × not run: stages are the machine of T811
- 1 × not run: the drop has one sign here; signed drops are in T835
- 1 × not run: measured pressure drops come with T532
- 1 × not run: the independent solver of the second case is the check of the numbers
- 1 × not run: one cost, no balance
- 1 × not run: the best size is searched in one schedule
- 1 × not run: the pressure drop is that of T815
- 1 × not run: a list of sizes, no iteration
- 1 × not run: the laws have no limit of their own; measured pumps come with T531
- 1 × not run: one coefficient, no balance
- 1 × not run: one size, no balance
- 1 × not run: limits are those of the cost correlations
- 1 × not run: no published system with every input was found
- 1 × not run: one example with every input is known
- 1 × not run: the areas are results of the first case
- 1 × not run: the balance is inside the equations of the source
- 1 × not run: no measured limit in the source
- 1 × not run: a table has no flow
- 1 × not run: one sourced map is in the catalogue; more come with T470
- 1 × not run: the map has two speeds
- 1 × not run: one illustrative curve is in the catalogue; more come with T469
- 1 × not run: one speed in the source
- 1 × not run: no published gas network with complete data was found
- 1 × not run: no published or measured two-phase network was found; pipes are measured in T532
- 1 × not run: equipment other than pipes and pumps has one direction
- 1 × not run: loops need the pressure network of the Analysis view; the header has one temperature and one-way lines
- 1 × not run: no published header with complete data was found
- 1 × not run: curves are those of water, without a correction for viscosity
- 1 × not run: measured machines come with T531
- 1 × not run: the closed solution of the first case is the reference
- 1 × not run: the correlation gives flows, no energy balance
- 1 × not run: no second open source with every input was found
- 1 × not run: relief orifices belong to T159E
- 1 × not run: one published example with every input is linked
- 1 × not run: flashing mixtures are an estimate outside the standard
- 1 × not run: mixtures that flash are outside the standard
- 1 × not run: same fixture as T832
- 1 × not run: same fixture as T831
- 1 × not run: the published stream table is compared in validation/dme-unit-200.case.json, which another suite counts
- 1 × not run: the gaps are recorded in that case
- 1 × not run: no second published case
- 1 × not run: the template is a plausibility case, not a published operating point
- 1 × not run: not an independent validation, as the title says; T941 is
- 1 × not run: no reference values, so no gaps to record
- 1 × not run: no further known deviation of a plant of this kind
- 1 × not run: no published plant with several coupled recycles and every input was found
- 1 × not run: dynamic plants are covered by T864 to T884
- 1 × not run: no published plant with several coupled recycles and every input was found; the exact balances of VAL-PL-0088 stand in its place
- 1 × not run: no value lies outside its tolerance
- 1 × not run: no second published plant with every input
- 1 × not run: a mixer has no input of its own; open ports are tested with T953
- 1 × not run: one multiplication; there is nothing to repeat
- 1 × not run: a size limit does not exist; the largest system tried is in VAL-ST-0078
- 1 × not run: a derivative has no balance of its own
- 1 × not run: covered by the 2,000 variables of VAL-ST-0083
- 1 × not run: no published path of a flowsheet homotopy was found; the end point is checked in VAL-ST-0095
- 1 × not run: counting inputs has no balance
- 1 × not run: no published count for the same flowsheets
- 1 × not run: no published plant with every measurement and its error was found
- 1 × not run: no independent reference for a diagnosis
- 1 × not run: the balances belong to the flowsheet and are checked in its own suites
- 1 × not run: the bounds of a sweep are the values that the user gives
- 1 × not run: the balance of each row is part of VAL-ST-0129
- 1 × not run: the order of the rows is part of VAL-ST-0129
- 1 × not run: a front has no balance; every point is a solved flowsheet
- 1 × not run: parallel runs change no balance
- 1 × not run: the same engine runs once; there is nothing to repeat
- 1 × not run: VAL-ST-0177 compares the two
- 1 × not run: independent safety review of the tool and its limits: open
- 1 × not run: ratios of given flows; there is nothing to repeat
- 1 × not run: the solved results are only read
- 1 × not run: the phases of a flash are not opened; see D453
- 1 × not run: covered by the first invalid case
- 1 × not run: columns and reactors use moved inlets; see D453
- 1 × not run: covered by the absent component
- 1 × not run: no mode is missing; the units themselves are not opened yet (T511)
- 1 × not run: columns with two liquids are T1290
- 1 × not run: mixtures of hydrogen, nitrogen and ammonia below 100 K are T1070
- 1 × not run: critical points are covered by the envelope tests
- 1 × not run: columns with several steady states and tanks with several reactions are not searched (T1230)
