import { FilmCoefficients, TrayEquations } from "./TransferTools";
import { DataLibrary } from "./DataLibrary";
import { lazy, useEffect, useState } from "react";
import { sectionFromHash, stepFromHash } from "@/steps";
import { useTranslation } from "react-i18next";
import { ViewGuard } from "@/components/CrashScreen";
import { SectionNav } from "@/components/SectionNav";
import { AlarmLimits } from "./AlarmLimits";
import { AssayTool } from "./AssayTool";
import { BatchDistillation, BatchReactor } from "./BatchTools";
import { CashFlow } from "./CashFlow";
import { ClassCheck } from "./ClassCheck";
import { ColumnHydraulics } from "./ColumnHydraulics";
import { RateColumn } from "./RateColumn";
import { EvaporatorTool } from "./EvaporatorTool";
import { EquipmentCosts, Utilities } from "./CostTools";
import { DataQuality } from "./DataQuality";
import { Diagnostics } from "./Diagnostics";
import { Dynamics } from "./Dynamics";
import { Footprint } from "./Footprint";
import { Hazop } from "./Hazop";
import { Lessons } from "./Lessons";
import { WorkedProblems } from "./WorkedProblems";
import { LiquidLiquid } from "./LiquidLiquid";
import { McCabeThiele } from "./McCabeThiele";
import { ModelComparison } from "./ModelComparison";
import { PhaseDiagram } from "./PhaseDiagram";
import { PhaseEnvelope } from "./PhaseEnvelope";
import { CompareSavedRuns, ProcessComparison } from "./ProcessComparison";
import { PropertyData } from "./PropertyData";
import { RegressionTool } from "./RegressionTool";
import { ResidueCurves } from "./ResidueCurves";
import { PipeLine } from "./PipingTools";
import { PumpCurve } from "./PumpTools";
import { EconomicDiameter, PipeNetwork } from "./NetworkTools";
import { SafetyReport } from "./SafetyReport";
import { ReliefValve, StorageTank } from "./SafetyTools";
import { Formulas, Optimiser, Sensitivity, Targets } from "./StudyTools";
import { Adsorber, Membrane } from "./SeparationTools";
import { Crystallizer, Cyclone, Dryer, Filter } from "./SolidsTools";
import { PidLoop } from "./ControlTool";
import { Electrolytes } from "./ElectrolyteTool";
import { Uncertainty } from "./Uncertainty";
import { ValidationCenter } from "./ValidationCenter";
import { ExergyTool } from "./ExergyTool";
import { AirCooler, FiredHeater, PlateExchanger } from "./HeatTools";
import { CoolingTower } from "./CoolingTower";
import { PressureVessel } from "./VesselTool";
import { GreenMetrics } from "./GreenMetrics";
import { ShellTube } from "./ShellTube";
import { VacuumTool } from "./VacuumTool";
import { Reconcile } from "./Reconcile";
import { WaterPinch } from "./WaterPinch";
import { DiffusionTool } from "./DiffusionTool";
import { CatalystLife } from "./CatalystLife";
import { CompressorMap } from "./CompressorMap";
import { PlantData } from "./PlantData";
import { PriceRecords } from "./PriceRecords";
import { Simultaneous } from "./Simultaneous";
import { ProfileComparison } from "./ProfileComparison";
import { ExchangerNetwork } from "./ExchangerNetwork";
import { DynamicPlant } from "./DynamicPlant";
import { ParetoTool } from "./ParetoTool";
import { Agitator, FluidisedBed, PackedBed, ReactiveDistillation, TrickleBed } from "./ReactorTools";
import { KineticFit } from "./KineticFit";
import { Emissions, Waste } from "./ReleaseTools";
import { SteamTool } from "./SteamTool";
import { NaturalGas, PrsvTool, QualityLines, SolidLiquid } from "./ThermoTools";
import { Compatibility, HazardClasses, SafetySheets } from "./ChemicalSafety";
import { MaterialSchedule } from "./MaterialSchedule";
import { SankeyTool } from "./SankeyTool";
import { TagTool } from "./TagTool";
import { SequenceTool } from "./SequenceTool";
import { MODELS } from "./models";

const Revisions = lazy(() => import("./Revisions").then(m => ({ default: m.Revisions })));

