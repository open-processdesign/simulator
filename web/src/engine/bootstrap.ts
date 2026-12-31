/**
 * Boots the OPD engine layer inside Pyodide (CPython compiled to WebAssembly).
 *
 * Shared by the browser Web Worker (`engine.worker.ts`) and the Node measurement test
 * (`engine.spike.test.ts`), so both measure the same steps. See DECISIONS.md D011, D014.
 */
import type { PyodideAPI } from "pyodide";
import { AFTER_START, LATE_PACKAGE, writeFiles, type WheelFile } from "./wheels";
import type { BinaryParameter, Component, Quantity, StudyVariable } from "@/opd/types";
import type { Trace } from "@/state/RunProvider";

export interface Timing {
  step: string;
  ms: number;
}

export interface BootOptions {
  /** `opd_engine` sources: path relative to the package root (e.g. "adapters/reference.py") → text. */
  sources: Record<string, string>;
  /** Files of the packages for the start, from `unpackPackages`. */
  packages: Promise<WheelFile[]>;
  /** The package that comes after the start (T1307): `files` when they are there; `fetch` gets its wheel at once, while Python waits, for a
   * calculation that cannot wait for `files`. */
  late: { files: () => Promise<{ packages: WheelFile[]; compiled: WheelFile[] | null }>; fetch: () => Uint8Array };
  onProgress?: (step: string) => void;
  /** Optional flowsheet solved once during boot, so the user's first run is fast
   * (`thermo` loads property data lazily on first use). */
  warmup?: unknown;
  /** Compiled Python that the build prepared (T1305); null if there is none. */
  compiled?: Promise<WheelFile[] | null>;
  /** Fetches the zip archive with the large table of names, while Python waits. Only if it is not among the packages. */
  names?: () => Uint8Array;
}

export interface BinaryParameterRow {
  i: string;
  j: string;
  name: "kij" | "nrtl_a" | "nrtl_b" | "nrtl_alpha" | "wilson_a" | "wilson_b" | "henry_a" | "henry_b" | "henry_c" | "henry_d" | "uniquac_b";
  value: number;
  source: "database" | "estimated" | "missing" | "user" | "literature" | "regression" | "default";
  /** Where the value comes from, e.g. "E-PPR78, PR → SRK". */
  reference?: string;
}

/** Constants of a user-defined component, entered or estimated. */
export interface OwnComponentRow {
  id: string;
  properties: { name: string; value: number | null; unit: string; source: "user" | "joback" | "correlation" | "missing" }[];
  code: string | null;
}

/** Records with their sources that the data library reads (T323); they need no document. */
export const LIBRARY = ["kinetics_library", "catalyst_data", "fouling", "material_properties", "cost_correlations", "find_emission_factors",
  "list_tray_geometry", "structured_packings", "diffusion_data", "solubility_data", "corrosion"] as const;
const EQUATIONS = ["list_mass_transfer_correlations", "compare_mass_transfer_correlations", "evaluate_tray_correlation", "electrolyte_nrtl", "explain", "pump_catalog", "compressor_catalog", "evidence_index", "evidence_errors", "evidence_changes", "advice_rules"] as const;
type LibraryCall = (typeof LIBRARY)[number] | (typeof EQUATIONS)[number];
const isLibrary = (name: string): name is LibraryCall => ([...LIBRARY, ...EQUATIONS] as string[]).includes(name);

/** Calculators of `opd_engine.calc`; all share one entry point (D500). */
export const TOOLS = [
  "polymer_solution",
  "double_pipe",
  "phase_change",
  "reboiler",
  "polymerization",
  "network_fit",
  "property_fit",
  "pressure_network",
  "pipe_transient",
  "flow_meter",
  "steam_ejector",
  "filter_cycle",
  "adsorption_mixture",
  "equipment_price",
  "operating_cost",
  "economic_risk",
  "methane_hydrate",
  "gas_hydrate",
  "batch_rectifier",
  "batch_cycle",
  "relief_flow",
  "relief_rating",
  "rupture_disk",
  "flare_header",
  "blowdown",
  "amine_sweetening",
  "sour_water",
  "glycol_drying",
  "solid_flash",
  "electrolyte_fit",
  "electrolyte_flash",
] as const;
export type ToolName = (typeof TOOLS)[number];
const isTool = (name: string): name is ToolName => (TOOLS as readonly string[]).includes(name);

