# Requests and answers of the engine modules

One example per function of `engine/opd_engine/runtime.py` that has no screen yet. `doc` is the solved document, a feed, a heater and a product with water and methanol. `envelope_lines` and `prsv` use a document with ethane and propane and the PR package, with made-up values of `kappa1`. The first line is the request, the second one the answer. Numbers are rounded and long lists are cut here. All values are in SI units. The full list of options is at the top of each module, and the same requests run in `engine/tests/test_runtime_modules.py`.

`sankey_json(doc, request)`

```json
{"mode": "mass"}
{"ok": true, "mode": "mass", "component": null, "unit": "kg/s", "reference": null, "limit": 0.0001, "nodes": [{"id": "F", "label": "F", "kind": "feed", "external": 0.20821, "generation": null, "throughput": 0.20821, "residual": 0.0, "relative_residual": 0.0}, "... 2 more"], "links": [{"source": "F", "target": "H", "kind": "stream", "id": "S1", "value": 0.20821, "label": "S1"}, {"source": "H", "target": "P", "kind": "stream", "id": "S2", "value": 0.20821, "label": "S2"}], "issues": []}
```

`exchanger_network_json(doc, request)`

```json
{"approach": 10, "streams": [{"id": "H1", "side": "hot", "supply_temperature": 450, "target_temperature": 350, "heat_capacity_flow": 2000}, {"id": "C1", "side": "cold", "supply_temperature": 300, "target_temperature": 420, "heat_capacity_flow": 1500}]}
{"ok": true, "utilities": {"heating": 0.0, "cooling": 20000.0}, "utility_excess": {"heating": 0.0, "cooling": 0.0}, "issues": [], "matches": [{"hot": "H1", "cold": "C1", "duty": 180000.0, "hot_interval": null, "cold_interval": null, "hot_fraction": 1.0, "cold_fraction": 1.0, "cold_in": 300.0, "cold_out": 420.0, "hot_in": 450.0, "hot_out": 360.0, "area": null, "region": 0}, {"hot": "H1", "cold": null, "cold_in": 340.0, "cold_out": 340.0, "duty": 20000.0, "hot_interval": null, "cold_interval": null, "hot_fraction": 1.0, "cold_fraction": null, "hot_in": 360.0, "hot_out": 350.0, "area": null, "region": 0}], "targets": {"heating": 0.0, "cooling": 20000.0, "pinches": [{"hot": 450.0, "cold": 440.0}]}, "regions": [{"region": 0, "units": 2, "n_minus_one": 2, "pairs": 2, "minimum_pairs": 2, "pairs_proven_minimum": true, "pair_lower_bound": 2, "pair_source": "milp", "realization": "one_per_pair"}], "units": 2, "n_minus_one": 2, "pairs": 2, "minimum_pairs": 2}
```

`pareto_json(doc, request)`

```json
{"variables": [{"variable": {"kind": "unit", "id": "H", "field": "temperature"}, "lower": 310, "upper": 330}], "divisions": 2, "objectives": [{"objective": {"kind": "unit", "id": "H", "field": "duty"}, "goal": "minimize"}, {"objective": {"kind": "stream", "id": "S2", "field": "temperature"}, "goal": "maximize"}]}
{"ok": true, "objectives": [{"objective": {"kind": "unit", "id": "H", "field": "duty"}, "goal": "minimize"}, {"objective": {"kind": "stream", "id": "S2", "field": "temperature"}, "goal": "maximize"}], "variables": [{"kind": "unit", "id": "H", "field": "temperature"}], "points": [{"variables": [{"value": 310.0, "unit": "K"}], "objectives": [{"value": 7317.6, "unit": "W"}, {"value": 310.0, "unit": "K"}]}, "... 76 more"], "ideal": [{"value": 7317.6, "unit": "W"}, {"value": 330.0, "unit": "K"}], "nadir": [{"value": 21770.0, "unit": "W"}, {"value": 310.0, "unit": "K"}], "knee": {"variables": [{"value": 319.98, "unit": "K"}], "objectives": [{"value": 14559.0, "unit": "W"}, {"value": 319.98, "unit": "K"}]}, "failed_points": [], "failed_runs": [], "solutions": 77, "limit_reached": false, "issues": []}
```

`kinetic_regression_json(request)`

```json
{"reaction": {"stoichiometry": {"A": -1, "B": 1}, "k0": 0.2, "Ea": 0, "orders": {"A": 1}}, "experiments": [{"temperature": 300, "initial": {"A": 6, "B": 0}, "points": [{"time": 2, "concentrations": {"A": 4.9124}}, "... 3 more"]}], "fit": ["k0"]}
{"ok": true, "parameters": {"k0": 0.1}, "parameter_order": ["k0"], "standard_errors": {"k0": 7.9165e-14}, "correlation": [[1.0]], "intervals_95": {"k0": [0.1, 0.1]}, "reference_temperature": 300.0, "k_ref": 0.1, "rmse": 2.3536e-12, "experiments": [{"temperature": 300.0, "points": [{"time": 2.0, "measured": {"A": 4.9124}, "calculated": {"A": 4.9124}, "residuals": {"A": -2.2649e-13}}, "... 3 more"]}], "issues": []}
```

`waste_json(doc, request)`

```json
{"operating_time": 28800000, "outlets": {"P": {"type": "liquid", "limits": [{"metric": "total_organic_carbon", "max": 11}]}}}
{"ok": true, "operating_time": {"value": 28800000.0, "unit": "s"}, "outlets": [{"outlet": "P", "stream": "S2", "type": "liquid", "classification": null, "totals": {"concentration": {"value": 900.83, "unit": "kg/m3"}, "mass_flow": {"value": 0.20821, "unit": "kg/s"}, "annual_mass": {"value": 5996300.0, "unit": "kg"}, "volumetric_flow": {"value": 0.00023113, "unit": "m3/s"}, "annual_volume": {"value": 6656.4, "unit": "m3"}, "higher_heating_value": {"value": 6980800.0, "unit": "J/kg"}, "total_organic_carbon": {"value": 103.93, "unit": "kg/m3"}, "total_organic_carbon_flow": {"value": 0.024021, "unit": "kg/s"}, "total_organic_carbon_annual_mass": {"value": 691820.0, "unit": "kg"}, "theoretical_oxygen_demand": {"value": 415.34, "unit": "kg/m3"}, "theoretical_oxygen_demand_flow": {"value": 0.095996, "unit": "kg/s"}, "theoretical_oxygen_demand_annual_mass": {"value": 2764700.0, "unit": "kg"}, "temperature": {"value": 330.0, "unit": "K"}, "pressure": {"value": 101320.0, "unit": "Pa"}, "phase": "liquid"}, "components": {"water": {"concentration": {"value": 623.57, "unit": "kg/m3"}, "mass_flow": {"value": 0.14412, "unit": "kg/s"}, "annual_mass": {"value": 4150700.0, "unit": "kg"}, "mass_fraction": {"value": 0.69221, "unit": "1"}, "organic": false, "total_organic_carbon": {"value": 0.0, "unit": "kg/m3"}, "total_organic_carbon_flow": {"value": 0.0, "unit": "kg/s"}, "total_organic_carbon_annual_mass": {"value": 0.0, "unit": "kg"}, "theoretical_oxygen_demand": {"value": 0.0, "unit": "kg/m3"}, "theoretical_oxygen_demand_flow": {"value": 0.0, "unit": "kg/s"}, "theoretical_oxygen_demand_annual_mass": {"value": 0.0, "unit": "kg"}}, "methanol": {"concentration": {"value": 277.27, "unit": "kg/m3"}, "mass_flow": {"value": 0.064084, "unit": "kg/s"}, "annual_mass": {"value": 1845600.0, "unit": "kg"}, "mass_fraction": {"value": 0.30779, "unit": "1"}, "organic": true, "total_organic_carbon": {"value": 103.93, "unit": "kg/m3"}, "total_organic_carbon_flow": {"value": 0.024021, "unit": "kg/s"}, "total_organic_carbon_annual_mass": {"value": 691820.0, "unit": "kg"}, "theoretical_oxygen_demand": {"value": 415.34, "unit": "kg/m3"}, "theoretical_oxygen_demand_flow": {"value": 0.095996, "unit": "kg/s"}, "theoretical_oxygen_demand_annual_mass": {"value": 2764700.0, "unit": "kg"}}}, "missing": [], "limits": [{"metric": "total_organic_carbon", "component": null, "max": {"value": 11.0, "unit": "kg/m3"}, "actual": {"value": 103.93, "unit": "kg/m3"}, "exceeded": true}]}], "exceedances": [{"outlet": "P", "metric": "total_organic_carbon", "component": null, "max": {"value": 11.0, "unit": "kg/m3"}, "actual": {"value": 103.93, "unit": "kg/m3"}, "exceeded": true}], "theoretical_oxygen_demand_definition": "Complete oxidation to CO2 and H2O with nitrogen as NH3", "issues": []}
```