/** Calculations beside the flowsheet (T141 and later): a list of tools, inputs, then the result. */
const OWN = [
  { key: "mixture", tools: { phase: PhaseDiagram, compare: ModelComparison, envelope: PhaseEnvelope, quality_lines: QualityLines, residue: ResidueCurves, liquid: LiquidLiquid, solid_liquid: SolidLiquid, regression: RegressionTool, properties: PropertyData, electrolytes: Electrolytes, gerg: NaturalGas, prsv: PrsvTool, assay: AssayTool, diffusion: DiffusionTool, film: FilmCoefficients } },
  { key: "equipment", tools: { mccabe: McCabeThiele, hydraulics: ColumnHydraulics, tray_equations: TrayEquations, rate_column: RateColumn, evaporator: EvaporatorTool, air_cooler: AirCooler, fired_heater: FiredHeater, membrane: Membrane, adsorber: Adsorber, relief: ReliefValve, tank: StorageTank, pipeline: PipeLine, pump: PumpCurve, network: PipeNetwork, economic_pipe: EconomicDiameter, plate: PlateExchanger, cooling_tower: CoolingTower, vessel: PressureVessel, shell_tube: ShellTube, vacuum: VacuumTool, tags: TagTool, material_schedule: MaterialSchedule, compressor_map: CompressorMap } },
  { key: "solids", tools: { crystallizer: Crystallizer, filter: Filter, dryer: Dryer, cyclone: Cyclone, ...MODELS.solids } },
  { key: "reactors", tools: { kinetic_fit: KineticFit, packed_bed: PackedBed, fluidised_bed: FluidisedBed, trickle_bed: TrickleBed, reactive_distillation: ReactiveDistillation, catalyst_life: CatalystLife, agitator: Agitator } },
  { key: "batch", tools: { batch_reactor: BatchReactor, batch_distillation: BatchDistillation } },
  { key: "control", tools: { pid: PidLoop, dynamics: Dynamics, dynamic_plant: DynamicPlant } },
  { key: "study", tools: { sensitivity: Sensitivity, targets: Targets, formulas: Formulas, optimiser: Optimiser, pareto: ParetoTool, sequences: SequenceTool, uncertainty: Uncertainty, processes: ProcessComparison, revisions: Revisions, runs: CompareSavedRuns, profiles: ProfileComparison, simultaneous: Simultaneous } },
  { key: "costs", tools: { utilities: Utilities, steam: SteamTool, costs: EquipmentCosts, cash_flow: CashFlow, footprint: Footprint, emissions: Emissions, waste: Waste, sankey: SankeyTool, exchanger_network: ExchangerNetwork, exergy: ExergyTool, green: GreenMetrics, water_pinch: WaterPinch, price_records: PriceRecords } },
  { key: "safety", tools: { hazop: Hazop, alarms: AlarmLimits, sheets: SafetySheets, hazards: HazardClasses, compatibility: Compatibility, safety_report: SafetyReport } },
  { key: "trust", tools: { diagnostics: Diagnostics, quality: DataQuality, data_library: DataLibrary, validation: ValidationCenter, reconcile: Reconcile, plant_data: PlantData } },
  { key: "learn", tools: { lessons: Lessons, problems: WorkedProblems, class_check: ClassCheck } },
] as const;
/** The tools above and the calculators drawn from their definitions (D500). */
export const GROUPS = OWN.map(({ key, tools }) => ({ key, tools: { ...tools, ...MODELS[key] } as Record<string, () => React.JSX.Element> }));
const TOOLS: Record<string, () => React.JSX.Element> = Object.assign({}, ...GROUPS.map((g) => g.tools));

export function AnalysisPage() {
  const { t } = useTranslation();
  const title = (key: string) => key === "revisions" ? t("run_history.title") : t(`analysis.${key}.title`);
  const fromHash = () => {
    const section = sectionFromHash(window.location.hash);
    return Object.hasOwn(TOOLS, section) ? section : "phase";
  };
  const [tool, setTool] = useState(fromHash);
  useEffect(() => {
    const update = () => { if (stepFromHash(window.location.hash) === "analysis") setTool(fromHash()); };
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);
  const Tool = TOOLS[tool];
  return (
    <div className="flex h-full min-h-0 flex-col md:flex-row">
      <SectionNav label={t("analysis.tools_label")} active={tool} onSelect={(key) => {
        setTool(key);
        window.location.hash = `#/analysis/${key}`;
      }}
        groups={GROUPS.map((g) => ({ key: g.key, title: t(`analysis.groups.${g.key}`), items: Object.keys(g.tools).map((key) => ({ key, label: title(key) })) }))} />
      <div className="min-w-0 flex-1 overflow-auto px-6 py-6">
        <h1 className="mb-4 font-display text-2xl font-medium">{title(tool)}</h1>
        {tool !== "revisions" && <p className="mb-5 mt-1 max-w-3xl text-sm text-muted">{t(`analysis.${tool}.intro`)}</p>}
        <ViewGuard name={tool}><Tool key={tool} /></ViewGuard>
      </div>
    </div>
  );
}
