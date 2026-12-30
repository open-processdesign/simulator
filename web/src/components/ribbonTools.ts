import { useTranslation } from "react-i18next";
import { useEngine } from "@/engine/EngineProvider";
import {
  ChartSpline, ClipboardList, ClipboardPaste, Copy, CopyPlus, Download, Expand, FileText, FileType,
  FlaskConical, Grid3x3, Layers, ListChecks, Magnet, Map, Maximize2, Network, PanelBottom, PanelLeft,
  PanelRight, RotateCcw, Settings2, Shapes, StepForward, TableProperties, Tag, Thermometer, Trash2, TriangleAlert,
  Waves, X, type LucideIcon,
} from "lucide-react";
import { commandButton, commands, PREVIEW_UNIT, existingObjects } from "@/lib/commands";
import { pidOf } from "@/pid/model";
import type { ScopeSelection } from "@/engine/protocol";
import { unitsInside } from "@/subflowsheets/model";
import { useCanvas } from "@/state/canvas";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import { useSelection } from "@/state/SelectionProvider";
import { OVERLAYS, useWorkspace } from "@/state/workspace";
import type { Step } from "@/steps";
import { OVERLAY_ICON } from "./overlayIcons";
import type { useOutputCommands } from "./useOutputCommands";

type Button = ReturnType<typeof commandButton>;
export type RibbonTool = Omit<Button, "onClick"> & { onClick?: Button["onClick"]; icon: LucideIcon; pressed?: boolean; code?: string };
type ToolOptions = Partial<Pick<RibbonTool, "label" | "pressed" | "code">>;
export type RibbonGroup = { id: string; label: string; tools: RibbonTool[]; symbols?: boolean };
export type RibbonPage = { id: string; label: string; groups: RibbonGroup[] };

const tool = (icon: LucideIcon, button: Button, options?: ToolOptions): RibbonTool => ({ icon, ...button, ...options });
const workspaceTool = (icon: LucideIcon, command: Parameters<typeof commandButton<undefined, undefined>>[0],
  options?: ToolOptions) => tool(icon, commandButton(command, undefined, undefined), options);