`emissions_json(doc, request)`

```json
{"operating_time": 28800000, "outlets": {"P": "water"}}
{"ok": true, "operating_time": {"value": 28800000.0, "unit": "s"}, "sources": [{"source": "water", "id": "S2", "medium": "water", "annual_mass": {"7732-18-5": {"value": 4150700.0, "unit": "kg"}, "67-56-1": {"value": 1845600.0, "unit": "kg"}}, "total_mass": {"value": 5996300.0, "unit": "kg"}, "outlet": "P"}, {"source": "utility", "id": "lp_steam", "medium": "air", "annual_mass": {"124-38-9": {"value": 41380.0, "unit": "kg"}}, "total_mass": {"value": 41380.0, "unit": "kg"}}], "totals": {"air": {"124-38-9": {"value": 41380.0, "unit": "kg"}}, "water": {"7732-18-5": {"value": 4150700.0, "unit": "kg"}, "67-56-1": {"value": 1845600.0, "unit": "kg"}}}, "complete": true, "missing": [], "not_covered": ["unselected_releases", "solid_releases", "upstream_except_utility_co2", "utility_non_co2_without_factor", "combustion_nox_without_factor", "combustion_co_without_factor", "combustion_dust_without_factor", "other_combustion_species_without_factor"], "issues": []}
```

`sds_links_json(doc, request)`

```json
{"as_of": "2024-03-01", "max_age_days": 365, "records": [{"cas": "67-56-1", "supplier": "Example supplier", "product_name": "Example product", "language": "en", "jurisdiction": "Example", "revision_date": "2024-02-29", "version": "2", "url": "https://example.invalid/sds.pdf"}]}
{"ok": true, "issues": [], "components": [{"component": "water", "cas": "7732-18-5", "sheets": [], "newest_revision": null, "old_sheets": []}, {"component": "methanol", "cas": "67-56-1", "sheets": [{"cas": "67-56-1", "supplier": "Example supplier", "product_name": "Example product", "language": "en", "jurisdiction": "Example", "version": "2", "url": "https://example.invalid/sds.pdf", "revision_date": "2024-02-29", "age_days": 1, "old": false}], "newest_revision": "2024-02-29", "old_sheets": []}], "missing_components": ["water"]}
```

`ghs_json(doc, request)`

```json
{"records": [{"cas": "67-56-1", "jurisdiction": "Example", "hazard_class": "Example class", "category": "2", "h_code": "H225", "pictogram": "GHS02", "signal_word": "Danger", "source": "Example", "date": "2024-02-29"}]}
{"ok": true, "issues": [], "jurisdictions": ["Example"], "components": [{"component": "water", "cas": "7732-18-5", "by_jurisdiction": {"Example": []}, "missing_jurisdictions": ["Example"]}, {"component": "methanol", "cas": "67-56-1", "by_jurisdiction": {"Example": [{"cas": "67-56-1", "jurisdiction": "Example", "hazard_class": "Example class", "category": "2", "source": "Example", "h_code": "H225", "pictogram": "GHS02", "signal_word": "danger", "date": "2024-02-29"}]}, "missing_jurisdictions": []}], "missing_components": ["water"], "disagreements": []}
```

`compatibility_json(doc, request)`

```json
{"records": [{"kind": "component", "pair": ["water", "methanol"], "result": "caution", "hazard_text": "Example text", "evidence": {"source": "Example", "date": "2024-02-29"}, "review": {"name": "Example reviewer", "date": "2024-03-01", "status": "reviewed"}}]}
{"ok": true, "issues": [], "components": ["water", "methanol"], "matrix": {"water": {"water": null, "methanol": {"status": "reviewed", "result": "caution", "records": [{"kind": "component", "pair": ["methanol", "water"], "result": "caution", "hazard_text": "Example text", "evidence": {"source": "Example", "date": "2024-02-29"}, "review": {"status": "reviewed", "name": "Example reviewer", "date": "2024-03-01"}}], "unreviewed_count": 0}}, "methanol": {"methanol": null, "water": {"status": "reviewed", "result": "caution", "records": [{"kind": "component", "pair": ["methanol", "water"], "result": "caution", "hazard_text": "Example text", "evidence": {"source": "Example", "date": "2024-02-29"}, "review": {"status": "reviewed", "name": "Example reviewer", "date": "2024-03-01"}}], "unreviewed_count": 0}}}, "missing_composition": [], "findings": []}
```

`packed_bed_json(request)`

```json
{"length": 2.0, "diameter": 0.3, "particle_diameter": 0.01, "voidage": 0.45, "temperature": 300, "pressure": 300000, "mass_flow": 2, "viscosity": 0.001, "molar_cp": 40, "phase": "liquid", "density": 1000, "inlet_flows": {"A": 1, "B": 0}, "reactions": [{"stoichiometry": {"A": -1, "B": 1}, "k0": 1, "orders": {"A": 1}, "heat_of_reaction": -2000}]}
{"ok": true, "profiles": {"position": [0.0, 0.05, "..."], "temperature": [300.0, 341.46, "..."], "pressure": [300000.0, 299950.0, "..."], "flows": {"A": [1.0, 0.17082, "..."], "B": [0.0, 0.82918, "..."]}}, "outlet_pressure": 298030.0, "hot_spot": {"position": 0.95, "temperature": 350.0}, "conversion": {"A": 1.0}, "issues": []}
```

`fluidised_bed_json(request)`

```json
{"superficial_velocity": 0.005, "bed_height": 3, "bed_area": 2, "particle_diameter": 0.001, "bubble_diameter": 0.01, "particle_density": 101, "gas_density": 1, "gas_viscosity": 0.001, "minimum_voidage": 0.5, "rate_constant": 2e-05, "gas_diffusivity": 1e-05}
{"ok": true, "regime": "bubbling", "minimum_fluidisation_velocity": 0.0016344, "terminal_velocity": 0.054089, "bubble_velocity": 0.22602, "bubble_fraction": 0.014891, "exchange_coefficient": 4.3642, "catalyst_mass": 298.49, "pressure_drop": 1449.1, "conversion": 0.44726, "bubble_outlet_ratio": 0.55459, "emulsion_outlet_ratio": 0.54892, "issues": []}
```

`trickle_bed_json(request)`

```json
{"length": 1, "bed_area": 1, "gas_flow": 1, "liquid_flow": 1, "gas_concentration": 1, "liquid_concentration": 0, "temperature": 300, "henry_constant": 2500, "k_gl_a": 2, "k_ls_a": 12, "catalyst_density": 2, "rate_constant": 12, "wetting_efficiency": 0.5, "effectiveness_factor": 0.5}
{"ok": true, "profile": [{"distance": 0.0, "gas_reactant_flow": 1.0, "liquid_reactant_flow": 0.0, "gas_concentration": 1.0, "liquid_concentration": 0.0}, "... 20 more"], "conversion": 0.55836, "reaction_extent": 0.55836, "resistance_shares": {"gas_liquid": 0.6, "liquid_solid": 0.2, "reaction": 0.2}, "component_balance_residual": 2.2204e-16, "issues": []}
```

