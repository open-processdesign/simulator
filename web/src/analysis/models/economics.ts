import type { Form, ModelDef } from "./types";

/** Which size an item is priced by. */
const SIZES: Record<string, string[]> = {
  size_m3: ["vertical_vessel", "horizontal_vessel", "floating_roof_tank", "cone_roof_tank", "plate_and_frame_filter"],
  size_m2: ["shell_and_tube", "air_cooler", "spiral_plate_exchanger", "vertical_tube_evaporator", "horizontal_tube_evaporator", "direct_rotary_dryer", "drum_dryer", "tray_dryer", "fabric_filter", "drum_filter"],
  size_W: ["furnace", "gyratory_crusher", "ring_granulator", "ball_mill", "roller_mill", "agitator", "gas_turbine_large", "steam_turbine"],
  size_m: ["sieve_tray_column", "valve_tray_column", "bottom_suspended_centrifuge", "top_suspended_centrifuge", "conveyor_centrifuge"],
  size_m3_s: ["cooling_tower_field", "cartridge_filter", "rotary_pump", "centrifugal_pump_flow", "duplex_pump", "triplex_pump", "vacuum_pump_one_stage", "vacuum_pump_two_stage",
    "reciprocating_compressor_60", "reciprocating_compressor_440", "centrifugal_compressor_50", "centrifugal_compressor_150"],
  size_kg_s: ["package_boiler"],
};
const sized = (key: string) => (f: Form) => SIZES[key].includes(String(f.equipment));
const KINDS: [string, string, number][] = [["size_m3", "volume", 10], ["size_m2", "area", 100], ["size_W", "power", 75000], ["size_m", "length", 1.2], ["size_m3_s", "volumetric_flow", 0.03], ["size_kg_s", "mass_flow", 3]];
const COLUMN = (f: Form) => String(f.equipment).endsWith("_column");

/** Purchased and installed cost of one item (T502-T506). */
export const EQUIPMENT_PRICE: ModelDef = {
  tool: "equipment_price",
  fields: [
    { key: "equipment", options: ["shell_and_tube", "air_cooler", "spiral_plate_exchanger", "furnace", "vertical_vessel", "horizontal_vessel", "sieve_tray_column", "valve_tray_column", "floating_roof_tank", "cone_roof_tank",
      "centrifugal_pump_flow", "rotary_pump", "duplex_pump", "triplex_pump", "vacuum_pump_one_stage", "vacuum_pump_two_stage", "centrifugal_compressor_50", "centrifugal_compressor_150", "reciprocating_compressor_60",
      "reciprocating_compressor_440", "steam_turbine", "gas_turbine_large", "agitator", "cooling_tower_field", "package_boiler", "vertical_tube_evaporator", "horizontal_tube_evaporator", "gyratory_crusher", "ring_granulator", "ball_mill",
      "roller_mill", "direct_rotary_dryer", "drum_dryer", "tray_dryer", "bottom_suspended_centrifuge", "top_suspended_centrifuge", "conveyor_centrifuge", "cartridge_filter", "plate_and_frame_filter", "fabric_filter", "drum_filter"], start: "shell_and_tube" },
    ...KINDS.map(([key, kind, start]) => ({ key, kind, start, when: sized(key) })),
    { key: "trays", kind: "number", start: 20, whole: true, when: COLUMN },
    { key: "count", kind: "number", start: 1, whole: true },
    { key: "design_pressure", kind: "pressure", start: 5e5 },
    { key: "temperature", kind: "temperature", start: 400 },
    { key: "material", options: ["carbon_steel", "ss304", "ss316", "ss310", "ss410", "rubber_lined", "bronze", "monel", "ss304_tubes", "aluminum_tubes", "monel_tubes"], start: "carbon_steel" },
    { key: "process", options: ["liquid", "gas", "solids", "solids_gas"], start: "liquid" },
    { key: "index", kind: "number", start: 389.5 },
  ],
  figures: [["purchase_cost", "money"], ["installed_cost", "money"], ["installation_ratio", "number", 2], ["factored_installed_cost", "money"], ["piping_cost", "money"], ["instrument_cost", "money"],
    ["material_factor", "number", 2], ["pressure_factor", "number", 2], ["other_purchase_cost", "money"]],
  charts: KINDS.map(([key, kind]) => ({ key: `cost_by_${key}`, x: key, xKind: kind, y: ["purchased", "installed"], yKind: "money", from: 0 })),
};

