import { useState } from "react";
import { useTranslation } from "react-i18next";
import { cn } from "@/lib/utils";
import { AssayTool } from "./AssayTool";
import { BatchDistillation, BatchReactor } from "./BatchTools";
import { CashFlow } from "./CashFlow";
import { ColumnHydraulics } from "./ColumnHydraulics";
import { RateColumn } from "./RateColumn";
import { EvaporatorTool } from "./EvaporatorTool";
import { EquipmentCosts, Utilities } from "./CostTools";
import { DataQuality } from "./DataQuality";
import { Diagnostics } from "./Diagnostics";
import { Dynamics } from "./Dynamics";
import { Footprint } from "./Footprint";
import { Lessons } from "./Lessons";
import { LiquidLiquid } from "./LiquidLiquid";
import { McCabeThiele } from "./McCabeThiele";
import { ModelComparison } from "./ModelComparison";
import { PhaseDiagram } from "./PhaseDiagram";
import { PhaseEnvelope } from "./PhaseEnvelope";
import { PropertyData } from "./PropertyData";
import { RegressionTool } from "./RegressionTool";
import { ResidueCurves } from "./ResidueCurves";
import { ReliefValve, StorageTank } from "./SafetyTools";
import { Formulas, Optimiser, Sensitivity, Targets } from "./StudyTools";
import { AirCooler, FiredHeater } from "./HeatTools";
import { Adsorber, Membrane } from "./SeparationTools";
import { Crystallizer, Cyclone, Dryer, Filter } from "./SolidsTools";
import { PidLoop } from "./ControlTool";
import { Electrolytes } from "./ElectrolyteTool";
import { Uncertainty } from "./Uncertainty";
import { ValidationCenter } from "./ValidationCenter";

/** Calculations beside the flowsheet (T141 and later): a list of tools, inputs, then the result. */
const GROUPS = [
  { key: "mixture", tools: { phase: PhaseDiagram, compare: ModelComparison, envelope: PhaseEnvelope, residue: ResidueCurves, liquid: LiquidLiquid, regression: RegressionTool, properties: PropertyData, electrolytes: Electrolytes, assay: AssayTool } },
  { key: "equipment", tools: { mccabe: McCabeThiele, hydraulics: ColumnHydraulics, rate_column: RateColumn, evaporator: EvaporatorTool, air_cooler: AirCooler, fired_heater: FiredHeater, membrane: Membrane, adsorber: Adsorber, relief: ReliefValve, tank: StorageTank } },
  { key: "solids", tools: { crystallizer: Crystallizer, filter: Filter, dryer: Dryer, cyclone: Cyclone } },
  { key: "batch", tools: { batch_reactor: BatchReactor, batch_distillation: BatchDistillation } },
  { key: "control", tools: { pid: PidLoop, dynamics: Dynamics } },
  { key: "study", tools: { sensitivity: Sensitivity, targets: Targets, formulas: Formulas, optimiser: Optimiser, uncertainty: Uncertainty } },
  { key: "costs", tools: { utilities: Utilities, costs: EquipmentCosts, cash_flow: CashFlow, footprint: Footprint } },
  { key: "trust", tools: { diagnostics: Diagnostics, quality: DataQuality, validation: ValidationCenter } },
  { key: "learn", tools: { lessons: Lessons } },
] as const;
const TOOLS: Record<string, () => React.JSX.Element> = Object.assign({}, ...GROUPS.map((g) => g.tools));

export function AnalysisPage() {
  const { t } = useTranslation();
  const [tool, setTool] = useState("phase");
  const Tool = TOOLS[tool];
  return (
    <div className="flex h-full min-h-0 flex-col md:flex-row">
      <nav aria-label={t("analysis.tools_label")} className="flex shrink-0 gap-4 overflow-auto border-b border-border bg-surface p-3 md:w-56 md:flex-col md:border-b-0 md:border-r">
        {GROUPS.map((g) => (
          <div key={g.key} className="flex flex-col gap-0.5">
            <h2 className="px-2 pb-1 text-xs font-medium text-subtle">{t(`analysis.groups.${g.key}`)}</h2>
            {Object.keys(g.tools).map((key) => (
              <button key={key} type="button" aria-current={key === tool ? "page" : undefined} onClick={() => setTool(key)}
                className={cn("whitespace-nowrap rounded-sm px-2 py-1.5 text-left text-sm",
                  key === tool ? "bg-surface-muted font-medium text-text shadow-[inset_2px_0_0_var(--opd-accent)]" : "text-muted hover:bg-surface-muted hover:text-text")}>
                {t(`analysis.${key}.title`)}
              </button>
            ))}
          </div>
        ))}
      </nav>
      <div className="min-w-0 flex-1 overflow-auto px-6 py-6">
        <h1 className="font-display text-2xl font-medium">{t(`analysis.${tool}.title`)}</h1>
        <p className="mb-5 mt-1 max-w-3xl text-sm text-muted">{t(`analysis.${tool}.intro`)}</p>
        <Tool key={tool} />
      </div>
    </div>
  );
}