`reactive_distillation_json(request)`

```json
{"feed": {"A": 1, "B": 1}, "relative_volatilities": {"A": 2, "B": 1}, "stages": 2, "feed_stage": 2, "distillate_rate": 1, "reflux_ratio": 1, "reaction": {"stoichiometry": {"A": -1, "B": 1}}, "reactive_stages": [{"stage": 2, "equilibrium_constant": 2}]}
{"ok": true, "model": "constant_molar_overflow", "profile": [{"stage": 1, "liquid_flow": 1.0, "vapour_flow": 0.0, "x": {"A": 0.5, "B": 0.5}, "y": null, "extent": 0.0, "component_residuals": {"A": 0.0, "B": 0.0}}, {"stage": 2, "liquid_flow": 1.0, "vapour_flow": 2.0, "x": {"A": 0.33333, "B": 0.66667}, "y": {"A": 0.5, "B": 0.5}, "extent": 0.16667, "component_residuals": {"A": 0.0, "B": -5.5511e-17}}], "conversion": {"A": 0.16667}, "distillate": {"A": 0.5, "B": 0.5}, "bottoms": {"A": 0.33333, "B": 0.66667}, "component_residuals": {"A": 0.0, "B": -1.1102e-16}, "issues": []}
```

`steam_network_json(request)`

```json
{"headers": [{"id": "HP", "pressure": 1000000.0, "balance": "B"}], "boilers": [{"id": "B", "header": "HP", "efficiency": 0.8, "heating_value": 50000000.0}], "users": [{"id": "U", "header": "HP", "duty": 2000000.0, "condensate_temperature": 300, "return_share": 0.75}], "deaerator": {"pressure": 1000000.0, "temperature": 300, "makeup_temperature": 300}}
{"ok": true, "issues": [], "equipment": {"B": {"kind": "boilers", "inlet_enthalpy": 2777100.0, "header": "HP", "feed_flow": 0.75086, "feed_enthalpy": 113490.0, "blowdown_flow": 0.0, "blowdown_enthalpy": null, "fuel_energy": 2500000.0, "fuel_flow": 0.05, "flow": 0.75086}, "U": {"kind": "users", "inlet_enthalpy": 2777100.0, "header": "HP", "duty": 2000000.0, "condensate_enthalpy": 113490.0, "return_flow": 0.56314, "flow": 0.75086}}, "totals": {"power": 0.0, "fuel_energy": 2500000.0, "fuel_flow": 0.05, "makeup_flow": 0.18771, "spray_flow": 0.0}, "headers": {"HP": {"pressure": 1000000.0, "temperature": 453.04, "enthalpy": 2777100.0, "mass_residual": 0.0, "energy_residual": 0.0}}, "deaerator": {"feed_flow": 0.75086, "feed_enthalpy": 113490.0, "makeup_enthalpy": 113490.0, "makeup_flow": 0.18771, "return_flow": 0.56314, "return_energy": 63912.0, "steam_flow": 0.0, "steam_header": null, "steam_enthalpy": null, "heat_duty": 0.0, "mass_residual": 0.0, "energy_residual": 0.0}}
```

`optimise_steam_network_json(request)`

```json
{"headers": [{"id": "HP", "pressure": 1000000.0, "balance": "B"}], "boilers": [{"id": "B", "header": "HP", "efficiency": 0.8, "heating_value": 50000000.0}], "users": [{"id": "U", "header": "HP", "duty": 2000000.0, "condensate_temperature": 300, "return_share": 0.75}], "deaerator": {"pressure": 1000000.0, "temperature": 300, "makeup_temperature": 300}, "prices": {"fuel": 1e-08, "water": 0.002, "buy_power": 3e-08, "sell_power": 2e-08}}
{"ok": true, "issues": [], "equipment": {"B": {"kind": "boilers", "inlet_enthalpy": 2777100.0, "header": "HP", "feed_flow": 0.75086, "feed_enthalpy": 113490.0, "blowdown_flow": 0.0, "blowdown_enthalpy": null, "fuel_energy": 2500000.0, "fuel_flow": 0.05, "flow": 0.75086}, "U": {"kind": "users", "inlet_enthalpy": 2777100.0, "header": "HP", "duty": 2000000.0, "condensate_enthalpy": 113490.0, "return_flow": 0.56314, "flow": 0.75086}}, "totals": {"power": 0.0, "fuel_energy": 2500000.0, "fuel_flow": 0.05, "makeup_flow": 0.18771, "spray_flow": 0.0}, "headers": {"HP": {"pressure": 1000000.0, "temperature": 453.04, "enthalpy": 2777100.0, "mass_residual": 0.0, "energy_residual": 0.0}}, "deaerator": {"feed_flow": 0.75086, "feed_enthalpy": 113490.0, "makeup_enthalpy": 113490.0, "makeup_flow": 0.18771, "return_flow": 0.56314, "return_energy": 63912.0, "steam_flow": 0.0, "steam_header": null, "steam_enthalpy": null, "heat_duty": 0.0, "mass_residual": 0.0, "energy_residual": 0.0}, "active_limits": {}, "operating_cost": 0.025375, "bought_power": 0.0, "sold_power": 0.0}
```

`agitator_json(request)`

```json
{"density": 1000, "viscosity": 1, "speed": 2, "liquid_volume": 2, "impellers": [{"diameter": 0.5, "power_number": 4, "laminar_constant": 125, "laminar_reynolds_max": 150}], "gear_efficiency": 0.9, "motor_efficiency": 0.8, "margin": 0.2, "motor_sizes": [1000, 1500, 2000]}
{"ok": true, "impellers": [{"reynolds": 500.0, "power_number": 4.0, "power": 1000.0, "tip_speed": 3.1416, "torque": 79.577}], "shaft_power": 1000.0, "power_per_volume": 500.0, "shaft_torque": 79.577, "motor_output_required": 1333.3, "motor_electrical_input": 1666.7, "motor_size": 1500.0, "issues": []}
```

`parallel_json(request)`

```json
{"document": "<document>", "cases": [{"inputs": [{"variable": {"kind": "unit", "id": "H", "field": "temperature"}, "value": 320}]}]}
{"ok": true, "results": [{"converged": true, "engine": "reference", "engine_version": "opd-reference 0.1 (thermo 0.6.1)", "document": "<document>", "issues": [], "ok": true}], "issues": []}
```

`solid_liquid_json(doc, request)`

```json
{"type": "solubility", "components": ["water", "methanol"], "t_min": 253, "t_max": 273, "points": 5}
{"ok": true, "type": "solubility", "activity_model": "IDEAL", "fusion": {"water": {"tm": {"value": 273.15, "unit": "K", "source": "engine: thermo.ChemicalConstantsPackage.Tms"}, "hfus": {"value": 6010.0, "unit": "J/mol", "source": "engine: thermo.ChemicalConstantsPackage.Hfus_Tms"}, "delta_cp": {"value": 0.0, "unit": "J/(mol*K)", "source": "neglected"}}}, "solid_model": "separate pure solids", "issues": [], "columns": {"temperature": {"unit": "K", "values": [253.0, 258.0, "..."]}, "x": {"unit": "1", "values": [0.80997, 0.85608, "..."]}}}
```

`envelope_lines_json(doc, request)`

```json
{"mole_fractions": {"ethane": 0.5, "propane": 0.5}, "qualities": [0, 0.5, 1], "critical_locus": true, "locus_points": 11}
{"ok": true, "components": ["ethane", "propane"], "lines": [{"quality": 0.0, "label": "bubble", "points": [{"temperature": 196.53, "pressure": 100000.0, "liquid": [0.5, 0.5], "vapor": [0.91256, 0.087444], "residual": 2.2204e-15}, "... 43 more"], "stop": {"reason": "near_critical", "at": {"temperature": 343.6, "pressure": 4951700.0, "liquid": [0.5, 0.5], "vapor": [0.50041, 0.49959], "residual": 2.5424e-11}}}, "... 2 more"], "critical_locus": [{"points": [{"mole_fraction": 0.0, "temperature": 369.89, "pressure": 4251200.0}, "... 10 more"], "stop": {"reason": "pure_endpoint", "at": {"mole_fraction": 1.0, "temperature": 305.32, "pressure": 4872200.0}}}], "issues": []}
```