/** Desktop and phone use the same destinations and live command guards. */
export function useRibbonTools(step: Step, compact: boolean, output: ReturnType<typeof useOutputCommands>) {
  const { t } = useTranslation();
  const { actions } = useCanvas();
  const document = useFlowsheet();
  const { doc } = document;
  const { selection } = useSelection();
  const { run, snapshot, lastSuccess, checkInputs, cancel, restart, canRestart, clearResults } = useRun();
  const { status, solving } = useEngine();
  const ready = status.state === "ready";
  const busy = run.state === "running";
  const workspace = useWorkspace();
  const canvas = step === "flowsheet" ? actions : null;
  const target = existingObjects(doc, selection ? [selection] : canvas?.selected ?? []);
  const object = target.length === 1 ? target[0] : undefined;
  const equipment = target.filter(({ kind }) => kind === "unit" || kind === "sub");
  const results = lastSuccess?.results ?? null;
  const pid = pidOf(doc);
  const routes = {
    results, current: !!snapshot.full,
    traces: !!Object.keys(results?.traces ?? {}).length || !!Object.keys(lastSuccess?.traces ?? {}).length
      || (run.state === "done" && !!Object.keys(run.traces ?? {}).length),
    instruments: !!(pid.instruments.length || pid.valves.length),
    equipment: doc.units.some((unit) => unit.type !== "feed" && unit.type !== "product"),
    assignment: !!doc.assignment,
  };
  const resultTool = (icon: LucideIcon, command: typeof commands.report, options?: ToolOptions) =>
    tool(icon, commandButton(command, routes, undefined), options);
  const group = (id: string, label: string, tools: RibbonTool[]): RibbonGroup => ({ id, label: t(label), tools });
  const page = (id: string, label: string, groups: RibbonGroup[]): RibbonPage => ({ id, label: t(label), groups });
  const profile = object?.kind === "unit" ? snapshot.objects?.profiles?.[object.id] : undefined;
  const chart = tool(ChartSpline, commandButton(commands.chart, undefined, object && profile
    ? { source: { kind: "profile", unitId: object.id }, expected: profile } : undefined));
  const streams = step === "flowsheet" ? workspaceTool(Waves, commands.streams) : resultTool(Waves, commands.resultsStreams, { label: t("dock.streams") });
  const units = step === "flowsheet" ? workspaceTool(ListChecks, commands.units) : resultTool(ListChecks, commands.resultsUnits, { label: t("dock.units") });
  const report = resultTool(FileText, commands.report, { label: t("command.report") });
  const excel = tool(TableProperties, output(commands.excel));
  const exports = group("formats", "command.report", [
    tool(Download, output(commands.csv), { label: "CSV" }),
    excel,
    resultTool(FileText, commands.reportPdf, { label: "PDF" }),
    resultTool(FileType, commands.reportWord, { label: "Word" }),
    resultTool(ClipboardList, commands.reportSheets),
  ]);
  const members = new Set(equipment.flatMap(({ kind, id }) => kind === "sub" ? [...unitsInside(doc, id)] : [id]));
  const ids = doc.units.filter(unit => members.has(unit.id) && unit.type !== "feed" && unit.type !== "product").map(unit => unit.id);
  const single = object?.kind === "unit" && ids.length === 1;
  const scoped = (icon: LucideIcon, command: typeof commands.selected, allowed: boolean, direction?: ScopeSelection["direction"]) =>
    tool(icon, commandButton(command, {
      ready, busy: solving, reason: allowed ? undefined : direction ? "scope.selection" : "scope_run.selection",
      action: () => window.dispatchEvent(new CustomEvent(PREVIEW_UNIT, { detail: { command: command.name, unit_ids: ids, direction } })),
    }, undefined));
  const selected = scoped(StepForward, commands.selected, single, "selected");
  const streamId = object?.kind === "stream" ? object.id : "";
  const reconnect = canvas && tool(Network, canvas.bind(commands.reconnect, { id: streamId }));
  const drawingEdits = canvas ? [
    tool(Shapes, canvas.bind(commands.align, { objects: target })),
    tool(Shapes, canvas.bind(commands.distribute, { objects: target })),
  ] : [];
  const drawingExport = tool(Download, commandButton(commands.export, document, undefined));
  const home = page("home", "ribbon.home", [
    group("shortcuts", "ribbon.quick", [
      selected,
      streams, units, chart, excel, report,
    ]),
    ...(canvas ? [group("edit", "studio.edit", [
      tool(Copy, canvas.bind(commands.copy, equipment)),
      tool(Copy, canvas.bind(commands.cut, target)),
      tool(ClipboardPaste, canvas.bind(commands.paste, undefined)),
      tool(CopyPlus, canvas.bind(commands.duplicate, equipment)),
      tool(Trash2, canvas.bind(commands.remove, target)),
    ])] : [{ ...exports, tools: exports.tools.filter(item => item !== excel) }]),
  ]);
  const view = [
    ...(canvas ? [
      { ...group("overlays", "command.show", [
        ...OVERLAYS.map((overlay) => tool(OVERLAY_ICON[overlay], commandButton(commands.overlay, undefined, overlay), {
          label: t(`flowsheet.specs.${overlay}`), pressed: workspace.overlays.includes(overlay),
        })),
        workspaceTool(Tag, commands.names, { pressed: workspace.names }),
      ]), symbols: true },
      group("layout", "ribbon.drawing", [
        workspaceTool(Grid3x3, commands.grid, { pressed: workspace.grid }),
        workspaceTool(Magnet, commands.snap, { pressed: workspace.snap }),
        workspaceTool(Map, commands.map, { pressed: workspace.map }),
        tool(Expand, canvas.bind(commands.fit, undefined)),
        tool(Layers, canvas.bind(commands.layers, undefined)),
        tool(Settings2, canvas.bind(commands.reset, undefined)),
      ]),
    ] : [group("layout", "ribbon.drawing", [workspaceTool(Settings2, commands.reset)])]),
    ...(!compact || canvas ? [group("panels", "ribbon.panels", [
      ...(!compact ? [workspaceTool(PanelLeft, commands.explorer, { pressed: workspace.navOpen })]
        : canvas ? [tool(PanelLeft, canvas.bind(commands.left, undefined), { label: t("explorer.title") })] : []),
      ...(canvas ? [
        workspaceTool(PanelBottom, commands.dock, { pressed: workspace.dockOpen }),
        tool(PanelRight, canvas.bind(commands.side, undefined), { pressed: canvas.sideOpen, label: t("ribbon.right") }),
        tool(Maximize2, canvas.bind(commands.focus, undefined)),
      ] : []),
    ])] : []),
  ];
  const pages = [
    home,
    page("simulation", "ribbon_extra.simulation", [group("runs", "ribbon_extra.simulation", [ // first, because the last groups fold into a menu first
      selected,
      scoped(Layers, commands.runGroup, ids.length > 0),
      scoped(Network, commands.runUpstream, single, "upstream"),
      scoped(StepForward, commands.runDownstream, single, "downstream"),
      tool(X, commandButton(commands.cancelRun, { ready, busy, stopping: run.state === "running" && run.stopping, action: cancel }, undefined)),
      tool(RotateCcw, commandButton(commands.restartRun, { ready, busy: solving, available: canRestart, action: restart }, undefined)),
    ]), group("diagnostics", "studio.diagnostics", [
      tool(ListChecks, commandButton(commands.checkInputs, { ready, busy: solving, action: checkInputs }, undefined)),
      workspaceTool(Settings2, commands.solver), workspaceTool(ListChecks, commands.diagnostics), resultTool(ClipboardList, commands.steps),
      ...(step === "flowsheet" ? [workspaceTool(TriangleAlert, commands.messages)] : []),
    ]), group("control", "phone.more", [
      tool(Trash2, commandButton(commands.clearResults, { busy, available: !!lastSuccess || run.state !== "idle", action: clearResults }, undefined)),
    ]), group("run-history", "run_history.title", [
      workspaceTool(RotateCcw, commands.runHistory), workspaceTool(TableProperties, commands.compareRuns),
    ])]),
    page("flowsheet", "steps.flowsheet", [group("drawing", "ribbon.drawing", canvas ? [
      workspaceTool(Network, commands.pfd, { code: t("pid.pfd"), pressed: workspace.drawing === "pfd" }),
      workspaceTool(Network, commands.pid, { code: t("pid.pid"), pressed: workspace.drawing === "pid" }),
      tool(Network, canvas.bind(commands.arrange, undefined)),
      tool(Shapes, canvas.bind(commands.selectAll, undefined)),
      tool(Shapes, canvas.bind(commands.note, canvas.center?.() ?? { x: 0, y: 0 })),
      tool(Shapes, canvas.bind(commands.add, { to: { at: canvas.center?.() ?? { x: 0, y: 0 } } })),
      drawingExport,
    ] : [workspaceTool(Network, commands.canvas)]),
    ...(reconnect ? [group("drawing-edit", "studio.edit", [...drawingEdits, reconnect])] : [])]),
    page("properties", "studio.right", [group("properties", "studio.right", [
      workspaceTool(FlaskConical, commands.components), workspaceTool(Thermometer, commands.thermo),
      workspaceTool(FlaskConical, commands.propertyData), workspaceTool(ChartSpline, commands.phase),
    ])]),
    page("results", "steps.results", [group("results", "steps.results", [
      workspaceTool(TableProperties, commands.summary), streams, units, resultTool(TableProperties, commands.tables),
      resultTool(ListChecks, commands.balance),
      ...(routes.equipment ? [resultTool(ClipboardList, commands.equipment)] : []),
      ...(!routes.assignment ? [resultTool(ChartSpline, commands.economics)] : []),
      ...(step === "flowsheet" ? [workspaceTool(TriangleAlert, commands.messages)] : []),
    ]), group("run-history", "run_history.title", [
      workspaceTool(RotateCcw, commands.runHistory), workspaceTool(TableProperties, commands.compareRuns),
    ])]),
    page("plots", "ribbon_extra.plots", [group("plots", "ribbon_extra.plots", [
      chart, resultTool(ChartSpline, commands.profiles), workspaceTool(ChartSpline, commands.phase), workspaceTool(ChartSpline, commands.pumpCurve),
      workspaceTool(ChartSpline, commands.phaseEnvelope),
    ]), group("saved-charts", "xy_keep.saved", [
      ...[commands.charts.open, commands.charts.save, commands.charts.rename, commands.charts.duplicate,
        commands.charts.delete, commands.charts.pin, commands.charts.report]
        .map(command => tool(ChartSpline, commandButton(command, undefined, undefined))),
    ]), group("chart-files", "xy_keep.files", [
      ...[commands.charts.svg, commands.charts.png, commands.charts.image, commands.charts.csv, commands.charts.xlsx]
        .map(command => tool(Download, commandButton(command, undefined, undefined))),
    ])]),
    page("analysis", "steps.analysis", [
      group("studies", "analysis.groups.study", [commands.sensitivity, commands.targets, commands.optimiser, commands.uncertainty, commands.dynamics]
        .map((command) => workspaceTool(ChartSpline, command))),
      group("comparison", "analysis.groups.mixture", [commands.compare, commands.processes, commands.regression]
        .map((command) => workspaceTool(FlaskConical, command))),
      group("costs", "analysis.groups.costs", [commands.exchangerNetwork, commands.cashFlow].map((command) => workspaceTool(ChartSpline, command))),
    ]),
    page("reports", "ribbon_extra.reports", [group("documents", "results.groups.documents", [
      resultTool(FileText, commands.reportQuick), resultTool(FileText, commands.reportDesign), resultTool(ListChecks, commands.reportTemplates),
      resultTool(ClipboardList, commands.reportSheets), resultTool(Waves, commands.reportStreams),
      resultTool(Network, commands.reportDrawing),
      ...(routes.instruments ? [resultTool(ClipboardList, commands.reportInstruments)] : []),
    ]), group("formats", "command.report", [
      resultTool(FileText, commands.reportPreview), tool(Download, output(commands.csv), { label: "CSV" }), excel,
      resultTool(FileText, commands.reportPdf, { label: "PDF" }), resultTool(FileType, commands.reportWord, { label: "Word" }),
      resultTool(FileText, commands.reportPrint),
    ])]),
    page("view", "ribbon.view", view),
    page("tools", "ribbon_extra.tools", [group("tools", "ribbon_extra.tools", [
      workspaceTool(Map, commands.search), workspaceTool(Settings2, commands.quickAccess), workspaceTool(Settings2, commands.shortcuts),
      workspaceTool(ClipboardList, commands.library), workspaceTool(ListChecks, commands.validation),
    ])]),
    page("help", "ribbon_extra.help", [group("help", "ribbon_extra.help", [
      workspaceTool(FileText, commands.examples), workspaceTool(ListChecks, commands.lessons),
      workspaceTool(ClipboardList, commands.methodSources), workspaceTool(Settings2, commands.shortcuts),
      workspaceTool(Network, commands.tour), workspaceTool(TriangleAlert, commands.reportIssue), workspaceTool(FileText, commands.version),
    ])]),
  ];
  if (canvas && target.length) {
    const open = [
      ...(object?.kind === "unit" || object?.kind === "stream" ? [tool(Settings2, canvas.bind(commands.settings, target))] : []),
      ...(object?.kind === "unit" || object?.kind === "stream" ? [tool(ListChecks, canvas.bind(commands.results, target))] : []),
      ...(object?.kind === "unit" ? [tool(Shapes, canvas.bind(commands.drawing, target))] : []),
      ...(object?.kind === "sub" ? [tool(Network, canvas.bind(commands.openBlock, target))] : []),
      ...(object?.kind === "instrument" ? [tool(Settings2, canvas.bind(commands.instrument, target))] : []),
      ...(streamId ? [tool(Network, canvas.bind(commands.source, target)), tool(Network, canvas.bind(commands.target, target)),
        tool(Network, canvas.bind(commands.insert, { to: { stream: streamId } }))] : []),
    ];
    pages.push({
      id: "context",
      label: object ? (object.kind === "unit" || object.kind === "stream" ? t(`ribbon.${object.kind}`, { id: object.id }) : object.id)
        : t("menu.units", { n: target.length }),
      groups: [
        ...(open.length ? [group("open", "ribbon.open", open)] : []),
        group("edit", "studio.edit", [
          ...(equipment.length === target.length ? [
            ...(target.length > 1 ? [tool(Shapes, canvas.bind(commands.makeBlock, target))] : []),
            tool(Copy, canvas.bind(commands.copy, target)),
            tool(CopyPlus, canvas.bind(commands.duplicate, target)),
            ...drawingEdits,
          ] : []),
          tool(Trash2, canvas.bind(commands.remove, target)),
        ]),
      ],
    });
  }
  const next = tool(StepForward, output(commands.next));
  return { pages: pages.filter(({ groups }) => groups.length), next, routes, canvas, target };
}