/** Calculations of `opd_engine.runtime` that take a request beside the document. */
export type Calculation =
  | ToolName
  | LibraryCall
  | "diagram"
  | "simultaneous"
  | "sankey"
  | "sds_links"
  | "ghs"
  | "material_schedule"
  | "compatibility"
  | "solid_liquid"
  | "envelope_lines"
  | "prsv"
  | "gerg2008"
  | "kinetic_regression"
  | "steam_network"
  | "optimise_steam_network"
  | "waste"
  | "emissions"
  | "packed_bed"
  | "fluidised_bed"
  | "trickle_bed"
  | "reactive_distillation"
  | "agitator"
  | "exchanger_network"
  | "study_step"
  | "equipment_alternative"
  | "pareto"
  | "distillation_sequences"
  | "screen_sequences"
  | "evaluate_sequences"
  | "cost_sequences"
  | "sequence_report"
  | "azeotrope_split"
  | "method_parameters"
  | "method_behaviour"
  | "eliminate_methods"
  | "method_variants"
  | "method_difference"
  | "method_cost"
  | "method_decisions"
  | "method_accuracy"
  | "method_evidence"
  | "price_records"
  | "plant_data"
  | "compressor_map"
  | "hydraulics"
  | "rate_column"
  | "evaporator"
  | "batch"
  | "regress"
  | "utilities"
  | "costing"
  | "plant_dimensions"
  | "cash_flow"
  | "assay"
  | "safety"
  | "hazop_template"
  | "hazop"
  | "alarms"
  | "safety_report"
  | "piping"
  | "pumps"
  | "networks"
  | "uncertainty"
  | "footprint"
  | "exergy"
  | "green"
  | "shell_tube"
  | "vacuum"
  | "reconcile"
  | "water_pinch"
  | "diffusion"
  | "catalyst_life"
  | "dynamics"
  | "dynamic_plant"
  | "heat_equipment"
  | "plate_exchanger"
  | "cooling_tower"
  | "pressure_vessel"
  | "separation"
  | "solids"
  | "control"
  | "properties"
  | "electrolytes"
  | "benchmark"
  | "evidence_origins"
  | "evidence_match"
  | "advise"
  | "try_advice"
  | "diagnose";

/** `label` is set for columns whose name is not one of the engine's own. */
export interface Column { unit: string; values: (number | null)[]; label?: string }
export type Values = Record<string, { value: number; unit: string }>;

/** One duty or power with the utility that covers it. */
export interface UtilityLoad {
  id: string; unit: string; result: string; kind: "heating" | "cooling" | "power" | "generation"; utility: string | null;
  duty: Quantity; low_temperature?: Quantity; high_temperature?: Quantity; mass_flow?: Quantity; annual_cost?: Quantity; annual_co2?: Quantity;
}

export interface EquipmentCost {
  unit: string; equipment: string; items: number; size: Quantity; material: "CS" | "SS"; extrapolated: boolean;
  purchase_cost: Quantity; bare_module_cost: Quantity;
}

/** One dimension of the drawing in three dimensions, with where it comes from (T1541). */
export interface PlantDimension {
  value: number; unit: string; source: "calculated" | "entered" | "schematic";
  basis: "result" | "input" | "cost_estimate" | "geometry" | "stages" | "ends" | "proportion" | "typical";
}
/** The pipe of one stream (T1546). */
export interface PlantLine { stream: string; diameter: PlantDimension }
export interface PlantPart { role: "condenser" | "reboiler" | "intercooler"; shape: string; count: number; dimensions: Record<string, PlantDimension> }
export interface PlantItem { unit: string; type: string; shape: string; count: number; packed?: boolean; dimensions: Record<string, PlantDimension>; parts: PlantPart[] }

/** Spread of one result over the samples; one rank correlation per uncertain input. */
export interface SpreadStatistics {
  unit: string; mean: number; deviation: number; low: number; median: number; high: number; correlation: (number | null)[];
}

export interface PropertySource {
  property: string; kind: "user" | "data" | "estimate" | "missing"; source: string; T_min: number | null; T_max: number | null; value: number | null; unit: string;
}

/** One value of a Validation Center case, in the unit of its source. */
export type BenchmarkStatus = "pass" | "gap" | "closed" | "fail";
export interface BenchmarkRow {
  label: { en: string; tr: string }; model: string | null; quantity: string | null; reference: number; value: number | null; unit: string;
  /** A difference if `absolute`, else relative to the reference. */
  deviation: number | null; absolute: boolean; tolerance: number; status: BenchmarkStatus; gap: { en: string; tr: string } | null;
}

/** A steel pipe of ASME B36.10M or B36.19M: nominal size in inches, diameters and wall in m. */
export interface PipeSize { nps: number; inner: number; outer: number; wall: number }

/** Every calculation answers with `ok` and `issues`; the other parts depend on it. */
export type TaxView = { npv: { value: number; unit: string }; irr: { value: number | null; unit: string; status: string }; total_tax: { value: number; unit: string } };
export type AfterTaxYear = { year: number; phase: "construction" | "operation" } & Record<"net_cash_flow" | "depreciation" | "gain_on_sale" | "project_taxable_income" | "project_tax"
  | "project_cash_flow" | "drawdown" | "interest" | "principal" | "loan_balance" | "equity_taxable_income" | "equity_tax" | "equity_cash_flow", number>;
type Rate = { value: number; unit: string } | null;
export type ExergyResult = {
  complete: boolean;
  environment: { T0: number; P0: number; relative_humidity: number };
  units: Record<string, { basis: "total" | "physical"; complete: boolean; stream_in: Rate; stream_out: Rate; work: Rate; heat: Rate; destruction: Rate;
    heat_transfers: { result: string; utility: string | null; duty: { value: number; unit: string }; temperature: Rate; exergy: Rate }[] }>;
  outlets: Record<string, { unit: string; fate: "product" | "loss"; exergy: Rate }>;
  totals: { basis: "total" | "physical"; exergy_in: Rate; products: Rate; losses: Rate; destruction: Rate; residual: Rate; efficiency: Rate };
  streams: Record<string, { missing_components: string[] } & Record<"physical" | "chemical" | "total", { molar: Rate; flow: Rate }>>;
};
export type CashFlowYear = { year: number; phase: "construction" | "operation" } & Record<"production" | "revenue" | "variable_opex" | "fixed_opex" | "fixed_capital"
  | "land" | "working_capital" | "net_cash_flow" | "discount_factor" | "discounted_cash_flow" | "cumulative_cash_flow" | "cumulative_discounted_cash_flow", number>;