`prsv_json(doc, request)`

```json
{"compounds": {"ethane": {"kappa1": 0.02, "temperatures": [220]}, "propane": {"kappa1": 0.03}}, "mixture": {"mole_fractions": {"ethane": 0.5, "propane": 0.5}, "temperatures": [260]}}
{"ok": true, "compounds": {"ethane": {"kappa1": 0.02, "fit": null, "saturation": [{"temperature": 220.0, "reference_pressure": 492050.0, "reference_source": "engine", "prsv": {"pressure": 492460.0, "liquid_volume": 5.6263e-05, "vapor_volume": 0.003342, "residual": 1.707e-15, "relative_deviation": 0.00085041}, "pr": {"pressure": 491950.0, "liquid_volume": 5.6257e-05, "vapor_volume": 0.0033458, "residual": 3.6082e-16, "relative_deviation": -0.00019482}}]}, "propane": {"kappa1": 0.03, "fit": null, "saturation": []}}, "mixture": [{"temperature": 260.0, "prsv": {"bubble": {"pressure": 957530.0, "residual": 6.4263e-10}, "dew": {"pressure": 540600.0, "residual": 4.9715e-09}}, "pr": {"bubble": {"pressure": 954550.0, "residual": 7.197e-10}, "dew": {"pressure": 539150.0, "residual": 4.5225e-09}}}], "issues": []}
```

`gerg2008_json(request)`

```json
{"temperature": 300, "pressure": 5000000.0, "composition": {"methane": 0.9, "ethane": 0.06, "nitrogen": 0.04}}
{"ok": true, "issues": [], "phase": "vapor_like", "two_phase_calculated": false, "mixture_phase_stability_checked": false, "pressure": 5000000.0, "z": 0.91157, "molar_density": 2199.0, "molar_mass": 0.017363, "helmholtz_energy": 6246.6, "gibbs_energy": 8520.3, "internal_energy": -3068.9, "enthalpy": -795.17, "entropy": -31.052, "cv": 29.138, "cp": 42.569, "speed_of_sound": 418.83, "joule_thomson": 4.1684e-06, "dp_drho": 2084.8, "d2p_drho2": -0.14277, "dp_dt": 21245.0, "isentropic_exponent": 1.3395}
```

`material_schedule_json(doc, request)`

Example for a solved heater H with liquid methanol and water at 300 K in and
330 K out, both at 101325 Pa absolute. Design pressure in the request is also
absolute. The material and reference are illustrative user entries.

```json
{"rows": [{"node": {"kind": "unit", "id": "H"}, "part": "shell", "material": "Example alloy", "grade": "Example grade", "corrosion_allowance": 0, "design_temperature": 350, "design_pressure": 150000, "reference": {"document": "Example specification", "edition": "1", "page": "7"}, "status": "proposed"}]}
{"ok": true, "issues": [], "solved": true, "rows": [{"node": {"kind": "unit", "id": "H"}, "part": "shell", "material": "Example alloy", "grade": "Example grade", "lining_or_coating": "", "name": "", "corrosion_allowance": 0, "design_temperature": 350, "design_pressure": 150000, "reference": {"document": "Example specification", "edition": "1", "clause": "", "page": "7"}, "status": "proposed", "date": null, "service": {"temperature_min": 300, "temperature_max": 330, "pressure_max": 101325, "components": ["methanol", "water"], "phases": ["liquid"]}}], "summary": {"rows_by_status": {"proposed": 1, "checked": 0, "approved": 0}}, "open_points": []}
```

## Data modules

Responses below show the first record of multi-record lists and the first
catalogue entry. Source fields are omitted and floating-point values are rounded.

`find_emission_factors_json(request)`

```json
{"region": "CAMX", "year": 2023}
{"ok": true, "factors": [{"region": "CAMX", "year": 2023, "activity": "electricity", "gas": "CO2", "value": 436.7, "unit": "lb/MWh", "boundary": "generation", "heating_value_basis": null, "value_kg_per_j": 5.5023e-08}], "issues": []}
```

`list_mass_transfer_correlations_json(request)`

```json
{}
{"ok": true, "correlations": {"frossling": {"geometry": "sphere", "conditions": "Isolated spherical surface in a uniform external stream.", "length": "Sphere diameter", "velocity": "Far-field fluid speed relative to the sphere", "citation": "https://doi.org/10.3390/en15207642", "equation": "2 + 0.552 Re^0.5 Sc^(1/3)", "ranges": {"Re": {"min": 2, "max": 800, "min_inclusive": true, "max_inclusive": true}, "Sc": {"min": 0.6, "max": 2.56, "min_inclusive": true, "max_inclusive": true}}}}, "issues": []}
```

`evaluate_mass_transfer_correlation_json(request)`

```json
{"correlation": "ranz_marshall", "Re": 25, "Sc": 1, "length": 0.01, "diffusivity": 0.0001}
{"ok": true, "correlation": "ranz_marshall", "valid": true, "Re": 25.0, "Sc": 1.0, "Sh": 5.0, "k": 0.05, "issues": []}
```

`compare_mass_transfer_correlations_json(request)`

```json
{"geometry": "sphere", "Re": 25, "Sc": 1, "length": 0.01, "diffusivity": 0.0001}
{"ok": true, "results": [{"ok": true, "correlation": "frossling", "valid": true, "Re": 25.0, "Sc": 1.0, "Sh": 4.76, "k": 0.0476, "issues": []}], "issues": []}
```

`electrolyte_nrtl_json(request)`

```json
{"substances": [{"formula": "NaCl", "molality": 1}]}
{"ok": true, "issues": [], "ion_molalities": {"Na+": 1.0, "Cl-": 1.0}, "mean_activity_coefficients": {"NaCl": {"mole_fraction": 0.6584, "molality": 0.6355}}, "osmotic_coefficient": 0.92802, "water_activity": 0.96712, "log_water_activity": -0.033437}
```

`kinetics_library_json(request)`

```json
{"component": "111-82-0", "temperature": 350}
{"ok": true, "records": [{"id": "lauric_acid_methanol_amberlyst_15", "components": {"143-07-7": "lauric acid", "67-56-1": "methanol", "111-82-0": "methyl laurate", "7732-18-5": "water"}, "stoichiometry": {"143-07-7": -1, "67-56-1": -1, "111-82-0": 1, "7732-18-5": 1}, "phase": "liquid", "rate_law": "reversible_arrhenius_power_law", "basis": "concentration", "per": "catalyst_mass", "forward": {"orders": {"143-07-7": 1, "67-56-1": 1}, "A": 0.164, "Ea": 36500.0, "si": {"A": 0.000164, "Ea": 36500.0}}, "reverse": {"orders": {"111-82-0": 1, "7732-18-5": 1}, "A": 0.134, "Ea": 36600.0, "si": {"A": 0.000134, "Ea": 36600.0}}, "published_units": {"A": "m^6/(kmol s kg_cat)", "Ea": "kJ/kmol"}, "validity": {"temperature": [343.15, 383.15], "pressure": null, "concentration": null}, "conditions": "Dry hydrogen-form resin, 7 wt% of acid. The cited lauric acid profiles use a 1:1 feed.", "catalyst": "Amberlyst-15", "solvent": "No added solvent", "uncertainty": null, "source": {"publisher": "MDPI (Energies)", "title": "A Simple Pseudo-Homogeneous Reversible Kinetic Model for the Esterification of Different Fatty Acids with Methanol in the Presence of Amberlyst-15", "year": 2018, "url": "https://www.mdpi.com/1996-1073/11/7/1843", "license": "CC BY 4.0", "attribution": "Mauro Banchero and Giuseppe Gozzelino", "location": "Table 1 (Amberlyst-15, lauric acid), sections 2.2\u20132.3 and figures 5, 7 and 8"}, "cas_source": {"publisher": "US EPA", "title": "Inert Ingredients ordered alphabetically by Chemical Name", "year": 2004, "url": "https://www.epa.gov/sites/default/files/2016-05/documents/alphacomplete.pdf", "license": "US government public domain", "attribution": "US Environmental Protection Agency", "location": "CAS column for fatty acids, their methyl esters, methyl alcohol and water"}, "si_units": {"A": "m^6/(mol s kg_cat)", "Ea": "J/mol"}, "reaction": {"stoichiometry": {"143-07-7": -1, "67-56-1": -1, "111-82-0": 1, "7732-18-5": 1}, "basis": "concentration", "per": "catalyst_mass", "k0": 0.000164, "Ea": 36500.0, "orders": {"143-07-7": 1, "67-56-1": 1}, "reverse": {"k0": 0.000134, "Ea": 36600.0, "orders": {"111-82-0": 1, "7732-18-5": 1}}}}], "issues": []}
```

