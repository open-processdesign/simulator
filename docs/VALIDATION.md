# Validation

Every engine model is checked against an independent reference. The checks run on every pull
request (`engine/tests`); this page lists them. Acceptance criterion (ROADMAP M3):
|x_new − x_ref| / |x_ref| < ε, with ε per quantity below.

Status: model-level validation done for the demo units. Process-level validation (M3): the HDA
plant against the maintainer's CHEMCAD case, and two published CHEMCAD stream tables (cumene,
DME) — all below.

## Validation Center (T315)

The cases with an independent published reference are data files in [`validation/`](../validation/README.md). They are solved in the tests, summarised in each pull request, and can be run in the app under **Analysis → Validation Center**, which shows the current error of every value. The first 19 cases compare 313 values: measured vapour–liquid equilibria (seven data sets, up to five property methods each), the IAPWS-IF97 verification values, a water–gas shift correlation, three plants from CHEMCAD and Turton, and six textbook examples. 14 values lie outside their limits and are explained as known gaps:

- **Propane and n-butane, vapour composition (9 values).** The calculated pressures agree within 2.2 %. At 273.15 K the measured vapour is not consistent with the measured pressures of an almost ideal mixture, so the analysis is suspected and not the model.
- **HDA plant, streams 17 and 25 (2 values).** Dissolved hydrogen and methane, see below.
- **DME plant, streams 7 and 8 (3 values).** Estimated binary parameters, see below.

Ten later cases (T315C, 105 values) cover gas density and speed of sound with GERG-2008, smooth pipes, gas diffusion, melting curves, a cooling tower, a water target, vessel thickness and pump cost. 12 values lie outside their limits:

- **Smooth pipe (4 values).** The Prandtl–Colebrook equation is 2 to 4 % below the Princeton measurements above Re = 10⁶; the laminar point of the Oregon data lies 6 % above the exact solution.
- **Diffusion in helium (5 values).** Fuller's method for krypton, and for nitrogen at 77 K.
- **Carbon dioxide with methane (1 value).** Close to the critical region, where the density is very sensitive.
- **Naphthalene with 1,4-dichlorobenzene (1 value).** The melting curve assumes an ideal liquid.
- **Cooling tower (1 value).** The printed Merkel number looks like a misprint.

The tables below also list checks that are not in the Validation Center, such as balances and exact solutions. Numbers in them were noted when each check was written; the Validation Center shows today's.

## Thermodynamics