export interface SafetyFinding { check: string; row_id?: string; row_index?: number; action_id?: string; field?: string; lower?: unknown; upper?: unknown; unit?: string; expected?: string[] }
export interface HazopSummary {
  as_of: string; rows_by_status: Record<"open" | "reviewed" | "closed", number>; open_actions: { action_id: string }[]; overdue_actions: { action_id: string }[];
  nodes_without_rows: { kind: string; id: string }[]; review_complete: boolean;
}
export interface RiskSummary { counts_by_cell: Record<"before" | "after", Record<string, Record<string, number>>>; above_tolerance: { row_id: string; row_index: number; class: string }[] }
export type AlarmState = "missing" | "invalid" | "normal" | "outside_normal" | "outside_design" | "LL" | "L" | "H" | "HH";
/** One row of the alarm table beside the result of the last run. */
export interface CheckedAlarm { row_index: number; node: { kind: string; id: string }; variable: string; unit: string; value: number | null; state: AlarmState; margins: Record<string, number | null> }
export type SafetySection = "hazop" | "risk_matrix" | "alarms" | "safety";
export interface SafetyItem {
  source: SafetySection; kind: "open_action" | "above_tolerance" | "outside_limits"; row_index: number; overdue?: boolean;
  action_id?: string; due_date?: string; node?: { kind: string; id: string }; variable?: string; state?: AlarmState;
}

/** Sankey graph (T260) in kg/s or W; a null residual belongs to a reactor in component mode. */
export type SankeyNode = { id: string; label: string; kind: "feed" | "product" | "unit" | "utility"; external: number; generation: number | null; throughput: number;
  residual: number | null; relative_residual: number | null };
export type SankeyLink = { source: string; target: string; kind: "stream" | "heat" | "work"; id: string; value: number; label: string };

/** One exchanger, heater (no hot stream) or cooler (no cold stream) of a network (T253); SI. */
export type NetworkMatch = { hot: string | null; cold: string | null; duty: number; hot_in: number; hot_out: number; cold_in: number; cold_out: number;
  hot_fraction: number | null; cold_fraction: number | null; area: number | null; region: number };

/** Pareto front of two or three goals (T294). */
export type ParetoPoint = { variables: Quantity[]; objectives: Quantity[] };

export type GreenFate = "product" | "waste" | "water" | "recovered" | "exclude";

/** Water targets in kg/s and mass fractions (T256); a null target cannot be reached. */
export type WaterTarget = { fresh_water: number; wastewater: number; pinch_concentration: number | null; regenerated_water: number };

export type ShellTubeSpan = { span: "crossflow" | "window"; length: Quantity; natural_frequency: Quantity; critical_velocity: Quantity;
  velocity_ratio: Quantity; shedding_frequency: Quantity; frequency_ratio: Quantity };

type PriceBase = { currency: string; date: string; exchange_rate: number; exchange_from: string; index_factor: number; index_from: string | null; amount: number; converted: number; source: string };
export type PriceRow = PriceBase & { stream: string; role: "feed" | "product"; per: string; yearly_quantity: number; yearly_amount: number };
type Measured = { value: number | null; unit: string };
export type PlantTag = { tag: string; kind: "stream" | "unit"; id: string; quantity: string; component: string | null; readings: number; bad: number; coverage: number;
  mean: Measured; deviation: Measured; model: Measured; difference: Measured; drift: Measured; steady: boolean | null; agrees: boolean | null };
export type ReconciledValue = { kind: "stream" | "unit"; id: string; measured: Quantity; sigma: Quantity; reconciled: Quantity; adjustment: Quantity;
  reconciled_sigma: Quantity; z: Quantity; redundant: boolean; suspect: boolean };