`fouling_json(request)`

```json
{"side": "tube", "temperature": 303.15, "velocity": 0.265258}
{"ok": true, "records": [{"id": "calcium_carbonate_scaling_water_untreated", "service": "calcium carbonate scaling water", "side": "tube", "conditions": {"treatment": "No electromagnetic treatment", "tube_material": "Copper", "tube_inner_diameter": {"value": 0.02, "unit": "m"}, "volume_flow": {"value": 8.3333e-05, "unit": "m^3/s"}, "velocity": {"value": 0.26526, "unit": "m/s"}, "inlet_temperature": {"value": 303.15, "unit": "K"}, "bath_temperature": {"value": 333.15, "unit": "K"}, "experimental_fluid_hardness": {"value": 1.0, "unit": "kg/m^3"}}, "validity": {"velocity": [0.2652582384864922, 0.2652582384864922], "temperature": [303.15, 303.15]}, "resistance_kind": "asymptotic", "published_resistance": {"value": 10.15, "unit": "10^-5 m^2 K/W"}, "resistance": {"value": 0.0001015, "unit": "m^2 K/W"}}], "issues": []}
```

`diffusion_data_json(request)`

```json
{"a": "7440-37-1", "b": "7440-59-7"}
{"ok": true, "records": [{"pair": [{"cas": "7440-37-1", "name": "argon"}], "phase": "gas", "solvent": "7440-59-7", "concentration": {"basis": "tracer", "mole_fraction": null}, "temperature": 77.2, "pressure": 101325, "method": "gas chromatography (tracer pulse dispersion)", "published": {"value": 0.071, "unit": "cm2/s"}, "coefficient_m2_s": 7.1e-06, "uncertainty": {"value": 0.0009, "unit": "cm2/s", "m2_s": 9e-08, "confidence_level": 0.9}, "comparisons": {"gas_fuller": {"coefficient_m2_s": 6.8542e-06, "relative_deviation": -0.034616}, "gas_chapman_enskog": {"coefficient_m2_s": 7.1099e-06, "relative_deviation": 0.0013902}}}], "validity": {"temperature": [77.2, 357], "pressure": [101325, 101325]}, "issues": [], "mean_relative_deviation": {"gas_fuller": -0.008176, "gas_chapman_enskog": -0.011352}}
```

`material_properties_json(request)`

```json
{"material": "stainless_steel_304", "property": "thermal_expansion", "temperature": 110}
{"ok": true, "records": [{"material": "stainless_steel_304", "property": "thermal_expansion", "unit": "1/K", "conditions": "Mean coefficient between this temperature and 293 K, curve fit", "source": {"publisher": "NIST", "year": 2018, "licence": "U.S. government work (public domain in the U.S.)", "attribution": "NIST, Material Measurement Laboratory", "title": "Cryogenic Material Properties: 304 Stainless", "url": "https://trc.nist.gov/cryogenics/materials/304Stainless/304Stainless_rev.htm", "location": "Curve fit equations and coefficients"}, "temperature_range": [60, 240], "points": [[60, 1.2455584981974252e-05], [80, 1.303961455774648e-05], [100, 1.3534523316062177e-05], [120, 1.3948510594219656e-05], [140, 1.4289764423529416e-05], [160, 1.4566453028571431e-05], [180, 1.478670729911505e-05], [200, 1.495858064516129e-05], [220, 1.5089942860273982e-05], [240, 1.518813367547172e-05]], "value": 1.3741516955140917e-05}], "issues": []}
```

`cost_correlations_json(request)`

```json
{"equipment": "packaged_jet_venturi", "material": "carbon_steel", "size": 0.4719474432}
{"ok": true, "records": [{"equipment": "packaged_jet_venturi", "material": "carbon_steel", "basis": "purchased_fob", "pressure": "Design pressure unspecified in Table 2.5", "size_variable": "saturated_actual_gas_flow", "unit": "m3/s", "size_range": [0.04719474432000001, 4.719474432000001], "base_date": "2002", "currency": "USD", "indices": ["CEPCI", "VAPCCI venturi scrubbers"], "equation": {"size_unit": "ft3/min", "coefficient": 4.5, "exponent": 1, "offset": 19000}, "source": {"publisher": "U.S. Environmental Protection Agency", "title": "EPA Air Pollution Control Cost Manual, Section 6, Chapter 2 (EPA/452/B-02-001)", "year": 2002, "url": "https://www.epa.gov/sites/default/files/2020-07/documents/c_allchs.pdf", "licence": "U.S. government work (public domain in the U.S.)", "attribution": "U.S. EPA Office of Air Quality Planning and Standards", "location": "Section 2.6 and Table 2.5"}, "base_cost": 23500.0, "target_cost": 23500.0, "target_date": "2002"}], "issues": []}
```

`list_tray_correlations_json(request)`

```json
{"tray_type": "sieve"}
{"ok": true, "records": [{"id": "bennett_1983", "tray_type": "sieve", "quantity": "clear_liquid_height", "unit": "m", "original": "Bennett, Agrawal and Cook, AIChE Journal 29 (1983), 434\u2013442, https://doi.org/10.1002/aic.690290313", "validity_basis": "The calibration range of the original paper was not verified.", "geometry": {"column_diameter": 0.152, "tray_diameter": 0.15, "hole_area_fraction": 0.071, "hole_diameter": 0.002, "hole_pitch": 0.006, "weir_height": 0.015, "tray_spacing": 0.24}}], "issues": []}
```

`list_tray_geometry_json(request)`

```json
{}
{"ok": true, "records": [{"tray_type": "sieve", "quantity": "hole_diameter", "unit": "m", "range": [0.003175, 0.0127]}], "issues": []}
```

`evaluate_tray_correlation_json(request)`

```json
{"id": "bennett_1983", "liquid_flow": 4.111111111111111e-05, "weir_height": 0.015, "weir_length": 0.1, "liquid_density": 1000, "gas_density": 2.5, "bubbling_velocity": 0.8222222222222222}
{"ok": true, "record": {"id": "bennett_1983", "tray_type": "sieve", "quantity": "clear_liquid_height", "unit": "m", "original": "Bennett, Agrawal and Cook, AIChE Journal 29 (1983), 434\u2013442, https://doi.org/10.1002/aic.690290313", "validity_basis": "The calibration range of the original paper was not verified.", "geometry": {"column_diameter": 0.152, "tray_diameter": 0.15, "hole_area_fraction": 0.071, "hole_diameter": 0.002, "hole_pitch": 0.006, "weir_height": 0.015, "tray_spacing": 0.24}}, "value": 0.0099198, "issues": []}
```

`compare_tray_correlations_json(request)`