/** Half an hour in a shift of eight. */
const SHIFT = 0.5 / 8;
/** Yearly cost in three scenarios (T507). The form opens with the packed tower absorber of the EPA cost manual. */
export const OPERATING_COST: ModelDef = {
  tool: "operating_cost",
  fields: [
    { key: "operating_hours", kind: "number", start: 8000 },
    { key: "production", kind: "mass_flow" },
    { key: "capital", kind: "money", start: 317550 },
    { key: "interest_rate", kind: "fraction", start: 0.1 },
    { key: "recovery_years", kind: "number", start: 15 },
    { key: "low_load", kind: "fraction", start: 0.8 },
    { key: "high_load", kind: "fraction", start: 1 },
    { key: "items", named: true, columns: [{ key: "group", options: ["labour", "maintenance", "materials", "utilities", "overhead"] }, { key: "basis", options: ["hour", "product", "year", "capital", "labour"] },
      { key: "low", kind: "number", optional: true }, { key: "base", kind: "number" }, { key: "high", kind: "number", optional: true }],
      rows: ([["Operators", "labour", "hour", SHIFT * 15.64], ["Supervision", "labour", "hour", SHIFT * 15.64 * 0.15], ["Water", "materials", "hour", 7.16 * 0.06 * 0.2], ["Caustic", "materials", "hour", (3.06 * 62 * 0.15) / 0.76],
        ["Waste water", "materials", "hour", 7.16 * 0.06 * 3.8], ["Maintenance", "maintenance", "hour", SHIFT * 17.21], ["Spare parts", "maintenance", "hour", SHIFT * 17.21], ["Electricity", "utilities", "hour", 36.4 * 0.0461],
        ["Overhead", "overhead", "labour", 0.6], ["Administration", "overhead", "capital", 0.02], ["Tax", "overhead", "capital", 0.01], ["Insurance", "overhead", "capital", 0.01]] as [string, string, string, number][])
        .map(([name, group, basis, base]) => ({ name, group, basis, low: null, base, high: null })), blank: { name: "", group: "materials", basis: "year", low: null, base: 0, high: null } },
    { key: "sources", text: 6, start: ["Operators", "Supervision", "Water", "Caustic", "Waste water", "Maintenance", "Spare parts", "Electricity", "Overhead", "Administration", "Tax", "Insurance"].map((n) => `${n}: EPA cost manual, section 5.2, ch. 1, table 1.6`).join("\n") },
  ],
  figures: [["annual_opex", "money"], ["variable_opex", "money"], ["fixed_opex", "money"], ["capital_recovery", "money"], ["total_annual_cost", "money"], ["cost_per_product", "number", 4], ["low_annual_opex", "money"], ["high_annual_opex", "money"]],
  request: ({ operating_hours, ...request }) => ({ ...request, operating_time: Number(operating_hours) * 3600 }),
};

/** Distribution of project capital and net present value (T508). */
export const ECONOMIC_RISK: ModelDef = {
  tool: "economic_risk",
  fields: [
    { key: "items", named: true, columns: [{ key: "role", options: ["capital", "revenue", "operating_cost"] }, { key: "low", kind: "money", optional: true }, { key: "base", kind: "money" }, { key: "high", kind: "money", optional: true }],
      rows: [{ name: "Column", role: "capital", low: 700000, base: 1000000, high: 1500000 }, { name: "Heat exchangers", role: "capital", low: 350000, base: 500000, high: 750000 },
        { name: "Sales", role: "revenue", low: 1900000, base: 2000000, high: 2100000 }, { name: "Operation", role: "operating_cost", low: 1500000, base: 1600000, high: 1700000 }],
      blank: { name: "", role: "capital", low: null, base: 0, high: null } },
    { key: "distribution", options: ["triangular", "uniform", "normal"], start: "triangular" },
    { key: "correlation", kind: "fraction", start: 0.5 },
    { key: "operating_years", kind: "number", start: 15 },
    { key: "discount_rate", kind: "fraction", start: 0.1 },
    { key: "low_discount_rate", kind: "fraction" },
    { key: "high_discount_rate", kind: "fraction" },
    { key: "samples", kind: "number", start: 2000, whole: true },
  ],
  figures: [["base_capital", "money"], ["capital_p10", "money"], ["capital_p50", "money"], ["capital_p90", "money"], ["contingency", "fraction"], ["base_npv", "money"], ["npv_mean", "money"], ["npv_deviation", "money"], ["npv_p10", "money"], ["npv_p90", "money"],
    ["loss_chance", "fraction"], ["base_irr", "fraction"], ["irr_p10", "fraction"], ["irr_p90", "fraction"], ["base_payback", "number", 1]],
  charts: [{ key: "chance", x: "npv", xKind: "money", y: ["chance"], yKind: "fraction", from: 0 }],
};