export interface AnalysisResult {
  ok: boolean;
  issues: EngineIssue[];
  /** Steps of the numbers of costs, utilities and cash flow (T1407), by the number they lead to. */
  traces?: Record<string, Trace>;
  /** `plant_dimensions`: every unit in the order of the flowsheet. */
  plant_items?: PlantItem[];
  plant_lines?: PlantLine[];
  /** Safety records (T264–T270): checked rows, findings and the status of the report. */
  rows?: CheckedAlarm[];
  findings?: SafetyFinding[];
  summary?: HazopSummary;
  risk?: RiskSummary;
  solved?: boolean;
  priority_counts?: { total: { by_priority: Record<string, number>; unassigned: number } };
  status?: "complete" | "incomplete";
  reasons?: string[];
  sections?: Record<SafetySection, { status: "complete" | "incomplete" | "not_supplied"; reasons: string[] }>;
  items?: SafetyItem[];
  columns?: Record<string, Column>;
  values?: Values;
  /** Plate heat exchanger: values of the hot and the cold side (T209). */
  sides?: Record<"hot" | "cold", Values>;
  /** Rows of a calculator (D500); a number has the unit of its column. */
  tables?: Record<string, { columns: { key: string; unit: string; label?: string }[]; rows: (number | string | null)[][] }>;
  /** Cooling tower: saturated and operating-line air enthalpy (J/kg dry air) along the water temperature (T216). */
  profile?: { temperature: number; saturated_enthalpy: number; air_enthalpy: number }[];
  azeotropes?: Values[];
  /** Membrane module: mole fractions and recovery to the permeate, in the order of `species`. */
  species?: string[];
  fractions?: Record<"feed" | "permeate" | "retentate" | "recovery", (number | null)[]>;
  /** Rate-based column: product mole fractions beside those of the ideal stages, in the order of `species`. */
  compositions?: Record<"distillate" | "bottoms", Record<"rate_based" | "ideal_stages", number[]>>;
  statistics?: SpreadStatistics[];
  /** Setpoints of the controllers of a response over time. */
  setpoints?: number[];
  /** Dynamics (T238): response measures of each output. */
  metrics?: Record<string, { value: number; unit: string } | null>[];
  /** Correlation in use for every property of a component. */
  properties?: PropertySource[];
  valve?: { letter: string; count: number; critical: boolean | null };
  roof?: "fixed" | "floating" | "pressure";
  /** Pipe line (T204, T206): flow regime at the inlet, the chosen size and the loss of each fitting. */
  regime?: string | null;
  size?: PipeSize | null;
  fitting_losses?: { method: "2K" | "3K"; name: string; count: number; K: number; equivalent_length: number | null }[];
  /** Pipe data (T302, T303). */
  schedules?: string[];
  sizes?: PipeSize[];
  surfaces?: { group: string; surface: string; low: number | null; high: number | null; mean: number | null }[];
  fittings?: { method: "2K" | "3K"; name: string }[];
  methods?: string[];
  /** Sankey diagram: the links between `nodes`, the basis and the relative limit of an open balance. */
  links?: SankeyLink[];
  mode?: "mass" | "component" | "energy";
  limit?: number;
  /** Exchanger network with the least utilities (T253); duties in W, temperatures in K. */
  matches?: NetworkMatch[];
  targets?: { heating: number; cooling: number; pinches: { hot: number; cold: number }[] };
  units?: number;
  minimum_pairs?: number;
  /** Pareto front (T294); `knee` is the point nearest the ideal one. */
  objectives?: { objective: StudyVariable; goal: "minimize" | "maximize" }[];
  variables?: StudyVariable[];
  points?: ParetoPoint[];
  knee?: ParetoPoint | null;
  solutions?: number;
  limit_reached?: boolean;
  /** Recycles and design targets solved as one system (T286A, T289). */
  simultaneous?: { method: "newton" | "homotopy" | null; history: { iteration: number; residual: number; homotopy: number }[];
    adjusted: { variable: StudyVariable; observe: StudyVariable; value: Quantity; start: number; observed: Quantity; target: number }[];
    /** Every steady state that the search found; the first is the one of the document (T517). */
    states?: { hottest: string; temperature: Quantity; streams: Record<string, { temperature: Quantity; pressure: Quantity; molar_flow: Quantity }>; inputs: number[] }[] };
  /** Dated prices and costs in one currency (T245, T247). */
  price_records?: { currency: string; date: string; index: string | null; prices: PriceRow[]; costs: (PriceBase & { name: string })[] };
  /** Averages of plant tags beside the run (T321); series in s since the start of the window. */
  plant?: { tags: PlantTag[]; series: Record<string, { time: number[]; value: number[]; unit: string }>; start: string; end: string; rows: number; own_offsets: number; date_order: string | null };
  /** Compressor map at the inlet gas of the stream: m³/s and J/kg (T202, T203). */
  compressor_map?: { lines: { speed: number; flow: number[]; head: number[]; efficiency: number[] }[] } & Record<"surge" | "choke", { speed: number[]; flow: number[]; head: number[] }>;
  /** Pump on a system curve (T201): how many times the curves meet. */
  operating_points?: number;
  /** Pipe network (T205): rows of pipes and nodes with quantities. */
  pipes?: Record<string, string | { value: number; unit: string }>[];
  nodes?: Record<string, string | { value: number; unit: string }>[];
  iterations?: number;
  /** Economic diameter (T207): one row per pipe size, and the nominal size with the lowest cost. */
  diameters?: Record<string, number | { value: number; unit: string }>[];
  best?: number;
  /** Light component of a McCabe–Thiele diagram. */
  light?: string;
  parameters?: BinaryParameter[];
  standard_errors?: { i: string; j: string; name: string; value: number | null }[];
  pressure_deviation?: number;
  vapor_deviation?: number | null;
  /** Direct test of Van Ness on measured T, P, x, y: index 1 (best) to 10. */
  consistency?: { rms: number; index: number } | null;
  curves?: { kind: "curve" | "boundary"; columns: Record<string, Column> }[];
  singular_points?: { composition: Values; temperature: { value: number; unit: string };
    type: "stable_node" | "unstable_node" | "saddle"; azeotrope: boolean; liquid_phases: number }[];
  /** Liquid–liquid triangle: null for a region that ends at an edge. */
  plait_points?: (Values | null)[];
  extraction?: Record<"stages" | "raffinate" | "extract" | "recovery", { value: number; unit: string }> & { whole_stages: number; columns: Record<string, Column> };
  loads?: UtilityLoad[];
  catalogue?: Record<string, { kind: "heating" | "cooling" | "power"; price: Quantity }>;
  equipment?: EquipmentCost[];
  totals?: Values;
  /** Exergy of the streams and balance of every unit (T251, T252); rates in W. */
  exergy?: ExergyResult;
  /** Green chemistry metrics (T259): the streams at the boundary in kg/s; ratios are fractions. */
  boundary?: { feeds: { unit: string; stream: string; mass_flow: number }[]; outlets: { unit: string; stream: string; fate: GreenFate; mass_flow: number; impurities?: number }[] };
  reactions?: { unit?: string; reaction?: number; desired_product: string; atom_economy: number }[];
  e_factor_with_water?: number;
  e_factor_without_water?: number;
  pmi?: number;
  reaction_mass_efficiency?: number | null;
  carbon_efficiency?: number | null;
  /** Shell-and-tube exchanger: vibration of each tube span and the Bell inputs for the flowsheet unit (T208). */
  shell_tube?: { spans: ShellTubeSpan[]; bell: Record<string, number>; defaults: string[] };
  /** Reconciled measurements and estimates of the unmeasured flows and duties (T292). */
  reconciliation?: { measured: ReconciledValue[]; unmeasured: { kind: "stream" | "unit"; id: string; estimate: { value: number | null; unit: string }; observable: boolean }[] };
  /** Water targets (T256): direct reuse, with regeneration, without reuse, and the limiting composite curve. */
  direct_reuse?: WaterTarget | null;
  regeneration_reuse?: WaterTarget | null;
  without_reuse?: { fresh_water: number; wastewater: number } | null;
  composite_curve?: { concentration: number; net_load: number }[];
  /** Catalyst activity and conversion over a cycle, in s (T223). */
  catalyst?: { time: number[]; activity: number[]; conversion: number[] };
  /** Carbon footprint: where it comes from and how the products share it. */
  sources?: { source: "feed" | "burned" | "vented" | "utility"; id: string; co2e: Quantity }[];
  products?: { id: string; mass: Quantity; share: Quantity; co2e: Quantity; intensity: Quantity }[];
  /** Yearly cash flows of the project; income is positive, spending negative. */
  years?: CashFlowYear[];
  measures?: Record<"irr" | "roi" | "payback" | "discounted_payback", { value: number | null; unit: string; status: string }>;
  /** After-tax cash flows of the project and of its equity (T243, T244). */
  after_tax?: { years: AfterTaxYear[]; project: TaxView; equity: TaxView };
  depreciation?: { method: string; total: number; years: { year: number; charge: number; book_value: number }[] };
  /** Minimum selling price for a target return (T248). */
  minimum_price?: { price: { value: number | null; unit: string; status: string }; annual_revenue: { value: number; unit: string } | null; npv: { value: number; unit: string } | null };
  currency?: string;
  cepci?: number;
  /** Phase envelope: first bubble point in the columns. */
  bubble_from?: number;
  critical?: Values | null;
  cricondentherm?: Values | null;
  cricondenbar?: Values | null;
  boiling_tie_lines?: Record<string, Column>[];
  /** Petroleum cuts, ready for the document. */
  components?: Component[];
  mole_fractions?: Record<string, number>;
  /** Electrolyte solution: what is dissolved, and the salts with their saturation. */
  species_table?: { species: string; molality: Quantity; activity_coefficient: number; enthalpy_of_formation: Quantity | null;
    gibbs_energy_of_formation: Quantity | null; ionic_conductivity: Quantity | null }[];
  minerals?: { solid: string; formula: string; saturation_index: number; amount: Quantity }[];
  temperature?: number;
  effects?: Record<string, number | { value: number; unit: string }>[];
}