```json
{"id": "bennett_1983", "liquid_flow": 4.111111111111111e-05, "weir_height": 0.015, "weir_length": 0.1, "liquid_density": 1000, "gas_density": 2.5, "bubbling_velocity": 0.8222222222222222, "baseline": 0.01914668}
{"ok": true, "record": {"id": "bennett_1983", "tray_type": "sieve", "quantity": "clear_liquid_height", "unit": "m", "original": "Bennett, Agrawal and Cook, AIChE Journal 29 (1983), 434\u2013442, https://doi.org/10.1002/aic.690290313", "validity_basis": "The calibration range of the original paper was not verified.", "geometry": {"column_diameter": 0.152, "tray_diameter": 0.15, "hole_area_fraction": 0.071, "hole_diameter": 0.002, "hole_pitch": 0.006, "weir_height": 0.015, "tray_spacing": 0.24}}, "value": 0.0099198, "issues": [], "baseline": 0.019147, "difference": -0.0092269}
```

`catalyst_data_json(request)`

```json
{}
{"ok": true, "records": [{"id": "ir_alumina", "catalyst": "Ir/Al2O3", "reaction": "carbon_tetrachloride_hydrodechlorination", "form": "cylinders", "particle_diameter": 0.003, "particle_density": null, "true_density": 4800, "bulk_density": 1300, "voidage": 0.73, "particle_porosity": 0.0522, "bet_surface_area": 90000, "active_mass_fraction": 0.3, "conditions": {"pressure": "atmospheric", "validity": {"temperature": [353.15, 433.15], "hydrogen_feed_ratio": [2, 10], "residence_time": [0.2, 0.8]}}, "within_reported_range": true, "reactor_inputs": {"packed_bed": {"catalyst_density": 1300, "voidage": 0.73, "particle_diameter": 0.003}, "trickle_bed": {"catalyst_density": 1300}}}], "issues": []}
```

`solubility_data_json(request)`

```json
{"solvent": "71-43-2", "temperature": 298}
{"ok": true, "records": [{"solute": {"cas": "91-20-3", "name": "naphthalene"}, "solvent": {"cas": "71-43-2", "name": "benzene"}, "kind": "regression", "temperature_range": [298.0, 313.0], "points": [{"temperature": 298, "mole_fraction": 0.29585179450259047}]}], "issues": []}
```

`corrosion_json(request)`

```json
{"grade": "SAF 2304", "mass_fraction": 0.1, "temperature": 353.15}
{"ok": true, "records": [{"grade": "SAF 2304", "mass_fraction": 0.1, "temperature": 353.15, "solute": "H2SO4", "solvent": "H2O", "aeration": "near_air_saturation", "class": 2, "rate_mm_per_year": [1.0, null]}], "issues": []}
```

`pump_catalog_json(request)`

```json
{}
{"ok": true, "records": [{"id": "water-example-2900", "licence": "Published numerical facts only. No vendor licence or certification.", "kind": "illustrative", "fluid": "water", "speed_rpm": 2900, "units": {"flow": "m3/s", "head": "m", "efficiency": "1", "npsh": "m"}, "flow_range": [0.002777777777777778, 0.016666666666666666], "curve": [{"flow": 0.002777777777777778, "head": 41.5, "efficiency": 0.3, "npsh": 1.6}, {"flow": 0.005555555555555556, "head": 40.2, "efficiency": 0.51, "npsh": 1.8}, {"flow": 0.008333333333333333, "head": 38.0, "efficiency": 0.64, "npsh": 2.2}, {"flow": 0.011111111111111112, "head": 34.8, "efficiency": 0.68, "npsh": 2.8}, {"flow": 0.013888888888888888, "head": 30.8, "efficiency": 0.64, "npsh": 3.5}, {"flow": 0.016666666666666666, "head": 25.8, "efficiency": 0.51, "npsh": 4.4}]}], "issues": []}
```

`compressor_catalog_json(request)`

```json
{}
{"ok": true, "records": [{"id": "ecalc-advanced", "attribution": "Equinor eCalc", "licence": "LGPL-3.0", "licence_url": "https://github.com/equinor/ecalc/blob/854880c833f6fdcd60e0ed34b465dff52d68b54c/LICENSE", "kind": "illustrative", "limits": "chart_endpoints_only", "units": {"flow": "m3/s", "head": "J/kg", "speed": "rpm", "efficiency": "1"}, "speed_range": [7500, 10500], "lines": [{"speed": 7500, "points": [{"flow": 0.8333333333333334, "head": 83356.525, "efficiency": 0.72}, {"flow": 0.9722222222222222, "head": 78453.2, "efficiency": 0.75}, {"flow": 1.1111111111111112, "head": 73549.875, "efficiency": 0.74}, {"flow": 1.25, "head": 63743.225, "efficiency": 0.7}]}, {"speed": 10500, "points": [{"flow": 1.1388888888888888, "head": 161809.72499999998, "efficiency": 0.72}, {"flow": 1.2777777777777777, "head": 156906.4, "efficiency": 0.73}, {"flow": 1.3888888888888888, "head": 152003.07499999998, "efficiency": 0.74}, {"flow": 1.5277777777777777, "head": 142196.425, "efficiency": 0.74}, {"flow": 1.6666666666666667, "head": 132389.775, "efficiency": 0.72}, {"flow": 1.8055555555555556, "head": 117679.79999999999, "efficiency": 0.7}]}]}], "issues": []}
```

`tool_json("methane_hydrate", "null", request)`, columns shortened

```json
{"temperature": 278.15, "pressure": 6000000.0}
{"ok": true, "values": {"hydrate_pressure": {"value": 4320000.000000001, "unit": "Pa"}, "hydrate_temperature": {"value": 281.58531224590917, "unit": "K"}, "margin": {"value": -3.435312245909188, "unit": "K"}}, "issues": [{"severity": "warning", "code": "hydrate_stable", "message_key": "issues.hydrate_stable", "target": null, "params": {"target": ""}}], "columns": {"temperature": {"unit": "K", "values": [273.15, 273.65]}, "boundary": {"unit": "Pa", "values": [2630000.0, 2766068.7512420826]}}}
```

### Hydrate of a gas mixture (T355, T1302)

`tool_json("gas_hydrate", document, {"stream": "S1", "temperature": 278.15, "pressure": 6e6, "water_activity": 1})`: values `hydrate_temperature`, `margin`, `hydrate_pressure`, `structure`, `hydration_number`; columns `line_temperature`, `boundary`.

### Utility-based sequence column pressures (T1513)

Add `"pressure_selection": {}` to a `distillation_sequences_json` request
for utility-based pressure selection, or pass
`"pressure_selection": {"decomposition_temperature": value}` with a
documented limiting temperature in K. Without the option, `pressure`
still specifies every column. With it, the same input supplies one trial
pressure. The fresh feed retains its own pressure.

Pass the resulting comparison to `screen_sequences_json`. It writes each
selected column pressure in Pa into the candidate OPD document and its
screening evidence. A train without a qualified pressure selection stays
unresolved. `evaluate_sequences_json` carries these pressures forward
and checks utilities and any supplied temperature limit at the rigorous
solution. `sequence_report_json` shows the trial input and selected
pressures. The option is available through the engine request. See the
[engineering replay](../validation/t1513/README.md) for its scope and cost basis.

### Condenser-to-reboiler heat recovery (T1514)

Add `"heat_integration": {"donor": "second"}` to a ternary
`distillation_sequences_json` request. An empty object defaults to the
second column's condenser. Choose `"first"` for the other direction.
The receiving reboiler is on the other column. The option works with
either common or utility-selected baseline pressures.

Pass the comparison through `screen_sequences_json` and
`evaluate_sequences_json`. For a single topology use
`{"candidate": "SEQ-1"}` in the evaluation request. The candidate's
`rigorous` field holds the stand-alone base case. The
`heat_integration` field holds the linked study, its status, figures and
any trial issues. It enforces a 10 K minimum approach under the isothermal
column-duty model, with up to two donor pressure trials. The linked
rigorous document records gross duties. The link and the trim duties are
study results. `sequence_report_json` exposes these figures, including the
annual utility saving, scenario uncertainty and incremental estimated
capital. This paired study has its own fixed 8000 h/year cost basis.

The Sequences interface lacks the heat recovery controls, cost comparison,
and a flowsheet representation of the thermal link. See the engine
[replay and partial published comparison](../validation/t1514/README.md).

