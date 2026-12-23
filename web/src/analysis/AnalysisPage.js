import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { cn } from "@/lib/utils";
import { AssayTool } from "./AssayTool";
import { BatchDistillation, BatchReactor } from "./BatchTools";
import { ColumnHydraulics } from "./ColumnHydraulics";
import { EvaporatorTool } from "./EvaporatorTool";
import { EquipmentCosts, Utilities } from "./CostTools";
import { Footprint } from "./Footprint";
import { Lessons } from "./Lessons";
import { LiquidLiquid } from "./LiquidLiquid";
import { McCabeThiele } from "./McCabeThiele";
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
/** Calculations beside the flowsheet (T141, T143B, T144B, T150B–T154B, T155B–T158B, T159A, T159B–F, T159I, T186, T187): a list of tools, inputs, then the result. */
const GROUPS = [
    { key: "mixture", tools: { phase: PhaseDiagram, envelope: PhaseEnvelope, residue: ResidueCurves, liquid: LiquidLiquid, regression: RegressionTool, properties: PropertyData, electrolytes: Electrolytes, assay: AssayTool } },
    { key: "equipment", tools: { mccabe: McCabeThiele, hydraulics: ColumnHydraulics, evaporator: EvaporatorTool, air_cooler: AirCooler, fired_heater: FiredHeater, membrane: Membrane, adsorber: Adsorber, relief: ReliefValve, tank: StorageTank } },
    { key: "solids", tools: { crystallizer: Crystallizer, filter: Filter, dryer: Dryer, cyclone: Cyclone } },
    { key: "batch", tools: { batch_reactor: BatchReactor, batch_distillation: BatchDistillation } },
    { key: "control", tools: { pid: PidLoop } },
    { key: "study", tools: { sensitivity: Sensitivity, targets: Targets, formulas: Formulas, optimiser: Optimiser, uncertainty: Uncertainty } },
    { key: "costs", tools: { utilities: Utilities, costs: EquipmentCosts, footprint: Footprint } },
    { key: "learn", tools: { lessons: Lessons } },
];
const TOOLS = Object.assign({}, ...GROUPS.map((g) => g.tools));
export function AnalysisPage() {
    const { t } = useTranslation();
    const [tool, setTool] = useState("phase");
    const Tool = TOOLS[tool];
    return (_jsxs("div", { className: "flex h-full min-h-0 flex-col md:flex-row", children: [_jsx("nav", { "aria-label": t("analysis.tools_label"), className: "flex shrink-0 gap-4 overflow-auto border-b border-border bg-surface p-3 md:w-56 md:flex-col md:border-b-0 md:border-r", children: GROUPS.map((g) => (_jsxs("div", { className: "flex flex-col gap-0.5", children: [_jsx("h2", { className: "px-2 pb-1 text-xs font-medium text-subtle", children: t(`analysis.groups.${g.key}`) }), Object.keys(g.tools).map((key) => (_jsx("button", { type: "button", "aria-current": key === tool ? "page" : undefined, onClick: () => setTool(key), className: cn("whitespace-nowrap rounded-sm px-2 py-1.5 text-left text-sm", key === tool ? "bg-surface-muted font-medium text-text shadow-[inset_2px_0_0_var(--opd-accent)]" : "text-muted hover:bg-surface-muted hover:text-text"), children: t(`analysis.${key}.title`) }, key)))] }, g.key))) }), _jsxs("div", { className: "min-w-0 flex-1 overflow-auto px-6 py-6", children: [_jsx("h1", { className: "font-display text-2xl font-medium", children: t(`analysis.${tool}.title`) }), _jsx("p", { className: "mb-5 mt-1 max-w-3xl text-sm text-muted", children: t(`analysis.${tool}.intro`) }), _jsx(Tool, {}, tool)] })] }));
}