/** How far a running calculation is, with its new rows: the dynamic flowsheet (T239) and the search among sequences (T1376), which has none. */
export interface PartialResult { step: number; steps: number; columns: Record<string, Column> }

export interface Engine {
  calculate(name: Calculation, doc: unknown, request: unknown, onPartial?: (partial: PartialResult) => void, stop?: () => boolean): AnalysisResult;
  simulate(doc: unknown, scope?: import("./protocol").SelectedRequest, stop?: () => boolean): EngineResult;
  /** k_ij per component pair and its source (reads only `components` and `thermo`). */
  binaryParameters(doc: unknown): BinaryParameterRow[];
  /** Constants of the user-defined components (reads only `components`). */
  componentProperties(doc: unknown): OwnComponentRow[];
  /** Input checks only, no calculation. */
  validate(doc: unknown): EngineIssue[];
  timings: Timing[];
  version: string;
  /** Call after the start: puts the late package in place, loads what calculations will need and frees the memory of the compiled files.
   * Between the steps it lets waiting calculations go first. */
  finish(): Promise<void>;
}

export interface EngineIssue {
  severity: "error" | "warning" | "info";
  code: string;
  message_key: string;
  target: { kind: string; id: string | null } | null;
  params: Record<string, unknown>;
}

export interface EngineResult {
  cancelled?: boolean;
  diagnostics?: SolveDiagnostics;
  executed?: string[];
  plan?: import("./protocol").ScopePlan | null;
  expansion?: string[];
  inlet_details?: Record<string, unknown>;
  balance_limits?: { mass: number; energy: number };
  converged: boolean;
  engine: string;
  engine_version: string;
  document: Record<string, unknown>;
  issues: EngineIssue[];
  /** Steps that are not saved with the flowsheet: of the streams (T1409) or, in a run without results, of the solvers (T1408). */
  traces?: Record<string, Trace>;
}

export interface SolveDiagnostics {
  order: string[];
  loops: { tears: string[]; method: string; tolerance: number; limit: number; passes: number;
    history: { pass: number; residual: number }[]; reason: string | null;
    start: { stream: string; temperature: number; pressure: number; flow: number }[] }[];
}