### Several feeds and mixed products (T1515)

In a `distillation_sequences_json` request, replace `feed` with `feeds` to
submit a list of feed states. A one-entry list produces the original request
basis. For two or more entries the OPD flowsheet contains every inlet and an
adiabatic mixer at the lowest feed pressure. Supply each inlet's pressure
in Pa, flow in mol/s, mole fractions and either temperature in K or vapour
fraction. The lowest inlet pressure also defaults the column pressure.

Replace `targets` with `product_groups` to request mixed products. This example
uses the light-to-heavy order pentane, hexane, heptane.

```json
{
  "product_groups": [
    {"components": ["pentane"], "purity": 0.98, "recovery": 0.98},
    {
      "components": ["hexane", "heptane"],
      "purity": 0.98,
      "recovery": 0.98,
      "composition_ranges": {"hexane": [0.45, 0.55], "heptane": [0.45, 0.55]}
    }
  ]
}
```

The ordered groups must cover every component once. Purity is the sum of
the members' mole fractions in the entire product. Recovery uses all
members' molar flows across all submitted feeds. Each optional inclusive
range checks a member's mole fraction in the entire product. Candidates
split only between groups. The lightest member identifies each stream in
`candidate.products`. Rigorous product records also provide `components`
and the measured member `composition` on grouped requests.

Pass the comparison through `screen_sequences_json` and
`evaluate_sequences_json` as usual. The new options use fixed pressures
and keep eligible candidates through shortcut screening. Rigorous grouped
evaluation supports two products when one is a singleton. It checks the
requested ranges on the solved product. Other groupings stay at screening.
The Sequences interface has no multiple-inlet controls, group and range
editor, or grouped results view. See the
[engineering replay and limits](../validation/t1515/README.md).

### Binary pressure swing (T1518)

Call `opd_engine.runtime.pressure_swing(doc, request)`. The OPD
document supplies two components and NRTL, UNIQUAC or Wilson pair data.
Configure a fresh TP feed, the two columns in ascending pressure order,
a recycle tray for the selected first column, and common product minima.

```json
{
  "feed": {
    "temperature": {"value": 298.15, "unit": "K"},
    "pressure": {"value": 100000, "unit": "Pa"},
    "molar_flow": {"value": 27.7777777778, "unit": "mol/s"},
    "mole_fractions": {"acetone": 0.5, "methanol": 0.5}
  },
  "columns": [
    {"pressure": 100000, "stages": 16, "feed_stage": 8, "reflux_ratio": 6},
    {"pressure": 1000000, "stages": 20, "feed_stage": 10, "reflux_ratio": 4}
  ],
  "recycle_stage": 8,
  "purity": 0.995,
  "recovery": 0.995,
  "circulation_factor": 2.5,
  "solve": true
}
```

Pressures are absolute. The number of stages includes the condenser and
reboiler. Inlet trays are between those two stages. The circulation factor is greater than one and defaults to
1.2. `solve` defaults to true. With `solve: false` a qualifying
screen returns `candidate` and a ready-to-solve OPD document. The
response names the composition axis and reports both azeotropes, signed
shift, the screening limit, the selected feed pressure, the balance
estimate and the design recycle. Refusals such as `shift_too_small`
return a reason and the available equilibrium evidence. A numerical
failure reports `not_converged`. A converged point missing a product or
balance criterion reports `specifications_not_met` and retains its
calculated evidence. A qualifying solve reports `solved`, includes
the OPD results and reports the product and component balances. The
response carries `validation: "not_validated"`.

The Sequences interface lacks pressure-swing request controls and a view
of the two-pressure screen, design choice and recycle evidence. See
[the replay and source limits](../validation/t1518/README.md).
### Sequence ranking robustness (T1520)

Call `sequence_robustness(comparison, request)` in Python with the
`comparison` returned by `evaluate_sequences` or `cost_sequences`.
The call returns a separate D988 report. For example:

```json
{
  "operating_hours": 8000,
  "relative_uncertainty": 0.1,
  "price_ranges": {"lp_steam": [0, 1e-7], "cooling_water": [0, 1e-7]},
  "hours_range": [6000, 8784],
  "feed_range": [90, 110],
  "feed_pair": ["SEQ-1", "SEQ-2"],
  "feed_budget": 24,
  "methods": [{"package": "PR"}, {"package": "SRK"}]
}
```

All request fields are optional. `prices` overrides base tariffs by utility
service in USD/J. Sweep tariffs are absolute in USD/J and hold the base
service assignments and duties fixed. Hours are in h/year. The operating
time defaults to the saved basis or 8000 h/year. `include_capital: true`
also includes the saved annual capital charge and requires a USD costing
basis and total module cost for each eligible train. Rigorous trials on
that basis recalculate the equipment cost. Feed range endpoints are in
mol/s. Use `feed_pair` to select two eligible candidates when more than
two are present. Feed and method trials require one fresh feed and
stand-alone columns using the flowsheet's thermo settings.

The base and scenario points include annual cost, operating utility CO2,
and the non-dominated candidates among points with both values. Pair
gaps are first candidate minus second. A null `lower_cost` means the cost
difference is inside the inclusive D772 band. Affine sweeps return
the verified equality when it lies in range, open intervals of
distinguishable or indistinguishable cost, any interior band edges,
and pointwise results at the submitted endpoints. The algebraic equality
can lie outside the requested or physical range. A feed response contains
all compared trials and the final bracket. `none_bracketed` describes
the sampled signs, and `trial_unresolved` or `budget_exhausted` leaves
the turning point unavailable. The methods list contains one snapshot per
submitted thermo record. All results are marked `not_validated`.

The Sequences interface lacks tariff, hours, feed and method sweep inputs,
a turning-point and uncertainty view, and a cost versus CO2 frontier.
See the [D988 replay and limits](../validation/t1520/README.md).
### Feed flash before a direct ternary train (T1516)

Add `"feed_flash": {}` to a `distillation_sequences_json` request with
one ternary feed, three singleton products and fixed column pressure equal
to the feed pressure. Pass the comparison through `screen_sequences_json`
and `evaluate_sequences_json`. The usual candidates and product IDs are
used. Their `feed_flash` field records the phase-gate result and the reason
for refusal or a numerical failure. The direct candidate can have an
alternate rigorous flowsheet in `feed_flash.rigorous.document`. The liquid
enters the first column at its original feed tray, and the vapour enters
one tray above it. The utility verdict requires both trains to meet the
common purity and recovery checks. Module capital is reported separately
when sizes and prices are available. Cost search keeps these paired designs
fixed. The Sequences interface lacks the opt-in control, phase evidence,
paired utility and capital results, and a way to open the alternate flowsheet
from the comparison. See [D985 replay and limits](../validation/t1516/README.md).

### Absorber and stripper for a refrigerated binary split (D990)

Call `compare_absorber(request)` or `compare_absorber_json(request_json)`
in `opd_engine.runtime`. This separate opt-in entry point takes a complete
request and returns the ordinary column and, if offered, the solvent
alternative. [Complete request](../validation/t1517/request.json)

- List the two molecular `components` in light-to-heavy order, a distinct
  pure `solvent`, and the common `thermo` package. Use the component IDs in
  any property parameters. Supply `feed_temperature` in K, `feed_pressure`
  in Pa, `feed_rate` in mol/s, `feed_light_fraction`, and the two `targets`
  (minimum molar `purity` and fresh-feed `recovery`).
- Set `ordinary.pressure` (Pa), `stages`, `feed_stage`, `distillate_rate`
  (mol/s), `light_purity`, `reflux_min` and `reflux_max`. Set absorber and
  stripper pressures (Pa) and stages, the `stripper_feed_stage` and
  `stripper_reflux`, the `recycle_rate` and `makeup_rate` (mol/s),
  `lean_temperature` and `rich_temperature` (K), and `pump_efficiency`.
  The recycle setpoint is the total stripper bottoms molar rate.