| Case | Reference | Quantity | ε | Test |
|---|---|---|---|---|
| Benzene–toluene flash, Ideal | Raoult + Antoine (Felder & Rousseau, Table B.4), Rachford–Rice | vapour fraction, y | 0.01, 0.003 abs. | `test_reference_adapter.py::test_ideal_flash_matches_raoult_hand_calculation` |
| Pure benzene, toluene, PR and SRK | NIST WebBook normal boiling points | T_b | 1.5 K | `test_pure_component_boiling_point` |
| Nitrogen in hexane, heptane, octane, benzene and toluene, 25 °C, PR and SRK | Battino, Rettich & Tominaga, J. Phys. Chem. Ref. Data 13 (1984) 563 | dissolved mole fraction | 35 % (up to 100 % off with k_ij = 0) | `test_cubic_kij.py::test_nitrogen_solubility_is_closer_than_with_zero` |
| Azeotropes of acetone–hexane, ethyl acetate–cyclohexane and 2-propanol–hexane, 1 atm, estimated NRTL, Wilson and UNIQUAC parameters | CRC and Lange's Handbook, as listed in Wikipedia, "Azeotrope tables" | temperature; mole fraction | 1.3 K; 0.05 | `test_activity_estimates.py::test_azeotropes_of_pairs_without_data` |
| Nitrogen in hexane, heptane, octane, benzene and toluene, 25 °C, estimated Henry's law constants | Battino, Rettich & Tominaga (1984) | dissolved mole fraction | 35 % | `test_henry.py::test_nitrogen_in_organic_solvents_is_estimated` |
| Methanol–water, NRTL, 1 atm | Experimental VLE (Perry's Handbook) at x = 0.1, 0.3, 0.5, 0.8 | T, y | 0.7 K, 0.02 | `test_nrtl.py::test_methanol_water_matches_experiment` |
| Ethanol–water, NRTL | Azeotrope 78.15 °C at x = 0.894 (CRC) | T, direction of y − x | 0.6 K | `test_ethanol_water_minimum_boiling_azeotrope` |
| Methanol–water, UNIQUAC, 1 atm | Same data; engine 87.49 / 77.94 / 73.01 / 67.60 °C vs 87.7 / 78.0 / 73.1 / 67.6 °C | T, y | 0.7 K, 0.02 | `test_uniquac.py::test_methanol_water_uniquac_matches_experiment` |
| Ethanol–water, UNIQUAC | Azeotrope 78.15 °C at x = 0.894 (CRC); engine 78.82 °C | T | 0.8 K | `test_ethanol_water_azeotrope_uniquac` |
| Water–gas shift K(T) | Moe (1962) correlation, 600–800 K | K | 6 % | `test_equilibrium_reactor.py` |

## Petroleum assay cuts

In the app, use **Analysis → Petroleum cuts**. Outside it, run `python -m opd_engine.assay assay.json` with the Reference dependencies installed.
The input has a `basis` of `TBP` or `ASTM_D86`, a `curve` of pairs of cumulative
liquid volume fraction and temperature in K, a list of `cut_boundaries` and
`specific_gravity` as a bulk value or one 60 °F value per cut. For example:

```json
{
  "basis": "TBP",
  "curve": [[0, 350], [0.5, 425], [1, 510]],
  "cut_boundaries": [0, 0.5, 1],
  "specific_gravity": [0.7, 0.8]
}
```

Copy the generated `components` into the flowsheet and the generated
`mole_fractions` into the feed stream's state. Use the reference PR or SRK package.
These components support separators, heaters, valves, mixers and splitters.

ASTM D86 uses the Daubert conversion in Riazi (2005), §3.2.2.2, with linear interpolation
only within the measured range. Each cut uses a volume-weighted mean of its TBP interval.
The physical property estimates use the Riazi–Daubert coefficients tabulated by
[Whitson (1983)](https://doi.org/10.2118/12233-PA), with Lee–Kesler acentric factors.
A paraffin-equivalent similarity variable supplies estimated gas heat capacity. These
are lumped pseudo-components and the correlation applies to cut averages of 310–730 K.

Tests reproduce the kerosene example in Riazi (2005), Table 3.8, and check an n-decane
property scale. Flash tests close individual cut balances for both cubic packages
and for an assay mixed with a database compound.

## Pressure equipment

The expander reports positive shaft power recovered from the isentropic enthalpy
drop and a specified efficiency. The polytropic compressor integrates
[the differential efficiency relation](https://doi.org/10.3390/en17133260) with
the selected property method. The multistage compressor uses equal pressure ratios
and isentropic stage efficiency. Intercooling is applied between stages and its duty
is reported as positive heat removed.

A horizontal pipe uses [Darcy–Weisbach friction](https://fluids.readthedocs.io/fluids.friction.html)
and `fluids.friction.friction_factor` at the inlet liquid density and viscosity.
It requires single-phase liquid and omits elevation and fitting losses. It flashes
the outlet at the resulting pressure and the inlet enthalpy.

Verification cases include ideal-gas nitrogen expansion and polytropic compression,
the intercooled stage energy balance, and a laminar water line compared with the
Hagen–Poiseuille equation.

## Flowsheet design studies

Import an OPD document with an optional `study` object and run it with the Reference
engine. Each variable has `kind` (`unit` or `stream`), `id`, and `field`. Inputs refer
to existing unit specifications or feed stream state quantities. Observed values
refer to calculated scalar unit or stream results.

- `sets` links inputs using `destination = source × factor + offset`. The factor
  defaults to one and the offset to zero. Both quantities use the same SI unit.
- `adjust` varies an existing input between `lower` and `upper` and matches an
  observed quantity to its `target`. One target uses a bracketed root search.
  Several targets use bounded least squares and must all meet the residual tolerance.
- `sensitivity` repeats the study at the requested input `values` and displays the
  quantities in `observe`. Failed points leave the other rows available.

For example, an Adjust that uses a heater's duty in W to match its outlet temperature
in K can be written as follows:

```json
{
  "study": {
    "adjust": [{
      "variable": {"kind": "unit", "id": "H-1", "field": "duty"},
      "observe": {"kind": "stream", "id": "S2", "field": "temperature"},
      "target": {"value": 325, "unit": "K"},
      "lower": 0,
      "upper": 1000000
    }]
  }
}
```

Each trial solves the complete sequential-modular flowsheet, including recycle loops.
The tests verify simultaneous pressure and temperature targets, Set ordering and
cycle detection, bound failures and sensitivity row isolation. Inputs are preserved
and the calculated adjustment and sensitivity table appear in Results.

## Heat integration

The Results page targets minimum hot and cold utility with the shifted-temperature
heat cascade of [Linnhoff and Flower (1978)](https://doi.org/10.1002/aic.690240411).
The input is the converged duty and two endpoint temperatures of each heater, cooler
or heat-exchanger side. Review the selected duties and exclude any external utility
streams. Duties with temperature trends opposite to their heat flow are omitted.

The endpoint model uses constant heat-capacity flow for a non-isothermal duty
and accounts for an isothermal duty at its single temperature. For exchangers that
mix sensible and latent heat in one duty, the composite curve is an approximation.
The tests cover a hand cascade at two temperature approaches, latent loads and
the enthalpy shift between composite curves.

## Ideal-gas Gibbs reactor

The Gibbs reactor minimizes ideal-gas Gibbs energy over the flowsheet's selected
species under non-negative flow and elemental balances. It requires a fixed outlet
temperature and the Ideal property method. It calculates the heat duty from
formation enthalpies and reports an error if the outlet contains liquid. The
formulation follows [Gordon and McBride, NASA RP-1311](https://ntrs.nasa.gov/citations/19950013764).

The tests compare one water–gas shift equilibrium and a simultaneous reforming and
shift equilibrium with the existing reaction-extent solver. They also check the
single-reaction heat duty and suppression of species containing elements absent from the feed.

## Group-contribution activity methods

| Case | Reference | Quantity | Tolerance | Test |
|---|---|---|---|---|
| Methanol–water, original and Dortmund UNIFAC, 1 atm | Experimental VLE (Perry's Handbook), same four compositions as NRTL | T, y | 0.7 K, 0.02 | `test_unifac.py::test_unifac_methanol_water_vle` |
| Ethanol–water, original and Dortmund UNIFAC | Azeotrope 78.15 °C at x = 0.894 (CRC); engine 78.15 and 78.25 °C | T | 0.6 K | `test_unifac.py::test_unifac_ethanol_water_azeotrope_temperature` |



## IAPWS-IF97 water and steam

`IAPWS97` uses the industrial [IAPWS R7-97](https://iapws.org/technical-guidance/release/IF97-Rev)
formulation from `chemicals`. It requires a single water component (CAS 7732-18-5).
The tests compare enthalpy, entropy, density and heat capacity to the IAPWS numerical
verification points in Regions 1, 2, 3 and 5. Region 3 density uses the IAPWS backward equations.
Saturation quality is exercised at 1 and 20 MPa, including P–H and P–S inversions.

The package covers T–P, T–quality, P–quality, P–H and P–S. A T–P state on the coexistence curve
returns saturated liquid. Specify quality to obtain saturated vapour or wet steam.
Columns and reactors require a mixture package. Geometry calculations still use the
existing transport-property correlations for viscosity and thermal conductivity.

The tools for lines, pumps, networks, tanks and relief devices take water and steam of this package (T1263, `test_if97_tools.py`):

| Check | Reference | Limit |
|---|---|---|
| Pressure drop of lines and networks | Darcy's law with IAPWS density and viscosity | 0.2 % at 25 °C, 1 % at 150 °C and for steam |
| NPSH of a pump, vapour pressure in a tank | IAPWS saturation pressure | 10⁻⁶ |
| Orifice for superheated steam, 5 to 80 bar | steam equation of API 520 Part 1 | 4 % (quick tool), 3 % (integrated nozzle) |
| Orifice for saturated steam, 5 to 40 bar | the same | 3 % |
| Latent heat in the fire case | Clausius–Clapeyron with IAPWS pressure and densities | 0.1 % |

Steam takes the discharge coefficient of a gas, 0.975, also when it becomes a little wet in the nozzle, as API 520 does. "Relief valve with its lines" and "Bursting disc" still refuse steam that would be wet at the pressure behind them: at 11 bar that is steam below about 380 °C. "Letting down a vessel", the compressor map, plate exchangers, air coolers and batch distillation do not take IF97.

## Pipe lines (T204, T206, T302, T303; `engine/tests/test_piping.py`, `test_pressure_equipment.py`)

| Check | Reference | Tolerance |
|---|---|---|
| NPS 2 and 6, schedule 40 | ASME B36.10M-2004 | 1 µm |
| 2-K and 3-K loss coefficients | Hooper (1981), Darby (2001) formulas by hand | exact |
| Water line, friction | Darcy–Weisbach with Swamee–Jain (1976) | 2 % |
| Static head | ρ g Δz | 1e-9 (tool), 0.3 % (unit, 25 °C water) |
| Laminar liquid pipe | Hagen–Poiseuille | 4 % |
| Ideal-gas line | isothermal line equation P₁² − P₂² = G²RTfL/(MD) | 0.2 % |
| Flashing line | constant enthalpy, falling pressure | 1e-6 J/mol |
| Two-phase segment | Beggs and Brill in `fluids` | exact |

Two-phase pressure drop was compared with 53 measurements in a small level pipe, see "Equipment against measurements"; the correlations differ by a factor of two. The flow regime was not checked.

## PC-SAFT and CPA (T188, `engine/tests/test_saft.py`)

| Check | Reference | Tolerance |
|---|---|---|
| Critical point of propane | feos (Gross & Sadowski 2001 parameters), 375.124 K | ±0.01 K |
| Pressure and fugacities are derivatives of the Helmholtz energy | central differences | relative 1e-6 |
| Departure enthalpy, entropy and fugacity agree | thermodynamic identities | relative 1e-6 to 1e-8 |
| Vapour pressure of water, 300–550 K | IAPWS-95 | relative 3 % |
| Density of liquid water at 25 °C | 997 kg/m³ | relative 4 % |
| Acetic acid vapour holds dimers (CPA) | boiling point 391 K; Z of the vapour | ±0.5 K; 0.55 < Z < 0.78 |
| Bubble points of pairs at 1 atm | Gmehling & Onken, Perry's | ±2.5 K, ±0.05 in y |
| Solvation by water (CPA) | same sources | ±4 K, ±0.11 in y |
| Water–hexane mutual solubility (CPA) | 2.5·10⁻⁶ and 4.8·10⁻⁴ mole fraction | relative 35 % |
| CO₂ and methane in water under pressure (CPA) | 0.0205 and 0.00136 mole fraction | relative 20 % and 10 % |
| CPA without bonds equals SRK | `thermo` SRK flash | relative 1e-6 |

Known gaps: with the published k_ij, PC-SAFT puts about four orders of magnitude too little hexane in water and no dimers in acetic acid vapour. The CPA cross-bonding volume was chosen on the mixtures of the test (D145).



## Pumps (T200, T201; `engine/tests/test_pumps.py`)

| Check | Reference | Tolerance |
|---|---|---|
| Curve passes through its points; a falling curve stays falling | Fritsch and Carlson (1980) | 1e-12 |
| Affinity laws for speed | Q ∝ n, H ∝ n² | 1e-12 |
| Operating point on a flat system at a data point | the data point | 1e-9 |
| Operating point with line friction | Darcy–Weisbach with Swamee–Jain by hand | 0.5 % |
| NPSH available | (P − P_vap)/(ρg) + z; water at 25 °C, P_vap ≈ 3.17 kPa | 1e-12 (formula), 1 % (P_vap) |



## Pipe networks and economic diameter (T205, T207; `engine/tests/test_networks.py`)

| Check | Reference | Tolerance |
|---|---|---|
| Two equal parallel pipes after one in series | equal split, losses add up to the pressure difference | 1e-8 |
| Five-node network with a loop, a fitting and elevations | independent solver: bisection on each pipe's loss and `fsolve` on the node balances | 1e-6 m of head |
| Continuity at every free node | demand | 1e-12 m³/s |
| Economic diameter, energy and capital of one size | formulas by hand, capital recovery factor | 1e-12 |

## Liquid–liquid and three-phase separation

The reference engine uses [thermo FlashVLN](https://thermo.readthedocs.io/thermo.flash.html#thermo.flash.FlashVLN)
with both liquid candidates in the stability search. The three-phase flash specifies
outlet temperature and pressure. The decanter defaults to feed conditions and reports
an error if vapour is stable. The light and heavy liquid outlets use density ordering,
and a single liquid goes to the heavy outlet. Either unit reports its calculated heat duty.

At 298.15 K, the [IUPAC–NIST 1-butanol/water tie line](https://srdata.nist.gov/solubility/sol_detail.aspx?sysID=69_221)
has 1-butanol mole fractions of 0.0191 and 0.488. NRTL parameters regressed to that point
reproduce both endpoints and the lever-rule flow split. This is a regression check
at one temperature. The original UNIFAC returned one liquid and Dortmund predicted
0.0292 and 0.6445 in a separate check of this system. Verify the selected parameter
set for mixtures in which liquid–liquid equilibrium matters.

The synthetic UNIFAC 1-butanol/water/ethanol example at 361 K and 86.25 kPa exercises
all three outlets and checks closure for every component.

## Units

| Unit | Reference | Quantity | ε | Test |
|---|---|---|---|---|
| Pump | ṁΔP/(ρη), ρ(water, 298 K) from NIST | power | 2 % | `test_units_t09.py::test_pump_power…` |
| Compressor | Ideal-gas isentropic relation, N2, γ = 1.4 | outlet T, power | 2 K, 2 % | `test_compressor_matches…` |
| Heat exchanger | Duty from both sides; LMTD and UA definitions | duty, LMTD | 1e-6 rel. | `test_heat_exchanger…` |
| HX zones, isothermal condensing side | Classic LMTD is exact for a constant hot temperature | UA | 0.5 % | `test_heat_exchanger_zones.py::test_isothermal_condensing_side_matches_lmtd` |
| HX zones, desuperheat–condense–subcool | Grid independence (1 zone + phase boundaries vs 100 zones) | UA | 0.2 % | `test_phase_change_zoned_ua_is_grid_independent…` |
| HX, co-current | ε–NTU relation for parallel flow (Kays and London), nitrogen on both sides | effectiveness at NTU 0.5, 1.5, 4 | 0.003 abs. | `test_heat_exchanger_co_current.py` |
| Packing, mass transfer | Onda et al. (1968) for SO₂, air and water on 38 mm saddles, by hand | wetted area, k_L, k_G | 0.1 % | `test_mass_transfer.py::test_onda` |
| Packing, distillation | Rejl et al. (2006): methanol–ethanol, 25 mm Pall rings, HETP 0.39–0.47 m | HETP | calculated value is 40–60 % of the measured one | `test_mass_transfer.py::test_distillation_is_optimistic` |
| Rate-based packed column | HETP from transfer units over the same heights (independent calculation); component balance at every height; halving the segments | product mole fractions | 0.002; 2e-5; error falls by 4 | `test_rate_column.py` |
| Dynamic flowsheet | Exact first-order lags, one and two in series; steady solution of the changed HDA loop | outlet flow; recycle flow and temperature | 1e-9 and 1e-3; 2e-4 | `test_dynamics.py` |
| Membrane, well mixed | Geankoplis, example 13.4-1 (oxygen from air, stage cut 0.2) | y, x; area | 5e-4; 0.5 % | `test_separation.py::test_mixed_module_matches_geankoplis` |
| Adsorber, linear isotherm | Exact solution of Anzelius for N = 2, 20 and 150 | c/c₀ at the outlet | 0.002 abs. | `test_separation.py::test_linear_isotherm_matches_the_exact_solution` |
| Crystalliser, filter, dryer | Geankoplis, examples 12.11-1, 14.2-2 and 9.6-3 | crystals; time; wet bulb and rate | 0.2 %; 1 %; 0.3 K and 1 % | `test_solids.py` |
| HX internal pinch | Hand balance at the steam dew point, ideal-gas cp of steam and N2 (NIST Shomate) | minimum approach | 0.3 K | `test_internal_pinch_at_dew_point_matches_hand_balance` |
| HX rating with phase change | Rated UA reproduces the design duty | duty | 1e-6 rel. | `test_rating_reproduces_phase_change_design` |
| Shell-and-tube, tube side | Hand calculation, Dittus–Boelter + OU friction/return-loss model, NIST water at 300 K | v, Re, h_t, ΔP_t | 0.5 %, 1 %, 3 %, 1 % | `test_shell_and_tube.py::test_tube_side…` |
| Shell-and-tube, shell side | Hand calculation, Kern (1950) D_e, h_s and ΔP_s, NIST water at 300 K | v, Re, h_s, ΔP_s | 0.5 %, 1 %, 3 %, 1 % | `test_shell_side…` |
| F correction (1–2N) | Bowman et al. (1940): R = 1, P = 0.5 → 0.802; reciprocity F(R,P) = F(1/R, PR) | F | 5e-4 | `test_f_correction_reference_values` |
| Geometry rating | U·A·F equals the zoned UA; design check at the rated outlet gives zero over-design | UA, over-design | 1e-5 | `test_rating_from_geometry…` |
| Conversion reactor | ΔHr° of toluene HDA from formation enthalpies (≈ −42 kJ/mol) | duty | 2 % | `test_conversion_reactor…` |
| Shortcut column | Closed-form binary Fenske and Underwood | N_min, R_min | 1e-9, 1e-4 rel. | `test_shortcut_column_binary…` |
| Shortcut column options | Condenser temperature (two-phase distillate, component balances), pressure drop (bottoms at P + ΔP), absent components | balances, P | 1e-9 rel. | `test_column_options.py` |
| Rigorous column | MESH equations on every stage; FUG design | residuals; recovery, x_D, Q_c | 1e-6; 0.03, 0.02, 5 % | `test_distillation_column.py` |
| Rigorous partial condenser | Benzene–toluene stage and full-column balances | distillate composition and phase, component and energy residuals | 1e-5 mol/s; 0.1 W | `test_partial_condenser_balances_vapour_distillate_and_liquid_reflux` |
| Rigorous column with three feeds | Benzene–toluene, two liquid and one vapour feed on different stages, both condenser types | stage and whole-column component and energy residuals | 1e-5 mol/s; 0.1 W | `test_column_balances_three_distinct_feeds` |
| Rigorous column with side draws | Benzene–toluene with liquid and vapour withdrawals from different stages | stage and whole-column component and energy residuals | 1e-5 mol/s; 0.1 W | `test_column_with_liquid_and_vapour_side_draws_closes_material_and_energy_balances` |
| Rigorous column pumparound | Benzene–toluene liquid draw cooled by 12 kW and returned to a different interior stage | return flow, component rates, overall energy balance | 5e-5 mol/s; 2 W | `test_column_pumparound_closes_the_cooler_recycle` |
| Rigorous column reboiler | Kettle and well-mixed thermosiphon equilibrium at the same column conditions | matching products and duty, circulation from boilup / outlet vapour fraction | numerical equality | `test_thermosiphon_reboiler_reports_circulation_from_boilup_and_vapor_fraction` |
| Rigorous column design target | Recover a known benzene–toluene design from its distillate purity or bottoms recovery | target fraction, adjusted input, unreachable target error | 1e-6 fraction; 1e-5 adjusted input | `test_column_solves_for_product_purity_or_recovery` |
| CSTR / PFR | First-order X = kτ/(1+kτ), X = 1 − e^(−kτ); second-order CSTR | conversion | 1e-6 rel. | `test_kinetic_reactors.py` |
| Adiabatic PFR | Same outlet T as an adiabatic conversion reactor at equal conversion | T | 1e-3 K | `test_adiabatic_pfr…` |
| Equilibrium reactor | K condition, element balances, Le Chatelier | composition | 1e-7 rel. | `test_equilibrium_reactor.py` |
| Liquid equilibrium, ideal A ⇌ B | x_B/x_A = K_a; formation route K_a = K_ig·Psat_A/Psat_B | ratio | 1e-6 rel. | `test_liquid_equilibrium.py::test_ideal_isomerisation…` |
| MTBE K_a(T) from formation data | ln K = 4703/T − 10.3 (Izquierdo et al., via Badia et al. 2016); ΔrH° = −37 ± 10 kJ/mol | ln K, ΔrH° | 0.45, 10 kJ/mol | `test_mtbe_k_from_formation_data_vs_literature` |
| MTBE, NRTL liquid | Π(x γ)^ν = K_a with γ from the model | K_a | 1e-6 rel. | `test_nrtl_outlet_satisfies_activity_mass_action` |
| Recycle loops | Analytic R = rF/(1 − r); once-through duties | flows, duties | 1e-6 rel. | `test_recycle.py` |

## Literature cases (published CHEMCAD stream tables)

### Cumene, Unit 800 — Turton (WVU), SRK

Source: R. Turton, *Cumene Production – Change in Reactor Conditions*, Appendix 1 (Table 1 and
equipment summary), <https://richardturton.faculty.wvu.edu/files/d/3bcf319c-2670-4fae-926f-04045aa5f217/cumene2.pdf>.
Example `cumene-unit-800-validation`: Stream 6 → E-801 → H-801 → R-801 (conversions from the
Stream 7 → 8 extents) → E-802 → V-802. Test: `test_literature_cases.py`.

The isolated cooled R-801 comparison under D972 gives 86.87% conversion
with variable gas properties and 87.80% at the packed-bed entry point, against
91.79% published. Both calculations miss the conversion, p-DIPB and outlet
temperature limits and meet the cumene and heat-removal limits. The IF97
condenser cooling-water checks differ by 2.00% and 0.15% at a 7% limit.
See the [source audit, comparisons and replay](../validation/T1525.md#d972-comparison).

| Quantity | Published | Engine (SRK) | Deviation | ε |
|---|---|---|---|---|
| E-801 duty | 12,800 MJ/h | 12,929 MJ/h | +1.0 % | 4 % |
| H-801 duty | 6,334 MJ/h | 6,494 MJ/h | +2.5 % | 4 % |
| R-801 heat removal | 9,840 MJ/h | 9,722 MJ/h | −1.2 % | 4 % |
| E-802 duty | 16,257 MJ/h | 16,737 MJ/h | +3.0 % | 4 % |
| V-802 vapour (Stream 9) | 19.89 kmol/h | 20.01 kmol/h | +0.6 % | 3 % |
| Stream 9 propylene / propane / benzene / cumene | 5.97 / 5.27 / 7.88 / 0.77 | 5.99 / 5.27 / 7.93 / 0.82 | ≤ 0.05 kmol/h | 0.1 kmol/h |
| Stream 10 benzene / cumene / p-DIPB | 101.08 / 93.62 / 2.79 | 101.10 / 93.57 / 2.79 | ≤ 0.1 % | 0.5 % |

### Dimethyl ether, Unit 200 — Turton (WVU)

Source: R. Turton, *Production of Dimethyl Ether*, stream tables (original: NRTL K-values, SRK
enthalpies), <https://richardturton.faculty.wvu.edu/files/d/7cd9840b-ef1f-4995-9ebe-7d654abf91ea/dimethyl_ether.pdf>.
Example `dme-unit-200-validation` (NRTL). Test: `test_literature_cases.py`.

| Quantity | Published | Engine | Deviation | ε |
|---|---|---|---|---|
| R-101 adiabatic outlet T (80 % conversion) | 365.65 °C | 368.26 °C (PR) | +2.6 K | 3 K |
| Same with NRTL (ideal-gas vapour enthalpy) | 365.65 °C | 376.0 °C | +10.4 K | not tested — use an EOS for gas-phase reactors |
| Stream 11 (let-down to 6.91 atm) | 138.82 °C, VF 0.046 | 138.93 °C, VF 0.025 | +0.1 K | 0.3 K, 0.03 |
| Stream 14 (let-down to 1.09 atm) | 80.93 °C, VF 0.14 | 80.66 °C, VF 0.10 | −0.3 K | 0.5 K, 0.05 |
| Stream 7 VF (135.19 °C, 14.9 atm) | 0.50 | 0.55 | +0.05 | **known gap** |
| Stream 8 (let-down to 10.26 atm) | 125.56 °C, VF 0.53 | 123.0 °C, VF 0.57 | −2.6 K | **known gap** |

Known gap: the ChemSep NRTL table shipped with `thermo` has no DME–methanol and DME–water
pairs, so the engine estimates them from UNIFAC (D121). That reduced the earlier deviation of
the ideal assumption, but streams 7–8 contain 39 % DME and their phase split is still off; enter
fitted NRTL parameters for these pairs on the Thermodynamics page to close it.

### HDA plant — maintainer's CHEMCAD 8.1 case (SRK)

Source: stream table "CHEMCAD-SON (1)" of the maintainer's KMM4125 design project (CHEMCAD 8.1.0,
exported 2026-11-26), stored as `engine/tests/data/hda_chemcad_case.json`. Example
`hda-chemcad-validation` rebuilds the flowsheet with CHEMCAD's stream and equipment numbers:
feed compressor and pump, two mixers, fired heater, one isothermal reactor at 620 °C with two
reactions (75 % toluene conversion, then 2 % of the benzene to biphenyl — CHEMCAD models this as
two stoichiometric reactors in series, units 6 and 7), cooler, flash at 38 °C / 31.8 bar, 15 % purge,
recycle compressor, let-down valve, flash at 2 bar, benzene column (top 2.0 bar, bottom 2.1 bar,
condenser at 50 °C with a drum for the off-gas, stream 25) and toluene column, recycle pump.

Specifications come from the stream table (T, P, purge fraction, key recoveries) and the
maintainer's screen recording of the CHEMCAD dialogs (reactor conversions and stoichiometry,
efficiencies 0.75, benzene column: partial condenser, 25 stages, feed on stage 12, top 2 bar,
column ΔP 0.1 bar). Columns are FUG shortcuts,
so CHEMCAD's column duties (not in the table) are not compared. Duties below are CHEMCAD stream
enthalpy differences (heat-of-formation basis, like the engine's reactor balance). Property
method: SRK. With PR the engine gives 0.6 % more recycle gas, 10 % more benzene in it and 25 %
less methane dissolved in the 38 °C / 31.8 bar liquid, so the CHEMCAD case was most likely run
with SRK. Both recycles converge
(Wegstein, from rounded start estimates). Test: `test_hda_chemcad.py`.

| Quantity | CHEMCAD | Engine | Deviation | ε |
|---|---|---|---|---|
| Reactor feed, Stream 6 | 421.70 kmol/h, 89.60 °C, VF 0.9181 | 421.75 kmol/h, 89.56 °C, VF 0.9182 | +0.01 %, −0.04 K | 0.5 %, 0.3 K, 0.003 |
| Gas recycle, Stream 15 | 324.06 kmol/h | 324.11 kmol/h | +0.02 % | 0.5 % |
| Toluene recycle, Stream 24 | 9.480 kmol/h, 138.29 °C | 9.480 kmol/h, 138.26 °C | 0.00 %, −0.03 K | 0.5 %, 0.2 K |
| Purge (fuel gas), Stream 14 | 57.19 kmol/h | 57.20 kmol/h | +0.02 % | 0.5 % |
| HP flash liquid, Stream 11 | 40.446 kmol/h | 40.437 kmol/h | −0.02 % | 0.5 % |
| Let-down to 2 bar, Stream 16 | 37.43 °C, VF 0.0512 | 37.44 °C, VF 0.0510 | +0.01 K, 0.000 | 0.2 K, 0.003 |
| Benzene product, Stream 20 | 28.493 kmol/h, x_B 0.9942 | 28.493 kmol/h, x_B 0.9941 | 0.00 % | 0.5 %, 5e-4 |
| Biphenyl, Stream 22 | 0.320 kmol/h, 290.79 °C | 0.320 kmol/h, 290.78 °C | 0.0 % | 0.5 %, 0.2 K |
| Column 15 bottoms, Stream 21 | 139.95 °C | 139.90 °C | −0.05 K | 0.2 K |
| Column 16 distillate, Stream 23 | 136.54 °C | 136.50 °C | −0.04 K | 0.2 K |
| H2 compressor outlet, Stream 2 | 654.01 °C | 652.97 °C | −1.0 K | 2 K |
| Fired heater E-5 duty | 3818 kW | 3821 kW | +0.1 % | 1 % |
| Reactor R-6 heat removed (CHEMCAD units 6 + 7) | 407.4 kW | 403.1 kW | −1.0 % | 1 % |
| Cooler E-8 duty | 4060 kW | 4063 kW | +0.1 % | 1 % |
| H2 compressor K-2 power (dialog: 419.638 hp) | 312.9 kW | 312.6 kW | −0.09 % | 1 % |
| Recycle compressor K-11 power (dialog: 2.59608 hp) | 1.936 kW | 1.935 kW | −0.03 % | 1 % |
| Pumps P-1 / P-17 power | 3.64 / 1.29 kW | 3.64 / 1.29 kW | +0.15 / −0.20 % | 1 % |
| Light ends, Stream 17 | 2.077 kmol/h | 2.070 kmol/h | −0.4 % | 2 % |
| Column off-gas, Stream 25 | 0.0760 kmol/h | 0.0747 kmol/h | −1.7 % | 2 % |

Streams 17 and 25 carry the hydrogen and methane dissolved in the liquid (2 and 0.08 kmol/h), so they depend on the k_ij. CHEMCAD's are not printed. The file has zero for all pairs except hydrogen with benzene, which is fitted to measurements, and with toluene, an estimate of E-PPR78 (next section, D793).

### CHEMCAD, DWSIM and the engine against measurements (T537; `engine/tests/test_programs.py`)

Agreement of two programs does not say who is right. Where measurements exist at the conditions of a recorded result, all are held against them.

| Compared with | CHEMCAD 8.1 | Engine, its own k_ij |
|---|---|---|
| Hydrogen dissolved in benzene and toluene, 38 °C, 31.8 bar (Henry's constants from IUPAC and ThermoML) | +7 % | +10 % |
| Methane, the same drum | +35 % | −6 % |
| Methane, drums at 2 bar, 38 and 50 °C | +39 %, +35 % | −3 %, −4 % |

CHEMCAD's stream table is met with k_ij = 0 for methane and with the engine's own k_ij for hydrogen with benzene (measured) and toluene (estimated): 104 of 110 component flows within 2 % (84 with zero for hydrogen too), the largest difference 7 % instead of 72 %. So in this design about a third more methane leaves with the liquid than measurements say. The example keeps CHEMCAD's values, because it exists to be compared; delete the rows of methane on the *Thermodynamics* page for the measured ones. The effect of 31.8 bar on the liquid, a few per cent, is not counted. The k_ij of methane with benzene is fitted to measurements; that with toluene, a quarter of the liquid, comes from ChemSep, and so does the Henry's constant used for it.

| Compared with | DWSIM 10.3.0, its parameters from ChemSep | Engine |
|---|---|---|
| Methanol and water, NRTL, four points at 1 atm (DECHEMA) | T within 0.4 K, y within 0.004 | T within 0.5 K, y within 0.013 |
| Benzene and toluene, Peng–Robinson, four points at 1 atm | T within 0.13 K, y within 0.004 | T within 0.2 K, y within 0.005 |

DWSIM's parameters are used in the engine here; `test_val_plants.py` shows that the engine then gives what DWSIM printed. They are a little closer to these eight points than the engine's own, which come from many articles.

**Open.** New results of CHEMCAD need a person with a licence; `validation/programs/README.md` says how to add a table. Without them only the HDA plant and published tables (cumene, dimethyl ether, a depropanizer, membranes) are compared.

### HDA plant template — sanity against Turton et al., ch. 1

Example `hda-benzene-plant-template` (PR; two recycles, adiabatic R-101 at 75 % per pass, FUG
column). Its specifications are illustrative, so this is a plausibility check, not a validation;
the validated HDA case is `hda-chemcad-validation` (above). Turton values as quoted from
Table 1.5 in course material. Tested: atom balances close (1e-5) and the per-pass conversion.

| Quantity | Turton (Table 1.5) | Template |
|---|---|---|
| Reactor inlet toluene (Stream 6) | 144.0 kmol/h | 143.5 kmol/h |
| Reactor outlet T (Stream 9) | 654 °C | 659.8 °C |
| Reactor outlet benzene / toluene | 116.0 / 36.0 kmol/h | 116.9 / 35.9 kmol/h |
| Fuel gas | 304 kmol/h | 307 kmol/h |

## Browser engine

All examples are solved in Pyodide (`web/src/engine/engine.spike.test.ts`) and give the same
numbers as native CPython (flash-drum S2 x_benzene 0.6211 in both).

## Next (M3)

1. Done: HDA vs. the maintainer's CHEMCAD case (`hda-chemcad-validation`, above). The columns stay FUG shortcut columns: the benzene column's *Specifications* tab and the toluene column's settings are not available, so rigorous column duties are not compared (QUESTIONS Q9, closed).
2. Done: cumene (Unit 800) and DME (Unit 200) from Turton's published CHEMCAD tables (above).
3. Record agreed ε values here and keep them as test tolerances.

## DWSIM shadow comparison baseline

DWSIM MCP 10.3.0 and the OPD `reference` engine solved these PR cases on a GitHub Actions runner (D039–D040):

| Case | Observed difference |
|---|---|
| Mixer → pump → splitter | Relative temperature difference up to 1.5e-5; pump power 0.15% |
| Heater → valve → flash | Heater duty 0.3%; vapour flow 11% near the bubble point (vapour fractions 0.111 and 0.100, respectively) |
| Flash drum example | Vapour flow 2.8%; benzene vapour and liquid mole fractions 0.4% and 0.7%, respectively |

These observations are a baseline for T92. Before switching any unit's engine, establish acceptance limits per quantity using independent reference data. For flash comparisons, include both a near-bubble-point case and a case farther from the phase boundary. Report an absolute vapour-fraction difference alongside the relative vapour-flow difference.

The `dwsim-smoke` workflow runs `engine/scripts/dwsim_shadow.py`. It fails when either engine fails to solve a case.

### Methanol–water flash by property package

One binary PT flash, 50/50 molar feed at 356 K and 101.325 kPa, was solved on DWSIM 10.3.0 and OPD's reference engine. Both engines produced two phases and passed the molar-flow balance in each run.

| Package | DWSIM vapour flow (mol/s) | Reference vapour flow (mol/s) | Relative difference |
|---|---:|---:|---:|
| IDEAL | 5.3492 | 5.3975 | 0.90% |
| NRTL | 8.6169 | 8.6236 | 0.078% |
| UNIQUAC | 2.9816 | 8.6356 | 65.5% |

The reference engine's UNIQUAC reproduces experimental methanol–water VLE at 1 atm (`engine/tests/test_uniquac.py`). DWSIM 10.3.0 ships conflicting ordered entries in [`uniquac.dat`](https://github.com/DanWBR/dwsim10/blob/3bcb25bf2fc798619b4e7510aaa62026098c6287/engine/DWSIM.Thermodynamics/Assets/uniquac.dat#L43): methanol → water uses the Kojima–Kato pair (−337.1298, 549.2958 cal/mol), while the [water → methanol entry](https://github.com/DanWBR/dwsim10/blob/3bcb25bf2fc798619b4e7510aaa62026098c6287/engine/DWSIM.Thermodynamics/Assets/uniquac.dat#L368) uses (−6.359072, −1.192326 cal/mol). For each ordered pair, the [activity model](https://github.com/DanWBR/dwsim10/blob/3bcb25bf2fc798619b4e7510aaa62026098c6287/engine/DWSIM.Thermodynamics/PropertyPackages/Models/UNIQUAC.vb#L350-L395) prefers the direct entry and swaps the other entry's coefficients only when the direct entry is absent. As a result, the two residual sums use different interaction factors for the same direction.

At 356 K and 101,325 Pa, a separate binary modified-Raoult calculation using the published DWSIM r/q values (methanol 1.43/1.43 and water 0.92/1.4) and the reference saturation pressures (200,264 Pa and 53,158 Pa) gives:

| Interaction factors | Liquid methanol mole fraction | Vapour methanol mole fraction | Vapour flow (mol/s) |
|---|---:|---:|---:|
| Consistent Kojima–Kato pair | 0.1731 | 0.5514 | 8.6403 |
| Both DWSIM entries, selected by direction | 0.3972 | 0.7346 | 3.0472 |
| Consistent alternate pair | 0.2097 | 0.5723 | 8.0059 |

For reproduction, use `tau = exp(-A/(1.98721 T))` for each stored coefficient. In the UNIQUAC residual term, form each component's column sum from its ordered record's second coefficient and its cross term from its first coefficient. Solve `sum(x_i gamma_i Psat_i / P) = 1` for the liquid composition and use the binary lever rule with the equimolar 10 mol/s feed. For the consistent cases, use the same parameter pair in both directions with the coefficients exchanged in the reversed order. The mixed records explain most of the 5.65 mol/s gap. The calculation uses reference vapour pressures and the original DWSIM result as its comparison point.

The pinned MCP server [exposes package selection](https://github.com/DanWBR/dwsim10/blob/3bcb25bf2fc798619b4e7510aaa62026098c6287/tools/DWSIM.MCPServer/Tools/Thermo/ThermoTools.cs#L52-L72). A verified image with consistent directional parameters and a flash check against experiment are required to restore the UNIQUAC mapping. The shadow run keeps IDEAL and NRTL (D045).

### Isothermal absorber and gas stripper (T116A)

Nitrogen, methanol and water at 310 K and 150 kPa exercise both arrangements. A one-stage tower agrees with a direct T–P flash of the combined feed, including duty (0.01 W absolute tolerance). Four stages increase methanol transfer over one stage in both directions and match each overall component flow within 4e-8 mol/s in these cases. See `engine/tests/test_contact_columns.py`.

### Ethanol extractive distillation (T116B)

At 101.3 kPa, Dortmund UNIFAC predicts the selected bubble points at glycol mass fractions 0.2005 and 0.4021 within 2.5 K and 0.025 ethanol mole fraction in the vapour. At the separate solvent-rich point (glycol mass fraction 0.8035), it underestimates the measured vapour ethanol fraction by 0.062. For the ten-stage illustrative column, glycol is added two stages above the ethanol–water feed. The predicted distillate exceeds the atmospheric binary azeotropic composition, over 99.9% of the glycol is recovered in the bottoms, and the overall balances close. The column concentrations and heat duties are model predictions. [Zhang et al., NIST ThermoML](https://trc.nist.gov/ThermoML/10.1021/acs.jced.6b00264.html)

### Countercurrent liquid–liquid extraction (T116C)

At 298.15 K the one-stage extractor uses the same fitted 1-butanol–water NRTL tie line as the decanter. In a separate Dortmund UNIFAC 1-butanol/water/ethanol case the light-liquid ethanol flow rises from 1.064 to 1.421 mol/s when three stages replace one. Component balances close within 4e-8 mol/s. The transfer is a model comparison. [IUPAC–NIST binary tie-line data](https://srdata.nist.gov/solubility/sol_detail.aspx?sysID=69_221)

## Plate heat exchanger (T209; `engine/tests/test_plate_exchanger.py`)

| Check | Reference | Tolerance |
|---|---|---|
| Friction factor at Re 500–9000, 30–65° | Martin (1996), Darcy form with 0.18, 0.36, 3.8 and 597/Re + 3.85 | 0.2 % |
| Film coefficient, channel and port pressure drops | Nu = 0.122 Pr^1/3 (ξ Re² sin 2φ)^0.374, ξ L/d_h ρu²/2, 1.4 ρu²/2 by hand | 1e-12 |
| Required UA of the toluene cooler | zoned UA of the solved exchanger | 0.1 % |
| Fewest plates | one plate fewer fails the duty or the pressure drop | exact |
## Cooling tower (T216; `engine/tests/test_cooling_tower.py`)

| Check | Reference | Tolerance |
|---|---|---|
| Saturated humidity and enthalpy at 20, 25, 30 °C | ASHRAE Fundamentals ch. 1, table 2 | 0.6 % / 0.5 % |
| Air takes up the heat of the water | G (h_out − h_in) = L c_p ΔT | 1e-12 |
| Merkel number | CTI ATC-105 four-point Chebyshev sum | 1 % |
| Evaporation | 0.085 % of the flow per °F of range (Perry's §12) | 15 % |
| Largest L/G | operating line touches the saturation curve | 0.1 % |
## Binary parameters fitted to measurements (T360 to T364; `engine/tests/test_vle_data.py`, `engine/scripts/build_vle_parameters.py --check`)

1,670 pairs (with PC-SAFT and CPA 1,738), fitted to vapour–liquid equilibria of the NIST ThermoML archive (2003 to 2019). Deviations are means over the points of an article: |P/P_exp − 1| of the bubble pressure at the measured T and x.

| Compared | Result (median; 90th percentile) | Before |
|---|---|---|
| Articles left out of the fit, pairs that had an estimate, NRTL (320 articles) | 2.2 %; 6.3 % | 3.1 %; 9.9 % |
| The same, UNIQUAC (300) and Wilson (304) | 2.2 %; 6.8 % and 2.2 %; 6.7 % | 3.1 %; 11.2 % and 3.2 %; 9.8 % |
| The same, pairs without any k_ij before, Peng–Robinson (484) and SRK (474) | 3.2 %; 10.8 % and 2.9 %; 10.5 % | k_ij = 0 with a warning |
| Ternary mixtures, no ternary point used in the fit, NRTL with all three pairs measured (70 data sets) | P 1.8 %; 13 %, y 0.008; 0.074 | P 4.6 %; 15 %, y 0.018; 0.090 |
| Ethanol, ethylene glycol and water, 101.3 kPa (`validation/ethanol-glycol-water-1atm.case.json`) | NRTL and Wilson within 1 K and 0.02; UNIQUAC misses one point by 1.5 K | |
| Methanol, ethanol and water, 101 kPa (`methanol-ethanol-water-1atm`, T522) | T 0.4 to 0.5 K, y 0.012 to 0.014 on average; NRTL fitted to that article itself leaves 0.018 | |
| Ethanol, toluene and water, 101.3 kPa (`ethanol-toluene-water-1atm`, T522) | T 0.8 K, y 0.024 on average; the pair water–toluene is an estimate | |
| Fits repeated with the regression tool of the engine, 22 pairs | same k_ij within 0.004, same deviations | |

Left out: acetonitrile, toluene and tetrahydrofuran at 50 °C (10.1016/j.jct.2012.01.020), where the engine gives pressures 14 % above the article; its pressures come from head-space gas analysis, not from a gauge, and there is no second article to decide. Not checked: temperatures outside the measurements; infinite dilution; the consistency of each article. A few articles of the archive contradict all others (some ternary sets by 20 % and more).

### The same parameters against independent measurements (T608 to T616; `engine/tests/test_val_parameters.py`, `engine/scripts/check_activity.py`)

Activity coefficients at infinite dilution of the archive, from articles that no fit used. |ln(γ/γ_exp)| per series; 0.41 is a factor of 1.5.

| Method | Series | Median | 75 % | 90 % |
|---|---|---|---|---|
| NRTL | 49 | 0.20 | 0.35 | 0.67 |
| Wilson | 47 | 0.22 | 0.37 | 0.74 |
| UNIQUAC | 45 | 0.21 | 0.38 | 0.79 |
| UNIFAC | 78 | 0.24 | 0.41 | 0.54 |
| UNIFAC (Dortmund) | 80 | 0.11 | 0.25 | 0.41 |

So at infinite dilution Dortmund UNIFAC is better than parameters fitted to equilibria at finite compositions. For bubble pressures the fitted parameters are better: 2.2 % against 4.0 % (above and below).

The Wilson parameters of ethanol and water fitted in D743 pass this check better than ChemSep's: ln(γ/γ_exp) of dilute ethanol at 298 to 303 K falls from 0.53–0.85 to 0.17–0.46.

**Pairs taken out (D790).** Five pairs rested on articles that miss these measurements by a factor of 3 to 20: o-, m- and p-xylene with N-methylformamide, 2-butanone with dimethyl sulfoxide, and isopropanol with N-methylpyrrolidone. The limit was drawn after the comparison had been seen; the five lie at 1.16 to 1.39 on its scale, all others below 0.51. The estimates that take their place agree with the measurements for the first four. For isopropanol and N-methylpyrrolidone the estimate is no better (−1.5 instead of −1.3 in ln γ), because it is made at the mean boiling point, 416 K.

**Limits.** 26 articles of one group at about 95 kPa (182 pairs, 120 of them with no other article) miss Dortmund UNIFAC by 8 % (median) where other articles miss it by 3 %; they stay in use. Three tables that were published twice count as two articles.

**Measured ternary mixtures (T673).** No point of them took part in a fit.

| Mixture | Result |
|---|---|
| Acetone, ethanol and isooctane, 1 atm | T within 1 K (NRTL 1.4 K, Wilson 2.7 K), y up to 0.04 off (Wilson 0.065); four methods err alike |
| Benzene, cyclohexane and chlorobenzene, 1 atm | y within 0.02 (0.004 on average; Dortmund UNIFAC 0.06 and 0.017); T up to 5 K below the article, whose temperatures do not belong to its pressure (next section) |
| Difluoromethane, pentafluoroethane and propane, 278 K | P within 3 %, y up to 0.06 off |

### Estimates from PC-SAFT with a published k_ij (T1345; `engine/tests/test_pcsaft_pairs.py`)

Rehner, Bardow and Gross (2023) fitted k_ij of PC-SAFT to equilibria of some 6,800 pairs of the app. Where a pair has no table of its own, the activity models now follow this liquid before UNIFAC, and Peng–Robinson and SRK follow it where k_ij was zero (D811). Pairs with water are left out.

| Compared (without water) | PC-SAFT, median; 90 % | Before |
|---|---|---|
| ln γ over the whole composition against NRTL fitted to measurements, 1,110 pairs (rms) | 0.06; 0.19 | UNIFAC 0.10; 0.31 |
| The same, neither substance bonds to itself (590) | 0.04; 0.13 | 0.09; 0.29 |
| Activity coefficients at infinite dilution, 142 series for pairs without a table, NRTL (`tests/data/dilute_pairs.csv`) | 0.20; 0.73 | 0.31; 0.90 |
| The same with Peng–Robinson, 119 series without E-PPR78 | 0.30; 1.10 | 0.79; 1.83 with k_ij = 0 |
| k_ij of Peng–Robinson against the one fitted to measurements, 1,105 pairs without E-PPR78 | off by 0.005 to 0.009; 0.02 to 0.03 | zero is off by 0.02 to 0.04; 0.07 to 0.09 |

- The rows at infinite dilution are independent. The others are not: the k_ij of PC-SAFT were fitted to equilibria too, partly perhaps to the same articles.
- The more the two methods differ, the more often PC-SAFT is right: in 88 to 100 % of the 104 pairs whose ln γ differ by more than 0.3 (rms).
- Two pairs stay out, because their boiling points are contradicted (D790): dimethyl sulfoxide with 2-butanone, isopropanol with N-methylpyrrolidone.
- **Alkanes in methanol** with a cubic equation: at 25 °C and 1 atm propane dissolves 47 %, butane 71 % and isobutane 59 % too little (IUPAC); with zero it was −34 to +15 %. One k_ij cannot serve a trace and the whole range where hydrogen bonds matter. PC-SAFT and Henry's constants do better.
- **With water PC-SAFT is worse** at infinite dilution (35 series for pairs without a table: 90 % within a factor of 43, UNIFAC within 2.9); toluene comes out 90 times too soluble. These pairs keep UNIFAC.
- UNIFAC stays better for single polar solvents: PC-SAFT is off by a factor of 16 for naphthalene in ethylene glycol and of 4 for cyclopentane in N-methylpyrrolidone.
- **Cyclohexane with chlorobenzene.** No binary measurement can be opened: the archive has none, and the article that measured it (doi 10.1021/je000059l) is not open. With PC-SAFT the vapour of the ternary mixtures with benzene is met within 0.02, and no point of them was used.
- **The temperatures of that ternary article (10.1016/j.jct.2005.12.003) contradict themselves.** Benzene with 3.2 % cyclohexane boils 1.6 K above its own pure benzene, although the azeotrope of the article boils 2.6 K below. PC-SAFT puts the 95 mixtures at 103.5 (2), 107.5 (24) or 114.8 kPa (69) instead of 101.3, each within 0.5 %. The one binary point of the article that had entered the fit for benzene with cyclohexane is taken out; the change is below 0.1 % in pressure.

**Far from the measurements (D812).** NRTL with b_ij alone, matched at one end of the range of the 182 pairs of the next section that were measured over 50 K or more, leaves an rms error in ln γ of 0.05 at 20 K, 0.10 at 40 K, 0.13 at 50 K, 0.21 at 75 K (median; 90th percentile 0.11, 0.23, 0.29, 0.45). These pairs were chosen because temperature matters for them, so others do better. A separation more than 50 K outside the measurements gives a warning. Values of ChemSep name no temperatures and give none.

### NRTL with τ_ij = a_ij + b_ij/T (T366; `engine/tests/test_nrtl_temperature.py`, `engine/scripts/build_nrtl_temperature.py --check`)

368 pairs. Heats are compared as the deviation divided by the largest measured heat of mixing of the pair.

| Compared | a_ij + b_ij/T (median; 90th percentile) | b_ij/T |
|---|---|---|
| Bubble pressure, points used in the fit | 0.8 %; 2.1 % | 1.4 %; 4.1 % |
| Heat of mixing, points used in the fit (183 pairs) | 1.8 %; 4.3 % | 49 %; 87 % |
| Bubble pressure, articles left out of the fit (210) | 2.2 %; 8.5 % | 2.9 %; 10.4 % |
| Heat of mixing, articles left out of the fit (41) | 6.0 %; 18 % | 44 %; 69 % |
| Methanol and water at 1 atm, DECHEMA data not used in the fit | P within 2 %, y within 0.012 | |
| Azeotropes at 52 pressures, mean deviation of the composition | 0.012 | 0.015 |

Limits: ethanol with water is left out, because its heat of mixing has a shape that NRTL cannot follow; methanol with water keeps errors of 50 to 130 J/mol. Heats above the measured temperatures (range in the parameter table) are extrapolated.

### UNIFAC against measured equilibria (T365; `engine/tests/test_unifac_gaps.py`, `engine/scripts/check_unifac.py`)

Mean deviation of the bubble pressure per mixture, below 10 bar, without carboxylic acids: median; 90th percentile. The engine uses the table in bold.

| Mixtures | Published table | UNIFAC 2.0 |
|---|---|---|
| Original, all interactions published (1,384) | **5.4 %; 24 %** | 4.5 %; 19 % |
| Original, an interaction missing (144) | 12.5 %; 37 % | **7.7 %; 37 %** |
| Original, a published interaction contradicted (59 of the 1,384) | 23.5 %; 48 % | **2.7 %; 10 %** |
| Dortmund, all interactions published (1,366) | **4.0 %; 20 %** | 3.8 %; 20 % |
| Dortmund, an interaction missing (173) | 12.8 %; 38 % | **7.3 %; 37 %** |
| Dortmund, a published interaction contradicted (25 of the 1,366) | 23.7 %; 56 % | **5.2 %; 17 %** |

One mixture in ten is off by 20 % or more: UNIFAC is an estimate. NRTL with fitted parameters meets the same archive within 2 % (above).

### Diffusion and solubility from the archive (T377, T378; `engine/tests/test_diffusion_data.py`, `engine/tests/test_solubility_data.py`)

| Compared | Reference | Result |
|---|---|---|
| Fuller's equation, 18 sets of gas pairs | NIST ThermoML | 6 % (median) |
| Wilke–Chang with Vignes' mean, 90 sets of liquid pairs | NIST ThermoML | factor 1.16 (median), 2.1 (90th percentile): the thermodynamic factor is missing |
| Fitted solubilities, 427 pairs | their own measurements | 1.4 % (median), at most 8 % |
| Benzoic acid in water, 25 and 40 °C | CRC Handbook, 3.4 and 5.5 g/kg | within 10 % |
| Naphthalene in benzene, cyclohexane and ethanol | IUPAC-NIST Solubility Database, volume 59 | within 8 to 12 % |

## Pressure vessel (T218; `engine/tests/test_pressure_vessel.py`)

| Check | Reference | Tolerance |
|---|---|---|
| Shell and head thickness | ASME VIII-1 UG-27(c), UG-32(d) by hand | 1e-12 |
| Allowed pressure of the unrounded thickness | equals the design pressure (inverse formulas) | 1e-6 |
| Head surface and volume | 1.084 D², 0.931 D², 0.0809 D³, π D³/12, π D³/24 | 0.2 % |
## Controller extensions and ramps (T232–T238; `engine/tests/test_dynamics.py`)

| Check | Reference | Tolerance |
|---|---|---|
| Measured value with 20 s dead time and 30 s sensor lag | delay and exact first-order filter by hand | 1e-12 |
| Feedforward only | u = u₀ + K_ff (d − d₀) | 1e-12 |
| Ramp of the inflow into one vessel | F₀ + a (t − τ (1 − e^(−t/τ))), then the free lag | 1e-9 |
| Settling time and IAE of a first-order lag | τ ln 50 and 0.5 F₀ [τ (1 − e^(−T/τ)) − T e^(−T/τ)] | 10 s / 0.2 % |

## PSRK (T327; `engine/tests/test_psrk.py`)
- Five measured pairs in the Validation Center: ethanol–water, acetone–methanol, methanol–acetonitrile and CO2–propane at two temperatures, all within the limits except one vapour composition (0.03). Henry constants in water at 25 and 50 °C: CO2 within 17 %, CH4 4 %, H2 7 %, N2 25 %; H2S is 44 to 80 % too high. Vapour pressures of the pure components within 1 %.

## A property method per unit (T344, T345; `engine/tests/test_unit_method.py`)
- A drum with its own SRK, Raoult's law or k_ij gives the duty and split of a flowsheet that uses them everywhere; the same method twice changes nothing; energy balances close with the reported change of method, also in a recycle; boiling water keeps its vapour fraction between IAPWS-IF97 and Peng–Robinson.

## GERG-2008 with phase equilibrium (T342; `engine/tests/test_gerg_mixture.py`)
- Bubble pressure, vapour composition and both densities of methane with ethane (200 K), nitrogen (130 K) and CO2 (230 K) within 0.002 % of `teqp` 0.23.2 (NIST); density of a five-component gas equal to the single-phase tool; every derivative checked by complex steps.

## Given K-values, Grayson–Streed, enthalpy from another method (T339–T341, T332, T343; `engine/tests/test_k_models.py`)
- **K-values:** a table made from Raoult's law gives the bubble point (0.01 K), vapour composition and enthalpy of Raoult's law back, at the pressure of the table and at 0.7 of it.
- **Enthalpy method:** NRTL with SRK keeps the equilibrium of NRTL and has the enthalpy of SRK in each phase; Peng–Robinson with its own enthalpy through the same code is Peng–Robinson.
- **Grayson–Streed:** K of hydrogen and hexane in a separator at 310 K and 30 bar within 20 % of Peng–Robinson. Not checked against measured K-values: no openable table with full conditions was found.

## BWRS, translated Peng–Robinson, Flory–Huggins (T329, T338, T336; `engine/tests/test_bwrs_tcpr_flory.py`, `test_calc_polymer.py`)
- **BWRS:** pressure against the equation as printed; vapour pressure and heat of vaporisation of methane, propane and n-butane within 3 % of the data bank at Tr = 0.65 and 0.8; density of methane with 5 % propane within 1 % of GERG-2008 at 20 to 100 bar. Not checked: Starling's k_ij, which are not included.
- **tc-PR:** liquid density of propane with n-butane within 2.5 % of GERG-2008 at 20 and 50 bar and 3.5 % at 200 bar, closer than Peng–Robinson; the shift leaves the equilibrium unchanged and moves the enthalpy by cP.
- **Flory–Huggins:** size term against the formula; two Validation Center cases with known gaps. Polymer solutions: exact limits only (van 't Hoff, theta solvent, symmetric mixture), no measured data.

## Property methods, second round (T588–T607; `engine/tests/test_val_equations.py`, `test_val_models.py`)

| Compared | Reference | Limit |
|---|---|---|
| Vapour pressure and heat of vaporisation at 0.7, 0.8, 0.9 Tc: PRSV, TCPR, SRK, PSRK, BWRS, 8 fluids | reference equations (CoolProp 8.1.0) | pressure 1 to 3 %, heat 3 % |
| Density of two natural gases, 1 to 200 bar, six equations | GERG-2008 mixture rules (CoolProp) | 3 %; SRK and PSRK 4 % at 450 K and 200 bar |
| Residual enthalpy of the same gases with BWRS | the same | 5 % |
| Liquid density of TCPR on the boiling curve | reference equations | 2.5 % at 0.7 Tc, 0.5 % at 0.8, 6 % at 0.9 |
| GERG-2008, states of 5 components | `teqp` 0.23.2 (NIST) | 1e-5 |
| Lee–Kesler–Plöcker, ln φ of propane and hexane | the equation of 1975, written a second time | 2e-4; vapour pressures within 1.5 % of the reference equations |
| Hydrogen in benzene, toluene, cyclohexane and methylcyclohexane, 303 K, 35 bar (LKP) | measured, doi:10.1016/j.fluid.2004.07.013 | 8 % |
| PRSV, TCPR, PSRK, Grayson–Streed, Margules, van Laar, regular solution | the published equations, written a second time | 1e-3 or less |
| Drum of a hydrodealkylation plant, 322 K and 33 bar | Seader and Henley, example 2.6 | condensed aromatics 0.015 to 0.03; K of the aromatics 10 %, Grayson–Streed 20 % |
| γ of heptane in toluene, regular solution and Flory–Huggins | the same, example 2.7 (1.212 and 1.179) | 0.003 |
| Ethanol and hexane with published van Laar constants | measured azeotrope at 58 °C, Sinor and Weber | 1 K |

- **Fixed (T1310, T1311).** Lee–Kesler–Plöcker boiled 5 to 7 % too high at 0.7 Tc and had no pair parameters. Vapour pressures of propane and hexane are now within 1 %, bubble pressures of propane and butane within 1.3 % of the measured ones (they were up to 9 % high). In the drum above K is 19 for methane (book: 17.4; it was 333), 0.0178 for benzene and 0.0068 for toluene. The k_ij of a hydrocarbon outside the published table are estimates.
- **Not checked.** Hydrogen with LKP was compared with measurements at 303 K only.
- **Known gap.** Grayson–Streed boils hexane and toluene at a pressure 6 % too high at 0.9 Tc.
- Not checked: Grayson–Streed against measured K-values; API-SRK and modified SRK are not in the engine (D405).

## Double-pipe heat exchanger (T418; `engine/tests/test_calc_double_pipe.py`)

| Check | Reference | Tolerance |
|---|---|---|
| Laminar Nusselt number of the annulus, d/D 0.05 to 1 | Kays and Perkins, table 8.2 in Incropera et al. | 0.006 |
| Laminar friction of the annulus | exact solution; 96/Re between parallel plates | 1e-12 / 0.1 % |
| Oil cooler: tube length 65.9 m, Reynolds numbers | Incropera et al., example 11.1 | 2 % / 0.1 % |
| Design with 7 hairpins in 2 branches: area, velocities | Peccini et al. (2019), example 2 | 1 % |
| The same design: U 824 W/(m²·K) | the same; our U is 7 % lower | 8 % |
| Fewest hairpins | no smaller arrangement meets duty and pressure drop | exact |

Peccini et al. put the friction factor of commercial pipe into Gnielinski's equation. We use the smooth wall it was made for, which gives 21 % less in the tube and 7 % less in the annulus. The loss of 1.5 velocity heads per hairpin is an assumption without a source; the user can change it.

## Exchanger types on the flowsheet (T422, T423; `engine/tests/test_exchanger_types.py`)

Plates and Bell–Delaware bundles use the equations of the separate calculators (T208, T209), whose own checks are listed above. Here the flowsheet's unit is compared with them on the toluene cooler: area, U, film coefficients and pressure drops agree within 0.2 %, the difference being the last iteration of the pressures.

## Condensing and boiling (T421, T428, T429; `engine/tests/test_calc_phase_change.py`)

| Check | Reference | Tolerance |
|---|---|---|
| Vertical cylinder, wavy film: 66.6 kW, Re 1177 | Incropera et al., example 10.3 | 0.2 % / 0.5 % |
| Condenser with 20 × 20 tubes: 0.463 kg/(s·m) | the same, example 10.4 | 0.3 % |
| Critical heat flux of water at 1 atm: 1.26 MW/m² | the same, example 10.1 | 0.3 % |
| Boyko–Kruzhilin at x = 0.85: 10 599 W/(m²·K) | Hewitt, Shires and Bott, p. 589 (through `ht`) | 1e-6 |
| Superheat × coefficient | the given heat flux | 1e-9 |

No measured data were compared. The methods differ from each other by 30 % and more, which the tool shows. The friction between plates (homogeneous model with Martin's single-phase factor) has no check against boiling data.

## Reboilers (T425 to T427; `engine/tests/test_calc_reboiler.py`)

| Check | Reference | Tolerance |
|---|---|---|
| Kettle for 5000 kg/h n-butane: critical flux of the bundle 283 224 W/m² | Towler and Sinnott, example 12.11 (Palen and Small) | 0.1 % |
| The same: vapour 1.389 kg/s, surface velocity 0.06 m/s, its limit 1.3 m/s | the same | rounding |
| The same: U 1341 W/(m²·K) at 59.2 kW/m² | the same; ours is 1 % lower | 1.5 % |
| Mostinski coefficient 4855 W/(m²·K) | the same; ours is 4 % lower, because the book prints 0.104 for bar and `ht` has 0.100 | 0.5 % after that ratio |
| Thermosiphon: head = losses, duty = latent heat of the vapour, sum of the local fluxes | balances | 1e-5 / 0.5 % / 1e-6 |
| Liquid film in the tubes, smooth wall at any roughness (D766), Re 24 000 to 104 000 at Pr 3.3 | Dittus and Boelter, 0.023 Re^0.8 Pr^0.4 | 8 to 15 % higher; with the friction of the rough wall it was 20 to 47 % higher |
| Weight of a homogeneous boiling column | exact logarithmic mean, as in Kern's method | 2 % |
| Four times as many steps | the same circulation and duty | 1 % |

**Not compared with a published circulation rate:** none with complete data could be read. The critical heat flux in vertical tubes is not calculated; the tool warns above 30 % vapour at the outlet.

## Heat units of the flowsheet (T419, T420, T424, T431, T432; `engine/tests/test_unit_models.py`, `test_air_cooler.py`)

| Check | Reference | Difference |
|---|---|---|
| Warm exchanger of a dual mixed refrigerant LNG plant, four streams that condense or boil: refrigerant leaves at 290.15 K, U·A 2.69 MW/K, approach 3.0 K | Vikse et al., Processes 6 (2018) 193, example 1, case I | 0.6 K; 0.9 %; 0.2 K |
| Cold exchanger of the same plant: 242.15 K, 1.89 MW/K | the same | 1.4 K; 6 % |
| Two streams | the two-stream exchanger of the engine | U·A 0.1 % |
| A target U·A or approach | the exchanger it was taken from | 0.02 K |
| Fired heater: fuel = duty + stack loss + casing loss; 50.0 MJ/kg and 15 % excess air for methane | balances, tabulated heating value | 1e-9; 0.2 % |
| Evaporator: the train of T157 with the same solution | the separate calculator, itself checked above | 5 % (heat capacity of the solution) |
| Evaporator rated with the area of a design | the same product | 0.2 % |
| Air cooler: a sized bundle, rated | the same outlet | 0.001 K |

The LNG paper uses Peng–Robinson with the binary parameters of Aspen Plus; ours are zero, which we take to be the reason for the 6 %, but did not prove. The multistream model has no heat leak and no geometry. The fired heater has no radiant section model: the stack temperature is an input.

## Catalytic beds and the gas–liquid reactor on the flowsheet (T407 to T411, T417; `engine/tests/test_beds.py`, `test_unit_models.py`)

| Check | Reference | Difference |
|---|---|---|
| Packed bed with an expanding gas, A → 4 R: 140 kg of catalyst for 35 % conversion | Levenspiel, Chemical Reaction Engineering, 3rd ed., example 18.4 | conversion 5e-4 |
| Effectiveness of a pellet at a Thiele modulus of 64.4: 0.0155 | the same, example 22.1 | 1e-4 |
| Enhancement factors for Ha = 15.84 and 5.01 | the same, example 24.6 | 2 %; 5 % (the book reads them as fast reactions, E = Ha) |
| Enhancement: 1, Ha/tanh Ha and E_i | limits of the film model | 1e-4; 1e-6; 1e-3 |
| Cooled packed bed | the calculator with constant properties, whose exact cases are tested apart | conversion 3 %, hot-spot rise 7 %, pressure drop 5 % |
| Adiabatic packed bed | outlet temperature of the enthalpy balance | 1 K |
| Bed limited by the film only | exact 1 − exp(−k_c a V/Q) | 5 % |
| Aged catalyst, first order: ln(1 − X) in proportion to the activity | exact | 1 % |
| Fluidised and trickle beds | the calculators of T225 and T226 with the same numbers | 1 %; 1e-6 |
| Mass and energy balance of all four | flowsheet balance check | 1e-6 |

Limits: one reaction of first order in a dilute reactant for the fluidised and trickle beds; the pellet has the temperature of the gas; the whole bed has one activity; the gas side of the gas–liquid film has no resistance. No measured plant or pilot data were compared.

## Polymerization and kinetics of several reactions (T412 to T414; `engine/tests/test_calc_polymerization.py`, `test_calc_network_fit.py`)

| Check | Reference | Difference |
|---|---|---|
| k_p at 50 °C from the stored factors: styrene 237, methyl methacrylate 642 L/(mol s) | values that these factors give; a check of the units, not of the source | 1 % |
| Conversion against time with a decaying initiator | exact solution (dead-end polymerization) | 1e-5 |
| Dispersity 1.5 for combination and 2 for disproportionation; chain length from the kinetic chain length | exact limits for long chains | 0.2 % |
| Chain transfer | Mayo's equation | 0.2 % |
| Moments of the dead chains | direct sum over 2000 chain lengths | 1e-9 |
| Area, Mₙ and M_w of the distribution curve | the moments | 0.5 %; 2 %; 2 % |
| Step growth at 99 % conversion: X_n 100, X_w 199, dispersity 1.99 | Flory | rounding |
| α-Pinene, five constants from 40 measurements: sum of squares 19.8721 | COPS 3.0 benchmark set, problem 5 (data of Fuguitt and Hawkins, 1947) | 1e-3 |
| A → B → C at three temperatures: both k and both activation energies | exact data | 1e-5; 1e-4 |
| Two parallel paths of which only the reactant is measured | the tool says that k₁ and k₂ cannot be told apart; their sum is right | 1e-4 |

No measured molar-mass distribution was compared. There is no gel effect, so bulk results above about 20 % conversion are too low, and the tool says so. The propagation constants are from table 1 of D'hooge et al., Polymers 7 (2015) 1789 (CC BY). The benchmark report gives the sum of squares but not the constants; ours (5.93, 2.96, 2.05, 27.5 and 4.00 · 10⁻⁵ 1/s) are therefore only kept against changes. The intervals are linear approximations.

The vessel let-down tool still takes gas properties without the effect of pressure, with which its film was checked against Haque's experiment; with the better ones its lowest gas temperature is 4 K further from the measured mean (T1275).

## Heat capacities, critical and boiling points of the library (T372, T373; `engine/tests/test_correlations.py`)

| Check | Reference | Before | Now |
|---|---|---|---|
| Liquid heat capacity at 25 °C of CCl₄, CS₂, C₂Cl₄, SiCl₄, HNO₃, SnCl₄, C₆F₆, C₇F₈, BCl₃ | CRC Handbook, standard thermodynamic properties | −24 to −57 % | within 18 % |
| 33 liquids without both C and H that have measured curves, estimate against data | Zábranský, reference equations | −57 % (median) | 2 % (median) |
| Ideal-gas heat capacity of SnCl₄, UF₆, GeCl₄ | CRC Handbook | +90 to +130 % | 1 % |
| Boiling point from Peng–Robinson with the corrected critical points of phenanthrene, diphenylamine, maleic acid | measured boiling points | no liquid; right, but Pc·Vc/(R·Tc) 0.55; −20 % | 2.5 % |
| Measured vapour pressure at four boiling points of the library | 1 atm | 1 to 3 % of it: they were measured in vacuum | 5 % |

Not checked: the heat capacity of liquids for which only an estimate exists (about 900 of 1,347 components; *Property data* marks them).

## Formation data from measured liquids (T369, T370; `engine/scripts/build_formation.py`, `engine/tests/test_formation.py`)

For 11 enthalpies and 26 entropies of components that had only an estimate, the measured value of the liquid and the heat of vaporization now give the value of the gas. The same route was compared with components that also have gas data: 56 enthalpies, median difference 0.5 kJ/mol, 90 % within 5.6; 156 entropies, median 1.6 J/(mol K), 90 % within 32 (the estimate from the structure: 8.6 and 28). Glycidol moved most, from −317 to −245 kJ/mol; its ring now opens with water at −91 kJ/mol, propylene oxide at −93.

## Property equations from data (T371; `engine/tests/test_calc_property_fit.py`)

| Check | Reference | Tolerance |
|---|---|---|
| Straight line through 36 points: constants, their standard errors, standard deviation, sum of squares | NIST Statistical Reference Datasets, Norris (certified values; copy in the tests of SciPy) | 1e-9 |
| Ten equations with relative and absolute weights | exact values give back the constants | 1e-3; values 1e-8 |
| The constants entered in *Property data* | the same values there: order, logarithms, Tc, Pc and unit factor | 1e-6 |
| 95 % intervals of A, B, C of Antoine and the band of the curve | 300 sets with random noise: the truth is inside in 91 to 99 % | |
| Vapour pressure of water, 300 to 640 K, Wagner; 300 to 400 K, Antoine | IAPWS-95 | 0.5 %; 0.3 % |

The standard errors of the nonlinear equations rest on the noise test, not on certified values: the nonlinear NIST sets could not be opened.

## Pressure networks for liquid, gas and two phases (T456 to T458, T463, T464; `engine/tests/test_calc_pressure_network.py`)

| Check | Reference | Tolerance |
|---|---|---|
| Water between two reservoirs through 89 m of 5 cm cast iron: 6 L/s | Çengel and Cimbala, example 8-8 | 1 % |
| Four-pipe liquid network with elevations | the older solver of T205, itself checked against bisection and `fsolve` | 0.1 % |
| A pipe drawn against its flow (T458) | the same flow with the other sign, the same pressures; liquid, gas and two-phase | 1e-7; two-phase 1e-5 |
| Isothermal methane line, 5 to 1 bar | `fluids.isothermal_gas` | 0.2 % |
| Methane line of 30 km that rises 300 m, real density | 4000 explicit steps along the line, with the kinetic term | 0.05 % |
| Two equal gas lines side by side | equal shares, pressure of a single line | 1e-9 |
| Propane and pentane, two phases, level, rising and falling | `fluids.two_phase_dP` with a flash in each of 50 steps | 2 % |
| One pump, two in parallel, two in series against a lift and a loss | closed solution of H₀ − aQ² = z + kQ² | 1e-4 |
| Weak pump beside a strong one | shut by its check valve | flow 0 |
| Mass balance of every free node | outflow | 1e-8 kg/s |

**T458, T463, T464 (audits):** the older tools had signed flows and losses in `networks.py`, but no test with a reversed pipe, and one pump only. The tests above close both. No published result of a gas or two-phase network with complete data was found; the two-phase check shows that the correlation is applied correctly, not that it agrees with measurements.

Limits: one temperature and composition, no acceleration in two-phase lines, fittings on the homogeneous mixture. Liquids have the density of the stream table with every property method (D830); before, Peng–Robinson made water 15 % too light here.

## Pumps, compressors, control valves and headers on the flowsheet (T460 to T462, T467, T468; `engine/tests/test_pressure_units.py`)

| Check | Reference | Tolerance |
|---|---|---|
| Pump at a point of its curve; power and outlet temperature | the point; the plain pump unit | 1e-9 |
| Speed for a pressure | affinity laws at 1.2 times the speed | 1e-6 |
| NPSH available | (P − P_v)/(ρ g) with the vapour pressure of water at 25 °C from tables | 0.5 % |
| Compressor at a point of its map; power and temperature | the point; the polytropic compressor unit; ideal-gas polytrope | 1e-4; 0.01 K; 0.2 % |
| Compressor below surge | energy balance with the cooled recycle | 1e-9 |
| Water valve, Kv 165 m³/h | IEC 60534-2-1, example 1 | 1.5 % |
| Carbon dioxide valve, Kv 72.6 m³/h | the same, example 3; the standard has 80 and 100 mm pipe, here both 80 mm | 3 % |
| Choked pressure drop, cavitation index | F_L² (P₁ − F_F P_v) and (P₁ − P_v)/(P₁ − P₂) by hand | 1 % |
| Pressure for an opening | gives back the pressure the opening came from, liquid and gas | 5 Pa |
| Header with two lines | Darcy and Weisbach's equation of each line, total flow | 0.5 % |

Limits: pump curves are those of water, without a correction for viscosity; the choking of liquid mixtures is an estimate outside the standard; the header has one temperature and its lines are one-way. No measured plant data were compared.

## Pipe transients, flow meters and the steam-jet ejector (T459, T465, T466; `engine/tests/test_calc_hydraulics.py`)

| Check | Reference | Difference |
|---|---|---|
| Measured water hammer in 37 m of copper pipe, highest head 45.8 and 71.9 m | experiments of the University of Adelaide as given in Strojniški vestnik (2025), doi 10.5545/sv-jme.2024.1179, CC BY 4.0 | within 1 % |
| The same calculated there with the method of characteristics: 45.8 and 73.1 m | the same | within 1.1 % |
| Sudden closure without friction | Joukowsky's square wave, a V/g and 4 L/a | 0.2 m of 51 m |
| Volume in minus out against the change of the stored volume | balance | 1e-6; with strong friction 3 % of the first wave |
| Gas line after a change of the outflow | the exact steady pressures and the gas they store; mass balance | 0.1 %; 1e-9 |
| Oil orifice, 0.02257 m³/s with C = 0.61 | Geankoplis, example 3.2-2; with the equation of ISO 5167 C is 0.60 and the flow 2 % lower | 0.1 % |
| Flow, pressure difference and bore of five meters | each gives back the others | 1e-6 |
| Steam ejector from 12 to 36 Torr: 2.52 bar, 1.2 g/s motive steam, 2.0 mm nozzle | design example of Chen and Sun (1997) | 0.5 %; 2 %; 5 % |
| Entrainment 0.15, 0.35 and 0.40 at a compression ratio of 3.2 | values stated in the same paper | 0.005 |

Of the ejector equations, the motive pressure for Mach 5.00 has no stated value to check it with. The standard deviation of the equations is 6 to 9 %; the scale-up of the size is our assumption. **T466 (audit):** the orifices of `safety.py` are those of relief valves; no flow meter existed before.

## General column and reactive distillation (T382, T383, T386, T388, T394; `engine/tests/test_stage_column.py`)

| Check | Reference | Tolerance |
|---|---|---|
| Benzene–toluene column, total and partial condenser: profiles, duties, products | `distillation_column`, another algorithm for the same equations | 1e-5 |
| Dilute absorber, Murphree efficiency 1.0, 0.6 and 0.3 | Kremser's equation with Lewis's exact relation between Murphree and overall efficiency | 0.2 % |
| Isothermal absorber: duty and outlet | `absorber` (repeated flashes) | 1e-5 |
| Adiabatic absorber, 4 trays, pentane from methane into oil | Treybal, illustration 8.4 (FOSSEE notebook): 35.5, 36.8, 39.0, 42.3 °C and compositions | 0.3 K; 0.002 in mole fraction |
| Every pair of specifications | gives back the same column | 1e-5 |
| Pressure drop of one tray | Sinnott, ch. 11, by hand with an assumed liquid density | 3 % |
| Reactive stages with a large holdup | equilibrium constant k₁/k₋₁ on every stage | 1 % |
| No holdup | the column without reaction | 1e-3 |
| Order of components, twice the size, recycle with disturbed feeds | the same solution | 1e-6; `stress.py` |

In Treybal's example the heat capacity of liquid pentane is taken as 177.53 kJ/(kmol·K); the notebook's 117.53 does not give the book's own 42.3 °C.

Not checked: measured efficiencies, and a published reactive column. The papers we could open leave out holdup, kinetics' units or the operating point. The two units and the older column share the property package.

## Rate-based column (T379 to T381, T384, T385, T387; `engine/tests/test_rate_stage.py`)

| Check | Reference | Tolerance |
|---|---|---|
| Structured packing: k_L, k_V and wetted area at two loads | published calculation for Sulzer DX, Braz. J. Chem. Eng. (SciELO) | 3 %, 4 %, 1 % |
| Sieve tray transfer units | the equations as in Treybal, with the inputs of illustration 9.11, by hand | 0.1 % |
| Conductances of a slice and a tray, mass and heat | by hand from the equations | 0.5 % |
| Very fast transfer | the column of equilibrium stages | 1e-4; 1e-3 K |
| Dilute absorber with resistance in both films | Colburn's equation for N_OG | 0.3 % |
| Fluxes of three components with unequal pairs | inverted Maxwell–Stefan matrix of `rate_column.py` | 1e-4 |
| Packed column, two and three components | the analysis tool "rate-based column" (one temperature, ideal liquid film) | 0.004 in mole fraction, 0.5 % in duty |
| Air and water | wet-bulb temperature of dry air at 40 °C, psychrometric equation of the cooling tower tool | 1 K |
| Height of a slice | the error falls by 4 when it is halved | |
| High slices (1 and 4 m) and very pure products | converge; before, there was no solution above about two transfer units per slice (D831) | |

Limits: coefficients for low fluxes, no entrainment, sieve trays only among the trays, and the wetted area of structured packing follows the choice of gauze, steel sheet or plastic sheet unless it is given. A column of fixed diameter is a real piece of equipment, so twice the flow gives another separation. No measured column is compared: we found none with complete data in an open source.

## Tray equations and structured packings (T389 to T391, T393; `engine/tests/test_tray_correlations.py`, `test_structured_packings.py`)

| Check | Reference | Published | Here |
|---|---|---|---|
| Kister–Haas flooding coefficient | Ujile and Iminabo (2014), top tray | 0.104 m/s | 0.1037 m/s |
| Bennett entrainment | Benitez, example 4.8 (FOSSEE notebook) | 0.05 kg/kg | 0.049 kg/kg |
| System limit, both branches | eq. 18 of Stupin and Kister, by hand | | 1e-9 |
| Fair's entrainment chart, fit of Ogboja and Kuye | the fit by hand at two points, and its direction | | 1e-4 |
| Fair's entrainment chart, fit of Ogboja and Kuye against the newer fit | mean error against the chart, Souza et al. (2025), table 13 | 1.5 to 36 % | the same within 10 percentage points |
| Entrainment at 80 % of flooding, flow parameter 0.0622 | Treybal, illustration 6.3, read from the chart | 0.05 | 0.043 (newer fit), 0.056 |
| Flooding velocity on Fair's chart | Ujile and Iminabo (2014), two tensions | 0.133, 0.121 m/s | 0.1330, 0.1210 m/s |
| Limits against weeping | weep points measured with air and water, Keskinen et al. (2006), four trays | | the limits ask for more vapour than the trays needed |
| Wetted share of sheets | Song et al. (2018), eq. 12 in Zeng et al., by hand | | 1e-4 |
| Area of Montz-Pak B1-250 and B1-500 | 4 side/(base · height) from their dimensions | 250, 500 m²/m³ | within 1 % |

Limits: only the system limit and the stability factor of Summers et al. go beyond sieve trays. For flooding and entrainment of valve and bubble-cap trays (Glitsch, Bolles) and for a weep rate (Lockett and Banik) we found no openable source with the coefficients, so they are absent. The fit of Ogboja and Kuye is up to 36 % off the chart between 60 and 80 % of flooding; the fit of Souza, Bagajewicz and Costa follows it within 3 % and holds from 30 to 90 %. Most open sources give area, angle and void fraction of a packing but not the size of its corrugations.

## k_ij of PC-SAFT and CPA, Henry's constants in organic solvents (T367, T368; `engine/tests/test_saft.py`, `test_henry.py`, `test_henry_solvents.py`)

| Compared | Result (median; 90th percentile) | Before |
|---|---|---|
| CPA, articles left out of the fit, pairs without k_ij before (179) | 3.7 %; 11.8 % in P | k_ij = 0 |
| CPA, the same, pairs with water that had the k_ij of Henry's constant (76) | 3.7 %; 8.2 % | 6.2 %; 13.7 % |
| PC-SAFT, the same (19) | 8.6 %; 26 % | k_ij = 0 |
| Nitrogen in hexane, heptane and benzene at 25 °C, evaluation of Battino et al. (1984) | within 15 % | within 35 % |
| 124 Henry's constants against Peng–Robinson with a k_ij fitted to other data | 4 %; 36 % | |
| 11 states of PC-SAFT and CPA (liquids and gases, with and without hydrogen bonds) against feos 0.12.0, a second program, with the same parameters | volumes and fugacities the same to six digits or more | |

Not checked: PC-SAFT with strongly polar pairs beyond the few articles above; Henry's constants outside their temperatures. The large differences in the last row (18 pairs above 25 %) are nearly all C3 and C4 hydrocarbons in alcohols, which Peng–Robinson with a constant k_ij does not describe.

**Critical evaluations (T616, D791, D792).** The IUPAC Solubility Data Series evaluates the measurements of many laboratories. Its equations for hydrogen, nitrogen, methane, propane and the butanes in 13 pairs with solvents now stand in the table. Before, the points of propane and the butanes in methanol came from 374 to 513 K, near the critical point of methanol, and gave a constant wrong by a factor of 5 at 298 K; points above 0.85 Tc of the solvent are no longer used.

Pairs from other sources that miss the evaluations by more than 10 %, x calculated/evaluated − 1: hydrogen in toluene at 258 K −20 % (data begin at 293 K), hydrogen in methanol at 253 K −14 %, nitrogen in decane +11 %, methane in methanol +15 and +25 %. Equations of state with their k_ij: Peng–Robinson with nitrogen in decane +35 %, hydrogen in hexane +26 %, propane in benzene +21 %, nitrogen in toluene +19 %, SRK about the same; PC-SAFT with methane in benzene +16 %; CPA with propane in methanol −38 %. All stand in the test with their size.

## Pure liquids and liquid mixtures against measurements (T371 to T376; `engine/tests/test_property_fits.py`, `test_mixture_rules.py`)

NIST ThermoML archive, up to 1.1 MPa. Deviation of a component or pair: median of |ln(engine / measured)|. "Left out": an article predicted from the others.

| Property | Corrected | Before → after (median) | Left out: before → after (median; 90th percentile) |
|---|---|---|---|
| Liquid viscosity | 103 components | 80 % → 0.8 % | 94 % → 1.8 %; 6 % |
| Liquid density | 229 | 3.1 % → 0.03 % | 3.5 % → 0.04 %; 0.3 % |
| Liquid heat capacity | 61 | 4.0 % → 0.1 % | 5.4 % → 0.5 %; 3 % |
| Vapour pressure | 39 | 12 % → 1.0 % | 26 % → 2.0 %; 15 % |
| Surface tension | 19 | 5.5 % → 0.1 % | 5.7 % → 0.6 %; 9 % |
| Liquid thermal conductivity | 11 | 9.7 % → 0.2 % | two articles only: 17 % → 8 % |
| Heat of vaporisation | 6 | 6.0 % → 0.6 % | 4.9 % → 3.6 %; 10 % |
| Viscosity of mixtures | 989 of 1,152 pairs | 9.8 % → 0.7 % (all) | 16 % → 2.1 %; 14 % |
| Surface tension of mixtures | 212 of 318 pairs | 2.4 % → 0.4 % (all) | 3.2 % → 1.0 %; 8 % |
| Thermal conductivity of mixtures | 6 of 7 pairs | 6.1 % → 1.0 % | no second article |
| Density of mixtures | none of 2,295 pairs | 0.23 %; 90th percentile 0.9 % | |

Not good: surface tension of water with esters and 1,6-hexanediol (0.4 in ln), where a trace covers the surface and a polynomial cannot follow; densities near a critical point (CO₂, butane mixtures). Not checked here: high pressure and gases (section on `test_transport.py`).

## Solids units of the flowsheet (T433 to T449)

Tests: `engine/tests/test_solids_units.py`. Books by their worked examples as published in the FOSSEE notebooks.

| Unit | Reference | Published | Here |
|---|---|---|---|
| Collection by size class | Coulson and Richardson, vol. 2, ex. 1.5 and 1.6 | 65.7 %, 73.5 % | same |
| Bag filter | EPA Air Pollution Control Cost Manual, s. 6 ch. 1 | 3.32 in H₂O | 3.32 (the cake resistance of 15 was found from this figure, so it checks the equation only) |
| Precipitator | same manual, ch. 3 | 43.2 s/m | 43.2 |
| Centrifuge, tubular | Geankoplis 14.4-2 | 0.7468 µm | 0.7468 µm |
| Thickener | Coulson and Richardson, ex. 5.1 and 5.2 | 31.12 and 202 m² | within 0.2 % and 1 % |
| Crusher | Coulson and Richardson 2.1; Geankoplis 14.5-1 | 4.333 and 8.874 kJ/kg; 24.1 hp | within 0.1 %; 0.5 % |
| Crystal yield | Coulson and Richardson 15.3 | 1432 kg | within 0.2 % (the equation; the unit is compared with that equation for another salt) |
| Dryer heat balance | Geankoplis 9.10-2 | outlet gas 37.8 °C, humidity 0.0247 | within 0.6 K and 0.0001 |
| Rotary dryer | NPTEL, module 4, ex. 2.1 | 59.6 °C, 41.3 °C, U·a 115, 1.53 units, 13.8 m | 1 K, 1 K, 2 %; units and length within 8 % |
| Drying times | Geankoplis 9.6-2 and 9.7-2 | 1.85 h, 4.39 h | within 0.01 h |
| Filter | Geankoplis 14.2-1 to 14.2-3 | K, B, 269.7 s, 194 s | within 2 %; 0.1 % |

Differences and limits:

- Rotary dryer: the published design has three zones; this one has a single zone against the saturation temperature, which gives a longer dryer.
- With the Peng–Robinson equation the saturation temperature of air and water comes out 1 to 2 K too high, because the equation gives water a lower vapour pressure. An activity-coefficient or ideal method agrees with the psychrometric wet bulb within 0.5 K.
- Hydrocyclone: Plitt's equations are checked by hand calculation and by the volume balance only. No published case with every input was found.
- Ball mill: the balance is checked against exact solutions; the breakage constants are those of one laboratory mill.
- Washing: compared with the exact series for constant underflow. In Coulson and Richardson 10.3 the liquid held changes with the strength, which the unit does not do.
- No energy balance is checked over the crystalliser, because the property method has no solid phase.
- Not included: hindered settling in the centrifuge, size-dependent bag efficiency, growth and breakage of crystals, zones in the dryer.

## Equipment prices, operating cost and economic risk (T502 to T509)

Data: DOE/NETL-2002/1169, *Process Equipment Cost Estimation*, appendix B (1998, ICARUS), tables 2 to 7; EPA Air Pollution Control Cost Manual, section 5.2, chapter 1. Both are U.S. government works. The numbers were copied from the text of the reports; every point is tested to come back and to cost more installed than purchased.

| Check | Reference | Result |
|---|---|---|
| 5,000 ft² gas-gas exchanger, installed from the factors, item by item | NETL appendix A, 150,245 USD | within 1 USD |
| The same exchanger as printed in appendix B | 62,100 and 141,800 USD | exact (a point of the table) |
| Packed tower absorber, 836 ft² | EPA example, 96,140 USD | exact |
| Yearly cost of that absorber, 12 rows | EPA table 1.6, 423,140 USD | 423,106 USD (the table rounds each row) |
| Mean and variance of the NPV | exact moments of triangular distributions | mean within 0.05 of 150, deviation within 2 % |
| Fully correlated estimates | sum of the quantiles | within 0.2 % |
| NPV, rate of return and payback at the base values | `economics.profitability` | equal |
| Outlet temperature of a preheater at the lowest yearly cost | scan with separately added utilities and capital | within 1 K, cost not higher; a limit on the size binds |

**Two sources side by side.** Purchased shell-and-tube exchangers of 20 to 500 m² by Turton's equation and by NETL differ by less than the accuracy of such estimates (+50/−30 %). At 900 m² Turton is 42 % lower. Vertical vessels at atmospheric pressure differ much more: at 2 m³ NETL is 2.3 times Turton, at 15 m³ 1.3 times. The two do not describe the same scope, and neither was changed. The app shows both.

**Installed costs also disagree inside the report**: small items cost far more installed in appendix B than by the factors of tables 2 to 6 (vessel of 5 m³: 5.9 against 2.2 times the purchased cost).

**Left out because the source is not clear:** installed costs printed below any plausible value (horizontal vessel of 3,000 and 5,000 gal at 15 psig, furnace of 2 MMBtu/h); the inline pump, printed with the numbers of the rotary pump; fan and blower, whose capacity is labelled in gal/min. The spiral plate exchanger falls in price between 700 and 800 ft² as printed.

**Limits.** Pressure factors exist for vessels and tray columns from 15 to 150 psig only; Turton's equations in "Equipment cost" cover higher pressure. Material factors are single numbers without a stated range of size. No present cost index is distributed. Cyclones, precipitators, thickeners, screens, centrifuges, crystallisers, tunnel dryers and fluidised beds still have no price on the flowsheet, and the estimate says so.

## Batch rectifier and batch reactor with feeds (T396 to T406)

| Check | Reference | Result |
|---|---|---|
| Ethanol and water, 50 kmol with 32 %, still and two stages, L/D 2/3, to 4.5 % in the still | 27.21 kmol left, graphical, constant molar overflow (Wankat's example as solved in the course notes of the University of Trieste) | 27.30 kmol (0.3 %; NRTL, energy balance, 5 mol held per stage) |
| Total reflux with constant relative volatility | Fenske's equation | 1e-6 |
| Constant reflux with nearly no holdup | ln(W₀/W) = ∫dx/(x_D − x_W), x_D by stepping equilibrium and operating line | 0.02 % |
| Every run: material, energy | closed balances | 1e-9, 1e-7 to 1e-5 of the heat put in |
| Purity control | setpoint | within 0.003 after the first quarter of the step |
| Liquid on trays and in packing | Francis' weir equation and a laminar film by hand | 12 to 15 % (hand values use one density and flow) |
| Fast equilibrium | flash of the property method: T, vapour, enthalpies | 0.05 K, 0.002, 60 J/mol |
| Best cycle | the same batch calculated with the other tool | product 0.1 % |
| Reactor with a first-order reaction and a feed that stops | exact solution | 1e-6 |
| Wash-out at constant volume | e^(−qt/V) | 0.1 % |
| Cooling by jacket or coil | ∫ n Cp dT/Q(T) = t | 1e-4 |
| Start-up of a cooled reactor for propylene glycol, fed and drained | COMSOL model library (Fogler's CSTR): 337 K, 472 mol/m³ of oxide | 336.9 K, 472 mol/m³, with our own properties |
| Filling a closed vessel with gas | energy balance, enthalpy in and internal energy left | 0.5 J |

Limits: uniform pressure, no vapour holdup, no heat of the metal and no heat losses in the column; one liquid phase (a still that splits into two liquids is not recognised). The published batch case has no holdup and no times, so times and holdups were compared with exact limits only. The best cycle is the best of a constant reflux ratio for one product.

## Dynamic plant with inventories (T471 to T490, T534)

| Check | Reference | Result |
|---|---|---|
| Solver: Robertson's kinetics, Van der Pol (μ = 1000) | SciPy's Radau at tight tolerance; published end value of the Van der Pol test problem | 1e-6; 1e-4 |
| Solver: time of an event | falling body, exact | 1e-10 |
| Distillation column A: 41 stages, steady state | Skogestad's published model: x_D 0.9900, x_B 0.0100 | 0.98999, 0.01000 |
| Column A: slowest pole | −5.1562e-3 1/min | −5.157e-3 1/min |
| Column A: feed 1 % higher, new steady state | 0.9925 and 0.0172 | 0.99249 and 0.01717 |
| Tank emptying through a valve | Torricelli, exact | 1e-4 m |
| Tank heated by a jacket | ∫ n Cp dT/(UA ΔT) = t | 1e-5 |
| Closed vessel, heated; vessel that dries and fills again | separate flashes; the starting state | 1e-3 or better; 1e-3 |
| Gas vessel being filled; two vessels through a valve | internal energy balance; equal pressure at the end | 1 J of 870 kJ; 1e-3 |
| Stirred reactor, first order | exact exponential | 1e-5 |
| Tubular reactor and line in cells | exact (Erlang) front | 2e-4 |
| Dead time in a stream, dead time in a loop | exact shift; stability limit | 1e-3; both sides of the limit |
| PID with derivative filter on a tank | the same loop written separately for SciPy | 2e-5 m |
| Flash drum, column, exchanger and reactor of the examples | the steady-state solver before and after the change | flows 0.2 % or better, compositions 2e-4, temperatures 0.02 K |

**Differences.** A counter-current exchanger split into n mixed cells per side needs more area than the log-mean equation; the UA is refitted so that the start agrees, and the difference falls with 1/n. A tubular reactor in cells starts away from the plug flow result; the tool prints the difference and never hides it.

**Limits.** One liquid phase. Columns: equilibrium stages, total condenser, no side draws. Exchangers and lines are single phase; the tool warns when their contents would boil or condense. Mixers, splitters, heaters, valves, pumps and compressors act at once. Nothing flows backwards, feeds have given flows, and the pressure of a mixing point between vessels is not solved. Rates per catalyst mass and the IAPWS-97 method are not supported. Only column A is a published transient case; no published plant with recycle and complete data was found, so recycles were compared with balances and steady states only.

## Heat transfer campaign (T770 to T808; `engine/tests/test_val_heat_streams.py`, `test_val_heat_equipment.py`)

Which test answers which planned case is in `docs/validation_case_plan.csv`.

| Check | Reference | Limit |
|---|---|---|
| Heat to warm or evaporate 11 fluids, and the outlet of a given duty | reference equations of state (Wolfram ThermodynamicData) | GERG-2008 0.3 %, IF97 0.02 %, SRK 1 % for gases and 4 % with evaporation |
| Exchanger, NTU 0.3 to 8, four ratios of capacity, condensing side | ε–NTU of counter-current flow | 0.004 |
| One shell with two passes; F for 40 random exchangers | ε–NTU of the 1–2 exchanger; Fakheri's equation in `ht` | 0.01; 1e-6 |
| Films in tubes, laminar to turbulent | separate code of `ht` | 1e-9 |
| Natural frequency of a tube | eigenvalue of a pinned beam by finite differences | 1e-4 |
| Enlargement of a chevron plate | length of a sine wave, integrated | 1 % |
| Air side of an air cooler | the same correlation with the properties of air of the reference equation | 1 % |
| Flue gas to 473 and 800 K | reference equations of N₂, O₂, CO₂ and H₂O | 1 % |
| Merkel number | four Chebyshev points of the Cooling Technology Institute | 1 % |
| Two effects with backward feed | worked example of Universiti Teknologi Malaysia: 0.257 kg/s of steam, 6.17 m² | 1 %, 3 % |
| Two four-stream pinch problems | Towler and Sinnott, figure 3.28; NPTEL 103107094 | exact |

**Deviations.** Cubic equations give liquid water too large a heat capacity: 300 to 400 K takes 8 % (PR) and 15 % (SRK) too much heat, and toluene with PR 6 % too little. The app says so when a stream is liquid water (`liquid_water_heat`). Use IF97 for pure water, or the enthalpy of the ideal package beside the cubic equation. Until 24 December 2026 the activity-coefficient packages took 9 % too little for water and 6 % too little for toluene; see the next section.

## Enthalpy of the liquid with activity coefficients (T1260; `engine/tests/test_liquid_enthalpy.py`)

The heat capacity of the liquid comes from its own data, the heat of vaporization from the normal boiling point (`adapters/liquid_enthalpy.py`, D660). Before, both followed from the vapour pressure and the ideal gas.

| Check | Reference | Result |
|---|---|---|
| Water 300 to 400 K, 5 bar; toluene 300 to 370 K, 2 bar; six packages | reference equations of state (Wolfram ThermodynamicData) | 0.02 % and 0.01 %; before −9.2 % and −5.9 % |
| Water to vapour at 450 K, benzene to vapour at 400 K | the same | 0.6 %, −0.2 % |
| Heat capacity at 25 °C of ethanol, n-heptane, acetone, cyclohexane | calorimetry in the NIST WebBook | inside the scatter of three measurements plus 0.5 % |
| Heat of vaporization of water at 1 atm | IF97 | 0.2 % |
| Enthalpy of formation of liquid water | CRC Handbook, by `chemicals` | 0.4 kJ/mol |
| Heat of reaction of propylene oxide and water, all liquid | formation enthalpies in the CRC Handbook: −91.9 kJ/mol | −92.3; before −81.4 |
| cp = ∂h/∂T, ∂s/∂T = cp/T, 120 to 650 K, 120 random mixtures | exact | 1e-4 |

**Limits.** The vapour of these packages is an ideal gas, so heats under pressure are off: propane evaporating at 15 bar takes 6 % too much, methane at 30 bar 7 % too little. Carboxylic acids and hydrogen fluoride form pairs in the vapour; the packages know only the single molecule, and boiling acetic acid takes 39 kJ/mol instead of 24. Components whose liquid heat capacity is a poor estimate (perfluorinated and small inorganic molecules, about 6 % of a sample of 300) keep the older equation. The heat of vaporization of water at 25 °C is 0.5 % low, because the one at 1 atm is exact. Heats of mixing come from the activity parameters, which were fitted to vapour–liquid data, and are not checked here.

**An equation of state with the enthalpy of another method** took the liquid's enthalpy for a superheated vapour (propane at 360 K and 15 bar: 80 % too little heat). The phase is now recognised from the volume.

**GERG-2008 and liquid water (T1261).** Phase and density of water agree with IF97 within 0.3 % at 30 states from 280 to 400 K and 0.1 to 300 bar. Before, the liquid was named a vapour below about 305 K, and at 320 to 350 K and 300 bar the density came out as 310 to 340 kg/m³, a root of the equation between gas and liquid that is no state of water.

**Not compared:** a published Bell–Delaware or plate rating with every input, thermosiphon circulation, condensation between plates (T421).

## Relief devices, headers and letting down (T491, T493, T494, T496 to T499; `engine/tests/test_relief.py`)

| Check | Reference | Result |
|---|---|---|
| Nozzle, ideal gas, choked and not | exact equations | 3e-4 |
| Critical flow factor of methane, 5 points to 1000 psi | NASA TM X-52994, table 6 | 0.1 to 1.1 %; 2.3 % at 450 °R and 1000 psi (Peng and Robinson's equation against that of Vennix and Kobayashi) |
| Omega method | API 520 example as repeated by `polykin`: 2.45e4 mm² | 0.3 % |
| Direct integration against the omega method: boiling water at 10 and 50 bar, propane and butane with 30 % vapour | each other | 1 % |
| Strongly subcooled propane | throat at the vapour pressure | 2 % |
| Gas orifice | equations of API 520 in `fluids`, critical, subcritical and with a disc | 0.1 % |
| Pipe with friction | exact Fanno flow, also choked | 0.1 % |
| Valve with lines | the ideal-gas equations of inlet, nozzle and outlet put one after the other | 0.1 to 0.5 % |
| Header pipe | worked example of midstreamcalculator.com: 100.0 psia at the start | 100.2 psia; the example uses a friction factor of 0.014 instead of 0.0144, and Z of 0.98 |
| Bursting disc, air, 61 ft of pipe | Fike TB8102: 45,066 scfm with Crane's expansion factors | within 3 % |
| Bursting disc, water | Bernoulli's equation; Fike TB8102: 90.78 ft/s | 0.3 %; within 8 % |
| Letting down nitrogen from 150 bar | Haque's experiment I1, data as given with HydDown | see below |
| Insulated gas vessel | isentropic expansion and the time for it | 0.2 %, 0.3 % |
| Propane vessel | stays on the vapour pressure curve; material and energy | 0.2 %; 1e-8 and 1e-5 |
| Dry wall in a pool fire | heat balance of the bare steel | 3 % |

**Nitrogen experiment.** The discharge coefficient was not measured. With the 0.8 that HydDown uses the pressure falls faster than measured (5 % lower after 10 s, a third lower after 79 s); with 0.7 it stays within 7 %. The lowest mean gas temperature is 195 K (190 K with 0.8); the coldest readings were 207 K at the top and 188 K at the bottom.

**Difference to the bulletin for water.** Fike's velocity follows from its own Bernoulli balance, whose equation is not legible in the copy that could be read; ours counts the velocity head at the end once, inside the exit loss.

**Limits.** Homogeneous equilibrium: short nozzles pass more than this, so orifices for flashing liquid come out large. Reacting contents (T492, T500), two-phase flow in relief lines and networks (T501) and headers that change with time (T495) are left out until an independent expert reviews them; the tools refuse a line in which the fluid changes phase. The curves for balanced valves are the generic ones of the standard. The header treats gases as ideal. A vessel has one temperature for vapour and liquid and one through the thickness of the wall, and the strength of the metal is not calculated. The fire values are those that HydDown gives for the Scandpower guideline; the guideline itself and API 521 could not be opened. No published header with several sources and complete data was found.

## Reactor campaign (T734 to T769; `engine/tests/test_val_reactors.py`)

Which test answers which planned case is in `docs/validation_case_plan.csv`.

| Check | Reference | Result |
|---|---|---|
| 2 A → B in a batch, stirred and tubular reactor; reversible; packed bed with pressure drop | Fogler, summary of chapter 5: 90 s, 680.6 and 90.7 dm³, X = 0.9046661 | the printed digits |
| Hydrodemethylation of toluene, Langmuir–Hinshelwood | Fogler's example as worked in the notes CHE-S402 of CSJM University: 14 151 kg stirred, 5910 kg packed, 69 % with pressure drop | stirred exact; packed 5854 kg and 68.2 %, which separate integrations confirm (the notes integrate coarsely) |
| Adiabatic liquid isomerization of butane | Fogler, lecture 14: 1.408 m³ for 50 % | 0.5 points |
| Catalyst that decays over 120 days, three laws | Levenspiel, example 21.2 | conversions 0.0005, means 0.003 |
| Adiabatic temperatures of batch, stirred and conversion reactors | enthalpies of the NIST-JANAF tables | 1 K |
| Constants of the shift reaction, 600 to 1000 K; steam reforming, 900 and 1000 K | JANAF; Wagman et al., J. Res. NBS 34 (1945) 143 | 1 %; 2 % |
| Ammonia constant, 700 to 974 °C at 30 atm | measured by Haber and co-workers | 3 % |
| Activation energy from a table of k | Fogler, example 3-1 | 121.5 kJ/mol, as a straight line gives. The source prints 28.7 kcal/mol (120) and also 116 kJ/mol, which its own table does not give |
| Fluidised bed, oxidation of ammonia | Fogler R12-2 | velocities and exchange 1 % |
| Propagation constants of six monomers | table 1 of Polymers 7 (2015) 1789 | exact |

**Deviations.** Ammonia: the constant is 5 to 7 % below JANAF between 600 and 1000 K, and at 300 atm SRK and PR give 3 to 7 % less ammonia than observed (0.343 against 0.355 at 450 °C); at 600 atm 6 to 8 % less. The fluidised bed converts 17 % where the example calculates 20 % and the experiment gave 22 %: the model has no catalyst in bubbles and clouds.

**Not compared:** a trickle bed or an agitator with every input published, an Eley–Rideal example.

## Hydraulics campaign (T809 to T849; `engine/tests/test_val_hydraulics.py`)

Which test answers which planned case is in `docs/validation_case_plan.csv`.

| Check | Reference | Limit |
|---|---|---|
| Compressor (8 states) and expander (5) at two efficiencies | reference equations of state (Wolfram ThermodynamicData) | GERG-2008 0.1 %, IF97 0.05 %, SRK 1 %, PR 1.6 % |
| Pump, four liquids | the same | 0.2 % water with IF97, 1 % others |
| Outlet temperature of a valve, eight fluids | the same | IF97 0.02 K, GERG-2008 0.05 K, SRK 1.1 K, PR 2.5 K |
| Steam turbine, 25 MPa to 5 kPa and 3.5 MPa to 45 °C | Borgnakke and Sonntag, problems 11.14 and 11.3 | 0.3 %; quality 0.001 |
| Two-stage air compressor with intercooler | the same, problem 11.60: 400 kPa, 141.5 kJ/kg per stage | 0.5 % |
| Isothermal gas line, 20 to 2 bar | Bar-Meir, example 11.17: inlet Mach number 0.0419 | 0.5 % |
| Two loops, six pipes | Hardy Cross example of SUNY Polytechnic Institute | 0.02 ft³/s of 0.2 to 0.8; the printed flows are those after three corrections and our loops close |
| Water and steam lines with IF97 | Darcy's law with IAPWS density and viscosity | 1 % |
| Separator | PetroWiki, example 1: 1.15 ft², 15 in | 0.01 ft² |

**Found and fixed:** the pipe unit stopped with liquid water and IF97; a pump or compressor that lowers the pressure and a valve that raises it gave a result without a word and now warn (`pressure_wrong_way`).

**Deviations.** Peng–Robinson cools expanding gases 1 to 2.5 K too much and cools hydrogen by 0.2 K at 300 K, where it warms by 3 K; SRK is within 1.1 K. IEC 60534 example 3 differs by 3 %.

**Not compared:** a published gas or two-phase network, a measured jet pump.

## Batch, dynamics and relief campaign (T720 to T730, T864 to T884, T994 to T1002; `engine/tests/test_val_batch.py`, `test_val_dynamics.py`, `test_val_relief.py`)

283 of 317 planned cases are linked to tests. 32 wait with their source tasks for an independent expert (T492, T495, T500, T501), and 2 because no second published transient case with all its data could be opened.

- **Dynamics.** Fifteen small plants (tanks, reactors, exchanger, drums, kettle, condenser, gas vessels, column A, level and pressure loops) go through the same checks: at rest at the steady state (1e-5; column A 2e-3, because it starts from a straight profile), closer with a smaller tolerance, balances (1e-6), and one run in two halves (1e-5). Responses are compared with exact solutions (Erlang's distribution, level ramps, series and reversible reactions, dead times) or with the equations written out for SciPy (column A at four other inputs: 2e-5 in the mole fractions; choked and unchoked vessels: 1e-5; blend temperatures: 1e-4 K).
- **Relief.** Flashing flow of boiling water against homogeneous equilibrium with IAPWS-95: the mass flux with Peng and Robinson's equation is 3.0 % low at 5 bar, 4.4 % at 20 bar and 6.4 % at 60 bar, which gives an area that much larger. The liquid volume comes from a density correlation and not from the equation of state; for boiling water ∫v dP and the enthalpy difference to the throat therefore differ by about 11 %. The flux uses ∫v dP.
- **Found and fixed.** (1) An absent component swings around zero within the tolerance; cutting it off there bent the equations, and the exchanger example needed 1,285 steps and 88 s instead of 33 steps and 3 s. (2) A tank that ran empty stopped the integration; now a film of 1e-5 of the first contents stays. (3) A front that left one dead-time line and entered a second one was smeared over a step of the solver; it is now located.

## Columns against plants, tests and other simulators (T395, T526 to T528, T676 to T712, T718, T719, T731 to T733; `engine/tests/test_val_columns.py`)

Six cases are in the Validation Center, the rest in the tests. Nothing was fitted.

| Column | Reference | Result |
|---|---|---|
| Oil absorber, 20 trays, 232 psia, 8 components | field test, Phillips Petroleum (thesis, Oklahoma State University) | nitrogen to propane in the lean gas within 0.8 %; temperatures within 1.8 K; the C5 fraction, 0.5 lbmol/h, comes out too low |
| Oil absorber, 24 trays, 400 psia, 7 components | field test, N.G.A.A. unit 3 (same thesis) | methane 0.9 %, CO₂ 3.5 %, ethane and propane 8 and 9 % too low; temperatures within 2.6 K |
| Isobutane and n-butane, 74 valve trays, 8 components | plant data of Ilme; ChemSep with Peng–Robinson | main products within 0.7 %, two tray temperatures within 0.7 K, one 1.7 K off; impurities 0.6 % where the plant has 0.2 and 0.3 %, because real trays of this size work better than ideal stages. ChemSep: within 0.15 percentage points and 0.7 K |
| Depropanizer, 24 stages, partial condenser, 6 components | CHEMCAD with SRK (Chem. Eng. Educ. 55 (2021) 104) | key components within 2.4 %; condenser 0.9 K, reboiler 1.5 K; K-values of the feed within 6 % |
| Decanter for ethanol, water and cyclohexane, 45 °C | ProSimPlus with Dortmund UNIFAC | water-rich phase within 1e-4 in mass fraction |
| Plant that dries ethanol with cyclohexane: columns of 45 and 25 stages, decanter, two recycles | ProSimPlus with Dortmund UNIFAC | overhead within 0.003 in mass fraction and 2.4 % in flow; ethanol dry in both |
| Sheet packings at total reflux, cyclohexane and n-heptane | HETP measured at FRI and SRP (Distillation & Absorption 2006, paper 22) | within 15 % with the whole surface wetted, Mellapak at 0.33 bar 20 to 25 % too low; 4 % too low to 28 % too tall with the choice "steel sheet" (T1291); 1.6 to 2.1 times too tall with the default for gauze |

- **Inputs that the sources leave open.** The absorber tests give only a molar mass for the oil (223 and 207): it is n-hexadecane and n-pentadecane here. One ideal stage stands for three trays; propane and lighter components do not depend on that. The corrugations of the packings are right-angled, with a height that follows from 250 m²/m³. The splitter gets its measured reboiler duty, because its reflux is 29 K below the boiling point, which the column unit cannot take.
- **Shortcut method, McCabe–Thiele and the column units** are compared with Fenske's, Underwood's, Gilliland's (Molokanov) and Kremser's equations written out in the test, for three mixtures, three feed conditions and several column sizes; stages of the four published columns are flashed again one by one.
- **Stages with two liquids (T1290).** With *Two if they form* the general column splits the liquid of a stage. The split of a symmetric mixture agrees with the binodal found by bisection; for ethanol, benzene and water the decanter finds the same amounts of both liquids on a stage within 0.2 %, and the three-phase flash makes the first vapour within 0.1 K of the stage temperature.
- **Dehydration plant with cyclohexane (T1033).** ProSim's whole flowsheet, closed: a column of 45 stages with a reboiler alone, half of its condensed overhead as reflux, a decanter and a second column that returns its overhead. With the published heat of both reboilers (420,000 and 1,000,000 kcal/h) the ethanol leaves dry, with 0.02 ppm of water by mass; ProSim reports 0.36 ppm. The overhead agrees within 0.003 in every mass fraction and is 2.4 % larger; the recycle from the second column is 1.2 % larger and its temperature agrees within 0.01 K; the water leaves with 99.98 % (99.99 %). An earlier note here said that the published streams cannot close the balance. That was a wrong reading: the stream on the first stage is only one half of the overhead, the other half goes to the decanter.
- **What the source leaves open.** The make-up of cyclohexane, 1 kg/h here; it leaves with the ethanol (0.3 % by mass). A steady plant cannot do without it.
- **Limit of this plant.** The dry column stands beside a wet one with about 12 mol% water in its product. The loop finds the dry one from starting values near it, with enough cyclohexane; from ProSim's smaller overhead it did not settle, with the column in its wet state. Direct substitution and Broyden's method stay in the dry state from farther away than Wegstein's.
- **Two liquids elsewhere (T395).** The other column units calculate one liquid. The stage liquids are tested for stability (Michelsen's tangent plane) and the result carries a warning; the test itself agrees with the measured tie line of 1-butanol and water.
- **Fixed (T1292).** The reflux of the shortcut column is liquid, also when the distillate is partly or wholly vapour.
- **Not found with complete data:** a measured stripper, sieve-tray column, side-draw column, pumparound, reactive column or heteroazeotropic column. The sources we could open show such data only as plots.

## Extractive columns, strippers and internals (T691, T702, T703, T705, T713 to T715, T717; `engine/tests/test_val_internals.py`)

Three cases are in the Validation Center, the rest in the tests. Nothing was fitted.

| System | Reference | Result |
|---|---|---|
| Ethanol dried with ethylene glycol and glycerol together, 20 stages | Aspen Plus with the same NRTL parameters (Gil et al. 2014), four operating points | duties within 2.3 %, ethanol in the distillate within 1e-4, bottoms 0.5 K |
| Ethanol dried with ethylene glycol (35 and 25 stages) and glycerol (35 and 25 stages) | ProSimPlus with the same NRTL parameters (Benyahia et al. 2014) | reboiler duty within 2.1 %, ethanol in the distillate within 0.004 |
| Trichloroethylene stripped from water with air, 2.2 m of 16 mm plastic Pall rings | measured, Gossett (1983), report ESL-TR-81-38 | K_L a 14 to 33 % too high from 10 to 30 °C (Onda's equations). The air rate hardly matters, as measured. The water rate matters here (60 % over the range), and the measurements show no effect |
| Volatility of trichloroethylene in water | the same report | 13 to 15 % higher here (Sander's compilation of 2023) |
| Packed absorber with two liquid feeds | the linear differential equations, solved with matrix exponentials | 0.3 % |
| Water cooled by dry air | heat balance by hand, with the heat of the dissolving gases | 2 % |
| Pressure drop of seven structured packings | Stichlmair's equations by hand | 1e-6 |

- **Inputs that the sources leave open.** Benyahia et al. do not print the distillate rate and the temperature of the solvent: all the ethanol fed and 25 °C are taken. Gossett names the packing only by its size; 350 m²/m³ comes from a maker's catalogue for 15 mm rings. The weep points do not say to which area the air velocity refers; the bubbling area is taken.
- **Found and corrected.** The hydraulics of a packing with nearly no liquid ended in an unexplained error, because the flooding velocity then has no solution. It is now reported like the other cases without a solution.
- **Not found:** flooding and entrainment of valve and bubble-cap trays, a weep rate, a measured packed column with several feeds, and pressure drop constants of structured packings.

## Gases under pressure, two liquids, pH and phase equilibrium (T521, T523 to T525, T547 to T560, T627 to T652, T674, T675; `engine/tests/test_val_phases.py`)

Six cases are in the Validation Center, the rest in the tests. Nothing was fitted.

| System | Reference | Result |
|---|---|---|
| Methane, ethane, n-pentane, dew points from 0.3 to 9.1 MPa | Mørch et al. 2006 | Soave: within 1.4 K from 1.5 to 5.7 MPa; 2.8 K too low at 7.2 and 8.6 K at 9.1 MPa; 2 to 3.5 K too low below 0.7 MPa, where Peng–Robinson and PC-SAFT are as far off |
| CO₂ and water, 298 to 423 K, 2.4 to 17.5 MPa | Hou, Maitland, Trusler 2013 | PSRK: CO₂ in water within 8 %, water in the gas within 10 % up to 3.3 MPa and up to 85 % too high at 17.5 MPa. CPA: water in the gas within 12 % at four of these points, too much CO₂ in the water |
| Water, ethanol, n-hexane, two liquids and vapour, 101.3 kPa | Gomis et al. 2007 | UNIFAC: temperature within 0.7 K, vapour within 0.03; Dortmund: 1.05 K and 0.033. The liquids: ethanol up to 0.045 too low in the hexane phase |
| Natural gas with 11 components, 260 to 350 K, 5 to 20 MPa | Hernández-Gómez et al. 2024 | GERG-2008: density within 0.1 % |
| The same with 3 % hydrogen | same | GERG-2008: density within 0.26 % |
| Carbonate buffer, 0 to 50 °C | IUPAC 2002 | pH 0.012 to 0.021 too low |

- **Second calculation.** Peng–Robinson and Soave (density, fugacity, departure enthalpy) and NRTL, Wilson and UNIQUAC are written out again in the test from their papers; the engine agrees within 1e-4 for the equations of state and 1e-8 in ln γ. Gibbs–Duhem and Gibbs–Helmholtz hold for these and for both UNIFAC methods.
- **Diffusion (T575 to T578; `engine/tests/test_val_diffusion.py`).** Fuller from 200 to 1500 K and 0.1 to 1000 kPa, Chapman–Enskog over the same range, Wilke–Chang and Vignes from 275 to 350 K agree with the equations written out again; the two gas equations agree within 12 % for nitrogen and carbon dioxide.
- **Fixed (T1293).** In a flash of carbon dioxide and water above about 10 MPa the dense gas was taken for a second liquid and vanished from the outlets, with only a balance warning. Two real liquids now leave together with a warning. PSRK also finds the pressure at a given temperature and vapour fraction.
- **Fixed (T1294, T514).** A flash drum calculated one liquid and boiled hexane and water at 309 K instead of 335 K. Every stream is now searched for a second liquid; see the next section.
- **Fixed (T1295).** Bubble pressures at high pressure with PSRK, LKP, BWRS, GERG-2008, PC-SAFT and CPA are tested for equilibrium. Where the answer of `thermo` fails, the engine follows the bubble line from low pressure; above the critical point it says that there is no such state.
- **Not found with complete data:** measurements of petroleum fractions with assay and properties together, and tables of measured ion concentrations in equilibrium. Both parts of T525 and T524 stay with one published example (ASTM conversion) and with pH.

## Two liquids in every stream (T514 to T516; `engine/tests/test_checked_flash.py`, `engine/tests/test_phase_split.py`)

`thermo` finds a second liquid of water and hydrocarbon only sometimes. The engine now searches for it in every stream that can have one.

| Check | Reference | Result |
|---|---|---|
| Phases of hexane–water, benzene–water, butanol–water, 10 states (PR, SRK, NRTL) | lowest Gibbs energy from the convex hull of the single-phase curves, calculated apart from the flash | same number of phases; Gibbs energy within 5e-6 RT |
| 1,354 random states of hexane, benzene and butanol with water, 280 to 470 K, 0.3 to 50 bar, down to 1 ppm of one component | the same | none above the lowest Gibbs energy by more than 1e-7 RT |
| Boiling point of water with hexane, benzene and toluene, 1 atm | temperature where the vapour pressures of the pure components add up to 1 atm | within 0.2 K |
| Flash at given H and S through three phases | the T–P and P–VF answers | H within 1e-2 J/mol; one temperature while three phases exist |
| Drum with hexane and water, UNIFAC, 30 % vapour | three-phase boiling point, solved separately | 334.6 K, within 0.01 K; before 309.3 K |
| T–P, P–VF, P–H and P–S answers of 26 mixtures from bubble to dew point | each other | agree |
| Nitrogen with ammonia and with ethane, 70 to 115 K, 10 to 100 bar (PR, SRK; T1070) | convex hull as above | same phases; Gibbs energy within 5e-6 RT |
| 482 random states of nitrogen or methane with ammonia, ethane, hexane or water, 65 to 200 K, 1 to 200 bar (PR, SRK; T1070) | convex hull as above | none above the lowest Gibbs energy by more than 1e-6 RT |
| Hydrogen, nitrogen and ammonia, 65 to 180 K, 10 and 100 bar (PR, SRK; T1070) | tangent plane over a grid of compositions for both models | no phase is missing; before, the nitrogen-rich liquid was, up to 0.45 RT above the equilibrium |
| The same at 100 bar, 200 and 240 K, vapour fraction given (T1070) | the T–P answer | temperature within 1e-3 K; before up to 95 K off, with phases that did not add up to the mixture |
| About 3,000 random states of hexane, water and methane with NRTL, 125 to 170 K, 0.2 to 10 bar (T1070) | whether the search for the phases settles | all but 1; before about 1 in 100 did not, and one liquid was returned |

**One vapour fraction, many temperatures.** Hydrogen, nitrogen and ammonia at 1 bar have all ammonia in the liquid and all the rest in the gas from about 85 to 130 K. The vapour fraction stays the same to six digits, so a flash at that fraction may return any of these temperatures. Both answers of the earlier scan are right there; give the temperature instead. Ammonia is solid at these temperatures, which the flowsheet reports (D763).

**Not covered.** The cubic equations give mutual solubilities of water and hydrocarbon that are far too low in the water phase; the number of phases and the boiling point do not depend on that. Columns still calculate one liquid per stage (T1290).

## All streams as unknowns (T286, T511, T512; `engine/tests/test_unit_equations.py`)

| Check | Reference | Result |
|---|---|---|
| Row of 10 coupled sections, 100 units | linear balances solved without the engine | component flows within 1e-7 |
| HDA plant, CO₂ membranes | solution at the recycle streams, sequential solver | same flows within 1e-6 |
| Derivatives of mixer, splitters, heater, valve and flash, gases (Peng–Robinson) and ethanol–water (NRTL) | inlets moved by a little | agree within 2e-4 of the scale |
| Whole Jacobian of the HDA loop with three design targets | residuals moved in every unknown | agree within 2e-3 |
| Derivatives of a flash with two and three phases and with an absent component | flashes at moved inputs | agree within 1e-5 |

Time for a cold start, one core, recycle streams against all streams as unknowns: 200 coupled units 13.9 s against 2.1 s; five HDA loops with flashes and compressors 17 s against 11 s; the HDA example 1.2 s for both.

## Solids and salt solutions in the simultaneous solver (T519, T347, T351; `engine/tests/test_simultaneous_solids.py`, `test_brine_flowsheets.py`)

| Check | Reference | Result |
|---|---|---|
| Crusher in closed circuit with a screen, crystalliser with filter and mother liquor recycle | sequential solver | flows of fluid and solids within 1e-6, both kinds of unknowns |
| Product size of the crusher for 1 kg/s back from the screen | sequential solver at that size | within 1e-6 |
| Slurry heated in a loop | heat balance by hand | within 2 % |
| Salt works: evaporator, crystalliser, filter, recycle; NaCl, and NaCl with KCl | balance of each component, repeated passes | 1e-7; 1e-6 |
| All mother liquor back | all salt of the feed leaves as cake | within 1e-7 |
| Mixed brine cooled from 95 to 25 °C | only KCl settles, as in the hot leaching of potash | yes |
| Heat of solution at infinite dilution, 25 °C | CRC Handbook: NaCl 3.88, KCl 17.22 kJ/mol | 3.88 and 16.9 kJ/mol, from the enthalpies of formation since T359 (3.74 and 18.3 from the slope of the solubility constants before) |
| Heat of a stage with and without crystals, 280 to 360 K | `calc/electrolyte_flash.py`, another path with the same activity model | within 3 % |

Not checked: measured heats of whole evaporators. The heat capacity of nearly saturated hot solutions lies slightly beyond the range of Laliberté's fit.

## pH, reactions and precipitation in flowsheets (T359; suites T654, T658, T666; `engine/tests/test_ph_flowsheets.py`)

| Check | Reference | Result |
|---|---|---|
| Buffer of 0.025 mol/kg NaHCO₃ and Na₂CO₃, made of bicarbonate and caustic soda in a mixer, 0 to 50 °C | OIML R 54 (1981); NIST SRM 191d | pH within 0.025 |
| pH of water at 25 and 60 °C | IAPWS R11-07 | within 0.02 |
| Duty of dilute neutralisations at 25 °C: HCl, NaHCO₃ and CO₂ with NaOH | CODATA enthalpies of formation of the species that appear and vanish | within 2.5 % (ion product of water: −56.4 against −55.8 kJ/mol) |
| 1 mol/kg HCl with 1 mol/kg NaOH, adiabatic | 55.8 kJ and the heat capacity of the salt water | 7.0 K, within 3 % |
| Heats of solution of nine salts | enthalpies of formation against the slope of the solubility constant, two kinds of measurement | within 1 to 2.5 kJ/mol; Na₂SO₄·10H₂O 79.0 against 73.5 |
| Na₂SO₄·10H₂O loses its water | 32.374 °C, Magin et al., J. Res. NBS 86 (1981) 181 | 33.1 °C |
| Mother liquor of Na₂SO₄, K₂SO₄, MgSO₄ and KNO₃, 10 to 80 °C, ten points | handbook solubilities as listed in Wikipedia, "Solubility table"; nothing was fitted to them for these salts | within 5 % |
| Gypsum from acid and lime, Mg(OH)₂, CaCO₃, CO₂ in caustic soda, Na₂SO₄ with NaCl; 25 and 50 °C | PHREEQC 3 with an earlier edition of the same Pitzer data: another program, not another measurement | pH within 0.1, crystals within 1 %, main ions within 2 % |
| 80 random mixers, coolers and duties of eight chemical systems; loop with neutralisation | balance of mass, ions, charge and heat | 1e-9; loop 1e-8 |
| The same loop with recycle streams and with all streams as unknowns | repeated passes | 1e-6 |

Known limits: KNO₃ has no crystals above 70 °C; the heats of crystallisation of natron, MgCl₂·6H₂O, Ca(NO₃)₂·4H₂O and MgSO₄ with one or six waters come from the slope of the solubility and are marked as estimates. Gases and double salts follow in the next section. No measured plant was compared.

## Gases and double salts of salt flowsheets (T1340 to T1342; `engine/tests/test_salt_gas.py`, `engine/tests/test_double_salts.py`)

| Check | Reference | Result |
|---|---|---|
| CO₂ in water, nine points, 288 to 323 K, 1 to 4.7 bar | J. Chem. Thermodyn. 2007, 10.1016/j.jct.2007.05.013; Fluid Phase Equilib. 2006, 10.1016/j.fluid.2006.04.017 | within 5 % |
| Pressure over ammonia in water, 19 points, 293 to 353 K, up to 25 mol/kg | J. Chem. Eng. Data 2004, 10.1021/je049708+ | within 10 %, mean within 3 % |
| Pressure over NaHCO₃ with CO₂, 11 points, 313 to 333 K | J. Chem. Eng. Data 2011, 10.1021/je1011168; its points scatter by some 10 % | mean within 5 %, largest 30 % |
| Heats of dissolution of CO₂ and NH₃ | enthalpies of formation against the slope of Henry's constant, Sander 2023 | within 2 kJ/mol |
| Steam from hot water in a drum | IAPWS | within 1 % |
| Four salts at once in the system Na, K, Mg with Cl, SO₄ at 25 °C, eight invariant points | U.S. Geological Survey Professional Paper 440-Y, table 13 | every saturation index within 0.2 (log₁₀), vapour pressure within 9 % |
| K₂SO₄ in water with syngenite and gypsum, 40 °C | US patent 4554139: about 4 % | 4.1 % |
| pH target with every stream as an unknown, 18 starts, targets and recycles | sequential solver | all converge to the same answer (five are tests) |
| Random drums, soda and ammonia loops | balance of mass, ions, charge and heat; equal partial pressures | 1e-8, loops 1e-7 |

Measured limits: ammonia above 30 mol/kg, pressure 19 % too high (median); ammonia over free NaOH or KOH, 10 to 25 % too high below 2 mol/kg of the alkali and 1.4 to 1.7 times at 2 to 4 mol/kg; CO₂ over NaCl brines of 1 to 6 mol/kg at 30 to 300 bar, salting-out 9 to 15 % too weak, CaCl₂ worse. K₂SO₄ with syngenite and gypsum at 100 °C: 8 % against 11 %.

Not used in the tests: five more points of the USGS table, which miss by up to one log₁₀ unit; the scan is hard to read and kieserite settles slowly in the laboratory. ThermoML sets for CO₂ in brines and K₂CO₃ that contradict the others.

Not calculated: crystals of varying composition (T1348), carbamate (T1349), and the double salts darapskite, burkeite, gaylussite and pirssonite. The constants of bloedite, schoenite, leonite, kainite and trona are known for 10 to 40 °C only. The CAS numbers of bloedite and leonite could not be confirmed in an open list.

## Membranes and adsorption (T450 to T455)

Tests: `engine/tests/test_membranes.py`, `engine/tests/test_adsorption.py`; six cases in the Validation Center.

| Check | Reference | Result |
|---|---|---|
| Three gases, mixed cell: six mole fractions, 354 m² | Geankoplis, example 13.5-1 | within 0.0001 and 0.01 % |
| Oxygen from air, mixed and cross flow | Geankoplis, examples 13.4-2 and 13.6-1 (hand integration) | y within 0.001, area within 0.4 % |
| Leanest reject of a mixed cell | Geankoplis, example 13.4-3, 0.1932 and 0.28 | within 0.001 |
| Two-stage CO₂ plant with a recycle | Alabid and Dinca (2023), calculated with CHEMCAD | captured CO₂ 0.05 %, CO₂ to the stack 1.3 %, nitrogen 0.1 %; the small nitrogen flow in the product 11 % and the recycle 7 % off |
| Pressure drop in hollow fibres | marching solution written in the test | 2 % (viscosity of nitrogen from NIST) |
| Osmotic pressure of 0.1 mol/kg NaCl | Geankoplis, example 13.9-1, 4.88 atm (van 't Hoff) | within 0.01 atm |
| Water flux and rejection | Geankoplis, example 13.10-1 | 0.3 %; 0.001 |
| Brackish water plant, measured: recovery 70.1 %, rejection 95.5 % | Al-Obaidi et al. (2018) | 71.2 % and 95.2 % |
| Area for a salt that cannot pass | integral of dV/(ΔP − π) | 1e-4 |
| Methane with nitrogen on activated carbon, measured, 8 points | Gasem and Robinson (2001), DOE | total 2 to 7 % low; larger component within 14 % |
| Methane with CO₂, 8 points | the same | total within 3 %; larger component within 9 % |
| Ideal adsorbed solution, 25 random mixtures | numerical integrals of the pure isotherms | 1e-5 |
| Breakthrough of a trace component | the second-order solution of `separation.py` | 2 % |
| Two fronts, plateau above the feed | balances over a front | 1 % |

Limits and what is not checked:

- The two-stage paper does not state the flow pattern, the permeate pressure and the permeance of oxygen. Counter-current flow at 1.013 bar was taken because it is the usual module; the other patterns capture 12 to 47 % less CO₂.
- Permeances do not depend on pressure, temperature or the other gases. There is no sweep gas.
- Reverse osmosis: one osmotic coefficient for all solutes, volumes of pure water, no scaling and no correlation for the film coefficient. The film coefficient of the measured plant was read as the middle of the paper's figures.
- The minor component of a mixture is predicted worse than the total: nitrogen beside methane is up to 12 % off, CO₂ beside much methane up to 32 %. The extended Langmuir equation is worse for methane beside CO₂ (20 % on average against 6 %).
- **Adsorption beds are the best case:** the bed is at the feed temperature while it adsorbs, and regeneration reaches equilibrium. No published cycle with every input was found, so the unit is checked by balances, by hand calculations of the heat and by its limits only.

## Water treatment sources (T1532)

The [single-effect seawater sizing case](../validation/evaporator-seawater-single.case.json) uses El-Dessouky and Ettouney, Chapter 2, Example 1, with IF97 steam and the book's bulk seawater specifications. Area, steam flow and heat input agree within 0.180% against limits of 2% plus rounding. Steam economy differs by 0.000760 kg/kg against a limit of 0.025 kg/kg. The focused evaporator test checks total mass, salt and first-law closure. The species-resolved flowsheet needs a documented feed composition and pressure.

The matched Al-Obaidi first-pass RO replay remains partial. Table 4's flows and recovery do not reconcile, the paired outlet salinities are absent, and Table 3 labels the solute permeability NDMA. See the [source audit and fixed limits](../validation/T1532.md) for the remaining transport and stream data.

## Equipment against measurements (T529 to T533, T536; `engine/tests/test_measured_equipment.py`)

The predictions use only the inputs that the source states. Misses are part of the tests with their size.

| Equipment | Measurement | Result |
|---|---|---|
| Packed bed, ammonia synthesis | 84 gas samples along a bed at 10 to 80 bar and 346 to 450 °C, doi 10.1039/d4se00254g | root mean square error 0.47 % NH₃, largest 1.3 %; the authors' own program reaches 0.43 % |
| Fluidised bed, ammonia oxidation | Massimilla and Johnstone, conversion 22 % (in Fogler, example R12-2) | 17.4 %; Fogler by hand 20 % |
| Shell and tube, two molten salts | Molten Salt Reactor Experiment, U = 656 Btu/(h ft² °F), ORNL-TM-3002 | Kern 621 (−5 %), Bell–Delaware 709 (+8 %) |
| Water in plain tubes | OTEC evaporator, Argonne: film 1295 Btu/(h ft² °F), 4.0 psi | film −21 %; 2.9 psi without nozzles and heads |
| Compressor stage, air | NASA TP-1974, eight points from 50 to 100 % speed | temperature behind the stage within 0.5 K |
| Similarity laws, compressor | the same stage at 80 % speed, from the line at 100 % | pressure ratio +1.0 %, temperature rise +5.8 % |
| Affinity laws, pump | ORNL-TM-79, 11-inch impeller at two speeds in water | head within 1 %, efficiency within 0.022 |
| Two phases, level 1-inch pipe | 53 runs with air and water, Gossage, Georgia Tech (1957) | calculated over measured drop, mean (range): Beggs–Brill 1.34 (1.04 to 1.96), Lockhart–Martinelli 0.82 (0.63 to 1.08), Friedel 1.38, Chisholm 1.52, Müller-Steinhagen–Heck 1.57 |
| Cyclone | Texas A&M, 0.15 m, 15 velocities, four dusts | above 10 m/s the drop is 13 to 33 % high; cut size 3.3 µm against 2.7 to 4.4 µm |
| Hydrocyclone, 250 mm | Rajamani and Devulapalli (1994), two outlets | drop +11 % and +64 %; flow to the underflow 1.7 to 1.9 times the measured one |
| Purchase prices | contractor's figures in NREL/SR-510-39943 (2002 dollars) | drum of 331 m³ −5 %; compressor of 1.2 MW −47 %; compressor of 3 MW −75 %; drum of 3.3 m³ −85 % (Turton), −64 % (DOE/NETL) |

What this means:

- **Beggs–Brill, the method the piping page opens with, errs on the safe side** in a small level pipe. Lockhart–Martinelli is closer and errs on the other side. Vertical and large pipes were not compared.
- **Plitt's hydrocyclone** should not be used for the split of a dilute slurry without a test; the `cut_factor` of the unit corrects the cut only.
- **Prices of small vessels and of compressors** are far below what a contractor quoted. The small drum of the source weighs 9 t, so it is a much heavier vessel than the equation means; for the compressors, the quoted scope (driver, skid) is not stated. A price from the app remains an order of magnitude.
- The pump speeds are not readable in the scan. The ratio that fits the heads, 0.886, is that of two speeds named in the text (1150 and 1300 rev/min, 0.885).
- The rate constants of the ammonia case were fitted by its authors to the same measurements, and the efficiency of the compressor stage was calculated from the same temperatures. These two check our integration and energy balance, not the constants.
- The baffle cut of the salt exchanger (25 %) is assumed; Kern's equation does not use it.

**Looked for and not used:** field tests of two gas compressors (the stated efficiency does not follow from the stated temperatures), a flow-boiling and a slug-flow study with results in figures only, shell-side tests with values in figures only. No measured case with every input was found for a trickle bed, bag filter, precipitator or thickener.

## Solids, costs and economics at second conditions (T885 to T940; `engine/tests/test_val_solids.py`, `engine/tests/test_val_economics.py`)

| Check | Reference | Tolerance |
|---|---|---|
| NPV and IRR of ten equal years; of seven rising years | OpenStax, Principles of Finance, section 16.6: 121,685.07 and 13.43 %; 26,947 and 27.7 % | 0.005 and 0.005 points; 0.5 and 0.05 points |
| IRR after 2, 4 and 5 years | Example of Excel's IRR function: −44.4 %, −2.1 %, 8.7 % | 0.05 points |
| Sum-of-years and double-declining depreciation | Examples of Excel's SYD and DDB functions | 0.005 |
| MACRS for 3, 10, 15 and 20 years | IRS Publication 946, table A-1 | 0.015 points (the table is rounded) |
| Cash flow, loan and tax of random plants | The same flows from a second program; IRR from the roots of the polynomial | 1e-6 |
| Item, module and plant costs | The correlations with constants entered again | 1e-6 |
| Uncertainty of the NPV | 400,000 random samples | 2 (NPV), 0.01 (chance of loss) |
| Crystals, washing, recycles, screens, dryers, filters | Linear balances, series and integrals worked out in the test | 1e-6 to 2 % |
| Drop and cut of cyclones and hydrocyclones, speed of a centrifuge | Exponents of the published laws | exact to 6 % |

`docs/validation_case_plan.csv` names the test of each of the 300 cases.

## Gas treating and dry ice (T352 to T354, T356, T357)

Tests: `engine/tests/test_acid_gas.py`, `test_glycol.py`, `test_solid_flash.py`; three cases in the Validation Center.

| Check | Reference | Result |
|---|---|---|
| CO₂ and H₂S together over 15.3 % MEA and 2.0 mol/L DEA, 40 °C, 12 points | the same model in another program (dissertation, UFSCar) | within 1.2 % |
| The same points | measurements (Kent and Eisenberg; Lal, Otto and Mather) | pressures within 30 % |
| CO₂ over 15 % MEA at 40, 80 and 120 °C, 13 points | Wagner et al. (2013), NIST ThermoML | loading within 0.05; pressure 0.80 to 1.06 of the measured one above 9 kPa, down to 0.30 for the leanest hot solutions |
| H₂S over MEA (40, 100 °C) and DEA (50 °C) | IUPAC Solubility Data Series 32 | loading within 0.13; 0.17 too high over DEA at 6.9 bar |
| CO₂ over MDEA, 40 °C, 1 to 24 bar | measurements quoted by Suleman et al. (2021), not used in the fit | loading −12 % to +7 % |
| Ammonia over sour water, 80 °C, 5 solutions | the program of the EPA report, table 24 | the printed digits |
| K-values of traces at pH 8.5, 20 psia | the same report, table 17 | NH₃ and H₂S 0.3 %, CO₂ 10 % (its amount has two digits, and the sample holds an acid we leave out) |
| Dilute NH₃, CO₂, H₂S in water, 25 °C | Sander (2023) | within 10 % |
| Water at infinite dilution in TEG, 300 to 378 K, 9 points | measurements in the review at hrcak.srce.hr/83728 | within 3.5 % |
| Dew points over 95 to 99.99 % TEG, 7 points | values collected by a review at core.ac.uk/158828048 | within 2 K |
| Boiling points of TEG with water at 50, 70 and 85 kPa, 11 points | Chouireb et al. (2018), Mostafazadeh et al. (2009), NIST ThermoML | within 2 K |
| Frost points of CO₂ in methane, 17 points, 3 to 44 bar | Zhang et al. (2011), NIST ThermoML | within 1.25 K with Peng–Robinson and with SRK |
| Sublimation pressure 155 to 195 K; heat at 195 K | Giauque and Egan (1937), NIST WebBook | 1.2 %; 2 % |
| Naphthalene from benzene | the solid–liquid tool | 1e-5 K |
| Every tool | material, charge, equal fugacities, heat back to the same temperature | rounding |

Limits and what is not checked:

- **Kent and Eisenberg's model takes concentrations as activities.** Small loadings at high temperature are the worst: the pressure can be a third of the measured one, so the cleanest gas a lean solution allows is uncertain by the same factor.
- **MDEA** rests on five pressures of CO₂. H₂S over MDEA was not compared: no table with numbers could be opened (T1282).
- The absorber is one balance with equilibrium at the bottom and a check at the top. It has no stages, rates or temperature profile.
- **Sour water** was compared with the authors' program, not with measurements: the tables of measurements are not readable in the scan. The author's own averages are 11 % at low and 29 % at high temperature.
- **TEG with little water:** the two series of boiling points contradict each other by more than 10 K below 0.45 mole fraction of water; our equation lies between them. No measured water content of dried gas was compared. The gas counts as methane, and water in methane from GERG-2008 was not compared with measurements here.
- Dew points of charts hold for low pressure. At 41 bar the calculated ones are 1.5 to 2.7 K below them, because the fugacity of water in the gas changes with temperature.
- **Dry ice from liquid methane** is compared in the next section.
## Freeze-out drum (T1301)

Tests: `engine/tests/test_freeze_out.py`. Nothing was fitted.

| Check | Reference | Result |
|---|---|---|
| CO₂ left in flue gas at 1 atm, 155 and 160 K, feeds of 5, 15 and 40 % | sublimation pressures of Giauque and Egan (1937, NIST WebBook), ideal gas | within 3.5 % |
| Heat from gas at 300 K to dry ice at 194.6 K | their calorimeter (25.2 kJ/mol) and heat capacities of NIST-JANAF | within 1.5 % |
| Entropy of sublimation | ΔH/T at equilibrium | 1e-4 |
| Naphthalene from benzene, 290 and 305 K | ideal solubility with NIST WebBook data | within 1 % |
| Temperature or heat given, twice the flow, loop, all streams as unknowns | each other | 1e-3 K, 1e-9, 1e-5 |

Not checked: a measured drum. The crystals are taken as dry; liquid between them, growth and plugging are not calculated.

## Gas, two liquids and solids together (T358, T665)

Tests: `engine/tests/test_val_four_phases.py`, `test_solid_flash.py`; two cases in the Validation Center. Nothing was fitted.

| Check | Reference | Result |
|---|---|---|
| Lauric acid that freezes from a liquid under CO₂, 0.7 to 5.2 MPa | Verónico-Sánchez et al. (2016), NIST ThermoML | PSRK: within 0.8 K, where the gas lowers the freezing point by up to 15 K |
| The same line at 5.8 and 5.95 MPa | the same | 1.8 to 2.6 K too high |
| Solid, two liquids and gas at one temperature | the same, 296.6 K | 298.4 K |
| CO₂ in liquid methane, with nitrogen or ethane, beside dry ice and gas, 124 to 170 K | Shen et al. (2012), NIST ThermoML | Peng–Robinson: pressure within 5 %, dissolved CO₂ 20 to 60 % too much |
| Seven states with one to three solids and up to two liquids | the lowest Gibbs energy on a grid of compositions, by linear programming | the same phases; energy 0 to 0.01 RT lower than on the grid |
| 360 random states of six mixtures | material, equal fugacities, no solid left out | 1e-8 |
| Heat at a eutectic | half of the melting, by hand | 0.1 % |
| Sublimation pressure from 120 to 150 K | a fit of Mars data that is not used here | within 2 % after the correction below |

- **CO₂ in cold liquid methane.** The k_ij of the data base (0.0978) comes from vapour and liquid at higher temperature. With 0.12 the four points of methane agree within 12 %, and the frost points of the gas do not move. The parameter was not changed; it can be entered under the binary parameters.
- **Found and corrected.** The curve of the dry ice pressure ends at 154 K and was refused below. Extended as it is, it would be 8 % low at 124 K and 19 % low at 112 K. Below 154 K the polynomial of Fray and Schmitt (2009) is used. One solid that would not melt at the upper end of its curve no longer stops the calculation for the others.
- **Not covered:** mixed crystals, hydrates and compounds, and more than two liquids.

## Electrolyte parameters, evaporation with heat and speciation (T346, T348 to T350)

Tests: `engine/tests/test_electrolyte_fit.py`, `test_electrolyte_flash.py`, `test_speciation.py`; two cases in the Validation Center.

| Check | Reference | Result |
|---|---|---|
| Electrolyte NRTL of 17 salts, acids and bases at 25 °C, up to 6 mol/kg | Hamer and Wu (1972) | φ within 7 %, γ± within 11 %; the worst are HBr, LiBr and LiCl. A fit, so not independent |
| Five of the new salts at 1 and 2 mol/kg | our Pitzer model, another fit | within 6 % |
| The fit of NaCl and KCl | the published values of Chen and Evans (1986) | τ within 0.08 |
| Pitzer parameters of NaCl from the same table | Pitzer and Mayorga (1973): 0.0765, 0.2664, 0.00127 | within 0.006 |
| 95 % intervals | 300 sets of made-up points with known scatter | hold the true value in 90 to 99 % |
| Boiling saturated NaCl at 0.982 and 0.990 bar | Rard (2005): 107.4 to 107.9 °C, uncertainty 0.5 °C | 107.7 and 108.0 °C |
| Vapour pressure over 0.5 and 1 mol/kg NaCl, 100 °C | Haas (1976) | within 0.2 % |
| Heat of solution at infinite dilution, 25 °C, from the change of the solubility constants | NaCl 3.85 kJ/mol (Archer 1992), KCl 17.2 kJ/mol (Parker 1965) | 3.74 and 18.3 kJ/mol |
| pH of the carbonate standard, 0 to 50 °C, 11 temperatures | OIML R 54, NIST SRM 191d | 0.01 to 0.02 low |
| pH of lime water saturated at 25 °C, 0 to 60 °C, 13 temperatures | OIML R 54 | 0.02 to 0.055 high |
| Charge, elements and mass action of 25 random mixtures; masses and heat of evaporation | evaluated again outside the solver | rounding |

Limits and what is not checked:

- **Electrolyte NRTL at 25 °C only**, and its mixtures are not fitted. Beyond the molality of the fit it warns.
- **Heats** of dilution at other temperatures and heats of evaporation were not compared with calorimetry. The heat capacity is Laliberté's correlation; without data for a substance or above its range the heat is left out.
- **KNO₃ and other salts whose Pitzer data hold only at 25 °C** boil wrongly when saturated: the model finds no boiling point for 20 mol/kg KNO₃, where Rard measured about 115 °C for the saturated solution.
- **Heat of the second dissociation of sulfuric acid:** 16.1 kJ/mol from the constants of the model, 22 kJ/mol from the enthalpies of formation in our own table. Heats of solutions with free sulfuric acid are less certain; those of water and bicarbonate agree within 1 and 3 %.
- Only water evaporates; HCl, NH₃ and CO₂ stay in the liquid, with a warning.

## Process control campaign (T850 to T863; `engine/tests/test_val_control.py`, `test_control.py`, `test_dynamics.py`)

All 126 planned cases are linked to tests. The reference is never the engine's own step scheme.

| Check | Reference | Tolerance |
|---|---|---|
| Single loop: 24 combinations of rule, mode and process, with a setpoint and a load step | inverse Laplace transform of the closed loop, dead time exact | 0.5 % of the step for P and PI, 2 % for PID |
| Integrated error of seven PI settings | Skogestad and Grimholt, chapter 5 of "PID Control in the Third Millennium" | 2 % (the settings are printed to two or three digits) |
| Gain and phase margins of the SIMC rule | the same: 3.14 and 61.4°, integrating process 2.96 and 46.9° | 0.006 and 0.06° |
| SIMC settings, PI and PID | the same, example E2 | 6e-4 |
| Ziegler and Nichols, both methods | lecture of F.-L. Lian (National Taiwan University), heat exchanger of examples 4.8 and 4.9 | last printed digit |
| Cohen and Coon | a worked example (zeroandspan.com), and the aim of the rule: the slowest swing decays to a quarter per period | 0.05; 0.03 |
| Flowsheet with vessels and 17 controllers: PI, cascade, feedforward, split range, actuator and sensor lags, dead time | inverse Laplace transform; at limits SciPy with the written-out equations | below |
| Ramps, hold-up, recycle | exact solutions of the first order | 1e-6; recycle 0.02 mol/s of 75 |
| Overshoot, settling time, integrated error | formulas of the second-order system and of a decaying cosine | 1e-4; 0.006 s; 1e-5 |

- **Steps of the dynamic flowsheet.** A controller acts once per step, so its first move comes one step late. At steps of 6 s and residence times of 20 and 100 s a stream is off by up to 12 % of the disturbance for a moment; the error halves with the step. Without a controller it falls with the square of the step.
- **Found and fixed.** (1) A move of a controller entered the vessels as a slope carried on from the step before: responses were twice as far off, the material balance was off by 0.04 %, and a cascade that settles by theory diverged. The inflow is now calculated again after a move, which costs one more solution of the flowsheet per step. (2) The margins of a single loop were reported as unlimited when the time constant was more than about 67,000 dead times. (3) The steps of the single loop are five times finer: the error of PID falls from 3 % to below 2 %. (4) The dead time of a sensor was rounded to whole steps. (5) A controlled value that comes back to its start was given an overshoot of thousands of per cent; it has none now.
- **Not compared:** a measured response of a plant.

## Large flowsheets and the solver (T513, T517, T518, T520, T535, T1024, T1230; T957 to T973; `engine/tests/test_large_flowsheets.py`, `test_val_solver.py`, `test_steady_states.py`, `test_val_optimize.py`)

`engine/scripts/large_flowsheets.py` draws a row of plant sections of ten units each (mixers, heater, reactor, splitters). Every section has a gas recycle of its own and exchanges gas and liquid with its neighbours, so the whole row is one loop. At fixed temperatures the component balances are linear; numpy solves them without the engine.

| Units | Streams cut | Share of gas that returns | Passes before → now | Time before → now | Largest error of a component flow |
|---|---|---|---|---|---|
| 48 | 5 | 0.7 | 17 → 17 | 2.3 → 1.7 s | 5e-10 |
| 98 | 10 | 0.7 | 20 → 20 | 2.6 → 2.1 s | 1e-8 |
| 198 | 20 | 0.7 | 27 → 27 | 8.1 → 5.4 s | 1e-8 |
| 48 | 5 | 0.95 | 23 → 23 | 2.2 → 1.5 s | 5e-8 |
| 98 | 10 | 0.95 | 36 → 34 | 8.5 → 4.7 s | 3e-8 |
| 198 | 20 | 0.95 | 51 → 47 | 25.9 → 14.6 s | 1e-8 |

Wegstein's method, native Python, both versions run at the same time on one machine; the errors are shares of the flow of the stream. Drawing: finding the way of all 236 pipes of the 198 units took 120 to 165 ms and takes about 80 ms, and moving a unit now looks for a new way only for the pipes near it. `web/e2e/large.spec.ts` draws, moves and solves the three sizes in a browser on every pull request.

| Check | Reference | Result |
|---|---|---|
| Direct substitution, Wegstein, Broyden and Newton, one by one | closed forms of a mixer and a splitter (up to 95 % returned), nested loops, a flash loop, a linear map, the balances above | the same steady state; substitution loses the share that theory gives |
| The same plant cut at twice as many streams, lists reversed | the balances above | 1e-6; before, one of these plants stopped with "enthalpy below the temperature range" |
| Coupled hydrodealkylation loops with flashes and compressors | Wegstein, Broyden and the simultaneous solver against each other; carbon rings of the feed | flows 1e-5, rings 1e-6 |
| Sparse solution of the balances, 48 to 25,000 units | a solution that was chosen beforehand | 1e-13; the time grows with the size (1 to 22 ms), LAPACK needs 190 ms at 2,000 unknowns |
| Adiabatic stirred tank, ethylene in hydrogen | three states from separate enthalpy integrals and a grid | 0.5 K at the outlet |
| Cooled tank, two reactions in series (T1230) | Fogler, example 12-6, open tutorial: five steady states; crossings of its two curves | five, within 0.001 K |
| Adiabatic tank, acetylene to ethylene to ethane (T1230) | five, three and one state for three feeds from separate enthalpy integrals and a grid | 0.5 K at the outlet |
| Column for methanol and propanol, given mass of reflux and heat (T1230; `test_column_states.py`) | Jacobsen and Skogestad (1991), table 2: five states at three refluxes, three of them at one reflux | D and L within 0.003, y_D within 0.002, x_B 0.1038 and 0.2339 against 0.104 and 0.233 |
| Column for acetone, heptane and benzene at high reflux (T1230) | the curve turns where the azeotrope carries away all the acetone, D = 90/x_az (Bekiaris et al., 1993) | 0.02 % with 46 stages, 0.4 % with 20; three states below the turn, one above |
| Adiabatic tube with 60 % returned | three states from a separate integration of the tube | 0.5 K; the search finds all three |
| Optimiser: small and narrow allowed regions, almost an equation, curved valley, two valleys, objective times 1e-6 and 1e6 | solutions by hand | 1e-4 in general; Rosenbrock's valley ends at 2e-4 instead of 0 (before: 5e-3) |

**Limits.** Newton's method on the tear streams needs one pass per unknown and is meant for small loops: 20 streams with four components are 120 passes for each step. The search for steady states starts from 13 temperatures of the tear streams and proves nothing about states that no start leads to. The search of a column follows one curve between half and one and a half times one specification: a state on a curve of its own is not found. A tank with several reactions is followed along its temperature; states that share one temperature (a reaction that its product speeds up) are not told apart. The columns of Bekiaris et al. could not be compared number by number, because their feed trays and their Van Laar constants are not legible in the open copy; no published reactive column with several states and every input was found. No published plant with several coupled recycles and every input was found.

## Density, viscosity, conductivity and surface tension (T374, T375, T376; `engine/tests/test_transport.py`)

`adapters/transport.py` (D662) replaces the mixing and pressure rules; the correlations of the pure components stay. Results against reference equations of state and transport (Wolfram ThermodynamicData) for 17 fluids at 36 states:

| | up to 50 bar | 200 to 500 bar | before |
|---|---|---|---|
| Density of liquids | 0.2 % | 0.6 to 1.3 %; ethanol 2.7 % | no effect of pressure: propane 10 % and ethanol 4.5 % low at 300 and 500 bar |
| Viscosity of gases | 2.5 %; CO₂ at 50 bar 5 % | methane 6 %, nitrogen 6 %, CO₂ 2 % | no effect of pressure: propane at 30 bar 10 % low |
| Conductivity of gases | 3 % | methane 8 %, CO₂ 7 %, nitrogen 5 % | steam at 10 bar 25 % high, gases at 1 bar up to 6 % high |
| Viscosity of liquids | 1.5 %; ammonia 3 % | 2 to 7 %; ethanol 10 % | the same but for water: 9 % high at 500 bar |
| Conductivity of liquids | 0.7 %; ammonia 3 % | 0.5 to 4 %; propane 10 % | 2 % low |

| Check | Reference | Result |
|---|---|---|
| Viscosity and conductivity of air, 300 to 600 K, 1 to 200 bar | Lemmon and Jacobsen (2004) | 3 %, 4 % |
| Residual viscosity of ethylene | worked value of `polykin` | 0.1 % |
| Surface tension of ethanol and water, eight mixtures at 25 °C | CRC Handbook and Vázquez et al. (1995), as printed by de Goede et al. (2018) | 10 % below 20 % ethanol, 5 % above; before up to 50 % high |

A dense gas that `thermo` calls a liquid, such as methane at 200 bar, stopped the rating of an exchanger; it is rated as a gas now. A stream of water with an organic component had no viscosity at all, because `thermo` then takes an equation for salts.

**Limits.** Water with alcohols is up to three times as viscous as the mixing rule says; pairs with measurements have terms for this (T1272, section on T371 to T376). The residual equations are for non-polar gases; steam was compared at 10 bar only. Glycols, amines and other organics in water keep the general rule for surface tension.

**Limits.** Water with alcohols is up to three times as viscous as the mixing rule says (2.85 instead of 0.93 mPa s for 40 % ethanol at 25 °C); film coefficients and pressure drops of such mixtures are optimistic (T1272). Mixture conductivities of liquids are not compared with measurements. The residual equations are for non-polar gases; steam was compared at 10 bar only. Glycols, amines and other organics in water keep the general rule for surface tension.

## Property data, phase diagrams, brines, splitter and extraction (T617 to T626, T637 to T639, T645, T651, T652; `engine/tests/test_val_property_data.py`, `test_val_transport_data.py`, `test_val_diagrams.py`)

156 of 191 planned cases of 17 suites are linked; the others have a reason in `docs/validation_case_plan.csv`.

| What | Reference | Result |
|---|---|---|
| Formation enthalpy of 47 gases, Gibbs energy of 45 | NASA TM-4513 (1993) | within 2.1 kJ/mol; hydrogen cyanide 5.7, acetonitrile 9.6 (NASA's are the older values) |
| Heat capacity of the same gases at 500, 1000 and 1500 K | NASA TM-4513 | 1.3 %; hydrogen cyanide 2.9 %, 2-propanol 3.3 %, styrene (Joback) 4.3 %, nitrogen dioxide 5.4 % |
| Heat and equilibrium constant of eight reactions, 600 to 1300 K | NASA TM-4513 | 2.5 kJ/mol |
| Vapour pressure of five hydrocarbons, 6 to 104 kPa | Willingham et al., J. Res. NBS 35 (1945) 219 | 0.11 % |
| Heat capacity of seven liquids, heat of vaporization of eight, 25 °C | Osborne and Ginnings, J. Res. NBS 39 (1947) 453 | 1.8 %; 0.15 % from data, 1.3 % from estimates and Perry |
| Viscosity of nitrogen with carbon dioxide, 292 K | measurements in NASA TN D-4496, table I | 3 %; the printed result of Brokaw's equation 0.2 % |
| Viscosity of nitrogen with oxygen, 300 K | J. Phys. Chem. Ref. Data, doi 10.1063/1.555748, table 3 | 0.6 % |
| Density of NaCl solutions to 2 mol/kg, 0 and 25 °C | Rogers and Pitzer (1982), table A-4 | 0.09 %, 0.02 % |
| Critical points of six binary mixtures | conditions of Heidemann and Khalil, separate code | 0.05 K, 0.05 % |
| Traces in an extraction column of 2 and 4 stages | Kremser's equation | 0.2 % |
| Naphthalene in benzene, 298 to 313 K | ideal solubility from the heat of fusion | 5 % |

**Not independent.** For dimethyl ether above 525 K the engine uses NASA's coefficients itself. NASA's values for hydrogen chloride, hydrogen sulfide and sulfur dioxide come from the JANAF tables, like Shomate's equation, which the engine uses for them above 525 to 760 K.

**Found and corrected.** Heat capacities of hot gases (D740), viscosity of gas mixtures (D741), critical point of an envelope (D742), a bubble point that failed at random (T1321).

**Limits.** WILSON has its own parameters for ethanol and water, fitted to 50 measured points from 13 to 101 kPa (T1323); above 1 atm they are extrapolated. Acetylene is 3.5 % high in heat capacity at 300 K, as in its reference equation of state. Two reactor results are outside the limit of the comparison with CHEMCAD: the outlet of the dimethyl ether reactor 3.03 K hotter (limit 3 K) and the duty of the HDA reactor 1.1 % smaller (limit 1 %); with NASA's data the first would be 2 K colder and the second is confirmed within 0.2 %. No openly readable measurements were found for the conductivity of liquid mixtures, the surface tension of hydrocarbon mixtures and quality lines. The packing catalogue (T716) has no data to test (D404).

## Properties of streams and pure components (T563, T565 to T567, T570 to T573, T582, T587; `engine/tests/test_val_properties.py`)

| Check | Reference | Result |
|---|---|---|
| Density, heat capacity, viscosity and conductivity of 21 pure fluids at 65 states: cold and hot liquids, thin and hot gases, gases under pressure | reference equations of state (Wolfram ThermodynamicData) | density 1 % (gas under pressure 3 %), heat capacity 3 %, viscosity 3 % for a gas and 5 % for a liquid, conductivity 5 %, except those below |
| Density and heat capacity of five mixtures at 22 states, 200 to 900 K, up to 100 bar, with PR and SRK | Helmholtz-energy mixture models (CoolProp 8.1) | 1 % (gas under pressure 3 %); 3 % |
| Enthalpy and entropy between two states of these mixtures, evaporation included | the same | gas 2 %; from a liquid 6 % with cubic equations, 3 % with IDEAL |
| Viscosity of air, 150 to 1000 K and at 100 bar | Lemmon and Jacobsen (2004) | 3 % |
| Viscosity of dimethyl ether with nitrogen, 298 and 323 K, 1 and 9 bar | J. Chem. Eng. Data 54 (2009) 1343, NIST ThermoML | 4 %; 4.5 % at 9 bar |
| Viscosity of liquid benzene with methylcyclohexane | J. Chem. Thermodyn. 38 (2006) 1717, NIST ThermoML | 2 to 15 % too high |

Closed forms: molar mass and flows by hand, cp = ∂H/∂T, Maxwell's relations, ideal gas and noble gas, entropy of mixing, Eucken's factor, ΔH = T ΔS at the boiling point.

**Outside the limits, and left so.** Steam at 600 K and 50 bar with Peng–Robinson: heat capacity 16 % too low, viscosity 5 % too high (use IAPWS97). Propane at 340 K and 40 bar and ammonia at 360 K and 100 bar: heat capacity of the liquid 8.5 % too high, because the value of the saturated liquid is used at every pressure. Near freezing: viscosity of acetone 12 % and hexane 11 % too low, conductivity of ammonia 24 % and methanol 13 % too low. Densities of saturated liquids above 0.9 Tc follow a curve to the critical density: within 1.2 % of the reference equations of ten fluids up to 0.97 Tc; it was 3 to 9 % (T1300).

## Liquids under pressure near the critical temperature (T1326; `engine/tests/test_compressed_near_critical.py`)

Before, the density above 0.95 Tc was that of the boiling liquid at every pressure. Now it follows corresponding states (D745, `docs/THEORY.md`).

**Against measurements**, every point read between 0.95 Tc and Tc, mean and largest deviation in per cent:

| Fluid | Source | Points | Before | After |
|---|---|---|---|---|
| R134a, 363 K, 5 to 80 MPa | Jia et al., J. Chem. Thermodyn. 101 (2016) 54 | 6 | 25.0 / 35.8 | 1.9 / 2.9 |
| R32, 343 K, 10 to 100 MPa | the same | 9 | 29.2 / 39.4 | 4.1 / 4.2 |
| propane, 360 K, 4 to 7 MPa | Kayukawa et al., J. Chem. Eng. Data 50 (2005) 556 | 7 | 10.7 / 14.6 | 1.1 / 1.2 |
| propane, 363 K, 4.2 MPa | Straty and Palavra, J. Res. NBS 89 (1984) 375 | 1 | 6.0 | 0.9 |

No measured points were compared for carbon dioxide and water in this range.

**Against the reference equations** (CoolProp 8.1), deviation of the density in per cent, before → after; below 0.95 Tc nothing changed:

| Fluid | T/Tc | 1.1 Pc | 1.5 Pc | 2 Pc | 3 Pc | 5 Pc | 10 Pc |
|---|---|---|---|---|---|---|---|
| propane | 0.9 | −0.1 | 0.0 | 0.1 | 0.2 | 0.4 | 0.7 |
| propane | 0.93 | −0.3 | −0.2 | −0.1 | 0.1 | 0.4 | 0.9 |
| propane | 0.949 | −0.5 | −0.3 | −0.1 | 0.3 | 0.8 | 1.6 |
| propane | 0.951 | −6.0 → −0.5 | −9.4 → −0.3 | −12.2 → −0.1 | −16.1 → 0.3 | −20.7 → 0.8 | −26.7 → 1.6 |
| propane | 0.97 | −7.9 → −1.0 | −12.6 → −0.9 | −16.0 → −0.6 | −20.3 → −0.3 | −25.2 → 0.2 | −31.3 → 1.0 |
| propane | 0.99 | −12.6 → −1.8 | −19.9 → −1.6 | −24.2 → −1.3 | −28.8 → −0.9 | −33.7 → −0.4 | −39.5 → 0.3 |
| propane | 0.995 | −15.7 → −1.8 | −24.1 → −1.5 | −28.5 → −1.2 | −33.1 → −0.8 | −37.8 → −0.3 | −43.3 → 0.4 |
| CO2 | 0.9 | −0.5 | −0.6 | −0.7 | −0.8 | −0.9 | −0.9 |
| CO2 | 0.93 | −0.8 | −1.0 | −1.1 | −1.1 | −1.1 | −0.9 |
| CO2 | 0.949 | −1.1 | −1.2 | −1.2 | −1.0 | −0.8 | −0.3 |
| CO2 | 0.951 | −6.0 → −1.1 | −9.4 → −1.2 | −12.2 → −1.2 | −16.1 → −1.1 | −20.8 → −0.8 | −27.0 → −0.3 |
| CO2 | 0.97 | −7.9 → −1.7 | −12.6 → −1.9 | −16.1 → −2.0 | −20.5 → −1.8 | −25.5 → −1.6 | −31.7 → −1.2 |
| CO2 | 0.99 | −12.7 → −2.7 | −20.1 → −3.0 | −24.4 → −3.1 | −29.2 → −3.0 | −34.2 → −2.8 | −40.1 → −2.4 |
| CO2 | 0.995 | −16.0 → −2.9 | −24.4 → −3.1 | −28.8 → −3.2 | −33.5 → −3.1 | −38.3 → −2.9 | −44.0 → −2.5 |
| water | 0.9 | −1.9 | −2.6 | −3.2 | −4.1 | −5.2 | −6.6 |
| water | 0.93 | −2.4 | −3.2 | −4.0 | −4.9 | −5.8 | −7.0 |
| water | 0.949 | −2.8 | −3.8 | −4.5 | −5.2 | −6.0 | −6.9 |
| water | 0.951 | −6.8 → −2.8 | −10.4 → −3.8 | −13.5 → −4.5 | −17.8 → −5.3 | −23.0 → −6.0 | −29.9 → −6.9 |
| water | 0.97 | −8.7 → −3.4 | −13.7 → −4.8 | −17.6 → −5.7 | −22.3 → −6.5 | −27.8 → −7.4 | −34.7 → −8.3 |
| water | 0.99 | −13.6 → −4.8 | −21.7 → −6.8 | −26.4 → −7.8 | −31.5 → −8.8 | −37.0 → −9.7 | −43.5 → −10.7 |
| water | 0.995 | −17.1 → −5.5 | −26.3 → −7.6 | −31.1 → −8.7 | −36.2 → −9.7 | −41.4 → −10.7 | −47.5 → −11.6 |
| R134a | 0.9 | −0.8 | −1.0 | −1.2 | −1.4 | −1.5 | −1.3 |
| R134a | 0.93 | −1.2 | −1.5 | −1.7 | −1.8 | −1.8 | −1.4 |
| R134a | 0.949 | −1.5 | −1.9 | −2.0 | −1.9 | −1.6 | −0.8 |
| R134a | 0.951 | −5.7 → −1.6 | −8.8 → −1.9 | −11.5 → −2.0 | −15.1 → −2.0 | −19.6 → −1.6 | −25.6 → −0.8 |
| R134a | 0.97 | −7.5 → −2.1 | −11.9 → −2.6 | −15.3 → −2.8 | −19.5 → −2.8 | −24.3 → −2.5 | −30.4 → −1.8 |
| R134a | 0.99 | −12.3 → −3.2 | −19.4 → −3.9 | −23.7 → −4.2 | −28.4 → −4.2 | −33.3 → −4.0 | −39.1 → −3.3 |
| R134a | 0.995 | −15.6 → −3.6 | −23.8 → −4.2 | −28.2 → −4.5 | −32.8 → −4.6 | −37.6 → −4.4 | −43.1 → −3.7 |

Twenty fluids at 12 temperatures from 0.95 to 0.999 Tc and 13 pressures from the vapour pressure to 30 times that: 19 % off on average before, 2.5 % now. The largest are 13.7 % (water), 13.5 % (hydrogen) and 13.3 % (methanol) at the highest pressures; COSTALD is 8 to 14 % off for these three below 0.95 Tc already.
Ten of the 3117 points moved away from the reference, by 0.05 to 0.45 percentage points: methanol at 1.02 times the vapour pressure and five points at 0.995 or 0.999 Tc on the boiling curve; each is still within 1.8 %.

**Without a reference.** Eight fluids: no step at 0.95 Tc nor at the vapour pressure, and the density rises with pressure up to 100 Pc at every temperature.

## Fitted parameters, petroleum cuts, Hayden–O'Connell (T562, T581, T583 to T586; `engine/tests/test_val_fits.py`)

| Check | Reference | Result |
|---|---|---|
| Parameters of NRTL, Wilson, UNIQUAC from data at 260, 340 and 430 K, 2 kPa and 1 MPa | data from the equations written a second time | 0.2 % |
| k_ij of PR and SRK, five pairs, 180 to 390 K, up to 5 MPa and more | the same | 0.0002 |
| Standard errors with scattered data | covariance from the derivatives of the second calculation | 1 %; k_ij 2 % |
| Acetone–methanol and methanol–acetonitrile at 1 atm; carbon dioxide–propane at 273 and 303 K; propane–butane | measured, NIST ThermoML | P 1.5 %, y 0.01; with k_ij 3 %, 0.015 |
| ASTM D86 to TBP of a gasoline, 0 to 100 % | worked example of J. Jechura, Colorado School of Mines | 0.3 °F |
| Constants of 11 compounds from C6 to C20 taken as narrow cuts | CRC Handbook, NIST | 3 % on average; single ones molar mass 8 %, Pc 10 %, Tc 2 % |
| Second virial coefficients of ethanol, water and the pair, three contributions, 303 to 363 K | Lawrence Berkeley Laboratory report (escholarship 2d2148bx), Table 4 | 0.4 % of the sums |

**Found by these tests and corrected.** The last interval of the D86 conversion (90 to 100 %) had 0.1403 as its coefficient; two other sources give 0.11798 for °F, which is 0.1740 for K. The end point of the example came out 36 °F too low (D700). And a fit of Wilson's equation to data of an ideal mixture ended in "no fit found" although the data were met exactly.

Not checked: the parameters a user needs for Hayden–O'Connell in the app (T333), D86 data beyond the 90 % point against measurements.

## Whole flowsheets, balances, environment and checks (T945 to T956, T974, T976 to T993; `engine/tests/test_val_plants.py`, `test_val_balances.py`, `test_val_environment.py`, `web/e2e/native.spec.ts`)

230 of 240 planned cases are linked; the others have a reason in `validation_case_plan.csv`.

| What | Compared with | Limit |
|---|---|---|
| 27 cases of the DWSIM adapter | printed results of DWSIM 10.3.0 (D760) | 1.5 K, 0.02 for fractions, 1 % for flows, powers and duties; drums also 0.02 of the feed as vapour |
| Two compressor stages with mixing and cooling | monatomic ideal gas by hand | 0.02 K, 10⁻⁴ |
| Four drums with three coupled recycles (arrangement of Cavett's problem) | a second program with its own flash and substitution, two feeds | 0.002 of 100 mol/s |
| Elements and mass of every example; energy of the HDA plants and columns | sums over the boundary, elements from the formulas | 2·10⁻⁵; 2·10⁻³ of the heat and power |
| Steam into cold water | a printed steam table | 0.2 kJ/kg, 2·10⁻⁴ in the vapour fraction |
| Chemical exergy of N₂, O₂, H₂ | Szargut et al. (2005) at their partial pressures | 0.01 and 0.1 kJ/mol |
| Chemical exergy of CO, CO₂, CH₄ | published element exergies and JANAF energies of formation | 0.6 kJ/mol |
| Water targets with regeneration | published targets: Feng 2007, Kuo and Smith 1998, petrochemical plant of Mann and Liu with 2 and 20 ppm | printed digits |
| Reuse of water, 26 problems | a linear programme | 10⁻⁶ |
| Theoretical oxygen demand | ISO 9408 (glucose), equation of glycine | 0.006 g/g |
| Warming potentials; roofs of tanks | GHG Protocol list of IPCC AR6; 40 CFR 60.112b | printed digits |
| Relief area for a gas | search for the choked throat | 2·10⁻³ |
| Browser | results of the engine under Python, four flowsheets, and one without a network | 10⁻⁶ |

**Differences that stay.** (1) Recorded DWSIM results put the mixer–splitter loop at 1 atm instead of the 3 bar of its feed. (2) The duty of the shift reactor at a given temperature is 1.2 % smaller than that of DWSIM; the extent accounts for 0.6 %, the rest is not explained. (3) The vapour fractions of the drums differ by up to 0.0192, and their duties with them.

**Not checked.** The relief tool is tested for its arithmetic only; the independent safety review of T978 is open. The direct reuse target of Mann and Liu (2318 t/d, cited with an unclear basis) was not used: this tool and the linear programme give 2509 t/d. No new CHEMCAD case was added. T1005 waits for the equation-oriented solver.

## Reactors and DWSIM results in the Validation Center, published rate laws, metals (T315C, T297, T220, T306)

Eleven cases with 34 values were added to the Validation Center; all lie inside their limits.

| Case | Reference | Largest difference |
|---|---|---|
| Hydrodemethylation of toluene with an adsorption term, stirred tank and packed tube, 65 % conversion | Fogler, worked example (course notes with all inputs) | 0.7 % |
| Adiabatic isomerisation of liquid n-butane, 1.408 m³ | Fogler, worked example | 0.0004 in conversion, 0.02 K |
| Methanol in a cooled packed bed, kinetics of Vanden Bussche and Froment | Entropy 21 (2019) 174, reference reactor | 0.13 % |
| Heater, valve and drum; mixer, pump and splitter; compressor; exchanger with UA; methanol–water drum | DWSIM 10.3.0, solved for this project | 0.33 % in duties and power, 0.1 K, 0.011 in fractions |
| Gibbs, conversion and adiabatic shift reactor | the same | 1.2 K, 0.22 % in duty |

These DWSIM cases show that two programs agree with the same parameters, not that either is right.

**Published rate laws** (`test_kinetics_library.py`): constants are compared with values recalculated by hand from the printed units, and equilibrium constants with those from formation data: water–gas shift 4 to 5 %, steam reforming 7 %, methanol 10 to 14 % (the constant of Graaf, as the authors used it). The laws themselves were not compared with measured conversions.

**Metals** (`test_material_properties.py`): the equations give the printed numbers; type 304 and 316 steel agree between two independent sources, 2.5 % in conductivity and 4 % in specific heat. The stiffness of structural steel ends at 400 °C, because two models of NIST differ by a third at 700 °C.

**Limits.** An adiabatic stirred tank with the two methanol reactions does not converge from a cold start; the reactor says so. Temperature ranges are missing for six laws, because their articles give none.

## Hydrate of gas mixtures (T355, T1302)

The constants are those of NeqSim. None was changed for any of these data.

| Case | Reference | Largest difference |
|---|---|---|
| Methane, 273 to 293 K | five measured points (T195) | 4 % in pressure |
| Carbon dioxide, 275 and 278 K | Kimura et al., Molecules 26 (2021) | 3 % |
| Carbon dioxide with 10 % methane, 280.9 and 282.6 K | Energies 11 (2018) 1984 | 6 %, 0.5 K |
| Methane; with 10 or 20 % nitrogen; with 10 to 20 % CO₂, 5 to 25 MPa | Sadeq et al., J. Nat. Gas Sci. Eng. 38 (2017) 59 | 0.8 K |
| Methane with 31 and 36 % nitrogen | the same | 1.4 K low |
| Nitrogen with 26 and 36 % CO₂ | the same | 1.5 K low |
| CO₂ with 0.2 to 7.6 % H₂S, 263 to 284 K | Chen et al., Ind. Eng. Chem. Res. (2015) | 9 %, 0.9 K |
| Methane, ethane and propane, 36/54/10 and 45/46/9 % | Holder and Hand, AIChE J. 28 (1982) 440 | 4 % and 19 % (1.5 K high) |
| The same with 17/71/12 % | the same | 27 %, 1.7 K low |

**Beside ice.** The activity of water is that of ice, from the heat of fusion, the heat capacities and the volumes; it meets the IAPWS melting curve within 0.2 K up to 39 MPa.

| Case | Reference | Largest difference in pressure |
|---|---|---|
| Methane, 263 to 273 K | literature values in Circone, Kirby and Stern, J. Phys. Chem. B 109 (2005) 9468 | 4 % |
| CO₂ (with 0.1 % SO₂), 263 to 272 K | Chen et al. (2015) | 2 % |
| Methane, ethane and propane at 0.1 MPa (−82, −34, −14 °C) | Melnikov et al., 8th Int. Conf. on Permafrost (2003) | 7 %, 5 %, 13 % |

**Water per molecule of gas.** Methane: 6.1 to 6.5 against 5.99 ± 0.07 measured (Circone et al.), 2 to 9 % too high: the constants fill the small cage too little.

**Limits.** CO₂ with 10 % methane at 285.0 K comes out 20 % high. Methane with H₂S and mixtures with butanes were not compared: no openly readable table was found (T1360). Range −83 to 25 °C.

## Planned cases that had no test (T1346; `engine/tests/test_val_method_ranges.py`, `test_val_phase_cases.py`, `test_val_unit_cases.py`)

211 planned cases are linked to a test that existed or was written for them; 399 stay open, each with its reason in `docs/validation_case_plan.csv` (mostly no measured data that can be opened, or an independent expert).

**Corrected: gases in water (D810).** Henry's constants of 14 gases in water now follow IAPWS G7-04 (Fernández-Prini, Alvarez, Harvey, J. Phys. Chem. Ref. Data 32 (2003) 903) from 0 to 200 °C. Before, a fit near room temperature was extrapolated.

| Gas | Old constant against IAPWS |
|---|---|
| Nitrogen | +42 % at 80 °C, +77 % at 100 °C, +246 % at 150 °C, 7 times at 200 °C |
| Hydrogen | +40 % at 100 °C, +270 % at 200 °C |
| Krypton | −38 % at 80 °C, −98 % at 200 °C |
| SF₆ | 22 times at 200 °C |
| CO₂, O₂, CH₄, CO, H₂S, ethane | within about 17 % |

Known limits that the new tests hold in place:

- **Vapour pressures at low temperature** (0.45 T_c, against the reference equations): Lee–Kesler–Plöcker 4 to 12 % low, CPA 3 to 15 % low, PRSV 8 % low for ethanol and 4.6 % for methanol; Peng–Robinson 11 % high for benzene at 5 kPa.
- **Liquid densities:** CPA 4 to 10 % low for alkanes; Lee–Kesler–Plöcker and PC-SAFT within 3 %.
- **Petroleum cuts (Riazi and Daubert) of pure hydrocarbons:** molar mass up to 7 % high, vapour pressures at low pressure up to 20 % high.
- **Diffusion in liquids:** Wilke–Chang gives water in methanol 2.6 times too fast. The Vignes mean leaves out the thermodynamic factor, so in the middle of alcohols or acetone with water it is 3 to 5 times too high (T1347).
- The vapour-pressure curves of the library come from the same reference equations as those of CoolProp for many substances; agreement of the two is not an independent check and is not counted as one.

## Every specification of every unit (T1071; `engine/tests/test_val_specifications.py`)

The coverage record showed about 100 optional specifications that no converged test set. Each one is now solved, and all balances must close. What it is compared with:

| Kind of check | Examples | Tolerance |
|---|---|---|
| The same plant described in another way | feeds that already have the pressure, a feed split in two, boil-up ratio or duty of a solved column given back, a rate per kilogram of catalyst | 1e-4 to 1e-9 |
| Exact relation | decay of a catalyst as a slower reaction, Langmuir's equation at another temperature, machine numbers of a compressor map, opening of a valve | 1e-4 to 1e-9 |
| Hand calculation in the test | three water lines by Darcy and Colebrook, evaporator areas with Antoine's equation, flue gas and preheated air of a fired heater, Ergun's equation, a cooled tube | 1 to 3 % |
| The analysis tool with its own tests | geometry of trays and constants of packings in three kinds of column | 5 % in pressure drop, 1.5 % in the change of flooding |
| Direction only, no reference | recovery of a bag filter with a housing drop, drying time with a heat loss, conversion with a lower tray efficiency | |

Errors that this found: the density of liquids with cubic equations (D830), high slices of packing (D831), and an outlet pressure that the app offers for the air cooler and the engine refused. `python scripts/campaign.py inventory` fails in CI when a specification is not solved by any test.

## Distillation sequences (T1371; `engine/tests/test_sequences.py`)

| Checked against | What | Result |
|---|---|---|
| Counting the sequences another way (every order of the cuts) | `synthesis/sequences.py` for 3 to 6 components | the same 2, 5, 14 and 42 sequences, none twice |
| Solution of the generated flowsheets with the shortcut columns | purity and recovery of each product for three and four alkanes | not more than 0.002 below the targets, because the recoveries count the key components only |

The counting says nothing about which sequence is best. Sequences of four components and more are labelled as not validated.

### Screening (T1372; `engine/tests/test_screening.py`)

Every sequence was also solved with rigorous columns (`stage_column.py`) that make the same products: the stages of the shortcut method, the feed stage with the lowest duty, the reflux that the split needs. The duties, and the annual costs of T1374, are kept in `engine/tests/data/screening_feeds.json`; `engine/scripts/build_screening_feeds.py` makes them.

| Checked against | What | Result |
|---|---|---|
| Annual costs of the rigorous solutions at equal purity (T1373, T1374) of 25 ternary feeds: five mixtures with five compositions; 95 to 99 % purity and recovery | the cheapest sequence, on the 22 feeds where both sequences have a cost | never left out |
| The same | ratio of two sequences: estimated utility cost against annual cost | 6 % apart at most (butane, isopentane, pentane); the limit is 30 % |
| The same, measured by reboiler duty instead (until D771) | the same ratio | up to 31 % apart, and the wrong order on one feed: the condenser of one sequence needs refrigerated water |
| Rigorous duties of the same feeds and six of four components | the sequence with the lowest duty | never left out; 11 sequences of 80 are |
| The same | duty of one sequence, shortcut against rigorous | −14 to +3 % |
| The other column solver (`adapters/column.py`) on the 25 ternary feeds | the rigorous duties themselves | the same within 0.03 % |
| T-x-y diagram of ethanol and water at 1 atm | place of the azeotrope with UNIFAC | 351.3 K, 0.89 ethanol |

On three feeds one sequence has no cost because its rigorous solution did not converge, so nothing is concluded from them. The costs are for 8000 h/year and a capital charge of 0.2, before the search for better stage counts. Mixtures of four components have duties only.

## Verdicts on distillation sequences (T1375; `engine/tests/test_sequence_report.py`)

The report calculates one thing itself, whether the difference of two annual costs is larger than its uncertainty √(u² + u_best²) (JCGM 100:2008, eq. 10; D772). Everything else in it is copied from the other parts with its source.

| Checked against | What | Result |
|---|---|---|
| By hand: uncertainties of 30,000 and 40,000 USD/year give 50,000 | verdict at a difference of 49,999, 50,000 and 50,001 USD/year | not distinguishable, not distinguishable, rejected |
| Costs of T1374 for benzene, toluene and p-xylene in equal parts | difference and uncertainty in the report | the same as calculated from the two costs |

Not checked: whether the uncertainty that the user enters is right. It decides the verdict when the costs are close.

### Published fixed columns (T1377, D851)

[Formal comparison and reproduction](../validation/t1377/FORMAL.md) · [direct case](../validation/patil-direct.case.json) · [indirect case](../validation/patil-indirect.case.json)

| Reference | Check | Outcome |
|---|---|---|
| Patil and Jadhav (2016), Table 3 p. 1629, System 1, Aspen Plus | Signed condenser and reboiler duties and total reboiler loads, 2% plus half the final digit | All ten within limits. Largest absolute relative difference 0.648%. |
| Same table | Bottoms at fixed distillate, ±0.005 kmol/h | Direct within limits. Indirect B1 and B2 differ by +0.02 and +0.01 kmol/h while the computed balances close. |
| Table 1 p. 1626 | Unrounded mole fractions against minima | Both benzene products below 99.5%. Both toluene and p-xylene products meet their targets. |

The Validation Center checks the individual duties and bottoms. `engine/tests/test_t1377.py` also checks the sequence totals, fixed specifications, flow closure and product results. No equal-recovery ranking follows from these data. The Emtir ranking remains unverified under D851.

### Purity-targeted Lin sequence replay (T1377, D970)

Lin, Huang and Ward (2020), DOI 10.1021/acs.iecr.0c01741, supplementary workbook EPB results. Both orders meet the common 99 mol% minimum and rate-derived recovery requirements. EPB 118 reproduces the conditional indirect ranking. EPB 811 remains unresolved because reflux, duties and costs exceed the investigation thresholds despite a lower predicted direct TAC. The cost replay uses the source diameters and utility basis. The exact Aspen replay and the two-direction claim remain partial. The [protocol and results](../validation/t1377/LIN-2020.md) give per-quantity limits, misses and offline reproduction commands.

### Four-component simple sequences (T1511, D977, D979)

The shared product plan has an unequal-feed material-balance test. The
[bounded finite-stage replays](../validation/t1511/RIGOROUS.md) report
all five trees on each of two feeds. With the D979 rate correction all ten
match the common purity within 5e-6 and meet the recovery minima. On both
feeds the duties lie inside the screening band, so no tree is preferred.
Results are
not validated. The [source audit](../validation/t1511/SOURCES.md) records
reference gaps. D978 fixes limits for a separate minimum-boilup comparison.

The [Ghadrdan Table 1 shortcut replay](../validation/t1511/GHADRDAN.md)
passes 9 of 20 values using the D978 allowance of 5% of the printed value
plus 0.00005. The raw order and winner group differ, and three of six
source-distinguishable pairs are unresolved. The comparison uses the D978
NRTL fallback at 101325 Pa and assumes the documented adjacent transfers.
The finite-stage results remain not validated.

## Leaving out property methods on known mixtures (T1417; `engine/tests/test_known_mixtures.py`)

44 pairs at 1 atm (`engine/tests/data/known_mixtures.json`): 30 azeotropes of one liquid from Lange's Handbook (10th ed.) and the CRC Handbook (44th ed.) as listed in Wikipedia's azeotrope tables, 11 with two liquids from the Azeotrope Databank of the University of Edinburgh, 3 pairs without an azeotrope from our own validation cases. The handbooks themselves were not opened. All 24 methods were run on 27 December 2026 with `python scripts/check_method_elimination.py` (about 7 minutes); CI repeats seven quick ones.

A method **describes** the publication if it gives the same kind of behaviour, the composition within 0.05 mole fraction and the temperature within 1.5 K. It is **wrong** if the kind differs, or if it misses by more than 0.1 or 3 K. Between the two either verdict is accepted.

| Outcome | Before D943 | Now |
|---|---|---|
| describes the pair and is left out | 3 | 0 |
| wrong and remains | 94 | 97 |
| describes the pair and remains | 394 | 397 |
| does not describe it and is left out | 185 | 180 |
| between the two, remains | 86 | 88 |

**Left out though right:** none any more. Before (28 December 2026, commit b4ac20c):

- Wilson for tetrahydrofuran and water. NRTL, UNIQUAC and modified UNIFAC all split this pair at its boiling point, so the app took two liquids as known, and Wilson cannot give them. The publication has one liquid. The parameters give a second liquid that is not there, and more methods of the same kind cannot show that. Without a measured solubility a second liquid is now only a caution.
- Grayson–Streed for ethanol with toluene and with chloroform. It is made for nonpolar mixtures, and only activity models could show that this general limit does not hold for a mixture. Now every method can, by agreeing with what is known of the pair; the limit then stands as a caution.

**The price:** six more wrong answers remain and three fewer. Wilson, which has no second liquid, now remains with a caution for 1-butanol, isobutanol and ethyl acetate with water and for methanol and hexane, which do form one. Grayson–Streed remains for 2-propanol and toluene and for ethanol and 2-butanone. Flory–Huggins for 1-butanol and water, and Flory–Huggins and regular solution for tetrahydrofuran and water, are now left out.

**Thirteen further pairs** from the same tables (`later` in the data file, `--later` in the script) were chosen before D943 was decided and helped to decide it, so they are no independent proof of it. Twelve methods were run on them, without the slow and the rare ones: right methods left out 2 → 0 (Wilson for tert-butanol and water and for methanol and heptane), wrong ones that remain 25 → 21.

**Wrong, but remaining:**

- Tetrahydrofuran and water (13 methods): a second liquid that is not there. It is not known to be false.
- 2-Propanol and toluene (14 methods). All fitted methods agree on 0.84 mole fraction and 354.6 K; the table gives 58 % by mass (0.68) and 353.75 K. It was not settled which is right; the original source was not opened.
- Ethanol with hexane, heptane and cyclohexane (7 to 8 methods each) and 1-propanol with water (4): these give a false second liquid, but the witnesses disagree about it, so the question stays open and leaves nothing out.
- Acetone and hexane, ethyl acetate and cyclohexane, 2-propanol and hexane, acetic acid with toluene and with heptane: no parameters were fitted to measurements near the boiling point. Even Raoult's law remains there, though each has an azeotrope.
- Modified UNIFAC (Dortmund) for pyridine, SRK for chloroform and for methyl isobutyl ketone, each with water: the azeotrope boils 3.1 to 3.4 K away from the published one, just inside the rule because the known ones differ among themselves. NRTL for ethyl acetate and water, NRTL and modified UNIFAC (Dortmund) for methanol and hexane: they give two boiling liquids, as published, but no azeotrope was found with them.

Not checked: pressures other than 1 atm, mixtures of three or more components, gases and salts against measurements. That a method remains does not mean that it is right.

## Nieminen methanol unit screens (T1530)

The [S1 and S2 checks](../validation/T1530.md) compare with Nieminen et al.
(2019), DOI 10.3390/pr7070405, against the limits fixed in D965.
The alternate SRK reactor passes the six mass-rate checks and misses the
1.05 K outlet-temperature limit by 1.23 K. The alternate Peng–Robinson flash
passes the molar split limit of 0.07 and misses five checks covering outlet
totals, CO2 rates and liquid methanol purity. The regression is in
`test_nieminen_replay.py`. The matched Aspen replay remains partial.

## Rossetti ammonia unit screens (T1530)

The [D971 replay](../validation/T1530.md#d971-results) uses the Rossetti et al.
Table 4 R6 outlet and the published separator conditions. SRK passes four of
six independent checks, including separation duty at -0.58210 versus
-0.585 Gcal/h with an absolute limit of 0.02390 Gcal/h. Liquid N2 is 17.3%
high and liquid CH4 is 65.4% low. All six published extents are below
their unscored SRK equilibrium extents. The predictive Aspen loop remains
partial pending the supporting file, bed loadings and matched Aspen settings.

## R-134a refrigeration templates (T1531)

The PRSV cut-loop replays pass the D967 return-state, energy and throttle checks.
Purdue ME 200 Homework 36 passes all 13 comparisons against its CoolProp worked
solution. Calculated COP is 5.022 against 5.0 with an absolute limit of 0.45.
The Nakaravarayut and Prasartkaew Table 5 replay passes three of ten comparisons.
Discharge temperature, both compression enthalpy changes, fluid compression
power, condenser duty and enthalpy change, and COP exceed their D967 limits.
Calculated COP is 2.069 against 2.74 with an absolute limit of 0.23. The
refrigerant-side comparison remains partial. Full per-quantity limits and
results are in [T1531](../validation/T1531.md) and the [replay CSV](../validation/templates/refrigeration.csv).

## NETL Case 1 hydrogen unit screens (T1528)

Against the DOE/NETL-2022/3241 Aspen Plus design, the isolated ideal-gas
reformer passes all nine D969 checks. The conditional Peng–Robinson knock-out
passes nine of ten, with gas water flow 47.054 versus 39.135 kmol/h
(20.23% high against 4.003%). The gas water mole fraction passes its separate
absolute limit. Both screens close numerically. The published shift conversion
sets the flash feed and the PSA figures specify design performance, contributing
zero independent NETL checks. The matched replay remains partial. See the
[source audit and results](../validation/T1528.md) and [replay CSV](../validation/templates/hydrogen.csv).

## Template regression replay (T1533)

The engine report checks every saved template point and every distinct sidecar
endpoint using D973. Linked benchmarks retain their own source tolerances.
Recorded out-of-limit measurements remain visible and block CI if they
worsen. See the [replay instructions and boundary findings](../validation/templates/README.md#template-regression-check-t1533).

## Product route comparison (T1537)

The D975 tests use two synthetic water pressurization routes to check shared
capacity, a hand-calculated feed charge, cost index propagation and refusal
codes. Library checks cover route counts and unsupported loads at fixed
Patil points. No plant cost benchmark is claimed. See the
[route inventory and basis](PRODUCT_ROUTES.md).

### Utility-selected sequence pressures (T1513)

The D982 engineering replay uses PR, common product targets and the engine's
WVU utilities with a 10 K approach. It compares rigorous annual utility bills
using D772 with a 10% scenario uncertainty per bill. The pentane / hexane /
heptane result moves from a distinguishable direct-cost advantage into the
indistinguishable group. Neither train qualifies on the propane feed.
The aromatic comparison retains the original pressures and bills.
Results are not validated and the ranking reversal criterion remains open.
See [the replay and limits](../validation/t1513/README.md).

### Condenser-to-reboiler heat recovery (T1514)

D983 checks the balance and both exchanger endpoints in a rigorous
pentane / hexane / heptane train under the isothermal duty convention.
The Mtogo et al. table replay covers four published temperature
differences and external heating reductions. Matched duty, area and
Aspen input checks remain partial. The results are not validated.
See [the numerical comparison and replay](../validation/t1514/README.md).

### Several feeds and mixed products (T1515)

The D984 engineering replay checks the two ternary topologies after
adiabatic inlet mixing and one finite-stage cut yielding a binary blend.
All meet the planned purities, recovery minima and requested composition
ranges. The largest overall component residual is 1.42e-14 mol/s and the
largest overall energy residual is 6.98e-9 W. These runs exercise numerical
closure. Independent validation remains partial and results are not
validated. See [the inputs, results and replay](../validation/t1515/README.md).

### Binary pressure-swing distillation (T1518)

D991 reuses the T1372 binary azeotrope and liquid-stability search and
requires a five percentage-point composition shift. The acetone/methanol
engineering run meets 99.5% purity and recovery in both products with a
16.157 mol/s distillate recycle. Ethanol/water shifts only 0.324
percentage points at the two selected pressures. The Mtogo et al.
acetone/methanol comparison passes both temperature checks and the
100 kPa composition check. The 1,000 kPa composition and shift exceed
the 0.02 absolute limits. The conditional run with the printed reflux
ratios misses purity and reboiler duty. Matched Aspen settings and
stream data remain open. Results are partial and not validated.
[Replay and comparisons](../validation/t1518/README.md)
### Sequence ranking robustness (T1520)

D988 checks affine tariff and operating-hours equalities at fixed solved
loads, and uses rigorous solves in a bounded feed-flow search. The
engineering replay compares fixed-pressure pentane / hexane / heptane
trains and checks trial costs and utility CO2. The predeclared tariff
substitution limit is USD 1/year. Feed bisection uses a 0.01 mol/s bracket
and USD 1/year gap tolerance. Apply the D772 scenario cost band before
claiming any cost order. A matched published reference on the same
product, utility and emissions basis remains open. Results are not
validated. See [the replay and results](../validation/t1520/README.md).
### Feed flash before a direct ternary train (T1516)

D985 checks an adiabatic phase split and a finite-stage alternative with
separate liquid and vapour feed trays. Both trains must pass the common
product specifications and the unit and overall balances before comparing
their utility bills. The pure-liquid engineering case is refused. A matched
published case with feed state, stage placement, products and duties in both
modes remains open. Results are not validated.
See [the engineering replay and limits](../validation/t1516/README.md).

### T1517 absorber/stripper alternative for a refrigerated binary split

**Partial, not validated.** The D990 propane / n-pentane engineering replay
compares a refrigerated ordinary column with an n-decane absorption and
regeneration loop. Both meet the same product minima and match rates, mole
fractions and key recoveries within 0.005. The alternative loses 0.146200
mol/s of solvent across both products, against 0.146200 mol/s of make-up.
The 1.8 MPa replay refuses the option because cooling water serves the
ordinary condenser. Independent matched product, solvent and duty data for
both routes remain open. [Inputs, limits and replay](../validation/t1517/README.md)
### Reaction recycle structure (T1535)

The D986 direct HDA candidate matches the Douglas Fig. 12.2-5 separation and
recycle graph at screening scope using T1534 topology comparison. The SRK
case converges in 13 iterations with a 5.88e−8 mol/s maximum component
residual. The separate perfect-split replay passes Douglas Table 12.2-1
for all external outlet flows and their total. Maximum difference is 0.034
in printed flow units against the fixed 0.15 allowance. Quantitative
physical separation performance remains not validated.
See the [comparison, source access and replay](../validation/t1535/README.md).
### Design brief (T1538)

The D987 replay checks five briefs against the route inventory and annual
production arithmetic at a relative agreement limit of 1e-6. HDA and
acetone each have one feed-compatible template. The contradictory,
incomplete and outside-library briefs hand off zero routes. The focused
tests also exercise a chemistry-only refusal and the economic input
requirements. The template regression replay records 126 passes, 24
existing gaps and eight open boundaries. Published outlet performance at
the requested brief specifications and complete capital estimates remain
open. Brief results are not validated. See [the replay and limits](../validation/t1538/README.md).

### Candidate heat recovery (T1536)

The D989 direct HDA replay solves the original material recycles and a
modified OPD flowsheet with one process exchanger. The 3.677 MW T253 match
reaches 1.507 K internally and fails the 10 K requirement. The bounded
search retains 3.591 MW at 10.062 K and leaves 86.19 kW on each side above
the pinch target. The maximum endpoint component-rate change is
5.88e-8 mol/s. The modified solve passes D989 temperature, phase, material
and energy limits. Independent matched HDA network duties, profiles, areas
and cost data remain open. The result is not validated.
See [the cost comparison, limits and replay](../validation/t1536/README.md).

### Benzene design study (T1539)

D992 compares physical HDA designs to Douglas Table 12.2-1 on a common
fresh-toluene basis and checks selected ratios against the supplied
CHEMCAD stream table. Douglas used sharp cuts and other feed, selectivity
and purge settings. The Turton template supplies topology context and
fresh-feed scale limits. Standalone column ladder results are feasibility
checks before the coupled solve. The study stays partial and not validated.
See [the comparison, limits and replay](../validation/t1539/README.md).

### Extractive and binary decanter synthesis (T1519)

D994 screens the distillation regions before using the rigorous engine.
The generated butanol/water case reproduces the saved OPD products to
1.7e-8 mol/s and the three duties to 0.002 W. The ethanol/glycerol loop
reaches 0.993410 ethanol mole fraction and loses 0.001000001 mol/s
solvent. The saved ethanol/glycol case uses a different solvent and
operating point. The isolated Benyahia et al. glycerol comparison passes
its existing limits under the repository's illustrative inlet and
distillate assumptions. Matched published loop data remain open.
Results are not validated. [Cases and replay](../validation/t1519/README.md)


### Selected heater (T1563, software check only)

In `engine/tests/test_selected.py` the pump and heater from the shortcut
column example end at a product. After a 100 to 200 kW duty edit, compare
every heater and outlet quantity with a full solve at the same inputs
(relative 1e-9 or absolute 1e-8 in SI, identical units, specified duty
within 1 W). Record calls to the unit solver. A stale pump outlet and the
heater in the HDA recycle must stop before any call. No independent
published comparison, so this is not validated.

## Equipment outlet specifications (T1554)

The engine mode and balance checks are in [test_unit_specs.py](../engine/tests/test_unit_specs.py)
with limits recorded before the comparisons in [D1067](../DECISIONS.md#d1067---equipment-outlet-specifications-t1554).
At 700 kPa the zero-subcooling R-134a outlet gave 299.661 K with PRSV.
The Purdue ME 200 reference transcribed in [T1531](../validation/T1531.md)
gives 299.860 K with CoolProp. The 0.199 K difference passes the 1.005 K
limit for this single state. The legacy DWSIM mixer/pump/splitter OPD
document retains its flow and power checks. Independent comparisons for
nonzero offsets, the two new splitter rate bases and the two pump
specifications remain open. These modes are not validated.

## Published template follow-up (D1070)

The [inputs and limits](../validation/d1070-source-rules.md) were fixed
before replay. Fogler's fixed-geometry ethane outlet is within 0.31% of
the Aspen reference. CMU Rankine net work is within 0.17% and efficiency
within 0.075 percentage points. Gil's corrected ethanol-basis duty is
within 0.99% of the published duty. The alternate dry-air Brayton and
Deka shift comparisons have documented gaps. Supported claims apply at
the stated saved points. [Petrochemical](../validation/T1525.md),
[separation](../validation/T1526.md), [energy](../validation/T1527.md),
[hydrogen](../validation/T1528.md), [replay coverage](../validation/templates/README.md).

The Validation Center's current check format accepts a single divisor
path. The ethanol-basis duty needs a product of stream mass flow and
ethanol mass fraction. Whole-cycle net shaft work and efficiency need
arithmetic across equipment. The exact Gil duty and Rankine aggregate
comparisons therefore run in the targeted tests. The Brayton aggregate
gaps are in its validation record.
## Partial template follow-up (D1071)

The standalone [R-134a cold-room case](../validation/r134a-cold-room.case.json)
passes 11 published CoolProp checks with PRSV, including a 67.879 °C
discharge and COP 3.05005. This covers the saved point only. The biomass
case still has seven gaps. [Refrigeration audit](../validation/T1531.md#d1071-cold-room-comparison)

The new source reviews identify the remaining compatible-input gaps for
[carbon capture](../validation/T1529.md#d1071-follow-up),
[chemical production](../validation/T1530.md#d1071-follow-up) and
[water treatment](../validation/T1532.md#d1071-follow-up).
The column inputs of [D1007](../DECISIONS.md#d1007--remaining-equipment-inputs-t1554) (condenser subcooling and
pressure drop, pump pressures, heat loss) are checked by balances only, in
[test_column_surroundings.py](../engine/tests/test_column_surroundings.py). The NPSH available of the pump agrees with
the IAPWS-IF97 values of water at 20 °C and 1 atm (10.11 m) within 0.2 %. No published equipment example was
compared, so these inputs are not validated either.

## Equipment input comparisons (D1080, T1554)

| Scope | Source and limit | Replay |
|---|---|---|
| R-134a heater superheat and cooler subcooling | RAC-110 glycol chiller. Temperature within 1 K and specific duty within 5%. | [R-134a offsets](../validation/t1554-r134a-offsets.case.json) |
| Heater temperature change | DWSIM 11.0.1 water heater. Duty within 0.5%. | [Water heater](../validation/t1554-water-temperature-change.case.json) |
| Splitter mass and molar outlet specifications | DWSIM 11.0.1 cooling-water header. Remaining outlet within 0.125%. | [Water splitter](../validation/t1554-water-splitter-rates.case.json) |
| Pump pressure ratio, shaft power and suction-stream NPSH | DWSIM 11.0.1 water pump. Power, discharge pressure and NPSH within 0.5%. | [Water pump](../validation/t1554-water-pump-modes.case.json) |
| Column condenser subcooling | Lehigh analytical top-tray balance. Internal liquid flow within 1.5% on the stated equilibrium-stage approximation. | [Lehigh subcooled reflux](../validation/t1554-column-subcooled-reflux.case.json) |

D1080 updates the earlier D1007 coverage note above.
These comparisons cover eleven printed quantities at five saved operating
cases. Separate condenser drop, column pump pressures, surroundings heat
loss and pump off remain supported by first-principles checks. See the
[T1554 comparison and source audit](../validation/T1554.md).
