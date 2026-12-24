/** Units of plant tags by dimension; the engine converts them (UNITS in plant_data.py, kept equal by a test). */
export const PLANT_UNITS = {
  temperature: ["degC", "K", "degF"],
  pressure: ["bar", "barg", "kPa", "kPag", "MPa", "Pa", "psia", "psig"],
  mass_flow: ["kg/h", "t/h", "kg/s", "lb/h"],
  molar_flow: ["kmol/h", "mol/s"],
  volumetric_flow: ["m3/h", "m3/s", "L/min"],
  power: ["kW", "MW", "W"],
  fraction: ["%", "1"],
} as const;
export type PlantDimension = keyof typeof PLANT_UNITS;

export const PLANT_QUANTITIES: Record<"stream" | "unit", Record<string, PlantDimension>> = {
  stream: { temperature: "temperature", pressure: "pressure", mass_flow: "mass_flow", molar_flow: "molar_flow", volumetric_flow: "volumetric_flow",
    vapor_fraction: "fraction", mole_fraction: "fraction" },
  unit: { duty: "power", power: "power", condenser_duty: "power", reboiler_duty: "power", temperature: "temperature", pressure: "pressure" },
};