- Optionally supply `solvent_price` (USD/mol), `operating_hours` (default
  8000 h/year) and `relative_uncertainty` (default 0.10). A missing price
  leaves the annual operating cost verdict undecided.

The refrigeration gate checks the solved total condenser against the default
utility catalogue at a 10 K approach. Refrigeration and refrigerated water
both qualify. Cooling water returns `refused`. A failed solve or unavailable
condenser service returns `unresolved`. The feed must be at least 99 mol%
vapour. Each route returns its OPD document, engine issue codes, and
available product and utility results. The alternative reports solvent
recovery, loss in each product and make-up. An `unmatched` result supplies
the solved routes for adjusting the submitted designs. The `matched`
result checks full-stream purities, fresh-feed recoveries and relative
product rates within 0.005 and applies D772 to annual operating cost when
both utility plans and the solvent price are available.

The Sequences interface needs inputs for the solvent and both designs, a
paired product and balance display, and controls for viewing the two OPD
flowsheets and their utility and solvent costs. [Engineering replay](../validation/t1517/README.md)
### Reaction recycle candidates (T1535)

Call `recycle_candidates_json(request_json)`. The Python entry point is
`opd_engine.runtime.recycle_candidates(request)`. The
[replay](../validation/t1535/replay.py) supplies a complete HDA request
through `hda_request()`.

| Request field | Shape |
| --- | --- |
| `components`, `thermo` | OPD CAS components in increasing normal boiling order and an OPD PR or SRK thermo object |
| `roles` | One entry per component ID with `role` (`reactant`, `product`, `byproduct` or `impurity`), `light` and `valuable` booleans |
| `gas_feed`, `liquid_feed` | OPD states with temperature in K, pressure in Pa, flow in mol/s and mole fractions. The liquid feed is pure conversion-key reactant. |
| `reactions` | One or two ordered objects with `stoichiometry` (signed coefficients by component ID), `key` and per-pass `conversion` in (0, 1). Optional `reversible` describes a secondary reaction. Use a fixed forward conversion when removing that by-product. |
| `reactor_temperature`, `separator_temperature` | Positive numbers in K. The separator is colder than the reactor. |
| `reactor_pressure`, `separator_pressure` | Positive numbers in Pa. The feed and separator pressures can equal or fall below reactor pressure. |
| `purge_fraction` | Fraction of separated vapor sent to purge, in (0, 1) |
| `compressor_efficiency`, `pump_efficiency` | Fractions in (0, 1] |
| `phase_split` | `flash` by default, or `sharp` for a perfect split |

The result has `ok`, `issues` and `candidates`. Each candidate provides
`id`, `validation`, `decisions`, `reasons` and a `document` usable by the
normal OPD solver. A refusal has an empty candidate list and an issue code
with a readable `reason`. Candidate generation checks inputs and OPD
structure. Check convergence, phase split and stream specifications after
solving. See the [supported decisions](REACTION_RECYCLE.md).
## Design brief (T1538)

`design_brief_json(request_json)` takes a single request and returns a
versioned answer. For example, screen the fresh toluene and hydrogen feeds
for benzene at 25 mol/s.

```json
{"version":"1","product":"benzene","capacity":25,"purity":0.99,"raw_materials":["hda-toluene-feed","hda-hydrogen-feed"],"operating_hours":8000,"annual_amount":720000000,"objective":"meet_specifications","investment_limit":null}
```

Selected answer fields show the coverage level and the eligible route ID.

```json
{"version":"1","ok":true,"missing":[],"contradictions":[],"annual_amount_from_capacity":{"value":720000000.0,"unit":"mol/year"},"coverage":"template_without_cost","validation":"not_validated","next_step":{"action":"check_template_specifications","routes":["hda-benzene-plant-template"]},"refusal":null}
```

The full answer includes accepted fields and all three benzene route rows.
Use the next-step route IDs to check the template limits and solved outlet
targets. The interface has no brief form or coverage view.
See [the request fields and handoff contract](DESIGN_BRIEF.md).

### Candidate heat recovery (T1536)

Pass a converged reference OPD document and a request to
`candidate_heat_recovery_json(solved_json, request_json)`. The Python
entry point is `opd_engine.runtime.candidate_heat_recovery(solved, request)`.

```json
{"operating_hours":8000,"capital_charge":0.2,"relative_uncertainty":0.1}
```

The required fields specify hours per year, the annual fraction of bare-module
capital and the relative uncertainty of the annual estimate. Optional fields
are `approach` (process K, default 10), `cepci` (default 397) and
`heat_transfer_coefficient` (W/m²/K, default 500). The result includes a
solved `document`, `matches` with W, K and m², `omissions`,
`excluded_loads`, `pinch_targets`, `utility_excess` and recycle
iterations for the modified document. `before` and `after` provide loads
in W, capital in USD and annual costs in USD/year. `endpoint_changes`
reports maximum temperature, pressure, vapor fraction and component rate
differences. Compare recycle iterations with the original simulation's
`recycle_converged` issues. An `ok: false` response supplies issues or
failed trial details. See [scope and checks](HEAT_RECOVERY.md).

### Benzene design study (T1539)

Pass one request to `design_study_json(request_json, stop=None)`.
The optional stop callback returns true to stop at the next checkpoint.
Python callers may use `opd_engine.design.study.design_study(request, stop=...)`.

```json
{"brief":{"version":"1","product":"benzene","capacity":7.85,"purity":0.994,"raw_materials":["hda-toluene-feed","hda-hydrogen-feed"],"objective":"meet_specifications","investment_limit":null},"max_solves":24,"max_seconds":100}
```

Read `termination`, `solves`, `seconds`, `steps` and `best_so_far` at
the top level. Each `steps` value contains `solves` and elapsed wall-clock
`seconds`, with sizing and pricing attributed to their own step.
`candidates` contains both cut orders, each with its status, reason,
ordinary OPD `document`, achieved product, cost coverage, D772 verdict
and its step counters. The trial history includes failed and interrupted
OPD inputs. `column_seeds` measures standalone solves, which share the
request budget with the coupled loop. Sizes are under `cost.column_sizes`.
When a solve finishes after the time limit its result can
still be used. A stopped request may return `ok: true` when it retains a
feasible project. See [study scope and interface gaps](DESIGN_STUDY.md).

### Azeotrope split (T1519)

Call `opd_engine.runtime.azeotrope_split(doc, request)`. The source OPD
supplies components and NRTL or UNIQUAC with documented pairs. The
separate request supplies a binary `feed` in OPD quantities (mol/s, Pa,
K or saturated liquid), `key` (component ID), common absolute `pressure`
(Pa), `purity` and `recovery` (mole basis), and optional `solve`
(default true).

- `mode: "extractive"` takes a third component ID `solvent`,
  `solvent_temperature` (K), `recycle_rate`, `makeup_rate` and
  `distillate_rate` (mol/s), `solvent_stage` and two `columns` in
  extractive/recovery order. Each has `stages`, `feed_stage` and
  `reflux_ratio`. Stages count the total condenser and kettle
  reboiler. The named key leaves the extractive overhead and the other
  fresh component leaves the recovery overhead. The recycle rate fixes
  total solvent-loop circulation. The specified make-up is checked against
  solvent lost in the external products.
- `mode: "decanter"` takes `decanter_temperature` (K) and two
  `columns` in light/heavy liquid order, each with `stages` (includes
  the reboiler) and `boilup_ratio`. Both columns take liquid at the top
  tray and send vapor to a common cooler and decanter. Choose the light
  liquid's component as `key`; both products leave at the bottoms.

Read `status`, `reason`, `issues`, `product_ports` and residue/phase
`evidence`. A `candidate` has an unsolved OPD `document` after a
passing screen. `solved` adds `products`, `solved_recycle`,
`component_balances` and extractive `solvent_loss`.
`not_converged` retains the candidate for diagnosis.
`specifications_not_met` retains the converged document and lists the
failed checks. Invalid input or a refused screen yields no candidate.
See the [D994 replay](../validation/t1519/README.md). The browser lacks
controls to submit this request, display the screen decision and import
the generated candidate directly from its response.

