/**
 * TypeScript view of the OPD flowsheet format v0.1 (source of truth:
 * schema/flowsheet.schema.json). All quantities are SI.
 */
export interface Quantity {
  value: number;
  unit: string;
}

export interface PetroleumProperties {
  mean_boiling_point_K: number;
  molar_mass_kg_mol: number;
  critical_temperature_K: number;
  critical_pressure_Pa: number;
  critical_volume_m3_mol: number;
  acentric_factor: number;
}

/** A component the databases do not have; values left out are estimated by the engine. */
export interface UserProperties {
  molar_mass_kg_mol?: number;
  boiling_point_K?: number;
  critical_temperature_K?: number;
  critical_pressure_Pa?: number;
  critical_volume_m3_mol?: number;
  acentric_factor?: number;
  heat_of_formation_J_mol?: number;
  gibbs_of_formation_J_mol?: number;
  gas_heat_capacity?: { coefficients: number[]; T_min: number; T_max: number };
  antoine?: { A: number; B: number; C: number; T_min: number; T_max: number };
  joback_groups?: Record<string, number>;
}

export type CorrelatedProperty = "vapor_pressure" | "heat_of_vaporization" | "gas_heat_capacity" | "liquid_heat_capacity" | "liquid_density"
  | "liquid_viscosity" | "gas_viscosity" | "liquid_conductivity" | "gas_conductivity" | "surface_tension";

/** An entered temperature equation: factor × equation(T in K) in SI units, molar basis (T186). */
export interface PropertyCorrelation {
  property: CorrelatedProperty;
  equation: string;
  coefficients: number[];
  factor?: number;
  T_min: number;
  T_max: number;
  reference?: string;
}

export interface Component {
  id: string;
  name: string;
  cas?: string;
  petroleum?: PetroleumProperties;
  user?: UserProperties;
  correlations?: PropertyCorrelation[];
  formula?: string;
}

export type ThermoPackage = "IDEAL" | "PR" | "PRSV" | "SRK" | "NRTL" | "WILSON" | "UNIQUAC" | "UNIFAC" | "UNIFAC_DORTMUND" | "PCSAFT" | "CPA" | "IAPWS97" | "MARGULES" | "VANLAAR" | "REGULAR" | "TCPR" | "BWRS" | "LKP" | "FLORY" | "KVALUE" | "GRAYSON" | "GERG2008" | "PSRK" | "PITZER";
export type ParameterSource = "database" | "user" | "literature" | "regression" | "default";

export interface BinaryParameter {
  i: string;
  j: string;
  name: string;
  value: number;
  source: ParameterSource;
  reference?: string;
}

/** K = y/x of one component at one pressure: ln K = a + b/T + c ln T + d T + e T², or a table. */
export interface KValue {
  component: string;
  pressure: number;
  coefficients?: number[];
  t_min?: number;
  t_max?: number;
  points?: { temperature: number; k: number }[];
  reference?: string;
}

export interface Thermo {
  package: ThermoPackage;
  binary_parameters?: BinaryParameter[];
  /** Dissolved gases that follow Henry's law (NRTL and WILSON). */
  henry_components?: string[];
  /** Method for enthalpy, entropy and volume, when not the one of the equilibrium. */
  enthalpy?: ThermoPackage;
  /** Used by KVALUE. */
  k_values?: KValue[];
}

export interface Unit {
  id: string;
  type: string;
  label?: string;
  specs?: Record<string, Quantity>;
  options?: Record<string, unknown>;
  /** Property method and parameters of this unit alone (T344). */
  thermo?: Thermo;
}

export interface StreamState {
  temperature?: Quantity;
  pressure?: Quantity;
  molar_flow?: Quantity;
  vapor_fraction?: Quantity;
  mole_fractions?: Record<string, number>;
  /** Inert solids beside the fluid, by name (T159B2). */
  solids?: Record<string, SolidFlow>;
}

/** Flow (kg/s), density (kg/m³) and specific heat (J/(kg·K)) of a solid; sizes in m with the mass share passing. */
export interface SolidFlow {
  mass_flow: number;
  density?: number;
  specific_heat?: number;
  psd?: { size: number; passing: number }[];
}

/** Solved stream (T140): the state plus derived properties; one the engine cannot give is absent. */
export interface StreamResult extends StreamState {
  mass_flow?: Quantity;
  volumetric_flow?: Quantity;
  molar_mass?: Quantity;
  density?: Quantity;
  molar_enthalpy?: Quantity;
  enthalpy_flow?: Quantity;
  molar_entropy?: Quantity;
  molar_heat_capacity?: Quantity;
  viscosity?: Quantity;
  mass_fractions?: Record<string, number>;
  /** Salt solutions (T359): pH, ionic strength and the molality of every ion and molecule in the water. */
  ph?: Quantity;
  ionic_strength?: Quantity;
  species?: Record<string, Quantity>;
}