const PACKAGE_ROOT = "/home/pyodide/opd_engine";
const COMPILED = "/pyc";

/** `chemicals` looks for a name in its small tables first. Only when they do not have it, the large one is fetched. */
const NAMES_ON_DEMAND = `def _names_on_demand(fetch):
    import io, os, site, zipfile
    from chemicals.identifiers import ChemicalMetadataDB
    load = ChemicalMetadataDB.autoload_main_db
    def autoload_main_db(self):
        if self.main_db is not None and not os.path.exists(self.main_db):
            with zipfile.ZipFile(io.BytesIO(fetch().to_bytes())) as archive:
                archive.extractall(site.getsitepackages()[0])
        return load(self)
    ChemicalMetadataDB.autoload_main_db = autoload_main_db
_names_on_demand`;

/** Finds the late package when something imports it before its files are there. */
const LATE_ON_DEMAND = `def _late(name, fetch):
    import importlib, io, site, sys, zipfile
    class Late:
        def find_spec(self, wanted, path=None, target=None):
            if wanted != name:
                return None
            with zipfile.ZipFile(io.BytesIO(fetch().to_bytes())) as archive:
                archive.extractall(site.getsitepackages()[0], [n for n in archive.namelist() if "/tests/" not in n])
            done()
            return importlib.util.find_spec(name)
    finder = Late()
    def done():
        waiting = finder in sys.meta_path
        if waiting:
            sys.meta_path.remove(finder)
            importlib.invalidate_caches()
        return waiting
    sys.meta_path.insert(0, finder)
    return lambda: finder in sys.meta_path, done
_late`;

