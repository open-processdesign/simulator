# CoolProp in the engine: tried and not added (T1325)

**Decision of the maintainer, 26 December 2026: CoolProp is not added to the engine** (D744). In tests it stays allowed as a reference.

- It loads in the site's Python and is far more accurate for refrigerants and near the critical point.
- For carbon dioxide, propane and the other gases of GERG-2008 the site already has a method as accurate; for water it has IF97.
- Everybody would wait 5 s longer at each visit, with 50 MiB more memory and 10.4 MB more to download, for a gain that only refrigeration needs.
- Tests with numbers from CoolProp would no longer be independent of the engine.

Tried with CoolProp 8.1.0 and Pyodide 314.0.8 on main at 65f3a4d. The scripts are in the closed pull request
[#365](https://github.com/open-processdesign/simulator/pull/365), which was not merged. The site opens faster since (T1304 to T1307), so only the
differences below still hold, not the totals.

## Start and memory

Chrome on a GitHub runner (ubuntu-latest), files from jsDelivr and PyPI, base 65f3a4d, 26 December 2026, workflow `coolprop-trial`
(run 51970659437). Median of 5 (smallest to largest).

| | without, first visit | with CoolProp | without, second visit | with CoolProp |
|---|---|---|---|---|
| Engine ready, s | 15.2 (15.07–15.7) | 20.25 (20.11–20.79) | 9.23 (9.14–9.37) | 14.43 (14.35–14.46) |
| of which import of CoolProp, s | – | 4.63 | – | 4.62 |
| of which unpacking of the wheels, s | 1.55 | 2.03 | 1.5 | 1.98 |
| Memory of the engine, MiB | 270 | 320 | 220 | 270 |
| Files to download, MB (size of the files, before compression on the way) | 67.5 | 77.9 | 0 if kept | 0 if kept |

The second visit gains nothing for CoolProp: its time goes into reading the data of its fluids, not into compiling Python.
Loaded only on demand, the same 5 s and the 10.4 MB fall on the first use of each visit.

Under Node on a 4-core machine, 5 runs each: 20.1 against 26.8 s, second start 11.5 against 18.5 s, 269 against 322 MiB.

## Accuracy

406 published measurements from 9 articles (list below). None is output of CoolProp or of another equation.
Mean / largest deviation in per cent. The engine is asked for what a stream shows; "heat (duty)" is the slope of the enthalpy.

| Fluids | Region | Quantity | Points | CoolProp | engine, PR | engine, PC-SAFT | engine, GERG-2008 |
|---|---|---|---|---|---|---|---|
| refrigerants | liquid below 0.9 Tc | boiling pressure | 32 | 0.20 / 0.74 | 0.47 / 1.07 | 0.35 / 1.01 | – |
| refrigerants | liquid below 0.9 Tc | boiling density | 11 | 0.02 / 0.03 | 0.02 / 0.03 | 0.02 / 0.03 | – |
| refrigerants | liquid below 0.9 Tc | density | 26 | 0.05 / 0.14 | 0.99 / 2.66 | 0.99 / 2.66 | – |
| refrigerants | liquid below 0.9 Tc | heat capacity | 38 | 0.81 / 3.94 | 4.73 / 11.97 | 4.73 / 11.97 | – |
| refrigerants | liquid below 0.9 Tc | heat (duty) | 38 | 0.81 / 3.94 | 7.31 / 13.25 | 3.78 / 6.47 | – |
| refrigerants | near-critical liquid, 0.9 to 1 Tc | boiling pressure | 11 | 0.08 / 0.21 | 0.76 / 1.16 | 0.28 / 0.58 | – |
| refrigerants | near-critical liquid, 0.9 to 1 Tc | density | 41 | 0.07 / 0.24 | 11.35 / 39.44 | 11.35 / 39.44 | – |
| refrigerants | near-critical liquid, 0.9 to 1 Tc | heat capacity | 26 | 3.19 / 7.43 | 12.59 / 22.41 | 12.59 / 22.41 | – |
| refrigerants | near-critical liquid, 0.9 to 1 Tc | heat (duty) | 26 | 3.19 / 7.43 | 16.91 / 46.56 | 10.40 / 16.89 | – |
| refrigerants | above Tc | density | 16 | 0.11 / 0.28 | 11.99 / 16.38 | 2.59 / 4.22 | – |
| refrigerants | above Tc | heat capacity | 5 | 10.04 / 24.26 | 19.59 / 22.66 | 19.32 / 34.31 | – |
| refrigerants | above Tc | heat (duty) | 5 | 10.04 / 24.26 | 19.59 / 22.66 | 19.30 / 34.28 | – |
| CO2, propane | liquid below 0.9 Tc | boiling pressure | 31 | 0.07 / 0.30 | 0.31 / 0.84 | 0.24 / 0.52 | 0.06 / 0.35 |
| CO2, propane | liquid below 0.9 Tc | boiling density | 19 | 0.01 / 0.03 | 0.01 / 0.03 | 0.01 / 0.03 | 0.04 / 0.08 |
| CO2, propane | near-critical liquid, 0.9 to 1 Tc | boiling pressure | 12 | 0.11 / 0.42 | 0.50 / 0.97 | 0.15 / 0.27 | 0.09 / 0.41 |
| CO2, propane | near-critical liquid, 0.9 to 1 Tc | boiling density | 7 | 0.14 / 0.69 | 0.37 / 1.21 | 0.39 / 1.21 | 0.19 / 0.78 |
| CO2, propane | near-critical liquid, 0.9 to 1 Tc | density | 14 | 0.14 / 0.47 | 5.99 / 14.60 | 5.99 / 14.60 | 0.32 / 0.38 |
| CO2, propane | above Tc | density | 117 | 0.19 / 1.97 | 3.30 / 13.82 | 1.25 / 7.75 | 0.20 / 2.21 |

- **Dense pure gas:** CoolProp 0.03 % for CO2 up to 160 MPa, today's GERG-2008 0.02 %, Peng–Robinson 3.8 %. No gain where GERG-2008 applies.
- **Refrigerants:** not in GERG-2008. Density of R32 above Tc: 0.11 % against 12 % (PR) and 2.6 % (PC-SAFT). Duties of R22, R143a, R125 and
  R32 with PR are 7 % off on average below 0.9 Tc and 17 % above it (up to 47 %); Lee–Kesler–Plöcker is the best method the site has for them
  (1.8 and 2.8 % on average, CoolProp 0.8 and 3.2 %).
- **On the boiling curve** the engine is as good already (0.02 % in density): the library behind it holds fits to the same reference equations.
- **Heat capacity of R125 at 5 MPa near its peak:** CoolProp is 6 % off on average and 24 % at 350 K. These measurements state 5 %.
- Independence: the articles on CO2, R134a, R32, R143a, R125 and R22 appeared after the equations in CoolProp. Those on propane (1984 to 2005)
  and on ammonia (2008) appeared before its equation (2009, 2023) and may have been fitted. (Years from the references that CoolProp prints.)
- Not checked: viscosity, conductivity, mixtures, speed of sound.

Sources, read through a web reader that shows long files in part, so some sets are incomplete; no point was left out because of its result:

- CO2: Mantilla et al., J. Chem. Eng. Data 55 (2010) 4611, doi:10.1021/je1001158 (all 49 points)
- CO2: Saleh and Wendland, J. Chem. Eng. Data 50 (2005) 429, doi:10.1021/je0497496 (all 14 states on the boiling curve)
- R134a: Saleh and Wendland, J. Chem. Eng. Data 50 (2005) 429, doi:10.1021/je0497496 (all 24 pressures, first 11 of 24 densities)
- R134a: Jia et al., J. Chem. Thermodyn. 101 (2016) 54, doi:10.1016/j.jct.2016.05.013 (all 34 points)
- R32: Jia et al., J. Chem. Thermodyn. 101 (2016) 54, doi:10.1016/j.jct.2016.05.013 (49 of 88 points, those from 313 K up)
- R32: Coquelet et al., J. Chem. Eng. Data 48 (2003) 317, doi:10.1021/je020115d (all 11 points)
- propane: Coquelet et al., J. Chem. Eng. Data 48 (2003) 317, doi:10.1021/je020115d (all 17 points)
- propane: Kayukawa et al., J. Chem. Eng. Data 50 (2005) 556, doi:10.1021/je049672l (boiling curve complete; compressed: the part at 350 to 380 K that was readable)
- propane: Straty and Palavra, J. Res. NBS 89 (1984) 375, doi:10.6028/jres.089.021 (isotherm at 250 degC and the isochores at 90 to 120 degC)
- ammonia: Tomida et al., J. Chem. Eng. Data 53 (2008) 1583, doi:10.1021/je8001267 (all 8 points)
- R143a: Tanaka and Higashi, J. Chem. Eng. Data 55 (2010) 1516, doi:10.1021/je900661c (all 10 points)
- R125: Tanaka and Higashi, J. Chem. Eng. Data 55 (2010) 1516, doi:10.1021/je900661c (all 11 points)
- R32: Tanaka and Higashi, J. Chem. Eng. Data 55 (2010) 1516, doi:10.1021/je900661c (all 7 points)
- R22: Gao et al., Fluid Phase Equilib. 376 (2014) 64, doi:10.1016/j.fluid.2014.05.029 (41 of 44 points)

The large deviations of liquids from 0.95 Tc up under pressure are a fault of the engine that needs no CoolProp to repair: T1326.

## Faults of the package in the browser

- **It ends Python in some calls.** `PropsSI` for the boiling point at 1 atm of MD3M and of propylene glycol stops with "memory access out of
  bounds"; the page would have to be loaded again. Natively both calls answer. The other 1505 of 1507 calls (137 fluids) agree with
  the native build to 1e-6, except carbon dioxide at 1 atm, below its triple point, and cyclopropane (8e-6).
- **`thermo` takes it into use by itself.** It asks CoolProp for the boiling points of its own list of fluids at the first solve. MD3M is one of
  them, so the site would not start.
- **Results change by installing it.** Natively, 15 of the 21 examples changed: viscosities by up to 1.5 %, and in 32 streams the viscosity
  disappears. Of the engine's 7391 tests 95 fail with the package installed that pass without it, among them rate-based and
  packed columns that no longer converge for want of a viscosity (main at 65f3a4d, native Python 3.13). With
  `thermo.coolprop._has_CoolProp = False` before the first use the flash example gives today's numbers again. That is a private name of the library.

## Tests that would lose their independence

If CoolProp feeds a method, a test of that method against numbers of CoolProp only shows that the call works. Tests of the other methods keep
their worth as long as these do not use it. Taken from CoolProp:

| File | Test | Cases |
|---|---|---|
| `test_near_critical.py` | `test_saturated_liquid_up_to_the_critical_point` | 10 |
| `test_val_equations.py` | `test_boiling_against_the_reference_equation` | 19 |
| `test_val_equations.py` | `test_translated_volumes_of_the_boiling_liquid` | 5 |
| `test_val_equations.py` | `test_bwrs_volumes_on_the_boiling_curve` | 1 |
| `test_val_equations.py` | `test_a_constant_of_its_own_serves_polar_components` | 3 |
| `test_val_equations.py` | `test_natural_gas_density_to_200_bar` | 6 |
| `test_val_equations.py` | `test_bwrs_enthalpy_of_natural_gas_to_200_bar` | 1 |
| `test_val_equations.py` | `test_dense_hydrogen_with_srk` | 1 |
| `test_val_equations.py` | `test_lkp_is_the_equation_of_lee_and_kesler` | 2 |
| `test_val_equations.py` | `test_gerg_boils_like_the_reference_equation` | 4 |
| `test_val_equations.py` | `test_gerg_with_the_ideal_gas_heat_of_the_data_bank` | 1 |
| `test_val_method_ranges.py` | `test_raoult_at_both_ends_of_the_boiling_range` | 2 |
| `test_val_method_ranges.py` | `test_vapour_pressure_equation_at_the_ends_of_its_range` | 20 |
| `test_val_method_ranges.py` | `test_boiling_temperature_at_low_and_high_pressure` | 2 |
| `test_val_method_ranges.py` | `test_slope_of_the_vapour_pressure` | 4 |
| `test_val_method_ranges.py` | `test_prsv_from_a_few_kilopascals_to_the_critical_point` | 9 |
| `test_val_method_ranges.py` | `test_density_and_enthalpy_of_dense_and_thin_fluids` | 8 |
| `test_val_method_ranges.py` | `test_a_component_from_five_constants_boils_like_benzene` | 4 |
| `test_val_method_ranges.py` | `test_a_cut_boils_like_its_substance` | 4 |
| `test_val_phase_cases.py` | `test_letdown_of_a_refrigerant` | 5 |
| `test_val_phase_cases.py` | `test_water_and_oil_boil_together` | 6 |
| `test_val_properties.py` | `test_density_and_heat_capacity_of_mixtures` | 44 |
| `test_val_properties.py` | `test_enthalpy_and_entropy_between_two_states` | 12 |
| `test_val_properties.py` | `test_methods_part_under_pressure_and_the_cubic_ones_are_right` | 1 |

24 tests, 174 cases

The same equations by another door: Wolfram ThermodynamicData evaluates the published equations that CoolProp has. The 65 densities of
`test_val_properties.py` read from it agree with CoolProp to 0.0001 % (median). So these would lose it too: `reference_fluids.py` with
`test_val_heat_streams.py`, `test_val_hydraulics.py` and `test_liquid_enthalpy.py`; the pure fluids of `test_val_properties.py` and `test_transport.py`; single
values in `test_shell_and_tube.py`, `test_val_heat_equipment.py`, `test_val_fits.py` and `test_solids_units.py`; and in the Validation Center `heating-srk`,
`heating-nrtl`, `heating-gerg` and `isentropic-compression-srk`. Measurements could take their place.

Many vapour pressures, liquid densities and heat capacities of the engine are fits to these equations already (`HEOS_FIT` in `property_data.py`).