export interface Stream {
  id: string;
  label?: string;
  from: { unit: string; port: string };
  to: { unit: string; port: string };
  state?: StreamState;
}

export interface StudyVariable {
  kind: "unit" | "stream" | "formula" | "plant";
  id: string;
  field: string;
}

export interface FlowsheetStudy {
  sets?: { source: StudyVariable; destination: StudyVariable; factor?: number; offset?: number }[];
  adjust?: { variable: StudyVariable; observe: StudyVariable; target: Quantity; lower: number; upper: number }[];
  sensitivity?: { variable: StudyVariable; values: number[]; observe: StudyVariable[] };
  formulas?: { id: string; expression: string; variables?: Record<string, StudyVariable>; unit?: string; destination?: StudyVariable }[];
  optimize?: {
    goal: "minimize" | "maximize"; objective: StudyVariable;
    variables: { variable: StudyVariable; lower: number; upper: number }[];
    constraints?: { observe: StudyVariable; lower?: number; upper?: number }[];
  };
}

export interface EconomicsInputs {
  currency?: string;
  equipment_cost_source?: "quoted" | "turton";
  costed_unit_ids?: string[];
  reference_purchase_cost?: number;
  reference_cepci?: number;
  estimate_cepci?: number;
  installation_factor?: number;
  other_capex?: number;
  annual_opex?: number;
  annual_revenue?: number;
  operating_years?: number;
  discount_rate?: number;
}

/** Where a unit is drawn and how it looks; never process data. */
export interface UnitLayout {
  x: number;
  y: number;
  /** Equipment subtype drawn on the flowsheet (D067), e.g. "kettle". */
  symbol?: string;
  /** Colour picked for this unit, #rrggbb. */
  color?: string;
  /** Where the user put it in the plant in three dimensions: metres on the ground and a turn in radians (T1545). Without it the plant places it. */
  plant?: { x: number; z: number; turn?: number };
}

export interface Flowsheet {
  format: "opd-flowsheet";
  version: "0.1";
  name: string;
  description?: string;
  components: Component[];
  thermo: Thermo;
  units: Unit[];
  streams: Stream[];
  study?: FlowsheetStudy;
  economics?: EconomicsInputs;
  results?: Record<string, unknown>;
  /** Instructor mode (T131): inputs the student enters and results checked within a tolerance. */
  assignment?: import("@/assignment/assignment").Assignment;
  /** HAZOP worksheet, alarm limits and the safety report record (T264–T270). */
  safety?: import("@/safety/record").SafetyRecord;
  /** Instruments and valves of the P&ID drawing (T271). */
  pid?: import("@/pid/model").PidRecord;
  /** Layers, notes, callouts and dimensions of the drawing (T277, T278). */
  drawing?: import("@/drawing/model").DrawingRecord;
  /** Parts drawn as one block that opens on its own sheet (T275). */
  subflowsheets?: import("@/subflowsheets/model").Subflowsheet[];
  layout?: Record<string, UnitLayout>;
}

export function hasAutomaticMethod(doc: Flowsheet): boolean {
  return !doc.assignment && doc.drawing?.auto_thermo === true;
}

export function withAutomaticMethod(doc: Flowsheet, enabled: boolean): Flowsheet {
  if (enabled) {
    return doc.drawing?.auto_thermo ? doc : { ...doc, drawing: { notes: [], ...doc.drawing, auto_thermo: true } };
  }
  if (!doc.drawing?.auto_thermo) return doc;
  const { drawing: { auto_thermo: _marker, ...drawing }, ...rest } = doc;
  return drawing.notes.length || drawing.layers || drawing.charts ? { ...rest, drawing } : rest;
}

/** New user-created processes start in automatic mode. Importers use emptyFlowsheet instead. */
export function newFlowsheet(name: string): Flowsheet {
  return withAutomaticMethod(emptyFlowsheet(name), true);
}

export function emptyFlowsheet(name: string): Flowsheet {
  return {
    format: "opd-flowsheet",
    version: "0.1",
    name,
    components: [],
    thermo: { package: "PR" },
    units: [],
    streams: [],
  };
}

const ID_PATTERN = /^[A-Za-z][A-Za-z0-9_-]{0,63}$/;

/** A readable, schema-valid, unique id from a component name ("carbon dioxide" → "carbon_dioxide"). */
export function makeId(name: string, taken: Iterable<string>): string {
  const used = new Set(taken);
  let base = name
    .replace(/ı/g, "i")
    .replace(/İ/g, "I")
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^A-Za-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "")
    .slice(0, 56);
  if (!/^[A-Za-z]/.test(base)) base = `c_${base}`;
  if (!ID_PATTERN.test(base)) base = "component";
  let id = base;
  for (let n = 2; used.has(id); n++) id = `${base}_${n}`;
  return id;
}
