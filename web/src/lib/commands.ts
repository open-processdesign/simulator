import i18n from "@/i18n";
import type { Flowsheet } from "@/opd/types";
import { drawingOf, layerOf, type Layer } from "@/drawing/model";
import { pidOf } from "@/pid/model";
import { subOf } from "@/subflowsheets/model";
import { unitDef } from "@/flowsheet/catalog";
import { downloadDocument } from "@/state/persistence";
import { DEFAULT_WORKSPACE, getWorkspace, setWorkspace, OVERLAYS, type Overlay } from "@/state/workspace";
import type { SettingsTab } from "@/state/SelectionProvider";
import type { useFlowsheet } from "@/state/FlowsheetProvider";
import type { useExports } from "@/components/useExports";
import { openReport } from "@/reportIssue/openReport";
import type { RunResults } from "@/state/RunProvider";
import { canCopyImage, OPEN_CHART, type ChartRequest } from "@/results/chartSource";
import { canConnect, type Endpoint } from "@/state/flowsheet";
import type { Alignment, Axis } from "@/flowsheet/align";

export const PREVIEW_UNIT = "opd:preview-unit";
export const REPORT_START = "opd:report-start";
export const OPEN_FIND = "opd:open-find";
export const START_TOUR = "opd:start-tour";
export const WORKSPACE_ACTION = "opd:workspace-action";
export const requestWorkspace = (action: string, value?: unknown) =>
  window.dispatchEvent(new CustomEvent(WORKSPACE_ACTION, { detail: { action, value } }));

type ObjectKind = "unit" | "stream" | "sub" | "note" | "instrument";
export type ObjectRef = { kind: ObjectKind; id: string };
export type Objects = readonly ObjectRef[];
export type Point = { x: number; y: number };
export type AddTarget = { at: Point } | { stream: string } | { unit: string; port: string };
type AddUnit = { to: AddTarget; type?: string };
export type Reconnect = { id: string; end?: "from" | "to"; port?: Endpoint };
type ArrangeSelection = { objects: Objects; direction?: Alignment | Axis };

export interface CanvasContext {
  doc: Flowsheet;
  readOnly: boolean;
  canPaste: boolean;
  hasResults: (object: ObjectRef) => boolean;
  open: (object: ObjectRef, tab?: SettingsTab) => void;
  copy: (objects: Objects) => void;
  duplicate: (objects: Objects) => void;
  remove: (objects: Objects) => void;
  paste: () => void;
  addUnit: (target: AddTarget, type: string) => void;
  addNote: (at: Point) => void;
  selectAll: () => void;
  makeBlock: (objects: Objects) => void;
  enter: (id: string) => void;
  keep: (id: string) => void;
  dissolve: (id: string) => void;
  arrange: () => void;
  align?: (objects: Objects, direction: Alignment | Axis) => void;
  reconnect?: (id: string, end: "from" | "to", port: Endpoint) => void;
  locate?: (object: ObjectRef) => void;
  fit: (fromMenu?: boolean) => void;
  toggleSide: () => void;
  toggleFocus: () => void;
  toggleLeft: () => void;
  layers: () => void;
  reset: () => void;
  inspectInstrument?: (id: string) => void;
}

type DocumentContext = ReturnType<typeof useFlowsheet>;
export interface SpreadsheetContext<K extends "csv" | "excel" = "csv" | "excel"> {
  exports: Pick<NonNullable<ReturnType<typeof useExports>>, K> | null;
  spreadsheetReason?: string;
}
export interface OutputContext extends SpreadsheetContext {
  exports: ReturnType<typeof useExports>;
  next: (() => void) | null;
}

type SolveContext = { ready: boolean; busy: boolean; action: () => void };
type ChartAction = { run: () => void; reason?: string };
const chartAction = (action: string, name: string) => define<ChartAction | undefined, undefined>(name, "workspace",
  context => context ? context.run() : window.dispatchEvent(new CustomEvent(OPEN_CHART, { detail: { action } })),
  context => context?.reason ?? (action === "image" && !canCopyImage() ? "xy_keep.clipboard" : undefined));