export async function bootEngine(pyodide: PyodideAPI, options: BootOptions): Promise<Engine> {
  const timings: Timing[] = [];
  const step = async <T>(name: string, run: () => Promise<T> | T): Promise<T> => {
    options.onProgress?.(name);
    const start = performance.now();
    const value = await run();
    timings.push({ step: name, ms: Math.round(performance.now() - start) });
    return value;
  };

  const packages = await step("download and unpack packages", () => options.packages);
  const site = pyodide.runPython("import site; site.getsitepackages()[0]") as string;
  await step("install packages", () => writeFiles(pyodide, site, packages));
  await step("write opd_engine sources", () => {
    for (const [path, text] of Object.entries(options.sources)) {
      const full = `${PACKAGE_ROOT}/${path}`;
      pyodide.FS.mkdirTree(full.slice(0, full.lastIndexOf("/")));
      pyodide.FS.writeFile(full, text);
    }
  });
  if (options.compiled) {
    await step("load compiled engine", async () => {
      const files = await options.compiled;
      if (files) writeFiles(pyodide, COMPILED, files);
      pyodide.runPython(`import sys\nsys.pycache_prefix = "${COMPILED}"\nsys.dont_write_bytecode = True`);
    });
  }
  let lateMissing!: () => boolean, lateThere!: () => void;
  const api = await step("import engine", () => {
    pyodide.runPython(`import importlib, sys\nimportlib.invalidate_caches()\nif "/home/pyodide" not in sys.path: sys.path.insert(0, "/home/pyodide")`);
    const runtime = pyodide.pyimport("opd_engine.runtime");
    pyodide.runPython("import opd_engine.adapters.reference");
    [lateMissing, lateThere] = pyodide.runPython(LATE_ON_DEMAND)(LATE_PACKAGE, options.late.fetch) as [() => boolean, () => void];
    if (options.names) pyodide.runPython(NAMES_ON_DEMAND)(options.names);
    return {
      selected: runtime.selected_json as (doc: string, scope: string, stop?: () => boolean) => string,
      simulate: runtime.simulate_json as (doc: string, engine?: string, stop?: () => boolean) => string,
      tool: runtime.tool_json as (name: string, doc: string, request: string) => string,
      binaryParameters: runtime.binary_parameters_json as (doc: string) => string,
      componentProperties: runtime.component_properties_json as (doc: string) => string,
      validate: runtime.validate_json as (doc: string) => string,
      diagram: runtime.diagram_json as (doc: string, request: string) => string,
      compressor_map: runtime.compressor_map_json as (doc: string, request: string) => string,
      plant_data: runtime.plant_data_json as (doc: string, request: string) => string,
      price_records: runtime.price_records_json as (doc: string, request: string) => string,
      packed_bed: runtime.packed_bed_json as (request: string) => string,
      fluidised_bed: runtime.fluidised_bed_json as (request: string) => string,
      trickle_bed: runtime.trickle_bed_json as (request: string) => string,
      reactive_distillation: runtime.reactive_distillation_json as (request: string) => string,
      agitator: runtime.agitator_json as (request: string) => string,
      kinetic_regression: runtime.kinetic_regression_json as (request: string) => string,
      steam_network: runtime.steam_network_json as (request: string) => string,
      optimise_steam_network: runtime.optimise_steam_network_json as (request: string) => string,
      waste: runtime.waste_json as (doc: string, request: string) => string,
      emissions: runtime.emissions_json as (doc: string, request: string) => string,
      list_mass_transfer_correlations: runtime.list_mass_transfer_correlations_json as (request: string) => string,
      compare_mass_transfer_correlations: runtime.compare_mass_transfer_correlations_json as (request: string) => string,
      evaluate_tray_correlation: runtime.evaluate_tray_correlation_json as (request: string) => string,
      electrolyte_nrtl: runtime.electrolyte_nrtl_json as (request: string) => string,
      gerg2008: runtime.gerg2008_json as (request: string) => string,
      kinetics_library: runtime.kinetics_library_json as (request: string) => string,
      catalyst_data: runtime.catalyst_data_json as (request: string) => string,
      fouling: runtime.fouling_json as (request: string) => string,
      material_properties: runtime.material_properties_json as (request: string) => string,
      cost_correlations: runtime.cost_correlations_json as (request: string) => string,
      find_emission_factors: runtime.find_emission_factors_json as (request: string) => string,
      list_tray_geometry: runtime.list_tray_geometry_json as (request: string) => string,
      structured_packings: runtime.structured_packings_json as (request: string) => string,
      diffusion_data: runtime.diffusion_data_json as (request: string) => string,
      explain: runtime.explain_json as (request: string) => string,
      solubility_data: runtime.solubility_data_json as (request: string) => string,
      corrosion: runtime.corrosion_json as (request: string) => string,
      pump_catalog: runtime.pump_catalog_json as (request: string) => string,
      compressor_catalog: runtime.compressor_catalog_json as (request: string) => string,
      solid_liquid: runtime.solid_liquid_json as (doc: string, request: string) => string,
      envelope_lines: runtime.envelope_lines_json as (doc: string, request: string) => string,
      prsv: runtime.prsv_json as (doc: string, request: string) => string,
      sds_links: runtime.sds_links_json as (doc: string, request: string) => string,
      material_schedule: runtime.material_schedule_json as (doc: string, request: string) => string,
      ghs: runtime.ghs_json as (doc: string, request: string) => string,
      compatibility: runtime.compatibility_json as (doc: string, request: string) => string,
      sankey: runtime.sankey_json as (doc: string, request: string) => string,
      exchanger_network: runtime.exchanger_network_json as (doc: string, request: string) => string,
      distillation_sequences: runtime.distillation_sequences_json as (doc: string, request: string) => string,
      screen_sequences: runtime.screen_sequences_json as (comparison: string) => string,
      evaluate_sequences: runtime.evaluate_sequences_json as (comparison: string, request: string) => string,
      cost_sequences: runtime.cost_sequences_json as (comparison: string, request: string, stop?: (done: number) => boolean) => string,
      sequence_report: runtime.sequence_report_json as (comparison: string) => string,
      azeotrope_split: runtime.azeotrope_split_json as (doc: string, request: string) => string,
      method_parameters: runtime.method_parameters_json as (doc: string, request: string) => string,
      method_behaviour: runtime.method_behaviour_json as (doc: string, request: string) => string,
      eliminate_methods: runtime.eliminate_methods_json as (doc: string, request: string) => string,
      method_variants: runtime.method_variants_json as (doc: string, request: string) => string,
      method_difference: runtime.method_difference_json as (doc: string, request: string) => string,
      method_cost: runtime.method_cost_json as (doc: string, request: string) => string,
      method_decisions: runtime.method_decisions_json as (doc: string, request: string) => string,
      method_accuracy: runtime.method_accuracy_json as (doc: string, request: string) => string,
      method_evidence: runtime.method_evidence_json as (doc: string, request: string) => string,
      study_step: runtime.study_step_json as (doc: string, request: string) => string,
      equipment_alternative: runtime.equipment_alternative_json as (doc: string, request: string) => string,
      pareto: runtime.pareto_json as (doc: string, request: string) => string,
      simultaneous: runtime.simultaneous_json as (doc: string, request: string) => string,
      hydraulics: runtime.hydraulics_json as (doc: string, request: string) => string,
      rate_column: runtime.rate_column_json as (doc: string, request: string) => string,
      utilities: runtime.utilities_json as (doc: string, request: string) => string,
      costing: runtime.costing_json as (doc: string, request: string) => string,
      plant_dimensions: runtime.plant_dimensions_json as (doc: string, request: string) => string,
      solids: runtime.solids_json as (doc: string, request: string) => string,
      separation: runtime.separation_json as (doc: string, request: string) => string,
      heat_equipment: runtime.heat_equipment_json as (doc: string, request: string) => string,
      plate_exchanger: runtime.plate_exchanger_json as (doc: string, request: string) => string,
      cooling_tower: runtime.cooling_tower_json as (request: string) => string,
      pressure_vessel: runtime.pressure_vessel_json as (request: string) => string,
      dynamics: runtime.dynamics_json as (doc: string, request: string, progress?: (text: string) => void) => string,
      dynamic_plant: runtime.dynamic_plant_json as (doc: string, request: string) => string,
      footprint: runtime.footprint_json as (doc: string, request: string) => string,
      exergy: runtime.exergy_json as (doc: string, request: string) => string,
      green: runtime.green_metrics_json as (doc: string, request: string) => string,
      shell_tube: runtime.shell_tube_json as (request: string) => string,
      vacuum: runtime.vacuum_json as (request: string) => string,
      reconcile: runtime.reconcile_json as (doc: string, request: string) => string,
      water_pinch: runtime.water_targets_json as (request: string) => string,
      diffusion: runtime.diffusion_json as (doc: string, request: string) => string,
      catalyst_life: runtime.catalyst_life_json as (request: string) => string,
      uncertainty: runtime.uncertainty_json as (doc: string, request: string) => string,
      properties: runtime.properties_json as (doc: string, request: string) => string,
      diagnose: runtime.diagnose_json as (doc: string, request: string) => string,
      evidence_index: runtime.evidence_index_json as (request: string) => string,
      evidence_match: runtime.evidence_match_json as (doc: string, request: string) => string,
      evidence_errors: runtime.evidence_errors_json as (request: string) => string,
      evidence_changes: runtime.evidence_changes_json as (request: string) => string,
      advise: runtime.advise_json as (doc: string, request: string) => string,
      try_advice: runtime.try_advice_json as (doc: string, request: string) => string,
      advice_rules: runtime.advice_rules_json as (request: string) => string,
      evidence_origins: runtime.evidence_origins_json as (doc: string, request: string) => string,
      benchmark: runtime.benchmark_json as (doc: string, request: string) => string,
      safety: runtime.safety_json as (doc: string, request: string) => string,
      hazop_template: runtime.hazop_template_json as (doc: string, request: string) => string,
      hazop: runtime.hazop_json as (doc: string, request: string) => string,
      alarms: runtime.alarms_json as (doc: string, request: string) => string,
      safety_report: runtime.safety_report_json as (doc: string, request: string) => string,
      piping: runtime.piping_json as (doc: string, request: string) => string,
      pumps: runtime.pumps_json as (doc: string, request: string) => string,
      networks: runtime.networks_json as (doc: string, request: string) => string,
      batch: runtime.batch_json as (doc: string, request: string) => string,
      regress: runtime.regress_json as (doc: string, request: string) => string,
      evaporator: runtime.evaporator_json as (request: string) => string,
      control: runtime.control_json as (request: string) => string,
      electrolytes: runtime.electrolytes_json as (request: string) => string,
      cash_flow: runtime.cash_flow_json as (request: string) => string,
      assay: runtime.assay_json as (request: string) => string,
    };
  });
  if (options.warmup !== undefined) {
    await step("warm-up solve", () => api.simulate(JSON.stringify(options.warmup)));
  }
  const version = pyodide.runPython(
    "import opd_engine.adapter as a; a.get('reference').version()",
  ) as string;

  const pause = () => new Promise((next) => setTimeout(next));
  return {
    timings,
    version,
    async finish() {
      const { packages: files, compiled } = await options.late.files();
      if (compiled) writeFiles(pyodide, COMPILED, compiled);
      if (lateMissing()) { writeFiles(pyodide, site, files); lateThere(); }
      for (const name of AFTER_START) { await pause(); pyodide.runPython(`import ${name}`); }
      await pause();
      pyodide.runPython(`import shutil, sys\nsys.pycache_prefix = None\nshutil.rmtree("${COMPILED}", ignore_errors=True)`);
    },
    simulate(doc: unknown, scope?: import("./protocol").SelectedRequest, stop?: () => boolean): EngineResult {
      const body = JSON.stringify(doc);
      if (scope) {
        const selection = JSON.stringify(scope);
        return JSON.parse(stop ? api.selected(body, selection, stop) : api.selected(body, selection)) as EngineResult;
      }
      return JSON.parse(stop ? api.simulate(body, "reference", stop) : api.simulate(body)) as EngineResult;
    },
    validate(doc: unknown): EngineIssue[] {
      return JSON.parse(api.validate(JSON.stringify(doc))) as EngineIssue[];
    },
    calculate(name: Calculation, doc: unknown, request: unknown, onPartial?: (partial: PartialResult) => void, stop?: () => boolean): AnalysisResult {
      const body = JSON.stringify(request);
      if (isTool(name)) return JSON.parse(api.tool(name, JSON.stringify(doc ?? null), body)) as AnalysisResult;
      if (isLibrary(name)) return JSON.parse(api[name](body)) as AnalysisResult;
      if (name === "dynamics" && onPartial) return JSON.parse(api.dynamics(JSON.stringify(doc), body, (text) => onPartial(JSON.parse(text) as PartialResult))) as AnalysisResult;
      // Asked before every further solution, which also tells how far the search is.
      if (name === "cost_sequences" && stop) return JSON.parse(api.cost_sequences(JSON.stringify(doc), body, (step) => { onPartial?.({ step, steps: (request as { budget: number }).budget, columns: {} }); return stop(); })) as AnalysisResult;
      return JSON.parse(name === "evaporator" || name === "cooling_tower" || name === "cash_flow" || name === "assay" || name === "control" || name === "electrolytes" || name === "pressure_vessel" || name === "shell_tube" || name === "vacuum" || name === "water_pinch" || name === "packed_bed" || name === "fluidised_bed" || name === "trickle_bed" || name === "reactive_distillation" || name === "agitator" || name === "kinetic_regression" || name === "steam_network" || name === "optimise_steam_network" || name === "gerg2008" || name === "catalyst_life" || name === "screen_sequences" || name === "sequence_report" ? api[name](body) : api[name](JSON.stringify(doc), body)) as AnalysisResult;
    },
    componentProperties(doc: unknown): OwnComponentRow[] {
      return JSON.parse(api.componentProperties(JSON.stringify(doc))) as OwnComponentRow[];
    },
    binaryParameters(doc: unknown): BinaryParameterRow[] {
      return JSON.parse(api.binaryParameters(JSON.stringify(doc))) as BinaryParameterRow[];
    },
  };
}