const solveGuard = ({ ready, busy }: SolveContext) => busy ? "run.running" : !ready ? "engine.loading" : undefined;
const openSolver = () => {
  window.location.hash = "#/flowsheet";
  setWorkspace({ dockOpen: true, dockTab: "diagnostics" });
};

type Guard<C, T> = (context: C, target: T) => string | undefined;

export interface Command<C, T> {
  name: string;
  targetKind: "objects" | "document" | "workspace";
  keys: readonly string[];
  available: Guard<C, T>;
  run: (context: C, target: T) => void;
}

function define<C, T>(name: string, targetKind: Command<C, T>["targetKind"],
  run: Command<C, T>["run"], available: Guard<C, T> = () => undefined, keys: readonly string[] = []): Command<C, T> {
  return { name, targetKind, keys, available, run };
}

const layers = { unit: "equipment", stream: "pipes", sub: "equipment", note: "notes", instrument: "instruments" } as const;
const layerReason = (doc: Flowsheet, layer: Layer) => {
  const state = layerOf(doc, layer);
  return state.locked ? "drawing.locked" : state.hidden ? "drawing.hidden" : undefined;
};
const exists = (doc: Flowsheet, { kind, id }: ObjectRef) => {
  switch (kind) {
    case "unit": return doc.units.some((u) => u.id === id);
    case "stream": return doc.streams.some((s) => s.id === id);
    case "sub": return !!subOf(doc, id);
    case "note": return drawingOf(doc).notes.some((n) => n.id === id);
    case "instrument": {
      const { instruments, valves } = pidOf(doc);
      return instruments.some((i) => i.id === id) || valves.some((v) => v.id === id);
    }
  }
};
export const existingObjects = (doc: Flowsheet, objects: Objects) => objects.filter((object) => exists(doc, object));
const readOnly = (locked: boolean) => locked ? "command_status.read_only" : undefined;
const objectAvailable: Guard<CanvasContext, Objects> = ({ doc }, objects) =>
  !objects.length ? "studio.pick" : objects.some((object) => !exists(doc, object)) ? "command_status.gone" : undefined;
const writableObjects: Guard<CanvasContext, Objects> = (ctx, objects) =>
  objectAvailable(ctx, objects) ?? readOnly(ctx.readOnly || !!ctx.doc.assignment);
const unlockedObjects: Guard<CanvasContext, Objects> = (ctx, objects) =>
  writableObjects(ctx, objects) ?? objects.map(({ kind }) => layerReason(ctx.doc, layers[kind])).find(Boolean);
const equipmentOnly: Guard<CanvasContext, Objects> = (_, objects) =>
  objects.some(o => o.kind !== "unit" && o.kind !== "sub") ? "studio.pick" : undefined;
const equipmentAvailable = ({ doc, readOnly: locked }: CanvasContext) =>
  readOnly(locked) ?? layerReason(doc, "equipment");
const objectKind = (...kinds: ObjectKind[]): Guard<CanvasContext, Objects> => (ctx, objects) =>
  objectAvailable(ctx, objects) ?? (objects.length === 1 && kinds.includes(objects[0].kind) ? undefined : "studio.pick");
const blockAvailable = objectKind("sub");
const settingsAvailable = objectKind("unit", "stream");
export const resetLayout = () => {
  const { colors, symbolStyle, margins, hiddenParts, hiddenRules, ...layout } = DEFAULT_WORKSPACE;
  setWorkspace(layout);
};
const addAvailable: Guard<CanvasContext, AddUnit> = (ctx, { to }) => {
  const guard = equipmentAvailable(ctx);
  if (guard || "at" in to) return guard;
  const objects: Objects = "unit" in to ? [{ kind: "unit", id: to.unit }] : [{ kind: "stream", id: to.stream }];
  const unavailable = unlockedObjects(ctx, objects);
  if (unavailable) return unavailable;
  const pipes = layerReason(ctx.doc, "pipes");
  if (pipes) return pipes;
  if ("unit" in to) {
    const unit = ctx.doc.units.find((u) => u.id === to.unit)!;
    if (!unitDef(unit.type)?.outlets.includes(to.port) ||
      ctx.doc.streams.some((s) => s.from.unit === to.unit && s.from.port === to.port)) return "command_status.gone";
  }
};
const add = (name: string, targetKind: Command<CanvasContext, AddUnit>["targetKind"]) =>
  define<CanvasContext, AddUnit>(name, targetKind, (ctx, { to, type }) => {
    if (type) ctx.addUnit(to, type);
    else requestWorkspace("add", { to, name });
  }, addAvailable);
const arrangeSelection = (kind: "align" | "distribute", count: number) =>
  define<CanvasContext, ArrangeSelection>(`workspace_cmd.${kind}`, "objects",
    (ctx, { objects, direction }) => {
      if (direction) ctx.align?.(objects, direction);
      else requestWorkspace(kind, objects);
    }, (ctx, { objects }) => unlockedObjects(ctx, objects) ??
      equipmentOnly(ctx, objects) ?? (objects.length < count ? "studio.pick" : undefined));
const reconnectReason: Guard<CanvasContext, Reconnect> = (ctx, { id, end, port }) => {
  if (!id) return "studio.pick";
  const blocked = unlockedObjects(ctx, [{ kind: "stream", id }]) ?? layerReason(ctx.doc, "equipment");
  if (blocked) return blocked;
  const stream = ctx.doc.streams.find(s => s.id === id)!;
  if (!end || !port) return undefined;
  const next = { ...stream, [end]: port };
  return canConnect(ctx.doc, next.from, next.to, id) ? undefined : "workspace_cmd.port";
};
const action = (name: string, id: string) => define<undefined, undefined>(name, "workspace", () => requestWorkspace(id));
const outputsAvailable = ({ exports }: OutputContext) => exports ? undefined : "command_status.results";
const spreadsheetAvailable = ({ exports, spreadsheetReason }: SpreadsheetContext<"csv"> | SpreadsheetContext<"excel">) =>
  exports ? undefined : spreadsheetReason ?? "command_status.results";
export type ResultRoutes = {
  results: RunResults | null; current: boolean; traces: boolean; instruments: boolean; equipment: boolean; assignment: boolean;
};
const route = (name: string, path: string) => define<undefined, undefined>(
  name, "workspace", () => { window.location.hash = path; });
const analysis = (tool: string) => route(`analysis.${tool}.title`, `#/analysis/${tool}`);
const result = (section: string, eligible: (ctx: ResultRoutes) => boolean) => define<ResultRoutes, undefined>(
  `results.sections.${section}.title`, "workspace", () => { window.location.hash = `#/results/${section}`; },
  (ctx) => eligible(ctx) ? undefined : "command_status.results");

const reportStart = (name: string, mode: string) => define<ResultRoutes, undefined>(name, "workspace", () => {
  const path = `#/results/report/${mode}`;
  if (window.location.hash === path) window.dispatchEvent(new Event(REPORT_START));
  else window.location.hash = path;
}, ({ results }) => results || mode === "full" || mode === "templates" ? undefined : "command_status.results");

const toggle = (key: "grid" | "names" | "snap" | "map" | "navOpen" | "dockOpen", name: string) =>
  define(name, "workspace", () => setWorkspace({ [key]: !getWorkspace()[key] }));

/** Stable IDs are the keys. Name keys are translated by each surface. */
const scopedRun = (label: string) => define<SolveContext & { reason?: string }, undefined>(label, "objects",
  ({ action }) => action(), ctx => ctx.reason ?? solveGuard(ctx));

export const commands = {
  copy: define<CanvasContext, Objects>("menu.copy", "objects", (ctx, objects) => ctx.copy(objects),
    (ctx, objects) => writableObjects(ctx, objects) ?? equipmentOnly(ctx, objects), ["Ctrl+C"]),
  cut: define<CanvasContext, Objects>("workspace_cmd.cut", "objects", (ctx, objects) => {
    ctx.copy(objects);
    ctx.remove(objects);
  }, (ctx, objects) => unlockedObjects(ctx, objects) ?? equipmentOnly(ctx, objects) ?? layerReason(ctx.doc, "pipes"), ["Ctrl+X"]),
  duplicate: define<CanvasContext, Objects>("menu.duplicate", "objects", (ctx, objects) => ctx.duplicate(objects),
    (ctx, objects) => unlockedObjects(ctx, objects) ?? equipmentOnly(ctx, objects), ["Ctrl+D"]),
  remove: define<CanvasContext, Objects>("menu.delete", "objects", (ctx, objects) => ctx.remove(objects), unlockedObjects, ["Delete", "Backspace"]),
  add: add("menu.add", "document"),
  addAfter: add("menu.add_after", "objects"),
  insert: add("menu.insert", "objects"),
  note: define<CanvasContext, Point>("drawing.add_note", "document", (ctx, at) => ctx.addNote(at),
    (ctx) => readOnly(ctx.readOnly) ?? layerReason(ctx.doc, "notes")),
  selectAll: define<CanvasContext, undefined>("menu.select_all", "document", (ctx) => ctx.selectAll(),
    (ctx) => ctx.doc.units.length ? undefined : "studio.pick"),
  makeBlock: define<CanvasContext, Objects>("sub.make", "objects", (ctx, objects) => ctx.makeBlock(objects),
    (ctx, objects) => unlockedObjects(ctx, objects) ?? equipmentOnly(ctx, objects)),
  openBlock: define<CanvasContext, Objects>("sub.open", "objects", (ctx, [object]) => ctx.enter(object.id), blockAvailable),
  keepBlock: define<CanvasContext, Objects>("sub.keep", "objects", (ctx, [object]) => ctx.keep(object.id), blockAvailable),
  dissolveBlock: define<CanvasContext, Objects>("sub.dissolve", "objects", (ctx, [object]) => ctx.dissolve(object.id),
    (ctx, objects) => blockAvailable(ctx, objects) ?? unlockedObjects(ctx, objects)),
  settings: define<CanvasContext, Objects>("menu.settings", "objects", (ctx, [object]) => ctx.open(object), settingsAvailable),
  results: define<CanvasContext, Objects>("menu.results", "objects", (ctx, [object]) => ctx.open(object, "results"),
    (ctx, objects) => settingsAvailable(ctx, objects) ?? (ctx.hasResults(objects[0]) ? undefined : "command_status.results")),
  drawing: define<CanvasContext, Objects>("menu.drawing", "objects", (ctx, [object]) => ctx.open(object, "drawing"), objectKind("unit")),
  instrument: define<CanvasContext, Objects>("phone.settings", "objects",
    (ctx, [object]) => ctx.inspectInstrument?.(object.id), objectKind("instrument")),
  paste: define<CanvasContext, undefined>("menu.paste", "document", (ctx) => ctx.paste(),
    (ctx) => equipmentAvailable(ctx) ?? (ctx.canPaste ? undefined : "command_status.clipboard"), ["Ctrl+V"]),
  arrange: define<CanvasContext, undefined>("studio.arrange", "document", (ctx) => ctx.arrange(),
    (ctx) => equipmentAvailable(ctx) ?? (ctx.doc.units.length ? undefined : "studio.pick")),
  fit: define<CanvasContext, boolean | undefined>("studio.fit", "workspace", (ctx, fromMenu) => ctx.fit(fromMenu)),
  side: define<CanvasContext, undefined>("studio.right", "workspace", (ctx) => ctx.toggleSide()),
  focus: define<CanvasContext, undefined>("studio.focus", "workspace", (ctx) => ctx.toggleFocus()),
  left: define<CanvasContext, undefined>("studio.left", "workspace", (ctx) => ctx.toggleLeft()),
  layers: define<CanvasContext, undefined>("drawing.panel", "workspace", (ctx) => ctx.layers()),
  reset: define<CanvasContext | undefined, undefined>("studio.reset", "workspace", ctx => ctx ? ctx.reset() : resetLayout()),
  align: arrangeSelection("align", 2),
  distribute: arrangeSelection("distribute", 3),
  reconnect: define<CanvasContext, Reconnect>("workspace_cmd.reconnect", "objects", (ctx, target) => {
    if (target.end && target.port) ctx.reconnect?.(target.id, target.end, target.port);
    else requestWorkspace("reconnect", target.id);
  }, reconnectReason),
  source: define<CanvasContext, Objects>("workspace_cmd.source", "objects", (ctx, [object]) => {
    ctx.locate?.({ kind: "unit", id: ctx.doc.streams.find(s => s.id === object.id)!.from.unit });
  }, (ctx, objects) => objectAvailable(ctx, objects) ?? (objects[0].kind !== "stream" ? "studio.pick" : undefined)),
  target: define<CanvasContext, Objects>("workspace_cmd.target", "objects", (ctx, [object]) => {
    ctx.locate?.({ kind: "unit", id: ctx.doc.streams.find(s => s.id === object.id)!.to.unit });
  }, (ctx, objects) => objectAvailable(ctx, objects) ?? (objects[0].kind !== "stream" ? "studio.pick" : undefined)),
  find: define<() => void, undefined>("studio.find", "workspace", (open) => open(), undefined, ["Ctrl+K"]),
  save: define<DocumentContext, undefined>("file.save", "document", ({ doc }) => {
    downloadDocument(doc);
    requestWorkspace("saved", doc);
  }),
  newFile: action("file.new", "newFile"),
  openFile: action("file.open", "openFile"),
  examples: action("file.examples", "examples"),
  recent: action("workspace_cmd.recent", "recent"),
  saveAs: action("workspace_cmd.save_as", "saveAs"),
  makeCopy: action("workspace_cmd.make_copy", "makeCopy"),
  import: action("documents.import", "openFile"),
  export: define<{ doc: Flowsheet }, undefined>("file.drawing", "document", () => requestWorkspace("export"),
    ({ doc }) => doc.units.length ? undefined : "studio.pick"),
  print: action("workspace_cmd.print", "print"),
  documentInfo: action("workspace_cmd.info", "documentInfo"),
  closeFile: action("studio.close", "closeFile"),
  shortcuts: action("workspace_cmd.shortcuts", "shortcuts"),
  quickAccess: action("ribbon.quick", "quickAccess"),
  version: action("workspace_cmd.version", "version"),
  methodSources: action("workspace_cmd.methods", "methodSources"),
  undo: define<DocumentContext, undefined>("studio.undo", "document", (ctx) => ctx.undo(),
    (ctx) => readOnly(ctx.readOnly) ?? (ctx.canUndo ? undefined : "command_status.history"), ["Ctrl+Z"]),
  redo: define<DocumentContext, undefined>("studio.redo", "document", (ctx) => ctx.redo(),
    (ctx) => readOnly(ctx.readOnly) ?? (ctx.canRedo ? undefined : "command_status.history"), ["Ctrl+Y", "Ctrl+Shift+Z", "Ctrl+Shift+Y"]),
  next: define<OutputContext, undefined>("command.next", "document", ({ next }) => next?.(),
    ({ next }) => next ? undefined : "command_status.input"),
  csv: define<SpreadsheetContext<"csv">, undefined>("csv.export", "document", ({ exports }) => exports?.csv(), spreadsheetAvailable),
  excel: define<SpreadsheetContext<"excel">, undefined>("xlsx.export", "document", ({ exports }) => exports?.excel(), spreadsheetAvailable),
  pdf: define<OutputContext, undefined>("report.pdf", "document", ({ exports }) => exports?.report("pdf"), outputsAvailable),
  word: define<OutputContext, undefined>("report.docx", "document", ({ exports }) => exports?.report("docx"), outputsAvailable),
  datasheets: define<OutputContext, undefined>("datasheet.button", "document", ({ exports }) => exports?.datasheets(), outputsAvailable),
  streams: define("dock.streams", "workspace", () => setWorkspace({ dockTab: "streams", dockOpen: true })),
  units: define("dock.units", "workspace", () => setWorkspace({ dockTab: "units", dockOpen: true })),
  messages: define("dock.messages", "workspace", () => setWorkspace({ dockTab: "messages", dockOpen: true })),
  grid: toggle("grid", "command.grid"),
  names: toggle("names", "command.names"),
  snap: toggle("snap", "studio.snap"),
  map: toggle("map", "studio.map"),
  explorer: toggle("navOpen", "explorer.title"),
  dock: toggle("dockOpen", "dock.label"),
  overlay: define<undefined, Overlay>("command.show", "workspace", (_, overlay) => {
    const { overlays } = getWorkspace();
    setWorkspace({ overlays: OVERLAYS.filter((x) => overlays.includes(x) !== (x === overlay)) });
  }),
  pfd: define("pid.pfd_long", "workspace", () => setWorkspace({ drawing: "pfd" })),
  pid: define("pid.pid_long", "workspace", () => setWorkspace({ drawing: "pid" })),
  canvas: route("steps.flowsheet", "#/flowsheet"),
  components: route("steps.components", "#/components"),
  thermo: route("steps.thermo", "#/thermo"),
  summary: route("results.sections.summary.title", "#/results/summary"),
  tables: result("tables", ({ results }) => !!results),
  resultsStreams: result("streams", ({ results }) => !!results),
  resultsUnits: result("units", ({ results }) => !!Object.keys(results?.units ?? {}).length),
  balance: result("balance", ({ current, results }) => current && !!results?.balance),
  profiles: result("profiles", ({ results }) => !!Object.keys(results?.profiles ?? {}).length),
  steps: result("steps", ({ traces }) => traces),
  equipment: result("equipment", ({ equipment, current }) => equipment && current),
  economics: result("economics", ({ assignment }) => !assignment),
  report: result("report", ({ current }) => current),
  reportQuick: reportStart("report_publish.summary", "summary"),
  reportDesign: reportStart("report.design", "full"),
  reportTemplates: reportStart("report_publish.templates", "templates"),
  reportSheets: reportStart("datasheet.button", "sheets"),
  reportStreams: reportStart("results.stream_table", "streams"),
  reportDrawing: reportStart("file.drawing", "drawing"),
  reportInstruments: reportStart("results.sections.instruments.title", "instruments"),
  reportPreview: reportStart("xy_chart.preview", "preview"),
  reportPdf: reportStart("report.pdf", "pdf"),
  reportWord: reportStart("report.docx", "word"),
  reportPrint: reportStart("report_publish.print", "print"),
  instruments: result("instruments", ({ instruments }) => instruments),
  chart: define<undefined, ChartRequest | undefined>("ribbon_extra.chart", "workspace", (_, source) => {
    window.dispatchEvent(new CustomEvent(OPEN_CHART, { detail: source }));
  }),
  charts: {
    open: chartAction("open", "xy_keep.saved"),
    save: chartAction("save", "actions.save"),
    rename: chartAction("rename", "xy_keep.rename"),
    duplicate: chartAction("duplicate", "menu.duplicate"),
    delete: chartAction("delete", "menu.delete"),
    pin: chartAction("pin", "xy_keep.pin"),
    report: chartAction("report", "xy_keep.report"),
    svg: chartAction("svg", "SVG"),
    png: chartAction("png", "PNG (2×)"),
    image: chartAction("image", "xy_keep.copy_image"),
    csv: chartAction("csv", "CSV"),
    xlsx: chartAction("xlsx", "XLSX"),
  },
  sensitivity: analysis("sensitivity"),
  targets: analysis("targets"),
  optimiser: analysis("optimiser"),
  compare: analysis("compare"),
  processes: analysis("processes"),
  runHistory: route("run_history.title", "#/analysis/revisions"),
  compareRuns: route("run_history.compare", "#/analysis/runs"),
  regression: analysis("regression"),
  uncertainty: analysis("uncertainty"),
  dynamics: analysis("dynamics"),
  exchangerNetwork: analysis("exchanger_network"),
  cashFlow: analysis("cash_flow"),
  diagnostics: analysis("diagnostics"),
  solver: define("solver.panel", "workspace", openSolver),
  run: define<SolveContext, undefined>("actions.run", "document", ({ action }) => action(), solveGuard),
  selected: scopedRun("ribbon_extra.selected_run"),
  runGroup: scopedRun("scope_run.group"),
  runUpstream: scopedRun("scope_run.upstream"),
  runDownstream: scopedRun("scope_run.downstream"),
  expandScope: scopedRun("scope_run.expand"),
  checkInputs: define<SolveContext, undefined>("run_identity.check", "document", ({ action }) => {
    window.location.hash = "#/flowsheet";
    setWorkspace({ dockOpen: true, dockTab: "messages" });
    action();
  }, solveGuard),
  cancelRun: define<SolveContext & { stopping?: boolean }, undefined>("solver.stop", "document", ({ action }) => action(),
    ({ busy, stopping }) => stopping ? "solver.stopping" : busy ? undefined : "status_bar.not_run"),
  restartRun: define<SolveContext & { available: boolean }, undefined>("solver.restart", "document", ({ action }) => {
    openSolver();
    action();
  }, (context) => solveGuard(context) ?? (context.available ? undefined : "status_bar.not_run")),
  clearResults: define<{ busy: boolean; available: boolean; action: () => void }, undefined>(
    "solver.clear", "document", ({ action }) => action(),
    ({ busy, available }) => busy ? "run.running" : available ? undefined : "dock.empty"),
  resetStart: define("solver.reset", "document", () => undefined, () => "solver.no_guesses"),
  solveStep: define("solver.step", "document", () => undefined, () => "solver.no_checkpoints"),
  resumeSolve: define("solver.resume", "document", () => undefined, () => "solver.no_checkpoints"),
  phase: analysis("phase"),
  phaseEnvelope: analysis("envelope"),
  propertyData: analysis("properties"),
  pumpCurve: analysis("pump"),
  library: analysis("data_library"),
  validation: analysis("validation"),
  lessons: analysis("lessons"),
  search: define("studio.find", "workspace", () => window.dispatchEvent(new Event(OPEN_FIND))),
  tour: define("tour.menu", "workspace", () => window.dispatchEvent(new Event(START_TOUR))),
  reportIssue: define("report_issue.menu", "workspace", () => openReport()),
};

const ids = new Map<object, string>();
for (const [id, command] of Object.entries(commands)) {
  if (id !== "charts") ids.set(command, id);
}
for (const [id, command] of Object.entries(commands.charts)) ids.set(command, `charts.${id}`);
export const commandId = (command: object) => ids.get(command);

export function executeCommand<C, T>(command: Command<C, T>, context: C, target: T): boolean {
  const reason = command.available(context, target);
  if (!reason) {
    command.run(context, target);
    return true;
  }
  window.dispatchEvent(new CustomEvent("opd-command-refused", { detail: i18n.t(reason) }));
  return false;
}

export function commandButton<C, T>(command: Command<C, T>, context: C, target: T, current = () => context) {
  const reason = command.available(context, target);
  const description = reason ? i18n.t(reason) : undefined;
  const label = i18n.t(command.name);
  return {
    id: commandId(command), label, disabled: !!reason, "aria-description": description, title: description ?? command.keys[0] ?? label,
    onClick: () => executeCommand(command, current(), target),
  };
}
